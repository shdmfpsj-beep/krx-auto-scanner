"""Render a dated, read-only mobile report from the frozen WORK JSON."""
from datetime import datetime
from html import escape
import json
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont

KOR={'DUPLICATE_WITHIN_20_SESSIONS':'20거래일 중복 제외',
     'KRX_RESTRICTION_STATUS_UNVERIFIED':'기준일 거래 제한 미확인',
     'ANNUAL_CAPITAL_ASOF_AMENDMENT_CHAIN_UNVERIFIED':'연간 자본금 기준일 정정 이력 미확인',
     'RECENT_CAPITAL_ASOF_AMENDMENT_CHAIN_UNVERIFIED':'최근 자본금 기준일 정정 이력 미확인',
     'ANNUAL_CAPITAL_EVIDENCE_MISSING':'연간 자본금 근거 미확인',
     'RECENT_CAPITAL_EVIDENCE_MISSING':'최근 자본금 근거 미확인',
     'INDEPENDENT_SIGNAL_INTERSECTION_NOT_MET':'기존 독립 관찰 · 유효 진입 조건 미충족',
     'INDEPENDENT_ISSUER_FINANCIAL_DOSSIER_MISSING':'독립 후보 필수 재무 근거 없음',
     'DATED_KRX_RESTRICTIONS_OR_ACTIONS_MISSING':'기준일 거래 제한·권리변동 근거 없음',
     'RECENT_LIQUIDITY_RISK_REVIEW':'유동성 위험 확인 필요',
     'AUDIT_AND_GOING_CONCERN_UNVERIFIED':'기준일 감사·계속기업 검증 미완료',
     'AMENDMENT_MATERIALITY_UNVERIFIED':'첨부 정정 영향 미확인',
     'BASIC_SECTOR_SOLVENCY_EVIDENCE_MISSING':'업종별 지급여력 근거 미확인',
     'OFFICIAL_FINANCIAL_SOURCE_UNVERIFIED':'공식 재무 출처 검증 미완료'}
BUCKET={'DUPLICATE_EXCLUDED':'중복 제외'}
STATE={'NEAR_ENTRY':'범위 근접','ENTRY_READY':'기준일 종가 범위 안','WATCH':'당시 기술 관찰',
       'NO_APPROVABLE_ENTRY':'가격 계획 미승인',
       'IN_BAND_AT_SNAPSHOT_NOT_FILL':'범위 안(체결 아님)',
       'WAIT_FOR_PULLBACK_INTO_BAND_OR_PASS':'되돌림 미도달 PASS'}
def won(value):
    return f'{int(value):,}원' if type(value) in (int,float) and value>0 else '미확인'
def values(r):
    b=r.get('band')
    expiry=r.get('expiry') if b and all(b) else None
    return (f'과거 범위 {won(b[0])}~{won(b[1])}' if b and all(b) else '확정 매수범위 없음',
            f"손절 {won(r['stop'])} · 위험 "+(f"{r['risk_pct']:.2f}%" if r['risk_pct'] is not None else '미확인'),
            f"R1 {won(r['r1'])} · R2 {won(r['r2'])}",
            '유효기간 '+(datetime.fromisoformat(expiry).strftime('%m/%d %H:%M KST 만료') if expiry else '부여하지 않음'))
def main(path,out):
    x=json.loads(path.read_bytes())
    assert x['schema']=='ULTIMATE_FROZEN_WORK_COMPARISON_V1' and x['asof']=='20261210'
    assert not x['trade_approved'] and not x['telegram_sends'] and not x['production_applied']
    out.mkdir(parents=True,exist_ok=True)
    rows=x['rows']; counts=x['classification']
    assert len({r['code'] for r in rows})==len(rows)
    hdr=[f"양 시장 {x['market']:,}종목 · 공식 원본 2026-12-10 · 연구용",
         f"NEXTGEN TOP5 {x['nextgen_top']}  |  ULTIMATE TOP A {x['top_a']} · TOP B {x['top_b']}",
         f"REVIEW {counts.get('REVIEW',0)} · WATCH {counts.get('WATCH',0)} · 중복 제외 {counts.get('DUPLICATE_EXCLUDED',0)}",
         '공식 거래 제한·권리변동 확인 전 실전 전환 보류']
    contents=[]
    for r in rows:
        desc=' · '.join(KOR.get(q,q) for q in r['reasons'])
        contents.append(f"<section><h2>{escape(r['name'])} {r['code']} · {BUCKET.get(r['bucket'],r['bucket'])}</h2><p>{STATE.get(r['technical'],r['technical'])}</p>"
                        +'<p>'+'<br>'.join(escape(q) for q in values(r))+'</p>'
                        +f'<p>사유: {escape(desc)}</p><small>과거 자료 · 체결 미확인 · 매수 미승인</small></section>')
    h='<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
    h+='<title>강현AI PRO 최종 연구판</title><style>body{margin:auto;max-width:42em;padding:15px;font:17px system-ui;background:#111b29;color:#eaf2fb}section{background:#202e44;border-radius:12px;padding:15px;margin:12px 0}h1{font-size:24px}h2{font-size:19px;margin:0}p{line-height:1.5}small{color:#94dccc}</style><h1>강현AI PRO ULTIMATE | 최종 연구판</h1>'
    (out/'ULTIMATE_최종_모바일.html').write_text(h+'<p>'+'<br>'.join(hdr)+'</p>'+''.join(contents),encoding='utf-8')
    for i in range(0,len(rows),5):
        page=rows[i:i+5]
        im=Image.new('RGB',(1080,340+len(page)*240),'#101a29'); d=ImageDraw.Draw(im)
        def t(y,text,size=27,bold=False,c='#eaf2fb',xx=42):
            f=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc',size,index=1)
            if d.textlength(text,font=f)>1080-xx-21:
                raise ValueError(text)
            d.text((xx,y),text,font=f,fill=c)
        pages=(len(rows)+4)//5
        t(23,f'강현AI PRO | 최종 연구판  {i//5+1}/{pages}',44,True)
        for j,v in enumerate(hdr): t(94+j*43,v,27,j==1,'#8fe4d0' if j==1 else '#b5cce2')
        for j,r in enumerate(page):
            y=276+j*240
            d.rounded_rectangle((25,y,1055,y+219),radius=17,fill='#1b2c43')
            t(y+12,f"{r['name']} {r['code']}  |  {BUCKET.get(r['bucket'],r['bucket'])} · {STATE.get(r['technical'],r['technical'])}",31,True)
            v=values(r)
            t(y+61,v[0]+' · '+v[1],27)
            t(y+103,v[2]+' · '+v[3],24)
            reasons=[KOR.get(a,a) for a in r['reasons']]
            t(y+150,'사유: '+(' · '.join(reasons[:2]) or '추가 확인 필요'),23,c='#b5cce2')
            if len(reasons)>2:t(y+182,'전체 사유는 모바일 HTML에서 확인',21,c='#b5cce2')
        t(295+len(page)*240,'과거 검증 자료 · 현재 매수계획이나 체결이 아닙니다.',25,c='#b5cce2')
        png=out/f'ULTIMATE_최종_모바일_{i//5+1:02d}.png'
        im.save(png,optimize=True)
        Image.open(png).verify()

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
