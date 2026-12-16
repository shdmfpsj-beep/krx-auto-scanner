import json,zipfile,html,base64,re,io
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
d=json.loads(Path('comparison.json').read_text())
g=json.loads(Path('growth_overlay.json').read_text())
assert d['asof']==g['asof']=='20261215' and not d['trade_approved']
growth={x['code']:x for x in g['rows']}
timing=json.loads(Path('dots_growth_timing_audit_20261215.json').read_text())
assert timing['asof']==d['asof'] and timing['source_sha256']==d['source_sha256'] and not timing['trade_approved']
by_timing={x['code']:x for x in timing['rows']}
assert len(by_timing)==len(timing['rows']) and set(by_timing)=={x['code'] for x in d['outside_pool']}
labels={'structure':'차트 구조','growth':'성장성','sector':'주도 섹터','turnover':'거래대금','relative_strength':'상대강도'}
states={'NO_STRUCTURE':'매수구조 미형성','INVALID_PLAN':'유효 매수구조 없음','STALE_ABOVE_BAND':'기존 매수범위 초과'}
out=Path('final_charts');out.mkdir(exist_ok=True)
parts=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{font:16px system-ui;max-width:720px;margin:auto;padding:12px}img{width:100%}article{border-bottom:1px solid #aaa;padding:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>ULTIMATE 2026-12-15</h1><p>연구용 / TOP 0 / 12월 16일 15:30 만료 / 실전 매수 금지</p>']
with zipfile.ZipFile('run.zip') as z:
    paths={re.search(r'_(\w{6})_all_candidate\.png$',n).group(1):n for n in z.namelist() if re.search(r'_(\w{6})_all_candidate\.png$',n)}
    for x in d['rows']:
        c=x['code'];assert not x['trade_approved']
        im=Image.open(io.BytesIO(z.read(paths[c]))).convert('RGB')
        font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',max(16,im.width//45))
        lines=['ULTIMATE | 연구용 / 매수 승인 없음',f"부분 점수 {x['points']} / 확인 배점 {x['weight']} (100점 환산 아님)",' / '.join(labels.get(k,k)+': '+('미확인' if v is None else str(round(v,2))) for k,v in x['new_components'].items()),'분류: '+x['status'],'12월 16일 15:30 만료 | 추격 금지 | 미도달 PASS','정규장 인증 및 최종 위험 심사 미완료']
        ref=x.get('research_reference_band')
        if ref:lines.append(f"과거 관심구간 {ref['low']}~{ref['high']} / 손절 {ref['stop']} / R1 {ref['r1']} / R2 {ref.get('r2')}")
        else:lines.append('유효 매수구간 없음')
        # Wrap panel to actual image width; preserve all original pixels.
        wrapped=[]
        for line in lines:
            s=''
            for ch in line:
                if font.getlength(s+ch)>im.width-32:wrapped.append(s);s=''
                s+=ch
            wrapped.append(s)
        step=font.size+12
        canvas=Image.new('RGB',(im.width,im.height+step*len(wrapped)+32),'white');canvas.paste(im,(0,0))
        draw=ImageDraw.Draw(canvas)
        for i,line in enumerate(wrapped):draw.text((16,im.height+16+i*step),line,font=font,fill='black')
        p=out/(c+'.png');canvas.save(p)
        parts.append('<article><h2>'+html.escape(x['name'])+'</h2><img src="data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()+'"></article>')
for x in d['outside_pool']:
    c=x['code'];q=growth[c];t=by_timing[c];assert not x['approved'] and x['entry'] is None and t['entry'] is None and not t['trade_approved']
    x['timing_audit']=t
    parts.append('<article><h2>'+html.escape(q['name'])+' — 독립 WATCH</h2><p>성장성 '+str(q['score'])+' / 25 · '+states[t['state']]+' · 매수구간 없음</p><p>20일 상대강도 '+str(round(t['rs_market_20d_pp'],2))+'%p / 거래대금 변화 '+str(round(t['turnover_5d_vs_prior_pct'],2))+'%</p><pre>'+html.escape(json.dumps(q,ensure_ascii=False,indent=2))+'</pre></article>')
Path('comparison.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
Path('mobile.html').write_text(''.join(parts),encoding='utf-8')
print('PNG',len(list(out.glob('*.png'))),'independent',len(d['outside_pool']))
