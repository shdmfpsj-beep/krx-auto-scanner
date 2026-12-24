"""Separate daily sender, only for the explicitly approved existing WIF path."""
import json
import os
import sys
import urllib.parse
from crosscheck_delivery_once import call, require, json_bytes
from swing_crosscheck_daily import deliver_day

def main():
    token, sa, bot, chat = (os.environ[k] for k in ('DRIVE_TOKEN','CROSSCHECK_DRIVE_SA','TELEGRAM_BOT_TOKEN','TELEGRAM_CHAT_ID'))
    file_id=json.loads(os.environ['CROSSCHECK_DAILY_CONFIG'])['file_id']
    day=os.environ['CROSSCHECK_DAY']
    require(all((token,sa,bot,chat,file_id,day)),'CONFIG')
    path='https://www.googleapis.com/drive/v3/files/'+urllib.parse.quote(file_id,safe='')
    auth={'Authorization':'Bearer '+token}
    meta=call(path+'?fields=permissions(type,role,emailAddress),capabilities(canEdit)',headers=auth)
    perms=meta.get('permissions',[])
    require(meta.get('capabilities',{}).get('canEdit') is True and len(perms)==2 and
      all(p.get('type')=='user' for p in perms) and sum(p.get('role')=='owner' for p in perms)==1 and
      sum(p.get('role')=='writer' and p.get('emailAddress')==sa for p in perms)==1,'PRIVATE_FILE_ACL')
    def read():
        return call(path+'?alt=media',headers=auth)
    def write(value):
        call('https://www.googleapis.com/upload/drive/v3/files/'+urllib.parse.quote(file_id,safe='')+'?uploadType=media',
             headers={**auth,'Content-Type':'application/json'},body=json_bytes(value),method='PATCH')
    def telegram(method,payload):
        r=call('https://api.telegram.org/bot'+bot+'/'+method,headers={'Content-Type':'application/json'},body=json_bytes(payload),method='POST')
        require(r.get('ok') is True and isinstance(r.get('result'),dict),'TELEGRAM_REJECTED')
        return r['result']
    return deliver_day(day,read,write,lambda:telegram('getChat',{'chat_id':chat}),
      lambda msg:telegram('sendMessage',{'chat_id':chat,'text':msg,'link_preview_options':{'is_disabled':True}}),
      chat_id=chat,approved=True)
if __name__=='__main__':
    try:
        print(main())
    except Exception:
        print('DAILY_CROSSCHECK_BLOCKED_OR_UNCERTAIN; DO NOT RETRY AUTOMATICALLY',file=sys.stderr)
        sys.exit(1)
