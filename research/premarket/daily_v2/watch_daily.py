"""Read-only WATCH report, using existing daily decisions and matching bars."""
from pathlib import Path
from datetime import datetime
from html import escape
import json, hashlib, zipfile, sys
from prior_support import panel

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def inputs(frozen):
    if frozen:
        assert digest('focus.zip')=='a02293e7ec87ba5de2a3e5191c99c66caee440b069d4f11f6fc71d04317bb421'
        report=json.loads(zipfile.ZipFile('focus.zip').read('decision.json'))
        assert report['asof']=='20261218'
        return report, 'deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988', {}
    report=json.loads(Path('layers/decision.json').read_bytes())
    actual=json.loads(Path('actual_classification.json').read_bytes())
    assert actual['asof']==report['asof'] and actual['disposition_counts']==report['counts']
    assert actual['delivery_authorized'] is False and actual['trade_approved'] is False
    return report,actual['source_sha256'],actual.get('finance_seed',{})

def select(rows):
    return [r for r in rows if r['bucket']=='WATCH' and
            (r['diag']['structure'] or (r['recovery'] and r['compression']))]

def run(frozen):
    report,pin,finance=inputs(frozen)
    assert digest('raw.zip')==pin
    assert all(report[k] is False for k in ('delivery_authorized','orders_enabled','trade_approved'))
    dates,market=panel('raw.zip')
    day=report['asof']
    assert dates[-1]==day and len(dates)>=10
    chosen=select(report['rows'])
    meta=dict(asof=day,source_sha256=pin,sector=report['official_sector_state'],finance_seed=finance,
              counts=report['counts'],observation_only=True,delivery_authorized=False,orders_enabled=False,
              windows=[dates[-10:-5],dates[-5:]],rows=[])
    for r in chosen:
        bars=market[r['code']]['bars'][-10:]
        assert [b['date'] for b in bars]==dates[-10:] and bars[-1]['close']==r['close'] and r['date']==day
        lows=[min(b['low'] for b in side) for side in (bars[:5],bars[5:])]
        g=r['g']
        gap=round(100*(g['r1']/g['high']-1),4) if g and g.get('r1') and g.get('high') else None
        meta['rows'].append(dict(code=r['code'],name=r['name'],lows=lows,upper_to_r1_pct=gap,
            structure=r['diag']['structure'],recovery_compression=bool(r['recovery'] and r['compression'])))
    if frozen:
        review=json.loads((Path(__file__).resolve().parent.parent/'dots_v3_watch_focus_20261218.json').read_bytes())
        check={q['code']:q for q in review['rows']}
        assert review['raw_sha256']==pin and review['asof']==day and review['observation_only']
        for row in meta['rows']:
            q=check.pop(row['code'])
            assert q['lows_by_5_sessions']==row['lows'] and q['upper_to_r1_pct']==row['upper_to_r1_pct']
        assert not check
    title=datetime.strptime(day,'%Y%m%d').strftime('%Y.%m.%d')
    sector='공식 섹터 미확인' if meta['sector']=='DATA_PENDING' else escape(meta['sector'])
    parts=['''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ULTIMATE · WATCH</title>
<style>*{box-sizing:border-box}body{max-width:640px;margin:auto;padding:12px;background:#eef2f6;color:#12324b;font:15px/1.6 system-ui}header,article{border-radius:16px;padding:16px;margin-bottom:12px;background:white}header{background:#102d48;color:white}small{color:#507084}h2,h3,p{margin:5px 0}b{color:#066653}strong{color:#923811}summary{cursor:pointer}section{padding:9px;background:#edf6f6;border-radius:10px;margin:9px 0}</style>''',
        f'<header>강현AI PRO　/　{title} 종가<h2>WATCH 관심종목 {len(chosen)}개</h2>{sector} · 관찰 전용 · 무발송</header>',
        '<p>가격 구조가 확인됐거나 지지 회복과 압축이 겹친 WATCH입니다. 저점은 연속된 두 5거래일 구간의 최저가입니다. R1은 첫 저항선입니다.</p>']
    if not chosen: parts.append('<p>해당하는 WATCH가 없습니다.</p>')
    for r,item in zip(chosen,meta['rows']):
        tags=[]
        if item['structure']: tags.append('가격 구조 확인')
        if item['recovery_compression']: tags.append('지지 회복과 압축')
        lo,hi=item['lows']
        gap=item['upper_to_r1_pct']
        line='구간 상단 → R1 미확인' if gap is None else f'구간 상단 → R1 {gap:.2f}%'
        gate=' · '.join(r['diag']['gates']) or '기술 기본 조건 충족'
        exp=datetime.fromisoformat(r['expiry_iso'])
        assert exp.tzinfo
        parts.append(f"""<article><small>{escape(r['code'])} · {' / '.join(tags)}</small>
<h3>{escape(r['name'])}　{r['close']:,}원</h3><b>5일 저점 {lo:,.0f} → {hi:,.0f}원</b>
<p>{escape(gate)}</p><section>{escape(r['prices'])}<br>{escape(r['targets'])}<br>{line}</section>
<strong>{escape(r['condition'])}</strong><details><summary>선정 근거와 추세</summary>{escape(r['reason'])}<br>{escape(r['score'])}<br>{escape(r['trend'])}</details>
<small data-end="{int(exp.timestamp()*1000)}">분석 시한 {escape(r['expiry'])}</small></article>""")
    parts.append("""<script>function update(){for(const s of document.querySelectorAll('[data-end]'))if(Date.now()>=Number(s.dataset.end)&&!s.dataset.done){s.textContent+=' · 기간 종료';s.dataset.done='1'}}update();setInterval(update,15000);document.addEventListener('visibilitychange',update)</script></html>""")
    out=Path('watch');out.mkdir(exist_ok=True)
    stem=out/('V3_WATCH_'+day)
    stem.with_suffix('.html').write_text('\n'.join(parts))
    stem.with_suffix('.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2,allow_nan=False))
    from build_v3_watch_context import build
    context_input=dict(schema='DOTS_V3_WATCH_FOCUS_V1',asof=day,observation_only=True,
        raw_sha256=pin,focus_sha256=digest('focus.zip' if frozen else 'layers/decision.json'),
        sector_state=meta['sector'],rows=[])
    for r,item in zip(chosen,meta['rows']):
        g=r['g'] or {}
        context_input['rows'].append(dict(code=r['code'],name=r['name'],entry_plan=r['plan'],
            lows_by_5_sessions=item['lows'],latest_bar={'close':r['close']},existing_diagnostics=r['diag'],
            recovery_compression=item['recovery_compression'],trend_observation=r['trend'],
            historical_levels=dict(g,expiry=g.get('expiry') or r['expiry_iso']),
            upper_to_r1_pct=item['upper_to_r1_pct'],close_vs_historical_band='INSIDE' if r['inside'] else None))
    context=build(context_input,day)
    if frozen:
        official=json.loads(Path(__file__).with_name('dots_v3_watch_context_20261218.json').read_bytes())
        for obj in (official,context):
            for key in ('rows','in_band_historical_references'):obj[key].sort(key=lambda row:row['code'])
        assert official==context
    context['focus_source']='focus.zip' if frozen else 'layers/decision.json'
    name=out/('V3_context_'+day)
    name.with_suffix('.json').write_text(json.dumps(context,ensure_ascii=False,indent=2))
    labels={'UP_CANDIDATE':'상승 전환 후보','DOWNTREND':'하락 추세','RANGE':'횡보','UPTREND':'상승 추세'}
    cards=[parts[0].split('<header>')[0],f'<header>{title} 종가 · WATCH<h2>지지 회복과 압축 이후 저점 상승</h2>{len(context["rows"])}종목 · {sector} · 관찰 전용</header><p>저항 구간 하단까지의 거리는 종가 기준입니다. 목표수익률이나 진입 신호로 해석하지 마세요.</p>']
    for q in context['rows']:
        gap=q['close_to_resistance_lower_pct']
        distance='미확인' if gap is None else f'{gap:.2f}%'
        trend=labels.get(q['engine_direction'],'추세 미확인')
        gates=' · '.join(q['technical_gates']) or '기술 기본 조건 충족'
        cards.append(f"""<article><small>{q['code']} · {trend}</small><h3>{escape(q['name'])}　{q['close']:,}원</h3>
        <b>5일 저점 {q['prior_5_low']:,.0f} → {q['recent_5_low']:,.0f}원</b>
        <section>저항 구간 하단까지 {distance}<br>시장 대비 {q['market_relative_pp']:+.2f}%p</section>
        {escape(q['trend_context'])}<p><strong>{escape(gates)}</strong></p></article>""")
    name.with_suffix('.html').write_text(''.join(cards)+'</html>')
    print('WATCH_CONTEXT',day,len(context['rows']))
    print('WATCH_DAILY',day,len(chosen),meta['sector'],finance.get('retained'))
if __name__=='__main__':run('--frozen' in sys.argv)
