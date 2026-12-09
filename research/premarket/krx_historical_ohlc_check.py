"""Compare price fields only to an independently collected historical MDCSTAT015 export.

This diagnostic does not attest authenticity of the manually acquired export,
grant scope/issuer clearance, or feed a ranking or production route.
"""
import argparse
import csv
from datetime import date, datetime, time
from hashlib import file_digest
import json
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from evidence_pin import verify_native_evidence

PRICE = ('open', 'high', 'low', 'close')
NATIVE = ('TDD_OPNPRC', 'TDD_HGPRC', 'TDD_LWPRC', 'TDD_CLSPRC')
BOARDS = {'KOSPI':'stk', 'KOSDAQ':'ksq'}
KST = ZoneInfo('Asia/Seoul')
HEADER = ('session', 'market', 'code', *PRICE)


def digest(path):
    with Path(path).open('rb') as source:
        return file_digest(source, 'sha256').hexdigest()


def price_row(values):
    p = tuple(int(v.replace(',', '')) for v in values)
    if p[:3] == (0, 0, 0) and p[3] >= 0:
        return None  # No executable OHLC; a carried close is not scope evidence.
    if min(p) <= 0 or not p[2] <= min(p[0],p[3]) <= max(p[0],p[3]) <= p[1]:
        raise ValueError('INVALID_OHLC')
    return p


def add(rows, market, code, ohlc):
    key = market, code
    if (market not in BOARDS or len(code) != 6 or not code.isascii()
            or not code.isalnum() or key in rows):
        raise ValueError('UNKNOWN_OR_DUPLICATE_ISSUE')
    rows[key] = price_row(ohlc)


def load_comparison(path, raw_export, expected_sha, asof, source_stamp, entry_day):
    if digest(raw_export) != expected_sha:
        raise ValueError('HISTORICAL_EXPORT_DIGEST_MISMATCH')
    ts = datetime.fromisoformat(source_stamp)
    if ts.utcoffset() is None or ts < datetime.combine(entry_day, time(8), KST):
        raise ValueError('AFTER_0800_HISTORICAL_EXPORT_REQUIRED')
    rows = {}
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        source = csv.DictReader(f)
        if tuple(source.fieldnames or ()) != HEADER:
            raise ValueError('INVALID_HISTORICAL_EXPORT_HEADERS')
        for rec in source:
            if rec['session'] != asof or None in rec or None in rec.values():
                raise ValueError('HISTORICAL_EXPORT_DATE_OR_WIDTH_MISMATCH')
            add(rows,rec['market'],rec['code'],[rec[k] for k in PRICE])
    return rows


def comparison(asof,native_path,native_sha,quotes_path,export_raw,export_sha,stamp):
    if quotes_path.resolve() == export_raw.resolve():
        raise ValueError('RAW_EXPORT_AND_NORMALIZED_MUST_BE_SEPARATE')
    verify_native_evidence(native_path,native_sha,asof)
    with ZipFile(native_path) as z:
        receipt = json.loads(z.read('receipt.json'))
        entry = date.fromisoformat(receipt['session_policy']['entry_session'])
        if receipt['session_policy']['asof'] != asof or entry <= date.fromisoformat(asof):
            raise ValueError('INVALID_NATIVE_SESSION')
        native = {}
        for market, tag in BOARDS.items():
            rows = json.loads(z.read(f'krx_source/{tag}_bydd_trd_{asof}.json'))['OutBlock_1']
            for rec in rows:
                if rec['BAS_DD'] != asof or rec['MKT_NM'] != market:
                    raise ValueError('NATIVE_BOARD_DATE_MISMATCH')
                add(native,market,rec['ISU_CD'],[rec[k] for k in NATIVE])
    other = load_comparison(quotes_path,export_raw,export_sha,asof,stamp,entry)
    return reconcile(asof,native,other) | {'native_sha256':native_sha,
            'historical_export_sha256':export_sha,'normalized_sha256':digest(quotes_path),
            'historical_export_observed_at':stamp}


def reconcile(asof,native,other):
    common = native.keys() & other.keys()
    nontrading = {k for k in common if native[k] is None and other[k] is None}
    diff = [list(k) for k in sorted(common) if native[k] != other[k]]
    missing = [list(k) for k in sorted(native.keys()-other.keys())]
    extra = [list(k) for k in sorted(other.keys()-native.keys())]
    complete = bool(common - nontrading) and not (missing or extra or diff) and {k[0] for k in common - nontrading} == set(BOARDS)
    return {'asof':asof,'source_claim':'MDCSTAT015_HISTORICAL_OHLC_COMPARISON',
            'state':'VALUES_MATCH_EXPORT' if complete else 'REVIEW_REQUIRED',
            'matched_rows':len(common)-len(diff)-len(nontrading),
            'native_no_executable_ohlc':sum(v is None for v in native.values()),
            'both_no_executable_ohlc':len(nontrading),'mismatches':diff,'missing_keys':missing,
            'extra_keys':extra,'regular_session_certified':False,
            'corporate_actions_certified':False,'turnover_scope':'NOT_COMPARED',
            'trade_approved':False,'live_delivery':False}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('asof')
    for name in ('native_path','quotes_path','export_raw'):
        p.add_argument('--'+name.replace('_','-'),type=Path,required=True)
    for name in ('native_sha','export_sha','stamp'):
        p.add_argument('--'+name.replace('_','-'),required=True)
    print(json.dumps(comparison(**vars(p.parse_args())), ensure_ascii=False,indent=2))
