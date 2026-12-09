"""Compare price fields only to an independently collected historical MDCSTAT015 export.

This diagnostic does not attest authenticity of the manually acquired export,
grant scope/issuer clearance, or feed a ranking or production route.
"""
import argparse
from io import StringIO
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
HEADER = ('종목코드', '종목명', '시장구분', '소속부', '종가', '대비', '등락률',
          '시가', '고가', '저가', '거래량', '거래대금', '시가총액', '상장주식수')
REQUIRED_MARKETPLACE_COLUMNS = {'종목코드', '시장구분', '시가', '고가', '저가', '종가'}
MARKETPLACE_PRICE = ('시가', '고가', '저가', '종가')
SCREEN_URL = ('https://data.krx.co.kr/contents/MDC/MDI/outerLoader/'
              'index.cmd?screenId=MDCSTAT015')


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


def load_comparison(raw_export, expected_sha, asof, entry_day, capture_record, capture_sha):
    # Check and parse the *same bytes*. A second user-normalized file is not evidence.
    raw = Path(raw_export).read_bytes()
    from hashlib import sha256
    if sha256(raw).hexdigest() != expected_sha:
        raise ValueError('HISTORICAL_EXPORT_DIGEST_MISMATCH')
    capture = Path(capture_record).read_bytes()
    if sha256(capture).hexdigest() != capture_sha:
        raise ValueError('HISTORICAL_CAPTURE_DIGEST_MISMATCH')
    meta = json.loads(capture)
    if (not isinstance(meta, dict) or meta.get('source_url') != SCREEN_URL
            or meta.get('query_date') != asof or meta.get('query_market') != 'ALL'
            or meta.get('payload_sha256') != expected_sha):
        raise ValueError('HISTORICAL_CAPTURE_QUERY_OR_PAYLOAD_MISMATCH')
    ts = datetime.fromisoformat(meta['observed_at'])
    if ts.utcoffset() is None or ts < datetime.combine(entry_day, time(8), KST):
        raise ValueError('AFTER_0800_HISTORICAL_EXPORT_REQUIRED')
    try:
        csv_text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        csv_text = raw.decode('cp949')
    source = csv.DictReader(StringIO(csv_text, newline=''))
    headers = source.fieldnames or []
    if len(headers) != len(set(headers)) or not REQUIRED_MARKETPLACE_COLUMNS.issubset(headers):
        raise ValueError('INVALID_HISTORICAL_EXPORT_HEADERS')
    rows = {}
    for rec in source:
        if None in rec or None in rec.values():
            raise ValueError('HISTORICAL_EXPORT_WIDTH_MISMATCH')
        # A full All-market export may also include KONEX; this research excludes it.
        if rec['시장구분'] == 'KONEX':
            continue
        # KOSDAQ GLOBAL is a segment of the KOSDAQ market, not a separate board.
        market = 'KOSDAQ' if rec['시장구분'] == 'KOSDAQ GLOBAL' else rec['시장구분']
        add(rows,market,rec['종목코드'],[rec[k] for k in MARKETPLACE_PRICE])
    if not rows:
        raise ValueError('EMPTY_HISTORICAL_EXPORT')
    return rows,meta['observed_at']


def comparison(asof,native_path,native_sha,export_raw,export_sha,capture_record,capture_sha):
    if export_raw.resolve() == capture_record.resolve():
        raise ValueError('RAW_EXPORT_AND_CAPTURE_RECORD_MUST_BE_SEPARATE')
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
    other,stamp = load_comparison(export_raw,export_sha,asof,entry,capture_record,capture_sha)
    return reconcile(asof,native,other) | {'native_sha256':native_sha,
            'historical_export_sha256':export_sha,'capture_record_sha256':capture_sha,
            'capture_record_authenticated':False,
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
    for name in ('native_path','export_raw','capture_record'):
        p.add_argument('--'+name.replace('_','-'),type=Path,required=True)
    for name in ('native_sha','export_sha','capture_sha'):
        p.add_argument('--'+name.replace('_','-'),required=True)
    print(json.dumps(comparison(**vars(p.parse_args())), ensure_ascii=False,indent=2))
