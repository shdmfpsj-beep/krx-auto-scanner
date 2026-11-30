"""NG-1.0 causal price calculations used by the full-market SHADOW engine.

The 70 reviewed design examples run against these same functions. Input/source,
financial, image and delivery contracts live in the adapter, never in this math.
No function places orders or sends messages. Thresholds are unoptimized specs.
"""
from dataclasses import dataclass, asdict
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING
from statistics import mean, median
from copy import deepcopy
import math


def tick(price):
    if not math.isfinite(price) or price <= 0:
        raise ValueError('INVALID_PRICE')
    return 1 if price < 2000 else 5 if price < 5000 else 10 if price < 20000 else 50 if price < 50000 else 100 if price < 200000 else 500 if price < 500000 else 1000


def round_tick(price, direction):
    value = Decimal(str(price)); unit = tick(price)
    if direction not in ('up', 'down'):
        raise ValueError('INVALID_DIRECTION')
    mode = ROUND_CEILING if direction == 'up' else ROUND_FLOOR
    while True:
        rounded = int((value / unit).to_integral_value(rounding=mode)) * unit
        if rounded <= 0:
            raise ValueError('INVALID_ROUNDED_PRICE')
        if tick(rounded) == unit:
            return rounded
        unit = tick(rounded)


def previous_tick(price):
    return round_tick(Decimal(str(price)) - Decimal('0.000001'), 'down')


@dataclass(frozen=True)
class Bar:
    o: float
    h: float
    l: float
    c: float
    v: float = 1_000_000
    value: float = 10_000_000_000


def validate_bars(bars, require_60=False):
    if require_60 and len(bars) != 60:
        raise ValueError('INSUFFICIENT_OR_EXCESS_SOURCE_SESSIONS')
    for b in bars:
        if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for x in asdict(b).values()):
            raise ValueError('NONFINITE_OR_MISSING')
        if min(b.o, b.h, b.l, b.c, b.v, b.value) <= 0 or b.l > min(b.o, b.c) or b.h < max(b.o, b.c):
            raise ValueError('INVALID_OHLCV')


def true_ranges(bars):
    return [max(b.h-b.l, abs(b.h-bars[i-1].c), abs(b.l-bars[i-1].c)) for i, b in enumerate(bars) if i > 0]


def atr14(bars):
    tr = true_ranges(bars)
    return mean(tr[-14:]) if len(tr) >= 14 else None


def confirmed_pivots(bars, left=2, right=2):
    """Each event is emitted only at the end of its right-hand window."""
    result=[]
    for known in range(left+right, len(bars)):
        k=known-right; neighbours=list(range(k-left,k))+list(range(k+1,k+right+1))
        for kind,price in [('H',bars[k].h),('L',bars[k].l)]:
            values=[bars[j].h if kind=='H' else bars[j].l for j in neighbours]
            if all(price > x for x in values) if kind=='H' else all(price < x for x in values):
                result.append(dict(id=f'{left}{right}:{kind}:{k}',kind=kind,center=k,known=known,price=price))
    return result


def structure_trace(bars):
    """Bounded 3/3 major structure. 2/2 pivots remain separately observable."""
    piv=confirmed_pivots(bars,3,3); hp=[];lp=[];used=set();direction='UNKNOWN'
    protected_low=protected_high=None;reset_seen=False;epoch=0;trace=[]
    for t,b in enumerate(bars):
        events=[]
        # hp/lp contain only events known at t-1 or earlier.
        high=hp[-1] if hp else None;low=lp[-1] if lp else None
        if direction=='UPTREND' and b.c < protected_low:
            events.append('CHOCH_DOWN');direction='DOWN_CANDIDATE';reset_seen=True
        elif direction=='DOWNTREND' and b.c > protected_high:
            events.append('CHOCH_UP');direction='UP_CANDIDATE'
        if high and high['id'] not in used and t and bars[t-1].c <= high['price'] < b.c:
            used.add(high['id'])
            hl=(len(lp)>=2 and lp[-1]['price']>lp[-2]['price'] and lp[-1]['center']>high['center'])
            if direction=='DOWNTREND':
                events.append('INTERNAL_HIGH_BREAK')
            elif hl and (direction!='UPTREND' or lp[-1]['price']>protected_low):
                if direction!='UPTREND':epoch+=1
                direction='UPTREND';protected_low=lp[-1]['price'];events.append('BOS_UP')
            else:
                events.append('PRICE_EXTENSION' if direction=='UPTREND' else 'BREAK_UP_NO_HL')
                if direction not in ('UPTREND','DOWN_CANDIDATE'):direction='UP_CANDIDATE'
        if low and low['id'] not in used and t and bars[t-1].c >= low['price'] > b.c:
            used.add(low['id'])
            lh=(len(hp)>=2 and hp[-1]['price']<hp[-2]['price'] and hp[-1]['center']>low['center'])
            if direction=='UPTREND':
                events.append('INTERNAL_LOW_BREAK')
            elif lh:
                direction='DOWNTREND';protected_high=hp[-1]['price'];reset_seen=True;events.append('BOS_DOWN')
            else:
                events.append('BREAK_DOWN_NO_LH')
        if direction in ('UNKNOWN','RANGE','DOWN_CANDIDATE') and len(hp)>=2 and len(lp)>=2:
            if hp[-1]['price']<hp[-2]['price'] and lp[-1]['price']<lp[-2]['price']:
                direction='DOWNTREND';protected_high=hp[-1]['price'];reset_seen=True
            elif direction=='UNKNOWN':direction='RANGE'
        trace.append(dict(t=t,direction=direction,protected_low=protected_low,protected_high=protected_high,
                          protected_low_active=direction=='UPTREND',protected_high_active=direction=='DOWNTREND',
                          epoch=epoch,origin_verified=reset_seen,events=events,
                          major_high=deepcopy(high),major_low=deepcopy(low)))
        # A new pivot confirmed today becomes a structural input next session.
        hp += [p for p in piv if p['known']==t and p['kind']=='H']
        lp += [p for p in piv if p['known']==t and p['kind']=='L']
    return trace


class PullbackModel:
    def __init__(self, origin_low, protected_low, atr, zone, origin_verified=True, max_age=10):
        self.origin_low=origin_low;self.protected_low=protected_low;self.atr=atr;self.zone=zone
        self.origin_verified=origin_verified;self.state='BASE';self.count=0;self.peak=origin_low
        self.max_age=max_age
        self.pb_peak=None;self.pb_start=None;self.support_seen=False;self.history=[];self.pb_bars=[]

    def reset_epoch(self, observed_reset):
        if not observed_reset:raise ValueError('RESET_WITHOUT_OBSERVED_STRUCTURE_END')
        self.state='BASE';self.count=0;self.pb_start=None;self.support_seen=False
        self.peak=self.origin_low;self.pb_bars=[];self.history=[];self.origin_verified=True

    def step(self,b):
        t=len(self.history);previous=self.history[-1] if self.history else None
        if b.c<self.protected_low:
            self.state='INVALIDATED'
        elif self.state=='INVALIDATED':
            pass
        elif self.state=='BASE':
            self.peak=max(self.peak,b.h)
            if b.c-self.origin_low>=2*self.atr:self.state='IMPULSE'
        else:
            if self.state in ('IMPULSE','CONTINUATION'):
                if previous and self.peak-b.c>=self.atr and b.c<previous.c:
                    self.count+=1;self.pb_peak=self.peak;self.pb_start=t;self.pb_bars=[];self.support_seen=False
                    self.state='FIRST_PULLBACK' if self.origin_verified and self.count==1 else 'PULLBACK' if self.count<=2 else 'LATE_STAGE'
                else:self.peak=max(self.peak,b.h)
            if self.pb_start is not None and self.state not in ('IMPULSE','CONTINUATION'):
                zlo,zhi=self.zone
                if b.l<=zhi and b.h>=zlo and b.c>=zlo:
                    self.support_seen=True
                    if self.state!='LATE_STAGE':self.state='SUPPORT_TEST'
                recovered=(self.support_seen and len(self.pb_bars)>=2 and b.c>max(x.h for x in self.pb_bars[-2:]) and b.c>b.o)
                if self.max_age is not None and t-self.pb_start>self.max_age:
                    self.state='LATE_STAGE'
                elif recovered:
                    self.state='RECOVERY'
                if b.c>self.pb_peak:
                    self.state='CONTINUATION';self.pb_start=None;self.peak=b.h
                else:self.pb_bars.append(b)
        self.history.append(b)
        return dict(state=self.state,observed_count=self.count,
                    first_verified=self.origin_verified and self.count==1,
                    origin='OBSERVED_RESET' if self.origin_verified else 'LEFT_CENSORED')


def volume_phase(impulse,pullback,recovery=None,previous20=None):
    contraction=(median(x.v for x in pullback)/median(x.v for x in impulse)) if len(impulse)>=3 and len(pullback)>=3 else None
    participation=recovery.v/median(x.v for x in pullback[-3:]) if recovery and len(pullback)>=3 else None
    rvol=recovery.v/mean(x.v for x in previous20) if recovery and previous20 and len(previous20)==20 else None
    return dict(pullback_volume_ratio=contraction,dry_pullback=contraction<=.7 if contraction is not None else None,
                recovery_volume_ratio=participation,recovery_expansion=participation>=1.2 if participation is not None else None,
                rvol=rvol,actual_institutional_flow_observed=False)


def compression_box(bars,asof):
    tr=true_ranges(bars)
    if len(tr)<10:return dict(status='UNAVAILABLE',ratio=None)
    den=median(tr[-10:-5])
    if den<=0:return dict(status='UNAVAILABLE',ratio=None)
    ratio=median(tr[-5:])/den
    return dict(status='ARMED' if ratio<=.7 else 'NOT_COMPRESSED',ratio=ratio,
                low=min(b.l for b in bars[-5:]),high=max(b.h for b in bars[-5:]),known=asof)


def compression_direction(box,b,t):
    if box['status']!='ARMED' or t<=box['known']:return 'NO_CONFIRMED_DIRECTION'
    if t-box['known']>5:return 'EXPIRED'
    return 'UP' if b.c>box['high'] else 'DOWN' if b.c<box['low'] else 'INSIDE'


def cluster_pivots(pivots,asof):
    values=sorted([p for p in pivots if p['known']<=asof-1 and asof-p['known']<=25],key=lambda p:(p['price'],p['id']))
    groups=[]
    for p in values:
        if groups and p['price']-groups[-1][0]['price']<=.5*min(x['atr'] for x in groups[-1]+[p]):groups[-1].append(p)
        else:groups.append([p])
    return [dict(ids=[x['id'] for x in g],low=min(x['price']-.25*x['atr'] for x in g),
                 high=max(x['price']+.25*x['atr'] for x in g),known=max(x['known'] for x in g),
                 members=len(g)) for g in groups]


def choose_support(zones,asof,test_low,test_high):
    role={'PROTECTED_HL':0,'BOS_RETEST':1,'PIVOT_CLUSTER':2,'RECENT_PIVOT':3}
    eligible=[z for z in zones if z['known']<=asof-1 and asof-z['known']<=25 and z['active']
              and z['low']<=test_high and z['high']>=test_low and z['role'] in role]
    return min(eligible,key=lambda z:(role[z['role']],-z['known'],z['id'])) if eligible else None


def nearest_targets(zones,close,asof):
    active=sorted([z for z in zones if z['known']<=asof-1 and z['active'] and z['high']>=close],key=lambda z:(z['low'],z['id']))
    if not active:return dict(r1=None,r2=None,reason='NO_CONFIRMED_RESISTANCE')
    first=active[0]
    if first['low']<=close:return dict(r1=round_tick(first['low'],'down'),r2=None,reason='AT_RESISTANCE')
    following=next((z for z in active[1:] if z['low']>first['high']),None)
    return dict(r1=round_tick(first['low'],'down'),r2=round_tick(following['low'],'down') if following else None,reason=None)


def entry_geometry(zlo,zhi,invalidation,ma20,atr,close,r1,buffer=.5):
    out=dict(valid=False,entry_low=None,entry_high=None,stop=None,risk=None,reasons=[])
    values=(zlo,zhi,invalidation,ma20,atr,close)
    if any(not isinstance(x,(int,float)) or isinstance(x,bool) or not math.isfinite(x) or x<=0 for x in values):
        out['reasons']=['INVALID_INPUT'];return out
    if zlo>=zhi:out['reasons']=['INVALID_SUPPORT_ZONE'];return out
    raw_stop=invalidation-buffer*atr
    if raw_stop<=0:out['reasons']=['INVALID_STOP'];return out
    stop=round_tick(raw_stop,'down');raw_low=max(zlo,ma20-.5*atr)
    structural_upper=min(zhi+.25*atr,ma20+.25*atr,raw_low+.6*atr,close+atr)
    out.update(stop=stop,raw_stop=raw_stop,raw_low=raw_low,structural_upper=structural_upper,risk_cap=stop/.95,
               structural_risk_before_cap=(structural_upper-stop)/structural_upper,
               entry_ceiling_lowered_for_risk=stop/.95 < structural_upper)
    if r1 is None:out['reasons']=['NO_CONFIRMED_R1'];return out
    if not isinstance(r1,(int,float)) or not math.isfinite(r1) or r1<=max(close,raw_low):
        out['reasons']=['RESISTANCE_AT_OR_BELOW_ENTRY'];return out
    low=round_tick(raw_low,'up');high=round_tick(min(structural_upper,stop/.95,previous_tick(r1)),'down')
    out.update(attempted_low=low,attempted_high=high)
    if low>=high:out['reasons']=['EMPTY_EXECUTABLE_INTERSECTION'];return out
    risk=(high-stop)/high
    if not stop<invalidation or not stop<low or not stop<close:out['reasons'].append('STOP_STRUCTURE_INVALID')
    if not .015<=risk<=.05:out['reasons'].append('RISK_OUTSIDE_EXISTING_1_5_TO_5')
    if high<close-1.5*atr:out['reasons'].append('ENTRY_TOO_FAR_FROM_CLOSE')
    if low>close+.5*atr:out['reasons'].append('ENTRY_ABOVE_CLOSE_LIMIT')
    if high>close+atr:out['reasons'].append('ENTRY_CHASE_LIMIT')
    if r1<=max(high,close):out['reasons'].append('RESISTANCE_NOT_ABOVE_ENTRY')
    out.update(valid=not out['reasons'],entry_low=low if not out['reasons'] else None,
               entry_high=high if not out['reasons'] else None,risk=risk,
               rr1=(r1-high)/(high-stop))
    return out


def entry_class(low,high,close,valid=True,trigger=True):
    if not valid:return 'PASS_GEOMETRY'
    if not trigger:return 'RECOVERY_PENDING'
    if low<=close<=high:return 'ENTRY_READY'
    if close<low:return 'BELOW_ENTRY_RECOVERY_PENDING'
    gap=(close-high)/close*100
    return 'NEAR_ENTRY' if gap<=2 else 'WATCH' if gap<=5 else 'TOO_FAR_ABOVE'


def anchored_average(bars,anchor,known,asof,window_start=0,method='HLC3'):
    if known>asof or anchor<window_start:return None
    use=bars[anchor-window_start:asof-window_start+1]
    den=sum(b.v for b in use)
    if den<=0:return None
    return sum((b.h+b.l+b.c)/3*b.v for b in use)/den if method=='HLC3' else sum(b.value for b in use)/den


def attach_scan_reference(original,new_stop,proposed_stop=None):
    return dict(original=deepcopy(original),scan_reference_stop=new_stop,
                proposed_raise=proposed_stop if proposed_stop is not None and proposed_stop>original['initial_stop'] else None,
                original_changed=False,automatic_portfolio_management=False)


def global_decision(system_error=False,data_complete=True,financial_scope_complete=True,official=0,issuer_errors=0):
    if system_error:return 'ERROR'
    if not data_complete:return 'SOURCE_DATA_ERROR'
    if not financial_scope_complete:return 'HOLD_FINANCIAL_UNVERIFIED'
    return 'TOP5_READY' if official else 'CASH_NO_ELIGIBLE'


def legacy_score(rs,r20,dist,risk,rvol):
    return round(40+min(rs*100,15)+min(r20*50,12)+max(0,12-abs(dist-.025)*150)+max(0,10-(risk-.02)*100)+min(max(rvol-.4,0)*3,6),2)
