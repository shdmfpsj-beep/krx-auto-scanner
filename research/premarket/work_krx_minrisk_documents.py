"""Only missing audit-table originals and two observed trading-action notices.
No repeated financial/filing-list requests; exact previous evidence digest pinned.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
import json, os, re
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from zipfile import ZipFile, BadZipFile
from xml.etree import ElementTree as ET
from work_krx_minrisk_finalize import no_concern
from work_krx_minrisk import ASOF, sha, compact, write, read, receipt_valid, NEG_OPINIONS, POS_OPINIONS, NO_MATTER, validate_replay
from c3_dart_normalization import original_document, audit_note, grid
from c3_dart_document_evidence import tag, ReviewDocumentParser, normalized
from c3_operating_recovery import GitHub
from c3_source_archive import verified_zip

RUN_ID=48915889730
ARTIFACT_ID=16591200842
HEAD='c59295731632167fe56fe208166b77f609b4ebee'
HASH='9a72f77121c54f0e744ce91380c62faad1f87b3e4700a0efd16eb1e57d352517'
BRANCH='work/krx-incremental-stability-20261211'
MAX=32*1024*1024

def archived(client):
    a=client.call(f'actions/artifacts/{ARTIFACT_ID}')
    w=a.get('workflow_run',{})
    r=client.call(f'actions/runs/{RUN_ID}')
    if (a.get('digest')!='sha256:'+HASH or w.get('id')!=RUN_ID or w.get('head_sha')!=HEAD
        or w.get('head_branch')!=BRANCH or r.get('head_sha')!=HEAD or r.get('conclusion')!='success'):
        raise ValueError('ARCHIVED_MINIMUM_EVIDENCE_UNTRUSTED')
    return verified_zip(client,a)

def download(receipt,key):
    if not receipt_valid(receipt) or not key:return dict(attempts=0,status='NO_KEY_OR_RECEIPT'),None
    try:
        url='https://opendart.fss.or.kr/api/document.xml?'+urlencode({'crtfc_key':key,'rcept_no':receipt})
        with urlopen(url,timeout=30) as r:b=r.read(MAX+1)
        if len(b)>MAX:return dict(attempts=1,status='SIZE_LIMIT'),None
        log=dict(attempts=1,sha256=sha(b),observed_at=datetime.now(timezone.utc).isoformat())
        try:
            with ZipFile(BytesIO(b)) as z:
                if receipt+'.xml' not in z.namelist():return dict(log,status='MISSING_RECEIPT_FILE'),None
        except BadZipFile:
            try:status=ET.fromstring(b).findtext('status')
            except ET.ParseError:status=None
            return dict(log,status=status if re.fullmatch(r'\d{3}',status or '') else 'INVALID_DOCUMENT'),None
        return dict(log,status='000'),b
    except HTTPError as e:return dict(attempts=1,status='HTTP_'+str(e.code)),None
    except (URLError,TimeoutError,OSError,ValueError):return dict(attempts=1,status='NETWORK_OR_SCHEMA_ERROR'),None

def current_opinion(rows,cover_term=None):
    # stlm_dt is identical across prior/current rows; require label of CURRENT fiscal term.
    cur=[v for v in rows if re.search(r'\(당기\)|\(당\)',compact(v.get('bsns_year'))) or (cover_term is not None and compact(v.get('bsns_year'))==f'제{cover_term}기')]
    ops={compact(v.get('adt_opinion')) for v in cur}
    outcome='ADVERSE_OPINION_OBSERVED' if ops&NEG_OPINIONS else 'UNMODIFIED_OPINION_OBSERVED' if ops and ops<=POS_OPINIONS else 'UNKNOWN'
    return dict(state=outcome,rows=cur,prior_rows_not_used=len(rows)-len(cur))

def annual_table(r,source,key):
    receipt=source.get('annual_receipt_no') or source.get('requested_annual_receipt_no')
    log,b=download(receipt,key)
    out=dict(receipt=receipt,transport=log,source_url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+receipt if receipt else None,going_concern='UNKNOWN',audit_table=None)
    if b is None:return out
    try:
        root,_,_=original_document(b,dict(receipt_no=receipt,corp_code=source['corp_code'],fiscal_year=2025,division='CFS'))
        table=audit_note(root,'CFS',2025);out['audit_table']=table
        if table.get('scope')=='연결감사보고서' and 'going_concern' in table:
            out['going_concern']='EXPLICIT_NO_UNCERTAINTY_OBSERVED' if no_concern(table['going_concern']) else 'EXPLICIT_TEXT_REQUIRES_REVIEW'
    except (ValueError,KeyError,TypeError,OverflowError,BadZipFile,ET.ParseError,UnicodeError) as e:
        out['parse_state']='ORIGINAL_IDENTITY_OR_SCOPE_NOT_VERIFIED'
        # Never expose exception URLs or credentials.
        out['parse_error_class']=type(e).__name__
    return out

def notice(e,key):
    receipt=e['rcept_no'];log,b=download(receipt,key)
    out=dict(receipt=receipt,transport=log,source_url=e['source_url'],official_notice_rows=[],state='UNKNOWN')
    if b is None:return out
    try:
        with ZipFile(BytesIO(b)) as z:
            f=z.getinfo(receipt+'.xml')
            if f.file_size>MAX:raise ValueError('SIZE_LIMIT')
            raw=z.read(f)
        if b'<!ENTITY' in raw.upper():raise ValueError('ENTITY')
        raw=re.sub(rb'<!DOCTYPE[^\[>]*>',b'',raw,flags=re.I)
        if b'<!DOCTYPE' in raw.upper():raise ValueError('DTD')
        try:root=ET.fromstring(raw)
        except (ET.ParseError,ValueError):
            parser=ReviewDocumentParser()
            try:t=raw.decode('utf-8')
            except UnicodeError:t=raw.decode('euc-kr')
            parser.feed(t);root=parser.root
        names=[normalized(n) for n in root.iter() if tag(n)=='COMPANY-NAME']
        ids={str({k.upper():v for k,v in n.attrib.items()}.get('AREGCIK','')) for n in root.iter() if tag(n)=='COMPANY-NAME'}
        # The exchange notice may omit issuer metadata. In that case only expose
        # as receipt-linked text, not independent issuer/effective-time clearance.
        out['issuer_match']=(ids=={e['corp_code']})
        rows=[]
        for table in (n for n in root.iter() if tag(n)=='TABLE'):
            for row in grid(table):
                if len(' '.join(row))<=1500 and re.search(r'정지일시|해제일시|정지기간|정지사유|해제사유|정지해제|종목명|정지및해제',compact(' '.join(row))):
                    rows.append(row)
        out['official_notice_rows']=rows[:40]
        out['state']='RECEIPT_LINKED_MARKET_ACTION_NOTICE_OBSERVED' if rows else 'NOTICE_TABLE_NOT_LOCATED'
    except (ValueError,KeyError,TypeError,OverflowError,BadZipFile,ET.ParseError,UnicodeError) as e:
        out['state']='NOTICE_PARSE_ERROR';out['parse_error_class']=type(e).__name__
    return out

def run(root,previous,key):
    root=Path(root)
    if sha(previous)!=HASH:raise ValueError('ARCHIVE_HASH_MISMATCH')
    with ZipFile(BytesIO(previous)) as z:
        evidence=json.loads(z.read('minimum_risk_evidence.json'))
        handoff=z.read('core_public_handoff.json')
        market=z.read('market_observation.json')
    if evidence['asof']!=ASOF or evidence['preserved_periods']!=32 or evidence['trade_approved'] is not False:raise ValueError('ARCHIVE_INVALID')
    from work_krx_minrisk import HANDOFF_HASH
    if sha(handoff)!=HANDOFF_HASH:raise ValueError('HANDOFF_HASH_MISMATCH')
    if read(root/'market_observation.json')!=json.loads(market):raise ValueError('MARKET_REPLAY_MISMATCH')
    issuer=read(root/'analysis/issuer.json')
    source={r['ticker']:r for r in issuer['researched']+issuer['excluded']}
    if set(source)!={r['code'] for r in evidence['rows']}:raise ValueError('COHORT')
    def per(r):
        a=r['audit']; prior=(source[r['code']].get('audit') or {}).get('original_document_evidence') or {}
        a['current_period']=current_opinion(a['rows'],prior.get('cover_fiscal_term'))
        new=None;notices=[]
        if a.get('going_concern')!='PRIOR_EXPLICIT_NO_UNCERTAINTY_OBSERVED_NOT_FRESH':
            new=annual_table(r,source[r['code']],key)
        for d in r['disclosures']:
            for e in d['events']:
                if '매매거래정지' in compact(e['report_nm']):
                    notices.append(notice(e,key))
        r['additional_audit_original']=new;r['market_action_notice_observations']=notices
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:evidence['rows']=list(pool.map(per,evidence['rows']))
    rows=evidence['rows'];originals=[r['additional_audit_original'] for r in rows if r['additional_audit_original']]
    notices=[n for r in rows for n in r['market_action_notice_observations']]
    current_guard=validate_replay(read(root/'replay_summary.json'),read(root/'analysis/selection.json'),read(root/'analysis/all_candidate_report/manifest.json'),read(root/'analysis/proof.json'),datetime.now(timezone.utc))
    if current_guard['duplicate_removed']!=evidence['guards']['duplicate_removed']:raise ValueError('REPLAY_DUPLICATE_COUNT_CHANGED')
    current_guard['historical_duplicate_excluded_codes']=evidence['guards']['historical_duplicate_excluded_codes']
    evidence['guards']=current_guard
    evidence['previous_evidence_artifact']=ARTIFACT_ID
    evidence['previous_evidence_sha256']=HASH
    evidence['current_unmodified_audit_count']=sum(r['audit']['current_period']['state']=='UNMODIFIED_OPINION_OBSERVED' for r in rows)
    evidence['new_explicit_no_concern_count']=sum(x['going_concern']=='EXPLICIT_NO_UNCERTAINTY_OBSERVED' for x in originals)
    evidence['archived_explicit_no_concern_count']=sum(r['audit'].get('going_concern')=='PRIOR_EXPLICIT_NO_UNCERTAINTY_OBSERVED_NOT_FRESH' for r in rows)
    evidence['notice_documents_count']=sum(n['state']=='RECEIPT_LINKED_MARKET_ACTION_NOTICE_OBSERVED' for n in notices)
    evidence['additional_document_requests']=sum(x['transport']['attempts'] for x in originals+notices)
    evidence['previous_dart_requests_reused']=evidence['dart_requests'];evidence['dart_requests']=evidence['additional_document_requests']
    evidence['telegram_sends']=0;evidence['trade_approved']=False
    # All remain review: specific notices and auditor tables are not a complete
    # date-specific trading-restriction or corporate-action negative certificate.
    (root/'core_public_handoff.json').write_bytes(handoff)
    write(root/'minimum_risk_evidence.json',evidence)
    print(json.dumps({k:v for k,v in evidence.items() if k!='rows'},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);a=p.parse_args()
    run(a.root,archived(GitHub(os.environ['GH_TOKEN'])),os.getenv('DART_API_KEY'))
