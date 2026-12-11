"""Research-only issuer checkpointing around the unchanged pinned DART bridge.

Resume is a replay of recorded observations, not fresh financial certification.
Cache public results and independently verifiable, receipt-bound public statement witnesses only. Never cache credentials or raw document caches.
"""
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from time import monotonic
from zoneinfo import ZoneInfo

MODEL = 'BALANCED_QUALITY_TIMING_V1'
POLICY = 'INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2'
PIN = 'd61f0912dba95361e2ab8a04149a0114b6c8c1d9'
SHARED_API = {'010','011','012','020','800','900','901'}
STATES = ('QUALIFIED','REJECTED_FINANCIAL_RISK','REVIEW_REQUIRED','ERROR')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    tmp.replace(path)


def identity(receipt, day):
    return dict(schema='WORK_DART_RESUME_V1', pin=PIN, model=MODEL, policy=POLICY,
                observed_day=day, receipt_sha256=digest(receipt))


def validate(result, code, receipt, day):
    if (result.get('asof') != receipt['asof'] or result.get('model') != MODEL or
        result.get('trade_approved') is not False or result.get('aggregate_policy') != POLICY or
        result.get('request_scope') != receipt['request_scope'] or
        result.get('financial_observed_on') != day):
        raise ValueError('ISSUER_RESULT_IDENTITY_MISMATCH')
    rows = result['researched'] + result['excluded']
    if result.get('error'):
        if rows: raise ValueError('SHARED_ERROR_WITH_ISSUER_RESULT')
        return None
    if len(rows) != 1 or rows[0].get('ticker') != code or rows[0].get('financial_model') != MODEL:
        raise ValueError('ISSUER_COVERAGE_MISMATCH')
    row = rows[0]
    if row.get('financial_verdict') not in STATES:
        raise ValueError('ISSUER_VERDICT_MISMATCH')
    if (row.get('financial_risk_gate_pass') is True) != (row.get('financial_verdict') == 'QUALIFIED'):
        raise ValueError('ISSUER_GATE_MISMATCH')
    if bool(result['researched']) != (row.get('financial_verdict') == 'QUALIFIED'):
        raise ValueError('ISSUER_BUCKET_MISMATCH')
    for field in ('filing_date','interim_filing_date'):
        if row.get(field):
            received = datetime.strptime(row[field], '%Y-%m-%d').strftime('%Y%m%d')
            if received > receipt['asof']:
                raise ValueError('ISSUER_FUTURE_FILING')
    return row


def shared(row):
    return (any(str(e.get('api_status')) in SHARED_API or e.get('http_status') in (401,403,429)
                for e in row.get('source_observations', [])) or
            row.get('financial_evidence_state') == 'VALIDATION_ERROR' or
            any(x in str(row.get('error','')) for x in ('INTEGRITY','CORRUPT','MISMATCH','FUTURE')))


def reusable(row, asof):
    # Reuse observations with an actual completed public result only.
    from c3_top5_financial_selection import classify
    basis = row.get('decision_basis', {})
    if basis.get('source_validated') is not True or any(
        not re.fullmatch(r'[a-f0-9]{64}',str(basis.get(k,''))) for k in ('annual_sha256','interim_sha256')):
        return False
    for receipt_key, date_key in (('annual_receipt_no','filing_date'),('interim_receipt_no','interim_filing_date')):
        number = str(row.get(receipt_key,''))
        if not re.fullmatch(r'\d{14}',number) or number[:8] != str(row.get(date_key,'')).replace('-',''):
            return False
    return (not shared(row) and not row.get('error') and
        classify(row, asof) in ('QUALIFIED_BASIC_FINANCIAL_RISK','REJECTED_FINANCIAL_RISK'))


def unavailable(stock, reason):
    return dict(ticker=stock['code'], name=stock.get('name',''), financial_model=MODEL,
                financial_verdict='ERROR', financial_decision='ERROR',
                financial_evidence_state='API_ERROR', financial_evidence_complete=False,
                financial_risk_gate_pass=False, exclusion_reasons=[], error=reason,
                source_observations=[])


def collect(receipt, root, checkpoint, env, bridge, *, timeout=90, budget=1080,
            clock=monotonic, execute=subprocess.run, day=None):
    day = day or datetime.now(ZoneInfo('Asia/Seoul')).date().isoformat()
    ident = identity(receipt, day)
    folder = checkpoint / digest(ident)
    folder.mkdir(parents=True, exist_ok=True)
    root.mkdir(parents=True, exist_ok=True)
    codes = [c['code'] for c in receipt['candidates']]
    if len(set(codes)) != len(codes) or any(not re.fullmatch(r'[A-Z0-9]{6}',c) for c in codes):
        raise ValueError('INVALID_COHORT')
    start = clock()
    rows, diagnostics = [], []
    halted = None
    for stock in receipt['candidates']:
        code = stock['code']
        stamp = folder/(code+'.json')
        state = 'FETCH'
        row = None
        stamp_result = None
        # Completed same-date observations are replayed with their original metadata.
        # Never reuse incomplete rows, a different cohort, another date or code revision.
        if stamp.is_file():
            try:
                envelope = json.loads(stamp.read_text())
                if envelope['identity'] != ident or envelope['sha256'] != digest(envelope['result']):
                    raise ValueError('CHECKPOINT_INTEGRITY')
                candidate = validate(envelope['result'], code, receipt, day)
                if candidate is not None and reusable(candidate, receipt['asof']):
                    row, state = candidate, 'REUSED_OBSERVATION'
            except (OSError, ValueError, KeyError, TypeError):
                halted = 'FINANCIAL_CHECKPOINT_INTEGRITY_ERROR'
        remaining = budget - (clock()-start)
        if row is None and (halted or remaining < 2):
            row, state = unavailable(stock, halted or 'FINANCIAL_BUDGET_EXHAUSTED'), 'DEFERRED'
        if row is None:
            inp, dst = root/(code+'.input.json'), root/(code+'.result.json')
            atomic(inp, {**receipt,'candidates':[stock]})
            dst.unlink(missing_ok=True)
            try:
                # Output is intentionally suppressed: unexpected exceptions can contain authenticated URLs.
                proc = execute([sys.executable, str(bridge), '--model','balanced','--receipt',str(inp),
                    '--out',str(dst),'--cache',str(root/'local_public_snapshot_cache')],
                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=min(timeout, remaining))
                if proc.returncode or not dst.is_file():
                    row, state = unavailable(stock,'FINANCIAL_BRIDGE_PROCESS_FAILED'), 'ERROR'
                else:
                    result = json.loads(dst.read_text())
                    row = validate(result, code, receipt, day)
                    if row is None:
                        halted = 'FINANCIAL_SHARED_COLLECTION_ERROR'
                        row, state = unavailable(stock, halted), 'ERROR'
                    elif shared(row):
                        halted = 'FINANCIAL_SHARED_EVIDENCE_ERROR'
                    if row is not None and reusable(row,receipt['asof']):
                        stamp_result = result
            except subprocess.TimeoutExpired:
                row, state = unavailable(stock,'FINANCIAL_ISSUER_TIMEOUT'), 'TIMEOUT'
            except (OSError, ValueError, KeyError,TypeError):
                halted = 'FINANCIAL_RESULT_INTEGRITY_ERROR'
                row,state = unavailable(stock,halted),'ERROR'
        # Keep public statement records separately from verdict checkpoint and
        # native cache; a reused issuer has no native observations on the new runner.
        from work_krx_public_evidence import preserve
        from datetime import timezone
        statement_count=preserve(row,receipt['asof'],root/'local_public_snapshot_cache',
            folder/'public_statement_records'/(code+'.json'),root/'public_statement_records'/(code+'.json'),
            datetime.now(timezone.utc))
        if stamp_result is not None:
            atomic(stamp, dict(identity=ident, result=stamp_result,sha256=digest(stamp_result)))
        rows.append(row)
        diagnostics.append(dict(code=code,state=state,verdict=row['financial_verdict'],
            error=row.get('error'),public_statement_records=statement_count,seconds_so_far=round(clock()-start,3)))
        atomic(root/'progress.json',dict(asof=receipt['asof'],observation_day=day,
            observation_replay_only=True,requested=len(codes),processed=len(rows),rows=diagnostics,
            trade_approved=False,telegram_sends=0))
        print('DART_ISSUER',code,state,row['financial_verdict'],flush=True)
    counts = {s:sum(r['financial_verdict']==s for r in rows) for s in STATES}
    complete = counts['ERROR']==counts['REVIEW_REQUIRED']==0
    status = ('NO_CANDIDATES' if not rows else 'ERROR' if counts['ERROR'] else
              'REVIEW_REQUIRED' if not complete else 'PARTIAL_OR_FAILED_FINANCIAL_GATE'
              if counts['REJECTED_FINANCIAL_RISK'] else 'FINANCIAL_RESEARCH_GATE_PASSED')
    result = dict(asof=receipt['asof'],model=MODEL,aggregate_policy=POLICY,
        request_scope=receipt['request_scope'],trade_approved=False,financial_observed_on=day,
        point_in_time_snapshot_verified=False, financial_data_complete=complete,
        decision_evidence_complete=complete, status=status, decision_counts=counts,
        historical_restatement_policy='EXACT_RECEIPT_MATCH_RECORDED_OBSERVATION_NOT_FRESH_CERTIFICATION',
        researched=[r for r in rows if r['financial_verdict']=='QUALIFIED'],
        excluded=[r for r in rows if r['financial_verdict']!='QUALIFIED'],
        resume_diagnostics=diagnostics)
    if halted: result['error']=halted
    atomic(root/'progress.json',dict(asof=receipt['asof'],observation_day=day,
        observation_replay_only=True,requested=len(codes),processed=len(rows),rows=diagnostics,
        completed_evidence=complete,decision_counts=counts,status=status,trade_approved=False,telegram_sends=0))
    return result
