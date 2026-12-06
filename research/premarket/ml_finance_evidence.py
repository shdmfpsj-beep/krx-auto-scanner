"""Offline coverage audit; do not promote current financial screens to ML features."""
from collections import Counter
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from zipfile import ZipFile
import argparse
import json

from scanner import digest_check

KST=timezone(timedelta(hours=9))
EDITION='OPENDART_OFFICIAL_PUBLIC_FILING_API'


def before_cutoff(snapshot, cutoff):
    """A captured-as-of financial record is stricter than historical filing dates."""
    korean=cutoff.astimezone(KST).date()
    if cutoff.utcoffset() is None:
        raise ValueError('CUTOFF_NEEDS_TIMEZONE')
    if snapshot.get('asof')!=korean.strftime('%Y%m%d'):
        return 'WRONG_PRICE_SESSION'
    if snapshot.get('data_source')!=EDITION:
        return 'NOT_OFFICIAL_SOURCE'
    try:
        observed=date.fromisoformat(snapshot['financial_observed_on'])
        captured=datetime.fromisoformat(snapshot['collection_time_utc'])
    except (KeyError,TypeError,ValueError):
        return 'MISSING_OBSERVATION_TIME'
    if captured.utcoffset() is None or captured.astimezone(KST).date()!=observed:
        return 'INCONSISTENT_CAPTURE_TIME'
    if observed>korean or captured>cutoff:
        return 'FIRST_OBSERVED_AFTER_CUTOFF'
    if snapshot.get('point_in_time_snapshot_verified') is not True:
        return 'NO_POINT_IN_TIME_CERTIFICATION'
    return 'SNAPSHOT_VERIFIED'


def issuer_evidence(snapshot, item, cutoff):
    status=before_cutoff(snapshot,cutoff)
    if status!='SNAPSHOT_VERIFIED':
        return status
    if item.get('financial_evidence_complete') is not True:
        return 'ISSUER_INCOMPLETE'
    if item.get('financial_verdict') not in {'QUALIFIED','REJECTED_FINANCIAL_RISK'}:
        return 'NO_VERIFIED_ISSUER_VERDICT'
    kst_cutoff=cutoff.astimezone(KST).date()
    for fk,rk in (('filing_date','annual_receipt_no'),('interim_filing_date','interim_receipt_no')):
        receipt=item.get(rk)
        try:
            if not isinstance(receipt,str) or len(receipt)!=14 or not receipt.isascii() or not receipt.isdigit():
                raise ValueError('bad receipt')
            published=datetime.strptime(receipt[:8],'%Y%m%d').date()
            if date.fromisoformat(item[fk])!=published: raise ValueError('date differs')
        except (KeyError,TypeError,ValueError):
            return 'ISSUER_RECEIPT_NOT_ALIGNED'
        # Only receipt dates, not publication time, are available; exclude
        # same-day filings from this conservative offline feature interface.
        if published>=kst_cutoff:
            return 'CANNOT_PROVE_FILING_BEFORE_CUTOFF'
    return 'FINANCE_FEATURE_AVAILABLE_NOT_TRADE_APPROVAL'


def audit(path,sha,asof):
    digest_check(path,sha)
    d=datetime.strptime(asof,'%Y%m%d').date()
    cutoff=datetime(d.year,d.month,d.day,15,30,tzinfo=KST)
    with ZipFile(path) as z:
        snap=json.loads(z.read('financial_pool_gate.json'))
    if snap.get('asof')!=asof:
        raise ValueError('MISALIGNED_ARCHIVE')
    rows=snap.get('researched',[])
    return {'date':asof,'snapshot':before_cutoff(snap,cutoff),'issuer_rows':len(rows),
            'issuer_states':dict(Counter(issuer_evidence(snap,row,cutoff) for row in rows)),
            'industry_relationship':'NOT_VERIFIED_BY_THIS_SOURCE'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=3,action='append',required=True,metavar=('ZIP','SHA256','ASOF'))
    print(json.dumps([audit(Path(f),s,d) for f,s,d in p.parse_args().archive],sort_keys=True))
