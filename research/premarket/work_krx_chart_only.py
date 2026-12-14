'''Chart-only transport candidate. No external calls, reservations or sends.'''
import io,json,re,math
from hashlib import sha256
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from PIL import Image,ImageDraw,PngImagePlugin
from work_krx_mobile_png import font,validate_bars,kr,number,INK,BG,MUTED,BUY,STOP,R1,R2,UP,DOWN
from work_krx_preview_gate import preview
W,H=1080,1450

def render(asof,status,p,now):
    if now.tzinfo is None:raise ValueError('TIMEZONE_REQUIRED')
    expired=now>=datetime.fromisoformat(p['entry_valid_until'])
    im=Image.new('RGB',(W,H),BG);dr=ImageDraw.Draw(im)
    def t(x,y,s,size=30,color=INK,bold=False,anchor=None):
        dr.text((x,y),str(s),font=font(size,bold),fill=color,anchor=anchor)
    def box(x,y,w,h,fill='#FFFFFF',outline=None):
        dr.rounded_rectangle((x,y,x+w,y+h),radius=16,fill=fill,outline=outline,width=2)
    def line(x1,y1,x2,y2,color,width=2):dr.line((x1,y1,x2,y2),fill=color,width=width)
    validate_bars(p['bars'],asof)
    if p['bars'][-1]['close']!=p['close'] or not re.fullmatch('[0-9A-Z]{6}',p['code']):raise ValueError("IDENTITY")
    if status not in ('TOP_A','TOP_B','REVIEW','WATCH'):raise ValueError('STATUS')
    expiry=datetime.fromisoformat(p['entry_valid_until']).astimezone(ZoneInfo("Asia/Seoul"))
    label=status.replace('_',' ')+'   ·   '+expiry.strftime('%m.%d %H:%M')+(' 만료' if expired else '까지')
    day=datetime.strptime(asof,'%Y%m%d').strftime('%Y.%m.%d')
    dr.rectangle((0,0,W,173),fill='#16344B')
    size=49
    while size>22 and dr.textlength(p['name'],font=font(size,True))>640:size-=1
    if dr.textlength(p['name'],font=font(size,True))>640:raise ValueError('NAME')
    t(42,20,p['name'],size,'white',True)
    t(42,101,p['code']+'   /   '+day+' 종가',28,'#D3E4F3')
    t(1035,24,kr(p['close']),44,'white',True,'ra')
    t(1035,100,label,27,'#FFD599',True,'ra')
    box(25,196,1030,833)
    t(61,216,'일봉 60일',29,INK,True)
    for i,(n,col) in enumerate([(5,'#345C95'),(20,'#BD8C27'),(60,'#7752A0')]):
        t(274+i*249,217,f"MA{n}  {sum(b['close'] for b in p['bars'][-n:])/n:,.0f}",26,col,True)
    # Price panel: original 60 bars; no interpolated MA60 history.
    bars=p['bars']; closes=[b['close'] for b in bars]; values=[b[k] for b in bars for k in ('high','low')]
    values += [p[k] for k in ('entry_low','entry_high','stop_ref','r1_ref','r2_ref') if number(p.get(k))]
    lo,hi=min(values),max(values);pad=max((hi-lo)*.065,1);lo-=pad;hi+=pad
    x0,x1,y0,y1=65,874,294,794
    def x(i):return x0+8+i*(x1-x0-16)/59
    def y(v):return y1-(v-lo)/(hi-lo)*(y1-y0)
    for j in range(5):
        v=lo+(hi-lo)*j/4;yy=y(v);line(x0,yy,x1,yy,'#E0E6EC');t(1020,yy,f'{v:,.0f}',24,MUTED,anchor='rm')
    planned=number(p.get('entry_high')) and number(p.get('entry_low'))
    if planned:dr.rectangle((x0,y(p['entry_high']),x1,y(p['entry_low'])),fill='#DDF2E9')
    for k,c in [('stop_ref',STOP),('r1_ref',R1),('r2_ref',R2)]:
        if number(p.get(k)):line(x0,y(p[k]),x1,y(p[k]),c,2)
    for i,b in enumerate(bars):
        c=UP if b['close']>=b['open'] else DOWN;xx=x(i)
        line(xx,y(b['high']),xx,y(b['low']),c,2)
        a,bottom=sorted([y(b['close']),y(b['open'])]);dr.rectangle((xx-4,a,xx+4,max(a+2,bottom)),fill=c)
    for n,c in [(5,'#345C95'),(20,'#BD8C27')]:
        pts=[(x(i),y(sum(closes[i-n+1:i+1])/n)) for i in range(n-1,60)]
        if len(pts)>1:dr.line(pts,fill=c,width=3)
    ma60=sum(closes)/60;xx=x(59);yy=y(ma60);dr.ellipse((xx-5,yy-5,xx+5,yy+5),fill='#7752A0')
    t(62,813,'거래량  '+format(bars[-1]['volume'],',')+'주',23,MUTED)
    mv=max(b['volume'] for b in bars) or 1
    for i,b in enumerate(bars):
        hh=97*b['volume']/mv;xx=x(i);c=UP if b['close']>=b['open'] else DOWN;dr.rectangle((xx-4,952-hh,xx+4,952),fill=c)
    for i in (0,15,30,45,59):
        dt=bars[i]['date'];t(x(i),971,dt[4:6]+'/'+dt[6:],23,MUTED,anchor='mt')
    w=p.get('weekly_context',{})
    q=p.get('research_score',{})
    trend={'FALLING':'하락','RISING':'상승','MIXED':'혼조'}.get(w.get('short_weekly_trend'),'자료 부족')
    score='종합점수 미확정'
    if q.get('full_score') is not None:score=f"종합 {q['full_score']:.2f} / 100점"
    elif q.get('observed_weight'):score=f"참고 점수 {q['observed_points']:.2f} / {q['observed_weight']}점"
    def rr(ref):
        if not planned or not number(ref) or not number(p.get('stop_ref')):return ''
        hi=p['entry_high'];risk=hi-p['stop_ref']
        return f"   ·   손익비 {(ref-hi)/risk:.2f}배" if risk>0 and ref>hi else ''
    if planned:
        dist=(p['close']/p['entry_high']-1)*100
        details=[('매수구간',f"{p['entry_low']:,} ~ {p['entry_high']:,}원",BUY),
                 ('구조손절 · 상단 기준 위험',kr(p['stop_ref'])+f"   /   {p['risk_pct']:.2f}%",STOP),
                 ('1차 저항  R1'+rr(p['r1_ref']),kr(p['r1_ref']),R1),
                 ('2차 저항  R2'+rr(p.get('r2_ref')),kr(p.get('r2_ref')) if p.get('r2_ref') else '—',R2)]
        note=f"구간 상단 대비 {dist:+.2f}%"
    else:
        if status.startswith('TOP'):raise ValueError('NO_PLAN')
        details=[('매수구간','미확정',MUTED),('구조손절 · 계획 위험','—',MUTED),
                 ('1차 저항  R1','—',MUTED),('2차 저항  R2','—',MUTED)]
        note='매수 구조 확인 대기'
    for i,(label,val,col) in enumerate(details):
        x0=25+(i%2)*524;y0=1047+(i//2)*121
        box(x0,y0,506,106)
        t(x0+22,y0+9,label,25,MUTED)
        t(x0+22,y0+42,val,36,col,True)
    reason={'REVIEW':'핵심 위험 확인 대기','TOP_A':'매수구간 내','TOP_B':'구간 도달 시 검토','WATCH':'지지 구간 관찰'}[status]
    t(45,1300,'주봉 '+trend+'    ·    '+score,30,INK,True)
    from work_krx_kind import resistance
    space=resistance(p.get('entry_quality') or {},p.get('r1_ref'),p.get('r2_ref'),p.get('entry_high'))
    if space:
        t(45,1350,note+'   ·   '+reason,26,MUTED,True)
        t(45,1392,f"상단 → 첫 저항  {space['basis']}  {space['nearest']:,}원   +{space['upside_pct']:.2f}%",27,INK,True)
    else:
        t(45,1365,note+'    ·    '+reason,28,MUTED,True)
    return im

def encode(day,status,p,clock):
    stream=io.BytesIO()
    info=PngImagePlugin.PngInfo()
    info.add_text('chart',json.dumps([day,p['code'],status,p['entry_valid_until']]))
    render(day,status,p,clock).save(stream,format='PNG',pnginfo=info)
    return stream.getvalue()

def checked_bytes(folder,day,status,p,clock):
    # Compare against independently re-rendered bytes, never trust a supplied manifest hash alone.
    name=p['code']+'_ULTIMATE_'+status+'.png'
    if not re.fullmatch(r'[0-9A-Z]{6}_ULTIMATE_(TOP_A|TOP_B|WATCH|REVIEW)\.png',name):raise ValueError('PATH')
    path=Path(folder)/name
    if path.is_symlink() or not path.is_file():raise ValueError('PATH')
    blob=path.read_bytes()
    if sha256(blob).digest()!=sha256(encode(day,status,p,clock)).digest():raise ValueError('CHART_HASH')
    return blob

def photo_parts(folder,native_folder,report,ultimate,env,clock,ledger,pins,verified_bars):
    # Return immutable sendPhoto parts only. The caller owns the existing reservation lock.
    if ultimate.get('decision')!='TOP' or ultimate.get('trade_approved') is not True:
        raise ValueError('NOT_APPROVED')
    native=preview(native_folder,report,ultimate,env,clock,ledger,pins)['preflight']
    day=report['asof']
    names={u['code']+'_ULTIMATE_'+u['class']+'.png' for u in ultimate['top']}
    if {p.name for p in Path(folder).iterdir()}!=names:raise ValueError('MIXED_FOLDER')
    parts=[]
    for n,u in zip(native,ultimate['top'],strict=True):
        code=n['code']
        bars=verified_bars[code]
        if any(b.get('code')!=code or b.get('name')!=u['name'] for b in bars):raise ValueError('BAR_IDENTITY')
        plan=dict(u,close=u['asof_close'],bars=bars)
        hi,stop=plan['entry_high'],plan['stop_ref']
        if (hi-stop)*100>5*hi or not math.isclose(plan['risk_pct'],100*(hi-stop)/hi,abs_tol=.005):
            raise ValueError('RISK_LIMIT')
        blob=checked_bytes(folder,day,u['class'],plan,clock)
        parts.append(('photo',code+'_ULTIMATE_'+u['class']+'.png',blob,'image/png'))
    return tuple(parts)
