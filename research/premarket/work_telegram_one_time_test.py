"""One owner-approved transport test; never submit a trading signal."""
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
from PIL import Image, ImageDraw, ImageFont

REPO='shdmfpsj-beep/krx-auto-scanner'
BRANCH='work/telegram-test-20261211'
MESSAGE='WORK: approved single Telegram transport test 20261211'
ASOF='20261210'
ART=16504306583
SOURCE_RUN=48752903124
SOURCE_SHA='2c297c3eb3868cc47edbb7f8f9417e4230e9f454'
PIN='a7d52b7653a9f137dbe17549ed4b3302e151d49569311aa9f8fd6a0dbb3c004a'
MARKER='research/premarket/delivery_test_receipts/20261211.json'
OUT=Path('evidence/telegram_test')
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
    with ZipFile(io.BytesIO(blob)) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError('DUPLICATE_ARCHIVE_MEMBER')
        def member(suffix):
            found=[n for n in names if n==suffix or n.endswith('/'+suffix)]
            if len(found)!=1:raise ValueError('ARCHIVE_MEMBER_MISSING_OR_AMBIGUOUS')
            return found[0]
        summary=json.loads(z.read(member('replay_summary.json')))
        if (summary['asof']!=ASOF or summary['status']!='OFFLINE_LATEST_FULL_REPLAY_COMPLETE'
              or summary['trade_approved'] is not False or summary['telegram_sends']!=0
              or summary['analysis']['png_verified']!=19):
            raise ValueError('NOT_RESEARCH_ONLY')
        mn=member('analysis/all_candidate_report/manifest.json')
        m=json.loads(z.read(mn))
        if m['asof']!=ASOF or m['trade_approved'] is not False:raise ValueError('MANIFEST_AUTHORIZATION')
        r=next(c for c in m['candidates'] if c['code']=='138040')
        if (r['status']!='REVIEW_REQUIRED' or r['top5'] is not False
            or any(r[k] is not None for k in ('entry_low','entry_high','stop_ref'))):
            raise ValueError('NO_NONACTIONABLE_TEST_CHART')
        img=r['image']
        if not re.fullmatch(r'[A-Za-z0-9_.-]+\.png',img):raise ValueError('UNSAFE_IMAGE_NAME')
        original=z.read(mn.rsplit('/',1)[0]+'/'+img)
        if h(original)!=r['image_sha256']:raise ValueError('IMAGE_HASH_MISMATCH')
        return original,r
def marked(original):
    with Image.open(io.BytesIO(original)) as check:
        if check.format!='PNG' or check.size!=(1400,1710):raise ValueError('BAD_ORIGINAL_PNG')
        check.verify()
    im=Image.open(io.BytesIO(original)).convert('RGB')
    draw=ImageDraw.Draw(im)
    font='/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf'
    f=ImageFont.truetype(font,49);s=ImageFont.truetype(font,35)
    # Keep normal chart size; cover headline/footer with an unavoidable warning.
    for y1,y2 in ((0,150),(1560,1710)):
        draw.rectangle((0,y1,1400,y2),fill='#9f1239')
        draw.text((700,y1+45),'테스트 전용 · 실제 매매 신호 아님',font=f,fill='white',anchor='mm')
        draw.text((700,y1+105),'2026-12-10 과거 자료 / 매수 금지 / TRANSPORT TEST',font=s,fill='white',anchor='mm')
    buf=io.BytesIO();im.save(buf,format='PNG');return buf.getvalue()
def guard():
    if (os.environ.get('GITHUB_REPOSITORY')!=REPO or os.environ.get('GITHUB_REF')!='refs/heads/'+BRANCH
        or os.environ.get('GITHUB_EVENT_NAME')!='push' or os.environ.get('GITHUB_RUN_ATTEMPT')!='1'
        or json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text()).get('head_commit',{}).get('message')!=MESSAGE):
        raise ValueError('NOT_EXPLICIT_APPROVED_TEST')
def main():
    guard()
    token=os.environ.get('TELEGRAM_BOT_TOKEN','');chat=os.environ.get('TELEGRAM_CHAT_ID','')
    if not token or not chat:raise ValueError('TELEGRAM_CREDENTIALS_MISSING')
    original,row=extract(archive())
    payload=marked(original)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'TEST_ONLY_20261210.png').write_bytes(payload)
    marker=dict(schema='WORK_ONE_TIME_TRANSPORT_TEST_V1',asof=ASOF,run_id=os.environ['GITHUB_RUN_ID'],
                state='RESERVED_BEFORE_SEND',trade_approved=False,operating_ledger_changed=False,
                image_sha256=h(payload),source_image_sha256=h(original),source_artifact=ART,code=row['code'])
    write('proof.json',marker)
    # Create-only reservation on the isolated test branch. No sha means existing file
    # is rejected by GitHub, so no rerun or duplicate can reach Telegram.
    status,res=gh('contents/'+MARKER,'PUT',dict(message='Reserve isolated test once (not operating ledger)',
        content=base64.b64encode(json.dumps(marker).encode()).decode(),branch=BRANCH))
    if status!=201 or not res.get('content',{}).get('sha'):raise ValueError('TEST_RESERVATION_NOT_CREATED')
    sha=res['content']['sha']
    boundary='----WorkTest'+uuid.uuid4().hex
    def part(name,data,filename=None,ctype='text/plain'):
        head='--'+boundary+'\r\nContent-Disposition: form-data; name="'+name+'"'
        if filename:head+='; filename="'+filename+'"'
        return (head+'\r\nContent-Type: '+ctype+'\r\n\r\n').encode()+data+b'\r\n'
    body=part('chat_id',chat.encode())+part('photo',payload,'TEST_ONLY_20261210.png','image/png')+('--'+boundary+'--\r\n').encode()
    req=urllib.request.Request('https://api.telegram.org/bot'+token+'/sendPhoto',data=body,
        headers={'Content-Type':'multipart/form-data; boundary='+boundary},method='POST')
    # One request only: if the transport result is uncertain, never retry.
    marker.update(state='SEND_ATTEMPTED_NO_RETRY',telegram_requests=1);write('proof.json',marker)
    try:
        with urllib.request.urlopen(req,timeout=30) as r:
            status=r.status;result=json.load(r)
        info=result.get('result',{})
        if status!=200 or result.get('ok') is not True or not info.get('message_id') or not info.get('photo'):
            raise ValueError('TELEGRAM_RESULT_NOT_CONFIRMED')
    except urllib.error.HTTPError as e:
        marker.update(state='TELEGRAM_REJECTED_NO_RETRY',http_status=e.code);write('proof.json',marker)
        raise ValueError('TELEGRAM_HTTP_'+str(e.code)) from None
    except Exception:
        marker.update(state='TELEGRAM_UNCERTAIN_NO_RETRY');write('proof.json',marker)
        raise ValueError('TELEGRAM_SEND_OUTCOME_UNCERTAIN_NO_RETRY') from None
    marker.update(state='TELEGRAM_ACCEPTED',http_status=200,telegram_message_id=info['message_id'],
        telegram_message_date=info.get('date'),confirmed_photo_count=1)
    write('proof.json',marker)
    # Receipt remains reserved even if final commit fails; never resend.
    try:
        _,_=gh('contents/'+MARKER,'PUT',dict(message='Confirm isolated transport test (not operating ledger)',
            content=base64.b64encode(json.dumps(marker).encode()).decode(),branch=BRANCH,sha=sha))
        marker['test_receipt_finalized']=True
    except Exception:
        marker['test_receipt_finalized']=False
    write('proof.json',marker)
    print(json.dumps(marker,ensure_ascii=False))
if __name__=='__main__':main()
