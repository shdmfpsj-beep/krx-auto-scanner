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

def card(x,day,p):
    im=Image.new('RGB',(1400,1860),(250,249,245));draw=ImageDraw.Draw(im)
    draw.rectangle((0,0,1400,98),fill=INK);draw.rectangle((0,94,1400,100),fill=GOLD)
    def t(a,b,s,n=34,c=INK,bold=False,right=False):
        draw.text((a,b),s,font=font(n,bold),fill=c,anchor='rt' if right else 'lt')
    t(50,28,'강현AI PRO    /    ULTIMATE SWING',42,(243,230,205),True)
    t(1350,33,day[:4]+'.'+day[4:6]+'.'+day[6:]+'  종가 기준',32,'white',False,True)
    t(50,139,f"#{x['technical_rank']}   {x['name']}",65,INK,True)
    t(1350,140,f"{x['close']:,}원",60,INK,True,True)
    t(52,231,f"{x['code']}   ·   {x['market']}   /   {x['sector']}   /   {x['kind']}",34,SUB)
    t(1350,229,f"기술 점수  {x['total']:.2f} / 100",35,GREEN,True,True)
    draw.rectangle((48,296,1352,370),fill=(240,235,221))
    t(73,315,'기술 관찰용 시안   ·   정식 매수 신호 아님',36,RED,True)
    t(1330,318,'참고 기한   '+x['evidence']['expiry'][:16].replace('T',' ')+' KST',29,INK,False,True)
    b=x['bars'];assert len(b)==60
    targets=[v['price'] for v in x['targets'] if v]
    lo=min(x['stop'],min(z[4] for z in b));hi=max(targets+[z[3] for z in b])
    def py(v):return round(931-449*(v-lo)/(hi-lo))
    left,right=52,1166
    def px(i):return left+10+round(i*(right-left-20)/59)
    t(52,403,'일봉   /   60거래일',32,INK,True)
    draw.rectangle((left,py(x['high'])-2,right,py(x['low'])+2),fill='#cce8d9')
    for i in range(5):
        v=round(lo+(hi-lo)*i/4);y=py(v)
        draw.line((left,y,right,y),fill='#deddd8',width=2)
        t(1345,y-14,f'{v:,}',28,SUB,False,True)
    for v,col in [(x['stop'],RED),(x['low'],GREEN),(x['high'],GREEN)]+[(v,BLUE) for v in targets]:
        for xx in range(left,right,20):draw.line((xx,py(v),xx+12,py(v)),fill=col,width=3)
    peak=max(z[1] for z in b)
    for i,(close,vol,_,high,low,op) in enumerate(b):
        xx=px(i);color=RED if close>=op else BLUE
        draw.line((xx,py(high),xx,py(low)),fill=color,width=3)
        a,d=sorted((py(close),py(op)))
        draw.rectangle((xx-5,a,xx+5,max(a+2,d)),fill=color)
        h=round(110*vol/peak)
        draw.rectangle((xx-5,1084-h,xx+5,1084),fill=color)
    t(1345,1010,'거래량',30,SUB,False,True)
    for j,(k,col) in enumerate([(5,'#cf8216'),(20,'#117e86'),(60,PURPLE)]):
        pts=[(px(i),py(sum(z[0] for z in b[i-k+1:i+1])/k)) for i in range(k-1,len(b))]
        if len(pts)>1:draw.line(pts,fill=col,width=4)
        xx,y=pts[-1];draw.ellipse((xx-7,y-7,xx+7,y+7),fill=col)
        t(548+275*j,402,f"MA{k}  {sum(z[0] for z in b[-k:])/k:,.0f}",29,col,True)
    t(50,1103,'60거래일 전부터 최근 순   ·   MA60은 마지막 값만 표시',26,SUB)
    draw.rounded_rectangle((46,1160,1354,1488),radius=20,fill='white')
    t(74,1193,f"매수 참고   {x['low']:,} ~ {x['high']:,}원",41,GREEN,True)
    t(1325,1193,f"구조손절   {x['stop']:,}원   (−{x['risk_pct']:.2f}%)",39,RED,True,True)
    for i,v in enumerate(x['targets']):
        y=1280+70*i
        t(74,y,f'{i+1}차 저항     '+(f"{v['price']:,}원" if v else '미확인'),38,BLUE,True)
        if v:t(1325,y,f"상승 여력   +{v['upside_pct']:.2f}%      손익비   {v['reward_risk']:.2f}배",36,INK,True,True)
    t(74,1431,'구간 상단 기준   /   저항선은 참고 목표이며 수익을 보장하지 않습니다.',28,SUB)
    t(52,1528,('상승 초기 후보' if x['direction']=='UP_CANDIDATE' else '상승 추세')+('   ·   가격 압축' if x['compressed'] else '')+f"   ·   거래대금 변화 {x['trade_value_change']:+.1f}%",36,INK,True)
    notes=x['native_notes']
    t(52,1597,('회복 확인 대기' if 'RECOVERY_PENDING' in notes else '신규 패턴 확정 전')+('   /   1차 저항 미확정 · 참고값' if 'NO_CONFIRMED_R1' in notes else '')+'   /   기업 증빙 미확인',32,RED,True)
    t(52,1660,'차트  /  거래량·대금  /  상대강도  /  섹터  /  손익비       '+'   ·   '.join(f'{n:.1f}' for n in x['parts']),29,SUB)
    draw.rectangle((0,1740,1400,1860),fill=INK)
    t(52,1780,'구간 미도달 PASS    /    추격·분할매수 금지    /    최종 판단은 사용자',35,'white',True)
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
