"""Independent post-delivery crosscheck. No network by default; no trading decisions.
Transport callbacks must use an explicitly approved private channel and separate
Telegram delivery, never the morning workflow or public repository artifacts.
"""
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from pathlib import Path

ROLES = ('GPT', 'Muse', 'Pickle')
ROLE_TASKS = {
    'GPT': 'Check arithmetic, status and consistency against the delivered packet.',
    'Muse': 'Review technical structure, entry, stop and resistance; distinguish chart evidence from missing evidence.',
    'Pickle': 'Cross-check dated public news/disclosures and source coverage; separate facts from speculation.',
}


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def request(packet):
    if packet.get('schema') != 'swing-crosscheck-v1' or packet.get('orders_enabled') is not False:
        raise ValueError('INVALID_PACKET')
    rows = packet['candidates']
    codes = [r['code'] for r in rows]
    if len(codes) != len(set(codes)) or any(not re.fullmatch(r'\d{6}', c) for c in codes) or len(codes) > 10:
        raise ValueError('INVALID_CODES')
    allowed = ('code','name','technical_rank','total','parts','selected','confirmed_entry','state','low','high','stop','risk_pct','targets')
    payload = dict(asof=packet['asof'], packet_id=packet['packet_id'], expiry=packet['expiry'],
                   formal_count=packet['formal_count'], candidates=[{k:r.get(k) for k in allowed} for r in rows])
    fingerprint = hashlib.sha256(canonical(payload).encode()).hexdigest()
    return dict(payload=payload, fingerprint=fingerprint, tasks=ROLE_TASKS,
                response_schema={'packet_id':payload['packet_id'], 'fingerprint':fingerprint, 'role':'GPT|Muse|Pickle', 'trigger':'AUTO|MANUAL|UNKNOWN',
                                 'rows':[{'code':'six-digit code','finding':'<=160 characters','status':'OK|ISSUE|UNVERIFIED',
                                          'evidence':'PACKET_ONLY|PUBLIC_SOURCE|UNVERIFIED','source':'source URL when public'}]},
                instruction='Reply once in this thread as JSON, one row per symbol. No new buy decision, no code changes. Do not claim chart or public-source evidence you did not read.')


def _ts(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{1,12}\.\d{1,9}', value):
        raise ValueError('INVALID_TIMESTAMP')
    return Decimal(value)


def parse_reply(text, role):
    """Accept only exact JSON with observed agent wrapper, not embedded commands."""
    if not isinstance(text, str):
        raise ValueError('INVALID_REPLY')
    text = text.strip()
    prefix = '[' + role + ']'
    if text.startswith(prefix):
        text = text[len(prefix):].lstrip()
    obj, end = json.JSONDecoder().raw_decode(text)
    tail = text[end:].strip()
    # The Slack connector can append its own attribution text.
    allowed_tails = ('', '*다음을 사용하여 보냄* ' + role)
    if tail not in allowed_tails:
        raise ValueError('UNSUPPORTED_REPLY_WRAPPER')
    return obj


def collect(req, messages, *, channel_id, thread_ts, deadline_ts, verified_senders):
    """Messages come only from authenticated Slack API, not untrusted uploaded JSON.
    verified_senders maps each role to a separately authorized Slack identity
    (app_id, user_id or bot_id supplied by the provider, never a display label).
    A common human user_id is not independent evidence, but distinct verified
    provider app_ids are valid app identities even on that shared account.
    """
    if not re.fullmatch(r'[A-Z][A-Z0-9]{2,}',channel_id):
        raise ValueError('INVALID_CHANNEL')
    start, end = _ts(thread_ts), _ts(deadline_ts)
    if end <= start or end-start > 3600:
        raise ValueError('INVALID_DEADLINE')
    codes = {r['code'] for r in req['payload']['candidates']}
    configured = {role: verified_senders.get(role) for role in ROLES}
    # Reject shared or missing identities; only independently identifiable replies count.
    unique = {r:i for r,i in configured.items() if isinstance(i,str) and re.fullmatch(r'[AUBW][A-Z0-9]{2,}',i)
              and list(configured.values()).count(i)==1}
    found = {r:[] for r in ROLES}
    edited_roles = set()
    seen = set()
    for m in messages:
        if not isinstance(m,dict) or m.get('channel') != channel_id or m.get('thread_ts') != thread_ts:
            continue
        try:
            ts = _ts(m.get('ts'))
        except (ValueError, InvalidOperation):
            continue
        if not start < ts <= end or m.get('ts') in seen:
            continue
        seen.add(m['ts'])
        # Slack connector messages can share a human user_id but have distinct
        # authenticated app_id metadata. Match the configured identity type.
        def identity_matches(identity):
            field = {'A':'app_id','B':'bot_id','U':'user','W':'user'}[identity[0]]
            return m.get(field) == identity
        matched = [r for r,i in unique.items() if identity_matches(i)]
        if len(matched) != 1:
            continue
        role = matched[0]
        try:
            response=parse_reply(m.get('text',''),role)
            if response['role'] != role or response['packet_id'] != req['payload']['packet_id'] or response['fingerprint'] != req['fingerprint']:
                continue
            trigger=response.get('trigger','UNKNOWN')
            if trigger not in ('AUTO','MANUAL','UNKNOWN'):
                continue
            rows=response['rows']
            if not isinstance(rows,list) or {x['code'] for x in rows} != codes or len(rows)!=len(codes):
                continue
            clean=[]
            for row in rows:
                finding=row['finding']; status=row['status']; evidence=row['evidence']; source=row.get('source','')
                if not isinstance(finding,str) or not finding.strip() or len(finding)>160 or any(ord(c)<32 for c in finding):
                    raise ValueError('INVALID_FINDING')
                if status not in ('OK','ISSUE','UNVERIFIED') or evidence not in ('PACKET_ONLY','PUBLIC_SOURCE','UNVERIFIED'):
                    raise ValueError('INVALID_ENUM')
                # Slack may serialize an unlabelled URL as <https://...>.
                if isinstance(source,str) and re.fullmatch(r'<https://[^<>\s|]+>', source):
                    source=source[1:-1]
                if evidence=='PUBLIC_SOURCE' and not (isinstance(source,str) and re.fullmatch(r'https://[^<>\s|]+', source) and len(source)<=500):
                    raise ValueError('MISSING_SOURCE')
                if evidence=='UNVERIFIED': status='UNVERIFIED'
                clean.append(dict(code=row['code'],finding=finding,status=status,evidence=evidence,source=source if evidence=='PUBLIC_SOURCE' else ''))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if m.get('edited'):
            # The original pre-edit contents cannot be authenticated from this snapshot.
            edited_roles.add(role)
            continue
        found[role].append(dict(ts=m['ts'], trigger=trigger, rows=clean))
    results={}
    for role, replies in found.items():
        if role in edited_roles:
            results[role]=dict(status='UNVERIFIED',reason='EDITED_REPLY_REVIEW_REQUIRED',rows=[])
        elif len(replies)==1:
            results[role]=dict(status='RECEIVED',**replies[0])
        else:
            results[role]=dict(status='UNVERIFIED', reason='IDENTITY_UNVERIFIED' if role not in unique else ('MISSING_REPLY' if not replies else 'CONFLICTING_REPLIES'),rows=[])
    return dict(asof=req['payload']['asof'],packet_id=req['payload']['packet_id'],fingerprint=req['fingerprint'],
                formal_count=req['payload']['formal_count'],results=results,advisory_only=True,
                orders_enabled=False,source_status='REPLY_RECEIPT_ONLY; reviewer claims not independently proven')


def render(result):
    lines=[f"{result['asof']} 강현AI SWING 교차검증 (별도 참고)",f"기존 실전 후보 {result['formal_count']}종목 · 기존 판정 유지"]
    for role in ROLES:
        item=result['results'][role]
        if item['status']!='RECEIVED':
            lines.append(f"{role}: 미검증 ({item['reason']})")
            continue
        lines.append(f"{role}: 회신 확인 (주장 자체는 독립 검증 아님)")
        for row in item['rows']:
            lines.append(f"  {row['code']} {row['status']} [{row['evidence']}] {row['finding'][:85]}")
    text='\n'.join(lines)+'\n매수·손절·순위 변경 없음. 최종 결정은 사용자.'
    # Telegram plain text max 4096; preserve role status and disclaimer instead of splitting into extra sends.
    if len(text)>3900:
        text='\n'.join(lines[:2]+[f"{r}: "+('회신 확인' if result['results'][r]['status']=='RECEIVED' else '미검증') for r in ROLES])+ '\n상세 내용은 비공개 종합 결과에서 확인. 기존 판정 유지.'
    return text


def page_messages(fetch_page, channel_id, thread_ts, max_pages=3):
    """Read-only bounded Slack conversations.replies adapter, no sleeps or retries.
    fetch_page(channel, ts, cursor) returns the authenticated Slack response.
    Any incomplete page fetch fails closed; no silent loss of replies.
    """
    cursor=''; messages=[]; cursors=set()
    for _ in range(max_pages):
        page=fetch_page(channel_id,thread_ts,cursor)
        if page.get('ok') is not True: raise ValueError('SLACK_READ_FAILED')
        messages += [dict(m,channel=channel_id) for m in page['messages']]
        cursor=page.get('response_metadata',{}).get('next_cursor','')
        if not cursor and not page.get('has_more'): return messages
        if not cursor or cursor in cursors: raise ValueError('INCOMPLETE_SLACK_PAGES')
        cursors.add(cursor)
    raise ValueError('INCOMPLETE_SLACK_PAGES')


def deliver_once(result, ledger_dir, send, *, destination_verified=False, approved=False):
    """Separate transport callback. Durable/private ledger MUST precede send.
    Existing claim blocks retry, even if outcome is uncertain. No automatic retry.
    Caller must separately verify recipient and production approval; no default sending.
    """
    if not approved or not destination_verified or result.get('advisory_only') is not True:
        return {'status':'NO_SEND'}
    key=result['packet_id']
    if not re.fullmatch(r'\d{8}-[0-9a-f]{16}',key): raise ValueError('INVALID_PACKET_ID')
    root=Path(ledger_dir); root.mkdir(parents=True,exist_ok=True)
    claim=root/(key+'.claim.json'); outcome=root/(key+'.outcome.json')
    text=render(result)
    try:
        with claim.open('x',encoding='utf-8') as f:
            f.write(canonical({'packet_id':key,'message_sha256':hashlib.sha256(text.encode()).hexdigest()})); f.flush()
            import os; os.fsync(f.fileno())
    except FileExistsError:
        return {'status':'DUPLICATE_BLOCKED'}
    try:
        receipt=send(text)
        if not isinstance(receipt,dict) or receipt.get('destination_verified') is not True or type(receipt.get('message_id')) is not int or receipt['message_id']<=0:
            raise ValueError('INVALID_RECEIPT')
        record={'status':'DELIVERED','message_id':receipt['message_id']}
    except Exception:
        record={'status':'REVIEW_REQUIRED_NO_AUTOMATIC_RESEND'}
    with outcome.open('x',encoding='utf-8') as f: f.write(canonical(record))
    return record


def post_once(req, ledger_dir, post, *, channel_verified=False, approved=False):
    """One private-channel launch; post callback returns provider parent ts.
    Persist before any network operation. Any uncertain post blocks re-posting.
    """
    if not approved or not channel_verified: return {'status':'NO_POST'}
    key=req['payload']['packet_id']
    if not re.fullmatch(r'\d{8}-[0-9a-f]{16}',key): raise ValueError('INVALID_PACKET_ID')
    root=Path(ledger_dir); root.mkdir(parents=True,exist_ok=True)
    claim=root/(key+'.slack.claim.json'); outcome=root/(key+'.slack.outcome.json')
    try:
        with claim.open('x',encoding='utf-8') as f:
            f.write(canonical({'packet_id':key,'fingerprint':req['fingerprint']})); f.flush()
            import os; os.fsync(f.fileno())
    except FileExistsError: return {'status':'DUPLICATE_BLOCKED'}
    try:
        receipt=post(canonical(req))
        _ts(receipt['ts'])
        if receipt.get('channel_verified') is not True: raise ValueError('UNVERIFIED_CHANNEL')
        result={'status':'POSTED','thread_ts':receipt['ts']}
    except Exception: result={'status':'REVIEW_REQUIRED_NO_AUTOMATIC_REPOST'}
    with outcome.open('x',encoding='utf-8') as f: f.write(canonical(result))
    return result


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description='Offline crosscheck: no network or delivery')
    p.add_argument('packet'); p.add_argument('--messages'); p.add_argument('--config')
    a=p.parse_args()
    req=request(json.loads(Path(a.packet).read_text(encoding='utf-8')))
    if a.messages and a.config:
        # A local JSON replay is not proof of sender authenticity; never deliver it.
        result=collect(req,json.loads(Path(a.messages).read_text(encoding='utf-8')),**json.loads(Path(a.config).read_text(encoding='utf-8')))
        print(canonical(dict(mode='OFFLINE_REPLAY',report=result,preview=render(result))))
    elif a.messages or a.config: p.error('both messages and config are required')
    else: print(canonical(req))
