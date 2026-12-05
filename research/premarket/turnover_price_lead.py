"""Exact cash/quantity paired with session OHLC; not institutional net buying."""
from fractions import Fraction
from statistics import median
from scanner import integer, comparable

def average(raw, bar):
    """Check that aggregate cash and quantity are compatible with the source price range."""
    try:
        amount=integer(raw['ACC_TRDVAL'])
        volume=integer(raw['ACC_TRDVOL'])
    except (TypeError,ValueError,KeyError):
        return None
    if volume<=0 or not bar.l*volume<=amount<=bar.h*volume:
        return None
    return Fraction(amount,volume)

def signal(days,bars,traded,k,values):
    d=days[-24:]
    if len(d)!=24:
        return 'SHORT',None
    q=[bars.get((s,k)) for s in d]
    if not all(q) or not all(comparable(a,b) for a,b in zip(q,q[1:])):
        return 'PRICE_HISTORY_INCOMPARABLE',None
    v=[traded.get((s,k)) for s in d[-4:-1]]
    if any(x is None for x in v):
        return 'NO_VALID_PAIRED_QUANTITY',None
    amount=[values.get(s,0) for s in d]
    if any(a<=0 for a in amount) or median(amount[:20])<2e9:
        return 'ILLIQUID',None
    close=[b.c for b in q[-4:-1]]
    if max(close)*100>min(close)*103:
        return 'ALREADY_EXPANDED_BEFORE_SNAPSHOT',None
    # Observed paid prices climbed while daily closes did not move much. Require
    # confirmation from traded amount without classifying seller/buyer identity.
    if not(v[0]<v[1]<v[2] and v[2]*1000>=v[0]*1010 and
           max(amount[-4:-1])>=1.3*median(amount[:20])):
        return 'NO_AVERAGE_PRICE_MIGRATION',None
    if not (q[-1].c>close[-1] and q[-1].c>=v[-1] and 0<q[-1].change<=3):
        return 'NO_FRESH_PRICE_CONFIRMATION',None
    return 'LEAD_OBSERVATION',{'first':d[-4],'last':d[-2],'asof':d[-1],
        'paid_price_gain_pct':float(100*(v[-1]/v[0]-1)),'net_flow_inferred':False}

def observed_averages(native, days, bars, expected_rows):
    """Join only source rows identical to the verified price/turnover panel.

    Missing quantity never blocks established routes. Before reading a session
    this function receives a verified native archive and an already cut panel.
    """
    import json
    from collections import Counter
    from zipfile import ZipFile
    from scanner import INPUT, MARKETS
    wanted=set(days[-4:-1])
    averages={}
    seen=set()
    states=Counter()
    with ZipFile(native) as z:
        for info in z.infolist():
            m=INPUT.fullmatch(info.filename)
            if not m or m[2] not in wanted:
                continue
            if info.file_size>12_000_000:
                raise ValueError('TRADED_PRICE_SOURCE_MEMBER_TOO_LARGE')
            market,day=MARKETS[m[1]],m[2]
            for r in json.loads(z.read(info))['OutBlock_1']:
                k=r.get('ISU_CD')
                source_key=(day,market,k)
                if source_key not in expected_rows:
                    continue
                if source_key in seen:
                    raise ValueError('DUPLICATE_TRADED_PRICE_POINT')
                seen.add(source_key)
                b=bars.get((day,k))
                try:
                    same=(r.get('BAS_DD')==day and r.get('MKT_NM')==market and
                         b is not None and
                         tuple(integer(r[key]) for key in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','LIST_SHRS'))
                         ==(b.o,b.h,b.l,b.c,b.shares) and
                         float(str(r['FLUC_RT']).replace(',',''))==b.change and
                         integer(r['ACC_TRDVAL'])==expected_rows[source_key])
                except (TypeError,ValueError,KeyError):
                    same=False
                if not same:
                    states['OPTIONAL_PRICE_SOURCE_MISMATCH']+=1
                    continue
                a=average(r,b)
                if a is None:
                    states['OPTIONAL_VOLUME_NOT_USABLE']+=1
                else:
                    states['VALID_PAIRED_CASH_AND_QUANTITY']+=1
                    averages[day,k]=a
    return averages,dict(states)


ROUTE='PRE_CLOSE_TRADED_PRICE_MIGRATION_AND_FIXED_BAND'


def selection_evidence(r,days,bars,averages,turnover,relative,attention,gate):
    """New timing evidence only; caller supplies immutable entry geometry."""
    if (gate not in (None,'NATIVE_20_SESSION_RELATIVE_STRENGTH') or
            attention.get('data')!='OBSERVED' or attention.get('flag')=='PRICE_ALREADY_EXPANDED' or
            not isinstance(relative,dict) or relative.get('relative_to_median_5d_pp') is None):
        return None
    step,evidence=signal(days,bars,averages,r['code'],turnover)
    return evidence if step=='LEAD_OBSERVATION' else None
