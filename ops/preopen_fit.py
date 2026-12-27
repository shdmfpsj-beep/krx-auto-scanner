"""DOTS contract adapter. Keep each test root in a single Slack text element."""
from preopen_slack_wire import build_post, checked_request, verify_root, canonical
from preopen_reply_contract import build_strict_post, diagnose, collect_unchanged
from decimal import Decimal

def length(text):
    return len(text.encode('utf-16-le'))//2

def post(req):
    checked_request(req)
    payload=req['payload']
    v2=payload.get('schema')=='catalyst-v2-review-request'
    ident=payload['request_id' if v2 else 'packet_id']
    if not ident.startswith('TEST-'):
        raise ValueError('TEST_ONLY')
    codes=payload['codes'] if v2 else [x['code'] for x in payload['candidates']]
    full=build_strict_post(req,mode='TEST').replace(
        'escape colon as '+r'\u003a and each slash as \u002f',
        r'escape colon as \u003a, each slash as \u002f and ALL dots in the URL as \u002e')
    note='강현AI PRO TEST 과거 자료 / 신규 매매 신호 아님. Muse·Pickle 각각 지금 이 스레드에 한 번 회신. 별도 채널 게시 금지.'
    text=note+'\n'+full
    if length(text)>4900:
        header=[note,'V2' if v2 else 'V1','packet_id='+ident,'fingerprint='+req['fingerprint'],
                'codes='+','.join(codes)]
        if v2:
            header+=['source_cutoff='+payload['cutoff']]
        header+=['20분 내 원본 JSON 객체 한 개만. 코드블록·백틱·수정 금지. 실제 무인 실행만 AUTO.',
                 r'URL은 JSON 문자열에서 : 와 / 및 모든 점(.) 대신 각각 \u003a \u002f \u002e 사용. 미확인은 UNKNOWN.']
        text=build_post(req,'\n'.join(header))
    if length(text)>4900:
        raise ValueError('OVER_LIMIT_NO_SPLIT')
    return text

def assess(req,page,channel,root,apps,member):
    """Use authenticated, unmodified provider data. Do not reinterpret AUTO as execution proof."""
    if (page.get('ok') is not True or page.get('has_more') is not False or
        (page.get('response_metadata') or {}).get('next_cursor') or
        page.get('message_ts')!=root or page.get('channel_id')!=channel):
        raise ValueError('INCOMPLETE')
    messages=[dict(m,channel=channel) for m in page['messages']]
    roots=[m for m in messages if m.get('ts')==root]
    if len(roots)!=1 or len({m['ts'] for m in messages})!=len(messages):
        raise ValueError('THREAD')
    # Slack omits thread_ts on a root with zero replies. Bind only the
    # authenticated parent, never infer a reply's thread from its channel.
    if len(messages)==1 and roots[0].get("thread_ts") in ("",None):
        roots[0]["thread_ts"]=root
    verify_root(roots[0],req,channel_id=channel,thread_ts=root,
                gpt_app=apps['GPT'],attribution_member=member)
    cfg=dict(channel_id=channel,thread_ts=root,deadline_ts=str(Decimal(root)+1200),
             verified_apps=apps,gpt_attribution_member=member)
    diag=diagnose(req,messages,**cfg)
    results=collect_unchanged(req,messages,**cfg,complete_read=True)
    status={}
    for role,entry in diag.items():
        observed=entry['observations']
        found=results[role]
        status[role]=bool(len(observed)==1 and not observed[0]['issues'] and
            found['status'] in ('RECEIVED','RECEIPT_ATTESTED_CONTENT_UNVERIFIED') and
            found.get('claimed_trigger',found.get('trigger'))=='AUTO')
    return status,diag,results
