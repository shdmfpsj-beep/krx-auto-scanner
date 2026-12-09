"""Restore only authenticated KRX market/date slots from sealed Actions ZIPs.
No network, operational files, financial data, or permission to deliver.
"""
import argparse
from collections import defaultdict
from datetime import date, datetime
import json
from pathlib import Path

from c3_source_archive import ENDPOINTS, expected_sessions
from official_raw_resume import RawResumeCache, Scope
from recover_official_panel import inspect

SCOPE = Scope('KRX_DAILY_ENDPOINT_UNCERTIFIED','UNKNOWN','SOURCE_RAW_UNMODIFIED')
KINDS = {'complete':'krx_source/', 'partial':'krx_live_attempt/'}


def restore(target, cutoff, archives, cache):
    """Caller pins artifact identity and digest from GitHub for each input."""
    if cutoff.utcoffset() is None:
        raise ValueError('CHECKPOINT_CUTOFF_TIMEZONE_REQUIRED')
    days = set(expected_sessions(target))
    market = {e:m for m,e in ENDPOINTS.items()}
    slots = {}
    evidence = defaultdict(list)
    archive_ids = set()
    for kind, asof, pin, ident, path in archives:
        if kind not in KINDS or ident in archive_ids or not (ident.isascii() and ident.isdecimal()):
            raise ValueError('CHECKPOINT_KIND_OR_ARTIFACT_ID')
        archive_ids.add(ident)
        if date.fromisoformat(asof) > date.fromisoformat(target):
            raise ValueError('CHECKPOINT_SOURCE_FUTURE_ASOF')
        if kind == 'complete' and asof == target:
            # Today's finalized source will use the normal authorized intake.
            raise ValueError('CHECKPOINT_EXPECTS_HISTORICAL_COMPLETE_OR_PARTIAL')
        _, found = inspect(Path(path),pin,KINDS[kind],asof)
        if kind == 'complete' and set(found) != {(d,e) for d in expected_sessions(asof) for e in market}:
            raise ValueError('CHECKPOINT_COMPLETE_ARCHIVE_NOT_COMPLETE')
        for (d,e),(raw,_,rows,sha,observed) in found.items():
            if d not in days:
                continue
            if observed > cutoff:
                raise ValueError('CHECKPOINT_OBSERVED_AFTER_CUTOFF')
            if (d,e) in slots and slots[d,e][1] != sha:
                raise ValueError('CHECKPOINT_OVERLAP_CONFLICT')
            slots[d,e]=(raw,sha,len(rows))
            evidence[d,e].append(dict(artifact_id=ident,archive_sha256=pin,observed_at=observed.isoformat()))
    expected = {(day,e) for day in days for e in market}
    # Do not silently use cache data without an independently pinned origin.
    # Preflight conflicts before putting any new slots.
    for d,e in sorted(expected):
        if (d,e) in slots:
            cache.get(d,market[e],slots[d,e][1])
        elif cache.get(d,market[e]) is not None:
            raise ValueError('CACHE_SLOT_WITHOUT_PINNED_ORIGIN')
    for (d,e),(raw,sha,_) in sorted(slots.items()):
        cache.put(d,market[e],raw,sha)
    return dict(asof=target,cutoff=cutoff.isoformat(),mode='RESEARCH_RESTORED_CACHE_NOT_NATIVE',
                delivery_authorized=False,rights_independently_verified=False,
                regular_session_independently_verified=False,hit_count=len(slots),
                pending=[dict(date=d,market=market[e]) for d,e in sorted(expected-set(slots))],
                rows=[dict(date=d,market=market[e],sha256=sha,rows=count,origins=evidence[d,e])
                      for (d,e),(_,sha,count) in sorted(slots.items())])


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--target',required=True)
    p.add_argument('--cutoff',required=True,help='Exact timezone-aware evaluation time')
    p.add_argument('--archive',action='append',nargs=5,required=True,
                   metavar=('KIND','ASOF','ZIP_SHA256','ARTIFACT_ID','ZIP'))
    p.add_argument('--cache',required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(restore(a.target,datetime.fromisoformat(a.cutoff),
                            a.archive,RawResumeCache(a.cache,SCOPE)),ensure_ascii=False))
