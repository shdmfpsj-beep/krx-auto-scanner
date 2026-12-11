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
MESSAGE='WORK: deliver verified 20261210 research result once'
ASOF='20261210'
ART=16520113897
SOURCE_RUN=48780668868
SOURCE_SHA='00a2ff9b0ae8696a4915872b53e71a62cff03b26'
PIN='ba44bcf00e21292762ea7a7e6c1d1c8e3c331e69b0cf835dfb835636327e39bb'
MARKER='research/premarket/delivery_test_receipts/20261210-final-research-album-v1.json'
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
EXPECTED=[('439260','대한조선','REVIEW'),('005300','롯데칠성','WATCH'),('473980','노머스','WATCH')]
def extract(blob):
    with ZipFile(io.BytesIO(blob)) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError('DUPLICATE_ARCHIVE_MEMBER')
        def member(suffix):
            found=[n for n in names if n==suffix or n.endswith('/'+suffix)]
            if len(found)!=1:raise ValueError('ARCHIVE_MEMBER_MISSING_OR_AMBIGUOUS')
            return found[0]
        summary=json.loads(z.read(member('replay_summary.json')))
        a=summary['analysis'];d=a['decision']
        if (summary['asof']!=ASOF or summary['status']!='OFFLINE_LATEST_FULL_REPLAY_COMPLETE'
            or summary['trade_approved'] is not False or summary['production_applied'] is not False
            or summary['telegram_sends']!=0 or summary['raw_slots_reused']!=120
            or summary['krx_http_requests']!=0 or summary['dart_http_requests']!=0
            or a['operational_status']!='HOLD_FINANCIAL_UNVERIFIED' or d['final_top5']!=0
            or a['png_verified']!=19 or a['trade_approved'] is not False):
            raise ValueError('NOT_CLOSED_RESEARCH_HOLD')
        mn=member('analysis/mobile_png/manifest.json');m=json.loads(z.read(mn))
        if m['asof']!=ASOF or m['trade_approved'] is not False or m['telegram_sends']!=0:
            raise ValueError('MANIFEST_AUTHORIZATION')
        if [(r['code'],r['name'],r['category']) for r in m['cards']]!=EXPECTED:raise ValueError('COHORT_MISMATCH')
        cards=[]
        for r in m['cards']:
            img=r['image']
            if r['trade_approved'] is not False or img!=r['code']+'_'+r['category']+'.png':raise ValueError('UNSAFE_IMAGE')
            b=z.read(mn.rsplit('/',1)[0]+'/'+img)
            if h(b)!=r['sha256']:raise ValueError('IMAGE_HASH_MISMATCH')
            with Image.open(io.BytesIO(b)) as im:
                if im.format!='PNG' or im.size!=(1080,1580):raise ValueError('BAD_PNG')
                im.verify()
            cards.append((r,b))
        return cards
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
    status,res=gh('contents/'+MARKER,'PUT',dict(message='Reserve final research album once (not operating ledger)',
        content=base64.b64encode(json.dumps(marker).encode()).decode(),branch=BRANCH))
    if status!=201 or not res.get('content',{}).get('sha'):raise ValueError('DELIVERY_RESERVATION_NOT_CREATED')
    sha=res['content']['sha']
    boundary='----WorkAlbum'+uuid.uuid4().hex
    def part(name,data,filename=None,ctype='text/plain'):
        head='--'+boundary+'\r\nContent-Disposition: form-data; name="'+name+'"'
        if filename:head+='; filename="'+filename+'"'
        return (head+'\r\nContent-Type: '+ctype+'\r\n\r\n').encode()+data+b'\r\n'
    captions=[
        '강현AI PRO | 12월 10일 과거 검증 결과\n전체시장 2,770종목 · TOP5 0 · 재무 확인 보류(HOLD, 정상 CASH 아님)\n대한조선 REVIEW / 롯데칠성·노머스 WATCH\n계획 만료 · 현재 매매 신호 아님. 실전 매수 금지.',
        '롯데칠성 WATCH | 12/10 과거 관찰 자료 · 계획 만료 · 현재 매매 신호 아님',
        '노머스 WATCH | 12/10 과거 관찰 자료 · 계획 만료 · 현재 매매 신호 아님']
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
        if status!=200 or result.get('ok') is not True or len(infos)!=3 or any(not x.get('message_id') or not x.get('photo') for x in infos):
            raise ValueError('TELEGRAM_RESULT_NOT_CONFIRMED')
        ids=[x['message_id'] for x in infos]
        groups={x.get('media_group_id') for x in infos}
        if len(set(ids))!=3 or len(groups)!=1 or None in groups:raise ValueError('ALBUM_NOT_CONFIRMED')
    except urllib.error.HTTPError as e:
        marker.update(state='TELEGRAM_REJECTED_NO_RETRY',http_status=e.code);write('proof.json',marker)
        raise ValueError('TELEGRAM_HTTP_'+str(e.code)) from None
    except Exception:
        marker.update(state='TELEGRAM_UNCERTAIN_NO_RETRY');write('proof.json',marker)
        raise ValueError('TELEGRAM_SEND_OUTCOME_UNCERTAIN_NO_RETRY') from None
    marker.update(state='TELEGRAM_ACCEPTED',http_status=200,telegram_message_ids=ids,
        telegram_media_group_id=next(iter(groups)),confirmed_photo_count=3)
    write('proof.json',marker)
    try:
        gh('contents/'+MARKER,'PUT',dict(message='Confirm final research album (not operating ledger)',
            content=base64.b64encode(json.dumps(marker).encode()).decode(),branch=BRANCH,sha=sha))
        marker['test_receipt_finalized']=True
    except Exception:marker['test_receipt_finalized']=False
    write('proof.json',marker)
    print(json.dumps(marker,ensure_ascii=False))
if __name__=='__main__':main()
