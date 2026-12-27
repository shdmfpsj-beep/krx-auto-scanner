"""Read-only diagnosis for a Slack domain label inside escaped URL strings.
Never feeds a production collector, changes a stored message or authorizes delivery.
"""
import json, re, hashlib
from preopen_slack_wire import _unique, _bad_constant
from preopen_fit import assess

DOMAIN = r'(?P<domain>(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24})'
LABEL = re.compile(r'(?P<lead>"source"\s*:\s*"https\\u003a\\u002f\\)'
                   r'<http://u002f'+DOMAIN+r'\|u002f(?P=domain)>(?=\\u002f)')

def inspect_reply(original):
    # Only one exact Slack auto-link representation, not arbitrary malformed JSON.
    def unwrap(m):
        return m['lead']+'u002f'+m['domain']
    text,n=LABEL.subn(unwrap,original)
    if not n or '<' in text or '>' in text:
        raise ValueError("UNSUPPORTED_LABEL")
    obj=json.loads(text,object_pairs_hook=_unique,parse_constant=_bad_constant)
    sources=[x["source"] for x in obj["rows"] if x.get("source")]
    domains=[m['domain'] for m in LABEL.finditer(original)]
    if (len(sources)!=n or any(not url.startswith('https://'+d+'/') or
        not re.fullmatch(r'https://[a-z0-9.-]+/[A-Za-z0-9_./?=&%-]+',url)
        for d,url in zip(domains,sources))):
        raise ValueError("SOURCE_MISMATCH")
    def wrap(m):
        d=m['domain']
        return m['lead']+'<http://u002f'+d+'|u002f'+d+'>'
    restored=re.sub(r'(?P<lead>"source"\s*:\s*"https\\u003a\\u002f\\)u002f'+DOMAIN+r'(?=\\u002f)',wrap,text)
    if restored!=original:
        raise ValueError("ROUND_TRIP")
    return text,n

def diagnose_label(req,page,channel,root,apps,member):
    import copy
    snap=copy.deepcopy(page)
    matches=[m for m in snap['messages'] if m['app_id']==apps['Pickle'] and m['thread_ts']==root]
    if len(matches)!=1 or matches[0].get('edited'):
        raise ValueError('NOT_SINGLE_ORIGINAL')
    msg=matches[0]
    observed=hashlib.sha256(msg['text'].encode()).hexdigest()
    msg['text'],n=inspect_reply(msg['text'])
    statuses,diag,results=assess(req,snap,channel,root,apps,member)
    return dict(raw_sha256=observed,domain_labels=n,
                decoded_rows=len(results["Pickle"]["rows"]),matched=bool(statuses['Pickle']),
                authoritative=False,delivery_allowed=False)
