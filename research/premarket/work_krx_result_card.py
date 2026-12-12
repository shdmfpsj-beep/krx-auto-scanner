"""A compact, offline-only result view. Never a Telegram payload or approval."""
from datetime import date, datetime, timezone
from hashlib import sha256
from html import escape as h
from pathlib import Path
import base64
import json
import math
import re

LABEL = {'HOLD_FINANCIAL_UNVERIFIED':'자료 확인 보류 (정상 CASH 아님)',
         'CASH':'선정 없음 (CASH)', 'ERROR':'실행 오류'}
REASONS = {'interest_bearing_debt_excluding_leases':'리스 제외 이자부 차입금 근거 미확인',
           'interest_expense':'이자비용 근거 미확인'}

def read(p):
    return json.loads(p.read_text())

def number(v):
    return type(v) in (int,float) and math.isfinite(v)

def fmt(v):
    return f'{v:,.0f}' if number(v) else '미확인'

def indexed(rows):
    result = {}
    for r in rows:
        code = r['code']
        if not re.fullmatch(r'[0-9A-Z]{6}',code) or code in result:
            raise ValueError('INVALID_CANDIDATE_IDENTITY')
        result[code] = r
    return result

def build(root, now=None):
    root = Path(root)
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError('TIMEZONE_REQUIRED')
    proof, sel, decisions = [read(root/(x+'.json')) for x in ('proof','selection','candidate_decisions')]
    charts = root/'all_candidate_report'
    manifest = read(charts/'manifest.json')
    asof = proof['asof']
    date.fromisoformat(asof)
    if any(x.get('asof')!=asof or x.get('trade_approved') is not False for x in (proof,sel,decisions,manifest)):
        raise ValueError('RESULT_SCOPE_MISMATCH')
    if proof['telegram_sends']!=0 or proof['production_applied'] is not False:
        raise ValueError('NOT_NO_SEND_PROOF')
    status = proof['operational_status']
    if status!=sel['operational_status'] or status!=decisions['operational_status']:
        raise ValueError('STATUS_MISMATCH')
    valid_until = datetime.fromisoformat(manifest['entry_valid_until'])
    if valid_until.tzinfo is None:
        raise ValueError('VALIDITY_TIMEZONE_REQUIRED')
    ds, ms = indexed(decisions['candidates']), indexed(manifest['candidates'])
    selected = list(indexed(sel['selected']))
    counts = decisions['summary']
    if (selected!=manifest['selected_codes'] or len(selected)!=counts['final_top5']
        or len(selected)>5 or counts!=proof['decision'] or len(ms)!=proof['png_verified']
        or len(ds)!=counts['technical_candidates'] or not set(ds).issubset(ms)
        or (status.startswith('HOLD') or status in ('ERROR','CASH')) and selected):
        raise ValueError('RESULT_RECONCILIATION_FAILED')
    cards=[]
    for code,d in ds.items():
        if d['technical_status'] not in ('ENTRY_READY','NEAR_ENTRY'):
            continue
        if d['financial_verdict']!='REVIEW_REQUIRED' and code not in selected:
            continue
        m=ms[code]
        low,high,stop,risk=(d.get(k) for k in ('entry_low','entry_high','stop_ref','risk_pct'))
        if (not all(number(v) for v in (low,high,stop,risk)) or not 0<stop<low<=high
            or not 0<risk<=5 or abs(100*(high-stop)/high-risk)>0.011
            or m.get('geometry_validated') is not True
            or any(m.get(k)!=d.get(k) for k in ('entry_low','entry_high','stop_ref','risk_pct'))
            or m.get('entry_valid_until')!=manifest['entry_valid_until']):
            if code in selected: raise ValueError('SELECTED_PLAN_INVALID')
            continue
        name=m['image']
        if Path(name).name!=name or not name.endswith('.png'):
            raise ValueError('INVALID_IMAGE_PATH')
        b=(charts/name).read_bytes()
        if sha256(b).hexdigest()!=m['image_sha256'] or not b.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('IMAGE_HASH_MISMATCH')
        cards.append((d,m,b))
    if not set(selected).issubset({d['code'] for d,_,_ in cards}):
        raise ValueError('SELECTED_CARD_MISSING')
    expired = now>=valid_until
    when = '유효기간 종료 · 과거 연구 자료' if expired else '검증용 계획 · 거래 승인 없음'
    html_cards=[]
    for d,m,b in cards:
        verdict='TOP5 연구 선정' if d['code'] in selected else 'REVIEW · 재무 보류'
        reasons=' · '.join(h(REASONS.get(x,x)) for x in d['reasons']) or '별도 승인 필요'
        html_cards.append(f"""<article><small>{verdict}</small><h2>{h(d['name'])} <span>{h(d['code'])}</span></h2>
        <p class="notice">{when} · 현재 매매 지시 아님</p>
        <p>기준일 종가 {fmt(m.get('asof_close'))}원</p>
        <div class="grid"><div>연구 매수구간<b>{fmt(d['entry_low'])}~{fmt(d['entry_high'])}원</b></div><div>구조손절<b>{fmt(d['stop_ref'])}원 · {d['risk_pct']:.2f}%</b></div><div>1차 저항<b>{fmt(m.get('r1_ref'))}원</b></div><div>2차 저항<b>{fmt(m.get('r2_ref'))}원</b></div></div>
        <p>기존 기준 보류 사유: {reasons}</p><p>계획 만료: {h(valid_until.isoformat())}</p>
        <details><summary>원본 PNG 보기</summary><img alt="과거 연구 차트" src="data:image/png;base64,{base64.b64encode(b).decode()}"></details></article>""")
    fin=counts['financial_decisions']
    title=LABEL.get(status,status)
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>강현AI PRO 검증 결과</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#edf2f7;color:#172b42;font:16px/1.6 system-ui,sans-serif}}main{{max-width:720px;margin:auto;padding:16px}}header,section,article{{padding:16px;background:white;border-radius:12px;margin-bottom:12px}}header{{background:#173754;color:white}}h1,h2,p{{margin:0 0 10px}}h1{{font-size:25px}}h2{{font-size:20px}}span,small{{font-size:13px}}.grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:12px 0}}.grid div{{background:#eef4fa;padding:10px;border-radius:8px;overflow-wrap:anywhere;font-size:13px}}b{{display:block;font-size:18px}}.notice{{background:#fff0d7;padding:10px;color:#824800;font-weight:bold}}img{{width:100%;height:auto;display:block;margin-top:12px}}summary{{cursor:pointer;color:#164d87;font-weight:bold}}</style><main><header><small>기준 거래일 {h(asof)} · 무발송 검증 전용</small><h1>강현AI PRO</h1><p>최종 판정: {h(title)}</p></header>
    <section><h2>실행 결과</h2><div class="grid"><div>전체시장<b>{counts['market_symbols']:,}</b></div><div>60일 분석<b>{counts['valid_60_session_symbols']:,}</b></div><div>TOP5 연구 선정<b>{len(selected)}</b></div><div>재무 확인 필요<b>{fin['REVIEW_REQUIRED']}</b></div></div>
    <p>기술 후보 {proof['technical_count']} · 중복 제외 {proof['duplicate_removed']} · 재무 심사 {counts['financial_processed']} · 재무 위험 제외 {fin['REJECTED_FINANCIAL_RISK']}</p><p>검증 PNG {proof['png_verified']}장 · 실전 Telegram 발송 0건. 매매 접근성이 없는 관찰 차트는 전면 표시하지 않습니다.</p><p class="notice">정규장 독립 확인: {'완료' if proof['regular_session_certified'] else '미완료'} · 권리변동: {'완료' if proof['corporate_actions_certified'] else '미확인'} · 운영 전환 미승인</p></section>
    <section><h2>매수 접근성 있는 연구 후보: {len(cards)}건</h2><p>기존 기술 기준·5% 위험 상한을 만족하고 동일 증거로 대조된 후보만 표시. 실제 체결 또는 매매 승인 아님.</p></section>{''.join(html_cards) or '<section>표시할 적격 연구 가격구간 없음.</section>'}<section><small>이 결과판은 판정 알고리즘을 변경하지 않습니다. 전체 차트와 사유는 원본 검증 자료에 보존됩니다.</small></section></main></html>"""

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(build(a.root),encoding='utf-8')
