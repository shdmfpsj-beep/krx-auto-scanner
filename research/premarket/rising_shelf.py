"""Point-in-time rising support shelf with independent multi-session interest."""
from statistics import median
from scanner import comparable

ROUTE='RISING_SUPPORT_SHELF_WITH_DATED_INTEREST'


def observe(days,bars,code,turn,market_total,relative,*,watch_only=False):
    d=days[-25:]
    if len(d)!=25 or not relative:
        return None
    has_relative_recovery=relative.get('relative_to_median_5d_pp',0)>0
    if not has_relative_recovery and not watch_only:
        return None
    q=[bars.get((day,code)) for day in d]
    if None in q or not all(comparable(a,b) for a,b in zip(q,q[1:])):
        return None
    # Confirmation after two right-hand bars, usable from next observed session.
    lows=[i for i in range(2,22) if all(q[i].l<q[j].l for j in (i-2,i-1,i+1,i+2))]
    if len(lows)<2 or lows[-1]<16:
        return None
    older,new=lows[-2:]
    stop=q[new].l
    if stop<=q[older].l or 100*stop>97*max(b.c for b in q[:older+1]):
        return None
    if q[-1].c<q[-4].c or any(b.l<=stop for b in q[new+1:]):
        return None
    # A shorter price shelf relative to its own prior range, not to other names.
    tr=lambda xs:[max(b.h-b.l,abs(b.h-a.c),abs(b.l-a.c)) for a,b in zip(xs,xs[1:])]
    if median(tr(q[-6:]))>=median(tr(q[-21:-5])):
        return None
    krw=[turn.get(day) for day in d]
    total=[market_total.get(day) for day in d]
    if any(v is None or v<=0 for v in krw+total) or median(krw[:20])<2_000_000_000:
        return None
    share=[v/m for v,m in zip(krw,total)]
    absolute_base=median(krw[-13:-3])
    share_base=median(share[-13:-3])
    interest=[i for i in range(22,25) if krw[i]>absolute_base and share[i]>share_base
              and q[i].c>=q[i-1].c]
    if not interest and not watch_only:
        return None
    # Observed prices on the most recent support reaction after the low was usable.
    reaction=[i for i in range(new+3,25) if q[i].c>q[i].o>stop and
              q[i].l*100<=102*stop and q[i].o<=q[-1].c]
    if not reaction:
        return ('NO_DATED_REACTION',None)
    i=reaction[-1]
    highs=[q[k].h for k in range(2,i-2) if all(q[k].h>q[j].h
           for j in (k-2,k-1,k+1,k+2)) and q[k].h>max(q[i].c,q[-1].c)]
    if not highs:
        return ('NO_PRIOR_OVERHEAD',None)
    if watch_only and interest and has_relative_recovery:
        return None
    return ('WATCH_SETUP_ONLY' if watch_only else 'MATURE_SUPPORT_REACTION',{
        'support_first_usable_on':d[new+3],'support_low_date':d[new],
        'reaction_date':d[i],'interest_date':d[interest[-1]] if interest else None,
        'market_share_multiple':round(share[interest[-1]]/share_base,4) if interest else None,
        'lo':q[i].o,'hi':q[i].c,'stop':stop,'r1':min(highs),'close':q[-1].c})
