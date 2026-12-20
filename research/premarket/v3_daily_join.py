"""Private baseline and day-delta processing. No delivery or orders."""
import hashlib, io, json, os, re, tempfile, zipfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

def require(ok):
    if not ok:
        raise ValueError('invalid daily scope')

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def increment(baseline, requests, download, now=None):
    from private_evidence_bridge import build
    current = now or datetime.now(ZoneInfo('Asia/Seoul'))
    previous = '20261218'
    require(sha(baseline)=='b93329e6102bc9757e4ac07adab757c4c6b0a07cf096e936f1605ed7c83b3bca')
    cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as td:
        try:
            os.chdir(td)
            base = Path('bridge_'+previous)
            base.mkdir()
            with zipfile.ZipFile(io.BytesIO(baseline)) as z:
                for name in ('history.zip','index.json'):
                    (base/name).write_bytes(z.read(str(base/name)))
            index=json.loads((base/'index.json').read_bytes())
            require(index['asof']==previous and len(set(index['dates']))==40)
            require(sha((base/'history.zip').read_bytes())==index['history'])
            for r in requests:
                day=r['asof']
                require(re.fullmatch('[0-9]{8}',day) and r['previous']==previous and day>previous)
                cutoff=datetime.strptime(day,'%Y%m%d').replace(hour=8,tzinfo=ZoneInfo('Asia/Seoul'))+timedelta(days=1)
                require(current>=cutoff and r['session_dates'][-2:]==[previous,day])
                require(r['session_dates'][-41:-1]==index['dates'] and r['session_dates']==sorted(set(r['session_dates'])))
                require(re.fullmatch('[a-f0-9]{64}',r['raw_sha256']))
                for kind in ('session','12025_delta'):
                    name=f'KRX_{kind}_{day}.zip'
                    expected=r[kind+'_sha256']
                    require(re.fullmatch('[a-f0-9]{64}',expected))
                    payload=download(name)
                    require(sha(payload)==expected)
                    Path(name).write_bytes(payload)
                build(day,r['raw_sha256'],r['session_dates'][-1],previous)
                base=Path('bridge_'+day)
                index=json.loads((base/'index.json').read_bytes())
                require(index['dates']==r['session_dates'][-40:])
                previous=day
            return index,(base/'history.zip').read_bytes()
        finally:
            os.chdir(cwd)

from math import isfinite
WEIGHTS=dict(structure=35,growth=25,profitability=20,sector=15,turnover_relative_strength=5)

def number(v):
    return type(v) in (float,int) and isfinite(v)

def eligible(row,key,cap):
    cell=(row.get('score_input') or {}).get(key) or {}
    value=cell.get('ranking')
    if value is None or cell.get('reason')!='ELIGIBLE_INPUT':
        return None
    require(number(value) and 0<=value<=cap)
    return value

def margin(row):
    src=row.get('source_growth') or {}
    doc=src.get('official_statement_rows') or {}
    order=doc.get('period_order') or []
    if not src.get('source_url') or not src.get('receipt') or not doc.get('payload_sha256'):
        return None
    if not order or not re.fullmatch('q[1-4]_current',order[0]):
        return None
    sales=(doc.get('sales_krw') or [None])[0]
    profit=(doc.get('operating_profit_krw') or [None])[0]
    if not number(sales) or sales<=0 or not number(profit):
        return None
    return 100*profit/sales

def calculate(row,evidence):
    require(row['code']==evidence['code'])
    q=margin(row)
    t=eligible(row,'turnover',15)
    r=eligible(row,'relative_strength',5)
    s=evidence.get('sector_input')
    sector=None
    if s is not None:
        require(s['code']==row['code'] and s['official'] is True and type(s['sector_evidence']) is bool
                and s['basis'] and s['source_url'].startswith('https://') and evidence['peer_coverage']=='VERIFIED_DATED_ROSTER')
        if s['sector_evidence'] is False:
            sector=0
        elif evidence.get('business_relationship_verified') is True:
            # The pinned DOTS prepare function also requires multi-window leadership.
            sector=15
    points=dict(structure=eligible(row,'structure',35),growth=eligible(row,'growth',25),
        profitability=None if q is None else min(20,max(0,q)),sector=sector,
        turnover_relative_strength=None if t is None or r is None else (t+r)/4)
    missing=[k for k,v in points.items() if v is None]
    return dict(code=row['code'],name=row['name'],bucket=row['bucket'],quarter_margin_pct=q,
        points=points,missing=missing,total=None if missing else round(sum(points.values()),6),
        rank=None,trade_approved=False,delivery_authorized=False)

def score_snapshot(snapshot,intake):
    from v3_confirmed_weight_intake import require_weights
    require_weights(WEIGHTS)
    require_weights(intake['expected_weights'])
    require(all(snapshot[k]==intake[k] for k in ('asof','source_artifact','source_sha256')))
    require(all(doc[k] is False for doc in (snapshot,intake) for k in ('trade_approved','delivery_authorized')))
    candidates=snapshot['candidate_disposition']
    by={x['code']:x for x in intake['rows']}
    require(len(by)==len(intake['rows'])==len(candidates) and set(by)=={x['code'] for x in candidates})
    rows=[calculate(row,by[row['code']]) for row in candidates]
    ranked=sorted((x for x in rows if x['total'] is not None and x['bucket']!='EXCLUDED'),key=lambda x:-x['total'])
    for pos,row in enumerate(ranked,1):
        row['rank']=pos if pos==1 or row['total']!=ranked[pos-2]['total'] else ranked[pos-2]['rank']
    return dict(asof=snapshot['asof'],source_artifact=snapshot['source_artifact'],source_sha256=snapshot['source_sha256'],
        weights=WEIGHTS,rows=rows,coverage={k:sum(x['points'][k] is not None for x in rows) for k in WEIGHTS},
        ranked=len(ranked),trade_approved=False,orders_enabled=False,delivery_authorized=False)
