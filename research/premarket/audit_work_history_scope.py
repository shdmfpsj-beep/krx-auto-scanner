"""Read-only duplicate-history snapshot comparison. Differences never confer clearance."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

RECEIPTS='receipts/c3_top5_daily'
LEDGER='reports/c3_paper/paper_ledger.json'


def slots(asof,sessions):
    if (not isinstance(sessions,list) or not sessions or sessions[-1]!=asof
            or sorted(set(sessions))!=sessions or len(sessions)<21
            or any(not re.fullmatch('[0-9]{8}',d) or date.fromisoformat(d).isoformat().replace('-','')!=d
                   for d in sessions)):
        raise ValueError('INVALID_SESSION_SCOPE')
    return sessions[-21:-1]


def dates_and_codes(root,prior):
    receipts=root/RECEIPTS
    ledger=root/LEDGER
    if not receipts.is_dir() or not ledger.is_file():
        raise ValueError('MISSING_HISTORY_SOURCE')
    found={}
    codes=set()
    for path in sorted(receipts.glob('*.json')):
        raw=path.read_bytes()
        row=json.loads(raw)
        named=path.stem
        stamped=row.get('asof')
        if named not in prior and stamped not in prior:
            continue
        vals=row.get('selected_codes')
        if (named!=stamped or not isinstance(vals,list)
                or any(not isinstance(v,str) or not re.fullmatch('[A-Z0-9]{6}',v) for v in vals)):
            raise ValueError('BAD_RECEIPT_DATE_OR_CODES')
        codes.update(vals)
        found[named]=sha256(raw).hexdigest()
    raw=ledger.read_bytes()
    positions=json.loads(raw)['positions']
    if not isinstance(positions,dict):
        raise ValueError('BAD_LEDGER_POSITIONS')
    for item in positions.values():
        data=item['plan']
        if str(data['selection_date']).replace('-','') in prior:
            code=data['ticker']
            if not isinstance(code,str) or not re.fullmatch('[A-Z0-9]{6}',code):
                raise ValueError('BAD_LEDGER_CODE')
            codes.add(code)
    return found,sha256(raw).hexdigest(),codes


def audit(asof,sessions,main_root,work_root):
    prior=slots(asof,sessions)
    main,mledger,mcodes=dates_and_codes(main_root,prior)
    work,wledger,wcodes=dates_and_codes(work_root,prior)
    missing=sorted(main.keys()-work.keys())
    extra=sorted(work.keys()-main.keys())
    changed=sorted(d for d in main.keys()&work.keys() if main[d]!=work[d])
    return dict(asof=asof,prior_start=prior[0],prior_end=prior[-1],session_count=len(prior),
                missing_in_work=missing,extra_in_work=extra,receipt_changed=changed,
                ledger_bytes_match=mledger==wledger,missed_blocks=sorted(mcodes-wcodes),
                work_only_blocks=sorted(wcodes-mcodes),
                snapshots_match=not (missing or extra or changed or mledger!=wledger),
                duplicate_scope_verified=False,trade_approved=False)


if __name__=='__main__':
    import sys
    asof,sessions,main,work=sys.argv[1:]
    print(json.dumps(audit(asof,json.loads(Path(sessions).read_text()),Path(main),Path(work)),indent=2))
