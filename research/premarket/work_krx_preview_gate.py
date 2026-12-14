"""Read-only intersection with native approval. Cannot reserve, send or write receipts."""
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import json,re
from PIL import Image
from work_krx_minimum import verified_top

FIELDS=('halt','management','liquidation','delisting','rights')
def market_state(code,day,evidence,pins):
    # Only independently reviewed, pinned official evidence can resolve a field.
    pending=[]
    for key in FIELDS:
        item=evidence.get(key) or {}
        pin=pins.get((day,code,key))
        if not pin or not re.fullmatch('[0-9a-f]{64}',pin) or sha256(json.dumps(item,sort_keys=True,ensure_ascii=False).encode()).hexdigest()!=pin or (
            item.get('asof'),item.get('code'),item.get('field'))!=(day,code,key) or not re.fullmatch(
            r'https://(?:kind|data)\.krx\.co\.kr/[^\s]+',str(item.get('url',''))) or not re.fullmatch(
            '[0-9a-f]{64}',str(item.get('document_sha256',''))) or item.get('state')!='CLEAR':
            pending.append(key)
    return pending

def verify_png(folder,item,day):
    from c3_all_candidate_report import image_identity
    name=item['image']
    if not re.fullmatch(r'[0-9]+_'+item['code']+r'_all_candidate\.png',name):raise ValueError('PATH')
    p=Path(folder)/name
    if p.is_symlink() or p.stat().st_size<10000 or sha256(p.read_bytes()).hexdigest()!=item['image_sha256']:raise ValueError('HASH')
    with Image.open(p) as im:
        if im.format!='PNG' or im.size!=(1400,1710) or json.loads(im.info['c3_candidate'])!=image_identity(item,day):raise ValueError('IDENTITY')
        im.verify()
    return p

def price_pin(scope):
    return sha256(json.dumps(scope,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def bind_prices(scope,panel):
    # Called by verified panel producers only. Retain the pin separately from the contract.
    return dict(scope,price_set=panel,markets=['KOSPI','KOSDAQ'])

def check_prices(day,ultimate,pins):
    scope=ultimate.get('price_scope')
    try:
        if (not isinstance(scope,dict) or scope.get('asof')!=day or scope.get('asof_ohlc') is not True
            or scope.get('markets')!=['KOSPI','KOSDAQ']
            or not re.fullmatch('[0-9a-f]{64}',scope.get('price_set',''))
            or scope['price_set']!=ultimate.get('source_sha256')
            or pins.get((day,'MARKET','session'))!=price_pin(scope)):
            raise ValueError
        dates=scope['verified_dates']
        count=scope['lookback_sessions']
        if (type(count)!=int or count<1 or not isinstance(dates,list) or not dates or dates[-1]!=day
            or dates!=sorted(set(dates)) or len(dates)>count or
            scope['full_lookback_ohlc'] is not (len(dates)==count)):
            raise ValueError
        if scope['source']=='PINNED_KRX_ENDPOINT_DEFINITION':
            if len(dates)!=count:raise ValueError
        elif dates!=[day] or not re.fullmatch('[0-9a-f]{64}',scope['source']):
            raise ValueError
    except (ValueError,KeyError,TypeError,AttributeError):
        raise ValueError('SESSION_SCOPE') from None

def preview(folder,report,ultimate,env,now,ledger,pins):
    day=report['asof']
    if ledger is None or day in ledger or ultimate['asof']!=day or not ultimate.get('verified_panel') is True:raise ValueError('DUPLICATE_OR_BAD_DATA')
    if not ultimate.get('regular_session_certified') is True:raise ValueError('SESSION')
    check_prices(day,ultimate,pins)
    if ultimate.get('duplicate_scope_verified') is not True:raise ValueError('DUPLICATE_SCOPE')
    if not ultimate.get('top') and ultimate.get('decision') in ('HOLD','CASH'):
        raise ValueError('NO_ELIGIBLE_TOP')
    if any(env.get(k) for k in ('C3_MANUAL_ASOF','C3_OPERATION_REQUEST_ID')) or env.get('C3_TEST_SEND_TELEGRAM','false')!='false':raise ValueError('OVERRIDE')
    from c3_top5_financial_selection import valid_entry
    from c3_delivery_authorization import approved_manual_delivery
    if not approved_manual_delivery(env,day,report['entry_valid_until'],now):raise ValueError('UNAPPROVED')
    selected=[x for x in report['candidates'] if x['top5']]
    codes=[x['code'] for x in selected]
    if not 1<=len(codes)<=5 or len(set(codes))!=len(codes) or codes!=report['selected_codes'] or codes!=[x['code'] for x in ultimate['top']]:raise ValueError('NATIVE_SELECTION')
    parts=[]
    for rank,(r,u) in enumerate(zip(selected,ultimate['top']),1):
        if not re.fullmatch('[0-9A-Z]{6}',r['code']) or r['rank']!=rank or r['entry_valid_until']!=report['entry_valid_until'] or r.get('composite_score') is None or u.get('core_pass') is not True or u.get('duplicate_clear_20d') is not True or not verified_top(u,day,ultimate['source_sha256'],pins):raise ValueError('RISK')
        if {'TOP_A':'ENTRY_READY','TOP_B':'NEAR_ENTRY'}.get(u.get('class'))!=r['status'] or not r['status']:
            raise ValueError('ENTRY_STATUS_MISMATCH')
        if not valid_entry(dict(r,close=r['asof_close'])) or any(r[k]!=u[k] for k in ('name','entry_low','entry_high','stop_ref','risk_pct','r1_ref','r2_ref','entry_valid_until','asof_close')):raise ValueError('GEOMETRY')
        p=verify_png(folder,r,day)
        parts.append(dict(code=r['code'],field='photo',filename=p.name,mime='image/png',sha256=r['image_sha256']))
    return dict(preflight=parts,delivery_authorized=False,telegram_sends=0)
