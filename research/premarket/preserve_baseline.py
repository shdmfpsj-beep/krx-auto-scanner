#!/usr/bin/env python3
"""Preserve only historical TOP5 plan evidence in a private, portable archive."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from scanner import CODE, digest_check, valid_day

PROVENANCE='archive_provenance.json'
FILES=('candidate_decisions.json','execution_outcome.json')


def preserve(original, expected, out):
    source=digest_check(original,expected)
    with ZipFile(original) as z:
        if any(z.namelist().count(f)!=1 or z.getinfo(f).file_size>5_000_000 for f in FILES):
            raise ValueError('BASELINE_ARCHIVE_SCHEMA_UNAVAILABLE')
        if PROVENANCE in z.namelist():
            raise ValueError('ALREADY_PRESERVED_ORIGINAL_REQUIRED')
        a,b=[json.loads(z.read(f)) for f in FILES]
    d=b['asof']; st=b['operational_status']
    if (not valid_day(d) or d!=a.get('asof') or st!=a.get('operational_status') or
        b.get('program_status')!='COMPLETED' or st not in ('TOP5_READY','CASH_NO_ELIGIBLE')):
        raise ValueError('ONLY_COMPLETED_PRODUCTION_BASELINE_ALLOWED')
    keep=('code','name','financial_verdict','entry_low','entry_high','stop_ref')
    selected=[{'top5':True}|{k:r[k] for k in keep} for r in a['candidates'] if r.get('top5') is True]
    if (len(selected)!=b.get('selected_count') or len(selected)>5 or bool(selected)!=(st=='TOP5_READY') or
        len({r['code'] for r in selected})!=len(selected) or
        any(not CODE.fullmatch(r['code']) or r['financial_verdict'] not in ('PASS','QUALIFIED') for r in selected)):
        raise ValueError('BASELINE_SELECTION_MISMATCH')
    capsule={FILES[0]:{'asof':d,'operational_status':st,'candidates':selected},
             FILES[1]:{k:b[k] for k in ('asof','operational_status','program_status','selected_count')},
             PROVENANCE:{'schema':'C3_PREMARKET_BASELINE_CAPSULE_V1','original_sha256':source,'original_filename':original.name}}
    with ZipFile(out,'x',ZIP_DEFLATED) as z:
        for name,document in capsule.items():
            z.writestr(name,json.dumps(document,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    with out.open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    return {'asof':d,'status':st,'selected_count':len(selected),'capsule_sha256':sha,'original_sha256':source}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('sha256')
    p.add_argument('output',type=Path)
    args=p.parse_args()
    print(json.dumps(preserve(args.archive,args.sha256,args.output)))
