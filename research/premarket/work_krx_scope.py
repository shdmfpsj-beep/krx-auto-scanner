"""Keep source coverage, per-issuer findings and order authorization separate."""
import json
from datetime import datetime
from hashlib import sha256
from work_krx_evidence import KST, timing, market_documents

def scope(day,pin,days,raw,expiry,cutoff,saved,folder=None,manifest=None,snapshot=None,ohlc=None):
    # A rights-only supplement need not recertify the already pinned price export.
    result=dict(saved)
    result['sources']=dict(saved.get('sources',{}))
    if folder is not None:
        data=(folder/'manifest.json').read_bytes()
        if not manifest or sha256(data).hexdigest()!=manifest:raise ValueError('MANIFEST_PIN')
        doc=json.loads(data)
        if doc['asof']!=day or doc['price_set']!=pin:raise ValueError('MANIFEST_SCOPE')
        extra=market_documents(folder,day,pin,raw,cutoff,ohlc=ohlc,dates=days,expiry=expiry)
        if 'session' in doc or 'official_api_definition' in doc:
            result.update(session=extra['session'],price_scope=extra['price_scope'])
            result['sources']['session']=extra['sources'].get('session')
        result.update(rights=extra['rights'],unresolved=extra['unresolved'])
        result['sources']['rights']=extra['sources'].get('rights')
    return describe(result,days,expiry,snapshot)

def describe(result,days,expiry,snapshot=None):
    ok=result.get('rights') is True
    item=(snapshot or {}).get('kind_sources',{}).get('issue',{})
    details=dict(required_from=days[0],required_through=expiry,
                 state='VERIFIED' if ok else 'INCOMPLETE',
                 rights_source=result.get('sources',{}).get('rights') or 'NO_RIGHTS_MANIFEST',
                 pending_codes=result.get('unresolved',[]))
    if item:
        details['kind_listing_range']=item['range']
        details['kind_sha256']=item['sha256']
        details['listing_covers_entry_date']=item['range'][1]>=datetime.fromisoformat(expiry).astimezone(KST).strftime('%Y%m%d')
        details['kind_basis']='LISTING_DATE_ONLY'
    if not ok:
        details['missing_proof']=['EFFECTIVE_EVENTS_INCLUDING_EX_RIGHTS_AND_DIVIDENDS',
                                  'PRICE_ADJUSTMENT_DATES','REVISION_COVERAGE_THROUGH_ENTRY']
    result['rights_scope']=details
    return result

def periodic(row,folder,day,cutoff):
    """Verify the particular annual filing, allowing later quarterly reports."""
    f=row['work_finance']
    details=row['issuer_findings']
    a=details.get('audit',{})
    periods=f.get('period_equity',{})
    if periods:details['capital']=periods
    if not folder or not f.get('statement') or not a.get('receipt'):return
    status=details['periodic_check']=dict(state='UNVERIFIED')
    try:
        meta=f['statement']
        recent=timing(folder,row['code'],f,day,cutoff)
        if not recent.get('eligible'):return
        key='dart_'+row['code']
        item=json.loads((folder/'index.json').read_bytes())['entries'][key]
        data=(folder/(key+'.json')).read_bytes()
        if sha256(data).hexdigest()!=item['sha256']:return
        annual=periods['annual']
        current=periods['interim']
        if not (a['basis']=='ANNUAL_ORIGINAL_TABLE_EXTRACT' and
                a['corp_code']==meta['corp_code'] and str(int(meta['fiscal_year'])-1)==str(a['fiscal_year'])
                and a['division']==annual['division']==current['division']==meta['statement_division']=='CFS'
                and annual['receipt']==a['receipt'] and current['receipt']==meta['receipt']
                and item['query']['bgn_de']<=a['receipt'][:8]<day
                and datetime.fromisoformat(a['observed_at'])<=cutoff):return
        all_rows=json.loads(data)['list']
        hits=[x for x in all_rows if str(a['fiscal_year'])+'.12' in x['report_nm']]
        if (len(hits)!=1 or hits[0]['rcept_no']!=a['receipt'] or
                not hits[0]['report_nm'].startswith('사업보고서') or hits[0].get('rm','').strip('연 ')):
            status['state']='ANNUAL_VERSION_REVIEW'
            return
        status.update(state='MATCHED_IN_PERIODIC_INDEX',through=item['query']['end_de'],
                      annual=a['receipt'],interim=meta['receipt'],index_sha256=item['sha256'],
                      observed=item['observed'],audit_attachments='SEPARATE_SCOPE_UNVERIFIED')
    except (OSError,KeyError,TypeError,ValueError,AttributeError):
        return
