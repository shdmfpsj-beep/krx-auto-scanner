"""One explicitly requested delivery of the closed 20261210 research result."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from zipfile import ZipFile
from PIL import Image

REPO='shdmfpsj-beep/krx-auto-scanner'
BRANCH='work/telegram-test-20261211'
MESSAGE='WORK: deliver frozen ULTIMATE 20261210 historical result once'
ASOF='20261210'
ART=16598050030
SOURCE_RUN=48929667104
SOURCE_SHA='1c4193aaf206cbe1208beb4fdaaf788893dd2f36'
PIN='8593f024a4593b5c4456d62188de20bacaf7cbc84129c2df3cd92a45464f35ff'
MARKER='research/premarket/delivery_test_receipts/20261210-ultimate-frozen-caf01d3a6496.json'
OUT=Path('evidence/telegram_final_research')
LIMIT=25_000_000
def h(b):return hashlib.sha256(b).hexdigest()
def write(name,value):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def gh(path,method='GET',body=None):
    req=urllib.request.Request('https://api.github.com/repos/'+REPO+'/'+path,
        data=json.dumps(body).encode() if body is not None else None,method=method,
        headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json',
        'X-GitHub-Api-Version':'2022-11-28','Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=25) as r:return r.status,json.load(r)
    except urllib.error.HTTPError as e:raise ValueError('GITHUB_HTTP_'+str(e.code)) from None
def archive():
    _,a=gh('actions/artifacts/'+str(ART));w=a.get('workflow_run',{})
    if (a.get('digest')!='sha256:'+PIN or a.get('expired') is not False or w.get('id')!=SOURCE_RUN
            or w.get('head_sha')!=SOURCE_SHA or w.get('head_branch')!='work/krx-incremental-stability-20261211'):
        raise ValueError('ARCHIVE_IDENTITY_MISMATCH')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    req=urllib.request.Request('https://api.github.com/repos/'+REPO+'/actions/artifacts/'+str(ART)+'/zip',
        headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=30) as r:b=r.read(LIMIT+1)
    except urllib.error.HTTPError as e:
        if e.code!=302:raise ValueError('ARCHIVE_HTTP_'+str(e.code)) from None
        url=e.headers.get('Location','');host=urllib.parse.urlparse(url).hostname or ''
        if not url.startswith('https://') or not host.endswith(('.blob.core.windows.net','.actions.githubusercontent.com','.githubusercontent.com','.amazonaws.com')):
            raise ValueError('ARCHIVE_REDIRECT_INVALID') from None
        with urllib.request.urlopen(url,timeout=45) as r:b=r.read(LIMIT+1)
    if len(b)>LIMIT or h(b)!=PIN:raise ValueError('ARCHIVE_HASH_MISMATCH')
    return b
def extract(blob):
    if h(blob)!=PIN:raise ValueError('PIN')
    with ZipFile(io.BytesIO(blob)) as z:
        report=z.read('integration/ultimate_final.json')
        if h(report)!='caf01d3a6496067c9a7bb857f6fce72ed94abed47c146b0a6269db08caf93438':raise ValueError('REPORT')
        d=json.loads(report)
        m=json.loads(z.read('integration/cards/manifest.json'))
        if (m['asof']!=ASOF or d['asof']!=ASOF or m['decision']!='HOLD' or m['delivery_authorized'] is not False
            or d['trade_approved'] is not False or d['top_a'] or d['top_b'] or m['selected'] or m['telegram_sends'] or
            d['classification']!={'WATCH':1,'REVIEW':17,'DUPLICATE_EXCLUDED':2}):raise ValueError('SCOPE')
        parts=[]
        for i in range(1,5):
            b=z.read('integration/mobile/ULTIMATE_최종_모바일_%02d.png'%i)
            parts.append((dict(image='summary_%02d.png'%i,sha256=h(b)),b))
        if [r['code'] for r in m['cards']]!=['439260','005300','473980']:raise ValueError('CODES')
        for r in m['cards']:
            b=z.read('integration/cards/'+r['image'])
            if h(b)!=r['sha256'] or r['trade_approved'] is not False or r['category']!='REVIEW':raise ValueError('CARD')
            parts.append((r,b))
        for _,b in parts:
            with Image.open(io.BytesIO(b)) as im:
                if im.format!='PNG' or im.width!=1080:raise ValueError('IMAGE')
                im.verify()
        return parts
def guard():
    if (os.environ.get('GITHUB_REPOSITORY')!=REPO or os.environ.get('GITHUB_REF')!='refs/heads/'+BRANCH
        or os.environ.get('GITHUB_EVENT_NAME')!='push' or os.environ.get('GITHUB_RUN_ATTEMPT')!='1'
        or json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text()).get('head_commit',{}).get('message')!=MESSAGE):
        raise ValueError('NOT_EXPLICIT_APPROVED_DELIVERY')
def main():
    guard()
    token=os.environ.get('TELEGRAM_BOT_TOKEN','');chat=os.environ.get('TELEGRAM_CHAT_ID','')
    if not token or not chat:raise ValueError('TELEGRAM_CREDENTIALS_MISSING')
    cards=extract(archive())
    marker=dict(schema='WORK_ONE_TIME_RESEARCH_ALBUM_V1',asof=ASOF,run_id=os.environ['GITHUB_RUN_ID'],
                state='RESERVED_BEFORE_SEND',trade_approved=False,operating_ledger_changed=False,
                source_artifact=ART,source_sha256=PIN,images=[r for r,_ in cards],top5=0)
    write('proof.json',marker)
    status,res=gh('contents/'+MARKER,'PUT',dict(message='Reserve historical ULTIMATE report once (not operating ledger)',
        content=base64.b64encode(json.dumps(marker).encode()).decode(),branch=BRANCH))
    if status!=201 or not res.get('content',{}).get('sha'):raise ValueError('DELIVERY_RESERVATION_NOT_CREATED')
    sha=res['content']['sha']
    boundary='----WorkAlbum'+uuid.uuid4().hex
    def part(name,data,filename=None,ctype='text/plain'):
        head='--'+boundary+'\r\nContent-Disposition: form-data; name="'+name+'"'
        if filename:head+='; filename="'+filename+'"'
        return (head+'\r\nContent-Type: '+ctype+'\r\n\r\n').encode()+data+b'\r\n'
    captions=['강현AI PRO ULTIMATE | 2026.12.10 최종 검증 결과 · 계획 만료 · 현재 매매 신호 아님\\n전체 2,770종목 · TOP A/B 0 · REVIEW 17 · WATCH 1 · 중복 제외 2\\n필수 위험 확인 보류(HOLD) · 요약 4장 및 과거 차트 3장 · 매수 금지'.replace('\\n','\n')]
    captions+=['12/10 과거 검증 요약 %d/4 · 매매계획 만료'%i for i in range(2,5)]
    captions+=[r['name']+' REVIEW · 12/10 과거 검증 차트 · 만료 · 매수 금지' for r,_ in cards[4:]]
    media=[dict(type='photo',media='attach://image'+str(i),caption=captions[i]) for i in range(len(cards))]
    body=part('chat_id',chat.encode())+part('media',json.dumps(media,ensure_ascii=False).encode())
    for i,(r,b) in enumerate(cards):body+=part('image'+str(i),b,r['image'],'image/png')
    body+=('--'+boundary+'--\r\n').encode()
    req=urllib.request.Request('https://api.telegram.org/bot'+token+'/sendMediaGroup',data=body,
        headers={'Content-Type':'multipart/form-data; boundary='+boundary},method='POST')
    marker.update(state='SEND_ATTEMPTED_NO_RETRY',telegram_requests=1);write('proof.json',marker)
    try:
        with urllib.request.urlopen(req,timeout=45) as r:
            status=r.status;result=json.load(r)
        infos=result.get('result',[])
        if status!=200 or result.get('ok') is not True or len(infos)!=len(cards) or any(not x.get('message_id') or not x.get('photo') for x in infos):
            raise ValueError('TELEGRAM_RESULT_NOT_CONFIRMED')
        ids=[x['message_id'] for x in infos]
        groups={x.get('media_group_id') for x in infos}
        if len(set(ids))!=len(cards) or len(groups)!=1 or None in groups:raise ValueError('ALBUM_NOT_CONFIRMED')
    except urllib.error.HTTPError as e:
        marker.update(state='TELEGRAM_REJECTED_NO_RETRY',http_status=e.code);write('proof.json',marker)
        raise ValueError('TELEGRAM_HTTP_'+str(e.code)) from None
    except Exception:
        marker.update(state='TELEGRAM_UNCERTAIN_NO_RETRY');write('proof.json',marker)
        raise ValueError('TELEGRAM_SEND_OUTCOME_UNCERTAIN_NO_RETRY') from None
    marker.update(state='TELEGRAM_ACCEPTED',http_status=200,telegram_message_ids=ids,
        telegram_media_group_id=next(iter(groups)),confirmed_photo_count=len(cards))
    write('proof.json',marker)
    try:
        gh('contents/'+MARKER,'PUT',dict(message='Confirm historical ULTIMATE report (not operating ledger)',
            content=base64.b64encode(json.dumps(marker).encode()).decode(),branch=BRANCH,sha=sha))
        marker['test_receipt_finalized']=True
    except Exception:marker['test_receipt_finalized']=False
    write('proof.json',marker)
    print(json.dumps(marker,ensure_ascii=False))
if __name__=='__main__':main()
