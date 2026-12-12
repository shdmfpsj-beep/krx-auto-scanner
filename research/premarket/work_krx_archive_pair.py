"""Offline test fixture preparation. Only immutable GitHub artifacts, no provider keys."""
from pathlib import Path
from datetime import datetime,timezone
import os,json
from zipfile import ZipFile
from c3_operating_recovery import GitHub
from c3_source_archive import verified_zip,write
from work_krx_checkpoint import initial_pins
from nextgen_resume_source import collect_resumed

def restore(root):
    root.mkdir(parents=True,exist_ok=False)
    client=GitHub(os.environ['GH_TOKEN'])
    now=datetime.now(timezone.utc)
    def materialize(a):
        path=root/(str(a['id'])+'.zip')
        path.write_bytes(verified_zip(client,a))
        return path
    calls=initial_pins(client,now,materialize)
    day='20261209'
    _,src=collect_resumed(day,root,calls,now,live=None)
    if src['requested'] or src['reused']!=120:raise ValueError('NOT_ARCHIVED')
    write(root/'shared_panel.json',dict(schema='C3_WORK_SHARED_RAW_PANEL_V1',asof=day,source=src,
        trade_approved=False,orders_enabled=False,regular_session_certified=False,corporate_actions_certified=False))
    a=client.call('actions/artifacts/16363303835')
    if a['digest']!='sha256:d120de42e5f856ea8605b38bdab0b647ae8822d243e63c0f821f26ba795bbed7' or a['workflow_run']['id']!=48465179818:raise ValueError('ISSUER_PIN')
    with ZipFile(materialize(a)) as z:
        (root/'issuer.json').write_bytes(z.read('issuer_evidence.json'))

if __name__=='__main__':restore(Path(os.environ['RUNNER_TEMP'])/'older')
