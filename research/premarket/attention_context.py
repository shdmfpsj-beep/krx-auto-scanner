#!/usr/bin/env python3
"""Historical NEXTGEN read-only attention context. Neither selection nor delivery."""
import argparse
from copy import deepcopy
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

from scanner import CODE, digest_check, load_archives

SCHEMA = 'NEXTGEN_OBSERVED_ATTENTION_SIDECAR_V1'
MOVE_MIN = 10
SHARE_MULTIPLE_MIN = 1.2
LEADER_PERCENTILE_MIN = 90
LIQUIDITY_RESEARCH_FLOOR = 2_000_000_000


def metrics_for_date(frame, calendar, asof):
    if asof not in calendar or calendar.index(asof) < 24:
        raise ValueError('NEEDS_25_SESSIONS_THROUGH_ASOF')
    days = calendar[calendar.index(asof)-24:calendar.index(asof)+1]
    x = frame[frame.day.isin(days)].copy()
    if x.duplicated(['day','code']).any() or (x.turn<=0).any():
        raise ValueError('PRICE_PANEL_NOT_UNIQUE_OR_POSITIVE')
    # Denominator includes all valid observed rows, not just rank-eligible names.
    totals=x.groupby(['market','day']).turn.transform('sum')
    x['share'] = x.turn/totals
    x['rank_pct'] = x.groupby(['market','day']).share.rank(method='average',pct=True)*100
    x=x.sort_values(['market','code','day'])
    g=x.groupby(['market','code'],sort=False)
    # Require 25 consecutive observations in the same market; no rolling across missing bars.
    x['complete'] = g.day.transform('count').eq(25)
    x['recent_share'] = g.share.transform(lambda s:s.rolling(5).median())
    x['prior_median_turnover'] = g.turn.transform(lambda s:s.shift(5).rolling(20).median())
    x['baseline_share'] = g.share.transform(lambda s:s.shift(5).rolling(20).median())
    x['prior_rank'] = g.rank_pct.shift(5)
    x['return5'] = (x.c/g.c.shift(5)-1)*100
    prior_c = g.c.shift(1)
    bad = ((100*(x.c/prior_c-1)-x.change).abs()>.08) | x.shares.ne(g.shares.shift(1))
    # The first observation has no prior bar inside the window and is not a checkable step.
    x['bad_step'] = (bad & prior_c.notna()).groupby([x.market,x.code]).transform('any')
    final=x[x.day==asof].copy()
    reputable=final.complete & ~final.bad_step
    med=final[reputable].groupby('market').return5.median()
    lookup={}
    for r in final.itertuples(index=False):
        neutral={'data':'MISSING_CONSECUTIVE_OR_COMPARABLE_HISTORY'}
        if r.complete and not r.bad_step and r.market in med:
            multiple=r.recent_share/r.baseline_share
            delta=r.rank_pct-r.prior_rank
            if r.change>=5 or r.return5>=12:
                flag='PRICE_ALREADY_EXPANDED'
            elif multiple>=SHARE_MULTIPLE_MIN and delta>=MOVE_MIN:
                flag='OBSERVED_ATTENTION_PICKUP'
            elif (multiple>=SHARE_MULTIPLE_MIN and r.prior_rank>=LEADER_PERCENTILE_MIN
                  and r.rank_pct>=LEADER_PERCENTILE_MIN):
                # A top-ranked incumbent cannot rise ten percentile points.
                flag='OBSERVED_LEADER_SHARE_PICKUP'
            else:
                flag='NO_PICKUP_BY_RESEARCH_RULE'
            neutral={'data':'OBSERVED','flag':flag, 'market_share_pct_today':round(100*r.share,6),
                     'market_share_5d_vs_prior20_multiple':round(multiple,4),
                     'turnover_rank_percentile':round(r.rank_pct,2),
                     'prior20_median_daily_turnover_krw':int(r.prior_median_turnover),
                     'turnover_rank_move_5d_pp':round(delta,2),
                     'return_5d_pct':round(r.return5,3),
                     'return_5d_vs_observed_market_median_pp':round(r.return5-med[r.market],3),
                     'investor_flow_status':'NOT_INFERRED_FROM_TURNOVER'}
        lookup[r.code]=(r.market,int(r.c),neutral)
    return lookup


def indexed(rows):
    by_code={}
    for row in rows:
        code=str(row['code'])
        if not CODE.fullmatch(code) or code in by_code:
            raise ValueError('DUPLICATE_OR_INVALID_NATIVE_CODE')
        by_code[code]=row
    return by_code


def join_native(asof, lookup, pool, decisions):
    if pool.get('asof')!=asof or (decisions is not None and decisions.get('asof')!=asof):
        raise ValueError('NATIVE_ASOF_MISMATCH')
    pools=indexed(pool['candidates'])
    dec=indexed(decisions['candidates']) if decisions is not None else {}
    if not set(dec)<=set(pools):
        raise ValueError('DECISION_OUTSIDE_NATIVE_POOL')
    out=[]
    for code, row in pools.items():
        if code not in lookup:
            raise ValueError('NATIVE_PRICE_NOT_IN_ARCHIVE')
        market, close, observation=lookup[code]
        if (market!=row.get('market') or close!=row.get('close') or
                (code in dec and 'market' in dec[code] and dec[code]['market']!=market)):
            raise ValueError('NATIVE_MARKET_OR_CLOSE_MISMATCH')
        plan_fields=('entry_low','entry_high','stop_ref','r1_ref','r2_ref','risk_pct',
                     'entry_status','entry_valid_until','geometry_validated','plan_id','pattern','original_plan')
        decision_fields=('status','financial_verdict','top5','reasons')
        out.append({'code':code,'market':market,'close':close,'record_source':'ARCHIVED_NEXTGEN',
                    'attention_context':deepcopy(observation),
            'archived_native_price_fields':{key:deepcopy(row[key]) for key in plan_fields if key in row},
            'archived_native_decision':({key:deepcopy(dec[code][key]) for key in decision_fields
                                        if key in dec[code]} if code in dec else None),
            'decision_evidence':'ARCHIVED' if code in dec else 'MISSING_NOT_FINANCIAL_FAIL'})
    return out


def append_market_observations(rows, table):
    # One record per code. New names are research observations only, never native WATCH/TOP5.
    existing = {r['code'] for r in rows}
    extra=[]
    for code,(market,close,o) in sorted(table.items()):
        if (code not in existing and o.get('flag') in ('OBSERVED_ATTENTION_PICKUP','OBSERVED_LEADER_SHARE_PICKUP')
                and o['prior20_median_daily_turnover_krw']>=LIQUIDITY_RESEARCH_FLOOR):
            extra.append({'code':code,'market':market,'close':close,
                'record_source':'ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE',
                'attention_context':deepcopy(o),'archived_native_price_fields':None,
                'archived_native_decision':None,'decision_evidence':'NO_NATIVE_CANDIDATE'})
    return rows+extra


def run(asof, price_sources, native_zip, native_sha):
    df,calendar,_,provenance=load_archives(price_sources)
    return from_price_panel(asof, df, calendar, provenance, native_zip, native_sha)


def from_price_panel(asof, df, calendar, provenance, native_zip, native_sha):
    table=metrics_for_date(df,calendar,asof)
    digest=digest_check(native_zip,native_sha)
    with ZipFile(native_zip) as z:
        if 'nextgen_full_market.jsonl' not in z.namelist() or len(set(z.namelist()))!=len(z.namelist()):
            raise ValueError('NEEDS_UNIQUE_NATIVE_NEXTGEN_ARCHIVE')
        pool=json.loads(z.read('qualified_chart_pool.json'))
        decisions=json.loads(z.read('candidate_decisions.json')) if 'candidate_decisions.json' in z.namelist() else None
    rows=join_native(asof,table,pool,decisions)
    return {'schema':SCHEMA,'purpose':'RESEARCH_ONLY_NOT_RECOMMENDATION',
            'asof':asof,'order_enabled':False,'delivery_enabled':False,
            'selection_modified':False,'inputs':provenance,'native_sha256':digest,
            'attention_observation_counts':dict(Counter(o.get('flag',o['data']) for _,_,o in table.values())),
            'rows':append_market_observations(rows,table)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',action='append',required=True,nargs=2)
    p.add_argument('--native',required=True,nargs=2)
    p.add_argument('--asof',required=True)
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    result=run(a.asof,[(Path(f),h) for f,h in a.archive],Path(a.native[0]),a.native[1])
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
