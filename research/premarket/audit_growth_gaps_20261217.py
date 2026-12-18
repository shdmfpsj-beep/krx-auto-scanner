import json,hashlib,re,sys
from pathlib import Path
from html.parser import HTMLParser
def sha(x):return hashlib.sha256(x).hexdigest()
class Table(HTMLParser):
 def __init__(self,s): super().__init__();self.rows=[];self.r=None;self.c=None;self.feed(s)
 def handle_starttag(self,t,a):
  if t=='tr':self.r=[]
  elif t in ('td','th') and self.r is not None:self.c=[]
 def handle_data(self,d):
  if self.c is not None:self.c.append(d)
 def handle_endtag(self,t):
  if t in ('td','th') and self.c is not None and self.r is not None:
   self.r.append(''.join(self.c).strip());self.c=None
  elif t=='tr' and self.r is not None:
   self.rows.append(self.r);self.r=None
def num(x):return int(x.replace(',','').replace('(','-').replace(')',''))
def direct(rows,labels,unit):
 t=[r for r in rows if r and r[0] in labels and len(r)==5];assert len(t)==1,(labels,t)
 a,b,c,d=map(num,t[0][1:]);return [x*unit for x in [a,c,b,d]]
def metrics(s,o):
 def period(a,b):
  return dict(sales_yoy_pct=round(100*(s[a]/s[b]-1),6),
      op_yoy_pct=round(100*(o[a]/o[b]-1),6) if o[b]>0 else None,
      margin_pct=round(100*o[a]/s[a],6),
      prior_margin_pct=round(100*o[b]/s[b],6),
      op_yoy_krw=o[a]-o[b],
      op_direction=('TURNAROUND' if o[a]>0 and o[b]<0 else 'LOSS_NARROWED' if o[b]<o[a]<0
          else 'LOSS_WIDENED' if o[a]<o[b]<0 else 'PROFIT_UP' if o[a]>o[b]>0 else 'PROFIT_DOWN'))
 return {'q3':period(0,1),'ytd':period(2,3)}
def existing(s,o):
 if min(s[2:])<=0 or o[3]<=0:return None
 cap=lambda x,d:max(0,min(1,x/d))
 sy=100*(s[2]/s[3]-1);oy=100*(o[2]/o[3]-1);m=100*o[2]/s[2];delta=m-100*o[3]/s[3]
 return round(8*cap(sy,20)+8*cap(oy,30)+5*cap(m,15)+4*cap(delta,4),6)
def src(file,rcp,dc,el,off,ln,dtd='dart4.xsd'):
 b=Path(file+'.html').read_bytes()
 return Table(b.decode('cp949' if dtd=='HTML' else 'utf-8')).rows, dict(receipt=rcp,source_url=f'https://dart.fss.or.kr/report/viewer.do?rcpNo={rcp}&dcmNo={dc}&eleId={el}&offset={off}&length={ln}&dtd={dtd}',sha256=sha(b))
grow=Path(sys.argv[1]).read_bytes()
assert sha(grow)=='7108758bb9fd2ca26599d490c12126d38631195b9fa1f11f2004ce426041aa8d'
j=json.loads(grow); assert j['asof']=='20261217' and j['decision']=='HOLD'
for r in j['rows']:
 q=r['official_statement_rows'];assert q['scope']=='CFS' and r['receipt'][:8]<j['asof']
 assert existing(q['sales_krw'],q['operating_profit_krw'])==r['score'],r['code']
k,kp=src('kiwoom','20261113001559','11656399',19,927779,67980)
h,hp=src('kih','20261113001144','11655208',19,843534,53224)
p,pp=src('kih_preliminary','20261105800548','11643346',0,0,0,'HTML')
d,dp=src('dtc','20261113001249','11655479',21,192263,35596)
c,cp=src('katys','20261116000012','11656836',23,256782,26481)
_,cs=src('katys_cfs','20261116000012','11656836',19,224777,185)
assert '해당사항 없습니다' in Path('katys_cfs.html').read_text()
kr=direct(k,{'영업수익'},1);ko=direct(k,{'영업이익'},1)
ho=direct(h,{'영업이익'},10**6)
# Two gross-turnover cells per period from the official preliminary sales disclosure.
# Keep this source separate from the final income statement, which does not label an equivalent gross total.
assert any('11,180,080' in r and '6,019,500' in r for r in p)
assert any('31,249,068' in r and '15,942,237' in r for r in p)
hr=[x*10**6 for x in [11180080,6019500,31249068,15942237]]
cr=direct(c,{'수익'},1);co=direct(c,{'영업이익(손실)'},1)
dr=direct(d,{'수익'},1);do=direct(d,{'영업이익(손실)'},1)
old_d=next(r for r in j['rows'] if r['code']=='010170')['official_statement_rows']
assert dr==old_d['sales_krw'] and do==old_d['operating_profit_krw']
data=[]
for code,n,s,o,scope,state,evidence,description in [
 ('039490','키움증권',kr,ko,'CFS','OPERATING_REVENUE_NOT_MAPPED_TO_CURRENT_REVENUE_ACCOUNT',[kp],'증권업: 공시 연결 영업수익. 현재 제조업 등과 동일한 매출 계정으로 자동 매핑하지 않음.'),
 ('071050','한국금융지주',hr,ho,'CFS','PRELIMINARY_GROSS_REVENUE_NOT_FINAL_LINE',[hp,pp],'금융지주: 정기보고서 영업이익, 잠정 공시 총액 매출을 분리. 동일 최종 계정 행 미확인.'),
 ('140430','카티스',cr,co,'OFS','CFS_NOT_APPLICABLE_AND_PRIOR_YTD_LOSS',[cp,cs],'산업인프라 보안 및 경계 방호. 별도 재무제표이며 누적 비교기 영업적자.'),
 ('010170','대한광통신',dr,do,'CFS','PRIOR_YTD_OPERATING_PROFIT_NOT_POSITIVE',[dp],'광섬유·광케이블. 분기 흑자 전환, 누적은 영업적자.')]:
 data.append(dict(code=code,name=n,scope=scope,sales_or_operating_revenue_krw=s,operating_profit_krw=o,
          metric_order=['q3_current','q3_prior','ytd_current','ytd_prior'],metrics=metrics(s,o),
          source=evidence,business_note=description,growth_score=None,score_state=state,
          sector_score=None,entry=None,stop=None,r1=None,r2=None,trade_approved=False))
out=dict(schema='DOTS_GROWTH_GAPS_RESEARCH_V1',asof='20261217',source_artifact=17200497416,
         source_sha256=j['source_sha256'],growth_input_sha256=sha(grow),growth_score_reproduced=27,
         original_null_reproduced=1,official_metric_evidence_reviewed=4,new_canonical_scores=0,
         sector_state='DATA_PENDING',decision='HOLD',trade_approved=False,research_only=True,rows=data)
Path(sys.argv[2]).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
for t in data:print(t['name'],t['metrics'])
print('Reproduced 27 scores plus 1 in-overlay null; 4 official evidence records.')
