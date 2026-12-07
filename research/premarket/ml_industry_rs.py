"""Fail-closed KRX industry relative strength; no present-day labels or approvals."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import isfinite
from pathlib import Path
from statistics import median
import json
import re

KST = timezone(timedelta(hours=9))
SCHEMA = 'KRX_DATED_INDUSTRY_MEMBERSHIP_V1'
MARKETS = ('KOSPI', 'KOSDAQ')
CODE = re.compile(r'[0-9A-Z]{6}')
SECTOR = re.compile(r'[A-Za-z0-9_.:-]{1,32}')


def load_membership(path, expected, cutoff, *, known_dated_source):
    """Supplied SHA must come from independently trusted acquisition metadata."""
    if not known_dated_source or cutoff.utcoffset() is None:
        raise ValueError('NO_VERIFIED_DATED_KRX_MEMBERSHIP')
    b = Path(path).read_bytes()
    if sha256(b).hexdigest() != expected:
        raise ValueError('MEMBERSHIP_SHA256_MISMATCH')
    snapshot = json.loads(b)
    day = cutoff.astimezone(KST).strftime('%Y%m%d')
    observed = datetime.fromisoformat(snapshot['observed_at'])
    if (snapshot.get('schema') != SCHEMA or snapshot.get('asof') != day or
            snapshot.get('source') != known_dated_source or
            observed.utcoffset() is None or observed > cutoff or
            observed.astimezone(KST).strftime('%Y%m%d') != day or
            set(snapshot.get('market_complete', [])) != set(MARKETS)):
        raise ValueError('MEMBERSHIP_NOT_EXACT_OBSERVED_COMPLETE')
    found = {}
    rows = snapshot['members']
    for row in rows:
        k = row.get('market'), row.get('code')
        v = row.get('industry_code')
        if (k[0] not in MARKETS or not isinstance(k[1],str) or not CODE.fullmatch(k[1]) or
                (v is not None and (not isinstance(v,str) or not SECTOR.fullmatch(v))) or
                k in found):
            raise ValueError('MEMBERSHIP_ROW_UNKNOWN_OR_DUPLICATE')
        found[k] = v
    return found


def _gain(code, observed, bars):
    data = [bars.get((day, code)) for day in observed]
    if (any(not a or a.c<=0 or a.shares<=0 or not isfinite(a.change) for a in data)
            or any(a.shares!=b.shares or abs(100*(b.c/a.c-1)-b.change)>=.08
                   for a,b in zip(data,data[1:]))):
        return None
    return data[-1].c/data[0].c-1


def relative_5d(membership, cutoff_day, days, bars, universe, *, min_peers=8):
    """Universe is exact market/code security-master roster for cutoff; not candidate shortlist."""
    if set(membership) != set(universe):
        raise ValueError('MEMBERSHIP_COVERAGE_MISMATCH')
    if type(min_peers) is not int or min_peers < 3:
        raise ValueError('PEER_FLOOR_TOO_WEAK')
    if list(days)!=sorted(set(days)) or cutoff_day not in days or days.index(cutoff_day)<5:
        raise ValueError('MISSING_EXACT_PRICE_WINDOW')
    k = days.index(cutoff_day)
    observed = days[k-5:k+1]
    groups = defaultdict(list)
    for (market,code),industry in membership.items():
        x = _gain(code,observed,bars) if industry else None
        if x is not None:
            groups[market,industry].append((code,x))
    out = dict.fromkeys(universe)
    for (market,industry), items in groups.items():
        if len(items) <= min_peers:
            continue
        for code,x in items:
            out[market,code] = x-median(y for c,y in items if c!=code)
    return out
