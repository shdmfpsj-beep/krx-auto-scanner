# Offline reproduction instructions
# run.zip: GitHub run 49681151131 artifact 16946586066.
# rollover_handoff.json: DOTS commit 5ea648cdfcde1143e57f65a54ef2baa35c70ca01, dots_nextgen_rollover_20261215.json.
# growth_overlay.json: DOTS commit d3a17f43e5b9b520d46a15c5569fe5340fd70b6a, dots_growth_overlay_20261215_v1.json.
# chat_integrated_overlay.py: Chat commit 791ad54e9261fc274cf993a74ef86cf3f9a9a350, research/premarket.
"""Research-only join for the frozen NEXTGEN archive and existing Chat score."""
import hashlib,json,zipfile
from collections import Counter
from pathlib import Path
from chat_integrated_overlay import score
from decimal import Decimal

ASOF='20261215'
SHA='a7bff41a4a46b7c6bfdf4440881331fafa25e95362cb2d1d6ff8ce8a981ed9d7'
def read(p):return json.loads(Path(p).read_text())
def run():
    with Path('run.zip').open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==SHA
    with zipfile.ZipFile('run.zip') as z:
        readzip=lambda n:json.loads(z.read(n))
        prices=readzip('qualified_chart_pool.json')
        execution=readzip('nextgen_execution.json')
    nextgen=read('rollover_handoff.json'); growth=read('growth_overlay.json')
    assert prices['asof']==execution['asof']==nextgen['asof']==growth['asof']==ASOF
    assert nextgen['source_sha256']==SHA and nextgen['source_artifact']==growth['source_artifact']
    source_rows={r['code']:r for r in nextgen['candidates']}
    assert len(source_rows)==len(prices['candidates'])==17
    base=dict(contract=dict(asof=ASOF,trade_approved=False,delivery_authorized=False),rows=[])
    lookup={}
    for p in prices['candidates']:
        key=p['code']; lookup[key]=p
        assert p['trade_approved'] is False and p['close']==source_rows[key]['close']
        base['rows'].append(dict(code=key,name=p['name'],after=source_rows[key]['status'],price_state=p['entry_status'],
          components={'nextgen_raw_score':p['score']},points=p['score'],sector=dict(business_basis=None,peer_only=dict(coverage=None))))
    validated=score(base,prices,growth,ASOF)
    try: score(base,prices,{**growth,'asof':'20261214'},ASOF)
    except ValueError as e: assert str(e)=='growth date mismatch'
    else: raise AssertionError('stale finance accepted')
    try: score(base,{**prices,'candidates':prices['candidates']+[prices['candidates'][0]]},growth,ASOF)
    except ValueError as e: assert str(e)=='duplicate source code'
    else: raise AssertionError('duplicate pool code accepted')
    display=[]
    protected={'DUPLICATE_20D','EXCLUDED_FINANCIAL_RISK_SOURCE'}
    for row in validated['rows']:
        c=row['code']; old=source_rows[c]; p=lookup[c]; mode=old['status']; ref=old['research_reference_band']
        row.update(operating_entry_band=None,trade_approved=False,technical_state=old['technical_state'],
          close=old['close'],financial_verdict=old['financial_verdict'],
          status=mode,research_reference_band=ref,
          rank_eligible=mode not in protected and old['financial_verdict']!='ERROR')
        if ref:
            assert Decimal(str(ref['risk_pct']))<=5 and ref['high']<old['close']
        if not row['rank_eligible']:row['old_rank']=row['new_rank']=None
        display.append(row)
    # Re-rank within equal evidence only, after excluding protected names. Never use this to promote candidates.
    for group in {tuple(r['evidence']) for r in display}:
        rows=[r for r in display if tuple(r['evidence'])==group and r['rank_eligible']]
        for key, field in [('old_points','old_rank'),('points','new_rank')]:
            for i,r in enumerate(sorted(rows,key=lambda r:(-r[key],r['code'])),1):r[field]=i
    assert all(r['new_components']['sector'] is None for r in display)
    assert all(x['approved'] is False and x['entry'] is None and x['stop'] is None for x in validated['outside_pool'])
    scope=nextgen['counts']
    return dict(asof=ASOF,status='SAME_SOURCE_EXISTING_ULTIMATE_SCORE_REPLAY_RESEARCH_ONLY',
      source_run=49681151131,source_artifact=16946586066,source_sha256=SHA,
      score_implementation_commit='791ad54e9261fc274cf993a74ef86cf3f9a9a350',
      weights=validated['weights'],nextgen_market_scope=scope,
      counts=dict(technical_rows=len(display),outside_growth_watches=len(validated['outside_pool']),
        research_band=sum(bool(x['research_reference_band']) for x in display),
        growth_score=sum(x['new_components']['growth'] is not None for x in display),
        sector_score=0,trade_approved=0,rank_shifts=sum(x['old_rank']!=x['new_rank'] for x in display),
        research_disposition=Counter(x['status'] for x in display)),
      caveats=['No dated industry roster or regular-session certification',
       'ULTIMATE here is a scoring and independent-WATCH overlay on the frozen NEXTGEN universe, not a separate whole-market technical replay',
       'Original operational run ERROR is preserved; no runtime replay or promotion'],
      original_operating_status=nextgen['original_operating_status'], trade_approved=False, delivery_authorized=False,
      sector_asof_verified=False, regular_session_certified=False,
      rows=display,outside_pool=validated['outside_pool'])
if __name__=='__main__':
    print(json.dumps(run(),ensure_ascii=False,indent=2))
