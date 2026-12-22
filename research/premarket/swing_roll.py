"""SWING session private adapter. Does not grant trade or delivery permissions."""
import csv,io,json,zipfile,re,hashlib
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from c3_source_archive import check_rows,ENDPOINTS
from v3_daily_join import increment,sha,require
from v3_swing import evaluate,plan

from datetime import timedelta
import os
DAY=os.environ.get("SWING_SESSION","20261221")
KST=ZoneInfo('Asia/Seoul')
BASE='c2d6265b408c0416ba09dfba033c39cfa80d8ee2b45f07b1bdcbd5fe74ee58bb'
TRADING=datetime.strptime(os.environ.get('SWING_TRADING','20261222'),'%Y%m%d').replace(tzinfo=KST)
START=TRADING.replace(hour=8)
END=TRADING.replace(hour=15,minute=30)
ASOF=datetime.strptime(DAY,'%Y%m%d').replace(tzinfo=KST)
require(ASOF<TRADING)
NAMES=['KRX_session_'+DAY+'.zip','KRX_12025_delta_'+DAY+'.zip','V3_session_classification_'+DAY+'.json']

def zipped(files):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for n,b in files.items():z.writestr(n,b)
    return buf.getvalue()

def current(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        fields={m:e+'_'+DAY+'.json' for m,e in ENDPOINTS.items()}
        require(sorted(z.namelist())==sorted(fields.values()))
        result={}
        for m,f in fields.items():
            rows=json.loads(z.read(f))['OutBlock_1']
            check_rows(rows,DAY,m)
            for t in rows:
                require(t['ISU_CD'] not in result)
                result[t['ISU_CD']]=t
        return result

def verify_files(rows,inputs,dates,now,expected=None):
    require(now.astimezone(KST)>=START)
    session,sectors,snap=[inputs[n] for n in NAMES]
    with zipfile.ZipFile(io.BytesIO(session)) as z:
        m=json.loads(z.read('manifest.json'))
        r=json.loads(z.read(m['session']['download_receipt_sha256']))
        data=z.read('session.csv')
        require(m['asof']==r['trdDd']==DAY and str(r['active_screen'])=='12001' and r['mktId']=='ALL')
        require(sha(data)==r['sha256']==m['session']['sha256'])
        seen=set()
        for v in csv.DictReader(io.StringIO(data.decode('cp949'))):
            if v['시장구분']=='KONEX':continue
            c=v['종목코드']
            require(c in rows and c not in seen)
            seen.add(c)
            t=rows[c]
            require(v['시장구분'].split()[0].replace('KOSDAQ글로벌','KOSDAQ')==t['MKT_NM'])
            for a,b in zip(('시가','고가','저가','종가','거래량','거래대금'),('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')):
                n=v[a].replace(',','').strip()
                require(int(n if n not in ('-','') else 0)==int(t[b]))
        require(seen==set(rows))
    with zipfile.ZipFile(io.BytesIO(sectors)) as z:
        seen=set()
        for market in ENDPOINTS:
            f=z.read('sector_history/'+DAY+'/'+market+'.csv')
            for v in csv.DictReader(io.StringIO(f.decode('cp949'))):
                c=v['종목코드']
                require(c not in seen and c in rows and rows[c]['MKT_NM']==market)
                require(int(v['종가'].replace(',',''))==int(rows[c]['TDD_CLSPRC']))
                seen.add(c)
        require(seen==set(rows))
    x=json.loads(snap)
    require(x['source_sha256']==m['price_set'] and (expected is None or expected==m['price_set']))
    require(x['asof']==DAY and x['trade_approved'] is False and x['delivery_authorized'] is False and x.get('orders_enabled',False) is False)
    require(all(x.get(k) is True for k in ('regular_session_certified','source_complete','duplicate_scope_verified','signal_active')))
    h=x['history']
    require(h['verified'] is True and h['sessions']==dates[-21:-1] and isinstance(h['blocked'],list))
    require(datetime.fromisoformat(x['expiry']).astimezone(KST)==END and now<datetime.fromisoformat(x['expiry']))
    ds=x['candidate_disposition']
    require(len(ds)==len({t['code'] for t in ds}) and all(t['asof']==DAY and int(rows[t['code']]['TDD_CLSPRC'])==t['close'] for t in ds))
    return x

def reviewed_sector_inputs(document, snapshot, rows):
    """Accept only explicitly reviewed, current-session official sector inputs."""
    if document is None:
        return {}
    require(document['schema']=='DOTS_DAILY_OFFICIAL_SECTOR_V1')
    require(document['asof']==snapshot['asof'] and document['source_sha256']==snapshot['source_sha256'])
    require(document['trade_approved'] is False and document['delivery_authorized'] is False)
    from urllib.parse import urlsplit
    result={}
    for item in document['rows']:
        c=item['code']
        require(c in rows and c not in result)
        require(item['official'] is True and type(item['sector_evidence']) is bool)
        url=urlsplit(item['source_url'])
        require(url.scheme=='https' and bool(url.hostname) and url.username is None and url.password is None)
        require(isinstance(item['basis'],str) and bool(item['basis'].strip()))
        require(item['peer_coverage']=='VERIFIED_DATED_ROSTER')
        if item['sector_evidence']:
            require(item['business_relationship_verified'] is True and item['multi_window_leading'] is True)
        result[c]=15 if item['sector_evidence'] else 0
    return result

def standalone(prior,delta,baseline,inputs,now,chain=()):
    """Use the unmodified pool. Require separately sourced audit records for standalone data."""
    from swing_pool import pool
    require(sha(prior) in (BASE,'0cd5c20500f1aa8440152c0f91680e30a35a257251ac5a7f8b7f347f77606c5d'))
    rows=current(delta)
    with zipfile.ZipFile(io.BytesIO(prior)) as z:
        m=json.loads(z.read('krx_source_manifest.json'))
        dates=m['session_dates'][:]
        saved={}
        batch=[]
        for day,blob,session,sector in chain:
            require(dates[-1]<day<DAY)
            prev=dates[-1]
            dates=dates[1:]+[day]
            batch.append(dict(asof=day,previous=prev,session_dates=dates,raw_sha256=sha(blob),session_sha256=sha(session),**{'12025_delta_sha256':sha(sector)}))
            saved['KRX_session_'+day+'.zip']=session
            saved['KRX_12025_delta_'+day+'.zip']=sector
            if day>=DAY:raise ValueError()
            with zipfile.ZipFile(io.BytesIO(blob)) as past:
                for e in ENDPOINTS.values():
                    name=e+'_'+day+'.json'
                    saved[name]=past.read(name)
        dates=dates[1:]+[DAY]
        require(len(dates)==60 and dates==sorted(set(dates)) and dates[-2]==(chain[-1][0] if chain else '20261218'))
        x=verify_files(rows,inputs,dates,now)
        require(x['source_sha256']==sha(delta))
        hist=x['history']
        require(re.fullmatch('[a-f0-9]{64}',hist['inventory_sha256']) and re.fullmatch('[a-f0-9]{40}',hist['commit']))
        req=dict(asof=DAY,previous=dates[-2],session_dates=dates,raw_sha256=x['source_sha256'],session_sha256=sha(inputs[NAMES[0]]))
        req['12025_delta_sha256']=sha(inputs[NAMES[1]])
        idx,h=increment(baseline,batch+[req],{**saved,**inputs}.__getitem__,now)
        hashes={f['file']:f['sha256'] for f in m['files']}
        files={}
        manifest=dict(asof=DAY,session_dates=dates,files=[],source='SWING independent day')
        series={c:[] for c in rows}
        with zipfile.ZipFile(io.BytesIO(delta)) as today:
            for d in dates:
                for market,e in ENDPOINTS.items():
                    name=e+'_'+d+'.json'
                    path='krx_live_attempt/'+name
                    b=today.read(name) if d==DAY else saved[name] if name in saved else z.read(path)
                    require(d==DAY or name in saved or sha(b)==hashes[name])
                    files[path]=b
                    manifest['files'].append(dict(file=name,sha256=sha(b)))
                    for t in json.loads(b)['OutBlock_1']:
                        c=t['ISU_CD']
                        require(t['BAS_DD']==d)
                        if c not in series:continue
                        try:o,hi,lo,cl,v=[int(t[k]) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL')]
                        except (ValueError,TypeError):continue
                        if 0<lo<=min(o,cl)<=max(o,cl)<=hi and v>0:series[c].append([d,o,hi,lo,cl,v])
    tech={}
    for c,b in series.items():
        if len(b)!=60:continue
        row=dict(code=c,close=b[-1][4],bucket='WATCH',band=None)
        score=evaluate(b,row,dict(points={'sector':None}),False)['parts'][0]
        tech[c]=dict(score=score,close=row['close'],pullback=plan(b,False),early=plan(b,True))
    require(tech)
    files['krx_source_manifest.json']=json.dumps(manifest)
    # The two audit inputs must be independently recorded, never inferred from last day's signals.
    for name in ('entry_geometry_audit','duplicate_signal_audit'):
        require(isinstance(x.get(name),dict))
        files[name+'.json']=json.dumps(x[name])
    require(x['entry_geometry_audit']['asof']==DAY and x['entry_geometry_audit']['entry_valid_until']==x['expiry'])
    require(x['duplicate_signal_audit']['sessions']==20 and set(x['duplicate_signal_audit']['blocked_codes'])==set(hist['blocked']))
    # Optional reviewed input must be supplied through the verified private input scope.
    reviewed=inputs.get('SWING_REVIEWED_SECTOR_'+DAY+'.json')
    sector=reviewed_sector_inputs(json.loads(reviewed) if reviewed is not None else None,x,rows)
    dispositions={t['code']:t['bucket'] for t in x['candidate_disposition']}
    scored=dict(asof=DAY,source_sha256=x['source_sha256'],rows=[
        dict(code=c,bucket=dispositions.get(c,'WATCH'),points={'sector':sector.get(c)})
        for c in sorted(set(dispositions)|set(sector))])
    return pool(io.BytesIO(zipped(files)),tech,DAY,h,scored,x,now=now)

def annotate(records,events,download):
    # Optional curated headlines. Never send candidate names or raw bars to a news service.
    from urllib.parse import urlparse
    try:
        feed=json.loads(download('SWING_NEWS_'+DAY+'.json'))
        require(feed['asof']==DAY)
        for a in feed['items']:
            dt=datetime.fromisoformat(a['published_at'])
            require(dt.tzinfo is not None)
            dt=dt.astimezone(KST)
            if not ASOF-timedelta(days=6)<=dt<=ASOF.replace(hour=15,minute=30):continue
            url=urlparse(a['url'])
            if not (a.get('verified') is True and url.scheme=='https' and url.hostname in ('dart.fss.or.kr','kind.krx.co.kr','www.yna.co.kr','www.edaily.co.kr')):continue
            if not re.fullmatch(r'[가-힣A-Za-z0-9 .,()%·+-]{1,32}',a['headline']):continue
            events[(DAY,a['code'])]=(dt.strftime('%m/%d ')+a['headline'],a['url'])
    except Exception:pass
    for t in records:
        n=t['evidence'].get('receipt') or ''
        if re.fullmatch('[0-9]{14}',n) and (ASOF-timedelta(days=29)).strftime('%Y%m%d')<=n[:8]<DAY:
            events.setdefault((DAY,t['code']),('DART 공시 접수번호 '+n,'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+n))

def output(records,stats,fetch,inputs,out,archive):
    import swing_cards as cards
    cards.extend_weekly(records,fetch,[])
    annotate(records,cards.EVENTS,inputs)
    cards.preview(records,stats,DAY,out)
    images=sorted(Path(out).glob('SWING_'+DAY+'_*.png'))
    require(len(images)==stats['technical_top'])
    if images:
        archive.write_bytes(zipped({p.name:p.read_bytes() for p in images}))

def recent_history(info,dates,prior,base_dates=None):
    """Read only the same reservation and ledger scope as C3 at a single commit."""
    import base64
    commit=info('commits/main')['sha']
    require(re.fullmatch('[a-f0-9]{40}',commit))
    def read(path):
        obj=info('contents/'+path+'?ref='+commit)
        require(obj['encoding']=='base64')
        return json.loads(base64.b64decode(obj['content']))
    root='receipts/c3_top5_daily'
    listing=info('contents/'+root+'?ref='+commit)
    require(isinstance(listing,list) and 0<len(listing)<1000)
    inventory={}
    for item in listing:
        n=item['name']
        if n.endswith('.json'):
            require(item['type']=='file' and re.fullmatch('[A-Za-z0-9_-]+[.]json',n))
            inventory[n]=read(root+'/'+n)
    ledger=read('reports/c3_paper/paper_ledger.json')['positions']
    def blocked(days):
        codes=set()
        for r in inventory.values():
            if r['asof'] in days:
                require(isinstance(r['selected_codes'],list))
                codes.update(r['selected_codes'])
        for p in ledger.values():
            plan=p['plan']
            if str(plan['selection_date']).replace('-','') in days:codes.add(plan['ticker'])
        require(all(re.fullmatch('[A-Z0-9]{6}',c) for c in codes))
        return sorted(codes)
    old=prior['history']
    require(old['verified'] is True and old['sessions']==(base_dates[-21:-1] if base_dates else dates[-22:-2]))
    require(set(old['reservations'])<={r['asof'] for r in inventory.values()})
    require(blocked(old['sessions'])==sorted(old['blocked']))
    window=dates[-21:-1]
    require(len(window)==20 and window[-1]<DAY)
    return dict(commit=commit,inventory_sha256=sha(json.dumps([inventory,ledger],sort_keys=True).encode()),
                sessions=window,blocked=blocked(window),verified=True)

def observation_snapshot(rows,inputs,dates,now,digest,history,prior,c3=None):
    """No core pass, new formal signal or permission may be inferred from a price series."""
    require(history['verified'] is True and history['sessions']==dates[-21:-1])
    expiry=END.isoformat()
    restricted={t['code'] for t in prior['candidate_disposition'] if t['bucket']=='EXCLUDED' or t.get('veto_reasons') or any(not v.endswith('_UNVERIFIED') for v in t.get('core_risk_reasons',[]))}
    if c3 is not None:
        with zipfile.ZipFile(io.BytesIO(c3)) as z:
            audit=json.loads(z.read('duplicate_signal_audit.json'))
            geo=json.loads(z.read('entry_geometry_audit.json'))
            report=json.loads(z.read('candidate_decisions.json'))
            require(geo['asof']==report['asof']==DAY and audit['sessions']==20)
            require(sorted(audit['blocked_codes'])==history['blocked'])
            expiry=geo['entry_valid_until']
            restricted.update(t['code'] for t in report['candidates'] if t.get('financial_excludes_issuer') is True)
    else:
        # Valid for this session only.
        audit=dict(sessions=len(history['sessions']),blocked_codes=history['blocked'],source='verified_history')
        geo=dict(asof=DAY,entry_valid_until=expiry,source='observation_deadline_only')
    limits=[dict(code=c,asof=DAY,signal_date=DAY,close=int(rows[c]['TDD_CLSPRC']),bucket='EXCLUDED',
                 veto_reasons=['PREVIOUS_OR_CURRENT_EXCLUSION'],core_pass=False,core_risk_reasons=[],
                 technical_reasons=[],reasons=[],legacy_observation_only=True) for c in sorted(restricted & rows.keys())]
    # Do not publish the candidate context until all original prices, receipt and sector rows agree.
    x=dict(asof=DAY,source_sha256=digest,history=history,duplicate_signal_audit=audit,entry_geometry_audit=geo,
           expiry=expiry,signal_active=True,regular_session_certified=True,duplicate_scope_verified=True,
           source_complete=True,trade_approved=False,delivery_authorized=False,orders_enabled=False,
           candidate_disposition=limits,scope='SWING_REVIEW_ONLY')
    payload=json.dumps(x).encode()
    verify_files(rows,{**inputs,NAMES[2]:payload},dates,now,digest)
    return payload
