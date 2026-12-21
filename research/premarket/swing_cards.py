"""C3 classic single-stock preview. No credentials, external transport or approval changes."""
import hashlib,uuid,urllib.request
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache

INK=(42,43,44);SUB=(91,96,98);GOLD=(172,136,72)
GREEN=(41,119,86);BLUE=(54,124,175);RED=(184,75,72);PURPLE=(133,104,160)

@lru_cache(None)
def font(size,bold=False):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc',size,index=1)

def photo_request(p,chat,token):
    # Reused C3 image-only multipart builder. Caller controls transport.
    boundary='----C3'+uuid.uuid4().hex
    def part(name,value,filename=None,ctype='text/plain'):
      head='--'+boundary+'\r\nContent-Disposition: form-data; name="'+name+'"'
      if filename:head+='; filename="'+filename+'"'
      head+='\r\nContent-Type: '+ctype+'\r\n\r\n'
      return head.encode()+value+b'\r\n'
    # Image-only Telegram delivery: omit the caption multipart field entirely.
    body=part('chat_id',chat.encode())+part('photo',p.read_bytes(),p.name,'image/png')+('--'+boundary+'--\r\n').encode()
    request=urllib.request.Request('https://api.telegram.org/bot'+token+'/sendPhoto',
      data=body,method='POST',headers={'Content-Type':'multipart/form-data; boundary='+boundary})
    return request

from datetime import datetime
from itertools import groupby

def extend_weekly(records,fetch,deltas=()):
    import io,json,zipfile,re
    rows={x['code']:x for x in records if x['technical_rank']}
    if not rows:return
    dates=list(next(iter(rows.values()))['sessions'])
    if any(list(x['sessions'])!=dates or len(x['bars'])!=60 for x in rows.values()):
        raise ValueError('inconsistent sessions')
    series={c:dict(zip(dates,x['bars'])) for c,x in rows.items()}
    sources=[('20261124',14980471712,'33d731603d2f2f167003bbeed9ae9a625ab36d5c6b210f48bb1acdf9371dc77b'),
             ('20261218',17393842468,'c2d6265b408c0416ba09dfba033c39cfa80d8ee2b45f07b1bdcbd5fe74ee58bb')]
    sources.extend((v['asof'],v['market_artifact'],v['market_sha256']) for v in deltas if v['asof']<dates[-1])
    fields=('TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL','TDD_HGPRC','TDD_LWPRC','TDD_OPNPRC')
    chain=dates[:]
    while len({datetime.strptime(d,'%Y%m%d').isocalendar()[:2] for d in chain})<27:
        candidates=[v for v in sources if chain[0]<=v[0]<chain[-1]]
        if not candidates:
            if sources and min(s[0] for s in sources)<chain[0]:raise ValueError('weekly gap')
            break
        end,aid,digest=min(candidates)
        if type(aid)!=int or aid<=0:raise ValueError('archive ID')
        payload=fetch(aid)
        if hashlib.sha256(payload).hexdigest()!=digest:raise ValueError('weekly archive integrity')
        archive=zipfile.ZipFile(io.BytesIO(payload))
        if aid==14980471712:
            prefix='krx_source/'
            old=sorted(m[1] for name in archive.namelist() if (m:=re.fullmatch(r'krx_source/ksq_bydd_trd_(\d{8})\.json',name)))
            old=[s for s in old if json.loads(archive.read(f"{prefix}ksq_bydd_trd_{s}.json"))["OutBlock_1"]]
        else:
            prefix='krx_live_attempt/'
            old=json.loads(archive.read('krx_source_manifest.json'))['session_dates']
        if len(old)!=60 or old!=sorted(set(old)) or old[-1]!=end or old[0]>=chain[0] or [s for s in old if s>=chain[0]]!=[s for s in chain if s<=end]:
            raise ValueError('weekly overlap')
        for date in old:
            for market,key in [('KOSDAQ','ksq'),('KOSPI','stk')]:
                wanted={c for c,x in rows.items() if x['market']==market}
                if not wanted:continue
                raw=json.loads(archive.read(f'{prefix}{key}_bydd_trd_{date}.json'))['OutBlock_1']
                for v in raw:
                    c=v['ISU_CD']
                    if c not in wanted:continue
                    wanted.remove(c)
                    if v['BAS_DD']!=date:raise ValueError('weekly date')
                    bar=[int(v[k]) for k in fields]
                    if date in series[c] and list(series[c][date])!=bar:raise ValueError('weekly mismatch')
                    if min(bar)>0:series[c][date]=bar
                if any(date in series[c] for c in wanted):raise ValueError('weekly missing session')
        sources=[s for s in sources if s[0]<end]
        chain=old+[d for d in chain if d>end]
        archive.close()
    lengths=[]
    for c,x in rows.items():
        earlier=[]
        # A listing or suspension gap ends the available history for this symbol.
        for date in reversed(chain[:-60]):
            if date not in series[c]:break
            earlier.append((date,series[c][date]))
        x['earlier']=earlier[::-1]
        lengths.append(len(weekly([d for d,_ in x['earlier']]+dates,[v for _,v in x['earlier']]+list(x['bars']))[0]))
    print('Swing weekly range',min(lengths),max(lengths),'sessions',len(chain))

def weekly(dates,b):
    if len(b)<60 or len(dates)!=len(b) or dates!=sorted(set(dates)):raise ValueError('sessions')
    out=[]
    for _,week in groupby(zip(dates,b),lambda p:datetime.strptime(p[0],'%Y%m%d').isocalendar()[:2]):
        days,items=zip(*week)
        out.append((days[-1],(items[-1][0],sum(z[1] for z in items),sum(z[2] for z in items),max(z[3] for z in items),min(z[4] for z in items),items[0][5])))
    return list(zip(*out[1:][-26:])) # omit potentially truncated oldest week

def card(x,day,p):
    b=x['bars'];dates=x['sessions']
    if dates[-1]!=day:raise ValueError('date mismatch')
    older=x.get('earlier',[])
    wd,w=weekly([d for d,_ in older]+dates,[v for _,v in older]+b)
    im=Image.new('RGB',(1400,1990),'#faf9f5');d=ImageDraw.Draw(im)
    def t(a,y,s,n=32,c=INK,bold=False,anchor='lt'):
        d.text((a,y),s,font=font(n,bold),fill=c,anchor=anchor)
    def right(y,s,n=32,c=SUB,b=False,a=1344):t(a,y,s,n,c,b,'rt')
    d.rectangle((0,0,1400,99),fill=INK);d.rectangle((0,96,1400,100),fill=GOLD)
    t(48,30,'강현AI PRO   |   SWING',40,'white',True)
    right(32,day[:4]+'.'+day[4:6]+'.'+day[6:]+'  종가',32,'white')
    t(45,142,x['name'],62,INK,True);right(143,f"{x['close']:,}원",60,INK,True)
    t(49,229,f"{x['code']}   ·   {x['kind']}   ·   관찰 후보",32,SUB)
    right(227,f"기술 {x['technical_rank']}위    {x['total']:.2f}점",34,GREEN,True)
    def chart(data,ds,top,bot,week=False):
        d.rounded_rectangle((40,top,1360,bot),18,'white','#d8d8d3',2)
        t(68,top+30,('주봉   '+str(len(data))+'주'+(' · 진행 중' if datetime.strptime(day,'%Y%m%d').weekday()<4 else '')) if week else '일봉   60거래일',35,INK,True)
        if week:
            change=100*(data[-1][0]/data[-5][0]-1)
            right(top+34,f'4주 등락  {change:+.2f}%',32,RED if change>=0 else BLUE,True,1318)
        else:right(top+35,'거래량',30,SUB,False,1318)
        l,r=166,1119
        a,h=top+117,bot-(64 if week else 182)
        vs=[v['price'] for v in x['targets'] if v]
        lo=min([z[4] for z in data]+[x['stop']]);hi=max([z[3] for z in data]+vs)
        step=(r-l)/(len(data)-1)
        px=lambda i:round(l+i*step)
        py=lambda v:round(h-(v-lo)*(h-a)/(hi-lo))
        for j in range(3 if week else 5):
            v=round(lo+(hi-lo)*j/(2 if week else 4));y=py(v)
            d.line((l-15,y,r+15,y),'#e8e9e6',2)
            right(y-13,f'{v:,}',25,SUB,False,135)
        if not week:
            d.rectangle((l,py(x['high'])-2,r,py(x['low'])+2),fill='#e0f2e9')
            for v,col in [(x['stop'],RED),(x['low'],GREEN),(x['high'],GREEN)]+list(zip(vs,[GOLD,PURPLE])):
                for xx in range(l,r,22):d.line((xx,py(v),xx+12,py(v)),col,2)
        peak=max(z[1] for z in data)
        for i,(cl,vol,_,high,low,op) in enumerate(data):
            xx=px(i);color=RED if cl>=op else BLUE
            d.line((xx,py(high),xx,py(low)),color,3)
            u,v=sorted((py(cl),py(op)));bw=min(18,int(step*.25)) if week else 5
            d.rectangle((xx-bw,u,xx+bw,max(u+2,v)),color)
            if not week:d.rectangle((xx-5,bot-28-round(88*vol/peak),xx+5,bot-28),color)
        for j,(k,col) in enumerate([(5,'#32496e'),(10 if week else 20,'#bb8421')]+([] if week else [(60,PURPLE)])):
            points=[(px(i),py(sum(z[0] for z in data[i-k+1:i+1])/k)) for i in range(k-1,len(data))]
            if len(points)>1:d.line(points,col,4)
            xx,y=points[-1];d.ellipse((xx-6,y-6,xx+6,y+6),fill=col)
            t(460+180*j,top+35,str(k)+('주선' if week else '일선' if k<60 else '일 값'),29,col,True)
        y=py(data[-1][0]);d.rounded_rectangle((1150,y-26,1335,y+26),6,INK)
        t(1242,y-14,f"{data[-1][0]:,}",29,'white',True,'mt')
        for j in range(6):
            i=round(j*(len(data)-1)/5);s=ds[i]
            t(px(i),h+21,s[4:6]+'/'+s[6:],24,SUB,False,'mt')
    chart(b,dates,310,1030)
    chart(w,wd,1054,1460,True)
    t(48,1504,'매매 참고 가격',37,INK,True)
    right(1506,'구간 상단 기준',29)
    boxes=[('매수 관찰 범위',f"{x['low']:,} ~ {x['high']:,}",'미도달 PASS',GREEN),('구조손절',f"{x['stop']:,}",f"위험 {x['risk_pct']:.2f}%",RED)]
    for i,v in enumerate(x['targets']):
        boxes.append((str(i+1)+'차 저항'+(' (참고)' if i==0 and 'NO_CONFIRMED_R1' in x['native_notes'] else ''),f"{v['price']:,}" if v else '미확인',f"+{v['upside_pct']:.2f}%  ·  {v['reward_risk']:.2f}배" if v else '',[GOLD,PURPLE][i]))
    for i,(label,val,note,col) in enumerate(boxes):
        u=42+332*i
        d.rounded_rectangle((u,1572,u+318,1762),12,'white','#dbdcd7',2)
        d.line((u+9,1578,u+309,1578),col,6)
        for y,s,n,c,bold in [(1606,label,29,SUB,False),(1655,val,35,col,True),(1712,note,27,SUB,False)]:
            t(u+159,y,s,n,c,bold,'mt')
    t(48,1805,('상승 초기 후보' if x['direction']=='UP_CANDIDATE' else '상승 추세')+('  ·  가격 압축' if x['compressed'] else '')+f"  ·  거래대금 {x['trade_value_change']:+.1f}%",34,INK,True)
    right(1807,('회복 대기' if 'RECOVERY_PENDING' in x['native_notes'] else '패턴 미확정')+'  ·  기업 증빙 미확인',29,RED)
    d.line((48,1874,1350,1874),'#dad7cf',2)
    t(48,1911,'관찰 기한   '+x['evidence']['expiry'][5:16].replace('T',' ').replace('-','/'),31,SUB)
    right(1911,'매수 승인 전   ·   추격 및 분할매수 금지',31,INK,True)
    im.save(p)

def preview(records,stats,day,root):
    rows=sorted((x for x in records if x['technical_rank']),key=lambda x:x['technical_rank'])
    if len(rows)!=stats['technical_top'] or len(rows)>5:raise ValueError('rank mismatch')
    hashes=[]
    for i,x in enumerate(rows,1):
        if i!=x['technical_rank'] or x['technical_blocks'] or x['risk_pct']>5:raise ValueError('ineligible')
        p=Path(root)/f"SWING_{day}_{i}_{x['code']}.png"
        card(x,day,p)
        with Image.open(p) as img:img.verify()
        req=photo_request(p,'preview','unused')
        data=p.read_bytes()
        if req.data.count(data)!=1 or b'name="photo"' not in req.data or b'name="caption"' in req.data:raise ValueError('multipart')
        hashes.append(hashlib.sha256(data).digest())
    print('Swing PNG',len(rows),'formal',stats['top'],'sent 0',hashlib.sha256(b''.join(hashes)).hexdigest())
