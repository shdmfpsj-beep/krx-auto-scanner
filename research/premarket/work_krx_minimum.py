"""Candidate risk evaluation. Lists are positive-only unless coverage was verified."""
import json,re
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from pathlib import Path

KST=timezone(timedelta(hours=9))
RESTRICTIONS=('halt','management','liquidation','delisted','delisting_risk')
ACCOUNTING=('audit_opinion','going_concern','capital_impairment')
REQUIRED=RESTRICTIONS+ACCOUNTING+('insolvency','rights')
EVENTS={'ex_rights','ex_dividend','split','consolidation','paid_issue','bonus_issue',
        'capital_reduction','cancellation','merger','demerger','base_price_adjustment'}

def batch(folder,day,pin,first,expiry,cutoff):
    """Optional sparse lists inside the already hash-reviewed --official manifest.
    One digest per complete source. No individual negative rows or receipt IDs.
    Input tables describe active restrictions or effective events, not title searches.
    """
    if not folder:return {}
    info=json.loads((folder/'manifest.json').read_bytes())
    if info.get('asof')!=day or info.get('price_set')!=pin:return {}
    out={}
    refs=info.get('lists') or {}
    if not isinstance(refs,dict):return {}
    for field,ref in refs.items():
        if field not in RESTRICTIONS+('rights',):continue
        try:
            key=ref['sha256']
            if not re.fullmatch('[a-f0-9]{64}',key) or not re.fullmatch(
                    r'https://(?:kind|data)\.krx\.co\.kr/[^\s]+',ref['url']):raise ValueError
            data=(folder/key).read_bytes()
            if sha256(data).hexdigest()!=key:raise ValueError
            doc=json.loads(data)
            observed=datetime.fromisoformat(doc['observed_at'])
            rows=doc['rows']
            if not (doc['field']==field and doc['markets']==['KOSPI','KOSDAQ']
                    and doc['complete'] is True and doc['status']=='SUCCESS'
                    and type(doc['total']) is int and doc['total']==len(rows) and isinstance(rows,list)
                    and (rows or doc.get('explicit_empty') is True)
                    and observed<=cutoff and observed>=datetime.strptime(day,'%Y%m%d').replace(hour=15,minute=30,tzinfo=KST)
                    and observed.astimezone(KST).date()==cutoff.astimezone(KST).date()
                    and datetime.fromisoformat(doc['through'])>=datetime.fromisoformat(expiry)
                    and doc['from']<=(first if field=='rights' else day)
                    and re.fullmatch('[0-9]{8}',doc['from'])):raise ValueError
            if field=='rights':
                if not (doc['basis']=='EFFECTIVE_PRICE_EVENTS' and set(doc['categories'])>=EVENTS
                        and doc['corrections_included'] is True):raise ValueError
            elif doc['basis']!='ACTIVE_OR_SCHEDULED_RESTRICTIONS':raise ValueError
            found={}
            for x in rows:
                c=x['code']
                if not re.fullmatch('[0-9A-Z]{6}',c) or x['market'] not in doc['markets']:raise ValueError
                if field=='rights':
                    state='RISK' if x.get('plan_invalidated') is True else 'REVIEW'
                else:state='RISK'
                if c in found and found[c][0]!=x['market']:raise ValueError
                if c not in found or state=='RISK':found[c]=(x['market'],state)
            out[field]=dict(source=key,hits=found,observed=doc['observed_at'])
        except (KeyError,TypeError,ValueError,OSError,AttributeError):
            out[field]=dict(error='UNVERIFIED_LIST')
    return out

def select(lists,code,market):
    out={}
    for field,doc in lists.items():
        if 'error' in doc:continue
        m,state=doc['hits'].get(code,(market,'CLEAR'))
        out[field]=dict(state=state if m==market else 'REVIEW',source=doc['source'])
    return out

def event_leads(documents):
    """Positive leads only. A title cannot establish a live restriction or grant clearance."""
    checks={'liquidation':'정리매매','delisting_risk':'상장폐지|상장적격성실질심사',
            'insolvency':'회생절차|부도발생|파산신청|파산선고',
            'rights':'권리락|배당락|주식분할|주식병합|감자결정|유상증자결정|무상증자결정|합병결정|분할결정|기준가격조정|주식소각결정'}
    leads={}
    for item in documents:
        title=re.sub(r'\s+','',item['report_nm'])
        for field,pattern in checks.items():
            if re.search(pattern,title):leads.setdefault(field,[]).append(item['rcept_no'])
    return leads

def evaluate(row,listing,core,expiry):
    f=row.get('issuer_findings',{})
    states={k:'UNKNOWN' for k in REQUIRED}
    refs={}
    def add(k,state,ref):
        if k not in states or not ref or state not in ('CLEAR','REVIEW','RISK'):return
        if states[k]=='RISK' or states[k]=='REVIEW' and state=='CLEAR':return
        states[k]=state
        refs[k]=ref
    for k,v in row.get('batch_findings',{}).items():add(k,v['state'],v['source'])
    for k,v in core.items():add(k,v.get('state'),v.get('source_sha256'))

    # Dated V2 status covers its own categories only, never a later entry day.
    if listing=='CLEAR' and row.get('listing_through')==expiry:
        for k in ('management','halt'):add(k,'CLEAR',row.get('listing_digest'))
    for k,v in row.get('market_evidence',{}).items():
        through=v.get('effective_through') or v.get('entry_valid_until')
        if through!=expiry:continue
        if k=='delisting':
            add('delisted','CLEAR',v.get('document_sha256'))
            if v.get('covers_delisting_risk') is True:add('delisting_risk','CLEAR',v.get('document_sha256'))
        elif k in ('management','halt','rights','liquidation'):
            add(k,'CLEAR',v.get('document_sha256'))
    chain=f.get('periodic_check',{})
    audit=f.get('audit',{})
    recent=f.get('capital',{}).get('interim',{})
    if chain.get('state')=='MATCHED_IN_PERIODIC_INDEX':
        if (audit.get('receipt')==chain['annual'] and audit.get('basis')=='ANNUAL_ORIGINAL_TABLE_EXTRACT'
                and audit.get('opinion')=='UNQUALIFIED_RECORDED' and not audit.get('emphasis_review')):
            add('audit_opinion','CLEAR',audit['source_sha256'])
            if audit.get('going_concern')=='NO_UNCERTAINTY_IN_TABLE':
                add('going_concern','CLEAR',audit['source_sha256'])
        if recent.get('receipt')==chain['interim']:
            if recent['state']=='NO_DEFICIT_IN_STATEMENT':add('capital_impairment','CLEAR',chain['index_sha256'])
            if recent['state']=='BELOW_CAPITAL_REVIEW':
                add('capital_impairment','RISK' if recent['owners_equity_krw']<=0 else 'REVIEW',chain['index_sha256'])
    for field,receipts in f.get('new_notice_leads',{}).items():
        if receipts:add(field,'REVIEW','DART:'+','.join(sorted(set(receipts))))
    if f.get('pending_delisting_review'):add('delisting_risk','REVIEW','KIND_INVESTIGATION')
    if f.get('insolvency_window',{}).get('scope')=='NOTICE_REVIEW':add('insolvency','REVIEW','DART_NOTICE')
    if row.get('rights_pending'):add('rights','REVIEW','UNRESOLVED_EVENT')
    if f.get('halt_signal_day',{}).get('halt')=='Y':add('halt','REVIEW','SIGNAL_HALT')
    if f.get('snapshot',{}).get('management')=='LISTED':add('management','REVIEW','MANAGEMENT_SNAPSHOT')
    if f.get('snapshot',{}).get('halt')=='LISTED':add('halt','REVIEW','HALT_SNAPSHOT')
    if any(v.get('state')=='NOTICE_REVIEW' for v in f.get('targeted_events',{}).values()):
        add('insolvency','REVIEW','INSOLVENCY_NOTICE')
    flags=f.get('asof_flags') or f.get('continuity')
    dated=True
    if any(e['window']=='ENTRY' for e in f.get('listing_window',[])):
        try:
            known=row['market_evidence']['rights']['known_at']
            dated=datetime.fromisoformat(known)>=datetime.fromisoformat(f['listing_source']['observed_at'])
        except (KeyError,ValueError,TypeError):
            dated=False
    if flags or f.get("listing_window") or any(x.get('in_price_window') for x in f.get('snapshot',{}).get('share_events',[])):
        receipt=row.get('market_evidence',{}).get('rights',{})
        if not (receipt.get('price_set')==row.get('panel_hash') and row.get('panel_hash')
                and receipt.get('history_reconciled') is True and receipt.get('effective_through')==expiry
                and dated):
            add('rights','REVIEW','CHECK_HISTORICAL_ADJUSTMENT')
    return dict(states=states,references=refs,unresolved=[k for k,v in states.items() if v in ('UNKNOWN','REVIEW')],
                excluded=[k for k,v in states.items() if v=='RISK'])

def risk_hash(top,day,pin):
    obj=dict(day=day,panel=pin,top=top)
    return sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()).hexdigest()

def verified_top(top,day,pin,pins):
    try:
        x=top['minimum']
        return (set(x['states'])==set(REQUIRED)==set(x['references']) and
                all(v=='CLEAR' for v in x['states'].values()) and not x['unresolved'] and not x['excluded']
                and pins.get((day,top['code'],'minimum'))==risk_hash(top,day,pin))
    except (KeyError,ValueError,TypeError,AttributeError):return False

def disclosure_delta(folder,code,corp,cutoff):
    """Separate subsequent monitoring from the original ranking cutoff."""
    from work_krx_delta import parse,URL
    data=(folder/'index.json').read_bytes()
    if sha256(data).hexdigest()!='4bdec4f2d30d4ad0d75adbc9ba63fbb009dff8f09b6bf08c4f386d69a737d775':
        raise ValueError('DELTA_SOURCE')
    index=json.loads(data)
    out={}
    for field in ('A','B','I','F'):
        name=code+'_'+field
        if name not in index:continue
        entry=index[name]
        q=entry['query']
        if not (entry['url']==URL and q['corp_code']==corp and q['pblntf_ty']==field
                and q['last_reprt_at']=='N' and datetime.fromisoformat(entry['observed'])<=cutoff):
            continue
        raw=(folder/(name+'.json')).read_bytes()
        if sha256(raw).hexdigest()!=entry['sha256']:raise ValueError('DELTA_HASH')
        status,items=parse(json.loads(raw),code,corp,q['bgn_de'],q['end_de'])
        out[field]=dict(status=status,observed=entry['observed'],start=q['bgn_de'],end=q['end_de'],documents=items)
    return out

from work_krx_kind import excluded_product
