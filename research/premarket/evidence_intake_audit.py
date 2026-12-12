"""Read-only DOTS preflight. Checks a pinned evidence index and archived bytes.
It does not authenticate publisher semantics, issue approval, or run selection.
"""
import argparse
from collections import Counter
from datetime import datetime, date, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

HEX=re.compile(r'[0-9a-f]{64}\Z')
KST=timezone(timedelta(hours=9))
KRX={'data.krx.co.kr','kind.krx.co.kr','data-dbg.krx.co.kr'}
DART={'dart.fss.or.kr','opendart.fss.or.kr'}
GITHUB={'github.com','api.github.com'}
GLOBAL={'KOSPI_REGULAR':KRX,'KOSDAQ_REGULAR':KRX,'RIGHTS_COVERAGE':KRX,'HISTORY_20D':GITHUB}
ISSUER={'HALT':KRX,'MANAGEMENT':KRX,'DELISTING':KRX,'RIGHTS':KRX,
        'AUDIT':DART,'GOING_CONCERN':DART,'CAPITAL_IMPAIRMENT':DART,'INSOLVENCY':DART}


def digest(blob):
    return sha256(blob).hexdigest()


def time(s):
    t=datetime.fromisoformat(s)
    if t.utcoffset() is None:
        raise ValueError('TIMEZONE_REQUIRED')
    return t


def require(ok,why):
    if not ok:
        raise ValueError(why)


def load_pinned(path, expected):
    require(bool(HEX.fullmatch(expected or '')), 'PIN_REQUIRED')
    b=path.read_bytes()
    require(digest(b)==expected,'PIN_MISMATCH')
    return b


def valid_record(rec, expected, asof, cutoff, observed_by, root, hosts, *, plan_through=None):
    if rec is None: return 'MISSING'
    try:
        require(rec['subject']==expected and rec['asof']==asof,'SUBJECT_OR_DATE_MISMATCH')
        require(rec['state'] in ('NO_EVENT_IN_SCOPE','EVENT_ACTIVE','SCOPE_DOCUMENTED'), 'STATE_UNKNOWN')
        u=urlsplit(rec['official_url'])
        require(u.scheme=='https' and u.hostname in hosts and u.username is None and u.password is None
                and u.port in (None,443) and bool(u.path.strip('/')), 'SOURCE_URL')
        pub=time(rec['published_at'])
        captured=time(rec['captured_at'])
        require(pub<=cutoff and pub<=captured<=observed_by,'CUTOFF_OR_CAPTURE')
        # A later download is not vintage proof: pin a separate independently
        # captured publication/version record before accepting it for review.
        if captured>cutoff:
            vintage=rec.get('vintage_sha256') or ''
            require(bool(HEX.fullmatch(vintage)) and vintage!=rec['document_sha256'],'VINTAGE_PROOF_MISSING')
            require(regular_blob(root,vintage),'VINTAGE_BYTES_MISMATCH')
        start=date.fromisoformat(rec['effective_from'])
        through=date.fromisoformat(rec['effective_through'])
        first=date.fromisoformat(asof)
        last=plan_through if plan_through is not None and rec['state']=='EVENT_ACTIVE' else first
        require(start<=through and start<=last and through>=first,'DATE_OUTSIDE_EFFECTIVE_SCOPE')
        if plan_through is not None and rec['state']!='EVENT_ACTIVE':
            require(through>=plan_through,'ENTRY_WINDOW_NOT_COVERED')
        h=rec['document_sha256']
        require(bool(HEX.fullmatch(h)) and regular_blob(root,h),'DOCUMENT_BYTES_MISMATCH')
    except (ValueError,TypeError,KeyError,OSError,AttributeError) as e:
        return e.args[0] if isinstance(e,ValueError) and e.args and e.args[0] in {
            'SUBJECT_OR_DATE_MISMATCH','STATE_UNKNOWN','SOURCE_URL','CUTOFF_OR_CAPTURE',
            'VINTAGE_PROOF_MISSING','VINTAGE_BYTES_MISMATCH','DATE_OUTSIDE_EFFECTIVE_SCOPE',
            'DOCUMENT_BYTES_MISMATCH','TIMEZONE_REQUIRED','ENTRY_WINDOW_NOT_COVERED'} else 'MALFORMED_EVIDENCE'
    return 'ACTIVE_EVENT_REVIEW' if rec['state']=='EVENT_ACTIVE' else 'PRESENT_REVIEW_REQUIRED'


def regular_blob(root,h):
    p=root/h
    return p.is_file() and not p.is_symlink() and p.stat().st_size>0 and digest(p.read_bytes())==h


def audit(d, manifest=None, docs=None):
    asof=date.fromisoformat(d['asof']).isoformat()
    cutoff=datetime.fromisoformat(asof+'T15:30:00+09:00')
    by=time(d['decided_at'])
    require(d['trade_approved'] is False and d['telegram_sends']==0,'NOT_RESEARCH_INPUT')
    require(by>=cutoff and bool(HEX.fullmatch(d['source_sha256'])),'RESULT_SCOPE')
    price_candidates=[r for r in d['candidate_disposition'] if r['price_state'] in ('ENTRY_READY','NEAR_ENTRY')
                      and not r['veto_reasons']]
    require(type(d['signal_active']) is bool,'INVALID_SIGNAL_STATUS')
    active=d['signal_active']
    archive_expiry=time(d['archive_expiry'])
    require(cutoff<archive_expiry and active==(by<archive_expiry),'SIGNAL_STATUS_SCOPE')
    if not active:
        # The engine keeps historical price geometry but clears executable expiry.
        require(all(r['entry_valid_until'] is None for r in price_candidates),'EXPIRED_PLAN_EXPORTED')
        require(d['decision']=='HOLD','EXPIRED_DECISION_NOT_HOLD')
    candidates=price_candidates if active else []
    expected={r['code']:r['geometry_sha256'] for r in candidates}
    require(len(expected)==len(candidates),'DUPLICATE_CANDIDATE')
    trading_categories={'HALT','MANAGEMENT','DELISTING','RIGHTS'}
    expiry_by_issuer={}
    for r in candidates:
        expiry=time(r['entry_valid_until'])
        require(by<expiry<=archive_expiry,'ENTRY_WINDOW_SCOPE')
        expiry_by_issuer[r['code']]=expiry.astimezone(KST).date()
    items={}
    if manifest is not None:
        require(docs is not None and docs.is_dir() and not docs.is_symlink(),'DOCUMENT_DIRECTORY')
        require(manifest['schema']=='DOTS_EVIDENCE_INDEX_V1' and manifest['asof']==asof
                and manifest['price_sha256']==d['source_sha256'] and manifest['trade_approved'] is False,
                'EVIDENCE_INDEX_SCOPE')
        require(isinstance(manifest['records'],list),'INVALID_INDEX')
        for r in manifest['records']:
            k=(r['subject'],r['category'])
            require(k not in items,'DUPLICATE_EVIDENCE_RECORD')
            require((k[0]=='MARKET' and k[1] in GLOBAL) or (k[0] in expected and k[1] in ISSUER),
                    'UNEXPECTED_EVIDENCE_SUBJECT_OR_CATEGORY')
            if k[0]!='MARKET':
                require(r.get('geometry_sha256')==expected[k[0]],'ISSUER_GEOMETRY_MISMATCH')
            items[k]=r
    # A post-close regular-session export or a frozen history report can be
    # generated at intake; only its exact-day scope is evaluated here.
    global_results={k:valid_record(items.get(('MARKET',k)),'MARKET',asof,
                    by if k in ('KOSPI_REGULAR','KOSDAQ_REGULAR','HISTORY_20D') else cutoff,by,docs,h,
                    plan_through=max(expiry_by_issuer.values(),default=None) if k=='RIGHTS_COVERAGE' else None)
                    for k,h in GLOBAL.items()}
    rows={}
    for code in expected:
        rows[code]={k:valid_record(items.get((code,k)),code,asof,cutoff,by,docs,h,
                    plan_through=expiry_by_issuer[code] if k in trading_categories else None)
                    for k,h in ISSUER.items()}
    return dict(asof=asof,price_sha256=d['source_sha256'],global_checks=global_results,issuer_checks=rows,
                global_counts=dict(Counter(global_results.values())),pending_by_issuer={
                    k:sum(v!='PRESENT_REVIEW_REQUIRED' for v in row.values()) for k,row in rows.items()},
                signal_active=active,
                historical_only_codes=[r['code'] for r in price_candidates] if not active else [],
                entry_window_through={code:day.isoformat() for code,day in expiry_by_issuer.items()},
                manifest_present=manifest is not None, approval_authorized=False,
                telegram_sends=0, operational_decision_unchanged=d['decision'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('result',type=Path);p.add_argument('result_sha256')
    p.add_argument('--session',required=True);p.add_argument('--index',type=Path)
    p.add_argument('--index-sha256');p.add_argument('--docs',type=Path)
    a=p.parse_args()
    require(bool(re.fullmatch('[0-9]{8}',a.session)),'SESSION_REQUIRED')
    require(bool(a.index)==bool(a.index_sha256)==bool(a.docs),'INDEX_PIN_AND_DOCS_REQUIRED_TOGETHER')
    from io import BytesIO
    with ZipFile(BytesIO(load_pinned(a.result,a.result_sha256))) as z:
        d=json.loads(z.read(a.session+'/daily_decision.json'))
    require(date.fromisoformat(d['asof']).strftime('%Y%m%d')==a.session,'SESSION_MISMATCH')
    manifest=json.loads(load_pinned(a.index,a.index_sha256)) if a.index else None
    print(json.dumps(audit(d,manifest,a.docs),indent=2,ensure_ascii=False))
