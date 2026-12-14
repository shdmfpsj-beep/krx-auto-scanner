"""Read-only WORK receipt and price diagnostics. Never infer clearance from silence."""
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import json, re

KST=timezone(timedelta(hours=9))
# Add a hash only following independent review of a published, endpoint-specific KRX spec.
# User-supplied labels, snippets or an equivalent-looking screen cannot establish scope.
REVIEWED_DEFINITIONS={}
FIELDS=('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC')
ENDPOINTS={'KOSPI':'stk_bydd_trd','KOSDAQ':'ksq_bydd_trd'}

def market_scan(data,days):
    previous={}
    signals=defaultdict(list)
    counts={}
    for day in days:
        current={}
        for market,ep in ENDPOINTS.items():
            for r in data[day,ep]:
                c=r['ISU_CD']
                if c in current or r['MKT_NM']!=market or r['BAS_DD']!=day:
                    raise ValueError('MARKET_IDENTITY')
                current[c]=r
                if not previous:continue
                old=previous.get(c)
                reasons=[]
                if not old or old['MKT_NM']!=market:
                    reasons.append('NO_SAME_MARKET_PRIOR')
                else:
                    try:
                        if int(old['LIST_SHRS'])!=int(r['LIST_SHRS']):reasons.append('SHARES_CHANGED')
                        if int(r['TDD_CLSPRC'])-int(r['CMPPREVDD_PRC'])!=int(old['TDD_CLSPRC']):
                            reasons.append('BASE_PRICE_BREAK')
                    except (ValueError,TypeError,KeyError):
                        reasons.append('UNCOMPARABLE')
                if reasons:
                    item=dict(day=day,flags=reasons)
                    if 'SHARES_CHANGED' in reasons:item.update(prior=int(old['LIST_SHRS']),current=int(r['LIST_SHRS']))
                    signals[c].append(item)
        counts[day]=len(current)
        previous=current
    latest={c:x[-1]['flags'] for c,x in signals.items() if x[-1]['day']==days[-1]}
    return dict(latest=latest,history=dict(signals),counts=counts,
                scope='CONTINUITY_DIAGNOSTIC_ONLY',latest_asof=days[-1]),current

def verify_spec(folder,day,cutoff,manifest,dates):
    """Only independently reviewed, pinned endpoint definitions can replace a second price export."""
    spec=manifest['official_api_definition']
    if set(spec)!=set(ENDPOINTS) or not dates or dates[-1]!=day:return False
    for market,ep in ENDPOINTS.items():
        d=spec[market]
        if (not REVIEWED_DEFINITIONS.get(ep) or REVIEWED_DEFINITIONS[ep]!=d['sha256']
                or d['endpoint']!=ep or d['market']!=market or
                d['basis']!='KRX_REGULAR_OHLC' or set(d['fields'])!=set(FIELDS)
                or not d['valid_from']<=dates[0]<=day<=d['valid_through']
                or datetime.fromisoformat(d['reviewed_at'])>cutoff
                or not re.fullmatch(r'https://(?:openapi|data|global|regulation)\.krx\.co\.kr/[^\s]+',d['url'])
                or not re.fullmatch('[0-9a-f]{64}',d['sha256'])):return False
        source=(folder/d['sha256']).read_bytes()
        if not source or sha256(source).hexdigest()!=d['sha256']:return False
        # Require an actual passage in the pinned plain-text official documentation.
        text=source.decode('utf-8')
        for field in FIELDS:
            line=d['fields'][field]
            if (line not in text or field not in line or ep not in line or
                not any(v in line for v in ('정규시장','정규매매시간','regular session'))):return False
    return True

def annual_table(issuer,receipt,asof):
    """Read the existing note extractor's audit table only. Do not run note analysis."""
    try:
        note=issuer['note_normalization']
        identity=note['identity']
        a=note['audit']
        src,=[o for o in issuer['source_observations'] if o.get('identity')==
              dict(endpoint='document.xml',receipt=receipt,report='11011')]
        if not (note['state']=='VALIDATED_ORIGINAL_NOTE_EVIDENCE' and not note['errors']
            and identity['ticker']==issuer['ticker'] and identity['corp_code']==issuer['corp_code']
            and identity['receipt_no']==receipt==issuer['disclosure_version']['financial_receipt']
            and identity['fiscal_year']==issuer['annual_fiscal_year'] and identity['report_code']=='11011'
            and identity['division']==issuer['statement_division']=='CFS'
            and identity['filing_date'].replace('-','')==receipt[:8]<asof
            and a['scope']=='연결감사보고서' and '당기' in a['period_label']
            and src['state'] in ('FETCH','CACHE_HIT') and re.fullmatch('[a-f0-9]{64}',src['sha256'])
            and datetime.fromisoformat(src['observed_at']).utcoffset() is not None):
            return None
        blank={'-','해당사항없음','해당없음','없음','특기사항없음'}
        clean=lambda t:re.sub(r'\s+','',t).strip('"') in blank
        clean_opinion=a['opinion'] in ('적정','적정의견')
        return dict(basis='ANNUAL_ORIGINAL_TABLE_EXTRACT',receipt=receipt,source_sha256=src['sha256'],
            observed_at=src['observed_at'],corp_code=identity['corp_code'],division='CFS',
            fiscal_year=identity['fiscal_year'],original_table=a,
            opinion='UNQUALIFIED_RECORDED' if clean_opinion else 'CONFLICT_REVIEW',
            going_concern='NO_UNCERTAINTY_IN_TABLE' if clean(a['going_concern']) else 'REVIEW',
            emphasis_review=not clean(a['emphasis']))
    except (ValueError,TypeError,KeyError,AttributeError):
        return None

def reuse_annual(archive,code,meta,chain,periodic,cutoff):
    """Carry only observations across days. Never copy a clearance or override a current report."""
    try:
        if not chain.get('eligible') or not meta:return None
        prior=archive[code]
        q,body,observed=periodic['dart_'+code]
        receipt=prior['receipt']
        if not (q['corp_code']==meta['corp_code']==prior['corp_code'] and
                meta['statement_division']==prior['division'] and int(meta['fiscal_year'])==prior['fiscal_year']+1
                and q['bgn_de']<=receipt[:8] and q['last_reprt_at']=='N' and q['pblntf_ty']=='A'
                and chain['receipt']==meta['receipt'] and chain['statement_hash']==meta['source_sha256']
                and datetime.fromisoformat(prior['observed_at'])<=datetime.fromisoformat(observed)<=cutoff
                and body['status']=='000' and int(body['total_page'])==int(body['page_no'])==1
                and int(body['total_count'])==len(body['list'])):return None
        annual=[x for x in body['list'] if '사업보고서' in x['report_nm'] and x['rcept_dt']>=receipt[:8]]
        row,=annual
        if (row['rcept_no']==receipt and row['rcept_dt']==receipt[:8] and row['stock_code']==code
            and row['corp_code']==prior['corp_code'] and '정정' not in row['report_nm']
            and not row.get('rm','').strip('연 ') and str(prior['fiscal_year'])+'.12' in row['report_nm']):
            return dict(prior,rechecked_at=observed)
    except (ValueError,TypeError,KeyError,AttributeError):pass
    return None

def audit_details(issuer,f,day):
    a=issuer.get('audit') or {}
    ev=a.get('original_document_evidence') or {}
    receipt=a.get('source_receipt_no','')
    base=dict(opinion='UNVERIFIED',going_concern='UNVERIFIED',basis='NO_USABLE_RECORD')
    if not (receipt and receipt==issuer.get('annual_receipt_no') and receipt[:8]<day and
            issuer.get('ticker')==f['code'] and not (issuer.get('disclosure_version') or {}).get('attachment_review_required')):
        return base
    if a.get('state') in ('FAIL','RISK'):return dict(base,opinion='CONFLICT_REVIEW',receipt=receipt)
    if f.get('audit_original') or f.get('audit_structured'):
        table=annual_table(issuer,receipt,day)
        if table:
            if ev and ev.get('sha256')!=table['source_sha256']:return dict(base,opinion='CONFLICT_REVIEW')
            return table
    if f.get('audit_original') and ev.get('opinion')=='적정의견' and ev.get('receipt_no')==receipt:
        return dict(basis='ANNUAL_ORIGINAL_TABLE_EXTRACT',opinion='UNQUALIFIED_RECORDED',
                    going_concern='NO_UNCERTAINTY_IN_TABLE' if ev.get('going_concern')=='-' else 'UNVERIFIED',
                    receipt=receipt,source_sha256=ev['sha256'])
    if f.get('audit_structured') and a.get('opinions') and set(a['opinions'])=={'적정의견'}:
        return dict(base,basis='STRUCTURED_ONLY',opinion='UNQUALIFIED_RECORDED',receipt=receipt)
    return base

def equity_screen(doc):
    if not doc:return {'state':'UNVERIFIED'}
    def get(field):
        values={r.get('thstrm_amount') for r in doc['rows'] if r['account_id']=='ifrs-full_'+field and r['sj_div']=='BS'}
        if len(values)!=1:return None
        s=values.pop()
        return int(s) if isinstance(s,str) and re.fullmatch(r'-?\d+',s) else None
    total=get('Equity')
    cap=get('IssuedCapital')
    owners=get('EquityAttributableToOwnersOfParent') if doc['statement_division']=='CFS' else total
    nci=get('NoncontrollingInterests')
    if (not cap or cap<0 or total is None or owners is None or
        doc['statement_division']=='CFS' and total!=owners+(nci or 0)):
        return dict(state='UNVERIFIED')
    return dict(state='BELOW_CAPITAL_REVIEW' if owners<cap else 'NO_DEFICIT_IN_STATEMENT',
                owners_equity_krw=owners,capital_krw=cap,receipt=doc['receipt'],division=doc['statement_division'])

def issuer_findings(row,issuer,scan,day):
    c=row['code']
    f=row['work_finance']
    event=row.get('event_review',{})
    hits=event.get('hits',[])
    coverage=event.get('coverage',{})
    result=dict(audit=audit_details(issuer,f,day),capital=f.get('period_equity',{}),
                continuity=scan['history'].get(c,[]),asof_flags=scan['latest'].get(c,[]))
    from work_krx_minimum import event_leads
    result['new_notice_leads']=event_leads(
        dict(report_nm=x['title'],rcept_no=x['receipt']) for x in hits if x.get('date','')>=day)
    for k,key,pattern in [('insolvency','B','회생|파산|부도'),('delisting','I','상장폐지'),
            ('management','I','관리종목'),('halt','I','거래정지|거래재개'),
            ('rights','I','분할|병합|증자|소각|감자|권리락|배당락|기준일')]:
        refs=[x['receipt'] for x in hits if re.search(pattern,re.sub(r'\s+','',x['title']))]
        state=coverage.get(key,'UNVERIFIED')
        if isinstance(state,dict):state='NO_MATCH_IN_TITLES' if state.get('status')=='COMPLETE_SEARCH' else 'UNVERIFIED'
        result[k]=dict(status='NOTICE_REVIEW' if refs else state,receipts=refs)
    return result

def notice_findings(c,day,hits,folder,scan):
    """Resolve only the identified historic notice, never the issuer's present trading status."""
    results=[]
    if not folder:return results
    for h in hits:
        n=h['receipt']
        if not re.fullmatch('[0-9]{14}',n) or n[:8]!=h['date'] or n[:8]>=day:continue
        p=folder/(n+'.json')
        if not p.is_file():continue
        try:
            d=json.loads(p.read_bytes())
            if d['status']!='BODY' or d['code']!=c or d['receipt']!=n or not re.fullmatch('[a-f0-9]{64}',d['xml_sha256']):continue
            cells=d['cells']
            title=re.sub(r'\s+','',h['title'])
            if re.sub(r'\s+','',cells[2])!=title:continue
            info=dict(receipt=n,source_sha256=d['xml_sha256'])
            if '거래정지및정지해제' in title:
                i=cells.index('4. 매매거래정지 해제일시')
                at=datetime.fromisoformat(cells[i+1]+'T'+cells[i+2])
                if n[:8]<=at.strftime('%Y%m%d')<day:
                    results.append(dict(info,finding='THIS_HALT_ENDED',release_kst=at.isoformat()))
            elif '배당을위한주주명부폐쇄' in title:
                record=cells[cells.index('기준일')+1]
                if datetime.fromisoformat(record).strftime('%Y%m%d')>day:
                    results.append(dict(info,finding='FUTURE_RECORD_DATE_ONLY',record_date=record))
            elif title=='주식소각결정':
                qty=int(cells[cells.index('보통주식 (주)')+1].replace(',',''))
                total=int(cells[cells.index('2. 발행주식 총수')+2].replace(',',''))
                match=[x for x in scan['history'].get(c,[]) if n[:8]<=x['day']<=day and
                       x.get('prior')==total and x.get('current')==total-qty and
                       x['flags']==['SHARES_CHANGED']]
                if len(match)==1 and qty>0:
                    results.append(dict(info,finding='CANCELLATION_QTY_MATCH_ONLY',quantity=qty,
                                        share_change_day=match[0]['day']))
        except (ValueError,IndexError,KeyError,TypeError,AttributeError):
            continue
    return results

def remaining_core(observations,details):
    """Use exact historical audit observations only; neither a headline nor a balance ratio is clearance."""
    known=set()
    audit=details.get('audit',{})
    if audit.get('opinion')=='UNQUALIFIED_RECORDED':
        known.add('audit_opinion')
        if audit.get('basis')=='ANNUAL_ORIGINAL_TABLE_EXTRACT' and audit.get('going_concern')=='NO_UNCERTAINTY_IN_TABLE':
            known.add('going_concern')
    # Only a version-bound, complete independent packet may resolve live checks.
    return dict(annual_table_observations=sorted(known),
                independently_clear=sorted(k for k,v in observations.items() if v.get('state')=='CLEAR'),
                unresolved=sorted(k for k in ('audit_opinion','going_concern','capital_impairment',
                    'insolvency','delisting_risk') if k not in observations))
