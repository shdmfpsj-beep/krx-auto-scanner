"""November rapid-move case study; historical outcomes never feed the setup."""
import argparse
import json
from collections import Counter, defaultdict
from math import log
from pathlib import Path
from statistics import median
from scanner import comparable,load_archives
from pivot_timing_audit import audit_band

def evidence(p,q,market):
    """Use only history ending at the signal close; final amount is not a lead."""
    base=median(q[:20]); mb=median((a/b for a,b in zip(q[:20],market[:20])))
    if base<2e9 or mb<=0:
        return None
    now=p[-1]
    stack=p[-4:-1]
    prev_range=max(x.h for x in p[-20:-4])-min(x.l for x in p[-20:-4])
    compact=bool(prev_range>0 and 3*(max(x.h for x in stack)-min(x.l for x in stack))<=prev_range)
    quiet=.98*p[-5].c<=p[-2].c<=1.025*p[-5].c and now.change<=3
    leads=sum(q[i]>=1.25*base and q[i]/market[i]>=1.15*mb for i in (-4,-3,-2))
    # Separate signed price response while money participation is already
    # higher: closes repeatedly in upper half without price expanding.
    accepted=sum(x.h>x.l and 2*x.c>=x.l+x.h for x in stack)>=2
    rotation=bool(leads>=2 and quiet and accepted)
    staircase=bool(stack[0].l<stack[1].l<stack[2].l and stack[0].c<=stack[2].c and
                   stack[0].h>=stack[2].h)
    # Earlier defended staircase forms the floor, prior upper quote is the gate;
    # not a native trade/approval and no re-fitting of the stop.
    plan,why=staircase_geometry(p) if staircase else (None,'NO_STAIRCASE')
    return {'compact':compact,'turnover_leads':leads>=2,'quiet_accepted_rotation':rotation,
            'staircase':staircase,'rotation_and_staircase':rotation and staircase,
            'fixed_price_shape':bool(plan),'joint_price_and_rotation':bool(plan and rotation),
            'plan':plan,'geometry_state':why,'liquidity':base,'cap':now.c*now.shares}

def staircase_geometry(p):
    prior=p[-4:-1]
    now=p[-1]
    stop=prior[0].l
    low=max(x.h for x in prior[1:])
    if not 0<now.change<=3:
        return None,'NO_UNEXTENDED_POSITIVE_CUTOFF_CLOSE'
    if now.l<stop:
        return None,'STRUCTURAL_FLOOR_LOST'
    if not (low>stop and now.o<=low<=now.c):
        return None,'NO_NON_GAP_CROSS_OF_EARLIER_QUOTE'
    band=audit_band(low,now.c,stop)
    if not band['whole_native_band_within_cap']:
        return None,'WHOLE_BAND_ABOVE_5'
    known=[p[i].h for i in range(2,19) if p[i].h>now.c and
           all(p[i].h>p[j].h for j in (i-2,i-1,i+1,i+2))]
    if not known:
        return None,'NO_OBSERVED_PRIOR_RESISTANCE'
    return {'low':low,'high':now.c,'stop':stop,'resistance':min(known),
            'risk':band['risk_pct_at_original_upper'],'trade_approved':False},'TECHNICAL_ONLY'


def match(a,controls):
    la,ca=log(a['liquidity']),log(a['cap'])
    if not controls:return None
    best=min(controls,key=lambda b:(abs(log(b['liquidity'])-la)+abs(log(b['cap'])-ca),b['code']))
    if abs(log(best['liquidity'])-la)>log(1.5) or abs(log(best['cap'])-ca)>log(1.5):
        return None
    return best

def features_count(records):
    fields=('compact','turnover_leads','quiet_accepted_rotation','staircase',
            'rotation_and_staircase','fixed_price_shape','joint_price_and_rotation')
    return {x:sum(bool(r[x]) for r in records) for x in fields}

def prior_holdout_days(days):
    """Freeze all eligible October dates with outcome windows ending before November."""
    return [d for i,d in enumerate(days) if d.startswith('202610')
            and i>=24 and i+5<len(days) and days[i+5]<'20261101']


def study(source, *, october_holdout=False):
    f,days,bars,_=load_archives([source])
    month=(prior_holdout_days(days) if october_holdout else
           [d for d in days if d.startswith('202611')])
    if not month:
        raise ValueError('NO_SEPARATE_OCTOBER_HOLDOUT_WINDOW' if october_holdout else 'NO_NOVEMBER_WINDOW')
    observed={d for d in month if days.index(d)+5<len(days)}
    eligible_codes={d:list(map(tuple,r[['market','code']].to_numpy())) for d,r in f.groupby('day')}
    turn={(d,k):(m,int(v)) for d,m,k,v in f[['day','market','code','turn']].itertuples(index=False,name=None)}
    totals={(m,d):int(v) for (m,d),v in f.groupby(['market','day']).turn.sum().items()}
    samples=defaultdict(list)
    invalid=Counter()
    # Keep the first eligible case per code in each separated time block.
    # Controls are same date/market and nearest liquidity/size. Do not infer
    # actual fills, P&L, existing screening, finances or sector vetoes.
    case_seen=set()
    matched=[]
    for d in month:
        i=days.index(d)
        if d not in observed:
            continue
        # Non-overlapping post-event windows on either side of the split:
        # November 13 to 19 becomes a buffer, not used to fit or corroborate.
        phase=('OCTOBER_HOLDOUT' if october_holdout else
               ('EARLY' if d<='20261112' else ('LATE' if d>='20261120' else 'BUFFER')))
        hist=days[i-24:i+1]; outcome=days[i+1:i+6]
        if len(hist)!=25 or len(outcome)!=5:raise ValueError('INSUFFICIENT_WINDOW')
        by_market=defaultdict(lambda:{'cases':[],'controls':[]})
        for m,k in eligible_codes[d]:
            ts=[turn.get((u,k)) for u in hist]
            p=[bars.get((u,k)) for u in hist]
            if None in ts or any(z[0]!=m for z in ts if z) or not all(p) or not all(comparable(a,b) for a,b in zip(p,p[1:])):
                invalid['HISTORY_INCOMPARABLE']+=1;continue
            e=evidence(p,[z[1] for z in ts],[totals[m,u] for u in hist])
            if e is None:continue
            ex=[bars.get((u,k)) for u in outcome]
            if (not all(ex) or not all(turn.get((u,k),('?',0))[0]==m for u in outcome)
                    or not all(comparable(a,b) for a,b in zip([p[-1]]+ex,ex))):
                invalid['OUTCOME_INCOMPARABLE']+=1;continue
            c0=p[-1].c
            max_close=max(x.c for x in ex)
            if max_close*10>=11*c0:
                bucket='cases'
            elif max_close*100<=103*c0:
                bucket='controls'
            else:continue
            rec=e|{'code':k,'market':m,'asof':d,'lead_outcome':round(100*(max_close/c0-1),2),
                   'outcome_first_10':next((u for u,b in zip(outcome,ex) if b.c*10>=11*c0),None)}
            by_market[m][bucket].append(rec)
        for m,bucket in by_market.items():
            samples[phase].append((d,m,len(bucket['cases']),len(bucket['controls'])))
            if phase=='BUFFER':continue
            avail=bucket['controls'][:]
            for a in sorted(bucket['cases'],key=lambda x:x['code']):
                if (phase,a['code']) in case_seen:continue
                b=match(a,avail)
                if b is None:continue
                case_seen.add((phase,a['code']))
                matched.append((phase,a,b))
                avail.remove(b)
    out={('october_holdout_asof_sessions' if october_holdout else 'verified_november_price_sessions'):month,'full_5_future_closes_available':[d for d in month if d in observed],
         'right_censored':[d for d in month if d not in observed], 'invalid_rows':invalid,
         'group_market_counts_by_date':dict(samples), 'comparison':{}}
    for phase in (('OCTOBER_HOLDOUT',) if october_holdout else ('EARLY','LATE')):
        a=[a for group,a,b in matched if phase==group]; b=[b for group,a,b in matched if phase==group]
        out['comparison'][phase]={'pairs':len(a),'case_dates':len({r['asof'] for r in a}),
              'case_market':dict(Counter(x['market'] for x in a)),
              'case_staircase_geometry':dict(Counter(x['geometry_state'] for x in a if x['staircase'])),
              **({'control_staircase_geometry':dict(Counter(x['geometry_state'] for x in b if x['staircase']))} if october_holdout else {}),
              'before_case':features_count(a),'before_control':features_count(b)}
    return out,matched

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--archive',nargs=2,required=True,metavar=('ZIP','SHA256'))
    cli.add_argument('--october-holdout',action='store_true',help='Use the fixed pre-November comparison window')
    args=cli.parse_args()
    file,sha=args.archive
    out,_=study((Path(file),sha),october_holdout=args.october_holdout)
    print(json.dumps(out,ensure_ascii=False,sort_keys=True))
