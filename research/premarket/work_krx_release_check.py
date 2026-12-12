"""Offline 20261210 only. No sender, credentials or mutable ledger."""
from datetime import timezone,datetime
import json,sys
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from work_krx_mobile_png import validate_bars
from work_krx_chart_only import encode, checked_bytes
from work_krx_preview_gate import verify_png,market_state
from work_krx_residual import guards
from PIL import Image
def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()
def run(root,raw,scan,out):
    out.mkdir(parents=True,exist_ok=True)
    summary=read(root/'replay_summary.json')
    if digest(raw)!=summary['source_sha256'] or summary['raw_slots_reused']!=120:raise ValueError('PIN')
    day=summary['asof']
    m=read(root/'minimum_risk_evidence.json')
    rows=guards(m)
    events=Path(__file__).with_name('work_krx_events_20261210.json')
    if digest(events)!='9709a9c91396cff6a968fddf3e4de675ffc602d8bee36649561380e95c52ec80':raise ValueError('EVENT_PIN')
    e=read(events)
    if e['asof']!=day or e['supplemental_requests']!=5 or e['trade_approved'] is not False:raise ValueError('EVENT_SCOPE')
    (out/'residual.json').write_bytes(events.read_bytes())
    folder=root/'analysis/all_candidate_report'
    report=read(folder/'manifest.json')
    for r in report['candidates']:verify_png(folder,r,day)
    d=read(scan)
    mapped={r['code']:r for r in d['rows']}
    if (d['schema']!='ULTIMATE_FROZEN_WORK_COMPARISON_V1' or d['asof']!=day or d['source_sha256']!=digest(raw)
        or d['classification']!={'REVIEW':17,'WATCH':1,'DUPLICATE_EXCLUDED':2}
        or d['top_a'] or d['top_b'] or d['telegram_sends'] or d['production_applied'] is not False
        or len(mapped)!=20 or set(rows)!={k for k,r in mapped.items() if r['bucket']=='REVIEW'}
        or d['trade_approved'] is not False or len(report['candidates'])!=19):raise ValueError('SCOPE')
    pending={code:market_state(code,day,{}, {}) for code in rows}
    cards=[]
    with ZipFile(raw) as z:
        for r in d['rows']:
            if r['bucket']!='REVIEW' or not r['band'] or None in r['band']:continue
            code=r['code']
            if code in m['guards']['historical_duplicate_excluded_codes']:raise ValueError('DUPLICATE')
            bars=[]
            for n in sorted(z.namelist()):
                if not n.startswith('krx_live_attempt/') or not n.endswith('.json') or n.endswith('.meta.json'):continue
                for x in json.loads(z.read(n))['OutBlock_1']:
                    if x['ISU_CD']==code:
                        bars.append(dict(date=x['BAS_DD'],open=int(x['TDD_OPNPRC']),high=int(x['TDD_HGPRC']),low=int(x['TDD_LWPRC']),close=int(x['TDD_CLSPRC']),volume=int(x['ACC_TRDVOL']),name=x['ISU_NM']))
            bars.sort(key=lambda b:b['date'])
            validate_bars(bars,day)
            if bars[-1]['name']!=r['name'] or r['expiry']!=m['guards']['entry_valid_until']:raise ValueError('ISSUER_DATE')
            p=dict(name=r['name'],code=code,close=bars[-1]['close'],bars=bars,entry_low=r['band'][0],entry_high=r['band'][1],stop_ref=r['stop'],risk_pct=r['risk_pct'],r1_ref=r['r1'],r2_ref=r['r2'],entry_valid_until=r['expiry'])
            if abs((p['entry_high']-p['stop_ref'])*100/p['entry_high']-p['risk_pct'])>.011:raise ValueError('RISK_MISMATCH')
            if not 0<p['stop_ref']<p['entry_low']<p['entry_high'] or (p['entry_high']-p['stop_ref'])*100>5*p['entry_high']:raise ValueError('STOP')
            path=out/(code+'_ULTIMATE_REVIEW.png')
            clock=datetime.now(timezone.utc)
            path.write_bytes(encode(day,'REVIEW',p,clock))
            checked_bytes(out,day,'REVIEW',p,clock)
            with Image.open(path) as im:im.verify()
            pending[code]=market_state(code,day,{}, {})
            cards.append(dict(code=code,name=p['name'],route=r['route'],technical=r['technical'],category='REVIEW',image=path.name,sha256=digest(path),trade_approved=False))
    if len(cards)!=3:raise ValueError('PREVIEW_COUNT')
    result=dict(asof=day,decision='HOLD',pending=pending,archived_requests=70+5,financial_periods=32,
        verified_native_images=19,cards=cards,telegram_sends=0,delivery_authorized=False,trade_approved=False,
        selected=[],new_sessions_verified=0)
    (out/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
