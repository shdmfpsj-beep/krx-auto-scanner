"""Completed-week, point-in-time price context; no scores, bucket changes or I/O side effects."""
from datetime import date
from itertools import groupby
from math import isfinite
from statistics import median
from zipfile import ZipFile
import json

from scanner import Bar, integer

SCHEMA='ULTIMATE_WEEKLY_CONTEXT_V1'


def iso_day(s):
    if not isinstance(s,str) or len(s)!=8 or not s.isdigit():
        raise ValueError('INVALID_WEEKLY_SESSION_DATE')
    return date.fromisoformat(s)


def week_key(s):
    return iso_day(s).isocalendar()[:2]


def completed_weeks(days,asof):
    """An open last ISO week cannot confirm a swing, even with valid current bars."""
    iso_day(asof)
    days=list(days)
    if (not days or days!=sorted(set(days))
            or any(iso_day(d).weekday()>=5 for d in days) or asof not in days):
        raise ValueError('INVALID_WEEKLY_SESSION_CALENDAR')
    seen=[d for d in days if d<=asof]
    groups=[(k,list(rows)) for k,rows in groupby(seen,week_key)]
    result=[]
    for i,(k,rows) in enumerate(groups):
        # A leading fragment is not silently treated as a full week.
        if not i and iso_day(rows[0]).weekday()!=0:
            continue
        # Friday closes qualify. A holiday-shortened final week without an
        # independent calendar end proof remains incomplete until a later ISO week.
        if i==len(groups)-1 and iso_day(rows[-1]).weekday()!=4:
            continue
        result.append((k,rows))
    return result


def aggregation(days,bars,code,asof,turnover=None):
    windows=completed_weeks(days,asof)
    out=[]
    for week,sessions in windows:
        rows=[bars.get((d,code)) for d in sessions]
        vals=[(turnover or {}).get((d,code)) for d in sessions]
        stamped={'asof':sessions[-1],'iso_week':f'{week[0]}-W{week[1]:02d}','session_count':len(sessions)}
        if (any(b is None or not 0<b.l<=min(b.o,b.c)<=max(b.o,b.c)<=b.h or b.shares<=0 for b in rows)
                or len({b.shares for b in rows if b is not None})!=1):
            out.append(stamped|{'complete':False})
            continue
        out.append(stamped|{'complete':True,'open':rows[0].o,'close':rows[-1].c,
            'low':min(b.l for b in rows),'high':max(b.h for b in rows),
            'shares':rows[-1].shares,'turnover_per_session_krw':
                round(sum(vals)/len(vals)) if all(type(v) is int and v>0 for v in vals) else None})
    return out


def pivots(rows,key,k=2):
    out=[]
    for i in range(k,len(rows)-k):
        d=rows[i]
        competitors=[rows[j][key] for j in range(i-k,i+k+1) if j!=i]
        if (d[key]>max(competitors) if key=='high' else d[key]<min(competitors)):
            out.append({'price':d[key],'observed_on':d['asof'],'known_on':rows[i+k]['asof']})
    return out


def rolling_mean(rows,n,offset=0):
    stop=len(rows)-offset
    return None if stop<n else sum(d['close'] for d in rows[stop-n:stop])/n


def weekly_context(days,bars,code,asof,*,turnover=None):
    weeks=aggregation(days,bars,code,asof,turnover)
    tail=[]
    for w in reversed(weeks):
        if not w['complete']:
            break
        if tail:
            t=tail[-1]
            wa,wb=week_key(w['asof']),week_key(t['asof'])
            if ((date.fromisocalendar(*wb,1)-date.fromisocalendar(*wa,1)).days!=7
                    or w['shares']!=t['shares'] or abs(t['open']/w['close']-1)>.35):
                break
        tail.append(w)
    tail.reverse()
    d=tail[-1] if tail else None
    ma5,ma10,ma20=(rolling_mean(tail,n) for n in (5,10,20))
    prev_ma10,prev_ma20=(rolling_mean(tail,n,2) for n in (10,20))
    low_swings=pivots(tail,'low')
    high_swings=pivots(tail,'high')
    low_up=(low_swings[-1]['price']>low_swings[-2]['price'] if len(low_swings)>=2 else None)
    high_up=(high_swings[-1]['price']>high_swings[-2]['price'] if len(high_swings)>=2 else None)
    rising=(ma10>prev_ma10 if ma10 is not None and prev_ma10 is not None else None)
    if rising is None:
        trend='UNKNOWN'
    elif d['close']>ma10 and rising:
        trend='RISING'
    elif d['close']<ma10 and ma10<prev_ma10:
        trend='FALLING'
    else:
        trend='MIXED'
    long_trend=('UNKNOWN' if ma20 is None or prev_ma20 is None else
                'RISING' if d['close']>ma20 and ma20>prev_ma20 else
                'FALLING' if d['close']<ma20 and ma20<prev_ma20 else 'MIXED')
    used_vals=[w['turnover_per_session_krw'] for w in tail[-5:]]
    ratio=(round(used_vals[-1]/median(used_vals[:4]),4)
           if len(used_vals)==5 and all(type(x) is int and x>0 for x in used_vals) else None)
    return {'schema':SCHEMA,'basis':'EXACT_PAIRED_DAILY_ORIGINALS_COMPLETED_WEEKS_ONLY',
        'asof':asof,'asof_week_excluded':not weeks or week_key(weeks[-1]['asof'])!=week_key(asof),
        'source_completed_weeks':len(weeks),'usable_contiguous_weeks':len(tail),
        'last_completed_week':d['asof'] if d else None,'last_completed_close':d['close'] if d else None,
        'ma5_week':round(ma5,2) if ma5 is not None else None,
        'ma10_week':round(ma10,2) if ma10 is not None else None,
        'ma20_week':round(ma20,2) if ma20 is not None else None,
        'ma10_2w_change_pct':round(100*(ma10/prev_ma10-1),4)
            if ma10 is not None and prev_ma10 is not None else None,
        'ma20_2w_change_pct':round(100*(ma20/prev_ma20-1),4)
            if ma20 is not None and prev_ma20 is not None else None,
        'short_weekly_trend':trend,'long_weekly_trend':long_trend,
        'confirmed_higher_low':low_up,'confirmed_higher_high':high_up,
        'confirmed_weekly_supports':low_swings[-4:],'confirmed_weekly_resistances':high_swings[-4:],
        'source_window_high':max(w['high'] for w in tail) if tail else None,
        '52_week_high':max(w['high'] for w in tail[-52:]) if len(tail)>=52 else None,
        'traded_value_per_session_vs_previous_4w_median':ratio,
        'weekly_score_added':0,'weekly_filter_applied':False}


def whole_positive(value):
    if type(value) in (int,float) and isfinite(value) and value>0 and int(value)==value:
        return int(value)
    return None


def confirmed_repair(row,weekly,observed):
    if not isinstance(observed,dict):
        return False
    if (observed.get('code')!=row.get('code') or observed.get('route')!=
            'DATED_TURNOVER_LEAD_FIRST_BREAKOUT_RETEST' or observed.get('trade_approved') is not False):
        return False
    times=[observed.get(k) for k in ('turnover_lead_on','breakout_on','first_retest_on','reclaim_on')]
    try:
        instants=list(map(iso_day,times))
    except ValueError:
        return False
    return (instants==sorted(set(instants)) and times[-1]==observed.get('asof')==weekly.get('asof')
            and tuple(row.get('band') or ())==(observed.get('entry_low'),observed.get('entry_high'))
            and row.get('stop')==observed.get('structural_stop')
            and row.get('r1')==observed.get('resistance_reference'))


def entry_quality(row,weekly,*,trend_confirmation=None):
    """Keep plan and stop unchanged; geometry and reward ratios are annotations only."""
    band=row.get('band')
    obs=weekly.get('short_weekly_trend','UNKNOWN')
    if obs=='RISING':
        trend_type='A_WEEKLY_TREND_ALIGNED'
    elif obs=='MIXED' and weekly.get('confirmed_higher_low') is True:
        trend_type=('B_WEEKLY_REPAIR_VERIFIED' if confirmed_repair(row,weekly,trend_confirmation)
                    else 'B_WEEKLY_REPAIR_CANDIDATE_PENDING_DATED_CONFIRMATION')
    else:
        trend_type='WEEKLY_TREND_UNCONFIRMED' if obs=='UNKNOWN' else 'WEEKLY_TREND_NOT_ALIGNED'
    out={'trend_type':trend_type,'state':'NO_CONFIRMED_ENTRY_BAND','nearer_weekly_resistance':None,
         'r1_reward_risk':None,'r2_reward_risk':None,'weekly_reward_risk':None,
         'r1_upside_pct':None,'r2_upside_pct':None,
         'upper_band_to_nearest_resistance_pct':None,'upper_band_planned_stop_pct':None,
         'info_only':True,'rr_below_two_is_automatic_veto':False}
    if not isinstance(band,(list,tuple)) or len(band)!=2:
        return out
    lo,hi=map(whole_positive,band)
    stop,r1,r2,close=(whole_positive(row.get(k)) for k in ('stop','r1','r2','close'))
    if not lo or not hi or not stop or not 0<stop<lo<=hi:
        return out
    risk=hi-stop
    out['upper_band_planned_stop_pct']=round(100*risk/hi,4)
    if 20*risk>hi:
        return out|{'state':'PLAN_EXCEEDS_5PCT_CAP'}
    overheads=[p['price'] for p in weekly.get('confirmed_weekly_resistances',[]) if p['price']>hi]
    weekly_r=min(overheads) if overheads else None
    targets=[p for p in (r1,weekly_r) if p is not None and p>hi]
    nearest=min(targets) if targets else None
    rr=lambda value: round((value-hi)/risk,4) if value is not None and value>hi else None
    state=('ANCHOR_OR_PRICE_NEEDS_CONFIRMATION' if close is None or close<lo else
           'ALREADY_AT_FIRST_RESISTANCE_NO_CHASE' if nearest is not None and close>=nearest else
           'CURRENTLY_ABOVE_BAND_RETRACE_OR_PASS' if close>hi else 'INSIDE_BAND_AT_SNAPSHOT_NOT_FILL')
    upside=lambda value: round(100*(value-hi)/hi,4) if value is not None and value>hi else None
    return out|{'state':state,'r1_reward_risk':rr(r1),'r2_reward_risk':rr(r2),
        'r1_upside_pct':upside(r1),'r2_upside_pct':upside(r2),
        'nearer_weekly_resistance':weekly_r,'weekly_reward_risk':rr(weekly_r),
        'upper_band_to_nearest_resistance_pct':round(100*(nearest-hi)/hi,4) if nearest else None}


def weekly_from_native(path,days,codes,asof):
    """Read already digest-verified source members; never accepts a fresh web quote."""
    codes=set(codes)
    bars={};turn={}
    with ZipFile(path) as z:
        for d in days:
            if d>asof:
                continue
            seen=set()
            for prefix,market in [('stk','KOSPI'),('ksq','KOSDAQ')]:
                member=f'krx_source/{prefix}_bydd_trd_{d}.json'
                for r in json.loads(z.read(member))['OutBlock_1']:
                    code=r['ISU_CD']
                    if code not in codes:
                        continue
                    if r['BAS_DD']!=d or r['MKT_NM']!=market or code in seen:
                        raise ValueError('WEEKLY_SOURCE_SCOPE_MISMATCH')
                    seen.add(code)
                    try:
                        values=[integer(r[k]) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','LIST_SHRS')]
                        traded=integer(r['ACC_TRDVAL'])
                    except (TypeError,ValueError):
                        continue
                    bars[d,code]=Bar(*values,0)
                    turn[d,code]=traded
    return {c:weekly_context(days,bars,c,asof,turnover=turn) for c in sorted(codes)}
