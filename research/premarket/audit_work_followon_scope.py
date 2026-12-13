"""Offline validation against a supplied WORK checkout; synthetic only, no sender."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def check():
    from work_krx_evidence import market_documents, business_match
    from work_krx_provenance import FIELDS
    asof, ticker, pin = '20261211', '000001', 'a'*64
    cutoff = datetime.fromisoformat('2026-12-13T12:55:00+09:00')
    expiry = '2026-12-14T15:30:00+09:00'
    raw = {ticker: ('KOSPI', 100), '000002': ('KOSDAQ', 200)}
    ohlc = {c: dict.fromkeys(FIELDS, v) for c, (_, v) in raw.items()}
    with TemporaryDirectory() as td:
        p = Path(td)
        def put(b):
            sha = sha256(b).hexdigest()
            (p/sha).write_bytes(b)
            return sha

        session = dict(asof=asof, kind='session', basis='KRX_REGULAR_OHLC',
                       rows={c: dict(market=m, open=v, high=v, low=v, close=v) for c,(m,v) in raw.items()})
        rights = dict(asof=asof, kind='rights', basis='KRX_EFFECTIVE_CORPORATE_ACTIONS',
                      rows={c:dict(market=m,status='NO_EVENT',revision_chain_complete=True) for c,(m,_) in raw.items()},
                      effective_from='2026-12-10T00:00:00+09:00', effective_through=expiry,
                      known_at='2026-12-12T08:00:00+09:00',
                      original_sha256=put(b'not an exchange original'),
                      revision_index_sha256=put(b'not a revision index'))
        def run(s,r):
            info = dict(asof=asof,price_set=pin)
            for key,d in [('session',s),('rights',r)]:
                b=json.dumps(d).encode()
                (p/(key+'.json')).write_bytes(b)
                info[key]=dict(asof=asof, market_scope=['KOSPI','KOSDAQ'], complete=True,
                               url='https://data.krx.co.kr/synthetic',observed_at='2026-12-12T09:00:00+09:00',
                               sha256=sha256(b).hexdigest())
            (p/'manifest.json').write_text(json.dumps(info))
            return market_documents(p,asof,pin,raw,cutoff,ohlc=ohlc,dates=['20261210',asof],expiry=expiry)
        clean=run(session,rights)
        old_session=dict(session,basis='KRX_REGULAR_CLOSE',rows={c:dict(market=m,close=v) for c,(m,v) in raw.items()})
        old_rights={k:v for k,v in rights.items() if k not in ('effective_from','effective_through','known_at')}
        rejected=run(old_session,old_rights)
        wrong=run(dict(session,rows=session['rows']|{ticker:dict(session['rows'][ticker],high=101)}),rights)
        local=run(session,dict(rights,rows=rights['rows']|{ticker:dict(rights['rows'][ticker],revision_chain_complete=False)}))
        business=dict(code=ticker,industry='test',major_products='fixture',
                      source='KIND_OFFICIAL_PRIMARY_BUSINESS',asof=asof,url='https://kind.krx.co.kr/synthetic',
                      document_sha256=rights['original_sha256'],business_match=True,
                      effective_at='2026-12-11T00:00:00+09:00',
                      published_at='2026-12-11T10:00:00+09:00',observed_at='2026-12-12T10:00:00+09:00')
        checks=dict(close_only_blocked=not rejected['session'],
                    missing_effective_range_blocked=not rejected['rights'],
                    wrong_high_blocked=not wrong['session'],
                    single_issuer_chain_isolated=local['rights'] and local['unresolved']==[ticker],
                    rights_hashes_not_semantically_bound=clean['rights'] and not clean['unresolved'],
                    unrelated_business_bytes_still_accepted=business_match(ticker,business,'test',asof,p,cutoff))
    return checks


if __name__ == '__main__':
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    print(json.dumps(check(),indent=2))
