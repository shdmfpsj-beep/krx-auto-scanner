"""Read-only structure vs trading eligibility. Does not change any rank or price."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import Counter
from statistics import median
import hashlib,json,sys,zipfile
from build_v3_phone_input import make
from prior_support import panel
from c3_nextgen_engine import analyze_symbol

ROOT=Path(__file__).parent

def describe(a):
    m=a['metrics']
    c=m['close']
    support=max((z for z in a['confirmed_support_candidates'] if z['active'] and z['low']<=c),key=lambda z:z['low'],default=None)
    resistance=min((z for z in a['confirmed_resistance_candidates'] if z['active'] and z['high']>=c),key=lambda z:z['low'],default=None)
    def zone(z):return [round(z['low'],2),round(z['high'],2)] if z else None
    gates=[]
    if m['value20']<1e9:gates.append('20일 평균 거래대금 10억원 미만')
    if a['pharmaceutical_biotech_excluded']:gates.append('제약·바이오 제외')
    if a['overheated']:gates.append('과열 기준 해당')
    if m['rs']<=0:gates.append('시장 대비 상대강도 0 이하')
    assert (not gates)==a['opportunity_scope']
    assert (a['new_structure_candidate'] and not gates)==a['formal_scope_candidate']
    plan=a.get('representative_plan') or {}
    return dict(structure=a['new_structure_candidate'],technical_scope=a['opportunity_scope'],
        formal_candidate=a['formal_scope_candidate'],direction=a['structure']['latest']['direction'],
        pattern=plan.get('pattern'),state=plan.get('state'),support=zone(support),resistance=zone(resistance),
        gates=gates,turnover_20=m['value20'],rs_pp=round(100*m['rs'],3))

def read(path,pin):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError(path)
    return zipfile.ZipFile(path)

def run(frozen):
    now=datetime.now(ZoneInfo('Asia/Seoul'))
    if frozen:
        pin='25858823d6ac4be18f0a1d2a388a5d22c480c8a0880a7080b7b19b81b3d4b5c4'
        data=json.loads(read('evidence.zip',pin).read('actual_classification.json'))
        z=read('v3.zip','9241c1903ac51869a6729279b0221faf392560ae3dc988444dd4f278592aafd5')
        brief=json.loads(z.read('brief.json'))
        page=z.read('ULTIMATE_V3.html').decode()
        seed=json.loads((ROOT.parent/'dots_v3_phone_20261218.json').read_bytes())
        assert seed==make(data,'20261218',datetime.fromisoformat(seed['view_at']),pin)
    else:
        raw=Path('actual_classification.json').read_bytes()
        data=json.loads(raw)
        pin=hashlib.sha256(raw).hexdigest()
        brief=json.loads(Path('v3/brief.json').read_bytes())
        page=Path('v3/ULTIMATE_V3.html').read_text()
    assert not data['delivery_authorized'] and not data['trade_approved']
    assert hashlib.sha256(Path('raw.zip').read_bytes()).hexdigest()==data['source_sha256']
    dates,symbols=panel('raw.zip')
    assert dates[-1]==data['asof']==brief['asof']
    dot=make(data,dates[-1],now,pin)
    linked={r['code']:r for r in dot['rows']}
    bench={m:median(x['bars'][-1]['close']/x['bars'][-21]['close']-1 for x in symbols.values() if x['market']==m) for m in ('KOSPI','KOSDAQ')}
    assert set(linked)=={r['code'] for r in brief['rows']}
    for r in brief['rows']:
        c=r['code'];x=symbols[c];q=linked[c]
        assert q['close']==r['close']==x['bars'][-1]['close'] and r['bucket']==q['bucket'] and r['components']==q['observed_scores']
        obs=describe(analyze_symbol(x['bars'],x['market'],c,x['name'],bench[x['market']],data['source_sha256']))
        ref=q['reference']
        if ref and r['g']:
            assert all(r['g'][k]==ref[k] for k in ('low','high','stop','r1','r2'))
        r.update(diag=obs,expiry_iso=data['expiry'],plan=q['plan'],reference=ref)
        r['kind']='조건부 구간' if q['plan'] else '참고 구간'
        if not q['plan']: r['prices']=r['prices'].replace('정식 구간','참고 구간')
    brief.update(display_state=dot['display_state'],official_sector_state=dot['official_sector_state'],historical_return_is_release_gate=False)
    out=Path('layers');out.mkdir(exist_ok=True)
    js=json.dumps(brief,ensure_ascii=False,allow_nan=False)
    (out/'decision.json').write_text(js)
    import csv
    with (out/'V3_structure.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['거래일','종목코드','종목명','등급','가격구조','기술기본조건','미충족','지지','저항','정식계획존재','분석시한','기존근거'])
        for r in brief['rows']:
            d=r['diag']
            w.writerow([r['date'],r['code'],r['name'],r['bucket'],d['structure'],d['technical_scope'],' / '.join(d['gates']),d['support'],d['resistance'],bool(r['plan']),r['expiry'],r['reason']])
    charts=page.split(',charts=',1)[1].split(',el=id=>',1)[0]
    assert set(json.loads(charts))==set(linked)
    (out/'ULTIMATE_V3_focus.html').write_text((ROOT/'focus.html').read_text().replace('__REPORT__',js.replace('<','\\u003c')).replace('__CHARTS__',charts))
    print('V3_LAYERS',Counter((x['bucket'],x['diag']['structure'],x['diag']['technical_scope']) for x in brief['rows']))
if __name__=='__main__':run('--frozen' in sys.argv)
