"""Offline decision brief. Never sends, ranks, adjusts weights or authorizes a trade."""
import base64,hashlib,html,io,json,sys,zipfile
from collections import Counter
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from labels import LABELS,SUPPORT
from prior_support import panel,zones,observe
from statistics import mean

HOME=Path(__file__).parent
def checked(path,pin):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=pin:raise ValueError(path)

def pct(x):return '미확인' if x is None else f'{x:+.2f}%'
def money(x):return '미확인' if x is None else f'{x:,}'
def header(r):
    g=r['g']
    if not g:return '매수구간 미확정 · 손절 및 목표 미확정'
    return f"{r['kind']} {money(g['low'])}~{money(g['high'])}원 · 손절 {money(g['stop'])}원"
def photo(r,binary):
    src=Image.open(io.BytesIO(binary)).convert('RGB')
    src.thumbnail((1080,1080))
    pic=Image.new('RGB',(1080,1620),'white')
    p=ImageDraw.Draw(pic)
    p.rectangle((0,0,1080,206),fill='#112d44')
    def line(y,s,size=34,col='#112d44'):
        face=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',size,index=1)
        while p.textlength(s,font=face)>1000 and size>18:
            size-=1
            face=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',size,index=1)
        p.text((38,y),s,font=face,fill=col)
    line(16,'강현AI PRO  /  V3.0     '+r['date']+'    무발송 미리보기',31,'#94eee0')
    line(70,f"{r['bucket']}   {r['name']}  {r['code']}     {money(r['close'])}원",46,'white')
    line(143,r['support']+'  ·  '+r['condition'],31,'#cfdfec')
    pic.paste(src,((1080-src.width)//2,211))
    line(1290,header(r),36)
    line(1350,r['targets'])
    line(1410,r['reason'],32)
    line(1470,r['score'],32)
    line(1535,'시한 '+r['expiry']+'  ·  미도달 PASS  ·  매수 미승인',31,'#a23725')
    return pic

def build(frozen):
    dest=Path('v3'); dest.mkdir(exist_ok=True)
    images=dest/'telegram_preview';images.mkdir(exist_ok=True)
    diagnostics={}
    if frozen:
        checked('evidence.zip','25858823d6ac4be18f0a1d2a388a5d22c480c8a0880a7080b7b19b81b3d4b5c4')
        checked('mobile.zip','6f7ad2fb5a6e4fd05ac03db2bcc64852f651aa0f0d0ed3597b01b83c693c026e')
        checked('dec17.zip','cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68')
        d=json.loads(zipfile.ZipFile('evidence.zip').read('actual_classification.json'))
        prior,pre=panel('dec17.zip')
        x=json.loads((HOME.parent/'dots_structure_diagnostics_20261218.json').read_bytes())
        assert x['asof']==d['asof'] and x['observation_only'] and not x['trade_approved'] and not x['delivery_authorized']
        diagnostics={r['code']:r for r in x['rows']}
        assert len(diagnostics)==len(d['candidate_disposition'])==351
        z=zipfile.ZipFile('mobile.zip')
    else:d=json.loads(Path('actual_classification.json').read_bytes())
    assert not d['trade_approved'] and not d['delivery_authorized'] and len(d['top'])<=5
    checked('raw.zip',d['source_sha256'])
    days,market=panel('raw.zip')
    assert days[-1]==d['asof']
    if frozen: assert days[:-1]==prior[1:]
    cards=[];preview=[];charts={}
    for x in d['candidate_disposition']:
        c=x['code'];b=market[c]['bars'];last=b[-1];close=x['close']
        assert close==last['close'] and x['panel_hash']==d['source_sha256'] and c not in charts
        bucket=x['bucket'];watch=bucket=='WATCH'
        if frozen:
            info=diagnostics[c]
            assert info['close']==close and info['bucket']==bucket
            if c in pre:
                assert pre[c]['bars'][1:]==b[:-1]
                support=observe(zones(pre[c]['bars']),b[-2]['close'],last)
            else:support={}
        else:support=x.get('prior_support_observation') or {}
        g=(x.get('source_growth') or {}).get('reference_geometry')
        if x.get('band'):g=dict(low=x['band'][0],high=x['band'][1],stop=x['stop'],r1=x['r1'],r2=x['r2'])
        def span(v):return 100*(max(y['high'] for y in v)/min(y['low'] for y in v)-1)
        def delta(k):return 100*(sum(y[k] for y in b[-5:])/sum(y[k] for y in b[-10:-5])-1)
        ma=100*(sum(y['close'] for y in b[-20:])/sum(y['close'] for y in b[-25:-5])-1)
        width=span(b[-5:]);prev=span(b[-10:-5]);vol=delta('volume');amt=delta('value')
        if frozen:
            for field,v in [('range5_pct',width),('prior_range5_pct',prev),('ma20_5session_change',ma),('volume5_change_pct',vol),('turnover5_change_pct',amt)]:
                assert abs(info[field]-v)<.0001
        risk=None;condition='구간 대기';targets='R1 · R2 미확인';inside=False
        if g:
            lo,hi,stop,r1,r2=[g.get(k) for k in ('low','high','stop','r1','r2')]
            assert 0<stop<lo<=hi<r1 and 20*(hi-stop)<=hi and (r2 is None or r2>r1)
            risk=100*(hi-stop)/hi
            inside=lo<=close<=hi
            condition='구간 안 마감' if inside else '구간 상회 · 추격 금지' if close>hi else '구간 하회'
            if last['low']<stop:condition+=' · 장중 손절선 하회'
            targets=f"상단 기준 위험 {risk:.2f}%  ·  R1 {money(r1)}  ·  R2 {money(r2)}"
        value20=mean(y['value'] for y in b[-20:])
        reasons=x['veto_reasons'] or x.get('native_reasons') or []
        reasons=[LABELS.get(k,'추가 근거 확인 필요') for k in reasons]
        if not x.get('band') and value20<1e9:reasons.insert(0,f'20일 평균 거래대금 {value20/1e8:.2f}억원 · 10억원 미만')
        reason=' · '.join(dict.fromkeys(reasons)) or ('정식 가격 구조 확인' if x.get('band') else '정식 진입 구조 미확정')
        comp=x['research_score']['components']
        score='  ·  '.join(f"{name} {comp[k]:.2f}/{limit}" if comp[k]!=None else name+' 미확인' for k,name,limit in [('growth','성장',25),('structure','차트',35),('sector','섹터',20)])
        tag=support.get('state')
        r=dict(code=c,name=x['name'],date=d['asof'],bucket=bucket,close=close,kind='정식 구간' if x.get('band') else '참고 구간',g=g,condition=condition,targets=targets,reason=reason,score=score,
          recovery=watch and tag=='RECOVERY',inside=watch and inside,compression=watch and width<prev and vol<0,expiry=d['expiry'][:16].replace('T',' ')+' KST',
          support=SUPPORT.get(tag,'전일 지지 근거 미확인'),observations=support,components=comp,
          trend=f'MA20 변화 {pct(ma)} · 5일 변동폭 {prev:.2f} → {width:.2f}% · 거래량 {pct(vol)} · 거래대금 {pct(amt)}')
        r['prices']=header(r)
        chart=z.read('charts/'+c+'.png') if frozen else Path('mobile/charts/'+c+'.png').read_bytes()
        cards.append(r);charts[c]=base64.b64encode(chart).decode()
        if bucket in ('TOP A','TOP B') or r['recovery'] or (watch and g):
            filename=c+'.png'
            photo(r,chart).save(images/filename)
            preview.append(dict(code=c,bucket=bucket,photo=filename,method='sendPhoto',send=False))
    report=dict(asof=d['asof'],decision=d['decision'],counts=dict(Counter(r['bucket'] for r in cards)),trade_approved=False,delivery_authorized=False,orders_enabled=False,previews=preview,rows=cards)
    (dest/'brief.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False))
    data=json.dumps(report,ensure_ascii=False).replace('<','\\u003c')
    page=(HOME/'brief_v3.html').read_text().replace('__REPORT__',data).replace('__CHARTS__',json.dumps(charts))
    (dest/'ULTIMATE_V3.html').write_text(page)
    print(report['counts'],len(preview),[sum(r[k] for r in cards) for k in ('recovery','inside','compression')])
if __name__=='__main__':build('--frozen' in sys.argv)
