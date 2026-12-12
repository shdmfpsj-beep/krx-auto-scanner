"""Date-specific fixtures only, separated from the no-send daily entrypoint."""
from pathlib import Path
import sys,os
from zipfile import ZipFile
from work_krx_checkpoint import ANCHOR_DIGEST
from work_krx_sessions import run,require,read,digest
from c3_source_archive import expected_sessions,ENDPOINTS
def observations(tmp,day):
    from work_krx_ultimate_link import PINS
    import json
    docs=[]
    for key,name in [('accounts','core_public_handoff'),('risk','minimum_risk_evidence'),('residual','residual')]:
        path=tmp/(key+'.zip')
        require(digest(path.read_bytes())==PINS[key][2],'OBSERVATION_DIGEST')
        with ZipFile(path) as z:
            obj=json.loads(z.read(name+'.json'))
            require(obj['asof']==day and obj['trade_approved'] is False,'OBSERVATION_SCOPE')
            docs.append(obj)
    a,b,r=docs
    accounts={x['code']:x['archive'] for x in a['rows']}
    require(a['archive_period_count']==32 and b['preserved_periods']==32 and
            len(accounts)==len(b['rows'])==17 and not r['restriction_clearance'],'EVIDENCE_COUNT')
    result={}
    for row in b['rows']:
        code=row['code']
        result[code]=dict(periods={k:v['receipt'] for k,v in accounts[code].items() if isinstance(v,dict) and 'receipt' in v},
            audit=row['audit']['state'],capital=row.get('capital'),residual=r['issuers'].get(code,{}).get('listed_change'),
            use='REFERENCE_ONLY_NO_PIT_CLEARANCE',risk_clearance=False)
    print('ARCHIVED_ONLY',a['archive_period_count'],b.get('previous_dart_requests_reused'),b.get('additional_document_requests'),r['supplemental_requests'])
    return result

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
    result=run(day,folder,analysis,Path('evidence/sessions')/day,archive=observations(tmp,day))
    require(result['decision']=='HOLD' and not result['signal_active'] and not result['top'],'ARCHIVE_SIGNAL')
    require(result['market']==read(analysis/'proof.json')['raw_market_symbols'],'COUNT')
if __name__=='__main__':replay()
