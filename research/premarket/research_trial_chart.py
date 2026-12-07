"""Offline chart of a dated, unapproved research plan; caller verifies archive provenance."""
from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont

_MEMBER = re.compile(r"krx_source/(stk|ksq)_bydd_trd_(\d{8})\.json")
_FIELDS = ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')
_CODE = re.compile(r'[0-9A-Z]{6}')


def _rows(z, asof, code, name):
    datetime.strptime(asof, '%Y%m%d')
    if not _CODE.fullmatch(code) or not isinstance(name,str) or not name:
        raise ValueError('INVALID_RESEARCH_CHART_ID')
    days = {}
    for key in z.namelist():
        match = _MEMBER.fullmatch(key)
        if not match or match[2] > asof:
            continue
        m,d = match.groups()
        if m in days.setdefault(d, {}):
            raise ValueError('DUPLICATE_SOURCE_MEMBER')
        days[d][m] = key
    dates = sorted(days)[-60:]
    if len(dates) < 60 or dates[-1] != asof or any(set(days[d]) != {'stk','ksq'} for d in dates):
        raise ValueError('RESEARCH_CHART_NEEDS_60_PAIRED_SESSIONS')
    rows=[]
    for date in dates:
        hits=[]
        for market, key in days[date].items():
            if z.getinfo(key).file_size > 12_000_000:
                raise ValueError('RESEARCH_CHART_SOURCE_TOO_LARGE')
            hits.extend((market,r) for r in json.loads(z.read(key))['OutBlock_1'] if r.get('ISU_CD')==code)
        if (len(hits) != 1 or hits[0][1]['BAS_DD'] != date
                or (date==asof and hits[0][1]['ISU_NM'] != name)):
            raise ValueError('RESEARCH_CHART_BAR_IDENTITY_MISMATCH')
        m,r=hits[0]
        o,h,l,c,q,v=(int(str(r[k]).replace(',','')) for k in _FIELDS)
        if not 0<l<=min(o,c)<=max(o,c)<=h or q<1 or v<1:
            raise ValueError('INVALID_RESEARCH_CHART_BAR')
        rows.append((date,m,o,h,l,c,q,v))
    if len({r[1] for r in rows})!=1:
        raise ValueError('RESEARCH_CHART_MARKET_CHANGED')
    return rows


def _levels(plan, code):
    if (plan.get('code')!=code or plan.get('trade_approved') is not False
            or plan.get('finance')!='PENDING_INDEPENDENT_ISSUER_REVIEW'):
        raise ValueError('RESEARCH_CHART_IS_ONLY_FOR_UNAPPROVED_PLAN')
    lo,hi,stop,r1=(plan.get(k) for k in ('entry_low','entry_high','structural_stop_close_rule','first_resistance'))
    r2=plan.get('second_resistance')
    if (any(type(x) is not int for x in (lo,hi,stop,r1)) or not 0<stop<lo<=hi<r1
            or 100*(hi-stop)>5*hi or (r2 is not None and (type(r2) is not int or r2<=r1))):
        raise ValueError('INVALID_RESEARCH_ENTRY_LEVELS')
    return lo,hi,stop,r1,r2


def chart_png(z, asof, code, name, plan):
    """Render native source rows through asof, never converting eligibility or claiming a fill."""
    lo,hi,stop,r1,r2=_levels(plan,code)
    rows=_rows(z,asof,code,name)
    closes=[r[5] for r in rows]
    shown=rows[-44:]
    im=Image.new('RGB',(1080,1420),'#f6f8fb')
    dr=ImageDraw.Draw(im)
    font_path=Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    ko=font_path.is_file()
    def font(n):
        return ImageFont.truetype(str(font_path) if ko else 'DejaVuSans.ttf',n)
    def label(x,y,txt,size=27,color='#152540',anchor=None):
        dr.text((x,y),txt,font=font(size),fill=color,anchor=anchor)
    def fmt(price):
        return f'{price:,}'
    risk=100*(hi-stop)/hi
    label(44,30,'RESEARCH ONLY / NOT APPROVED',39,'#932824')
    label(44,92,f'{name+"  " if ko else ""}{code}  |  {asof[:4]}-{asof[4:6]}-{asof[6:]}',37)
    label(45,150,f'Entry {fmt(lo)} - {fmt(hi)} KRW  |  Structural stop {fmt(stop)}  |  {risk:.2f}%',26)
    label(45,187,f'R1 {fmt(r1)}  |  R2 {fmt(r2) if r2 is not None else "not available"}',27)
    label(45,226,'Historical research range; not an order, fill, or live TOP5 selection.',22,'#506179')
    x0,x1,y0,y1=62,908,310,935
    n=len(shown)
    step=(x1-x0)/n
    def x(i):
        return x0+step*(i+.5)
    tops=[max(r[3] for r in shown),r1]+([r2] if r2 is not None else [])
    floor=min(min(r[4] for r in shown),stop)
    ceil=max(tops)
    pad=max(1,(ceil-floor)*.08)
    floor,ceil=floor-pad,ceil+pad
    def y(n):
        return y1-(n-floor)/(ceil-floor)*(y1-y0)
    dr.rectangle((x0,y0,x1,y1),fill='white')
    for k in range(5):
        tick=y0+(y1-y0)*k/4
        dr.line((x0,tick,x1,tick),fill='#dbe2ed')
        label(922,int(tick)-13,fmt(round(ceil-(ceil-floor)*k/4)),21,'#506179')
    dr.rectangle((x0,y(hi),x1,y(lo)),fill='#e5f2df')
    for price,color in [(stop,'#a93235'),(r1,'#337756')]+([(r2,'#337756')] if r2 is not None else []):
        for i in range(x0,x1,15):
            dr.line((i,y(price),min(i+8,x1),y(price)),fill=color,width=2)
    for i, (_,_,o,h,l,c,_,_) in enumerate(shown):
        px=x(i)
        color='#aa3834' if c>=o else '#2158a5'
        dr.line((px,y(h),px,y(l)),fill=color,width=2)
        dr.rectangle((px-4,min(y(o),y(c)),px+4,max(min(y(o),y(c))+2,max(y(o),y(c)))),fill=color)
    for ma,color,bx in [(5,'#86530c',62),(20,'#7341a0',200),(60,'#206780',355)]:
        seq=[(x(i),y(sum(closes[j-ma+1:j+1])/ma)) for i,j in enumerate(range(60-n,60)) if j+1>=ma]
        if len(seq)==1:
            a,b=seq[0]; dr.ellipse((a-5,b-5,a+5,b+5),fill=color)
        elif seq:
            dr.line(seq,fill=color,width=3)
        label(bx,269,f'MA{ma}'+(' (1 point)' if ma==60 else ''),24,color)
    for k,col,base,height,tag in [(6,'#658ab1',1113,106,'Volume (shares)'),(7,'#659275',1287,106,'Traded value (KRW)')]:
        peak=max(r[k] for r in shown)
        label(62,base-height-44,f'{tag}  |  latest {fmt(shown[-1][k])}',23)
        dr.rectangle((x0,base-height,x1,base),fill='#edf1f7')
        for i,row in enumerate(shown):
            px=x(i)
            dr.rectangle((px-4,base-height*row[k]/peak,px+4,base),fill=col)
    for i in (0,n//3,2*n//3,n-1):
        s=shown[i][0]
        label(int(x(i))-14,1302,f'{s[4:6]}/{s[6:8]}',19,'#506179')
    label(62,1350,'Archived KRX daily series; data after the chart date are excluded.',21,'#506179')
    buf=BytesIO()
    im.save(buf,format='PNG',optimize=True)
    return buf.getvalue()
