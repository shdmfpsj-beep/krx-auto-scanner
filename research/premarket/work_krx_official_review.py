"""Read-only public source diagnostics. No clearance inferred from an empty list."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlsplit
from hashlib import sha256
from datetime import datetime,timezone
import json,re,html,sys

def observe(pair):
    label,url=pair
    item=dict(label=label,url=url,checked_at=datetime.now(timezone.utc).isoformat(),state='UNVERIFIED')
    try:
        with urlopen(url,timeout=12) as response:
            if urlsplit(response.url).hostname!=urlsplit(url).hostname:raise ValueError('HOST')
            raw=response.read(4000001)
            if len(raw)>4000000:raise ValueError('SIZE')
        item['sha256']=sha256(raw).hexdigest()
        page=raw.decode('utf-8','replace')
        if page.count('�')>20:page=raw.decode('cp949','replace')
        text=re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',re.sub(r'<(script|style).*?</\1>',' ',page,flags=re.I|re.S))))
        item['title']=text.strip()[:120]
        item['matched_excerpts']=[text[max(0,m.start()-55):m.end()+95] for m in list(re.finditer('메리츠금융지주|메가스터디교육|하나투어|CJ CGV|첨부정정|정정사유|정정사항|지정일|해제일|상장폐지일|거래정지일',text))[:10]]
        item['state']='PAGE_ONLY' if item['matched_excerpts'] else 'NO_VERIFIABLE_MATCH'
    except Exception as exc:item['error']=type(exc).__name__
    return item

def run(out):
    events=json.loads((Path(out)/'cards/residual.json').read_bytes())['issuers']
    links={k:'https://kind.krx.co.kr/investwarn/'+p for k,p in {
        'halt':'tradinghaltissue.do?method=searchTradingHaltIssueMain',
        'management':'adminissue.do?method=searchAdminIssueMain',
        'delisting':'delcompany.do?method=searchDelCompanyMain'}.items()}
    for code in ('138040','215200'):
        links[code]='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+events[code]['correction']['receipt']
    with ThreadPoolExecutor(max_workers=3) as pool: observations=list(pool.map(observe,links.items()))
    result=dict(asof='20261210',observations=observations,rights={'039130':'retirement quantity matches; effective listing date unverified','079160':'11 additional shares; reason unverified'},amendments={c:'REVIEW_IMPACT_UNKNOWN' for c in ('138040','215200')},trade_approved=False)
    (Path(out)/'official_review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':run(sys.argv[1])
