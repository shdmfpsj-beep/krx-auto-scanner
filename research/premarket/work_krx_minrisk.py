"""Research-only official minimum-risk evidence. No admission or delivery authorization."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip, hashlib, json, os, re
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError
from zipfile import ZipFile

ASOF='20261210'
START='20250101'
RAW_HASH='af487699da521d40f6aa5ff6e7cc94bacdafe4aa7ef5a1451cd5321462888f50'
HANDOFF_HASH='cae0eff6f5f08b94ace68225b0dd0c746ddcae427f862bb00db8971a259e3340'
HANDOFF_SOURCE='https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48914704783/artifacts/16590569444'
AUDIT='accnutAdtorNmNdAdtOpinion.json'
LIST='list.json'
STATEMENT='fnlttSinglAcntAll.json'
PUBLIC_AUDIT={'corp_code','rcept_no','corp_name','bsns_year','adtor','adt_opinion','adt_reprt_spcmnt_matter','emphs_matter','core_adt_matter','stlm_dt'}
PUBLIC_EVENT={'corp_code','stock_code','rcept_no','rcept_dt','report_nm','rm','corp_cls'}
RISK_TITLE=re.compile(r'부도발생|지급불능|파산|회생절차|해산사유|채권은행.*관리절차|영업정지|상장폐지|상장적격성|실질심사|관리종목|매매거래정지|거래정지|감사의견|자본잠식')
RIGHT_TITLE=re.compile(r'권리락|배당락|기준가격|액면분할|액면병합|주식분할|주식병합|감자|유상증자|무상증자|합병|분할|변경상장|추가상장')
NEG_OPINIONS={'부적정','부적정의견','의견거절','한정','한정의견'}
POS_OPINIONS={'적정','적정의견'}
NO_MATTER={'-','해당사항없음','해당없음','없음'}
FIELDS={'sales':{'ifrs-full_Revenue'},'operating_profit':{'dart_OperatingIncomeLoss'},'net_income':{'ifrs-full_ProfitLoss'},'equity':{'ifrs-full_Equity'},'issued_capital':{'ifrs-full_IssuedCapital'}}
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(x): return sha(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
def write(path,obj): Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def read(path): return json.loads(Path(path).read_bytes())
def amount(v):
    s=str(v).replace(',','')
    return int(s) if re.fullmatch(r'-?\d+',s) else None
def compact(v):return re.sub(r'\s+','',str(v or ''))
def receipt_valid(v):return isinstance(v,str) and re.fullmatch(r'\d{14}',v) and v[:8]<=ASOF
def safe(row,keys):return {k:v for k,v in row.items() if k in keys and isinstance(v,str)}
def load_handoff(path):
    b=gzip.decompress(Path(path).read_bytes())
    if sha(b)!=HANDOFF_HASH:raise ValueError('RECEIPT_HANDOFF_HASH_MISMATCH')
    x=json.loads(b)
    if x['asof']!=ASOF or x['fresh_period_count']!=32 or x['trade_approved'] is not False:raise ValueError('HANDOFF_INVALID')
    n=0
    for r in x['rows']:
        for p,v in r['fresh_major_accounts'].items():
            if not v:continue
            if not receipt_valid(v['receipt']) or digest(v['official_rows'])!=v['rows_sha256']:raise ValueError('HANDOFF_ROW_INVALID')
            archived=r['archive'][p]
            if archived['receipt']!=v['receipt'] or any(v['values_krw'].get(k)!=a for k,a in archived['values_krw'].items()):raise ValueError('HANDOFF_VALUE_MISMATCH')
            n+=1
    if n!=32:raise ValueError('HANDOFF_COUNT_MISMATCH')
    return x

def market_observations(raw,codes,asof):
    if asof!=ASOF or sha(raw)!=RAW_HASH:raise ValueError('UNTRUSTED_MARKET_RAW')
    per={c:[] for c in codes}; sources=[]
    with ZipFile(BytesIO(raw)) as z:
        for name in sorted(z.namelist()):
            m=re.fullmatch(r'krx_live_attempt/(stk|ksq)_bydd_trd_(\d{8})\.json',name)
            if not m:continue
            market='KOSPI' if m[1]=='stk' else 'KOSDAQ'; date=m[2]
            b=z.read(name); d=json.loads(b)
            if not isinstance(d.get('OutBlock_1'),list):raise ValueError('RAW_SCHEMA')
            sources.append([market,date,sha(b)])
            seen=set()
            for r in d['OutBlock_1']:
                c=r.get('ISU_CD')
                if c not in per:continue
                if c in seen or r.get('BAS_DD')!=date or r.get('MKT_NM')!=market:raise ValueError('RAW_IDENTITY')
                seen.add(c)
                v={k:r.get(k) for k in ('ISU_CD','ISU_NM','BAS_DD','MKT_NM','SECT_TP_NM','TDD_CLSPRC','CMPPREVDD_PRC','TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','ACC_TRDVOL','LIST_SHRS')}
                v['source_sha256']=sources[-1][2]
                per[c].append(v)
    if len(sources)!=120 or len({(a,b) for a,b,_ in sources})!=120:raise ValueError('RAW_COVERAGE')
    out=[]
    for code,rows in per.items():
        rows.sort(key=lambda r:r['BAS_DD'])
        dates=[r['BAS_DD'] for r in rows]
        if len(dates)!=len(set(dates)):raise ValueError('DUPLICATE_SECURITY_SESSION')
        last=rows[-1] if rows and dates[-1]==ASOF else None
        changes=[]; basis=[]
        for a,b in zip(rows,rows[1:]):
            shares0,shares1=amount(a['LIST_SHRS']),amount(b['LIST_SHRS'])
            if shares0 is not None and shares1 is not None and shares0!=shares1:
                changes.append(dict(date=b['BAS_DD'],prior=shares0,current=shares1,previous_row=a,current_row=b))
            c0,c1,diff=amount(a['TDD_CLSPRC']),amount(b['TDD_CLSPRC']),amount(b['CMPPREVDD_PRC'])
            if None not in (c0,c1,diff) and c1-diff!=c0:
                basis.append(dict(date=b['BAS_DD'],prior_close=c0,reported_reference=c1-diff,previous_row=a,current_row=b))
        section=last.get('SECT_TP_NM') if last else None
        mstatus='UNKNOWN'
        if last and last['MKT_NM']=='KOSDAQ':
            if section=='관리종목(소속부없음)':mstatus='MANAGEMENT_CLASSIFICATION_OBSERVED'
            elif section in {'우량기업부','중견기업부','벤처기업부','기술성장기업부'}:mstatus='NORMAL_SECTOR_CLASSIFICATION_OBSERVED_NOT_FULL_CLEARANCE'
        out.append(dict(code=code,asof_row=last,session_rows=len(rows),sector_observation=mstatus,
            positive_trade_volume_observed=bool(last and (amount(last['ACC_TRDVOL']) or 0)>0),
            share_count_changes=changes,reported_reference_discontinuities=basis,
            restriction_clearance=False,corporate_action_clearance=False))
    return dict(asof=ASOF,raw_sha256=RAW_HASH,verified_source_slots=len(sources),rows=out,
        note='Dated KRX regular price rows and combined volume, not a full historical restriction or corporate action certificate.',
        trade_approved=False)

def get(endpoint,params,key):
    if not key:return {'attempts':0,'status':'NO_KEY'},{}
    try:
        url='https://opendart.fss.or.kr/api/'+endpoint+'?'+urlencode({'crtfc_key':key,**params})
        with urlopen(url,timeout=15) as r:b=r.read(4_000_001)
        if len(b)>4_000_000: return {'attempts':1,'status':'SIZE_LIMIT'},{}
        p=json.loads(b)
        if not isinstance(p,dict):raise ValueError('schema')
        status=p.get('status')
        if not isinstance(status,str) or not re.fullmatch(r'\d{3}',status):raise ValueError('status')
        return dict(attempts=1,status=status,sha256=sha(b),observed_at=datetime.now(timezone.utc).isoformat()),p
    except HTTPError as e:return {'attempts':1,'status':'HTTP_'+str(e.code)},{}
    except (URLError,TimeoutError,OSError,ValueError):return {'attempts':1,'status':'NETWORK_OR_SCHEMA_ERROR'},{}

def audit_evidence(row,p):
    expected=row.get('annual_receipt_no') or row.get('requested_annual_receipt_no')
    if not receipt_valid(expected) or p.get('status')!='000' or not isinstance(p.get('list'),list):return dict(state='UNKNOWN',rows=[])
    rows=[safe(a,PUBLIC_AUDIT) for a in p['list'] if isinstance(a,dict) and a.get('corp_code')==row['corp_code'] and a.get('rcept_no')==expected and a.get('stlm_dt')=='2025-12-31']
    if not rows:return dict(state='RECEIPT_OR_PERIOD_MISMATCH',rows=[])
    ops={compact(a.get('adt_opinion')) for a in rows}
    state='ADVERSE_OPINION_OBSERVED' if ops & NEG_OPINIONS else 'UNMODIFIED_OPINION_OBSERVED' if ops and ops<=POS_OPINIONS else 'UNKNOWN'
    # API emphasis is not a dedicated going-concern field. Never infer absence from it.
    emphasis=[a.get('emphs_matter','') for a in rows]
    concerns=[v for v in emphasis if re.search(r'계속기업|지급불능|부도|회생절차',compact(v))]
    old=(row.get('audit') or {}).get('original_document_evidence') or {}
    prior=None
    if (old.get('receipt_no')==expected and old.get('ticker')==row['ticker'] and old.get('corp_code')==row['corp_code']
        and old.get('division')=='CFS' and old.get('report_code')=='11011' and re.fullmatch(r'[a-f0-9]{64}',old.get('sha256') or '')):
        prior={k:old.get(k) for k in ('receipt_no','scope','opinion','going_concern','emphasis','sha256')}
    return dict(state=state,rows=rows,emphasis_needs_review=bool(concerns),prior_original_document_observation=prior,
        going_concern='PRIOR_EXPLICIT_NO_UNCERTAINTY_OBSERVED_NOT_FRESH' if prior and compact(prior.get('going_concern')) in NO_MATTER else 'UNKNOWN',
        attachment_review_required=(row.get('disclosure_version') or {}).get('attachment_review_required',True),
        source_url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+expected,
        last_amendment_chain_certified=False)

def disclosures(corp,code,typ,key):
    params=dict(corp_code=corp,bgn_de=START,end_de=ASOF,last_reprt_at='N',pblntf_ty=typ,page_count=100,page_no=1)
    if typ=='I':params['pblntf_detail_ty']='I003'
    logs=[]; rows=[]; complete=False
    for page in (1,2):
        params['page_no']=page
        log,p=get(LIST,params,key);logs.append(log)
        if p.get('status')=='013' and page==1:complete=True;break
        if p.get('status')!='000' or not isinstance(p.get('list'),list):break
        batch=[]
        for a in p['list']:
            if not isinstance(a,dict) or a.get('corp_code')!=corp or a.get('stock_code') not in (None,'',code) or not receipt_valid(a.get('rcept_no')) or not START<=str(a.get('rcept_dt'))<=ASOF or a['rcept_no'][:8]!=a['rcept_dt']:
                return dict(type=typ,complete=False,logs=logs,rows_scanned=len(rows),events=[],reason='ROW_IDENTITY')
            batch.append(safe(a,PUBLIC_EVENT))
        rows+=batch
        total=amount(p.get('total_page'))
        if total is not None and total<=page:
            complete=(len({a['rcept_no'] for a in rows})==len(rows)==amount(p.get('total_count')))
            break
    events=[]
    for a in rows:
        title=compact(a.get('report_nm'))
        if RISK_TITLE.search(title) or RIGHT_TITLE.search(title):
            events.append(dict(**a,category=('RISK_TITLE_REQUIRES_REVIEW' if RISK_TITLE.search(title) else 'RIGHTS_TITLE_REQUIRES_REVIEW'),source_url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+a['rcept_no']))
    return dict(type=typ,detail_type='I003' if typ=='I' else None,from_date=START,to_date=ASOF,complete=complete,logs=logs,rows_scanned=len(rows),events=events,
        scope='TITLE_SEARCH_ONLY_NOT_FULL_NEGATIVE_CERTIFICATE')

def meritz_statement(row,part,p):
    expected=row.get('requested_annual_receipt_no' if part=='annual' else 'requested_interim_receipt_no')
    yr,rc=('2025','11011') if part=='annual' else ('2026','11014')
    if not receipt_valid(expected) or p.get('status')!='000' or not isinstance(p.get('list'),list):return None
    matching=[a for a in p['list'] if isinstance(a,dict) and a.get('rcept_no')==expected and a.get('corp_code')==row['corp_code'] and a.get('reprt_code')==rc and str(a.get('bsns_year'))==yr and a.get('currency')=='KRW' and a.get('fs_div','CFS')=='CFS']
    if not matching:return None
    keys={'rcept_no','corp_code','bsns_year','reprt_code','fs_div','sj_div','account_id','account_nm','thstrm_nm','thstrm_amount','thstrm_add_amount','frmtrm_amount','currency'}
    vals={}; evidence={}
    for k,ids in FIELDS.items():
        bs=k in {'equity','issued_capital'}; field='thstrm_amount' if bs or part=='annual' else 'thstrm_add_amount'
        hits=[safe(a,keys) for a in matching if a.get('account_id') in ids and a.get('sj_div') in ({'BS'} if bs else {'IS','CIS'})]
        uniq={amount(a.get(field)) for a in hits}
        if len(uniq)==1 and None not in uniq:vals[k]=uniq.pop();evidence[k]=hits
    return dict(receipt=expected,period=part,values_krw=vals,official_rows=evidence,source_url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+expected,
        note='Financial sector: only exact standardized accounts; no synthetic revenue or industrial ratios.')

def validate_replay(replay,selection,manifest,proof,observed_at):
    if any(x.get('asof')!=ASOF for x in (replay,selection,manifest,proof)) or any(x.get('trade_approved') is not False for x in (replay,selection,manifest,proof)):raise ValueError('DATE_OR_AUTHORIZATION')
    if replay.get('telegram_sends')!=0 or proof.get('telegram_sends')!=0 or selection.get('selected') or selection.get('signals') or manifest.get('selected_codes') or replay.get('raw_slots_reused')!=120:raise ValueError('DELIVERY_OR_SOURCE')
    codes=[x['code'] for x in manifest['candidates']]
    if len(codes)!=len(set(codes)) or len(codes)!=proof['png_verified']:raise ValueError('DUPLICATE_OR_PNG_MISMATCH')
    expiry=datetime.fromisoformat(manifest['entry_valid_until'])
    if expiry.tzinfo is None or observed_at.tzinfo is None:raise ValueError('EXPIRY_NOT_AWARE')
    return dict(duplicate_removed=proof['duplicate_removed'],png_codes_unique=True,expired=observed_at>expiry,
        entry_valid_until=expiry.isoformat(),selected_count=0,telegram_sends=0,delivery_authorized=False,
        data_integrity_checked=True,observed_at=observed_at.isoformat())

def classify(audit,market,capital,events):
    # An observed explicit problem is separated from evidence gaps; no promotion
    # unless an independently verified complete historical clearance is available.
    if audit['state']=='ADVERSE_OPINION_OBSERVED' or market['sector_observation']=='MANAGEMENT_CLASSIFICATION_OBSERVED':
        return 'CORE_RISK_OBSERVATION_REQUIRES_REVIEW'
    if any(x['observation']=='EQUITY_AT_OR_BELOW_HALF_CAPITAL_OBSERVED' for x in capital.values()):
        return 'CORE_RISK_OBSERVATION_REQUIRES_REVIEW'
    return 'REVIEW_REQUIRED'

def run(root,archive,fetch):
    root=Path(root); h=load_handoff(archive)
    (root/'core_public_handoff.json').write_bytes(gzip.decompress(Path(archive).read_bytes()))
    issuer=read(root/'analysis/issuer.json'); market=read(root/'market_observation.json')
    rs=issuer['researched']+issuer['excluded']; by={r['ticker']:r for r in rs}
    hby={r['code']:r for r in h['rows']}; mby={r['code']:r for r in market['rows']}
    if set(by)!=set(hby) or set(by)!=set(mby) or len(by)!=17 or market['asof']!=ASOF:raise ValueError('COHORT_MISMATCH')
    guards=validate_replay(read(root/'replay_summary.json'),read(root/'analysis/selection.json'),read(root/'analysis/all_candidate_report/manifest.json'),read(root/'analysis/proof.json'),datetime.now(timezone.utc))
    manifest=read(root/'analysis/all_candidate_report/manifest.json')
    cohort=read(root/'analysis/financial_input.json')
    manifest_codes={r['code'] for r in manifest['candidates']}
    cohort_codes={r['code'] for r in cohort['candidates']}
    if cohort['asof']!=ASOF or cohort_codes!=set(by) or not cohort_codes<=manifest_codes or len(manifest_codes-cohort_codes)!=guards['duplicate_removed']:
        raise ValueError('DUPLICATE_COHORT_MISMATCH')
    guards['historical_duplicate_excluded_codes']=sorted(manifest_codes-cohort_codes)
    key=os.getenv('DART_API_KEY') if fetch else None
    def one(r):
        code,corp=r['ticker'],r['corp_code']
        if not re.fullmatch(r'\d{8}',corp or ''):raise ValueError('INVALID_CORP')
        log,p=get(AUDIT,dict(corp_code=corp,bsns_year='2025',reprt_code='11011'),key)
        audit=audit_evidence(r,p);audit['transport']=log
        events=[disclosures(corp,code,t,key) for t in ('B','I')]
        extra={}; extra_logs={}
        if code=='138040':
            for part,(yr,reprt) in [('annual',('2025','11011')),('interim',('2026','11014'))]:
                l,p=get(STATEMENT,dict(corp_code=corp,bsns_year=yr,reprt_code=reprt,fs_div='CFS'),key)
                extra_logs[part]=l;extra[part]=meritz_statement(r,part,p)
            extra['prior_sector_specific_observation']=r.get('insurance_capital_evidence')
            extra['original_gap_reason']='FINANCIAL_SECTOR_MODEL_REQUIRED; archived row lacks resolved statement identity; not proof of unavailable official accounts'
        f=hby[code]['fresh_major_accounts'];capital={}
        for part in ('annual','interim'):
            a=(f[part] or extra.get(part) or {}).get('values_krw',{})
            e,c=a.get('equity'),a.get('issued_capital')
            capital[part]={'equity_krw':e,'issued_capital_krw':c,'observation':'EQUITY_ABOVE_CAPITAL_OBSERVED' if type(e) is int and type(c) is int and e>c>0 else 'EQUITY_AT_OR_BELOW_HALF_CAPITAL_OBSERVED' if type(e) is int and type(c) is int and c>0 and 2*e<=c else 'REVIEW_OR_UNKNOWN'}
        return dict(code=code,name=r['name'],audit=audit,market=mby[code],capital=capital,disclosures=events,
            special_finance=extra if extra else None,special_finance_transport=extra_logs,
            disposition=classify(audit,mby[code],capital,events),trade_approved=False,
            reason='HISTORICAL_FULL_RESTRICTION_AND_CORPORATE_ACTION_CERTIFICATION_NOT_ESTABLISHED')
    with ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(one,rs))
    out=dict(schema='WORK_MINIMUM_RISK_EVIDENCE_V1',asof=ASOF,source_handoff=HANDOFF_SOURCE,source_handoff_sha256=HANDOFF_HASH,
        preserved_periods=h['fresh_period_count'],krx_http_requests=0,guards=guards,rows=rows,
        audit_state_counts=dict(Counter(r['audit']['state'] for r in rows)),
        market_sector_counts=dict(Counter(r['market']['sector_observation'] for r in rows)),
        dated_positive_volume_count=sum(r['market']['positive_trade_volume_observed'] for r in rows),
        share_change_issuer_count=sum(bool(r['market']['share_count_changes']) for r in rows),
        basis_change_issuer_count=sum(bool(r['market']['reported_reference_discontinuities']) for r in rows),
        event_search_complete_count=sum(e['complete'] for r in rows for e in r['disclosures']),
        dart_requests=sum(r['audit']['transport']['attempts']+sum(x['attempts'] for e in r['disclosures'] for x in e['logs'])+sum(x['attempts'] for x in r['special_finance_transport'].values()) for r in rows),
        core_pass_count=0,official_full_restriction_count=0,trade_approved=False,telegram_sends=0,production_applied=False)
    write(root/'minimum_risk_evidence.json',out)
    print(json.dumps({k:v for k,v in out.items() if k!='rows'},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--archive',required=True);p.add_argument('--fetch',action='store_true')
    a=p.parse_args();run(a.root,a.archive,a.fetch)
