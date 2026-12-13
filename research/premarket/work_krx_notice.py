"""Fetch only missing material event bodies. Never log keys or URLs."""
import hashlib,io,json,os,re,zipfile,urllib.request,urllib.parse
from pathlib import Path
from html import unescape

def extract(raw,receipt):
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        m=re.search(rb'<status>([0-9]+)</status>',raw)
        return dict(status=m[1].decode() if m else 'NO_BODY')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=[p for p in z.infolist() if p.filename==receipt+'.xml' and p.file_size<=8_000_000]
        if len(files)!=1:return dict(status='UNMATCHED_DOCUMENT')
        b=z.read(files[0])
    try:s=b.decode('utf-8')
    except UnicodeDecodeError:s=b.decode('cp949')
    cells=[unescape(x).strip() for x in re.split(r'<[^>]*>',s) if x.strip()]
    return dict(status='BODY',xml_sha256=hashlib.sha256(b).hexdigest(),cells=cells[:250])

if __name__=='__main__':
    key=os.environ.get('WORK_STANDARD_DART_KEY')
    out=Path('notices');out.mkdir(exist_ok=True)
    rows=json.loads(Path('candidates.json').read_bytes())['rows']
    target={'039130':'20261006800368','011210':'20261019800141','439260':'20261208800677'}
    for x in rows:
        n=target.get(x['code'])
        if not key or n not in [i['receipt'] for i in x['events']['hits']]:continue
        try:
            url='https://opendart.fss.or.kr/api/document.xml?'+urllib.parse.urlencode(dict(crtfc_key=key,rcept_no=n))
            with urllib.request.urlopen(url,timeout=20) as resp:raw=resp.read(10000000)
            if key.encode() in raw:raise ValueError()
            d=extract(raw,n)
        except Exception as exc:d=dict(status=type(exc).__name__)
        print('DOCUMENT',n,d['status'])
        (out/(n+'.json')).write_text(json.dumps(dict(d,code=x['code'],receipt=n),ensure_ascii=False))
        if d['status'] in ('010','011','012','020','HTTPError'):break
