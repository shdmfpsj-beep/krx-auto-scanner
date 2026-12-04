"""Prepare local independent issuer review requests; never adjudicate or send them."""

import argparse
import hashlib
import json
from pathlib import Path
import re

from discovery_handoff import run
from pilot_compare import EXTRA, mobile_summary
from pivot_timing_audit import audit_band, safe_integer
from scanner import valid_day

POLICY='INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2'
RECEIPT=re.compile(r'[a-f0-9]{64}\Z')


def fingerprint(data):
    payload=json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return hashlib.sha256(payload).hexdigest()


def prepare(handoff):
    comparison=mobile_summary(handoff)
    day=comparison['asof']
    if not valid_day(day):
        raise ValueError('INVALID_REVIEW_MARKET_DATE')
    base={'schema':'NEXTGEN_RESEARCH_ISSUER_REVIEW_QUEUE_V1','asof':day,
          'requests':[],'automatic_submission':False,'trade_approved':False}
    if comparison['status']!='VERIFIED_ARCHIVED_COMPARISON':
        return base|{'state':'NO_VERIFIED_NATIVE_COMPARISON','reason':comparison['primary_limitation']}
    r=handoff['result']
    source=r['native_sha256']
    if not RECEIPT.fullmatch(source):
        raise ValueError('INVALID_NATIVE_RECEIPT_HASH')
    requests=[]
    for row in r['rows']:
        if row['source']!=EXTRA:
            continue
        p=row['research_plan']
        values={k:safe_integer(p[k]) for k in ('entry_low','entry_high','structural_stop','resistance_reference')}
        if (not audit_band(values['entry_low'],values['entry_high'],values['structural_stop'])
                 ['whole_native_band_within_cap'] or values['resistance_reference']<=values['entry_high']
                or p['band_computed_asof']!=day or not valid_day(p['setup_first_usable_on'])
                or p['setup_first_usable_on']>day):
            raise ValueError('REVIEW_BAND_DOES_NOT_MATCH_ASOF_OR_RISK_LIMIT')
        request={'code':row['code'],'asof':day,'native_sha256':source,
                 'fixed_band_sha256':fingerprint(values|{'setup_first_usable_on':p['setup_first_usable_on']}),
                 'policy_reference':POLICY,'state':'PENDING_INDEPENDENT_ISSUER_REVIEW'}
        requests.append(request|{'request_id':fingerprint(request)})
    return base|{'requests':requests,'state':'UNSENT_REVIEW_REQUESTS' if requests else 'NO_TECHNICALLY_ELIGIBLE_RESEARCH_ROWS'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',action='append',nargs=2,required=True)
    p.add_argument('--asof',required=True)
    p.add_argument('--native',nargs=2,metavar=('ZIP','SHA256'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    handoff=run([(Path(f),sha) for f,sha in a.archive],a.asof,
                (Path(a.native[0]),a.native[1]) if a.native else None)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(prepare(handoff),f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
