"""One-session research only. No historical backfill, sector points, or approval."""
import csv, hashlib, io, json, re, sys
from collections import Counter
from html.parser import HTMLParser
from statistics import median
from zipfile import ZipFile

PRICE='a4be19ebbabb8a1c24348178cf9f1f00d9caf24fafdee6a359877e52a97b5cbe'
GROUPS={
 'KOSPI':'8ebd9290f58aa6c0915e49ef75d13485dcf957c3c887f507876f50801b75d916',
 'KOSDAQ':'294daf7145035b3caa2561171fba27db72ca13ba66dcd4e2025fa054dbad679e'}
KIND='70c3d6f84d767336d039fbb4f8baa6111d965b700c5af61efc0f69e85b0f5ec6'
CODES=('473980','439260','011210','039130')

def blob(z, name, digest):
    b=z.read(name)
    if hashlib.sha256(b).hexdigest()!=digest: raise ValueError('INPUT_HASH '+name)
    return b

def csv_rows(b):
    return list(csv.DictReader(io.StringIO(b.decode('cp949'))))

class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr': self.row=[]
        if tag in ('td','th'): self.cell=[]
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th'):
            self.row.append(''.join(self.cell).strip()); self.cell=None
        if tag=='tr':self.rows.append(self.row); self.row=None

def keys(rows):
    out={}
    for row in rows:
        c=row['종목코드']
        if c in out or not re.fullmatch('[A-Z0-9]{6}',c): raise ValueError('BAD_CODE')
        out[c]=row
    return out

def probe(krx,kind):
    with ZipFile(krx) as z:
        manifest=json.loads(blob(z,PRICE+'/manifest.json','bd0eeb80be015ab6d8a34b527f554efd28018db0f3cd4efb7b38e3e778ce8997'))
        if manifest['asof']!='20261211': raise ValueError('WRONG_DAY')
        p=keys([r for r in csv_rows(blob(z,PRICE+'/session.csv',PRICE)) if r['시장구분']!='KONEX'])
        sectors=keys([r for m,h in GROUPS.items() for r in csv_rows(blob(z,m+'.csv',h))])
    with ZipFile(kind) as z:
        f=Table(); f.feed(blob(z,'KIND_companies_20261213.xls',KIND).decode('cp949'))
    cols,*rows=f.rows
    issuers=keys(dict(zip(cols,row,strict=True)) for row in rows)
    market=lambda x:'KOSDAQ' if x=='KOSDAQ GLOBAL' else x
    def i(s):return int(s.replace(',',''))
    if set(sectors)!=set(p) or len(p)!=2770: raise ValueError('COVERAGE')
    joined={}
    for c,r in sectors.items():
        q=p[c]; m=market(r['시장구분'])
        if not r['업종명'] or m!=market(q['시장구분']) or i(r['종가'])!=i(q['종가']):
            raise ValueError('SECTOR_JOIN')
        u=issuers.get(c,{})
        k=u.get('업종') if {'유가':'KOSPI','코스닥':'KOSDAQ'}.get(u.get('시장구분'))==m else None
        joined[c]=(m,r['업종명'],k or None,float(r['등락률'].replace(',','')),i(q['거래대금']),i(q['거래량']))
    def stats(group,base):
        if not group:return None
        vol=sum(r[4] for _,r in group); total=sum(r[4] for _,r in base)
        lead=max(group,key=lambda it:(it[1][4],it[0]))
        remainder=[r[3] for c,r in group if c!=lead[0]]
        med=median(r[3] for _,r in group)
        return dict(n=len(group),median=round(med,4),relative_median_pp=round(med-median(r[3] for _,r in base),4),
          up_pct=round(100*sum(r[3]>0 for _,r in group)/len(group),2),
          turnover_share_pct=round(100*vol/total,4),largest_turnover_fraction_pct=round(100*lead[1][4]/vol,2),
          median_without_largest=None if not remainder else round(median(remainder),4))
    result={}
    for code in CODES:
        m,s,k,ret,v,_=joined[code]
        base=[(c,r) for c,r in joined.items() if r[0]==m and c!=code and r[5]>0]
        small=[(c,r) for c,r in base if r[2] is not None]
        broad=[(c,r) for c,r in base if r[1]==s]
        narrow=[(c,r) for c,r in small if k is not None and r[2]==k]
        subset=[(c,r) for c,r in narrow if r[1]==s]
        result[code]=dict(market=m,krx=s,kind_snapshot=k,krx_broad=stats(broad,base),
          kind_snapshot_only=stats(narrow,small),intersection_snapshot_only=stats(subset,small),
          sector_points=None,asset_return=ret)
    return dict(day='20261211',kind_observed_day='20261213',krx_coverage=dict(Counter(r[0] for r in joined.values())),
        kind_matches=sum(r[2] is not None for r in joined.values()), no_trades=sum(r[5]<=0 for r in joined.values()),
        ranked_candidates_changed=None,scope='ONE_DAY_DIAGNOSTIC_NOT_PIT_SECTOR_SCORING',result=result)

if __name__=='__main__':
    print(json.dumps(probe(*sys.argv[1:]),ensure_ascii=False,indent=2))
