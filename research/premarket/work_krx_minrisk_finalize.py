"""Offline finalization of pinned public evidence. No external source requests."""
import argparse,gzip,json
from datetime import datetime, timezone
from pathlib import Path
from work_krx_minrisk import (ASOF,sha,read,write,compact,NO_MATTER,RAW_HASH,load_handoff,validate_replay)

PIN='04f1ea0bc7ddf6ff77b09fcadb0f3f0f9318dcce2b0735b03c7788c41320c6af'
def no_concern(value):
    text=compact(value)
    if len(text)>1 and (text[0],text[-1]) in {('"','"'),("'", "'"),('“','”'),('‘','’')}:
        text=text[1:-1]
    return text in NO_MATTER

def finalize(root,archived,financial):
    root=Path(root);b=gzip.decompress(Path(archived).read_bytes())
    if sha(b)!=PIN:raise ValueError('MINIMUM_RISK_ARCHIVE_HASH_MISMATCH')
    x=json.loads(b);h=load_handoff(financial)
    if x['asof']!=ASOF or x['trade_approved'] is not False or h['fresh_period_count']!=32:raise ValueError('ARCHIVE_IDENTITY')
    market=read(root/'market_observation.json')
    if market['raw_sha256']!=RAW_HASH or market['trade_approved'] is not False or market['verified_source_slots']!=120:raise ValueError('RAW_IDENTITY')
    by={r['code']:r for r in market['rows']}
    if by!={r['code']:r['market'] for r in x['rows']}:raise ValueError('MARKET_EVIDENCE_CHANGED')
    guard=validate_replay(read(root/'replay_summary.json'),read(root/'analysis/selection.json'),read(root/'analysis/all_candidate_report/manifest.json'),read(root/'analysis/proof.json'),datetime.now(timezone.utc))
    manifest=read(root/'analysis/all_candidate_report/manifest.json');cohort=read(root/'analysis/financial_input.json')
    blocked=sorted({r['code'] for r in manifest['candidates']}-{r['code'] for r in cohort['candidates']})
    if blocked!=x['guards']['historical_duplicate_excluded_codes'] or len(blocked)!=guard['duplicate_removed']:raise ValueError('DUPLICATES_CHANGED')
    guard['historical_duplicate_excluded_codes']=blocked;x['guards']=guard
    fixed=[]
    for r in x['rows']:
        a=r.get('additional_audit_original')
        if a and a['going_concern']=='EXPLICIT_TEXT_REQUIRES_REVIEW':
            t=a.get('audit_table') or {}
            if t.get('scope')=='연결감사보고서' and no_concern(t.get('going_concern')):
                fixed.append(r['code'])
                a['going_concern']='EXPLICIT_NO_UNCERTAINTY_OBSERVED'
                a['exact_quote_normalized']=True
        if r['trade_approved'] is not False:raise ValueError('AUTHORIZATION')
    x['new_explicit_no_concern_count']=sum((r.get('additional_audit_original') or {}).get('going_concern')=='EXPLICIT_NO_UNCERTAINTY_OBSERVED' for r in x['rows'])
    x['quote_normalized_codes']=fixed
    x['archived_document_requests_reused']=x['additional_document_requests'];x['dart_requests']=0
    x['source_archive_sha256']=PIN
    x['core_pass_count']=0;x['official_full_restriction_count']=0;x['telegram_sends']=0
    (root/'core_public_handoff.json').write_bytes(gzip.decompress(Path(financial).read_bytes()))
    write(root/'minimum_risk_evidence.json',x)
    print(json.dumps({k:v for k,v in x.items() if k!='rows'},ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--archived',required=True);p.add_argument('--financial',required=True);a=p.parse_args()
    finalize(a.root,a.archived,a.financial)
