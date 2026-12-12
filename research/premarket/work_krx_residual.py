"""Supplemental evidence only. Never infer eligibility from missing notices."""
from pathlib import Path
import html, os, re, sys
from io import BytesIO
from zipfile import ZipFile
from work_krx_minrisk import ASOF, read, write, get, compact, receipt_valid

CHANGES={'079160':('00303873','20261113',165582797,165582808),
         '039130':('00269940','20261104',15489932,14665179)}
EDITS={'138040':('20260331004202','20260406004144'),
       '215200':('20260318000849','20260326000491')}
TARGET=re.compile('소각|추가상장|변경상장|전환청구|전환권행사|상장폐지|거래정지|관리종목|권리락|주식병합|주식분할|매수선택권행사')
def guards(d):
    g=d['guards']
    if not (d['asof']==ASOF and d['preserved_periods']==32 and
            d['previous_dart_requests_reused']==55 and d['archived_document_requests_reused']==15 and
            d['trade_approved'] is False and g['delivery_authorized'] is False and
            g['expired'] is True and g['data_integrity_checked'] is True and
            g['duplicate_removed']==2 and g['selected_count']==g['telegram_sends']==0):
        raise ValueError('UNSAFE_OR_WRONG_REPLAY')
    rows={r['code']:r for r in d['rows']}
    if len(rows)!=17 or any(r['trade_approved'] is not False for r in rows.values()):
        raise ValueError('UNEXPECTED_COHORT')
    for c,(corp,date,a,b) in CHANGES.items():
        r=rows[c]
        if r['audit']['rows'][0]['corp_code']!=corp or [(x['date'],x['prior'],x['current']) for x in r['market']['share_count_changes']]!=[(date,a,b)]:
            raise ValueError('SHARE_EVENT_MISMATCH')
    return rows

def fragments(xml):
    s=re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',xml)))
    hits=list(re.finditer(r'824,?753|14,?665,?179|165,?582,?808|165,?582,?797|정정사항|정정사유|정정대상|첨부정정|첨부서류의|소각할|전환청구|추가상장|변경상장',s))
    return [s[:650]]+[s[max(0,m.start()-90):m.end()+260] for m in hits[:12]]

def document(n,key):
    from work_krx_minrisk_documents import download
    log,b=download(n,key)
    result=dict(receipt=n,log=log,url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+n)
    if b:
        try:
            with ZipFile(BytesIO(b)) as z:
                f=z.getinfo(n+'.xml')
                if f.file_size<=32000000:
                    raw=z.read(f)
                    try:xml=raw.decode('utf-8')
                    except UnicodeError:xml=raw.decode('cp949')
                    result['excerpts']=fragments(xml)
                    result['xml_count']=sum(i.endswith('.xml') for i in z.namelist())
        except Exception as e:result['parse_error']=type(e).__name__
    return result

def collect(root,key):
    d=read(root/'minimum_risk_evidence.json')
    rows=guards(d)
    out=dict(asof=ASOF,trade_approved=False,restriction_clearance=False,
             decision='HOLD',scope='Supplemental disclosures only. No proof of absence.',issuers={})
    calls=0
    for code,(corp,date,a,b) in CHANGES.items():
        # Narrow event window. Previous risk searches discarded non-risk titles.
        log,p=get('list.json',dict(corp_code=corp,bgn_de='20260915',end_de=ASOF,page_count=100),key)
        calls+=log['attempts']
        titles={x['rcept_no']:x['report_nm'].strip() for x in p.get('list',[]) if
                x.get('corp_code')==corp and x.get('stock_code')==code and receipt_valid(x.get('rcept_no')) and
                '20260915'<=x['rcept_no'][:8]<=ASOF}
        item=dict(log=log,listed_change=b-a,date=date,titles=titles,total_pages=p.get('total_page'),documents=[])
        out['issuers'][code]=item
        for n,t in titles.items():
            if TARGET.search(compact(t)) and not re.search('자회사|종속회사',t) and len(item['documents'])<5:
                doc=document(n,key)
                calls+=doc['log']['attempts']
                item['documents'].append(doc)
    for c,(prev,n) in EDITS.items():
        doc=document(n,key)
        calls+=doc['log']['attempts']
        out['issuers'][c]=dict(previous=prev,correction=doc,impact='UNVERIFIED')
    out['supplemental_requests']=calls
    write(root/'residual.json',out)
if __name__=='__main__':collect(Path(sys.argv[1]),os.getenv('DART_API_KEY'))
