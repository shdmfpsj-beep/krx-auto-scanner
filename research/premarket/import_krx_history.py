#!/usr/bin/env python3
"""Verify and adapt official C3 120-session history to the scanner ZIP schema."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from scanner import CODE, REQUIRED, digest_check, valid_day

SCHEMA='C3_KRX_OFFICIAL_120_RESEARCH_V1'
MARKET={'KOSPI':'stk','KOSDAQ':'ksq'}


def adapt(source, expected, output):
    original_sha=digest_check(source,expected)
    with ZipFile(source) as z:
        members=('manifest.json','official_120_sessions.csv.gz')
        if any(z.namelist().count(f)!=1 for f in members):
            raise ValueError('HISTORY_MEMBERS_MISSING_OR_DUPLICATED')
        if z.getinfo(members[0]).file_size>1_000_000 or z.getinfo(members[1]).file_size>80_000_000:
            raise ValueError('HISTORY_MEMBER_TOO_LARGE')
        m=json.loads(z.read(members[0]))
        raw=z.read(members[1])
    if (m.get('schema')!=SCHEMA or m.get('source')!='KRX_OPEN_API_DIRECT' or
        m.get('status')!='COMPLETE_120_OFFICIAL_SESSIONS' or m.get('matched_sessions')!=120 or
        not isinstance(m.get('rows'),int) or not 1<=m['rows']<=1_000_000):
        raise ValueError('HISTORY_MANIFEST_NOT_COMPLETE')
    if hashlib.sha256(raw).hexdigest()!=m.get('csv_gz_sha256'):
        raise ValueError('HISTORY_CSV_DIGEST_MISMATCH')
    sessions={x['date']:x for x in m['dates']}
    if len(m['dates'])!=120 or len(sessions)!=120 or not all(map(valid_day,sessions)):
        raise ValueError('HISTORY_DATE_SET_INVALID')
    groups=defaultdict(dict)
    total=0
    with gzip.open(io.BytesIO(raw),'rt',encoding='utf-8',newline='') as f:
        reader=csv.DictReader(f)
        expected_cols=REQUIRED-{'BAS_DD'}|{'session','market'}
        if not expected_cols.issubset(reader.fieldnames or []):
            raise ValueError('HISTORY_CSV_COLUMNS_MISSING')
        for r in reader:
            d,market,code=r['session'],r['market'],r['ISU_CD']
            total+=1
            if (total>m['rows'] or d not in sessions or market not in MARKET or market!=r['MKT_NM'] or
                not CODE.fullmatch(code) or code in groups[d,market] or
                any(r.get(k) is None for k in expected_cols)):
                raise ValueError('HISTORY_CSV_IDENTITY_OR_ROW_MISMATCH')
            groups[d,market][code]={k:(d if k=='BAS_DD' else r[k]) for k in sorted(REQUIRED)}
    if total!=m['rows'] or any(len(groups[d,market])!=sessions[d][market] or len(groups[d,market])<floor
            for d in sessions for market,floor in [('KOSPI',500),('KOSDAQ',800)]):
        raise ValueError('HISTORY_MARKET_COUNT_MISMATCH')
    provenance={'schema':'C3_PREMARKET_ADAPTED_ARCHIVE_V1','source_sha256':original_sha,
                'csv_sha256':m['csv_gz_sha256'],'first':min(sessions),'last':max(sessions),
                'sessions':120,'rows':total}
    def write(z,name,value):
        info=ZipInfo(name)
        z.writestr(info,json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False),compress_type=ZIP_DEFLATED)
    with ZipFile(output,'x') as z:
        write(z,'price_provenance.json',provenance)
        for d,market in sorted(groups):
            write(z,f'krx_source/{MARKET[market]}_bydd_trd_{d}.json',
                  {'OutBlock_1':[groups[d,market][c] for c in sorted(groups[d,market])]})
    with output.open('rb') as f:
        return provenance|{'adapted_sha256':hashlib.file_digest(f,'sha256').hexdigest()}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('sha256')
    p.add_argument('output',type=Path)
    a=p.parse_args()
    print(json.dumps(adapt(a.source,a.sha256,a.output)))
