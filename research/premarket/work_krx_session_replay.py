"""Date-specific fixtures only, separated from the no-send daily entrypoint."""
from pathlib import Path
import sys,os
from zipfile import ZipFile
from work_krx_checkpoint import ANCHOR_DIGEST
from work_krx_sessions import run,require,read,digest
from c3_source_archive import expected_sessions,ENDPOINTS
def replay():
    tmp=Path(os.environ['RUNNER_TEMP'])
    raw=tmp/'work-original.zip'
    require(digest(raw.read_bytes())==ANCHOR_DIGEST[7:],'ARCHIVE')
    day='20261210'
    folder=tmp/'latest'
    (folder/'krx_source').mkdir(parents=True)
    with ZipFile(raw) as z:
        (folder/'shared_panel.json').write_bytes(z.read('shared_panel.json'))
        for d in expected_sessions(day):
            for ep in ENDPOINTS.values():
                for ext in ('.json','.meta.json'):
                    name=ep+'_'+d+ext
                    (folder/'krx_source'/name).write_bytes(z.read('krx_live_attempt/'+name))
    analysis=Path('evidence/replay/analysis')
    result=run(day,folder,analysis,Path('evidence/sessions')/day)
    require(result['decision']=='HOLD' and not result['signal_active'] and not result['top'],'ARCHIVE_SIGNAL')
    require(result['market']==read(analysis/'proof.json')['raw_market_symbols'],'COUNT')
if __name__=='__main__':replay()
