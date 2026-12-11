"""Render a standalone mobile research report from the pinned comparison and PNG evidence."""
import argparse
import base64
import hashlib
from html import escape as h
import json
from pathlib import Path
from zipfile import ZipFile
from work_ultimate_compare import PROOF_SHA

def fmt(v, suffix=''):
    return '미확인' if v is None else f'{v:,.2f}'.rstrip('0').rstrip('.')+suffix if isinstance(v,float) else f'{v:,}'+suffix if isinstance(v,int) else h(str(v))
LABELS={'DUPLICATE_EXCLUDED':'중복 제외','REVIEW':'REVIEW · 진입 검토 보류','WATCH':'WATCH · 관찰만','REJECTED_FINANCIAL_RISK':'재무위험 제외'}
REASONS={'ANNUAL_CAPITAL_EVIDENCE_MISSING':'연간 자본금 원본 미확보','RECENT_CAPITAL_EVIDENCE_MISSING':'최근 자본금 원본 미확보','KRX_RESTRICTION_STATUS_UNVERIFIED':'거래 제한 상태 미확인','interest_bearing_debt_excluding_leases':'리스 제외 차입금','interest_expense':'세부 이자비용','RECENT_LIQUIDITY_MITIGANTS_REVIEW':'유동성 보완근거','RECENT_LIQUIDITY_RISK_REVIEW':'유동성 위험 추가 검토','AUDIT_AND_GOING_CONCERN_UNVERIFIED':'감사 및 계속기업 확인 필요','SECTOR_MODEL_REQUIRED':'별도 금융업 모델 필요'}
def reason(seq):return ' · '.join(h(REASONS.get(x,x)) for x in seq) or '없음'
def growth(g):
    if not g:return '<p>동일 공시 접수번호로 확인된 성장 지표 없음</p>'
    out='<table><tr><th>기간</th><th>매출 YoY</th><th>영업익 YoY</th><th>영업이익률</th></tr>'
    for name,k in [('연간','annual'),('최근 누적','recent_ytd')]:
        r=g[k];out+=f'<tr><td>{name}</td><td>{fmt(r["sales_yoy_pct"],"%")}</td><td>{fmt(r["op_yoy_pct"],"%")}</td><td>{fmt(r["margin_pct"],"%")}</td></tr>'
    return out+'</table><small>WORK 접수번호 기록 기반 관측치 · 개별 분기 및 일회성 이익 미검증</small>'
def render(d,proof):
    if d['trade_approved'] is not False or d['proof_sha256']!=PROOF_SHA or hashlib.sha256(proof.read_bytes()).hexdigest()!=PROOF_SHA:
        raise ValueError('REPORT_INPUT_MISMATCH')
    cards=[]
    with ZipFile(proof) as z:
        m=json.loads(z.read('analysis/all_candidate_report/manifest.json'))
        imgs={r['code']:r for r in m['candidates']}
        for r in sorted(d['rows'],key=lambda x:({'REVIEW':0,'WATCH':1,'REJECTED_FINANCIAL_RISK':2,'DUPLICATE_EXCLUDED':3}[x['ultimate']],x['code'])):
            f=r.get('finance');core=(f or {}).get('core',{});g=(f or {}).get('growth',{})
            lo,hi=r.get('entry',[None,None]);plan=(f'<p class="historical">과거 연구 구간 {fmt(lo)}~{fmt(hi)}원 · 구조손절 {fmt(r.get("stop"))}원 · 위험 {fmt(r.get("risk"),"%")} · R1 {fmt(r.get("r1"))} / R2 {fmt(r.get("r2"))}<br>유효기간 종료: 12/11 15:30 KST. 매매 신호 아님.</p>' if lo is not None and hi is not None and r['ultimate']!='DUPLICATE_EXCLUDED' else '')
            img=''
            if r['code'] in imgs:
                obj=imgs[r['code']];b=z.read('analysis/all_candidate_report/'+obj['image'])
                if hashlib.sha256(b).hexdigest()!=obj['image_sha256']:raise ValueError('PNG_HASH_MISMATCH')
                img=f'<details><summary>기존 검증 PNG 열기 (과거 자료)</summary><img loading="lazy" alt="{h(r["name"])} 원본 검증 차트" src="data:image/png;base64,{base64.b64encode(b).decode()}"></details>'
            p=r.get('price_score_diagnostic',{})
            ptext=f'{fmt(p.get("observed_points"))} / {fmt(p.get("observed_weight"))}' if p.get('observed_weight') else '미산출'
            content=(f'<p>NEXTGEN 재무: {h(f["native"])} · ULTIMATE 핵심위험: {h(core["status"])}</p><p>필수 보류: {reason(core["pending"])}</p><p>보조 미확인: {reason(core["optional_missing"])}</p><p>위험 제외: {reason(core["blocked"])}</p>{growth(g)}' if f else '<p>중복 제한 또는 신규 후보: 독립 재무 심사 없음</p>')
            cards.append(f'<article><div class="tag">{LABELS[r["ultimate"]]}</div><h3>{h(r["name"])} <small>{h(r["code"])}</small></h3><p>기존 기술 분류 {h(r["native"])} · 기준 종가 {fmt(r.get("close"))}원</p>{plan}<details {"open" if r["ultimate"]=="REVIEW" else ""}><summary>재무·기술 근거</summary>{content}<p>부분 기술 점수 {ptext} (전체 총점 아님)</p><p>VCP: {h(r.get("vcp",{}).get("state","미확인"))} · 섹터 직접 수혜 미확인</p></details>{img}</article>')
    watches=''
    for x in d['independent_watch_rows']:
        watches+=f'<article><div class="tag">독립 WATCH</div><h3>{h(x["name"])} {h(x["code"])}</h3><p>지지 구조 관찰만. 독립 발굴 신호 동시 충족 실패, 중복·재무 미확인. 저항까지 구조상 여유 {fmt(x["geometry"]["headroom_to_resistance_pct_from_upper"],"%")}, 진입 신호 없음.</p></article>'
    return f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>강현AI PRO · ULTIMATE 12/10 통합 검증</title><style>
:root{{color-scheme:light;--ink:#152a42;--muted:#5d6777;--blue:#154c86;--bg:#edf2f7}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}}main{{max-width:730px;margin:auto;padding:16px}}header,article,section{{background:white;border:1px solid #dce3eb;border-radius:15px;padding:16px;margin-bottom:12px}}header{{background:#173754;color:white}}h1{{font-size:25px;margin:0 0 8px}}h2{{font-size:20px;margin:0 0 12px}}h3{{margin:5px 0;font-size:20px}}p{{margin:7px 0;overflow-wrap:anywhere}}small{{color:#697784;font-size:12px}}header small{{color:#d1e2f3}}.stats{{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}}.stat{{background:#e9f2fc;padding:12px;border-radius:10px}}.stat b{{font-size:25px;display:block}}.tag{{font-weight:700;color:#8b4f0c;font-size:13px}}table{{width:100%;border-collapse:collapse;font-size:13px;table-layout:fixed}}td,th{{padding:8px 3px;border-bottom:1px solid #dce3eb;text-align:right}}td:first-child,th:first-child{{text-align:left}}.historical{{background:#fff4dc;padding:11px;border-radius:9px}}details{{border-top:1px solid #dde4ec;margin-top:10px;padding-top:9px}}summary{{cursor:pointer;color:var(--blue);font-weight:650}}img{{width:100%;height:auto;border-radius:8px;margin:8px 0}}a{{color:#224a80;overflow-wrap:anywhere}}.warning{{font-weight:700;color:#9b4300}}</style></head><body><main>
<header><small>기준 거래일 2026-12-10 · 연구 전용</small><h1>강현AI PRO ULTIMATE</h1><p>동일 원본 기반 통합 검증 · 실전 미승인</p></header>
<section><h2>통합 판정: 자료 확인 보류</h2><div class="stats"><div class="stat"><b>2,770</b>원본 전체시장</div><div class="stat"><b>2,521</b>60일 기술 분석</div><div class="stat"><b>0 / 0</b>TOP A / B</div><div class="stat"><b>1 / 16</b>REVIEW / WATCH (독립 WATCH 포함)</div></div><p>기존 기술 19종목 중 2종목 중복 제외, 재무 위험 제외 1. 신규 진입 적격 0. WATCH는 가격 관찰 분류로 재무 통과가 아니다.</p><p class="warning">정상 CASH가 아닌 자료 보류. 모든 과거 계획은 종료됐으며 현재 매매 신호로 사용할 수 없다.</p></section>
<section><h2>전략 통합 범위</h2><p>독립 발굴: 거래대금 선행·상대강도·가격 압축·지지 선반·첫 회복·거래평균가 관측. 2,656개 유효 관측 중 924개에 구성요소 신호가 있었으나 최종 신규 진입 후보 0.</p><p>CAN SLIM 일부(연간/누적 성장·상대강도) 및 SEPA 일부(가격 구조와 위험) 비교. VCP 축소 스윙·거래량 관측 715/2,521은 독립 검증 진단일 뿐 가점 또는 진입 허용이 아니다.</p><p>날짜별 업종 전체 분류·사업 연결·분기 원자료·거래 제한 및 권리변동 미확인. 최종 통합 점수/순위 계산 보류.</p></section>
<h2>관심 종목 상세</h2>{''.join(cards)}<h2>독립 관찰 추가</h2>{watches}
<section><h2>검증 출처</h2><p><a href="https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48733916118/artifacts/16496059751">WORK 무발송 검증 자료</a></p><p><a href="https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48653031220/artifacts/16485086654">60거래일 KRX 원본</a></p><p>KRX·DART 신규 요청 0 · Telegram 0 · 실전 변경 0.</p></section></main></body></html>'''
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--comparison',type=Path,required=True);p.add_argument('--proof',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.write_text(render(json.loads(a.comparison.read_text()),a.proof),encoding='utf-8')
