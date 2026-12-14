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

def rights_pending(folder,doc,raw):
    """Match both reviewed source tables to the claimed scope before interpreting a row."""
    def table(key):
        obj=json.loads((folder/doc[key]).read_bytes())
        check(all(obj[k]==doc[k] for k in ('asof','effective_from','effective_through','known_at'))
              and obj['complete'] is True and isinstance(obj['rows'],list),'INCOMPLETE_SOURCE')
        rows={x['code']:x for x in obj['rows']}
        check(len(rows)==len(obj['rows']) and set(rows)==set(raw),'SOURCE_UNIVERSE')
        return rows
    events=table('original_sha256')
    revisions=table('revision_index_sha256')
    pending=[]
    for c,row in doc['rows'].items():
        event,revision=events[c],revisions[c]
        if not isinstance(row,dict) or row.get('market')!=raw[c][0]:
            pending.append(c)
            continue
        ident=event.get('document_id')
        if not (event.get('market')==revision.get('market')==raw[c][0]
                and isinstance(ident,str) and ident.strip() and ident==revision.get('latest_document_id')==row.get('document_id')
                and event.get('status')==row.get('status')=='NO_EVENT'
                and revision.get('complete') is True and row.get('revision_chain_complete') is True):
            pending.append(c)
    return pending

def business_source(folder,ref):
    # Restrict automatic matches to explicit, reviewed structured records.
    source=json.loads((folder/ref['document_sha256']).read_bytes())
    return bool(re.fullmatch(r'[0-9]{14}',ref['receipt']) and ref['corp_name'].strip()
        and source['receipt']==ref['receipt'] and source['url']==ref['url']
        and all(source[k]==ref[k] for k in ('corp_name','code','industry','major_products','published_at','effective_at'))
        and ref['receipt'][:8]==datetime.fromisoformat(ref['published_at']).astimezone(KST).strftime('%Y%m%d'))

def historical_prices(folder,item,day,cutoff,ohlc):
    """Read an independently reviewed MDCSTAT015 export, never issue a network request.
    The CSV has no inherent query date. Require its original dated download receipt.
    """
    public='https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015'
    member='https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020101'
    check(item['url'] in (public,member)
          and original(folder,item['download_receipt_sha256']),'NO_EXPORT_RECEIPT')
    ticket=json.loads((folder/item['download_receipt_sha256']).read_bytes())
    if item['url']==member:
        # The MDI shell URL can stay fixed while another tab (such as industry) is selected.
        check(ticket.get('url')==member and ticket.get('active_screen')=='12001'
              and ticket.get('title')=='전종목 시세','ACTIVE_SCREEN_MISMATCH')
    observed=datetime.fromisoformat(item['observed_at'])
    check(ticket['screenId']=='MDCSTAT015' and ticket['trdDd']==day and ticket['mktId']=='ALL'
          and ticket['sha256']==item['sha256'] and ticket['observed_at']==item['observed_at']
          and ticket['share']=='1' and ticket['money']=='1' and observed.utcoffset() is not None
          and day<observed.astimezone(KST).strftime('%Y%m%d') and observed<=cutoff,'QUERY_DATE_OR_UNITS')
    blob=(folder/'session.csv').read_bytes()
    check(sha256(blob).hexdigest()==item['sha256'],'CSV_HASH')
    result=compare_prices(blob,day,ohlc)
    check(result['missing']==0,'INCOMPLETE_EXPORT')
    return result

def compare_prices(blob,day,ohlc):
    # Measured overlap only. Never treat an incomplete CSV as market evidence.
    import csv,io
    from work_krx_provenance import FIELDS
    try:text=blob.decode('utf-8-sig')
    except UnicodeDecodeError:text=blob.decode('cp949')
    reader=csv.DictReader(io.StringIO(text,newline=''),strict=True)
    names=reader.fieldnames or []
    check(len(names)==len(set(names)) and set('종목코드 시장구분 시가 고가 저가 종가 거래량 거래대금'.split())<=set(names),'CSV_HEADERS')
    def integer(value):
        check(re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)',value),'INVALID_NUMBER')
        return int(value.replace(',',''))
    seen=set()
    mismatch={'ACC_TRDVOL':0,'ACC_TRDVAL':0}
    for row in reader:
        code=row['종목코드']
        m=row['시장구분']
        if m=='KONEX' and code not in ohlc:continue
        if m=='KOSDAQ GLOBAL':m='KOSDAQ'
        check(code not in seen and code in ohlc and None not in row,'UNKNOWN_OR_DUPLICATE')
        source=ohlc[code]
        check((source['ISU_CD'],source['BAS_DD'],source['MKT_NM'])==(code,day,m)
            and all(integer(row[k])==int(source[f]) for k,f in zip(('시가','고가','저가','종가'),FIELDS)),
            'PRICE_MISMATCH')
        seen.add(code)
        for label,key in [('거래량','ACC_TRDVOL'),('거래대금','ACC_TRDVAL')]:
            mismatch[key]+=integer(row[label])!=int(source[key])
    check(seen,'EMPTY_EXPORT')
    return dict(day=day,rows=len(seen),missing=len(set(ohlc)-seen),activity_basis='SCREEN_ALL_TRADES_API_SCOPE_UNVERIFIED',
                activity_mismatches=mismatch)

def market_documents(folder,day,pin,raw,cutoff,*,ohlc=None,dates=None,expiry=None):
    """Read independent, hash-pinned normalized KRX source exports. No fallback to WORK's own OHLC."""
    result={'session':False,'rights':False,'unresolved':[],'sources':{}}
    for category in ('session','rights'):
        # Sparse list mode never requires legacy per-ticker negatives or revision files.
        if category=='rights' and (folder/'manifest.json').is_file():
            try:
                if 'lists' in json.loads((folder/'manifest.json').read_bytes()):continue
            except (ValueError,OSError,TypeError):pass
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
            if category=='session' and item.get('format')=='MDCSTAT015_CSV':
                import csv
                check(ohlc and set(ohlc)==set(raw) and all(
                    raw[c]==(r['MKT_NM'],int(r['TDD_CLSPRC'])) for c,r in ohlc.items()),'PRICE_SCOPE')
                try:result['export']=historical_prices(folder,item,day,cutoff,ohlc)
                except csv.Error as error:raise ValueError('INVALID_CSV') from error
                result['session']=True
                result['sources']['session']=item['sha256']
                continue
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
                check(doc['basis']=='KRX_EFFECTIVE_CORPORATE_ACTIONS' and isinstance(doc['rows'],dict),'RIGHTS_SCOPE')
                # Coverage means known at observation, effective through entry expiry.
                observed=datetime.fromisoformat(item['observed_at'])
                check(dates and dates[-1]==day and expiry and
                    datetime.fromisoformat(doc['effective_from'])<=datetime.strptime(dates[0],'%Y%m%d').replace(tzinfo=KST)
                    and datetime.fromisoformat(doc['effective_through'])>=datetime.fromisoformat(expiry)
                    and datetime.strptime(day,'%Y%m%d').replace(tzinfo=KST)<=datetime.fromisoformat(doc['known_at'])<=observed
                    and original(folder,doc['original_sha256'])
                    and original(folder,doc['revision_index_sha256']),'RIGHTS_EFFECTIVE_SCOPE')
                result['unresolved']=rights_pending(folder,doc,raw)
            result[category]=True
            result['sources'][category]=item['sha256']
        except (KeyError,ValueError,OSError,TypeError,AttributeError) as err:
            result['sources'][category]=str(err) if isinstance(err,ValueError) else type(err).__name__
    result['price_scope']=price_scope(result,day,dates)
    return result

def price_scope(checks,day,dates):
    # The existing gate refers only to signal-day prices. Never carry that result to another day.
    calendar=list(dates or [day])
    if not calendar or calendar[-1]!=day or calendar!=sorted(set(calendar)):
        raise ValueError('PRICE_SCOPE_CALENDAR')
    source=checks.get('sources',{}).get('session')
    covered=[]
    if checks.get('session') is True:
        covered=calendar if source=='PINNED_KRX_ENDPOINT_DEFINITION' else [day]
    return dict(asof=day,asof_ohlc=day in covered,verified_dates=covered,source=source,
        lookback_sessions=len(calendar),full_lookback_ohlc=(covered==calendar),
        activity_scope='NOT_CERTIFIED_BY_OHLC')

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
    markets={d:{} for d in watch}
    with ZipFile(view) as z:
        for d in watch:
            raw[d]={}
            for ep in ('stk','ksq'):
                for row in json.loads(z.read(f'krx_source/{ep}_bydd_trd_{d}.json'))['OutBlock_1']:
                    c=row['ISU_CD']
                    try:delta=float(row['FLUC_RT'].replace(',',''))
                    except (AttributeError,ValueError):delta=None
                    markets[d][c]=ep
                    raw[d][c]=(number(row['ACC_TRDVAL']),delta)
    result={}
    for c in codes:
        industry=membership[watch[-1]].get(c)
        if not industry or any(membership[d].get(c)!=industry for d in watch):continue
        market=markets[watch[-1]].get(c)
        if not market or any(markets[d].get(c)!=market for d in watch):continue
        local={d:{k:v for k,v in raw[d].items() if markets[d][k]==market} for d in watch}
        local_groups={d:{k:membership[d][k] for k in local[d]} for d in watch}
        others={d:{k:v for k,v in local[d].items() if k!=c} for d in watch}
        rest={d:{k:v for k,v in local_groups[d].items() if k!=c} for d in watch}
        pulse=sector_pulse(watch,others,rest)
        group=pulse.get(industry)
        if not group or group.get('coverage')!='COMPLETE_5_10_20':continue
        relative=sector_peer_diagnostics(watch,local,local_groups,pulse,[c])[c]
        if any(relative['windows'].get(str(n),{}).get('issuer_vs_same_industry_mean_daily_pp') is None
               for n in (5,10,20)):continue
        result[c]=dict(industry=industry,peer_only=group,relative=relative)
    return result

def business_match(c,ref,sector,day,folder,cutoff):
    try:
        if not ref or not (datetime.fromisoformat(ref["effective_at"]).utcoffset() is not None and datetime.fromisoformat(ref["published_at"])<=datetime.fromisoformat(ref["observed_at"])<=min(cutoff,datetime.strptime(day,"%Y%m%d").replace(hour=15,minute=30,tzinfo=KST)) and
                datetime.fromisoformat(ref["effective_at"]).astimezone(KST).strftime("%Y%m%d")<=day and
                original(folder,ref["document_sha256"]) and business_source(folder,ref)):return False
    except (KeyError,TypeError,ValueError,AttributeError,OSError):return False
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
            observed=datetime.fromisoformat(item['observed'])
            end=q['end_de']
            check(idx['day']==day and q['corp_code']==meta['corp_code']
                  and re.fullmatch('[0-9]{8}',end) and day<=end<=observed.astimezone(KST).strftime('%Y%m%d')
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
                    and q['bgn_de']<=x['rcept_dt']<=end and x['rcept_dt']==x['rcept_no'][:8] and re.fullmatch('[0-9]{14}',x['rcept_no'])
                    for x in rows),'SCOPE')
            out['coverage'][kind]=dict(status='COMPLETE_SEARCH',count=len(rows),sha256=item['sha256'],through=end,observed=item['observed'])
            for x in rows:
                title=x['report_nm'].strip()
                record=dict(date=x['rcept_dt'],receipt=x['rcept_no'],title=title)
                if x['rcept_dt']<=day and '잠정' in title and '실적' in title:
                    out['income_notices'].append(record)
                if re.search('거래정지|거래재개|관리종목|정리매매|상장적격성실질심사|기준가격조정|상장폐지|회생절차|부도|파산|자본잠식|주식소각|권리락|배당락|유상증자|무상증자|감자결정|기준일|분할|병합|합병|감사의견',re.sub(r'\s+','',title)):
                    out['hits'].append(record)
        except (AttributeError,KeyError,TypeError,ValueError,OSError):
            out['coverage'][kind]='UNVERIFIED'
    return out

def scoped_risks(path,sha,asof,pin,cutoff):
    """Keep envelope failures global and quarantine an invalid issuer in isolation."""
    from ultimate_daily_work import checked_json,CORE,OFFICIAL_KRX,OFFICIAL_DART,evidence_valid
    from swing_core_finance import indexed
    bundle=checked_json(path,sha)
    check(bundle.get('schema')=='WORK_DAILY_CORE_RISK_EVIDENCE_V1' and bundle.get('asof')==asof
          and bundle.get('native_archive_sha256')==pin and bundle.get('trade_approved') is False
          and bundle.get('live_delivery') is False,'WORK_HANDOFF_SCOPE_MISMATCH')
    valid={};invalid={}
    for code,row in indexed(bundle['rows'],'code').items():
        try:
            check(row['asof']==asof and re.fullmatch('[0-9a-f]{64}',row['geometry_sha256'])
                  and isinstance(row['core'],dict) and set(row['core'])<=CORE,'ROW_SCOPE')
            core=dict(row['core'])
            market=row.get('market_evidence',{})
            check(isinstance(market,dict) and all(isinstance(x,dict) for x in market.values()),'MARKET_FORMAT')
            # One KRX receipt can serve both consumers only when both contracts match.
            receipt=market.get('delisting',{})
            if ('delisting_risk' not in core and receipt.get('covers_delisting_risk') is True
                    and receipt.get('field')=='delisting' and receipt.get('url')==receipt.get('official_url')
                    and receipt.get('document_sha256')==receipt.get('source_sha256')
                    and evidence_valid(receipt,code,asof,cutoff,OFFICIAL_KRX)):
                core['delisting_risk']=receipt
            # Preserve other confirmed vetoes even if a sibling field is invalid.
            usable={}
            for field,value in core.items():
                try:
                    if evidence_valid(value,code,asof,cutoff,OFFICIAL_KRX if field=='delisting_risk' else OFFICIAL_DART):
                        usable[field]=value
                except (KeyError,ValueError,TypeError,AttributeError):pass
            if len(usable)!=len(core):invalid[code]='INVALID_CORE_FIELD'
            valid[code]=dict(row,core=usable)
        except (KeyError,ValueError,TypeError,AttributeError):
            invalid[code]='INVALID_ISSUER_PACKET'
    return valid,bundle.get('duplicate_scope'),invalid

def technical_row(x,proof):
    score=x['research_score']
    return dict(code=x['code'],name=x['name'],price_state=x['price_state'],bucket=x['bucket'],
        nextgen_entry_status=x.get('nextgen_entry_status'),
        engine_status_mismatch=(x.get('nextgen_entry_status')!=x['price_state']
            if x.get('nextgen_entry_status') else None),asof=x['asof'],close=x['close'],
        band=x['band'],stop=x['stop'],risk_pct=x['risk_pct'],r1=x['r1'],r2=x['r2'],
        valid_until=x['entry_valid_until'],route=x['route'],points=score['observed_points'],
        weight=score['observed_weight'],inputs=x['score_input'],ranking_applied=x['ranking_applied'],
        finance=x['work_finance']['ranking_basis'],market_pending=x.get('market_pending',[]),
        unresolved=x['core_risk_reasons']+[k for k,v in proof.items() if not v],
        events=x.get('event_review'),findings=x['issuer_findings'],risk_scope=x['risk_scope'],
        weekly=x['entry_quality'],approved=False)
