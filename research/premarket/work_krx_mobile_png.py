"""Mobile chart preview: verified research only. No selection changes or delivery."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json, re
from PIL import Image, ImageDraw, ImageFont
from work_krx_result_card import indexed, number, read

W,H=1080,1580
BG='#F1F5F9'; INK='#142D43'; MUTED='#53677A'; BUY='#087F69'; STOP='#B33047'; R1='#A36E19'; R2='#7752A0'
UP='#D64A50'; DOWN='#2868A7'
PATTERNS={'BREAKOUT_RETEST_LOCAL_DEFENCE':'돌파 후 지지 재확인','CONFIRMED_LOCAL_SUPPORT_TEST_RECOVERY':'지지 확인 후 회복','COMPRESSION_BOX_DEFENCE':'압축 박스권 지지'}
REASONS={'interest_bearing_debt_excluding_leases':'리스 제외 차입금 근거 미확인','interest_expense':'이자비용 근거 미확인','RECENT_LIQUIDITY_MITIGANTS_REVIEW':'유동성 보완 근거 확인 필요','OUTSIDE_EXISTING_2PCT_NEAR_ENTRY_GATE':'기존 2% 근접 기준 초과'}

def font(size,bold=False):
    candidates=[('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc',1),
                ('/usr/share/fonts/truetype/nanum/NanumGothic'+('Bold' if bold else '')+'.ttf',0)]
    for path,i in candidates:
        if Path(path).exists():return ImageFont.truetype(path,size,index=i)
    raise ValueError('KOREAN_FONT_REQUIRED')

def kr(v):return f'{v:,.0f}원' if number(v) else '미확정'
def validate_bars(bars,asof):
    if len(bars)!=60 or bars[-1]['date']!=asof or [b['date'] for b in bars]!=sorted({b['date'] for b in bars}):
        raise ValueError('INVALID_BAR_WINDOW')
    for b in bars:
        o,h,l,c,v=(b[k] for k in ('open','high','low','close','volume'))
        if not all(number(x) for x in (o,h,l,c,v)) or not 0<l<=min(o,c)<=max(o,c)<=h or v<0:raise ValueError('INVALID_BAR_VALUE')

def growth(row,asof):
    basis=row.get('decision_basis') or {}
    receipt=str(row.get('annual_receipt_no','')); filed=str(row.get('filing_date','')).replace('-','')
    digest=basis.get('annual_sha256','')
    if basis.get('source_validated') is not True or not re.fullmatch(r'[0-9]{14}',receipt) or receipt[:8]!=filed or filed>asof or not re.fullmatch(r'[a-f0-9]{64}',digest):return None
    if not any(x.get('sha256')==digest and x.get('expected_receipt')==receipt and x.get('returned_receipts')==[receipt] for x in row.get('source_observations',[])):return None
    a=row.get('annual_trend') or {}; rev,prev,op,pop=(a.get(k) for k in ('revenue','previous_revenue','operating_profit','previous_operating_profit'))
    if not all(number(x) for x in (rev,prev,op,pop)) or min(rev,prev,pop)<=0:return None
    return (100*(rev/prev-1),100*(op/pop-1),100*op/rev)

def plans(root):
    proof,sel,decision,pool=[read(root/(n+'.json')) for n in ('proof','selection','candidate_decisions','pool')]
    manifest=read(root/'all_candidate_report'/'manifest.json');asof=proof['asof']
    if any(x['asof']!=asof for x in (sel,decision,pool,manifest)) or any(x.get('trade_approved') is not False for x in (proof,sel,decision,manifest)) or proof['telegram_sends']!=0 or proof['production_applied'] is not False:
        raise ValueError('PREVIEW_SCOPE_MISMATCH')
    if proof['operational_status']!=sel['operational_status'] or decision['operational_status']!=sel['operational_status']:raise ValueError('STATUS_MISMATCH')
    ps,ms,ds=map(indexed,(pool['candidates'],manifest['candidates'],decision['candidates']))
    selected=set(indexed(sel['selected']))
    issuer=read(root/'issuer.json')
    if issuer['asof']!=asof or issuer.get('trade_approved') is not False:raise ValueError('ISSUER_SCOPE_MISMATCH')
    issuers={x['ticker']:x for x in issuer['researched']+issuer['excluded']}
    if selected!=set(manifest['selected_codes']) or not set(ds)<=set(ps)==set(ms) or len(ms)!=proof['png_verified']:raise ValueError('CHART_SCOPE_MISMATCH')
    keys=('entry_low','entry_high','stop_ref','risk_pct')
    out=[]
    for code,d in ds.items():
        p,m=ps[code],ms[code]
        if p.get('entry_status') not in ('ENTRY_READY','NEAR_ENTRY','WATCH') or p['entry_status']!=d['technical_status']:continue
        if d['financial_verdict']=='REJECTED_FINANCIAL_RISK':continue
        if not p.get('geometry_validated') or not m.get('geometry_validated'):continue
        lo,hi,stop,risk=(p.get(k) for k in keys)
        if not all(number(x) for x in (lo,hi,stop,risk)) or not 0<stop<lo<=hi or not 0<risk<=5 or abs(risk-(hi-stop)*100/hi)>.011:continue
        if any(p.get(k)!=d.get(k) or p.get(k)!=m.get(k) for k in keys) or any(p.get(k)!=m.get(k) for k in ('r1_ref','r2_ref','entry_valid_until')) or p['entry_valid_until']!=manifest['entry_valid_until']:raise ValueError('PLAN_EVIDENCE_MISMATCH')
        validate_bars(p['bars'],asof)
        if p['bars'][-1]['close']!=p['close'] or p['close']!=m['asof_close']:raise ValueError('CLOSE_MISMATCH')
        status='TOP 연구' if code in selected else 'WATCH' if p['entry_status']=='WATCH' else 'REVIEW'
        out.append((status,p,{**d,'annual_growth':growth(issuers.get(code,{}),asof)}))
    if not selected<= {p['code'] for _,p,_ in out}:raise ValueError('MISSING_SELECTED_PLAN')
    return asof,sorted(out,key=lambda x:({'TOP 연구':0,'REVIEW':1,'WATCH':2}[x[0]],x[1]['code']))

def render(asof,status,p,d,now,*,ultimate=False):
    if now.tzinfo is None:raise ValueError('TIMEZONE_REQUIRED')
    expired=now>=datetime.fromisoformat(p['entry_valid_until'])
    im=Image.new('RGB',(W,H),BG);dr=ImageDraw.Draw(im)
    def t(x,y,s,size=30,color=INK,bold=False,anchor=None):
        dr.text((x,y),str(s),font=font(size,bold),fill=color,anchor=anchor)
    def box(x,y,w,h,fill='#FFFFFF',outline=None):
        dr.rounded_rectangle((x,y,x+w,y+h),radius=16,fill=fill,outline=outline,width=2)
    def line(x1,y1,x2,y2,color,width=2):dr.line((x1,y1,x2,y2),fill=color,width=width)
    def wrap(x,y,s,size=24,color=MUTED,max_w=970):
        f=font(size); chunk=''
        for word in s.split():
            word2=(chunk+' '+word).strip()
            if dr.textlength(word2,font=f)>max_w and chunk:
                t(x,y,chunk,size,color); y+=size+9; chunk=word
            else:chunk=word2
        if chunk:t(x,y,chunk,size,color);y+=size+9
        return y
    dr.rectangle((0,0,W,174),fill='#173850')
    t(40,25,'강현AI PRO  |  ULTIMATE 연구검증' if ultimate else '강현AI PRO  |  NEXTGEN 연구검증',27,'#D9E8F3',True)
    title=p['name']+'  '+p['code']
    size=43
    while dr.textlength(title,font=font(size,True))>690 and size>26:size-=1
    t(40,70,title,size,'white',True)
    t(1038,38,status,31,'#FFE1A3',True,'ra')
    t(1038,110,kr(p['close']),37,'white',True,'ra')
    t(40,183,asof[:4]+'.'+asof[4:6]+'.'+asof[6:]+' 종가 기준  ·  '+('계획 만료 / 매수 금지' if expired else '연구 전용 / 거래 승인 없음'),26,STOP,True)
    for i,(label,val,sub,col) in enumerate([
        ('연구 매수구간',f"{p['entry_low']:,}~{p['entry_high']:,}원",'미도달 PASS',BUY),
        ('구조손절 (종가)',kr(p['stop_ref']),f"상단 계획 위험 {p['risk_pct']:.2f}%",STOP),
        ('1차 저항 R1',kr(p['r1_ref']),'수익 보장 아님',R1),
        ('2차 저항 R2',kr(p['r2_ref']),'미확정 시 임의 산출 금지',R2)]):
        x=40+(i%2)*507;y=235+(i//2)*120;box(x,y,493,108)
        t(x+18,y+10,label,23,MUTED);t(x+18,y+38,val,31,col,True);t(x+18,y+78,sub,19,MUTED)
    box(40,480,1000,595)
    t(64,495,'60거래일 일봉 · 거래량',29,INK,True)
    # Price panel: original 60 bars; no interpolated MA60 history.
    bars=p['bars']; closes=[b['close'] for b in bars]; values=[b[k] for b in bars for k in ('high','low')]
    values += [p[k] for k in ('entry_low','entry_high','stop_ref','r1_ref','r2_ref') if number(p.get(k))]
    lo,hi=min(values),max(values);pad=max((hi-lo)*.065,1);lo-=pad;hi+=pad
    x0,x1,y0,y1=65,874,570,902
    def x(i):return x0+8+i*(x1-x0-16)/59
    def y(v):return y1-(v-lo)/(hi-lo)*(y1-y0)
    for j in range(5):
        v=lo+(hi-lo)*j/4;yy=y(v);line(x0,yy,x1,yy,'#E0E6EC');t(1020,yy,f'{v:,.0f}',21,MUTED,anchor='rm')
    dr.rectangle((x0,y(p['entry_high']),x1,y(p['entry_low'])),fill='#DDF2E9')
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
    t(64,535,'MA5',22,'#345C95',True);t(147,535,'MA20',22,'#BD8C27',True);t(249,535,'MA60 마지막 값',22,'#7752A0',True)
    t(490,535,'매수구간',22,BUY,True);t(620,535,'손절',22,STOP,True);t(696,535,'R1',22,R1,True);t(758,535,'R2',22,R2,True)
    mv=max(b['volume'] for b in bars) or 1
    for i,b in enumerate(bars):
        hh=76*b['volume']/mv;xx=x(i);c=UP if b['close']>=b['open'] else DOWN;dr.rectangle((xx-4,1001-hh,xx+4,1001),fill=c)
    for i in (0,15,30,45,59):
        dt=bars[i]['date'];t(x(i),1011,dt[4:6]+'/'+dt[6:],20,MUTED,anchor='mt')
    t(64,1040,f"MA5 {sum(closes[-5:])/5:,.0f}   MA20 {sum(closes[-20:])/20:,.0f}   MA60 {ma60:,.0f}",21,MUTED)
    box(40,1090,1000,410)
    t(64,1104,'선정·보류 이유',28,INK,True)
    dist=(p['close']/p['entry_high']-1)*100
    t(64,1146,f"{PATTERNS.get(p.get('hypothesis'),'기술 구조 관찰')}  |  상단 대비 {dist:+.2f}%",25,INK)
    t(64,1184,'독립 관찰 후보 · 핵심 위험 및 중복 확인 전 · 점수 미확정' if ultimate else f"기술점수 {p['score']:.2f}  ·  기회점수 {p['opportunity_score']:.2f}  ·  최종 승인 아님",24,MUTED)
    g=d.get('annual_growth')
    t(64,1220, f'연간 매출 {g[0]:+.2f}%  ·  영업익 {g[1]:+.2f}%  ·  이익률 {g[2]:.2f}%' if g else '연간 성장 지표: 검증 근거 부족',24,MUTED)
    reasons=d.get('reasons',[]); reason='기준일 거래 제한 및 권리변동 확인 필요' if ultimate else ' / '.join(REASONS.get(r,'추가 근거 확인 필요') for r in reasons[:4]) or '별도 승인 필요'
    if len(reasons)>4:reason+=f' / 외 {len(reasons)-4}건 (상세 자료)'
    yy=wrap(64,1262,'보류: '+reason,24,STOP,946)
    t(64,max(yy+4,1390),'매수 조건 재확인 전 관찰 · 추격매수 금지',25,INK,True)
    t(64,1442,'유효기간 '+p['entry_valid_until'][0:10]+' 15:30 KST' if p['entry_valid_until'][11:19]=='15:30:00' else '유효기간 '+p['entry_valid_until'],23,MUTED)
    t(40,1524,'무발송 검증 전용  |  현재 매매신호 아님  |  원본 가격 기반',23,STOP,True)
    return im

def build(root,out,now=None):
    root,out=Path(root),Path(out);now=now or datetime.now(timezone.utc);asof,rows=plans(root)
    out.mkdir(parents=True,exist_ok=False);records=[]
    for status,p,d in rows:
        file=out/(p['code']+'_'+status.split()[0]+'.png')
        render(asof,status,p,d,now).save(file,optimize=True)
        with Image.open(file) as im:im.verify()
        records.append(dict(code=p['code'],name=p['name'],category=status,image=file.name,sha256=sha256(file.read_bytes()).hexdigest(),trade_approved=False))
    (out/'manifest.json').write_text(json.dumps(dict(asof=asof,trade_approved=False,telegram_sends=0,cards=records),ensure_ascii=False,indent=2))
    return records
