"""Resume immutable official KRX response bytes, independently per date and market."""
import os
import re
import json
import stat
import hashlib
import tempfile
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

MARKETS = {'KOSPI': 'stk_bydd_trd', 'KOSDAQ': 'ksq_bydd_trd'}
FLOORS = {'KOSPI': 500, 'KOSDAQ': 800}
MAX_RAW = 12 * 1024 * 1024
MAX_HEADER = 4096
SCHEMA = 'OFFICIAL_KRX_RAW_RESUME_V1'
SOURCE = 'KRX_OPEN_API_DIRECT'


@dataclass(frozen=True)
class Scope:
    session_scope: str
    corporate_actions: str
    price_adjustment: str

    def __post_init__(self):
        if any(not isinstance(v,str) or not re.fullmatch('[A-Z][A-Z0-9_]{0,63}',v)
               for v in asdict(self).values()):
            raise ValueError('INVALID_SCOPE')


@dataclass(frozen=True)
class RawSnapshot:
    raw: bytes
    sha256: str
    rows: int


def date_market(day, market):
    if not isinstance(day,str) or not re.fullmatch(r'\d{8}',day) or market not in MARKETS:
        raise ValueError('INVALID_DATE_OR_MARKET')
    date(int(day[:4]),int(day[4:6]),int(day[6:]))


def unique_json(pairs):
    result = {}
    for key,val in pairs:
        if key in result:
            raise ValueError('DUPLICATE_JSON_KEY')
        result[key] = val
    return result


def verified(day, market, raw, expected_sha256, floor):
    date_market(day,market)
    if not isinstance(expected_sha256,str) or not re.fullmatch(r'[a-f0-9]{64}',expected_sha256):
        raise ValueError('INVALID_RAW_PIN')
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_RAW:
        raise ValueError('INVALID_RAW_SIZE')
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected_sha256:
        raise ValueError('RAW_PIN_MISMATCH')
    payload = json.loads(raw,object_pairs_hook=unique_json)
    rows = payload.get('OutBlock_1') if isinstance(payload,dict) else None
    if not isinstance(rows,list) or len(rows) < floor:
        raise ValueError('RAW_MARKET_COVERAGE_INSUFFICIENT')
    codes = set()
    for row in rows:
        if not isinstance(row,dict) or row.get('BAS_DD')!=day or row.get('MKT_NM')!=market:
            raise ValueError('RAW_DATE_OR_MARKET_MISMATCH')
        code = row.get('ISU_CD')
        if not isinstance(code,str) or not re.fullmatch(r'[0-9A-Z]{6}',code) or code in codes:
            raise ValueError('RAW_SYMBOL_MISSING_OR_DUPLICATE')
        codes.add(code)
    return RawSnapshot(raw,actual,len(rows))


class RawResumeCache:
    """Same scope only. Existing damaged/conflicting files never become misses."""
    def __init__(self,directory,scope,min_rows=None):
        if not isinstance(scope,Scope):
            raise TypeError('REQUIRES_TYPED_SOURCE_SCOPE')
        self.directory = Path(directory)
        self.scope = asdict(scope)
        self.floors = dict(FLOORS if min_rows is None else min_rows)
        if set(self.floors)!=set(MARKETS) or any(type(n) is not int or n <= 0 for n in self.floors.values()):
            raise ValueError('INVALID_MINIMUM_MARKET_ROWS')

    def path(self,day,market):
        date_market(day,market)
        return self.directory / f'{day}-{market}.krx'

    def metadata(self,day,market,snapshot):
        return {'schema':SCHEMA,'source':SOURCE,'day':day,'market':market,'endpoint':MARKETS[market],
                'scope':self.scope,'sha256':snapshot.sha256,'rows':snapshot.rows}

    def get(self,day,market,expected_sha256=None):
        p = self.path(day,market)
        try:
            st = p.lstat()
        except FileNotFoundError:
            return None
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_HEADER + MAX_RAW:
            raise ValueError('CACHE_ENTRY_NOT_REGULAR_OR_TOO_LARGE')
        with p.open('rb') as f:
            header = f.readline(MAX_HEADER)
            raw = f.read(MAX_RAW+1)
        if not header.endswith(b'\n'):
            raise ValueError('CACHE_HEADER_NOT_COMPLETE')
        h = json.loads(header,object_pairs_hook=unique_json)
        if not isinstance(h,dict):
            raise ValueError('CACHE_HEADER_NOT_OBJECT')
        s = verified(day,market,raw,h.get('sha256'),self.floors[market])
        if h != self.metadata(day,market,s):
            raise ValueError('CACHE_DATE_MARKET_SOURCE_SCOPE_OR_COUNT_MISMATCH')
        if expected_sha256 is not None and s.sha256!=expected_sha256:
            raise ValueError('CACHE_EXTERNAL_PIN_MISMATCH')
        return s

    def put(self,day,market,raw,expected_sha256):
        p = self.path(day,market)
        s = verified(day,market,raw,expected_sha256,self.floors[market])
        old = self.get(day,market,expected_sha256)
        if old is not None:
            return old
        self.directory.mkdir(parents=True,exist_ok=True)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.directory,prefix='.incoming-',delete=False) as f:
                tmp = f.name
                f.write(json.dumps(self.metadata(day,market,s),sort_keys=True,
                                   separators=(',',':')).encode('ascii') + b'\n')
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            try:
                os.link(tmp,p)
            except FileExistsError:
                # Competing same-key writer may publish only identical bytes and metadata.
                return self.get(day,market,expected_sha256)
            fd = os.open(self.directory,os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            if tmp is not None:
                os.unlink(tmp)
        return s

    def pending(self,days):
        """Yield missing keys only; an incomplete market pair is never complete."""
        for day in dict.fromkeys(days):
            for market in MARKETS:
                if self.get(day,market) is None:
                    yield day,market


def collect_incremental(days, cache, fetch, validate):
    """Reuse exact dates only. Fetch handles only misses and returns (raw, trusted SHA).
    
    The caller authenticates the archive or successful HTTPS request, enforces capture
    time, and supplies the existing producer's full row validator. No assumed scope
    certification, signal evaluation, or external connection is performed here.
    """
    keys = tuple(sorted(set(days),reverse=True))
    if not keys:
        raise ValueError('NO_REQUESTED_SESSIONS')
    result = {}
    hits = requests = 0
    for day in keys:
        for market, endpoint in MARKETS.items():
            snap = cache.get(day,market)
            if snap is None:
                raw,pin = fetch(day,endpoint)
                validate(json.loads(raw,object_pairs_hook=unique_json)['OutBlock_1'],day,market)
                snap = cache.put(day,market,raw,pin)
                requests += 1
            else:
                validate(json.loads(snap.raw,object_pairs_hook=unique_json)['OutBlock_1'],day,market)
                hits += 1
            result[day,endpoint] = snap
    return result,dict(cache_hits=hits,new_requests=requests)
