#!/usr/bin/env python3
"""Offline reproduction of the archived C3 2026-11-25/26/27 technical pool.
Does not reproduce geometry scoring, finance, notifications, actual admission or orders.
"""
import argparse
import hashlib
import json
import math
import re
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

KNOWN_LEGACY_DATES = {'20261125','20261126','20261127'}
RAW = re.compile(r'krx_source/(stk|ksq)_bydd_trd_(\d{8})\.json\Z')
CODE = re.compile(r'[A-Z0-9]{6}\Z')
MARKET = {'stk':'KOSPI','ksq':'KOSDAQ'}
MIN_ROWS = {'stk':500,'ksq':800}
BIO = ('제약','바이오','파마','약품','신약','생명과학','메디','셀트리온')
OHLCV = ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')


def checked_digest(path, expected):
    with path.open('rb') as f:
        digest = hashlib.file_digest(f,'sha256').hexdigest()
    if not re.fullmatch('[a-f0-9]{64}',expected) or digest != expected:
        raise ValueError('SOURCE_SHA256_MISMATCH')
    return digest


def parse_bars(block, date):
    for r in block:
        code = str(r.get('ISU_CD','')).strip()
        reported = str(r.get('BAS_DD','') or '').strip().replace('-','')
        if reported and reported != date:
            raise ValueError('ROW_DATE_MISMATCH')
        try:
            o,h,l,c,v,t = (float(str(r.get(k)).replace(',','').strip()) for k in OHLCV)
        except (TypeError,ValueError):
            continue
        if (not CODE.fullmatch(code) or not all(math.isfinite(x) and x>0 for x in (o,h,l,c,v,t))
                or l>min(o,c) or h<max(o,c)):
            continue
        name = r.get('ISU_NM')
        if not isinstance(name,str) or not name.strip():
            raise ValueError('VALID_ROW_NAME_MISSING')
        yield code,name.strip(),(c,h,l,v,t)


def accepted_sessions(blocks, first, last, minimum=MIN_ROWS):
    valid = []
    for date in sorted(blocks):
        if not first<=date<=last:
            continue
        datetime.strptime(date,'%Y%m%d')
        stem = blocks[date]
        if set(stem)!={'stk','ksq'}:
            raise ValueError('ONE_RESPONSE_MISSING_'+date)
        if not stem['stk'] and not stem['ksq']:
            continue
        if not stem['stk'] or not stem['ksq']:
            raise ValueError('PARTIAL_MARKET_'+date)
        if any(len(stem[k])<minimum[k] for k in ('stk','ksq')):
            raise ValueError('MARKET_COVERAGE_TOO_SMALL_'+date)
        valid.append(date)
    if len(valid)!=60 or valid[0]!=first or valid[-1]!=last:
        raise ValueError('RECEIPT_EXPECTS_60_MATCHED_SESSIONS')
    return valid


def candidate_keys(artifact):
    rows=[(row['market'],str(row['code'])) for row in artifact['candidates']]
    if len(rows)!=len(set(rows)) or any(
        market not in MARKET.values() or not CODE.fullmatch(code) for market,code in rows
    ):
        raise ValueError('INVALID_ARCHIVED_CANDIDATE_KEYS')
    return set(rows)


def resolve_stages(prefilter, postfilter, dedup):
    detected = candidate_keys(prefilter)
    remaining = candidate_keys(postfilter)
    blocked = set(dedup['blocked_codes'])
    if dedup['sessions']!=20 or any(not CODE.fullmatch(code) for code in blocked):
        raise ValueError('INVALID_ARCHIVED_DEDUP_LEDGER')
    if (postfilter['technical_candidate_count']!=len(detected)
            or remaining!={k for k in detected if k[1] not in blocked}):
        raise ValueError('ARCHIVED_TECHNICAL_STAGE_MISMATCH')
    return detected,remaining


def load_run(path, expected, asof):
    digest = checked_digest(path, expected)
    with ZipFile(path) as z:
        if len(z.namelist())!=len(set(z.namelist())):
            raise ValueError('DUPLICATE_ARCHIVE_MEMBER')
        receipt = json.loads(z.read('receipt.json'))
        saved = json.loads(z.read('entry_geometry_audit.json'))
        qualified = json.loads(z.read('qualified_chart_pool.json'))
        dup = json.loads(z.read('duplicate_signal_audit.json'))
        source = receipt['source_integrity']
        first,last,n = (source[k] for k in ('first_session','last_session','session_count'))
        if (asof not in KNOWN_LEGACY_DATES or asof!=last or n!=60
            or receipt.get('session_policy',{}).get('asof')!=asof or saved.get('asof')!=asof
            or qualified.get('asof')!=asof
            or any(x.startswith('nextgen_full_market') for x in z.namelist())):
            raise ValueError('UNVERIFIED_LEGACY_RUN_OR_ASOF')
        blocks=defaultdict(dict)
        for m in z.infolist():
            match=RAW.fullmatch(m.filename)
            if not match:
                continue
            ep,day=match.groups()
            if first<=day<=last:
                if m.file_size>12*1024*1024+1:
                    raise ValueError('RAW_TOO_LARGE')
                rows=json.loads(z.read(m))['OutBlock_1']
                if type(rows) is not list:
                    raise ValueError('RAW_ROWS_NOT_LIST')
                blocks[day][ep]=rows
        days=accepted_sessions(blocks,first,last)
        names={}
        data=defaultdict(dict)
        for day in reversed(days):
            for ep,rows in blocks[day].items():
                for code,name,bar in parse_bars(rows,day):
                    key = MARKET[ep],code
                    if day in data[key]:
                        raise ValueError('DUPLICATE_VALID_TICKER')
                    data[key][day]=bar
                    names.setdefault(key,name)
    archived, remaining = resolve_stages(qualified,saved,dup)
    return digest,days,data,names,archived,remaining


def technical_flags(a, med, name):
    c=[b[0] for b in a]
    last=c[-1]
    ma5=statistics.mean(c[-5:])
    ma20=statistics.mean(c[-20:])
    ma60=statistics.mean(c)
    r20=last/c[-21]-1
    val=statistics.mean(x[4] for x in a[-20:])
    rvol=a[-1][3]/statistics.mean(x[3] for x in a[-21:-1])
    dist=last/ma20-1
    risk=1-min(x[2] for x in a[-10:])/last
    return [k for k,pass_ in {
        'BIO_NAME': not any(v in name for v in BIO),
        'TURNOVER': val>=1e9,'MA_ALIGNMENT':ma5>=ma20>=ma60,'CLOSE_VS_MA20':last>=ma20,
        'RETURN20':.02<=r20<=.35,'RELATIVE_STRENGTH':r20-med>0,
        'MA20_DISTANCE':-.01<=dist<=.08,'LOW10_DISTANCE':.01<=risk<=.08,
        'RELATIVE_VOLUME':.4<=rvol<=4,
    }.items() if not pass_]


def analyze(days, bars, names):
    bench=defaultdict(list)
    eligible={}
    flags={}
    for key,s in bars.items():
        if not all(d in s for d in days):
            flags[key]=['INCOMPLETE_60_SESSION_SERIES']
            continue
        seq=[s[d] for d in days]
        c=[a[0] for a in seq]
        if any(abs(c[j]/c[j-1]-1)>.35 for j in range(1,len(c))):
            flags[key]=['PRICE_STEP_OVER_35PCT']
            continue
        eligible[key]=seq
        bench[key[0]].append(c[-1]/c[-21]-1)
    med={k:statistics.median(v) for k,v in bench.items() if len(v)>=100}
    if set(med)!={'KOSPI','KOSDAQ'}:
        raise ValueError('MARKET_BENCHMARK_MISSING')
    for key,seq in eligible.items():
        flags[key]=technical_flags(seq,med[key[0]],names[key])
    selected={key for key,why in flags.items() if not why}
    return selected,flags


def run(path, expected, asof, cases=()):
    digest,days,bars,names,archived,remaining=load_run(path,expected,asof)
    reproduced,flags=analyze(days,bars,names)
    if archived!=reproduced:
        raise ValueError(f'TECHNICAL_POOL_MISMATCH missing={len(archived-reproduced)} extra={len(reproduced-archived)}')
    return {'schema':'AUDITED_LEGACY_TECHNICAL_POOL_ONLY_V1','archive_sha256':digest,
            'first_session':days[0],'last_session':asof,'sessions':len(days),
            'original_count':len(archived),'exact_matches':len(archived&reproduced),
            'archived_count_after_duplicate_filter':len(remaining),
            'case_diagnostics':[{'market':k[0],'code':k[1],'valid_observations':len(bars[k]),'flags':f}
                                for k,f in sorted(flags.items()) if k[1] in cases]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('sha256')
    p.add_argument('asof')
    p.add_argument('--case',action='append',default=[])
    a=p.parse_args()
    print(json.dumps(run(a.archive,a.sha256,a.asof,a.case),ensure_ascii=False))


if __name__=='__main__':
    main()
