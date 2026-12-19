"""Research only. Run beside raw.zip and the four pinned NEXTGEN modules."""
from pathlib import Path
from collections import defaultdict, Counter
from statistics import median,mean
from zipfile import ZipFile
from hashlib import sha256
import json
from c3_nextgen_engine import analyze_symbol

PIN='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'
FIELDS=('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')
BARS=('open','high','low','close','volume','value')

def evaluate(bars, lo, hi, stop, n):
    if len(bars)<n: return None
    op=bars[0]['open']
    if not lo<=op<=hi: return None
    stop_at=next((j for j,b in enumerate(bars[:n]) if b['close']<stop),None)
    if stop_at is not None and stop_at+1>=len(bars): return None
    end=bars[stop_at+1]['open'] if stop_at is not None else bars[n-1]['close']
    return {'pct':round(100*(end/op-1),4),'stop':stop_at is not None}

def run():
    assert sha256(Path('raw.zip').read_bytes()).hexdigest()==PIN
    prior_file=Path('source-16614986547.zip')
    prior_pin='4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7'
    assert sha256(prior_file.read_bytes()).hexdigest()==prior_pin
    p=defaultdict(dict)
    names=set()
    for filename in (prior_file,'raw.zip'):
      with ZipFile(filename) as z:
        archive_days=sorted(x[-13:-5] for x in z.namelist() if x.startswith('krx_live_attempt/stk_bydd_trd_') and x.endswith('.json') and not x.endswith('.meta.json'))
        assert len(archive_days)==len(set(archive_days))==60
        for d in archive_days:
            names.add(d)
            for m,e in [('KOSPI','stk'),('KOSDAQ','ksq')]:
                base=f'krx_live_attempt/{e}_bydd_trd_{d}'
                buf=z.read(base+'.json')
                assert sha256(buf).hexdigest()==json.loads(z.read(base+'.meta.json'))['sha256']
                for x in json.loads(buf)['OutBlock_1']:
                    vals=[float(x[k].replace(',','')) for k in FIELDS]
                    if min(vals)<=0 or not vals[2]<=min(vals[0],vals[3])<=max(vals[0],vals[3])<=vals[1]: continue
                    assert x['BAS_DD']==d and x['MKT_NM']==m
                    p[m,x['ISU_CD']][d]=dict(zip(BARS,vals),date=d,name=x['ISU_NM'])
    days=sorted(names)
    rows=[]; last={}
    counts={}
    for j in range(59,len(days)-1):
        q={k:[v[d] for d in days[j-59:j+1]] for k,v in p.items() if all(d in v for d in days[j-59:j+1])}
        q={k:v for k,v in q.items() if all(abs(b['close']/a['close']-1)<=.35 for a,b in zip(v,v[1:]))}
        counts[days[j]]=len(q)
        bench={m:median(b[-1]['close']/b[-21]['close']-1 for k,b in q.items() if k[0]==m) for m in ['KOSPI','KOSDAQ']}
        for k,b in q.items():
            if j-last.get(k,-100)<=20: continue
            x=analyze_symbol(b,*k,b[-1]['name'],bench[k[0]],PIN)
            if not x['formal_scope_candidate']: continue
            plan=x['representative_plan']; geo=plan['geometry']; lo,hi,stop=[geo[k] for k in ('entry_low','entry_high','stop')]
            if not 0<stop<lo<=hi or (hi-stop)/hi>.05: continue
            last[k]=j
            t,prev=b[-1],b[-2]
            recovered=t['low']<=hi and t['close']>=lo and t['close']>prev['close'] and 2*t['close']>=t['high']+t['low']
            forward=[]
            for d in days[j+1:]:
                if d not in p[k]: break
                forward.append(p[k][d])
            op=forward[0]['open'] if forward else None
            state='OPEN_IN_BAND_SCENARIO' if op is not None and lo<=op<=hi else 'NOT_SIMULATED_AS_FILLED'
            rows.append(dict(signal=days[j],market=k[0],code=k[1],name=t['name'],recovered=recovered,opening_state=state,
                range=[lo,hi],stop=stop,next_open=op,windows={str(n):evaluate(forward,lo,hi,stop,n) for n in (5,10,20)}))
    stats={}
    for arm,data in [('native_technical',rows),('same_pool_support_recovery',[r for r in rows if r['recovered']])]:
        stats[arm]={'signals':len(data),'opening_scenarios':sum(r['opening_state']=='OPEN_IN_BAND_SCENARIO' for r in data),'windows':{}}
        for n in map(str,(5,10,20)):
            v=[x['windows'][n] for x in data if x['windows'][n] is not None]
            stats[arm]['windows'][n]=dict(n=len(v),mean_gross_pct=round(mean(x['pct'] for x in v),4) if v else None,stop_count=sum(x['stop'] for x in v))
    out=dict(schema='DOTS_RECOVERY_AB_RESEARCH_V1',source_artifact=17293847010,source_sha256=PIN,prior_source_artifact=16614986547,prior_source_sha256=prior_pin,asof=days[-1],signals_by_date_universe=counts,stats=stats,decision='HOLD',research_only=True,trade_approved=False,delivery_authorized=False,limits=['exact 60-session warmup; only archive-backed horizons included','technical only; business-sector and comparable finance coverage not certified; existing name exclusions are applied','one common 20-session candidate cooldown for both arms','opening scenarios, not fills; no costs; missing forward bars truncate horizons','exploratory rule, not independent confirmation'],rows=rows)
    Path('dots_recovery_ab_20261218.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    print(stats, list(counts)[0],list(counts)[-1])
if __name__=='__main__':run()
