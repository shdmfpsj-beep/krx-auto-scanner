"""Isolated CROSS-CHECK delivery. No collection, no orders, no SWING writes."""
import hashlib
import json
import os
import sys
import unicodedata
import urllib.parse
import urllib.request
from datetime import datetime, timezone

def require(value, code):
    if not value:
        raise ValueError(code)

def json_bytes(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()

def call(url, *, headers=None, body=None, method=None):
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

def deliver(read, write, get_chat, send, *, expected_sha, expected_packet, chat_id):
    record = read()
    require(record.get('schema') == 'crosscheck-delivery-v1', 'SCHEMA')
    require(record.get('packet_id') == expected_packet, 'PACKET')
    require(record.get('orders_enabled') is False and record.get('formal_count') == 0, 'RESEARCH_ONLY')
    msg = record.get('message')
    require(isinstance(msg, str) and 0 < len(msg) <= 4096, 'MESSAGE')
    require(hashlib.sha256(msg.encode()).hexdigest() == expected_sha == record.get('message_sha256'), 'HASH')
    require('과거 검증' in msg and '신규 매매 신호 아님' in msg, 'HISTORICAL_LABEL')
    if record.get('state') != 'READY' or record.get('delivery') is not None:
        return 'ALREADY_CLAIMED_OR_DELIVERED'
    chat = get_chat()
    require(str(chat.get('id')) == chat_id and chat.get('type') in ('group','supergroup'), 'DESTINATION')
    require(''.join(unicodedata.normalize('NFKC',chat.get('title','')).split()) == '강현AI', 'DESTINATION')
    # Caller must hold repository-wide concurrency group for this file.
    # Persist before network send; uncertain claims NEVER retried automatically.
    record['state'] = 'CLAIMED'
    record['delivery'] = {'claimed_at':datetime.now(timezone.utc).isoformat(), 'automatic_resend_allowed':False}
    write(record)
    require(read() == record, 'CLAIM_READBACK')
    # Exactly one send request; never retry even on timeout or write failure.
    result = send(msg)
    require(str(result.get('chat',{}).get('id')) == chat_id and type(result.get('message_id')) is int and result['message_id'] > 0,'RECEIPT')
    record['state'] = 'DELIVERED'
    record['delivery']['message_id'] = result['message_id']
    record['delivery']['delivered_at'] = datetime.now(timezone.utc).isoformat()
    write(record)
    require(read() == record, 'RECEIPT_READBACK')
    return 'DELIVERED'

def main():
    gtoken, sa, bot, chat = (os.environ[k] for k in ('DRIVE_TOKEN','CROSSCHECK_DRIVE_SA','TELEGRAM_BOT_TOKEN','TELEGRAM_CHAT_ID'))
    config = json.loads(os.environ['CROSSCHECK_CONFIG'])
    file_id, expected_sha, expected_packet = (config[k] for k in ('file_id','message_sha256','packet_id'))
    require(all((gtoken,file_id,sa,bot,chat,expected_sha,expected_packet)),'CONFIG')
    path='https://www.googleapis.com/drive/v3/files/'+urllib.parse.quote(file_id,safe='')
    auth={'Authorization':'Bearer '+gtoken}
    meta=call(path+'?fields=permissions(type,role,emailAddress),capabilities(canEdit)',headers=auth)
    perms=meta.get('permissions',[])
    require(meta.get('capabilities',{}).get('canEdit') is True and len(perms)==2 and
      all(p.get('type')=='user' for p in perms) and sum(p.get('role')=='owner' for p in perms)==1 and
      sum(p.get('role')=='writer' and p.get('emailAddress')==sa for p in perms)==1, 'PRIVATE_FILE_ACL')
    def read():
        return call(path+'?alt=media',headers=auth)
    def write(record):
        call('https://www.googleapis.com/upload/drive/v3/files/'+urllib.parse.quote(file_id,safe='')+'?uploadType=media',
             headers={**auth,'Content-Type':'application/json'},body=json_bytes(record),method='PATCH')
    def telegram(method, payload):
        result=call('https://api.telegram.org/bot'+bot+'/'+method,headers={'Content-Type':'application/json'},
                    body=json_bytes(payload),method='POST')
        require(result.get('ok') is True and isinstance(result.get('result'),dict),'TELEGRAM_REJECTED')
        return result['result']
    return deliver(read,write,lambda:telegram('getChat',{'chat_id':chat}),
      lambda msg:telegram('sendMessage',{'chat_id':chat,'text':msg,'link_preview_options':{'is_disabled':True}}),
      expected_sha=expected_sha,expected_packet=expected_packet,chat_id=chat)

if __name__=='__main__':
    try:
        print(main())
    except Exception:
        # Do not log private data, credential-bearing URLs or raw API responses.
        print('CROSSCHECK_DELIVERY_BLOCKED_OR_UNCERTAIN; DO NOT RETRY AUTOMATICALLY',file=sys.stderr)
        sys.exit(1)
