"""Compare overlapping V18 research observations; never attest regular-session or rights scope."""
import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from evidence_pin import verify_native_evidence
from scanner import digest_check
from swing_core_finance import day, indexed, read

FIELDS = {'Open':'TDD_OPNPRC','High':'TDD_HGPRC','Low':'TDD_LWPRC','Close':'TDD_CLSPRC',
          'Volume':'ACC_TRDVOL','TurnoverKRW':'ACC_TRDVAL'}


def integer(text):
    try:
        d=Decimal(text.replace(',',''))
        if not d.is_finite() or d<0 or d!=d.to_integral_value():
            raise ValueError('NO_EXACT_NONNEGATIVE_INTEGER')
        return int(d)
    except (InvalidOperation,AttributeError):
        raise ValueError('NO_EXACT_NONNEGATIVE_INTEGER') from None


def match(board,native,secondary,asof):
    l=indexed(native,'ISU_CD')
    r=indexed(secondary,'ticker')
    if (any(x['BAS_DD']!=asof or x['MKT_NM']!=board for x in l.values())
            or any(x['Date']!=day(asof).isoformat() for x in r.values())):
        raise ValueError('BOARD_OR_DATE_MISMATCH')
    shared=l.keys()&r.keys()
    delta=Counter()
    differences=0
    for code in sorted(shared):
        fields=[a for a,b in FIELDS.items() if integer(l[code][b])!=integer(r[code][a])]
        delta.update(fields)
        differences+=bool(fields)
    return {'native':len(l),'secondary':len(r),'paired':len(shared),'native_only':len(l.keys()-r.keys()),
            'secondary_only':len(r.keys()-l.keys()),'different_tickers':differences,
            'differences_by_field':dict(delta),
            'equal':bool(shared) and shared==l.keys()==r.keys() and not delta}


def csv_bytes(z,name,budget=12_000_000):
    entry=z.getinfo(name)
    if entry.file_size>budget:
        raise ValueError('CSV_TOO_LARGE')
    raw=z.read(entry)
    return raw,list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline='')))


def proof(native,native_sha,secondary,sha,asof):
    verify_native_evidence(native,native_sha,asof)
    digest_check(secondary,sha)
    when=day(asof).isoformat()
    with ZipFile(native) as n,ZipFile(secondary) as z:
        if len(z.namelist())!=len(set(z.namelist())):
            raise ValueError('AMBIGUOUS_ZIP_MEMBERS')
        _,pins=csv_bytes(z,'checksums.csv')
        members={}
        for row in pins:
            if row['path'] in members:
                raise ValueError('DUPLICATE_CHECKSUM_MEMBER')
            members[row['path']]=row
        status=read(z,'diagnostics/collection_status.json')
        requests=status['requests']
        boards={}
        for market,tag in (('KOSPI','stk'),('KOSDAQ','ksq')):
            coverage=[r for r in requests if r['dataset']=='prices' and r['date']==when and r['scope']==market]
            m=f'market/daily_prices/{market}/{when}.csv'
            csvbody,rows=csv_bytes(z,m)
            pin=members[m]
            if (len(coverage)!=1 or coverage[0]['status']!='OK' or coverage[0]['rows']!=len(rows)
                    or len(csvbody)!=int(pin['bytes']) or hashlib.sha256(csvbody).hexdigest()!=pin['sha256']):
                raise ValueError('V18_PRICE_REQUEST_OR_MEMBER_NOT_VERIFIED')
            boards[market]=match(market,read(n,f'krx_source/{tag}_bydd_trd_{asof}.json')['OutBlock_1'],rows,asof)
        check=status['datasets']
    return {'asof':asof,'same_daily_values':all(b['equal'] for b in boards.values()),
            'boards':boards,'paired_fields_compared':len(FIELDS)*sum(x['paired'] for x in boards.values()),
            'price_scope':check['price_ohlc_integrity']['source_basis'],
            'sector_scope':check['holdings']['scope'],'v14_recovery':check['v14_recovery']['status'],
            'purpose':'INDEPENDENT_COLLECTION_PATH_NOT_INDEPENDENT_UPSTREAM',
            'certifies_regular_session':False,'certifies_corporate_actions':False,
            'certifies_listing_restrictions':False,'authorizes_sector_rank':False,'trade_approved':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',nargs=2,required=True)
    p.add_argument('--v18',nargs=2,required=True)
    p.add_argument('--asof',required=True)
    p.add_argument('--out',type=Path,required=True)
    x=p.parse_args()
    r=proof(Path(x.native[0]),x.native[1],Path(x.v18[0]),x.v18[1],x.asof)
    with x.out.open('x',encoding='utf-8') as f:
        json.dump(r,f,indent=2)


if __name__=='__main__':
    main()
