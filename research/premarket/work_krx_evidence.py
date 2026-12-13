"""Independent read-only input checks. No sender, no edits to source flags."""
import json, re, subprocess
from pathlib import Path
from datetime import datetime, timezone, timedelta
from hashlib import sha256,sha1

KST=timezone(timedelta(hours=9))
LEDGER='reports/c3_paper/paper_ledger.json'
FOLDER='receipts/c3_top5_daily'
def check(ok,reason):
    if not ok: raise ValueError(reason)

def snapshot(repo,expected,cutoff):
    """Verify the checkout against the commit independently resolved from the operating ref."""
    def git(*args):
        return subprocess.check_output(['git','-C',str(repo),*args],stderr=subprocess.DEVNULL).decode().strip()
    check(re.fullmatch('[a-f0-9]{40}',expected or '') and git('rev-parse','HEAD')==expected,'UNPINNED_HISTORY')
    stamp=datetime.fromisoformat(git('show','-s','--format=%cI',expected))
    check(stamp<=cutoff,'HISTORY_AFTER_CUTOFF')
    tree={}
    for line in git('ls-tree','-r',expected,'--',FOLDER,LEDGER).splitlines():
        meta,path=line.split('\t',1)
        if path==LEDGER or re.fullmatch(FOLDER+'/[^/]+[.]json',path):
            check(meta.startswith('100644 blob '),'HISTORY_MODE')
            tree[path]=meta.split()[2]
    paths={str(p.relative_to(repo)) for p in (repo/FOLDER).glob('*.json')}|{LEDGER}
    check(paths==set(tree) and len(paths)>1,'HISTORY_FILE_SET')
    for name,blob in tree.items():
        path=repo/name
        check(path.is_file() and path.resolve()==repo.resolve()/name,'HISTORY_FILE')
        raw=path.read_bytes()
        check(sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==blob,'HISTORY_BYTES')
    return dict(commit=expected,commit_time=stamp.isoformat(),files=len(tree),
                inventory_sha256=sha256(json.dumps(tree,sort_keys=True).encode()).hexdigest())

def history_check(repo,expected,cutoff,scope,blocked):
    try:
        meta=snapshot(repo,expected,cutoff)
        prior=scope['calendar_sessions']
        check(len(prior)==20 and prior==sorted(set(prior)) and prior[-1]<scope['asof'],'HISTORY_DATES')
        result=set()
        for p in (repo/FOLDER).glob('*.json'):
            x=json.loads(p.read_bytes())
            if p.stem not in prior and x.get('asof') not in prior:continue
            check(x.get('asof')==p.stem and isinstance(x.get('selected_codes'),list),'HISTORY_RECEIPT')
            result.update(x['selected_codes'])
        ledger=json.loads((repo/LEDGER).read_bytes())
        for x in ledger['positions'].values():
            plan=x['plan']
            if str(plan['selection_date']).replace('-','') in prior:result.add(plan['ticker'])
        check(all(re.fullmatch(r'[0-9A-Z]{6}',k) for k in result) and set(blocked)==result
              and sorted(result)==scope['blocked_codes'],'HISTORY_RECONCILIATION')
        return dict(meta,verified=True,blocked=sorted(result))
    except (ValueError,KeyError,TypeError,AttributeError,OSError,subprocess.CalledProcessError) as err:
        return dict(verified=False,reason=str(err)[:80],decision='HOLD')

def receipt_chain(code,meta,query,doc,day,observed,decision):
    check(query['corp_code']==meta['corp_code'] and query['pblntf_ty']=='A'
          and query['last_reprt_at']=='N' and query['bgn_de']<=meta['receipt'][:8]<day
          and query['end_de']==observed.astimezone(KST).strftime('%Y%m%d')>=day
          and observed<=decision,'DATES_OR_QUERY')
    rows=doc['list']
    check(doc['status']=='000' and int(doc['page_no'])==1 and int(doc['total_page'])==1
          and int(doc['total_count'])==len(rows) and len(rows)>0,'INCOMPLETE_INDEX')
    target=meta['receipt']
    period=meta['fiscal_year']+'.'+{'11013':'03','11012':'06','11014':'09','11011':'12'}[meta['report_code']]
    check(meta['closing_month']=='12','UNSUPPORTED_FISCAL_CALENDAR')
    hits=[]
    for x in rows:
        n=x['rcept_no']
        check(x['stock_code']==code and x['corp_code']==meta['corp_code']
              and re.fullmatch('[0-9]{14}',n) and x['rcept_dt']==n[:8]
              and query['bgn_de']<=n[:8]<=query['end_de'],'ISSUER_OR_FILING')
        if period in x['report_nm']:hits.append(x)
        if n[:8]>=target[:8] and n!=target and ('정정' in x['report_nm'] or n[:8]<=day):
            raise ValueError('NEWER_OR_CORRECTED_FILING')
    check(len(hits)==1 and hits[0]['rcept_no']==target and not hits[0].get('rm','').strip('연 ')
          and '정정' not in hits[0]['report_nm'] and '보고서' in hits[0]['report_nm'],'VERSION_CONFLICT')
    return dict(eligible=True,filing_date=target[:8],receipt=target,statement_hash=meta['source_sha256'],
        observed=observed.isoformat(),price_cutoff=day+' 15:30 KST',decision=decision.isoformat(),
        corrections='NO_CONFLICT_IN_COMPLETE_PERIODIC_INDEX',earnings_release=None)

def timing(folder,code,f,day,now):
    try:
        meta=f['statement']
        if not meta or 'ATTACHMENT_AMENDMENT_CONTENT_REVIEW' in f['local_flags']:
            return dict(eligible=False,reason='NO_VERIFIED_STATEMENT')
        key='dart_'+code
        idx=json.loads((folder/'index.json').read_bytes())
        if key not in idx['entries']:return dict(eligible=False,reason='NO_DATED_INDEX')
        item=idx['entries'][key]
        raw=(folder/(key+'.json')).read_bytes()
        check(idx['day']==day and item['url']=='https://opendart.fss.or.kr/api/list.json'
              and sha256(raw).hexdigest()==item['sha256'],'SOURCE_SCOPE')
        return receipt_chain(code,meta,item['query'],json.loads(raw),day,datetime.fromisoformat(item['observed']),now)
    except (KeyError,OSError,TypeError,ValueError,AttributeError) as err:
        return dict(eligible=False,reason=type(err).__name__+':'+str(err)[:55])

def original(folder,digest):
    if not re.fullmatch('[0-9a-f]{64}',str(digest)):return False
    try:
        data=(folder/digest).read_bytes()
        return bool(data and sha256(data).hexdigest()==digest)
    except OSError:return False

def market_documents(folder,day,pin,raw,cutoff,*,ohlc=None,dates=None,expiry=None):
    """Read independent, hash-pinned normalized KRX source exports. No fallback to WORK's own OHLC."""
    result={'session':False,'rights':False,'unresolved':[],'sources':{}}
    for category in ('session','rights'):
        try:
            info=json.loads((folder/'manifest.json').read_bytes())
            if category=='session' and 'official_api_definition' in info:
                from work_krx_provenance import verify_spec
                try:
                    if (info['asof']==day and info['price_set']==pin and dates and
                            verify_spec(folder,day,cutoff,info,dates)):
                        result['session']=True
                        result['sources']['session']='PINNED_KRX_ENDPOINT_DEFINITION'
                        continue
                except (KeyError,ValueError,OSError,TypeError,AttributeError):pass
            item=info[category]
            check(info['asof']==day and info['price_set']==pin and item['market_scope']==['KOSPI','KOSDAQ']
                  and item['asof']==day and item['complete'] is True and
                  re.fullmatch(r'https://(?:kind|data)\.krx\.co\.kr/[^\s]+',item['url'])
                  and datetime.fromisoformat(item['observed_at'])<=cutoff,'MARKET_DOCUMENT_SCOPE')
            data=(folder/(category+'.json')).read_bytes()
            check(sha256(data).hexdigest()==item['sha256'],'MARKET_DOCUMENT_HASH')
            doc=json.loads(data)
            check(doc['asof']==day and set(doc['rows'])==set(raw) and doc['kind']==category,
                  'MARKET_DOCUMENT_COVERAGE')
            if category=='session':
                from work_krx_provenance import FIELDS
                check(doc['basis']=='KRX_REGULAR_OHLC' and ohlc and set(ohlc)==set(raw) and all(
                    (r['market'],r['close'])==raw[c] and
                    tuple(r[k] for k in ('open','high','low','close'))==tuple(int(ohlc[c][k]) for k in FIELDS)
                    for c,r in doc['rows'].items()),'PRICE_MISMATCH')
            else:
                check(doc['basis']=='KRX_EFFECTIVE_CORPORATE_ACTIONS' and all(
                    isinstance(r,dict) and r.get('market')==raw[c][0] for c,r in doc['rows'].items()),'RIGHTS_SCOPE')
                # Coverage means known at observation, effective through entry expiry.
                observed=datetime.fromisoformat(item['observed_at'])
                check(dates and dates[-1]==day and expiry and
                    datetime.fromisoformat(doc['effective_from'])<=datetime.strptime(dates[0],'%Y%m%d').replace(tzinfo=KST)
                    and datetime.fromisoformat(doc['effective_through'])>=datetime.fromisoformat(expiry)
                    and datetime.strptime(day,'%Y%m%d').replace(tzinfo=KST)<=datetime.fromisoformat(doc['known_at'])<=observed
                    and original(folder,doc['original_sha256'])
                    and original(folder,doc['revision_index_sha256']),'RIGHTS_EFFECTIVE_SCOPE')
                result['unresolved']=[c for c,r in doc['rows'].items()
                    if r.get('status')!='NO_EVENT' or r.get('revision_chain_complete') is not True]
            result[category]=True
            result['sources'][category]=item['sha256']
        except (KeyError,ValueError,OSError,TypeError,AttributeError) as err:
            result['sources'][category]=str(err) if isinstance(err,ValueError) else type(err).__name__
    return result

def sector_excluding_self(folder,dates,view,codes,cutoff):
    """Re-use DOTS rules with issuer removed from sector and market. Peer position is diagnostic only."""
    from swing_growth_sector import sector_pulse,sector_peer_diagnostics,number
    from zipfile import ZipFile
    doc=json.loads(folder.read_bytes())
    roster=doc['membership']
    watch=dates[-40:]
    if set(roster)!=set(watch):return {}
    membership={d:{r['code']:r['industry'] for r in roster[d]} for d in watch}
    raw={}
    with ZipFile(view) as z:
        for d in watch:
            raw[d]={}
            for ep in ('stk','ksq'):
                for row in json.loads(z.read(f'krx_source/{ep}_bydd_trd_{d}.json'))['OutBlock_1']:
                    c=row['ISU_CD']
                    try:delta=float(row['FLUC_RT'].replace(',',''))
                    except (AttributeError,ValueError):delta=None
                    raw[d][c]=(number(row['ACC_TRDVAL']),delta)
    result={}
    for c in codes:
        industry=membership[watch[-1]].get(c)
        if not industry or any(membership[d].get(c)!=industry for d in watch):continue
        others={d:{k:v for k,v in raw[d].items() if k!=c} for d in watch}
        rest={d:{k:v for k,v in membership[d].items() if k!=c} for d in watch}
        pulse=sector_pulse(watch,others,rest)
        group=pulse.get(industry)
        if not group or group.get('coverage')!='COMPLETE_5_10_20':continue
        relative=sector_peer_diagnostics(watch,raw,membership,pulse,[c])[c]
        if any(relative['windows'].get(str(n),{}).get('issuer_vs_same_industry_mean_daily_pp') is None
               for n in (5,10,20)):continue
        result[c]=dict(industry=industry,peer_only=group,relative=relative)
    return result

def business_match(c,ref,sector,day,folder,cutoff):
    try:
        if not ref or not (datetime.fromisoformat(ref["effective_at"]).utcoffset() is not None and datetime.fromisoformat(ref["published_at"])<=datetime.fromisoformat(ref["observed_at"])<=cutoff and
                datetime.fromisoformat(ref["effective_at"]).astimezone(KST).strftime("%Y%m%d")<=day and
                original(folder,ref["document_sha256"])):return False
    except (KeyError,TypeError,ValueError,AttributeError):return False
    return bool(ref and ref.get('code')==c and ref.get('industry')==sector and ref.get('major_products')
        and ref.get('source')=='KIND_OFFICIAL_PRIMARY_BUSINESS' and ref.get('asof')==day
        and re.fullmatch(r'https://kind\.krx\.co\.kr/[^\s]+',str(ref.get('url','')))
        and re.fullmatch('[0-9a-f]{64}',str(ref.get('document_sha256','')))
        and ref.get('business_match') is True)

def events(folder,code,meta,day,cutoff):
    """A title hit is a review lead only. A negative search never clears an active restriction."""
    out={'hits':[],'income_notices':[],'coverage':{},'clearance':False}
    for kind in ('B','I'):
        try:
            idx=json.loads((folder/'index.json').read_bytes())
            k=kind+'_'+code
            item=idx['entries'][k]
            q=item['query']
            check(idx['day']==day and q['corp_code']==meta['corp_code'] and q['end_de']==day
                  and q['bgn_de']==day[:4]+'0101' and q['last_reprt_at']=='N' and q['pblntf_ty']==kind
                  and item['url']=='https://opendart.fss.or.kr/api/list.json'
                  and datetime.fromisoformat(item['observed'])<=cutoff,'QUERY')
            if item['status']=='013':
                out['coverage'][kind]='NO_ROWS_RETURNED'
                continue
            buf=(folder/(k+'.json')).read_bytes()
            check(sha256(buf).hexdigest()==item['sha256'],'INDEX_HASH')
            body=json.loads(buf)
            rows=body['list']
            check(body['status']=='000' and int(body['total_page'])==int(body['page_no'])==1
                  and len(rows)==int(body['total_count'])==len({x['rcept_no'] for x in rows})
                  and all(x['stock_code']==code and x['corp_code']==q['corp_code']
                    and q['bgn_de']<=x['rcept_dt']<=day and x['rcept_dt']==x['rcept_no'][:8]
                    for x in rows),'SCOPE')
            out['coverage'][kind]=dict(status='COMPLETE_SEARCH',count=len(rows),sha256=item['sha256'])
            for x in rows:
                title=x['report_nm'].strip()
                record=dict(date=x['rcept_dt'],receipt=x['rcept_no'],title=title)
                if '잠정' in title and '실적' in title:
                    out['income_notices'].append(record)
                if re.search('거래정지|거래재개|관리종목|상장폐지|회생절차|부도|파산|자본잠식|주식소각|권리락|배당락|유상증자|무상증자|감자결정|기준일|주식분할|주식병합|감사의견',re.sub(r'\s+','',title)):
                    out['hits'].append(record)
        except (AttributeError,KeyError,TypeError,ValueError,OSError):
            out['coverage'][kind]='UNVERIFIED'
    return out
