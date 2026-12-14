"""Research-only verification of archived classifications and calendar metadata."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

RESULT_SHA = 'efdba0d58f876a59fc46c636ed83b8c3ea228b78ab788c4d7466e7a5d46031bc'

def archive(path):
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=RESULT_SHA:
            raise ValueError('WRONG_ARTIFACT')
    with ZipFile(path) as z:
        d=json.loads(z.read('WORK_20261211_results.json'))
    rows={x['code']:x for x in d['rows']}
    assert len(d['rows'])==len(rows)==31
    assert dict(Counter(r['before'] for r in rows.values()))==d['before']
    assert dict(Counter(r['after'] for r in rows.values()))==d['after']
    assert d['contract']['decision']=='HOLD' and not d['contract']['top']
    assert d['contract']['telegram_sends']==0 and d['preflight_block']=='NO_ELIGIBLE_TOP'
    moved=[r for r in rows.values() if (r['before'],r['after'])==('REVIEW','WATCH')]
    assert len(moved)==15 and all(not r['core_pass'] for r in moved)
    assert Counter(r['price_state'] for r in moved)=={
        'NO_CONFIRMED_ENTRY_BAND':14,'TOO_FAR_ABOVE_BAND':1}
    assert {c for c,r in rows.items() if (r['before'],r['after'])==('WATCH','REVIEW')}=={'005380','012200'}
    assert all(rows[c]['core']['references']['rights']=='CHECK_HISTORICAL_ADJUSTMENT'
               for c in ('005380','012200'))
    assert rows['468530']['after']=='EXCLUDED' and 'PHARMA_BIO_OFFICIAL_PRODUCT' in rows['468530']['reasons']
    assert all(rows[c]['after']=='REVIEW' and rows[c]['core']['states']['rights']!='CLEAR'
               for c in ('473980','439260','011210','039130'))
    return Counter((r['before'],r['after']) for r in rows.values())

def invalid_calendar(path):
    spec=importlib.util.spec_from_file_location('pinned_work_minimum',path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    now=datetime.fromisoformat('2026-12-14T08:10:00+09:00')
    expiry='2026-12-14T15:30:00+09:00'
    panel='b'*64
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        def check(start,through,observed,explicit_empty):
            doc={'field':'rights','basis':'EFFECTIVE_PRICE_EVENTS','complete':True,
                 'status':'SUCCESS','markets':['KOSPI','KOSDAQ'],'total':0,'rows':[],
                 'explicit_empty':explicit_empty,'from':start,'through':through,
                 'observed_at':observed,'categories':sorted(mod.EVENTS),'corrections_included':True}
            raw=json.dumps(doc).encode()
            digest=hashlib.sha256(raw).hexdigest()
            (root/digest).write_bytes(raw)
            (root/'manifest.json').write_text(json.dumps({'asof':'20261211','price_set':panel,
                 'lists':{'rights':{'sha256':digest,'url':'https://data.krx.co.kr/fixture'}}}))
            return mod.select(mod.batch(root,'20261211',panel,'20260915',expiry,now),
                              '000001','KOSPI').get('rights',{}).get('state','UNKNOWN')
        return dict(valid=check('20260915',expiry,now.isoformat(),True),
                    malformed_start=check('20260900',expiry,now.isoformat(),True),
                    truncated=check('20260915','2026-12-14T15:29:00+09:00',now.isoformat(),True),
                    late=check('20260915',expiry,'2026-12-14T08:11:00+09:00',True),
                    implicit_empty=check('20260915',expiry,now.isoformat(),False))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('result',type=Path)
    p.add_argument('minimum_module',type=Path)
    a=p.parse_args()
    print(archive(a.result))
    print(invalid_calendar(a.minimum_module))
