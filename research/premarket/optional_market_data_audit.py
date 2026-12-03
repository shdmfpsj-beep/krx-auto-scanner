#!/usr/bin/env python3
"""Audit actual KRX archive fields; validate provenance envelopes, never infer sector/flow."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, time
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from scanner import CODE, INPUT, MARKETS, digest_check, valid_day

SCHEMA='NEXTGEN_OPTIONAL_MARKET_DATA_AUDIT_V1'
ENVELOPE='OPTIONAL_KRX_CAPTURE_ENVELOPE_V1'
KST=ZoneInfo('Asia/Seoul')
SECTOR_NAMES={'INDUSTRY_CODE','INDUSTRY_NAME','SECTOR_CODE','SECTOR_NAME','IDX_IND_NM','IDX_IND_CD'}
FLOW_NAMES={'FRGN_NETBUY_AMT','INST_NETBUY_AMT','INVESTOR_TYPE','FOREIGN_NET_BUY_KRW','INSTITUTION_NET_BUY_KRW'}


def corpus_fields(path, sha):
    digest=digest_check(path,sha)
    names=set()
    rows_by_market=Counter()
    by_market_day=defaultdict(set)
    observed_sessions=set()
    with ZipFile(path) as z:
        if len(z.namelist())!=len(set(z.namelist())):
            raise ValueError('DUPLICATE_ARCHIVE_MEMBERS')
        for m in z.infolist():
            ident=INPUT.fullmatch(m.filename)
            if not ident:
                continue
            market,day=MARKETS[ident[1]],ident[2]
            if not valid_day(day) or m.file_size>12*1024*1024:
                raise ValueError('INVALID_KRX_ARCHIVE_MEMBER')
            block=json.loads(z.read(m))['OutBlock_1']
            if not isinstance(block,list) or not block:
                raise ValueError('MISSING_KRX_MARKET_ROWS')
            for row in block:
                if not isinstance(row,dict) or row.get('BAS_DD')!=day or row.get('MKT_NM')!=market:
                    raise ValueError('WRONG_KRX_ROW_PROVENANCE')
                names.update(row)
                rows_by_market[market]+=1
            observed_sessions.add(day)
            by_market_day[day].add(market)
    if not observed_sessions or not all(markets==set(MARKETS.values()) for markets in by_market_day.values()):
        raise ValueError('NEEDS_PAIRED_KRX_SESSIONS')
    return {'archive_sha256':digest,'first_session':min(observed_sessions),'last_session':max(observed_sessions),
            'sessions':len(observed_sessions),'rows_by_market':dict(rows_by_market),'fields':sorted(names),
            'industry_field_names_seen_not_verified':sorted(names&SECTOR_NAMES),
            'investor_field_names_seen_not_verified':sorted(names&FLOW_NAMES),
            'listing_division_present_but_not_industry':'SECT_TP_NM' in names}


def timestamp(x):
    d=datetime.fromisoformat(x)
    if d.utcoffset() is None:
        raise ValueError('AWARE_CAPTURE_OR_CUTOFF_TIMESTAMP_REQUIRED')
    return d.astimezone(KST)


def provenance_preflight(meta, payload_path, expected_sha, session_close, decision_cutoff, kind, asof, code, market):
    """Only check provenance consistency; this isn't a cryptographic proof of capture time.

    A trusted authorized contemporaneous collector must separately vouch for supplied
    metadata and raw interpretation. No market value is parsed or emitted here.
    """
    if meta.get('schema')!=ENVELOPE or meta.get('kind')!=kind:
        raise ValueError('OPTIONAL_CAPTURE_SCHEMA_OR_KIND_MISMATCH')
    if not valid_day(asof) or not CODE.fullmatch(code) or market not in MARKETS.values():
        raise ValueError('INVALID_EXPECTED_MARKET_KEY')
    if (meta.get('session'),meta.get('code'),meta.get('market'))!=(asof,code,market):
        raise ValueError('OPTIONAL_CAPTURE_ASOF_OR_SYMBOL_MISMATCH')
    src=urlsplit(meta['source_url'])
    if (src.scheme!='https' or src.netloc!='data.krx.co.kr' or src.fragment
            or src.path!='/contents/MDC/MDI/outerLoader/index.cmd'):
        raise ValueError('UNAPPROVED_SOURCE_LOCATOR')
    query=parse_qs(src.query,strict_parsing=True)
    # Investor flow must be instrument-level, not the market-wide menu.
    if kind=='INVESTOR_FLOW':
        if (query!={'screenId':['MDCSTAT023']} or meta.get('basis')!='DAILY_NET_VALUE_KRW'
                or meta.get('session_scope') not in ('REGULAR_SESSION_ONLY','FINAL_WITH_AFTER_HOURS')):
            raise ValueError('INVESTOR_SCOPE_OR_UNIT_UNVERIFIED')
    elif kind=='INDUSTRY_CLASSIFICATION':
        # Official overview names the menu but we have not verified selectable date
        # semantics/screen identity; do not enable an industry input adapter yet.
        raise ValueError('INDUSTRY_SOURCE_DATE_SEMANTICS_UNVERIFIED')
    else:
        raise ValueError('UNKNOWN_OPTIONAL_DATA_KIND')
    if meta.get('capture_mode')!='CONTEMPORANEOUS_SOURCE_CAPTURE' or meta.get('raw_sha256')!=expected_sha:
        raise ValueError('NO_INDEPENDENT_CONTEMPORANEOUS_CAPTURE')
    capture=timestamp(meta['observed_at'])
    cutoff=timestamp(decision_cutoff)
    close=timestamp(session_close)
    session_date=datetime.strptime(asof,'%Y%m%d').date()
    # An observed after-close report cannot be evaluated before the stated cutoff.
    if close.date()!=session_date or capture<close or capture>cutoff:
        raise ValueError('OPTIONAL_CAPTURE_OUTSIDE_ALLOWED_WINDOW')
    # KRX's ordinary schedule is a minimum guard for the final after-hours
    # figure, not proof of release, especially on exceptional trading days.
    if (meta['session_scope']=='FINAL_WITH_AFTER_HOURS'
            and capture<datetime.combine(session_date,time(20),KST)):
        raise ValueError('FINAL_SCOPE_CAPTURE_PREDATES_KRX_EXPECTED_RELEASE_WINDOW')
    return {'raw_sha256':digest_check(payload_path,expected_sha),
            'state':'PROVENANCE_FORMAT_ONLY_NO_PARSED_VALUE','session':asof,
            'code':code,'market':market,'observed_at':capture.isoformat(),
            'declared_session_scope':meta['session_scope'],
            'market_context_used_for_selection':False}


def run(specs):
    corpus=[corpus_fields(p,digest) for p,digest in specs]
    return {'schema':SCHEMA,'price_archives':corpus,
            'industry':'NOT_VERIFIED_POINT_IN_TIME','investor_net_flow':'NOT_VERIFIED_POINT_IN_TIME',
            'missing_is_zero':False,'selection_modified':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,action='append',required=True)
    a=p.parse_args()
    print(json.dumps(run([(Path(file),sha) for file,sha in a.archive]),ensure_ascii=False))


if __name__=='__main__':
    main()
