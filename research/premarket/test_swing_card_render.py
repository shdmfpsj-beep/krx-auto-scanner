import sys,tempfile,datetime
from pathlib import Path
sys.path.insert(0,'research/premarket')
from swing_cards import card
from PIL import Image
day='20261222'
dates=[]
d=datetime.date(2026,12,22)
while len(dates)<60:
    if d.weekday()<5:dates.append(d.strftime('%Y%m%d'))
    d-=datetime.timedelta(days=1)
dates.reverse()
bars=[[140000+i*130,50000+i*100,7400000000,141000+i*130,139000+i*130,139800+i*130] for i in range(60)]
x=dict(name='테스트 종목',code='000000',close=bars[-1][0],bars=bars,sessions=dates,high=148500,low=145700,stop=142300,risk_pct=4.18,targets=[dict(price=159800,upside_pct=7.61,reward_risk=1.82),None],native_notes=[],why=[],excluded=False,state='ENTRY_READY',selected=False,kind='상승 추세 눌림목',technical_rank=1,total=71.78,parts=[30,15,12,5,9.78])
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'test.png'
    card(x,day,p)
    with Image.open(p) as im:
        assert im.size==(1400,2040)
        im.verify()
    import shutil
    shutil.copyfile(p,'SWING_SYNTHETIC_PREVIEW.png')
print('Synthetic renderer smoke test passed')
