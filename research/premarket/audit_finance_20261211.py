"""Independent no-network cohort audit. Inputs are pinned WORK archives and legacy source."""
import ast, hashlib, json, math, sys, zipfile
from collections import Counter
from pathlib import Path
import re

PINS = {
    '16614986547.zip': '4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7',
    '16614474159.zip': 'fd4efab06b412088dc4010bc91674d2315cd48091104c121265e6fdb396b25be',
    '16614474431.zip': '3955a18616e97d7c7a92ad4e28c7441fbafdd8ee583eaf65f153568214b34c96',
    'pinned_legacy.py': '31a6fe2a9060293ee7d127fa4f57a4811ee6b66c88eba8b116cb7d54ce6c407d',
}
DATE = '20261211'
DEBT = {'interest_bearing_debt_excluding_leases', 'interest_expense'}
REMOVED = DEBT | {'RECENT_LIQUIDITY_MITIGANTS_REVIEW', 'SECTOR_MODEL_REQUIRED',
    'INSURANCE_SPECIAL_MODEL_REQUIRED', 'CONTRACT_RECEIVABLES_AND_UNBILLED_WORK',
    'LOSS_PROVISIONS_AND_ORDER_BACKLOG_QUALITY', 'PF_AND_CONTINGENT_GUARANTEES'}
WARN = {'TWO_ANNUAL_LOSSES_AND_CURRENT_YTD_LOSS', 'EXISTING_LEVERAGE_CEILING_300PCT',
        'RECENT_EXISTING_LEVERAGE_CEILING_300PCT'}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def digest(o, compact=True):
    return sha(json.dumps(o, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':') if compact else None).encode())


def read(z, n):
    return json.loads(z.read(n))


def unique(items, key):
    out = {x[key]: x for x in items}
    assert len(out) == len(items)
    return out


def number(v):
    s = str(v).replace(',', '')
    return int(s) if re.fullmatch(r'-?[0-9]+', s) else None


def account(payload, aid, keys, identity):
    p = identity['params']
    rows = [r for r in payload['list'] if r['account_id'] == aid and r['sj_div'] in (('IS','CIS') if aid in ('ifrs-full_Revenue','dart_OperatingIncomeLoss') else ('BS',))]
    if len(rows) != 1:
        return [None]*len(keys)
    r = rows[0]
    assert (r['rcept_no'],r['corp_code'],r['bsns_year'],r['reprt_code']) == (
        identity['receipt'],p['corp_code'],p['bsns_year'],p['reprt_code'])
    if r.get('currency') != 'KRW':
        return [None]*len(keys)
    if p['reprt_code'] == '11014' and any('3분기' not in r.get(k,'') for k in ('thstrm_nm','frmtrm_q_nm')):
        return [None]*len(keys)
    return [number(r.get(k)) for k in keys]


def q3(slot):
    if not slot:
        return [None]*4,[None]*4
    i=slot['identity']
    assert i['params']['bsns_year']=='2026' and i['params']['reprt_code']=='11014'
    fields=('thstrm_add_amount','frmtrm_add_amount','thstrm_amount','frmtrm_q_amount')
    return tuple(account(slot['payload'],a,fields,i) for a in ('ifrs-full_Revenue','dart_OperatingIncomeLoss'))


def score(revenue, op):
    def compare(x,y,positive=False):
        if x is None or y is None: return None
        return int(x>y and (not positive or x>0))
    a,b,c,d=revenue; e,f,g,h=op
    return [compare(a,b),compare(e,f,True),compare(c,d),compare(g,h,True),
            None if c is None or g is None else int(c>0 and g>0)]


def main(folder):
    for f, pin in PINS.items():
        assert sha((folder/f).read_bytes())==pin, f
    panel, legacy, ultimate=[zipfile.ZipFile(folder/f) for f in list(PINS)[:3]]
    src='krx_live_attempt/'
    hashes={}
    raw={}
    for f in panel.namelist():
        if not re.fullmatch(r'krx_live_attempt/(ksq|stk)_bydd_trd_[0-9]{8}\.json',f): continue
        b=panel.read(f); m=read(panel,f[:-5]+'.meta.json')
        assert m['sha256']==sha(b) and m['asof']==f[-13:-5]
        hashes[Path(f).stem]=sha(b)
        if m['asof']==DATE:
            k=unique(json.loads(b)['OutBlock_1'],'ISU_CD')
            assert not set(raw)&set(k); raw.update(k)
    a=read(ultimate,DATE+'/daily_decision.json')
    assert len(hashes)==120 and len(raw)==2770 and digest(hashes,False)==a['source_sha256']
    for f in ('issuer','financial_input','candidate_decisions','public_statement_evidence','proof'):
        assert read(legacy,'analysis/'+f+'.json')['asof']==a['asof']==DATE
    old=read(legacy,'analysis/issuer.json')
    cohort=unique(old['researched']+old['excluded'],'ticker')
    assert set(cohort)==set(unique(read(legacy,'analysis/financial_input.json')['candidates'],'code'))
    dispositions=unique(read(legacy,'analysis/candidate_decisions.json')['candidates'],'code')
    statement=unique(read(legacy,'analysis/public_statement_evidence.json')['original_statements'],'code')
    ultimate_rows=unique(a['candidate_disposition'],'code')
    assert set(cohort)==set(dispositions)==set(statement)<=set(ultimate_rows)<=set(raw)
    tree=ast.parse((folder/'pinned_legacy.py').read_text())
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='assess')
    ns={'finite':lambda v: isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'pinned_legacy.py','exec'),ns)
    rows=[]
    for c,o in cohort.items():
        assert raw[c]['ISU_NM']==o['name'] and dispositions[c]['financial_verdict']==o['financial_verdict']
        p=statement[c]; risk=o['risk_assessment']; missing=set(risk['mandatory_missing']); hard=set(risk['hard_failures'])
        slots=[p['annual'],p['interim']]
        for key,slot in zip(('annual','interim'),slots):
            if slot:
                i=slot['identity']
                assert i['receipt']==o[key+'_receipt_no'] and i['receipt'][:8]<DATE
                assert i['params']['fs_div']==o['statement_division'] and i['params']['corp_code']==o['corp_code']
                assert digest(slot['payload'])==slot['sha256']==o['decision_basis'][key+'_sha256']
        rv,op=q3(p['interim'])
        if all(slots):
            s=p['annual']
            ks=('thstrm_amount','frmtrm_amount')
            e=account(s['payload'],'ifrs-full_Equity',ks,s['identity'])[0]
            l=account(s['payload'],'ifrs-full_Liabilities',ks,s['identity'])[0]
            y,py=account(s['payload'],'dart_OperatingIncomeLoss',ks,s['identity'])
            assets=account(s['payload'],'ifrs-full_Assets',ks,s['identity'])[0]
            assert (e,l,y,assets)==(o['equity_krw'],o['liabilities_krw'],o['operating_profit_krw'],o['decision_basis']['annual_assets_krw']),c
            assert (y,py)==(o['annual_trend']['operating_profit'],o['annual_trend']['previous_operating_profit']),c
            rs=o['recent_metrics']
            for account_id, key in [('ifrs-full_Equity','equity'),('ifrs-full_Liabilities','liabilities')]:
                v=[number(rr['thstrm_amount']) for rr in p['interim']['payload']['list'] if rr['sj_div']=='BS' and rr['account_id']==account_id]
                assert v==[rs[key]],(c,key,v)
            annual=dict(equity_krw=e,liabilities_krw=l,operating_profit_krw=y,assets_krw=assets,
                        previous_operating_profit_krw=py)
            interim=dict(current_ytd_operating_profit_krw=op[0],previous_ytd_operating_profit_krw=op[1],quality=o['interim_quality'])
            replay=ns['assess'](annual,interim,o['metrics'],o['audit'],risk['sector_profile'],rs)
            replay_missing=set(replay['mandatory_missing'])
            if o['disclosure_version']['attachment_review_required']:
                replay_missing.add('ATTACHMENT_AMENDMENT_CONTENT_REVIEW')
            assert replay_missing==missing and set(replay['hard_failures'])==hard, (c,replay_missing,missing)
            validation='PINNED_LEGACY_REPLAY_WITH_ORIGINAL_PRIMARY_AND_ARCHIVED_NOTE_INPUTS'
        else:
            assert not any(slots) and risk['sector_profile']=='FINANCIAL_SPECIAL_MODEL_REQUIRED'
            assert missing=={'SECTOR_MODEL_REQUIRED','INSURANCE_SPECIAL_MODEL_REQUIRED'} and not hard
            validation='PRE_STATEMENT_SECTOR_GATE_RECONCILED_NO_PRIMARY_RECORDS'
        expected='REJECTED_FINANCIAL_RISK' if hard else 'REVIEW_REQUIRED' if missing else 'QUALIFIED'
        assert expected==o['financial_verdict']
        scores=score(rv,op) if all(slots) else [None]*5
        ur=ultimate_rows[c]
        rows.append(dict(code=c,name=o['name'],old=expected,replay=validation,missing=sorted(missing),hard=sorted(hard),
            debt_only=bool(missing) and missing<=DEBT and not hard,
            removed=sorted(missing&REMOVED),remaining_legacy_required=sorted(missing-REMOVED),
            warnings=sorted(hard&WARN),remaining_hard=sorted(hard-WARN),core_clearance='UNVERIFIED',
            current_official_risks_cleared=False,rather_than_pass='REVIEW_REQUIRED',
            basis=o.get('statement_division'),industry_code=o.get('industry_code'),audit=o.get('audit',{}).get('state'),
            interim_receipt=o.get('interim_receipt_no'), annual_receipt=o.get('annual_receipt_no'),
            growth_reference_points=scores,coverage=sum(v is not None for v in scores),
            points=sum(v or 0 for v in scores) if any(v is not None for v in scores) else None,
            pit_score=None, quarterly_sales=rv[2:],ytd_sales=rv[:2],quarterly_operating_profit=op[2:],
            ytd_operating_profit=op[:2],annual_op=o.get('annual_trend',{}).get('operating_profit'),
            prior_annual_op=o.get('annual_trend',{}).get('previous_operating_profit'),
            debt_ratio=[o.get('liabilities_to_equity_pct'),o.get('latest_liabilities_to_equity_pct')],
            legacy_sector=risk['sector_profile'], ultimate_bucket=ur['bucket'], close=ur['close'],
            band=ur.get('band'), stop=ur.get('stop'), r1=ur.get('r1'),r2=ur.get('r2'),
            entry_quality=ur.get('entry_quality'),weekly_context=ur.get('weekly_context')))
    review=[r for r in rows if r['old']=='REVIEW_REQUIRED']
    count=Counter(v for r in review for v in r['missing'])
    return dict(asof=DATE,raw_set_sha256=a['source_sha256'],source_pins=PINS,old_counts=dict(Counter(r['old'] for r in rows)),
        overlap_counts=dict(count),review_reason_mentions=sum(count.values()),review_unique=len(review),
        debt_only=[r['code'] for r in review if r['debt_only']],
        no_remaining_legacy_requirements=[r['code'] for r in review if not r['remaining_legacy_required']],
        archived_snapshot_is_point_in_time=old['point_in_time_snapshot_verified'],
        score_coverage=dict(Counter(r['coverage'] for r in rows)),rows=rows)


if __name__=='__main__':
    if not __debug__: raise RuntimeError('VALIDATION_REQUIRES_ASSERTIONS')
    print(json.dumps(main(Path(sys.argv[1])),ensure_ascii=False,indent=2))
