"""Offline research-only recovery, never a native workflow archive or delivery."""
import argparse
from datetime import date, datetime, time, timedelta
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from tempfile import NamedTemporaryFile
from time import monotonic
from zipfile import ZipFile, ZIP_DEFLATED
from zoneinfo import ZoneInfo

from c3_source_archive import ENDPOINTS, archive_payloads, check_rows, expected_sessions, validate_payloads
from official_raw_resume import RawResumeCache, Scope

KST = ZoneInfo('Asia/Seoul')
MAX_MEMBER = 12 * 1024 * 1024
MAX_EXPANDED = 400_000_000
NAMING = re.compile(r'(stk_bydd_trd|ksq_bydd_trd)_(\d{8})\.json')
URL = 'https://data-dbg.krx.co.kr/svc/apis/sto/'

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n').encode()

def inspect(path, pin, prefix, asof, *, work_checkpoint=False):
    with path.open('rb') as f:
        if sha256_file(f) != pin:
            raise ValueError('ARCHIVE_SHA_MISMATCH')
        f.seek(0)
        with ZipFile(f) as z:
            members = z.infolist()
            names = [m.filename for m in members]
            if len(names) != len(set(names)) or any(PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts or '\\' in n for n in names):
                raise ValueError('ARCHIVE_UNSAFE_MEMBERS')
            if sum(m.file_size for m in members) > MAX_EXPANDED:
                raise ValueError('ARCHIVE_TOO_LARGE')
            receipt = json.loads(z.read('receipt.json'))
            if not isinstance(receipt, dict):
                raise ValueError('INVALID_ARCHIVE_RECEIPT')
            if receipt.get('asof') != asof:
                raise ValueError('ARCHIVE_WRONG_TARGET')
            # A matching digest authenticates bytes against the caller's pin,
            # but is not by itself proof that the bytes came from NEXTGEN.
            if work_checkpoint:
                if (receipt.get('schema')!='C3_WORK_KRX_CHECKPOINT_V1'
                    or prefix!='krx_live_attempt/' or receipt.get('status') not in ('COMPLETE','PARTIAL')
                    or receipt.get('delivery_authorized') is not False
                    or receipt.get('regular_session_certified') is not False
                    or receipt.get('corporate_actions_certified') is not False):
                    raise ValueError('INVALID_WORK_CHECKPOINT_RECEIPT')
            else:
                if ('mode' in receipt or 'research_recovery_provenance.json' in names
                        or receipt.get('schema') != 'C3_TOP5_DAILY_V1'):
                    raise ValueError('EXPECTED_NATIVE_NEXTGEN_RECEIPT')
                if prefix == 'krx_source/' and (
                    receipt.get('stage') != 'TECHNICAL_PREVIEW_COMPLETE'
                    or receipt.get('source') not in ('LIVE_KRX_API', 'VERIFIED_SAME_SESSION_ARCHIVE')
                ):
                    raise ValueError('EXPECTED_COMPLETE_COLLECTION_RECEIPT')
                if prefix not in ('krx_source/', 'krx_live_attempt/'):
                    raise ValueError('UNSUPPORTED_ARCHIVE_SOURCE_PREFIX')
                if prefix == 'krx_live_attempt/' and (receipt.get('stage'),receipt.get('status')) != ('DATA_COLLECTION','SOURCE_DATA_ERROR'):
                    raise ValueError('EXPECTED_FAILED_COLLECTION_RECEIPT')
            found = {}
            for n in names:
                if not n.startswith(prefix) or not (m := NAMING.fullmatch(n[len(prefix):])):
                    continue
                endpoint, day = m.groups()
                if day > asof:
                    raise ValueError('ARCHIVE_FUTURE_PAYLOAD')
                market = next(k for k,v in ENDPOINTS.items() if v == endpoint)
                meta_name = n[:-5]+'.meta.json'
                if z.getinfo(n).file_size > MAX_MEMBER or z.getinfo(meta_name).file_size > 64_000:
                    raise ValueError('ARCHIVE_MEMBER_TOO_LARGE')
                raw, meta_raw = z.read(n), z.read(meta_name)
                meta = json.loads(meta_raw)
                h = sha256(raw).hexdigest()
                expected = (n[len(prefix):],endpoint,day,URL+endpoint+'?basDd='+day,h,200)
                if tuple(meta.get(k) for k in ('file','endpoint','asof','source_url','sha256','http_status')) != expected:
                    raise ValueError('RAW_RESPONSE_PROVENANCE_MISMATCH')
                observed = datetime.fromisoformat(meta['observed_at_utc'])
                if observed.utcoffset() is None:
                    raise ValueError('RAW_CAPTURE_TIME_UNSPECIFIED')
                if observed.astimezone(KST) < datetime.combine(date.fromisoformat(day)+timedelta(days=1),time(8),KST):
                    raise ValueError('RAW_CAPTURE_BEFORE_POLICY_CUTOFF')
                rows = json.loads(raw)['OutBlock_1']
                if meta.get('rows') != len(rows):
                    raise ValueError('RAW_ROW_COUNT_MISMATCH')
                check_rows(rows,day,market)
                found[day,endpoint]=(raw,meta_raw,rows,h,observed)
            return receipt,found

def sha256_file(file):
    """Hash the same open descriptor used for parsing."""
    from hashlib import file_digest
    return file_digest(file,'sha256').hexdigest()

def continuity(old, latest):
    """Check rather than adjust. A share-count change is not a certified action."""
    from decimal import Decimal
    def number(v):
        return Decimal(str(v).replace(',', '').strip())
    before = {r['ISU_CD']:r for r in old}
    changes, return_gaps, unknown = [], [], []
    for row in latest:
        code = row['ISU_CD']
        if code not in before:
            continue
        last = before[code]
        try:
            if number(last['LIST_SHRS']) != number(row['LIST_SHRS']):
                changes.append(code)
            close = number(last['TDD_CLSPRC'])
            if close <= 0 or abs((number(row['TDD_CLSPRC']) / close - 1) * 100 - number(row['FLUC_RT'])) > Decimal('0.08'):
                return_gaps.append(code)
        except (KeyError,ArithmeticError,ValueError):
            unknown.append(code)
    return dict(share_count_changed=sorted(changes),close_change_reconciliation=sorted(return_gaps),
                insufficient_comparison=sorted(unknown),
                status='REQUIRES_INDEPENDENT_EVIDENCE_IF_FLAGGED_NO_ADJUSTMENT_APPLIED')


def recover(failed, failed_pin, prev, prev_pin, asof, prior_asof, output, cache_dir=None):
    started = monotonic()
    days = expected_sessions(asof)
    prevdays = expected_sessions(prior_asof)
    if days[:-1] != prevdays[1:]:
        raise ValueError('PREVIOUS_ARCHIVE_NOT_IMMEDIATELY_PRECEDING_SESSION')
    _, old = inspect(prev,prev_pin,'krx_source/',prior_asof)
    if set(old) != {(d,e) for d in prevdays for e in ENDPOINTS.values()}:
        raise ValueError('PREVIOUS_ARCHIVE_INCOMPLETE')
    _, fresh = inspect(failed,failed_pin,'krx_live_attempt/',asof)
    if any((asof,e) not in fresh for e in ENDPOINTS.values()):
        raise ValueError('FRESH_TARGET_REQUIRED_FOR_BOTH_MARKETS')
    if any(k[0] not in days for k in fresh):
        raise ValueError('FAILED_ARCHIVE_PAYLOAD_OUTSIDE_REQUESTED_SESSIONS')
    observed_on_target = [fresh[asof,e][4].astimezone(KST).date() for e in ENDPOINTS.values()]
    if any(row[4].astimezone(KST).date() > min(observed_on_target) for row in [*old.values(),*fresh.values()]):
        raise ValueError('CAPTURE_AFTER_REPLAY_DATE')
    overlaps = sorted(set(fresh) & set(old))
    if len(overlaps) < len(ENDPOINTS) or {e for d,e in overlaps} != set(ENDPOINTS.values()):
        raise ValueError('INSUFFICIENT_SCOPE_OVERLAP')
    if any(old[k][0] != fresh[k][0] for k in overlaps):
        raise ValueError('OVERLAP_DIFFERS_UNREVIEWED_SCOPE_OR_REVISION')
    selected = {(d,e):fresh.get((d,e)) or old.get((d,e)) for d in days for e in ENDPOINTS.values()}
    if any(x is None for x in selected.values()):
        raise ValueError('PANEL_INCOMPLETE')
    validated = validate_payloads({k:v[2] for k,v in selected.items()},days)
    proof=dict(asof=asof,prior_asof=prior_asof,mode='OFFLINE_RESEARCH_RECOVERY_NOT_NATIVE',
        failed_archive_sha256=failed_pin,previous_archive_sha256=prev_pin,
        observed_scope='IDENTICAL_KRX_DAILY_ENDPOINTS_AND_EXACT_OVERLAP',
        adjusted_prices='NO_ADJUSTMENT_OR_PRICE_REWRITING_PERFORMED',
        regular_session_independently_certified=False,corporate_actions_independently_certified=False,
        requested_pairs=len(selected),failed_run_captured_pairs=len(fresh),reused_pairs=len(selected)-len(fresh),
        exact_overlap_pairs=len(overlaps),external_api_requests=0,telegram_sends=0,
        continuity={m:continuity(selected[prior_asof,e][2],selected[asof,e][2]) for m,e in ENDPOINTS.items()},
        pairs=[dict(date=d,endpoint=e,sha256=v[3],rows=len(v[2]),observed_at=v[4].isoformat(),
                    original='INCIDENT_PARTIAL' if (d,e) in fresh else 'PREVIOUS_COMPLETE')
                for (d,e),v in sorted(selected.items())])
    stub=dict(asof=asof,source_integrity=validated,mode=proof['mode'],delivery_authorized=False)
    if output.exists():
        raise FileExistsError(output)
    if cache_dir is not None:
        cache = RawResumeCache(cache_dir, Scope('KRX_DAILY_ENDPOINT_UNCERTIFIED','UNKNOWN','SOURCE_RAW_UNMODIFIED'))
        for (d,e),(raw,_,_,raw_pin,_) in sorted(selected.items()):
            market=next(m for m,endpoint in ENDPOINTS.items() if endpoint==e)
            cache.put(d,market,raw,raw_pin)
        proof['previously_verified_pairs_available_for_selective_resume'] = len(selected)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    import os
    with NamedTemporaryFile(prefix='.recovery-',dir=output.parent) as temp:
        with ZipFile(temp.name,'w',compression=ZIP_DEFLATED) as z:
            for (d,e),(raw,meta_raw,*_) in sorted(selected.items()):
                stem=f'krx_source/{e}_{d}'
                z.writestr(stem+'.json',raw)
                z.writestr(stem+'.meta.json',meta_raw)
            z.writestr('receipt.json',json_bytes(stub))
            z.writestr('research_recovery_provenance.json',json_bytes(proof))
        # Revalidate through the exact production archive parser. Do not publish a partial ZIP.
        replay = Path(temp.name).read_bytes()
        pin = sha256(replay).hexdigest()
        archive_payloads(replay,pin,asof)
        os.link(temp.name,output)
    return {k:v for k,v in proof.items() if k != 'pairs'} | dict(derived_sha256=pin,offline_seconds=round(monotonic()-started,3))

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--failed',nargs=2,required=True,metavar=('ZIP','SHA'))
    p.add_argument('--previous',nargs=3,required=True,metavar=('ZIP','SHA','ASOF'))
    p.add_argument('--asof',required=True)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--cache',type=Path,help='Optional private, persistent research cache directory')
    a=p.parse_args()
    print(json_bytes(recover(Path(a.failed[0]),a.failed[1],Path(a.previous[0]),a.previous[1],a.asof,a.previous[2],a.out,a.cache)).decode(),end='')

