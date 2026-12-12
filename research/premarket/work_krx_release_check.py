"""Offline 20261210 only. No sender, credentials or mutable ledger."""
from datetime import timezone,datetime
import json,sys
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from work_krx_mobile_png import validate_bars, render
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
    if d['asof']!=day or set(d['financial'])!=set(rows) or d['trade_approved'] is not False or len(report['candidates'])!=19:raise ValueError('SCOPE')
    pending={code:market_state(code,day,{}, {}) for code in rows}
    cards=[]
    with ZipFile(raw) as z:
        for r in d['watch']+d['independent']:
            code=r['code']
            if code in d['duplicate']:raise ValueError('DUPLICATE')
            bars=[]
            for n in sorted(z.namelist()):
                if not n.startswith('krx_live_attempt/') or not n.endswith('.json') or n.endswith('.meta.json'):continue
                for x in json.loads(z.read(n))['OutBlock_1']:
                    if x['ISU_CD']==code:
                        bars.append(dict(date=x['BAS_DD'],open=int(x['TDD_OPNPRC']),high=int(x['TDD_HGPRC']),low=int(x['TDD_LWPRC']),close=int(x['TDD_CLSPRC']),volume=int(x['ACC_TRDVOL']),name=x['ISU_NM']))
            bars.sort(key=lambda b:b['date'])
            validate_bars(bars,day)
            g=r['geometry']
            p=dict(name=bars[-1]['name'],code=code,close=bars[-1]['close'],bars=bars,entry_low=g['entry_low'],entry_high=g['entry_high'],stop_ref=g['structural_stop'],risk_pct=g['planned_risk_pct_at_upper'],r1_ref=g['resistance_reference'],r2_ref=None,entry_valid_until=m['guards']['entry_valid_until'])
            if not 0<p['stop_ref']<p['entry_low']<p['entry_high'] or (p['entry_high']-p['stop_ref'])*100>5*p['entry_high']:raise ValueError('STOP')
            path=out/(code+'_ULTIMATE_REVIEW.png')
            render(day,'REVIEW',p,{},datetime.now(timezone.utc),ultimate=True).save(path)
            with Image.open(path) as im:im.verify()
            pending[code]=market_state(code,day,{}, {})
            cards.append(dict(code=code,name=p['name'],route=r['route'],technical='WATCH',category='REVIEW',image=path.name,sha256=digest(path),trade_approved=False))
    result=dict(asof=day,decision='HOLD',pending=pending,archived_requests=70+5,financial_periods=32,
        verified_native_images=19,cards=cards,telegram_sends=0,delivery_authorized=False,trade_approved=False,
        selected=[],new_sessions_verified=0)
    (out/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
