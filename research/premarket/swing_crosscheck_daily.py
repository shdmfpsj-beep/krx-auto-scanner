"""Daily cross-check state machine; isolated from SWING; no network by default.

The controller, not this module, confirms the exchange calendar and successful
original SWING delivery for the *current* trading-date run. Only a separately
approved transport may post or send. All date claims must be persisted privately
before calling either transport. One writer per phase; do not use concurrent
controllers or overwrite the ledger while a GitHub delivery job is active.
"""
import hashlib
import math
import re
from datetime import datetime, timezone
from decimal import Decimal
from swing_crosscheck import build
from swing_crosscheck_collect import request, collect, render
from crosscheck_delivery_once import call, require, json_bytes

SCHEMA = 'crosscheck-daily-v1'

def now_utc():
    return datetime.now(timezone.utc)

def ts(now):
    return f'{now.timestamp():.6f}'

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def ledger():
    return {'schema':SCHEMA,'days':{}}

def check_ledger(value):
    require(value.get('schema') == SCHEMA and isinstance(value.get('days'),dict),'LEDGER_SCHEMA')
    return value

def check_day(day):
    require(isinstance(day,str) and re.fullmatch(r'\d{8}',day),'BAD_DATE')
    datetime.strptime(day,'%Y%m%d')

def check_time(req, now):
    expiry = datetime.fromisoformat(req['payload']['expiry'])
    require(expiry.tzinfo is not None and now.tzinfo is not None and now.astimezone(expiry.tzinfo).date()==expiry.date() and now < expiry,'EXPIRED_OR_NOT_DELIVERY_DAY')

def save(write,read,value):
    write(value)
    require(read()==value,'LEDGER_READBACK')

def claim_day(archive, day, expected_day, read, write, *, channel_id, verified_senders, now=None):
    """Claim the date. Controller must upload and read back private ledger BEFORE posting."""
    check_day(day)
    require(day == expected_day,'NOT_EXPECTED_TRADING_DAY')
    now=now or now_utc()
    require(re.fullmatch(r'[A-Z][A-Z0-9]{2,}',channel_id),'CHANNEL')
    require(set(verified_senders)=={'GPT','Muse','Pickle'} and len(set(verified_senders.values()))==3 and all(re.fullmatch(r'A[A-Z0-9]{2,}',x) for x in verified_senders.values()),'APP_IDENTITIES')
    p=build(archive,day)
    req=request(p)
    check_time(req,now)
    state=check_ledger(read())
    if day in state['days']:
        return 'DAY_ALREADY_CLAIMED'
    row={'asof':day,'request':req,'channel_id':channel_id,'verified_senders':verified_senders,'review_sha256':p['review_sha256'],'state':'NO_CANDIDATES' if not req['payload']['candidates'] else 'POST_CLAIMED',
         'claimed_at':now.isoformat(),'automatic_repost_allowed':False,'automatic_resend_allowed':False}
    state['days'][day]=row
    save(write,read,state)
    return row['state']

def record_posted(day,read,write,receipt):
    """Record only a verified actual connector post receipt; never initiate a post."""
    check_day(day); state=check_ledger(read()); row=state['days'][day]
    require(row['state']=='POST_CLAIMED','NOT_POST_CLAIMED')
    require(receipt.get('channel_verified') is True and receipt.get('channel')==row['channel_id'],'WRONG_CHANNEL')
    root=receipt['ts']
    require(isinstance(root,str) and re.fullmatch(r'\d{1,12}\.\d{1,9}',root),'BAD_THREAD')
    claimed=datetime.fromisoformat(row['claimed_at'])
    require(0<=Decimal(root)-Decimal(ts(claimed))<=300,'STALE_THREAD')
    row.update(state='POSTED',thread_ts=root,deadline_ts=str(Decimal(root)+Decimal(1200)))
    save(write,read,state)
    return 'POSTED'

def begin(archive, day, expected_day, read, write, post, *, channel_id, verified_senders, approved=False, channel_verified=False, now=None):
    """Build from original delivered archive and claim the day before any post."""
    require(approved and channel_verified,'NOT_APPROVED')
    status=claim_day(archive,day,expected_day,read,write,channel_id=channel_id,verified_senders=verified_senders,now=now)
    if status!='POST_CLAIMED':return status
    # Unknown response leaves POST_CLAIMED, which cannot be retried.
    receipt=post(read()['days'][day]['request'])
    return record_posted(day,read,write,receipt)

def gpt_arithmetic(row):
    """Reproduce only supplied numbers; no new scoring or price assumptions."""
    try:
        p=row['parts']; total=row['total']; high=row['high']; low=row['low']; stop=row['stop']
        if len(p)!=5 or any(not (isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x) and 0<=x<=w) for x,w in zip(p,(40,20,15,15,10))):
            return 'UNVERIFIED'
        if not (0<stop<low<=high and math.isclose(sum(p),total,abs_tol=1e-5)):
            return 'ISSUE'
        if not math.isclose((high-stop)/high*100,row['risk_pct'],abs_tol=1e-5):
            return 'ISSUE'
        for t in row['targets']:
            if not math.isclose((t['price']-high)/high*100,t['upside_pct'],abs_tol=1e-5) or not math.isclose((t['price']-high)/(high-stop),t['reward_risk'],abs_tol=1e-5):
                return 'ISSUE'
        return 'OK'
    except (TypeError,ValueError,KeyError,ZeroDivisionError,OverflowError):
        return 'UNVERIFIED'

def prepare(day, read, write, messages, *, complete_read=False, now=None):
    """Use authenticated thread API only. No external source assertions elevated."""
    require(complete_read,'INCOMPLETE_SLACK_READ')
    check_day(day)
    state=check_ledger(read()); row=state['days'][day]
    if row['state']!='POSTED':
        return 'NOT_POSTED'
    now=now or now_utc(); req=row['request']
    check_time(req,now)
    require(Decimal(ts(now)) >= Decimal(row['deadline_ts']),'WAIT_FOR_DEADLINE')
    report=collect(req,messages,channel_id=row['channel_id'],thread_ts=row['thread_ts'],deadline_ts=row['deadline_ts'],verified_senders=row['verified_senders'])
    # The local GPT arithmetic check isn't an independent GPT Slack reply.
    checks=[[r['code'],gpt_arithmetic(r)] for r in req['payload']['candidates']]
    text=render(report)
    # Prevent external findings from being confused with independently proven facts.
    text+='\nGPT 로컬 산술 대조: '+', '.join(c+' '+v for c,v in checks)
    text+='\nAUTO 자체 보고는 독립 실행 로그 검증이 아닙니다. 기존 결과의 별도 참고자료이며 신규 매매 신호 아님.\n검증 ID: '+req['payload']['packet_id']
    if len(text)>4096:
        text=(f"{day} 강현AI SWING 교차검증 (별도 참고)\n기존 실전 후보 {report['formal_count']}종목 · 기존 판정 유지\n"+
              '\n'.join(role+': '+result['status'] for role,result in report['results'].items())+
              '\nGPT 로컬 산술 대조: '+', '.join(c+' '+v for c,v in checks)+
              '\nAUTO 자체 보고는 독립 실행 로그 검증이 아닙니다. 신규 매매 신호 아님.\n검증 ID: '+req['payload']['packet_id'])
    require(len(text)<=4096,'MESSAGE_TOO_LONG')
    row.update(state='READY',report=report,local_gpt_checks=checks,message=text,message_sha256=sha(text),prepared_at=now.isoformat())
    save(write,read,state)
    return 'READY'

def deliver_day(day, read, write, get_chat, send, *, chat_id, approved=False, now=None):
    """The separately approved GitHub job calls this once, after READY."""
    require(approved,'NOT_APPROVED'); check_day(day)
    state=check_ledger(read()); row=state['days'].get(day)
    if row is None or row['state']!='READY':
        return 'NOT_READY_OR_ALREADY_CLAIMED'
    req=row['request']; payload=req['payload']; packet=payload['packet_id']
    require(row['asof']==day==payload['asof'] and packet==day+'-'+row['review_sha256'][:16],'PACKET_DAY')
    require(re.fullmatch(r'[0-9a-f]{64}',row['review_sha256']) and request(dict(schema='swing-crosscheck-v1',orders_enabled=False,**payload))['fingerprint']==req['fingerprint'],'FINGERPRINT')
    report=row['report']
    require(report['advisory_only'] is True and report['orders_enabled'] is False and report['formal_count']==payload['formal_count'] and report['packet_id']==packet and report['fingerprint']==req['fingerprint'],'REPORT')
    now=now or now_utc(); check_time(req,now)
    text=row['message']; require(isinstance(text,str) and 0<len(text)<=4096 and sha(text)==row['message_sha256'] and '신규 매매 신호 아님' in text and packet in text,'HASH')
    import unicodedata
    chat=get_chat()
    require(str(chat.get('id'))==chat_id and chat.get('type') in ('group','supergroup') and ''.join(unicodedata.normalize('NFKC',chat.get('title','')).split())=='강현AI','DESTINATION')
    row.update(state='DELIVERY_CLAIMED',delivery={'claimed_at':now.isoformat(),'automatic_resend_allowed':False})
    save(write,read,state)
    # Never retry: timeout or invalid response leaves durable claim.
    result=send(text)
    require(str(result.get('chat',{}).get('id'))==chat_id and type(result.get('message_id')) is int and result['message_id']>0,'RECEIPT')
    row['state']='DELIVERED'; row['delivery'].update(message_id=result['message_id'],delivered_at=now_utc().isoformat())
    save(write,read,state)
    return 'DELIVERED'

if __name__=='__main__':
    # Local transitions only; not a network client. Controller persists each
    # transition to the approved private Drive ledger and verifies readback.
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['claim','record-post','prepare'])
    p.add_argument('--ledger',required=True); p.add_argument('--day',required=True)
    p.add_argument('--archive'); p.add_argument('--expected-day'); p.add_argument('--config')
    p.add_argument('--receipt'); p.add_argument('--messages')
    p.add_argument('--complete-read',action='store_true')
    a=p.parse_args(); path=Path(a.ledger)
    def read():return json.loads(path.read_text(encoding='utf-8'))
    def write(value):
        tmp=path.with_suffix('.tmp')
        tmp.write_bytes(json_bytes(value)); tmp.replace(path)
    if a.stage=='claim':
        require(a.archive and a.expected_day and a.config,'INPUT')
        cfg=json.loads(Path(a.config).read_text(encoding='utf-8'))
        status=claim_day(a.archive,a.day,a.expected_day,read,write,channel_id=cfg['channel_id'],verified_senders=cfg['verified_senders'])
    elif a.stage=='record-post':
        require(a.receipt,'INPUT')
        status=record_posted(a.day,read,write,json.loads(Path(a.receipt).read_text(encoding='utf-8')))
    else:
        require(a.messages,'INPUT')
        status=prepare(a.day,read,write,json.loads(Path(a.messages).read_text(encoding='utf-8')),complete_read=a.complete_read)
    # Never print private ledger or candidate data to shared logs.
    print(status)
