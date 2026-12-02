import hashlib
import json
from pathlib import Path
from c3_source_archive import LiveKRX, ENDPOINTS, check_rows, exclusive_bytes

class CachedKRX(LiveKRX):
    def __init__(self,key,capture,diagnostics,cache):
        super().__init__(key,capture,diagnostics)
        self.shared=Path(cache)
        self.shared.mkdir(parents=True,exist_ok=True)
        self.diagnostics=diagnostics
        self.destination=Path(capture)
    def fetch(self,day,endpoint):
        name=endpoint+'_'+day
        raw=self.shared/(name+'.json')
        meta=self.shared/(name+'.meta.json')
        if not raw.exists() and not meta.exists():
            rows=super().fetch(day,endpoint)
            for suffix in ('.json','.meta.json'):
                exclusive_bytes(self.shared/(name+suffix),(self.destination/(name+suffix)).read_bytes())
            return rows
        if not raw.is_file() or not meta.is_file():raise ValueError('RESEARCH_CACHE_INCOMPLETE')
        binary=raw.read_bytes();m=json.loads(meta.read_bytes())
        rows=json.loads(binary)['OutBlock_1']
        if (m['sha256']!=hashlib.sha256(binary).hexdigest() or m['asof']!=day or
            m['endpoint']!=endpoint or m['rows']!=len(rows) or m['file']!=raw.name):
            raise ValueError('RESEARCH_CACHE_INTEGRITY')
        check_rows(rows,day,next(k for k,v in ENDPOINTS.items() if v==endpoint))
        exclusive_bytes(self.destination/raw.name,binary)
        exclusive_bytes(self.destination/meta.name,meta.read_bytes())
        self.diagnostics['requests'].append(dict(day=day,endpoint=endpoint,status='RESEARCH_CACHE_HIT',rows=len(rows),sha256=m['sha256']))
        return rows
