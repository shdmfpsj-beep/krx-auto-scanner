# Helpers extracted from DOTS d3b4ad7991f476fe78ae0f1746ae3cbe4cc0891f
from datetime import datetime, timezone, timedelta
import hashlib,json,re
from urllib.parse import urlsplit
from practical_top5 import proximity
from swing_core_finance import day
from ultimate_reality import excluded_business
KST=timezone(timedelta(hours=9))
HEX=re.compile(r'[0-9a-f]{64}\Z')
OFFICIAL_DART=frozenset({'dart.fss.or.kr','opendart.fss.or.kr'})
CORE=frozenset({'capital_impairment','audit_opinion','going_concern','insolvency','delisting_risk'})
READY=frozenset({'ENTRY_READY','NEAR_ENTRY'})
NO_SEND={'trade_approved':False,'live_delivery':False,'telegram_sends':0,'production_applied':False,'orders_enabled':False,'raw_recollection':False}
def timestamp(value):
    t=datetime.fromisoformat(value)
    if t.utcoffset() is None:
        raise ValueError('UNZONED_TIMESTAMP')
    return t


def evidence_valid(ev,code,asof,cutoff,hosts):
    if not isinstance(ev,dict):
        return False
    url=urlsplit(ev.get('official_url') or '')
    return (url.scheme=='https' and url.hostname in hosts and url.username is None
        and url.password is None and ev.get('code')==code and ev.get('asof')==asof
        and ev.get('state') in ('CLEAR','RISK') and HEX.fullmatch(str(ev.get('source_sha256','')))
        and ev.get('vintage')=='POINT_IN_TIME_LATEST_APPLICABLE_WITH_AMENDMENTS'
        and isinstance(ev.get('document_id'),str) and bool(ev['document_id'].strip())
        and timestamp(ev['published_at']).astimezone(KST).date()<=day(asof)
        and timestamp(ev['published_at'])<=timestamp(ev['observed_at'])<=cutoff)


def valid_prices(row,close):
    band=row.get('band')
    if not isinstance(band,(list,tuple)) or len(band)!=2 or all(v is None for v in band):
        return 'NO_CONFIRMED_ENTRY_BAND'
    lo,hi=band
    disallowed={'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE','NO_VALID_ENTRY_BAND'}
    if row.get('close')!=close or disallowed.intersection(row['reasons']):
        return 'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE'
    return proximity(close,lo,hi,row.get('stop'),row.get('r1'),row.get('atr14'))


def geometry_key(row,asof,raw_sha,expiry):
    keys=('code','band','stop','r1','r2','route','signal_date')
    data={'asof':asof,'raw_sha256':raw_sha,'expiry':expiry,**{k:row.get(k) for k in keys}}
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),
                                     allow_nan=False).encode()).hexdigest()

