"""Daily SWING input adapter. No posting, scores, secrets or candidate names in logs."""
import os,csv,io,json,re,zipfile,urllib.request,urllib.parse,contextlib,logging
from datetime import datetime
from pathlib import Path
from swing_roll import DAY,KST,require,sha,zipped,NAMES,current
EMPTY=sha(zipped({}))
from swing_roll import START,END,ASOF,timedelta
FIRST=ASOF-timedelta(days=6)
BGIN=FIRST.strftime('%Y%m%d')
DEND=(ASOF-timedelta(days=1)).strftime('%Y%m%d')

def guard(now):
    require(now.tzinfo and START<=now<END)

def encoded(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def value(v):
    s=str(v).replace(',','').strip()
    if s=='-':return 0
    require(re.fullmatch('[0-9]+',s))
    return int(s)

def normalize(items,market=None,ref=None):
    cols=['종목코드','종목명','시장구분']+(['업종명','종가'] if market else ['시가','고가','저가','종가','거래량','거래대금'])
    buf=io.StringIO()
    w=csv.writer(buf);w.writerow(cols)
    seen=set()
    for t in items:
        code=t['ISU_SRT_CD']
        name=t['ISU_ABBRV']
        m=t['MKT_TP_NM' if market else 'MKT_NM'].split()[0].replace('KOSDAQ글로벌','KOSDAQ')
        if not market and m=='KONEX':continue
        require(m in ('KOSPI','KOSDAQ') and (market is None or market==m))
        require(re.fullmatch('[0-9A-Z]{6}',code) and code not in seen)
        require(t.get('BAS_DD',DAY)==DAY)
        seen.add(code)
        if market:
            require(t['IDX_IND_NM'].strip() not in ('','-'))
            fields=[t['IDX_IND_NM'],value(t['TDD_CLSPRC'])]
        else:
            fields=[value(t[k]) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')]
        if ref is not None:
            b=ref[code]
            require(m==b['MKT_NM'])
            if market:require(fields[-1]==value(b['TDD_CLSPRC']))
            else:require(fields==[value(b[k]) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')])
        w.writerow([code,name,m]+fields)
    require(seen)
    if ref is not None:require(seen=={k for k,b in ref.items() if not market or b['MKT_NM']==market})
    return buf.getvalue().encode('cp949'),len(seen)

def pull(folder,missing,now,fetch):
    guard(now)
    for i,market,tag in [(0,None,'ALL'),(1,'KOSPI','STK'),(1,'KOSDAQ','KSQ')]:
        if i not in missing:continue
        f=folder/('krx-'+tag+'.json')
        require(not f.exists())
        items=fetch(i,tag,DAY)
        normalize(items,market)
        with f.open('xb') as fp:fp.write(encoded(dict(day=DAY,market=tag,source='MDCSTAT03901' if i else 'MDCSTAT01501',observed_at=now.isoformat(),rows=items)))

def obtain(folder,missing):
    guard(datetime.now(KST))
    require(os.environ.get('KRX_ID') and os.environ.get('KRX_PW'))
    logging.disable(logging.CRITICAL)
    with open(os.devnull,'w') as null,contextlib.redirect_stdout(null),contextlib.redirect_stderr(null):
        from pykrx.website.krx.market.core import 전종목시세,업종분류현황
        def fetch(i,tag,day):
            guard(datetime.now(KST))
            api=(전종목시세,업종분류현황)[i]()
            require(api.bld.endswith('/'+('MDCSTAT03901' if i else 'MDCSTAT01501')))
            return api.fetch(day,tag).to_dict('records')
        pull(folder,missing,datetime.now(KST),fetch)

def bind(folder,ref,digest,now):
    guard(now)
    result={}
    def read(tag,market=None):
        f=folder/('krx-'+tag+'.json')
        obj=json.loads(f.read_bytes())
        require(obj['day']==DAY and obj['market']==tag)
        guard(datetime.fromisoformat(obj['observed_at']))
        require(obj['source']==('MDCSTAT03901' if market else 'MDCSTAT01501'))
        data,n=normalize(obj.pop('rows'),market,ref)
        obj['response_sha256']=sha(f.read_bytes())
        return data,n,obj
    if (folder/'krx-ALL.json').exists():
        data,count,receipt=read('ALL')
        receipt.update(trdDd=DAY,active_screen='12001',mktId='ALL',sha256=sha(data),count=count,format='normalized KRX JSON')
        r=encoded(receipt)
        manifest=dict(asof=DAY,price_set=digest,session=dict(asof=DAY,complete=True,sha256=sha(data),download_receipt_sha256=sha(r)))
        result[NAMES[0]]=zipped({'session.csv':data,'manifest.json':encoded(manifest),sha(r):r})
    if (folder/'krx-STK.json').exists() or (folder/'krx-KSQ.json').exists():
        files={};audit=[]
        for market,tag in [('KOSPI','STK'),('KOSDAQ','KSQ')]:
            data,count,rec=read(tag,market)
            files['sector_history/'+DAY+'/'+market+'.csv']=data
            audit.append(dict(day=DAY,market=market,matched=True,count=count,sha256=sha(data),screen='12025',receipt=rec))
        files['audit.json']=encoded(audit)
        result[NAMES[1]]=zipped(files)
    return result

def public_sources(folder,now,get=None):
    """Public feeds only. No query includes a ticker, company, position, or price."""
    from xml.etree import ElementTree as ET
    from email.utils import parsedate_to_datetime
    guard(now)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    def request(url):
        with urllib.request.build_opener(NoRedirect).open(url,timeout=6) as r:
            data=r.read(2000001)
            require(len(data)<=2000000)
            return data
    get=get or request
    titles=[]; filings=[]
    for section in ('market','industry','economy'):
        try:
            raw=get('https://www.yna.co.kr/rss/'+section+'.xml')
            require(b'<!DOCTYPE' not in raw.upper())
            for e in ET.fromstring(raw).iter('item'):
                when=parsedate_to_datetime(e.findtext('pubDate'))
                require(when.tzinfo)
                when=when.astimezone(KST)
                link=e.findtext('link','')
                if FIRST<=when<=ASOF.replace(hour=15,minute=30) and re.fullmatch('https://www[.]yna[.]co[.]kr/view/[A-Z0-9]+',link):
                    titles.append([when.strftime('%Y%m%d'),e.findtext('title','')[:200],link])
        except Exception:continue
    key=os.environ.get('OPENDART_API_KEY')
    if key:
        # OpenDART list has a date, not intraday publication time. Exclude the signal day.
        for page in range(1,11):
            try:
                query=urllib.parse.urlencode(dict(crtfc_key=key,bgn_de=BGIN,end_de=DEND,pblntf_ty='I',page_count=100,page_no=page))
                data=json.loads(get('https://opendart.fss.or.kr/api/list.json?'+query))
                if data['status']!='000':break
                for v in data['list']:
                    n=v['rcept_no']
                    if re.fullmatch('[0-9]{14}',n) and BGIN<=n[:8]<DAY and v['rcept_dt']==n[:8]:
                        filings.append([v['stock_code'],v['corp_code'],v['corp_name'],v['report_nm'],n])
                if page>=int(data['total_page']):break
            except Exception:break
    (folder/'public-notes.json').write_bytes(encoded([titles,filings]))
    print('Public sources in time window',len(titles),len(filings))

def dated_notes(records,events,folder):
    try:titles,filings=json.loads((folder/'public-notes.json').read_bytes())
    except Exception:return
    for t in records:
        if not t['technical_rank']:continue
        code,name=t['code'],t['name']
        corp=t['evidence'].get('corp')
        key=(DAY,code)
        if key in events and not events[key][0].startswith('DART 공시 접수번호'):continue
        for c,issuer,company,report,n in sorted(filings,key=lambda x:x[-1],reverse=True):
            if c!=code or name!=company or (corp and corp!=issuer):continue
            if not re.fullmatch('[0-9]{8}',issuer):continue
            if '정정' in report or '해지' in report or '취소' in report:continue
            if '단일판매' not in report or '공급계약체결' not in report:continue
            matching=any(d==n[:8] and re.search(r'(?<![가-힣A-Za-z0-9])'+re.escape(name)+r'(?![가-힣A-Za-z0-9])',title)
                         and '계약' in title and ('체결' in title or '수주' in title)
                         and not any(w in title for w in ('철회','취소','해지','정정','예정','추진')) for d,title,_ in titles)
            events[key]=(n[4:6]+'/'+n[6:8]+' 공급계약 체결 공시'+(' · 관련 보도 검색됨' if matching else ''),'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+n)
            break

    print('Public notes linked',sum(bool(t['technical_rank'] and (DAY,t['code']) in events) for t in records))
