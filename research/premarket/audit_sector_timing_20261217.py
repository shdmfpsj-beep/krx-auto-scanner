"""Offline research sidecar. Never authorizes a trade, changes a plan, or downloads data."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

ASOF = '20261217'
RAW_SHA = 'cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'
WEIGHTS = {'chart': 35, 'growth': 25, 'sector': 20, 'turnover': 15, 'relative_strength': 5}
HORIZONS = {'5': 8, '10': 8, '20': 4}
MARKETS = {'KOSPI', 'KOSDAQ'}
# The existing v4 growth overlay and separately audited technical/growth union.
SOURCE_COMMITS = {'growth': '9b1ca5a89d17fab25debe39ed48ca0a25e0b75a4',
                  'join': '356da5a66382aef47c68030f9409bd97fdabd984'}

def score_sector(bundle, row, candidate, day, price_sha, expected_dates):
    """Consumer guard; bundle must first be built from reviewed KRX exports.
    Caller provides the expected 40 XKRX sessions from the verified price archive.
    This verifies linkage and coverage metadata, not the signature of CSV bytes.
    """
    if not bundle:
        return None, 'DATA_PENDING_NO_DATED_BUNDLE'
    p = bundle.get('provenance', {})
    if bundle.get('asof') != day:
        return None, 'DATA_PENDING_STALE_ASOF'
    if (len(expected_dates) != 40 or list(expected_dates) != sorted(set(expected_dates))
            or expected_dates[-1] != day or p.get('dates') != list(expected_dates)):
        return None, 'DATA_PENDING_UNVERIFIED_40_SESSION_COVERAGE'
    if (p.get('sector_screen') != 'KRX Data Marketplace 12025'
            or p.get('official_prices_sha256') != price_sha):
        return None, 'DATA_PENDING_PRICE_OR_ORIGIN_MISMATCH'
    market_daily = p.get('matched_rows_by_day', {})
    if set(market_daily) != set(expected_dates) or any(
            set(v) != MARKETS or any(type(n) is not int or n <= 0 for n in v.values())
            for v in market_daily.values()):
        return None, 'DATA_PENDING_INCOMPLETE_MARKETS'
    sums = p.get('sector_csv_sha256', {})
    if set(sums) != MARKETS or not all(isinstance(x, str) and re.fullmatch('[0-9a-f]{64}', x) for x in sums.values()):
        return None, 'DATA_PENDING_UNVERIFIED_SOURCE_HASH'
    if not row or (row.get('code'), row.get('market')) != (candidate['code'], candidate['market']):
        return None, 'DATA_PENDING_NO_EXACT_SECURITY_MATCH'
    proof = row.get('business_evidence') or {}
    if (row.get('business_basis') != 'KIND_BUSINESS_REVIEWED'
            or not row.get('industry') or not proof.get('business') or not proof.get('source_url')
            or not re.fullmatch(r'\d{14}', str(proof.get('official_receipt') or ''))
            or proof['official_receipt'][:8] >= day):
        return None, 'DATA_PENDING_BUSINESS_LINK'
    peer = row.get('peer_only') or {}
    windows = peer.get('windows', {})
    if (peer.get('coverage') != 'COMPLETE_5_10_20' or any(
            type(windows.get(k, {}).get('leading')) is not bool
            or type(windows[k].get('min_active_peers')) is not int or windows[k]['min_active_peers'] < 8 for k in HORIZONS)):
        return None, 'DATA_PENDING_INSUFFICIENT_PEER_WINDOWS'
    return sum(w for k,w in HORIZONS.items() if windows[k]['leading']), 'RESEARCH_VERIFIED_LINKAGE'

def index(rows):
    by = {}
    for row in rows:
        k = row['code']
        if k in by:
            raise ValueError('duplicate code')
        by[k] = row
    return by

def build(join, growth, observed_at):
    if (join['asof'] != ASOF or growth['asof'] != ASOF or join['source_artifact'] != growth['source_artifact']
            or join['source_artifact'] != 17200497416 or join['weights'] != WEIGHTS or growth['weights'] != WEIGHTS
            or join['source_sha256'] != RAW_SHA or growth['source_sha256'] != RAW_SHA
            or any(x['decision'] != 'HOLD' or x['trade_approved'] is not False or x['delivery_authorized'] is not False for x in (join,growth))):
        raise ValueError('unexpected date, weights, source or authorization')
    t = datetime.fromisoformat(observed_at)
    if t < datetime.fromisoformat('2026-12-18T15:30:00+09:00'):
        raise ValueError('observation before expiry')
    candidates=index(join['rows']); evidence=index(growth['rows'])
    if not set(evidence) <= set(candidates):
        raise ValueError('growth outside union')
    rows=[]
    for code,c in sorted(candidates.items()):
        g=evidence.get(code) or {}; ref=g.get('reference_geometry'); weekly=g.get('weekly') or {}
        if ref:
            hi,lo,stop,r1=map(ref.get,('high','low','stop','r1'))
            if not 0 < stop < lo <= hi < r1 or 20*(hi-stop)>hi:
                raise ValueError('invalid historical geometry')
            if datetime.fromisoformat(ref['expiry'])>t:
                raise ValueError('reference range not expired')
            ref = ref | {'verified_risk_pct':round(100*(hi-stop)/hi,4),
                         'verified_r1_headroom_pct':round(100*(r1-hi)/hi,4)}
            if ref.get('r2') is not None and ref['r2'] <= r1:
                raise ValueError('invalid historical R2')
        sector,sstate=score_sector(None,None,c,ASOF,RAW_SHA,[])
        rows.append(dict(code=code,name=c['name'],scope=c['scope'],market=c['market'],
            growth_score=g.get('score'),financial_receipt=g.get('receipt'),financial_source_url=g.get('source_url'),
            quarter=g.get('quarterly'),score_period=g.get('score_period'),comparative_ytd=g.get('score_basis'),
            business_evidence=g.get('business') or None,sector_score=sector,sector_state=sstate,
            historical_reference=ref,daily=g.get('daily_structure'),completed_week=weekly.get('short_weekly_trend'),
            weekly_filter_applied=False,vcp=(g.get('vcp') or {}).get('state'),rs20_pp=g.get('rs20_pp'),
            turnover_5_vs_prior_5_pct=g.get('last5_turnover_vs_prior5_pct'),
            turnover_lead_verified=g.get('turnover_lead_verified'),technical_diagnostics=g.get('nextgen_reasons'),
            entry=None,stop=None,r1=None,r2=None,trade_approved=False,research_only=True))
    counts=Counter(x['scope'] for x in rows)
    counts.update(growth_document=len(evidence),growth_score_available=sum(x['growth_score'] is not None for x in rows),
        business_evidence_available=sum(x['business_evidence'] is not None for x in rows),
        historical_reference=sum(x['historical_reference'] is not None for x in rows),
        historical_r2=sum((x['historical_reference'] or {}).get('r2') is not None for x in rows),
        latest_close_inside_historical_reference=sum((x['historical_reference'] or {}).get('within_band') is True for x in rows),
        official_sector_scored=0,actionable=0)
    return dict(schema='DOTS_SECTOR_AND_TIMING_SIDECAR_V1',asof=ASOF,observed_at=observed_at,source_sha256=RAW_SHA,
        source_artifact=17200497416,source_commits=SOURCE_COMMITS,weights=WEIGHTS,sector_existing_5_10_20_weights=HORIZONS,
        counts=counts,decision='HOLD',research_only=True,trade_approved=False,delivery_authorized=False,
        sector_20261217='DATA_PENDING',regular_session_certified=False,future_return_5_10_20='UNMEASURED',rows=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('join',type=Path);p.add_argument('growth',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--observed-at',required=True)
    args=p.parse_args()
    doc=build(json.loads(args.join.read_text()),json.loads(args.growth.read_text()),args.observed_at)
    doc['input_sha256']={k:hashlib.sha256(getattr(args,k).read_bytes()).hexdigest() for k in ('join','growth')}
    args.out.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(doc['counts'],ensure_ascii=False))

if __name__=='__main__':main()
