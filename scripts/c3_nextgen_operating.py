"""NG adapter through existing source, financial approval and delivery contracts.

No network transport, reservations, receipts or holding-plan updates live here.
Every approval boundary reproduces technical rows from the original 60 candles.
"""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import hashlib
import io
import json
import zipfile

from c3_nextgen_engine import analyze_market, analyze_symbol, VERSION, PATTERN_ORDER
from c3_nextgen_adapter import map_candidate
from c3_nextgen_shadow import normalize_payloads
from c3_source_archive import archive_payloads

SCHEMA = 'C3_NEXTGEN_OPERATING_V2'


def candidate(a, expiry):
    if not a['opportunity_scope'] or not a['structure']['latest']['protected_low_active']:
        return None
    p = a.get('representative_plan')
    row = map_candidate(a, expiry) if a['formal_scope_candidate'] else None
    if row is None and not a['structure_watch_candidate']:
        return None
    if row is None:
        # Waiting structure has no executable range. A diagnostic stop is not
        # published as a buy plan and cannot satisfy valid_entry().
        if p and (a['metrics']['close']-p['support']['high'])/a['metrics']['close'] > .05:
            return None
        m = a['metrics']
        row = dict(code=a['code'], name=a['name'], market=a['market'],
            close=m['close'], asof_close=m['close'], score=m['score'],
            opportunity_score=m['score'], composite_score=m['score'],
            entry_low=None, entry_high=None, stop_ref=None, r1_ref=None, r2_ref=None,
            risk_pct=None, status='WATCH', entry_status='WATCH', geometry_validated=False,
            bars=a['bars'], ma5=m['ma5'], ma20=m['ma20'], ma60=m['ma60'], atr14=m['atr14'],
            volume=a['bars'][-1]['volume'], support=None, pivot_support=None,
            rvol=m['rvol'], rs20pp=m['rs']*100, return20_pct=m['r20']*100,
            entry_valid_until=expiry, rejection_reasons=a['reasons'],
            pattern=p['pattern'] if p else None, plan_id=p['plan_id'] if p else None)
    row.update(nextgen_schema=SCHEMA, algorithm_version=VERSION,
        source_id=p['original_plan']['source_id'] if p else a.get('source_id'),
        market_benchmark=a['metrics']['r20']-a['metrics']['rs'],
        structure_state=a['structure']['latest']['direction'],
        structure_watch_verified=a['structure_watch_candidate'],
        support_structure=deepcopy(p['support']) if p else None,
        confirmed_pivots=[p for p in a['structure']['pivots'] if p['available_from']<=59],
        hypothesis=p['hypothesis'] if p else 'WAIT_FOR_CONFIRMED_SUPPORT_AND_RECOVERY',
        diagnostic_reasons=a['reasons'], shadow_only=False,
        trade_approved=False, holding_inferred=False)
    if not row['geometry_validated']:
        row['plan_id']=None
        if p and any(reason in p['reasons'] for reason in (
                'PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER','SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER',
                'SUPPORT_EVIDENCE_OUTSIDE_CONFIRMED_WINDOW')):
            row.update(support_structure=None,hypothesis='WAIT_FOR_NEW_CONFIRMED_SUPPORT_AND_RECOVERY',pattern=None)
    row['resistance_structures']=[z for z in a['confirmed_resistance_candidates']
        if z['active'] and z['high']>=a['metrics']['close']][:2]
    if p and row['geometry_validated']:
        original=deepcopy(p['original_plan'])
        original.update(selection_is_shadow_only=False,first_selected_date=a['asof'])
        row['original_plan']=original
        from c3_nextgen_structure import identifier
        row['plan_id']='NG:'+identifier(original)
    return row


def priority(row):
    support = row.get('support_structure') or {}
    roles = {'PROTECTED_HL':0,'BOS_RETEST':1,'PIVOT_CLUSTER':2,'RECENT_PIVOT':3,'COMPRESSION_BOX':4}
    state=row.get('entry_status',row.get('status'))
    return (0 if state=='ENTRY_READY' else 1 if state=='NEAR_ENTRY' else 2,
            0 if row.get('geometry_validated') else 1,
            PATTERN_ORDER.get(row.get('pattern'), 9), roles.get(support.get('role'),9),
            -float(row.get('rs20pp') or 0), -float(row.get('score') or 0), row['code'])


def initial_plan_payload(selected):
    """Append initial plans to the NEW create-only reservation, never a holding."""
    from c3_nextgen_structure import identifier
    result={}
    for row in selected:
        if row.get('algorithm_version')!=VERSION:continue
        original=row.get('original_plan')
        if (not original or row.get('plan_id')!='NG:'+identifier(original)
            or original.get('code')!=row['code'] or original.get('holding_inferred') is not False
            or original.get('algorithm_version')!=VERSION or not original.get('first_selected_date')
            or not original.get('source_id') or original.get('source_id')!=row.get('source_id')
            or original.get('selection_is_shadow_only') is not False
            or any(original.get(old)!=row.get(new) for old,new in (
                ('initial_entry_low','entry_low'),('initial_entry_high','entry_high'),
                ('initial_structural_stop','stop_ref')))):
            raise ValueError('NG_INITIAL_PLAN_IDENTITY_MISMATCH')
        result[row['code']]=dict(plan_id=row['plan_id'],plan=deepcopy(original))
    return result


def build(series, source_id, expiry, blocked=()):
    analyses = analyze_market(series, source_id)
    rows = [candidate(a, expiry) for a in analyses if a['code'] not in blocked]
    rows = sorted([r for r in rows if r is not None], key=priority)
    for r in rows:
        r['source_id'] = source_id
    asof = series[0]['bars'][-1]['date']
    summary = dict(asof=asof, valid_data_symbols=len(analyses),
        market_structure_candidates=sum(a['structure']['latest']['protected_low_active'] for a in analyses),
        pattern_symbols=sum(bool(a['representative_plan']) for a in analyses),
        executable_price_candidates=sum(r['geometry_validated'] for r in rows),
        states=dict(Counter(r['entry_status'] for r in rows)),
        structure_watch_pending=sum(not r['geometry_validated'] for r in rows),
        reason_counts=dict(Counter(x for a in analyses for x in a['reasons'])),
        legacy_technical_candidates=sum(a['legacy_policy_candidate'] for a in analyses))
    envelope = dict(schema=SCHEMA, asof=asof, entry_valid_until=expiry,
                    algorithm_version=VERSION, source_id=source_id, candidates=rows)
    return envelope, analyses, summary


def attach_and_verify(geometry, pool):
    if any(geometry.get(k)!=pool.get(k) for k in ('schema','asof','source_id','entry_valid_until')):
        raise ValueError('NG_OPERATING_SOURCE_IDENTITY_MISMATCH')
    sources={r['code']:r for r in pool['candidates']}
    if len(sources)!=len(pool['candidates']) or len({r['code'] for r in geometry['candidates']})!=len(geometry['candidates']):
        raise ValueError('NG_OPERATING_DUPLICATE_ISSUER')
    result=deepcopy(geometry)
    for row in result['candidates']:
        original=sources[row['code']]
        a=analyze_symbol(original['bars'],row['market'],row['code'],row['name'],
            original['market_benchmark'],geometry['source_id'])
        expected=candidate(a,geometry['entry_valid_until'])
        if expected is None:raise ValueError('NG_OPERATING_CANDIDATE_NOT_REPRODUCIBLE')
        expected['source_id']=geometry['source_id']
        for key,value in expected.items():
            if row.get(key)!=value or original.get(key)!=value:
                raise ValueError('NG_OPERATING_RECOMPUTATION_MISMATCH_'+key)
        row['nextgen_recomputed']=True
    return result


def prepare(root, mode='LEGACY'):
    root=Path(root)
    if mode=='LEGACY':return {'mode':mode,'changed':False}
    if mode!='NEXTGEN':raise ValueError('NG_UNKNOWN_OPERATING_MODE')
    receipt=json.loads((root/'receipt.json').read_text())
    if receipt.get('stage')!='TECHNICAL_PREVIEW_COMPLETE':
        raise ValueError('NG_SOURCE_COLLECTION_NOT_COMPLETE')
    # Reuse the same archive verifier on captured immutable raw files. Derived
    # candidate CSVs are never source inputs, and no additional API is called.
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('receipt.json',json.dumps(receipt))
        for f in sorted((root/'krx_source').glob('*.json')):
            z.write(f,'krx_source/'+f.name)
    binary=stream.getvalue();sha=hashlib.sha256(binary).hexdigest()
    payloads,_,verification=archive_payloads(binary,sha,receipt['asof'])
    days=sorted({d for d,e in payloads});series,invalid,latest,_=normalize_payloads(payloads,days)
    # A stable ID identifies raw payload hashes, independent of ZIP timestamps.
    source_id=hashlib.sha256(''.join(hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted((root/'krx_source').glob('*.json'))).encode()).hexdigest()
    envelope,analyses,summary=build(series,source_id,receipt['entry_valid_until'])
    snapshot=root/'legacy_technical_snapshot';snapshot.mkdir(exist_ok=False)
    for name in ('entry_geometry_audit','qualified_chart_pool'):
        (snapshot/(name+'.json')).write_bytes((root/(name+'.json')).read_bytes())
    for name in ('entry_geometry_audit','qualified_chart_pool'):
        (root/(name+'.json')).write_text(json.dumps(envelope,ensure_ascii=False,allow_nan=False))
    summary.update(raw_market_symbols=len(latest),session_count=60,source_verification=verification)
    (root/'nextgen_execution.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    with (root/'nextgen_full_market.jsonl').open('x') as f:
        for a in analyses:
            f.write(json.dumps({k:v for k,v in a.items() if k!='bars'},ensure_ascii=False)+'\n')
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--mode',choices=['LEGACY','NEXTGEN'],default='LEGACY')
    args=p.parse_args();print(json.dumps(prepare(args.root,args.mode),ensure_ascii=False))
