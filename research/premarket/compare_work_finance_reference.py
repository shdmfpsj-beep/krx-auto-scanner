"""Replay WORK's pure accounting functions against the exact 12/11 archive.
No provider calls. Inputs are local audit evidence and pinned WORK helper paths.
"""
import argparse
import importlib
import json
import sys
import types
import zipfile
from datetime import datetime
from pathlib import Path
from audit_finance_20261211 import main, digest, sha


def compare(data, work):
    expected = main(data)
    by = {row['code']:row for row in expected['rows']}
    mod = types.ModuleType('work_krx_financial_resume')
    mod.digest = digest
    mod.atomic = None  # Source export and writes are not invoked.
    sys.modules[mod.__name__] = mod
    sys.path.insert(0,str(work))
    w = importlib.import_module('work_krx_light')
    with zipfile.ZipFile(data/'16614474159.zip') as z:
        original = json.loads(z.read('analysis/public_statement_evidence.json'))
        rows = json.loads(z.read('analysis/issuer.json'))['excluded']
    slots = {x['code']:x for x in original['original_statements']}
    differences = []
    work_scores = []
    for row in rows:
        c=row['ticker']; ref=by[c]
        r=w.assess(c,row,slots[c],'20261211',datetime.fromisoformat('2026-12-12T21:35:00+09:00'))
        g=r['finance']
        points=[g['criteria'][k] for k in w.METRICS]
        work_scores.append(dict(code=c, points=g['points'], weight=g['weight'],
                                flags=r['local_flags'],warnings=r['warnings'],clearance=r['clearance']))
        if points!=ref['growth_reference_points']:
            differences.append(dict(code=c,name=row['name'],work=points,
                                    retrospective=ref['growth_reference_points'],flags=r['local_flags']))
    q1=dict(report_code='11013',rows=[dict(account_id='ifrs-full_Revenue',
        thstrm_add_amount='100',frmtrm_add_amount='90',thstrm_amount='50',frmtrm_q_amount='90')])
    return dict(work_light_sha256=sha((work/'work_krx_light.py').read_bytes()),
                work_receipt_validation_sha256=sha((work/'work_krx_public_evidence.py').read_bytes()),
                q3_differences=differences,work_scores=work_scores,
                synthetic_q1_work_observed=w.points(q1)['criteria']['sales_ytd'],
                synthetic_q1_expected=None)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('data','work'):
        p.add_argument(arg,type=Path)
    print(json.dumps(compare(**vars(p.parse_args())),indent=2,ensure_ascii=False))
