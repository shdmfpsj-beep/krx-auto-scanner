"""Read-only comparison of dated preliminary and verified archived KRX inputs."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
from zipfile import ZipFile

from scanner import CODE, digest_check, load_archives, valid_day

MARKETS = {'KOSPI','KOSDAQ'}
FIELDS = ('open','high','low','close','turnover_krw')


def reconcile(prelim, official, date):
    """Inputs are date-tagged maps; never join the previous available session."""
    if not valid_day(date) or prelim['asof']!=date or official['asof']!=date:
        raise ValueError('EXACT_SESSION_REQUIRED')
    left,right = prelim['rows'],official['rows']
    out={m:Counter() for m in sorted(MARKETS)}
    for k in left.keys()|right.keys():
        a,b=left.get(k),right.get(k)
        if a is not None and b is not None and a[0]!=b[0]:
            out[a[0]]['preliminary_market_conflict']+=1
            out[b[0]]['official_market_conflict']+=1
            continue
        c=out[a[0] if a is not None else b[0]]
        if a is None:
            c['official_only']+=1
        elif b is None:
            c['preliminary_only']+=1
        else:
            c['matched_market_and_code']+=1
            if a==b:
                c['all_five_values_match']+=1
            else:
                c['any_value_difference']+=1
                for j,key in enumerate(FIELDS,1):
                    if a[j]!=b[j]:
                        c[key+'_difference']+=1
    return {'role':'READ_ONLY_SOURCE_COMPARISON_NOT_NEXTGEN_SELECTION','asof':date,
            'market_counts':{m:dict(v) for m,v in out.items()},
            'trade_approved':False,'live_selection_changed':False,'delivery_enabled':False}


def exact_nonnegative_integer(value):
    # The current producer serializes integer-valued KRW fields as floats.
    if type(value) is int and value>=0:
        return value
    if (type(value) is float and math.isfinite(value) and 0<=value<2**53
            and value.is_integer()):
        return int(value)
    raise ValueError('INVALID_PRELIMINARY_NUMERIC_TYPE')


def preliminary(path,digest,date):
    digest_check(path,digest)
    iso=f'{date[:4]}-{date[4:6]}-{date[6:]}'
    with ZipFile(path) as z:
        if len(z.namelist())!=len(set(z.namelist())):
            raise ValueError('DUPLICATE_PRELIMINARY_ARCHIVE_MEMBER')
        p=json.loads(z.read('live-prefetch/prefetch.json'))
        data=json.loads(z.read('live-prefetch/normalized_market.json'))
        final=json.loads(z.read('final-status.json'))
    if any(x.get('asof')!=iso for x in (p,data,final)):
        raise ValueError('EXACT_SESSION_REQUIRED')
    if (p.get('provider')!='FDR_DATED_CSV' or final.get('prefetch_status')!='PREFETCHED_RESEARCH_ONLY'
            or final.get('buy_approved') is not False or
            p.get('normalized_rows_sha256')!=data.get('normalized_rows_sha256') or
            final.get('rows')!=len(data['rows'])):
        raise ValueError('NOT_PINNED_PRELIMINARY_CONTEXT')
    rows={}; seen=set()
    for r in data['rows']:
        k,m=r['ticker'],r['market']
        if not isinstance(k,str) or not CODE.fullmatch(k) or k in seen or m not in MARKETS or r.get('asof')!=iso:
            raise ValueError('INVALID_PRELIMINARY_ROW_IDENTITY')
        seen.add(k)
        o,h,l,c,v=[exact_nonnegative_integer(r[k]) for k in FIELDS]
        if 0<l<=min(o,c)<=max(o,c)<=h and v>0:
            rows[k]=(m,o,h,l,c,v)
    if not rows:
        raise ValueError('NO_COMPARABLE_PRELIMINARY_BARS')
    return {'asof':date,'rows':rows}


def archived(path,digest,date):
    frame,days,bars,_=load_archives([(path,digest)])
    if date not in days:
        raise ValueError('EXACT_SESSION_REQUIRED')
    rows={}
    for v in frame[frame.day==date].itertuples(index=False):
        b=bars[date,v.code]
        rows[v.code]=(v.market,b.o,b.h,b.l,b.c,int(v.turn))
    return {'asof':date,'rows':rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--asof',required=True)
    p.add_argument('--preliminary',required=True,nargs=2)
    p.add_argument('--official-archive',required=True,nargs=2)
    a=p.parse_args()
    if not valid_day(a.asof):
        raise ValueError('EXACT_SESSION_REQUIRED')
    f,h=a.preliminary
    g,k=a.official_archive
    result=reconcile(preliminary(Path(f),h,a.asof),archived(Path(g),k,a.asof),a.asof)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
