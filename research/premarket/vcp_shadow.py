"""Research-only VCP-style pullback evidence; not a verified Minervini setup."""
from dataclasses import dataclass
from fractions import Fraction
from statistics import median

LEFT_RIGHT=2

@dataclass(frozen=True)
class Bar:
    day: str
    high: int
    low: int
    volume: int


def detect(bars,asof):
    base={'scope':'VCP_STYLE_DIAGNOSTIC_ONLY','rank_applied':False,'trade_approved':False}
    data=[b for b in bars if b.day<=asof]
    if (len(data)<2*LEFT_RIGHT+3 or data[-1].day!=asof or
            sorted({b.day for b in data})!=[b.day for b in data] or
            any(not (0<b.low<=b.high and b.volume>0) for b in data)):
        return base|{'state':'INCOMPLETE_PRICE_OR_VOLUME'}
    pivots=[]
    width=LEFT_RIGHT
    for i in range(width,len(data)-width):
        b=data[i]
        near=data[i-width:i]+data[i+1:i+width+1]
        high=all(b.high>q.high for q in near)
        low=all(b.low<q.low for q in near)
        if high==low: # neither pivot, or ambiguous ordering of both extremes
            continue
        side='H' if high else 'L'
        if pivots and pivots[-1][0]==side:
            j=pivots[-1][1]
            extreme=b.high>data[j].high if high else b.low<data[j].low
            if extreme:
                pivots[-1]=(side,i)
        else:
            pivots.append((side,i))
    swings=[(a,b) for (s,a),(t,b) in zip(pivots,pivots[1:]) if (s,t)==('H','L')]
    if len(swings)<2:
        return base|{'state':'FEWER_THAN_TWO_CONFIRMED_PULLBACKS'}
    def take(a,b):
        high,low=data[a].high,data[b].low
        volume=median([data[k].volume for k in range(a+1,b+1)])
        return low,Fraction(high-low,high),volume
    previous,last=swings[-2:]
    lo1,depth1,vol1=take(*previous)
    lo2,depth2,vol2=take(*last)
    confirmation=last[-1]+width
    broken=any(b.low<lo2 for b in data[last[-1]+1:])
    matched=not broken and lo2>lo1 and 0<depth2<depth1 and 0<vol2<vol1
    result={'pivot_date':data[last[-1]].day,'confirmed_date':data[confirmation].day,
            'sessions_since_confirmation':len(data)-1-confirmation,
            'drawdown_pct':[float(depth1*100),float(depth2*100)],
            'pullback_median_volume':[vol1,vol2],'broken_after_last_low':broken}
    return base|result|{'state':'SHRINKING_SWINGS_AND_VOLUME' if matched else 'PATTERN_NOT_CONFIRMED'}
