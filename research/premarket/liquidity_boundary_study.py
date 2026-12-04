"""Audit the research-only turnover floor without changing it or issuing picks."""

import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

from attention_context import LIQUIDITY_RESEARCH_FLOOR, metrics_for_date
from combined_discovery import ATTENTION, admission_block, assess_geometry
from direction_context import benchmark_window
from research_replay import native_status
from scanner import digest_check, load_archives


def comparison_bucket(a, relative):
    if a.get('data')!='OBSERVED' or a.get('flag') not in ATTENTION:
        return None
    if not (relative and relative['positive_and_top_quartile']):
        return None
    median_turn=a['prior20_median_daily_turnover_krw']
    return ('OBSERVATIONAL_LOWER_BAND' if 1_000_000_000<=median_turn<LIQUIDITY_RESEARCH_FLOOR
            else 'CURRENT_RESEARCH_BAND' if median_turn>=LIQUIDITY_RESEARCH_FLOOR
            else None)


def study(archive_specs,native,expected,asof):
    digest_check(native,expected)
    native_status(native,asof)
    f,d,b,_=load_archives(archive_specs)
    if asof not in d or d.index(asof)<59:
        raise ValueError('MISSING_FULL_CAUSAL_RAW_WINDOW')
    days=d[d.index(asof)-59:d.index(asof)+1]
    a=metrics_for_date(f,d,asof)
    _,s=benchmark_window(f,d,asof)
    result=Counter()
    with ZipFile(native) as z, z.open('nextgen_full_market.jsonl') as lines:
        pool=json.loads(z.read('qualified_chart_pool.json'))
        dup=json.loads(z.read('duplicate_signal_audit.json'))
        if pool['asof']!=asof or dup['sessions']!=20:
            raise ValueError('MISMATCHED_POOL_OR_DUPLICATE_SNAPSHOT')
        pool_codes={x['code'] for x in pool['candidates']}
        blocked=set(dup['blocked_codes'])
        seen=set()
        for line in lines:
            r=json.loads(line)
            code=r['code']
            if code in seen or r['asof']!=asof:
                raise ValueError('MISMATCHED_FULL_MARKET_SNAPSHOT')
            seen.add(code)
            if admission_block(r,code in pool_codes,code in blocked) is not None:
                continue
            if code not in a or a[code][:2]!=(r['market'],(r.get('metrics') or {}).get('close')):
                continue
            bucket=comparison_bucket(a[code][2],s.get(code))
            if bucket:
                result[bucket]+=1
                if assess_geometry(r,days,b,a[code][1]) is not None:
                    result[bucket+'_WITH_CONFIRMED_BAND']+=1
        if not pool_codes<=seen or not seen:
            raise ValueError('INCOMPLETE_FULL_MARKET_SNAPSHOT')
    return {'asof':asof,'counts':dict(result),'role':'AGGREGATE_ONLY_NO_ADMISSION_CHANGES'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',action='append',nargs=2,required=True)
    p.add_argument('--asof',required=True)
    p.add_argument('--native',nargs=2,required=True)
    a=p.parse_args()
    print(json.dumps(study([(Path(f),s) for f,s in a.archive],Path(a.native[0]),a.native[1],a.asof)))


if __name__=='__main__':
    main()
