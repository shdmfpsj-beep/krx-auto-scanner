"""Re-use the already verified WORK chart renderer; replace only comparative policy text."""
import argparse,json
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from PIL import Image,ImageDraw
from work_krx_mobile_png import render,plans,font,INK,MUTED,STOP

def build(root,comparison,out):
    data=json.loads(comparison.read_text());asof,rows=plans(root)
    if data['asof']!=asof or data['trade_approved'] is not False:raise ValueError('SCOPE_MISMATCH')
    by={r['code']:r for r in data['rows']}
    out.mkdir(parents=True,exist_ok=False);manifest=[]
    for _,p,d in rows:
        r=by[p['code']]
        if r['new_state']!='REVIEW' or any(r[k]!=p[v] for k,v in [('close','close'),('stop','stop_ref'),('risk','risk_pct')]) or r['entry']!=[p['entry_low'],p['entry_high']]:raise ValueError('PLAN_MISMATCH')
        now=datetime.fromisoformat(p['entry_valid_until'])
        im=render(asof,'REVIEW',p,d,now);dr=ImageDraw.Draw(im)
        def t(x,y,s,size=24,color=INK,bold=False):dr.text((x,y),str(s),font=font(size,bold),fill=color)
        dr.rectangle((40,20,875,65),fill='#173850')
        t(40,25,'강현AI PRO  |  ULTIMATE 최소위험 연구',27,'#D9E8F3',True)
        dr.rectangle((60,1180,1020,1384),fill='#FFFFFF')
        s=r['new_score'];t(64,1184,f"확인 점수 {s['observed_points']:.2f} / {s['observed_weight']}점  ·  총점 미확정",25,MUTED,True)
        g=r['growth_observations'].get('annual',{})
        a,b=g.get('sales_yoy_pct'),g.get('op_yoy_pct')
        t(64,1222,f"연간 매출 {a:+.2f}% · 영업이익 {b:+.2f}% (보조)" if a is not None and b is not None else '성장률 보조 자료 미확정',24,MUTED)
        t(64,1262,'필수 보류: 거래 제한 · 연간/최근 자본금 공식 근거 부족',24,STOP)
        if 'RECENT_LIQUIDITY_RISK_REVIEW' in r['new_core']['pending']:t(64,1300,'추가: 지급불능 위험 관련 근거 확인 필요',24,STOP)
        t(64,1340,'섹터 수혜·개별 분기 미확인 / 세부 차입금은 보조',24,MUTED)
        path=out/(p['code']+'_ULTIMATE_REVIEW.png');im.save(path,optimize=True)
        with Image.open(path) as check:check.verify()
        manifest.append(dict(code=p['code'],name=p['name'],image=path.name,sha256=sha256(path.read_bytes()).hexdigest(),trade_approved=False))
    (out/'manifest.json').write_text(json.dumps(dict(asof=asof,trade_approved=False,telegram_sends=0,cards=manifest),ensure_ascii=False,indent=2))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--root',type=Path,required=True);a.add_argument('--comparison',type=Path,required=True);a.add_argument('--out',type=Path,required=True);p=a.parse_args();build(p.root,p.comparison,p.out)
