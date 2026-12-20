"""Freeze all active prior-session NEXTGEN zones before reading the test session."""
import json,hashlib,zipfile,sys
from pathlib import Path
from collections import Counter
from c3_source_archive import ENDPOINTS
from c3_nextgen_shadow import normalize_payloads
from c3_nextgen_structure import normalize,market_structure,support_zones

def zones(series):
    bars,dates=normalize(series)
    structure=market_structure(bars,dates)
    return [z for z in support_zones(bars,structure['pivots'],structure['trace'],len(bars)-1) if z['active']]

def observe(active,prev,bar):
    touches=[]
    for z in active:
        lo,hi=z['low'],z['high']
        if prev<lo or bar['low']>hi:continue
        if bar['high']<lo:state='GAP_BELOW'
        elif bar['close']<lo:state='CLOSE_BELOW'
        elif bar['close']>prev and 2*bar['close']>=bar['high']+bar['low']:state='RECOVERY'
        else:state='UNRESOLVED'
        touches.append(dict(low=lo,high=hi,role=z['role'],state=state))
    states={v['state'] for v in touches}
    state=('NO_ZONE' if not active else 'NO_TEST') if not states else next(iter(states)) if len(states)==1 else 'MIXED'
    return dict(active_count=len(active),state=state,tests=touches)

def panel(file):
    with zipfile.ZipFile(file) as z:
        dates=json.loads(z.read('krx_source_manifest.json'))['session_dates']
        payloads={(dt,e):json.loads(z.read(f'krx_live_attempt/{e}_{dt}.json'))['OutBlock_1'] for dt in dates for e in ENDPOINTS.values()}
        series=normalize_payloads(payloads,dates)[0]
    return dates,{s['code']:s for s in series}

def run():
    for path,pin in [('dec17.zip','cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'),('raw.zip','deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'),('evidence.zip','25858823d6ac4be18f0a1d2a388a5d22c480c8a0880a7080b7b19b81b3d4b5c4')]:
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==pin
    prior,pre=panel('dec17.zip')
    assert prior[-1]=='20261217'
    frozen={c:zones(s['bars']) for c,s in pre.items()}
    days,post=panel('raw.zip')
    assert days[:-1]==prior[1:] and days[-1]=='20261218'
    base=json.loads(zipfile.ZipFile('evidence.zip').read('actual_classification.json'))
    out=[]
    for r in base['candidate_disposition']:
        c=r['code']
        b=post[c]['bars']
        assert b[-1]['close']==r['close']
        if c not in pre:obs=dict(state='NO_PRIOR_PANEL',tests=[],active_count=0)
        else:
            assert b[:-1]==pre[c]['bars'][1:]
            obs=observe(frozen[c],b[-2]['close'],b[-1])
        out.append(dict(code=c,name=r['name'],bucket=r['bucket'],close=r['close'],previous=b[-2]['close'],**obs))
    print(Counter((x['bucket'],x['state']) for x in out))
    Path('prior_support.json').write_text(json.dumps(dict(frozen=prior[-1],observed=days[-1],universe_before=len(pre),cohort_selected_after=True,rows=out,trade_approved=False,delivery_authorized=False),ensure_ascii=False))
if __name__=='__main__':run()
