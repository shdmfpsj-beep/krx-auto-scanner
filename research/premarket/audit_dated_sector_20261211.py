"""Recompute five historical, research-only sector windows from authorized archives."""
import csv,io,json,sys,hashlib,re,collections,statistics,zipfile
from pathlib import Path
CODES={'058850','473980','439260','011210','039130'}
HASH_RAW='4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7'
HASH_RESULT='b3f3b3f687fa4e0b3448614a964dbc6fbdfb2f69ba2b78212c817fe7f9d11498'
def valid(z,sha):
 assert hashlib.sha256(Path(z).read_bytes()).hexdigest()==sha
 return zipfile.ZipFile(z)
def audit(history,raw,report):
 with valid(history,'86cc8eddde07dd425836b204598ff8741246afac1266dec596f67b59e42320ae') as h,valid(raw,HASH_RAW) as r,valid(report,HASH_RESULT) as out:
  x=json.loads(out.read('WORK_20261211_results.json'))
  selected={y['code']:y for y in x['rows'] if y['code'] in CODES}
  assert set(selected)==CODES and x['preflight_block']=='MARKET_SCOPE'
  days=sorted({re.fullmatch(r'sector_history/(\d{8})/(?:KOSPI|KOSDAQ)\.csv',n)[1] for n in h.namelist() if re.fullmatch(r'sector_history/(\d{8})/(?:KOSPI|KOSDAQ)\.csv',n)})
  assert len(days)==40 and days[-1]=='20261211'
  archive={}
  total=zero=0; changes=set()
  for market,tag in [('KOSPI','stk'),('KOSDAQ','ksq')]:
   last={}
   for day in days:
    rows={v['ISU_CD']:v for v in json.loads(r.read(f'krx_live_attempt/{tag}_bydd_trd_{day}.json'))['OutBlock_1']}
    group=list(csv.DictReader(io.StringIO(h.read(f'sector_history/{day}/{market}.csv').decode('cp949'))))
    assert len(group)==len(rows) and {a['종목코드'] for a in group}==set(rows)
    cur={}
    for a in group:
     c=a['종목코드']; b=rows[c]; s=a['업종명'].strip()
     assert s and a['시장구분']==b['MKT_NM']==market and b['BAS_DD']==day and a['종가']==b['TDD_CLSPRC']
     if c in last and last[c]!=s: changes.add(c)
     cur[c]=s
     if int(b['ACC_TRDVAL'])==0: zero+=1
    total+=len(rows); archive[market,day]=cur,rows; last=cur
  answers={}
  for c,y in selected.items():
   g=y['sector']; market=g['market']; label=g['industry']; bases=[]
   for d in days:
    labels,rb=archive[market,d]; assert labels[c]==label
    def t(b): return int(b['ACC_TRDVAL'])
    eligible=[(labels[k],float(b['FLUC_RT'])) for k,b in rb.items() if k!=c and t(b)>0 and b['FLUC_RT'] not in ('','-')]
    peers=[v for s,v in eligible if s==label]; assert len(peers)>=8
    val=sum(t(b) for k,b in rb.items() if k!=c and labels[k]==label)
    allval=sum(t(b) for k,b in rb.items() if k!=c)
    bases.append((val/allval,statistics.median(peers)-statistics.median(v for _,v in eligible),sum(v>0 for v in peers)/len(peers),val))
   wins={}
   for n in (5,10,20):
    a=bases[-n:]; b=bases[-n*2:-n]
    change=100*(statistics.mean(z[0] for z in a)-statistics.mean(z[0] for z in b))
    relative=statistics.mean(z[1] for z in a); breadth=statistics.mean(z[2] for z in a)
    turn=statistics.mean(z[3] for z in a); prior=statistics.mean(z[3] for z in b)
    row=dict(share_change_pp=change,rs_median_daily_pp=relative,breadth=breadth,avg_turnover_krw=turn,prev_avg_turnover_krw=prior,leading=change>0 and relative>0 and breadth>=.55 and turn>prior)
    work=g['peer_only']['windows'][str(n)]
    assert all((val==work[key] if isinstance(val,bool) else abs(val-work[key])<1e-6) for key,val in row.items()), (c,n,row,work)
    wins[n]=row['leading']
   assert (wins[5] and wins[10])==g['peer_only']['leading']
   assert y['sector_rank_input']['ranking'] is None and not y['ranked']
   answers[c]=dict(leading=wins,research=y['components']['sector'],rank_input=None)
 return dict(sessions=len(days),rows=total,zero_turnover_rows=zero,names_switching_labels_in_consecutive_dates=len(changes),rows_by_score=dict(collections.Counter(str(row['components']['sector']) for row in x['rows'])),verified=answers,contract=x['contract'],preflight=x['preflight_block'])
if __name__=='__main__':print(json.dumps(audit(*sys.argv[1:]),ensure_ascii=False,indent=2))
