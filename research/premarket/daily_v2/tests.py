from datetime import datetime
from source import target,KST,download
import hashlib, tempfile,os
from pathlib import Path
sessions='20261216 20261217 20261218 20261221 20261222'.split()
for stamp,pos in [('180759',0),('180800',1),('190759',1),('190800',2),('210800',2),('220800',3)]:
    now=datetime.strptime('202612'+stamp,'%Y%m%d%H%M').replace(tzinfo=KST)
    assert target(now,sessions)==tuple(sessions[pos:pos+2])
with tempfile.TemporaryDirectory() as d:
    here=os.getcwd()
    os.chdir(d)
    a=dict(id=1,digest='sha256:'+hashlib.sha256(b'ok').hexdigest(),expired=False)
    Path('1.zip').write_bytes(b'ok')
    download(a)
    Path('1.zip').write_bytes(b'bad')
    try: download(a)
    except ValueError: pass
    else: raise AssertionError('bad digest accepted')
    os.chdir(here)
print('CLOCK_6_AND_DIGEST_2_OK')
