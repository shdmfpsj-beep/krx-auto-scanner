"""Materialize only the three prior WORK proofs for the dated DOTS replay."""
import os
from pathlib import Path
from c3_operating_recovery import GitHub
from c3_source_archive import verified_zip
PINS={
'accounts':(48914704783,16590569444,'3a7ab3d8593cf36e45ef3a4720fd26cee11c97d0ba80e97eb11d5ed8e1e8c64d'),
'risk':(48916913035,16590997871,'4a8ab087abfac07dd156cf06ce43c766d24a8d16d203e3f42a2c47c63eebb1a9'),
'residual':(48923222276,16594533388,'7583947ea6c39771dbf3769569cc1515d952908bada7d20bbef0d6fbf36a1a7e')}
if __name__=='__main__':
    client=GitHub(os.environ['GH_TOKEN'])
    for label,(run,aid,digest) in PINS.items():
        item=client.call(f'actions/artifacts/{aid}')
        if item['workflow_run']['id']!=run or item['digest']!='sha256:'+digest:raise ValueError('WRONG_ARCHIVE')
        (Path(os.environ['RUNNER_TEMP'])/(label+'.zip')).write_bytes(verified_zip(client,item))
