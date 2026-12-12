"""Read-only exact 12/11 WORK selection audit. Requires pinned raw/WORK result ZIPs."""
import hashlib
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ASOF = '20261211'
PINS = ('4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7',
        '95f05c888142f22a1cabc1a31ca817de03e5dc9cfadc92f1137a23da94a8b644')
PRIORITY = ('473980','439260','011210','039130')
READY = ('ENTRY_READY','NEAR_ENTRY')
MARKET_UNKNOWN = 'MARKET_OR_DUPLICATE_SCOPE_UNVERIFIED'


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def zjson(z, path):
    return json.loads(z.read(path))


def audit(prices, result):
    if not __debug__:
        raise RuntimeError('VALIDATION_REQUIRES_ASSERTIONS')
    for f, expected in zip((prices,result),PINS):
        if sha(f.read_bytes()) != expected:
            raise ValueError('ARCHIVE_DIGEST_MISMATCH')
    market = {}
    digests = {}
    with ZipFile(prices) as z:
        for n in z.namelist():
            m = re.fullmatch(r'krx_live_attempt/(stk|ksq)_bydd_trd_([0-9]{8})\.json',n)
            if not m:
                continue
            board, day = m.groups()
            b=z.read(n); key=Path(n).stem
            meta=zjson(z,n[:-5]+'.meta.json')
            digests[key]=sha(b)
            assert meta['asof']==day and meta['sha256']==digests[key]
            rows=json.loads(b)['OutBlock_1']
            assert len(rows)==meta['rows']
            cohort=market.setdefault(day,{})
            for row in rows:
                code=row['ISU_CD']
                assert row['BAS_DD']==day and code not in cohort
                cohort[code]=(board,row)
    source=sha(json.dumps(digests,sort_keys=True).encode())
    with ZipFile(result) as z:
        d=zjson(z,ASOF+'/daily_decision.json')
        status=zjson(z,ASOF+'/session_integrity.json')
        delivery=zjson(z,ASOF+'/ultimate_delivery.json')
    assert source==d['source_sha256']==status['source_sha256']==delivery['source_sha256']
    assert d['asof']==status['asof']==delivery['asof']==ASOF and len(market)==60 and len(digests)==120
    assert delivery['trade_approved'] is False and delivery['telegram_sends']==0
    cur=market[ASOF]
    assert len(cur)==d['market']==2770 and d['signal_active']
    rows=d['candidate_disposition']
    for r in rows:
        x=cur[r['code']][1]
        assert r['name']==x['ISU_NM'] and r['close']==int(x['TDD_CLSPRC'])
    no_name_industry=Counter((board,'EMPTY' if not r.get('SECT_TP_NM','').strip() else 'PRESENT')
                             for board,r in cur.values())
    candidates=[r for r in rows if r['price_state'] in READY]
    # Count only, don't mutate a proof bit or reclassify a security.
    evidence_only=[r for r in candidates if not r['veto_reasons'] and
                   r['technical_reasons']==[MARKET_UNKNOWN] and r['core_risk_reasons']]
    horizon={};dates=sorted(market)
    def turnover(window, code=None):
        return sum(int(r['ACC_TRDVAL']) for day in window for k, (_,r) in day.items()
                   if code is None or k==code)
    for n in (5,10,20):
        # Price proxy only: same board, valid traded bars, no share-count change throughout.
        tail=[market[v] for v in dates[-n-1:]]
        benchmark={}
        for code,(b,r) in cur.items():
            items=[rng.get(code) for rng in tail]
            if not all(it and it[0]==b for it in items):
                continue
            rr=[it[1] for it in items]
            if not all(int(x['TDD_OPNPRC'])>0 and int(x['TDD_CLSPRC'])>0 and
                       int(x['ACC_TRDVOL'])>0 and int(x['LIST_SHRS'])>0 for x in rr):
                continue
            if len({x['LIST_SHRS'] for x in rr})!=1:
                continue
            ret=100*(int(rr[-1]['TDD_CLSPRC'])/int(rr[0]['TDD_CLSPRC'])-1)
            benchmark[code]=ret
        median=statistics.median(benchmark.values())
        recent=tail[1:]; prior=[market[v] for v in dates[-2*n:-n]]
        market_turn=turnover(recent); prior_market_turn=turnover(prior)
        assert market_turn>0 and prior_market_turn>0
        def issuer(c):
            if c not in benchmark: return None
            part=turnover(recent,c)/market_turn
            prior_part=turnover(prior,c)/prior_market_turn
            return dict(return_pct=round(benchmark[c],2),market_relative_pp=round(benchmark[c]-median,2),
                        turnover_market_share_bp=round(10000*part,3),
                        turnover_market_share_change_bp=round(10000*(part-prior_part),3))
        horizon[n]=dict(comparable=len(benchmark),market_median_pct=round(median,2),
            market_breadth_positive_pct=round(100*sum(v>0 for v in benchmark.values())/len(benchmark),2),
            sample={c:issuer(c) for c in PRIORITY},
            caveat='PRICE_PROXY_ONLY_RIGHTS_AND_SECTOR_UNVERIFIED')
    return dict(asof=ASOF,source_sha256=source,decision=d['decision'],global_proof=d['proof'],
        signal_active=d['signal_active'],value_semantics='PRICE_KRW; TURNOVER_IS_NOT_NET_FLOW',
        no_send=True,counts=d['disposition_counts'],price_states=dict(Counter(r['price_state'] for r in rows)),
        risk_reasons=dict(Counter(v for r in rows for v in r['core_risk_reasons'])),
        core_pass_count=sum(r['core_pass'] is True for r in rows),
        duplicate_clear_count=sum(r['duplicate_clear_20d'] is True for r in rows),
        sector_points_available=sum(r['research_score']['components']['sector'] is not None for r in rows),
        affiliation_field_counts={'/'.join(k):v for k,v in no_name_industry.items()},
        point_in_time_finance_count=sum(r['work_finance']['point_in_time_snapshot_verified'] is True for r in rows),
        technically_ready=[dict(code=r['code'],name=r['name'],state=r['price_state'],veto=r['veto_reasons']) for r in candidates],
        ready_except_evidence=[r['code'] for r in evidence_only],
        market_price_proxy=horizon)

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1]),Path(sys.argv[2])),ensure_ascii=False,indent=2))
