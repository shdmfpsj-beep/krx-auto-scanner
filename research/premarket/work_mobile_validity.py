"""Render the authenticated WORK technical-preview result without rescan or approval."""
import argparse
from datetime import date, datetime
from hashlib import sha256
from html import escape
import json
from math import isfinite
from pathlib import Path
import re
from zoneinfo import ZoneInfo

KST = ZoneInfo('Asia/Seoul')
SCHEMA = 'C3_ULTIMATE_WORK_TECHNICAL_PREVIEW_V1'
UNVERIFIED = 'REVIEW_MISSING_APPROVAL_EVIDENCE'
NO_ACTION = ('native_production_receipt','trade_approved','orders_enabled','delivery_enabled')


def money(price):
    if isinstance(price,bool) or not isinstance(price,(int,float)) or not isfinite(price) or price<=0 or int(price)!=price:
        raise ValueError('PREVIEW_INVALID_PRICE')
    return f'{price:,.0f}원'


def details(row):
    lo,hi,stop,r1,r2=(row.get(k) for k in ('entry_low','entry_high','stop_ref','r1_ref','r2_ref'))
    for v in (lo,hi,stop,r1,r2):
        if v is not None: money(v)
    if None in (lo,hi,stop) or not stop<lo<=hi or 100*(hi-stop)>5*hi:
        raise ValueError('PREVIEW_UNSAFE_OR_MISSING_BAND')
    if (r1 is not None and r1<=hi) or (r2 is not None and (r1 is None or r2<=r1)):
        raise ValueError('PREVIEW_BAD_RESISTANCE')
    risk=100*(hi-stop)/hi
    reported=row.get('risk_pct')
    if isinstance(reported,bool) or not isinstance(reported,(int,float)) or not isfinite(reported) or abs(reported-risk)>0.011:
        raise ValueError('PREVIEW_RISK_MISMATCH')
    return [('당시 기준 종가',money(row['close'])),('당시 조건부 진입 구간',f'{money(lo)}~{money(hi)}'),
            ('종가 기준 구조손절',money(stop)),('구간 상단 기준 계획 위험',f'{risk:.2f}%'),
            ('저항 R1 / R2',' / '.join(money(v) if v is not None else '미확인' for v in (r1,r2)))]


def render(report, requested_asof, now):
    want=date.fromisoformat(requested_asof)
    if now.utcoffset() is None:
        raise ValueError('PREVIEW_REQUIRES_OFFSET')
    prefix='<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>기술 연구 미리보기</title><style>body{font:16px/1.55 system-ui;max-width:40rem;margin:auto;padding:1rem;color:#18334a}section{margin:1rem 0;padding:1rem;border:1px solid #bed0de;border-radius:10px}dt{font-weight:bold}dd{margin:0 0 .4rem}</style><main>'
    head=f'<h1>{want.isoformat()} 기술 연구 미리보기</h1>'
    if report is None or report.get('asof')!=want.strftime('%Y%m%d'):
        return prefix+head+'<p>해당 기준일 검증 자료 미확보. 결과 없음이나 CASH를 뜻하지 않습니다.</p></main></html>'
    if (report.get('schema')!=SCHEMA or report.get('source')!='WORK_NO_SEND_CHECKPOINT'
            or report.get('decision')!=UNVERIFIED or report.get('top')!=[]
            or any(report.get(k) is not False for k in NO_ACTION)):
        raise ValueError('PREVIEW_NOT_WORK_RESEARCH_ONLY')
    raw=report.get('entry_valid_until')
    expiry=datetime.fromisoformat(raw)
    if expiry.utcoffset() is None or expiry.astimezone(KST).date()<=want:
        raise ValueError('PREVIEW_EXPIRY_NOT_VERIFIED')
    exp=expiry.astimezone(KST).strftime('%Y-%m-%d %H:%M KST')
    expired=now>=expiry
    validity='만료 · 역사적 참고만' if expired else '기술 검토 시한 · 매수 승인 아님'
    sections=[]
    seen=set()
    for row in report['nextgen_price_references']:
        code=row.get('code')
        mode=row.get('state')
        kind=row.get('entry_status')
        if (not isinstance(code,str) or not re.fullmatch('[A-Z0-9]{6}',code) or code in seen
                 or row.get('trade_approved') is not False or row.get('entry_valid_until')!=raw
                 or (mode,kind) not in (('WATCH','WATCH'),(UNVERIFIED,'ENTRY_READY'),(UNVERIFIED,'NEAR_ENTRY'))):
            raise ValueError('PREVIEW_BAD_CANDIDATE_STATE')
        seen.add(code)
        name=escape(row['name'])
        if mode=='WATCH':
            sections.append(f'<section><h2>{name} ({code})</h2><p>WATCH · 관찰 전용 · 신규 진입가 없음</p></section>')
            continue
        fields=''.join(f'<dt>{k}</dt><dd>{v}</dd>' for k,v in details(row))
        sections.append(f'<section><h2>{name} ({code})</h2><p><strong>REVIEW · {kind} 기술 확인 · 실전 매수 미승인</strong></p><p>{validity} · {exp}</p><dl>{fields}</dl><p>목표 수익률이 아닌 저항 참고값입니다. 추격 금지, 구간 미도달 PASS. 체결 확인 아님.</p></section>')
    return prefix+head+'<p>WORK 기술 기록만 표시합니다. 중복·재무·상장 제한·기업행위 등 최종 판정은 이 화면에서 확인하지 않습니다. 실전 TOP5/CASH 아님.</p>'+''.join(sections)+'</main></html>'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--requested-asof',required=True)
    p.add_argument('--report',nargs=2,metavar=('JSON','SHA256'))
    p.add_argument('--now',type=datetime.fromisoformat,default=None)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    data=None
    if a.report:
        path,pin=a.report
        raw=Path(path).read_bytes()
        if not re.fullmatch('[0-9a-f]{64}',pin) or sha256(raw).hexdigest()!=pin:
            raise ValueError('PREVIEW_PIN_MISMATCH')
        data=json.loads(raw)
    page=render(data,a.requested_asof,a.now or datetime.now(KST))
    with a.output.open('x',encoding='utf-8') as out:
        out.write(page)


if __name__=='__main__':
    main()
