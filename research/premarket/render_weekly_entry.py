"""Phone-width chart from exact archived candles, never a sendable artifact."""
from collections import defaultdict
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BG='#101b28'; FG='#ecf3f9'; SUB='#b4c7d8'; BLUE='#66c4ff'; AMBER='#ffc481'; TEAL='#89d9bd'
F='/usr/share/fonts/opentype/noto/NotoSansCJK-{}.ttc'
def font(n,b=False):
    return ImageFont.truetype(F.format('Bold' if b else 'Regular'),n,index=1)

def won(x):
    return f'{int(x):,}' if x is not None else '미확인'

def plot(draw, area, seq, levels=None):
    x,y,w,h=area
    valid=[q for q in seq if q]
    if not valid:return
    levels=levels or {}
    lo=min([q[2] for q in valid]+list(levels.values()))
    hi=max([q[1] for q in valid]+list(levels.values()))
    pad=max((hi-lo)*.08,1)
    lo-=pad; hi+=pad
    def py(k):return y+h*(hi-k)/(hi-lo)
    draw.rounded_rectangle((x,y,x+w,y+h),radius=14,fill='#18283a')
    for j in range(1,4):
        yy=y+h*j/4
        draw.line((x+10,yy,x+w-10,yy),fill='#2d4053')
    step=w/(len(seq)+1)
    for i,q in enumerate(seq,1):
        if not q:continue
        op,high,low,cl=q; col='#f38d8d' if cl>=op else '#7fc5f9'
        px=x+step*i
        draw.line((px,py(high),px,py(low)),fill=col,width=2)
        ya,yb=sorted([py(op),py(cl)])
        draw.rectangle((px-step*.25,ya,px+step*.25,max(ya+2,yb)),fill=col)
    for label,v in levels.items():
        yy=py(v); col=AMBER if label=='손절' else TEAL
        draw.line((x+7,yy,x+w-9,yy),fill=col,width=2)
        draw.text((x+w-11,yy-5),f'{label} {won(v)}',font=font(21),fill=col,anchor='rb',stroke_width=2,stroke_fill=BG)

def market_week_series(days,bars,code,asof):
    groups=defaultdict(list)
    end=datetime.strptime(asof,'%Y%m%d').date()
    for s in days:
        day=datetime.strptime(s,'%Y%m%d').date()
        monday=day-timedelta(days=day.weekday())
        if monday+timedelta(days=4)>end:continue
        groups[monday].append(bars.get((s,code)))
    output=[]
    for dl in list(groups.values())[-14:]:
        if not dl or not all(dl):continue
        output.append((dl[0].o,max(b.h for b in dl),min(b.l for b in dl),dl[-1].c))
    return output

def letter(r):
    w=r['weekly_context']; t=r.get('turnover_context') or {}
    if not t:return '최근 5일 거래대금 미확인'
    return f"최근 5일 평균 거래대금 {t['mean_last5_krw']/1e8:,.1f}억 · 직전 20일 대비 {t['change_pct']:+.1f}%"

def render(r,bars,days,out):
    images=[]
    cards=[]
    rows=r['rows']
    for row in rows:
        code=row['code']; label=escape(row['name'])
        q=row['entry_quality']; w=row['weekly_context']
        c=row['close']; b=row.get('band')
        extra=''
        if isinstance(b,(list,tuple)) and len(b)==2 and all(type(v) in (int,float) and v>0 for v in b):
            hi=b[1]; delta=hi-row['stop']; r1=row['r1']; r2=row['r2']
            stats=[f"과거 범위 {won(b[0])}~{won(hi)}원 · 구조손절 {won(row['stop'])}원",
                   f"구간 상단 손절 위험 {100*delta/hi:.2f}% · 12/11 15:30 만료",
                   f"R1 {won(r1)}원 · 여력 {(r1-hi)/hi*100:.2f}% · 손익비 {(r1-hi)/delta:.2f}배" if r1 and r1>hi else "R1 미확인",
                   f"R2 {won(r2)}원 · 여력 {(r2-hi)/hi*100:.2f}% · 손익비 {(r2-hi)/delta:.2f}배" if r2 and r2>hi else "R2 미확인"]
            im=Image.new('RGB',(1080,1250),BG); d=ImageDraw.Draw(im)
            def t(y,s,n=30,paint=FG):d.text((44,y),s,font=font(n,n>=37),fill=paint)
            t(33,f"{row['name']} {code} | {row['bucket'].replace('DUPLICATE_EXCLUDED','중복 제외')}",49)
            t(108,'12월 10일 기준 연구 검증 · 매수계획 만료 · 체결 미확인',31,AMBER)
            t(173,'일봉 · 최근 30거래일',36)
            seq=[]
            for day in days[-30:]:
                bar=bars.get((day,code))
                seq.append((bar.o,bar.h,bar.l,bar.c) if bar else None)
            levels={'손절':row['stop'],'상단':hi}
            if r1:levels['R1']=r1
            plot(d,(44,232,992,300),seq,levels)
            latest=w.get('last_completed_week')
            suffix=f' · {latest[4:6]}/{latest[6:]}까지' if latest else ''
            trend={'FALLING':'하락','RISING':'상승','MIXED':'혼재','UNKNOWN':'미확인'}.get(w.get('short_weekly_trend'),'미확인')
            t(570,f'완결 주봉{suffix} · 단기 {trend}',36)
            plot(d,(44,630,992,260),market_week_series(days,bars,code,r['asof']))
            t(910,letter(row),26,BLUE)
            ma10,slope=w.get('ma10_week'),w.get('ma10_2w_change_pct')
            ma=(f'10주선 {won(ma10)}원 · 2주 전 대비 {slope:+.2f}%' if ma10 is not None and slope is not None else '10주선 방향 미확인')
            t(950,ma+' · 장기 '+{'FALLING':'하락','RISING':'상승','MIXED':'혼재','UNKNOWN':'미확인'}.get(w.get('long_weekly_trend'),'미확인'),25,SUB)
            for j,line in enumerate(stats):t(999+j*50,line,29 if j<2 else 28)
            dest=out/f'{code}_일봉주봉_연구.png'
            im.save(dest,optimize=True)
            images.append(dest)
            extra=' <br>'.join(escape(v) for v in stats)+f'<br><img alt="{label} 과거 일봉 및 주봉" src="{dest.name}">'
        weekly={'FALLING':'하락','RISING':'상승','MIXED':'혼재','UNKNOWN':'미확인'}.get(w.get('short_weekly_trend'),'미확인') + ' · 장기 '+{'FALLING':'하락','RISING':'상승','MIXED':'혼재','UNKNOWN':'미확인'}.get(w.get('long_weekly_trend'),'미확인')
        cards.append(f'<section><h2>{label} {code} · {escape(row["bucket"])}</h2><p>주봉 상태: {escape(str(weekly))}<br>{escape(letter(row))}<br>업종 내 상대강도·거래대금 점유율: 근거 미확인</p><p>{extra or "확정 매수구간 없음"}</p></section>')
    (out/'주봉·매수품질_모바일.html').write_text('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><style>body{margin:1em auto;padding:0 1em;max-width:40rem;background:#101b28;color:#ecf3f9;font:17px system-ui}section{background:#18283a;padding:1em;margin:1em 0;border-radius:10px}img{width:100%}</style><h1>강현AI PRO | 주봉·매수 품질</h1><p>12월 10일 양 시장 동일 원본 · 무발송 연구 · 매수계획 만료</p>'+''.join(cards),encoding='utf-8')
    return images
