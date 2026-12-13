"""Optional missing-only DART supplement. No note extraction or approval."""
from pathlib import Path
import io, json, os, re, urllib.request, urllib.parse, zipfile
from datetime import datetime, timedelta, timezone
from time import monotonic
from xml.etree import ElementTree
from work_krx_financial_resume import atomic, digest
from work_krx_light import verified, points

class Source:
    def __init__(self,key):
        self.key=key
        self.calls=0
        self.deadline=monotonic()+420
        self.map=None
    def get(self,name,**params):
        if self.calls>=120 or monotonic()>self.deadline:raise TimeoutError
        self.calls+=1
        url='https://opendart.fss.or.kr/api/'+name+'?'+urllib.parse.urlencode(dict(params,crtfc_key=self.key))
        with urllib.request.urlopen(url,timeout=22) as response:
            buf=response.read()
        if name.endswith('.xml'):return buf
        body=json.loads(buf)
        if body.get('status') in ('010','011','012','020','800','900'):self.deadline=0
        if body.get('status') not in ('000','013'):raise ValueError('DART_RESPONSE')
        return body
    def corp(self,code):
        if self.map is None:
            self.map={}
            with zipfile.ZipFile(io.BytesIO(self.get('corpCode.xml'))) as z:
                with z.open('CORPCODE.xml') as fp:
                    for event,item in ElementTree.iterparse(fp):
                        if item.tag!='list':continue
                        stock=(item.findtext('stock_code') or '').strip()
                        if stock:
                            self.map[stock]=None if stock in self.map else item.findtext('corp_code')
                        item.clear()
        return self.map.get(code)

def report(client,c,day,cp,index=None):
    # Match actual filings to the historical ticker even when using today's issuer directory.
    start=(datetime.strptime(day,'%Y%m%d')-timedelta(days=560)).strftime('%Y%m%d')
    now=datetime.now(timezone(timedelta(hours=9)))
    query=dict(corp_code=cp,bgn_de=start,end_de=now.strftime('%Y%m%d'),pblntf_ty='A',
               last_reprt_at='N',page_count=100,page_no=1)
    packet=client.get('list.json',**query)
    observations=packet.get('list',[])
    if (packet.get('status')!='000' or int(packet['page_no'])!=1 or
            len(observations)!=int(packet['total_count']) or
            len({x['rcept_no'] for x in observations})!=len(observations)):
        raise ValueError('PAGE_SCOPE')
    if index is not None:
        index['dart_'+c]=(query,packet,datetime.now(timezone.utc).isoformat())
    if int(packet.get('total_page',0))!=1:raise ValueError('PAGE_SCOPE')
    choices=[]
    for x in packet['list']:
        m=re.search(r'(사업|분기|반기)보고서\s*\((\d{4})\.(\d{2})\)',x['report_nm'])
        if (x.get('stock_code')!=c or x.get('corp_code')!=cp or
            not re.fullmatch(r'[0-9]{14}',x['rcept_no']) or not start<=x['rcept_dt']<=query['end_de']):
            raise ValueError('CODE')
        if not m:continue
        if x['rcept_dt']!=x['rcept_no'][:8] or x['rcept_dt']>=day:raise ValueError('FILING_CUTOFF')
        choices.append((m[2]+m[3],x['rcept_no'],m[1],x))
    period,receipt,kind,x=max(choices)
    annual=max(v for v in choices if v[2]=='사업')
    if '첨부정정' in x['report_nm'] or '첨부정정' in annual[3]['report_nm']:raise ValueError('AMENDMENT')
    if annual[0][4:]!='12' or period[:4]!=str(int(annual[0][:4])+1):raise ValueError('FISCAL_PERIOD')
    rpt={'03':'11013','06':'11012','09':'11014'}[period[4:]]
    if (kind=='반기')!=(rpt=='11012'):raise ValueError('PERIOD')
    return dict(annual_fiscal_year=int(annual[0][:4]),annual_receipt_no=annual[1],
                disclosure_version=dict(selected_body=annual[3]),interim_receipt_no=receipt),rpt

def collect_one(client,c,day,r,cache=None,index=None):
    cp=r.get('corp_code') or client.corp(c)
    if not re.fullmatch(r'\d{8}',cp or ''):raise ValueError('CORP')
    base,rpt=report(client,c,day,cp,index)
    rec=base['interim_receipt_no']
    if r.get('requested_interim_receipt_no') not in (None,rec):raise ValueError('RECEIPT_CHANGED')
    # Always refresh filing identities. Reuse only the exact original statement.
    if cache:
        saved=cache/'receipts'/(c+'.json')
        if saved.is_file():
            try:
                prior=json.loads(saved.read_bytes())
                row=prior['row']
                if (row['ticker']==c and row['corp_code']==cp and all(row[k]==base[k] for k in base)
                        and prior['raw']['interim']['identity']['params']['reprt_code']==rpt and
                        verified(prior['raw'],row,'interim',day,datetime.now(timezone.utc))):
                    return prior
            except (OSError,ValueError,KeyError,TypeError,AttributeError):
                pass
    for div in ('CFS','OFS'):
        params=dict(bsns_year=str(base['annual_fiscal_year']+1),corp_code=cp,fs_div=div,reprt_code=rpt)
        payload=client.get('fnlttSinglAcntAll.json',**params)
        if payload['status']=='013':continue
        doc=dict(payload=payload,sha256=digest(payload),observed_at=datetime.now(timezone.utc).isoformat(),
                 identity=dict(endpoint='fnlttSinglAcntAll.json',receipt=rec,params=params))
        row=dict(base,ticker=c,corp_code=cp,statement_division=div,interim_filing_date=rec[:8],
                 decision_basis=dict(source_validated=True,interim_sha256=doc['sha256']))
        return dict(row=row,raw=dict(interim=doc))
    raise LookupError('NO_ROWS')

def supplement(folder,rows,by,finance,day,blocked,now,index=None):
    key=os.environ.get('WORK_STANDARD_DART_KEY')
    # Reuse a verified archive for offline replays as well as live missing-only runs.
    cached=os.environ.get('WORK_DART_RESTORE')
    if not key and not cached:return
    client=Source(key)
    for c,f in finance.items():
        r=by.get(c,{})
        if (c in blocked or f['statement'] or 'ATTACHMENT_AMENDMENT_CONTENT_REVIEW' in f['local_flags']
                or r.get('decision_basis',{}).get('interim_sha256')):continue
        try:
            checkpoint=folder/(c+'.json')
            source=Path(cached)/day/(c+'.json') if cached else checkpoint
            if source.exists() and not key:
                packet=json.loads(source.read_bytes())
            elif not key:
                f['supplement']='NO_SAVED_SUPPLEMENT'
                continue
            else:
                packet=collect_one(client,c,day,r,Path(cached) if cached else None,index)
            if packet['row']['ticker']!=c:raise ValueError('CODE')
            doc=verified(packet['raw'],packet['row'],'interim',day,datetime.now(timezone.utc))
            if not doc:raise ValueError('INVALID_STATEMENT')
            if not checkpoint.exists():atomic(checkpoint,packet)
            if cached and key:
                atomic(Path(cached)/'receipts'/(c+'.json'),packet)
            from work_krx_light import value
            equity=value(doc['rows'],'ifrs-full_Equity','thstrm_amount')
            capital=doc.get('issued_capital_krw')
            f.update(capital_krw=capital,equity_krw=equity)
            if capital and equity is not None and equity>=capital and 'CAPITAL_REVIEW' in f['local_flags']:
                f['local_flags'].remove('CAPITAL_REVIEW')
            from work_krx_provenance import equity_screen
            f['period_equity']['interim']=equity_screen(doc)
            if f['period_equity']['interim']['state']=='BELOW_CAPITAL_REVIEW' and 'CAPITAL_REVIEW' not in f['local_flags']:
                f['local_flags'].append('CAPITAL_REVIEW')
            f['finance']=points(doc,financial=str(r.get('industry_code',''))[:2] in ('64','65','66'))
            f['statement']={k:doc[k] for k in ('receipt','source_sha256','fiscal_year','closing_month',
                                              'statement_division','corp_code','report_code')}
            f['supplement']='VERIFIED_INTERIM_ONLY'
        except Exception as exc:
            # Never log URLs, response bodies or exception text containing credentials.
            reason=str(exc) if str(exc) in ('CORP','RECEIPT_CHANGED','AMENDMENT','DART_RESPONSE',
                'FISCAL_PERIOD','FILING_CUTOFF','NO_ROWS','INVALID_STATEMENT','PAGE_SCOPE','CODE') else type(exc).__name__
            f['supplement']='UNAVAILABLE_'+reason
    print('LIGHT_DART_CALLS',client.calls)
