"""Real November 27 raw-response regressions. No send, order or ledger writes."""
import argparse
import copy
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
from c3_source_archive import archive_payloads, collect_source, same_session_archive, source_failure, write
from c3_schedule_guard import verified_pre_delivery_failure, completed_state
from c3_delivery_authorization import approved_manual_delivery
from c3_balanced_validation import embedded, recent_signals
from c3_balanced_financials import collect_balanced, SnapshotCache, digest
from c3_top5_financial_selection import INDEPENDENT_POLICY, REVIEW_SCOPE, financial_review_candidates, select, attach_support_evidence
from c3_candidate_decisions import report, save

ASOF='20261127'
SUCCESS_SHA='a81a83fbb31ce1cb2f50cc5c9b974799b4803d002062fc9345a15406678f63a5'
FAILURE_SHA='e225ffc5af28c9e22a588307803f8b00ca102baceb27bbca85ba2b6eb38d7ff5'
REPO=Path(__file__).resolve().parents[1]


def bundle(binary):
    with zipfile.ZipFile(io.BytesIO(binary)) as source:
        return {n:json.loads(source.read(n)) for n in source.namelist() if '/' not in n and n.endswith('.json')}


def rejects(call):
    try:call()
    except (ValueError,KeyError):return
    raise AssertionError('INVALID_SOURCE_ACCEPTED')


def rebuild_financial(binary,root,geometry,pool):
    """Re-evaluate recorded official API responses, never copy financial verdicts."""
    cache=root/'financial_cache';observations={}
    with zipfile.ZipFile(io.BytesIO(binary)) as source:
        for name in source.namelist():
            if not name.startswith('financial_cache/') or name.endswith('/'):continue
            dest=root/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(source.read(name))
            if '/observations/46145202937/' in name:
                record=json.loads(source.read(name))
                if digest(record['payload'])!=record['sha256']:raise ValueError('RECORDED_FINANCIAL_SHA_MISMATCH')
                identity=record['identity'];key=json.dumps([identity['endpoint'],identity['params']],sort_keys=True)
                old=observations.get(key)
                if old is None or record['observed_at']>old['observed_at']:observations[key]=record
    def recorded(endpoint,params,key):
        record=observations.get(json.dumps([endpoint,params],sort_keys=True))
        if record is None:raise ValueError('RECORDED_FINANCIAL_RESPONSE_MISSING_'+endpoint)
        return copy.deepcopy(record['payload'])
    def no_document(*a,**kw):raise ValueError('RECORDED_DOCUMENT_MISSING')
    def forbidden(*a,**kw):raise AssertionError('REGRESSION_NETWORK_FORBIDDEN')
    stocks=[dict(ticker=c['code'],name=c['name']) for c in financial_review_candidates(geometry)]
    with patch('urllib.request.urlopen',forbidden):
        financial=collect_balanced(datetime.strptime(ASOF,'%Y%m%d').date(),stocks,'R'*40,
            datetime.now(ZoneInfo('Asia/Seoul')).date(),SnapshotCache(cache),request=recorded,
            get_corps=lambda key:json.loads((cache/'listed_corp_codes.json').read_text())['mapping'],
            document_fetch=no_document)
    financial.update(aggregate_policy=INDEPENDENT_POLICY,request_scope=REVIEW_SCOPE,
        regression_observation_mode='RECORDED_OFFICIAL_RESPONSES_REEVALUATED_NO_NEW_API')
    write(root/'financial_pool_gate.json',financial)
    selection=select(attach_support_evidence(geometry,pool),financial)
    write(root/'financial_selection_research.json',selection)
    return financial,selection


def run(success,failure,out):
    success,failure,out=Path(success),Path(failure),Path(out).resolve()
    if out.exists():raise ValueError('REGRESSION_OUTPUT_MUST_BE_NEW')
    out.mkdir(parents=True);results=[]
    good,bad=success.read_bytes(),failure.read_bytes()
    assert hashlib.sha256(good).hexdigest()==SUCCESS_SHA
    assert hashlib.sha256(bad).hexdigest()==FAILURE_SHA
    payloads,files,verification=archive_payloads(good,SUCCESS_SHA,ASOF)
    actual=bundle(bad);prior=bundle(good)
    def test(letter,evidence,call):
        try:
            call();results.append(dict(test=letter,status='PASS',evidence=evidence))
        except Exception as error:
            results.append(dict(test=letter,status='FAIL',evidence=evidence,error=type(error).__name__+': '+str(error)))
            raise
        finally:write(out/'scenarios.json',results)
    class Recorded:
        def __init__(self,failed=False,capture=None):self.failed=failed;self.calls=[];self.capture=capture
        def fetch(self,day,endpoint):
            self.calls.append((day,endpoint))
            if self.capture:
                self.capture.mkdir(parents=True,exist_ok=True)
                for name in [endpoint+'_'+day+'.json',endpoint+'_'+day+'.meta.json']:
                    (self.capture/name).write_bytes(files[name])
            return [] if self.failed else copy.deepcopy(payloads[(day,endpoint)])
    class Client:
        token='unused-offline'
        def call(self,path):
            if '/artifacts?' in path:return dict(artifacts=[dict(id=15263223371,name='c3-top5-daily-classic-per-stock',digest='sha256:'+SUCCESS_SHA)])
            return dict(workflow_runs=[dict(id=46145202937,status='completed',event='workflow_dispatch',head_branch='main',created_at='2026-11-28T12:32:53Z')])
    original=same_session_archive
    def archive(client,asof,diagnostics):return original(client,asof,diagnostics,download=lambda *a:good)
    def normal():
        rows,provenance=collect_source(ASOF,out/'A',env={},live=Recorded(capture=out/'A/krx_live_attempt'))
        assert len(rows)==120 and provenance['source']=='LIVE_KRX_API'
    test('A','120 actual successful raw responses replayed through the normal collection path; no new HTTP claim',normal)
    recovered={}
    def recovery():
        provider=Recorded(True)
        with patch('c3_source_archive.same_session_archive',archive):
            rows,provenance=collect_source(ASOF,out/'B',env={},client=Client(),live=provider)
        assert len(rows)==120 and provenance['source']=='VERIFIED_SAME_SESSION_ARCHIVE'
        assert len(provider.calls)==2
        recovered.update(rows=rows,provenance=provenance)
    test('B','Real empty November 27 response shape + SHA-verified Artifact 15263223371; only two live calls',recovery)
    def absent():
        with patch('c3_source_archive.same_session_archive',side_effect=ValueError('SOURCE_NO_VERIFIED_SAME_SESSION_ARCHIVE')):
            rejects(lambda:collect_source(ASOF,out/'C',env={},client=Client(),live=Recorded(True)))
        assert json.loads((out/'C/source_collection_diagnostics.json').read_text())['source']=='SOURCE_DATA_ERROR'
    test('C','Actual empty-response path; no archived source available',absent)
    test('D','November 27 ZIP rejected for November 26 target',lambda:rejects(lambda:archive_payloads(good,SUCCESS_SHA,'20261126')))
    test('E','Actual ZIP byte corruption rejected before parsing',lambda:rejects(lambda:archive_payloads(good[:-1]+bytes([good[-1]^1]),SUCCESS_SHA,ASOF)))
    def missing():
        for remove in [('krx_source/ksq_bydd_trd_20261127.json',),tuple('krx_source/'+e+'_20261127.json' for e in ('stk_bydd_trd','ksq_bydd_trd'))]:
            stream=io.BytesIO()
            with zipfile.ZipFile(io.BytesIO(good)) as src,zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as dst:
                for name in src.namelist():
                    if name not in remove:dst.writestr(name,src.read(name))
            data=stream.getvalue();rejects(lambda:archive_payloads(data,hashlib.sha256(data).hexdigest(),ASOF))
    test('F','Real archive mutated to omit a market and then a full session; new outer hash cannot hide the missing raw files',missing)
    def stop():
        root=out/'G';receipt=copy.deepcopy(actual['receipt.json'])
        state=source_failure(root,receipt,'141142492267-regression')
        assert state['operational_status']=='SOURCE_DATA_ERROR' and state['total_telegram_photos_sent']==0
        assert state['first_error']=='ValueError: TODAY_60_SESSION_SOURCE_INCOMPLETE'
        assert not any((root/n).exists() for n in ['entry_geometry_audit.json','financial_pool_gate.json','qualified_chart_pool.json'])
        workflow=(REPO/'.github/workflows/c3_top5_daily_telegram.yml').read_text()
        for name in ['Research finance-first selection across technical pool','Deliver separate WATCH5 observation images','Deliver separate financially unverified reference images','Reconcile all three delivery channels and preserve failures']:
            step=workflow.split('      - name: '+name)[1].split('      - name: ')[0]
            assert "steps.collect.outcome == 'success'" in step and "source_validated == 'true'" in step
    test('G','Actual failed receipt generates terminal error with all three channels explicitly unattempted; workflow gates downstream',stop)
    run_meta=dict(id=46197645485)
    jobs=[dict(name='top5',steps=[dict(name='Validate delivery on every run; send only on scheduled main',conclusion='skipped')])]
    def rerun():
        assert verified_pre_delivery_failure(actual,ASOF,run_meta,jobs)
        assert verified_pre_delivery_failure(prior,ASOF,dict(id=46145202937),[])
        assert not verified_pre_delivery_failure(actual,'20261126',run_meta,jobs)
    test('H','Actual source failure and original zero-send HOLD artifacts; corresponding skipped send-step proof',rerun)
    def sent():
        for n in ('delivery_result.json','watch_delivery_result.json','review_delivery_result.json'):
            d=copy.deepcopy(prior);d[n].update(telegram_photos_sent=1,photos=[dict(telegram_message_id=123)])
            assert not verified_pre_delivery_failure(d,ASOF,dict(id=46145202937),[])
    test('I','Each actual zero-send channel mutated into a completed send; recovery refused',sent)
    def uncertain():
        for change in [dict(status='PARTIAL_ERROR',photos=[{}]),dict(reservation_path='reserved'),dict(status='RUNNING',stage='TELEGRAM_SEND')]:
            d=copy.deepcopy(actual);d['review_delivery_result.json'].update(change)
            assert not verified_pre_delivery_failure(d,ASOF,run_meta,jobs)
    test('J','Actual source failure mutated into partial/uncertain delivery or a reservation; recovery refused',uncertain)
    def expired():
        env=dict(GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REF_NAME='main',GITHUB_REPOSITORY='shdmfpsj-beep/krx-auto-scanner',
            C3_FINANCIAL_MODEL='balanced',C3_MANUAL_LIVE_DELIVERY='true',GITHUB_ACTOR='shdmfpsj-beep',GITHUB_TRIGGERING_ACTOR='shdmfpsj-beep',
            GITHUB_RUN_ATTEMPT='1',C3_APPROVAL_POLICY=INDEPENDENT_POLICY)
        rejects(lambda:approved_manual_delivery(env,ASOF,'2026-11-30T15:30:00+09:00',datetime(2026,11,30,15,31,tzinfo=ZoneInfo('Asia/Seoul'))))
    test('L','Actual signal expiry November 30 15:30 KST; owner delivery refused after expiry',expired)
    work=out/'N';work.mkdir();root=work/'output/c3_top5'
    env={k:v for k,v in os.environ.items() if k not in ('TELEGRAM_BOT_TOKEN','TELEGRAM_CHAT_ID','GH_TOKEN','GITHUB_TOKEN','KRX_AUTH_KEY','DART_API_KEY')}
    env.update(PYTHONPATH=str(REPO/'scripts'),GITHUB_EVENT_NAME='workflow_dispatch',C3_MANUAL_ASOF=ASOF,
        GITHUB_REF_NAME='source-regression-no-send',GITHUB_RUN_ID='raw-source-regression',C3_MANUAL_LIVE_DELIVERY='false',
        C3_FINANCIAL_MODEL='balanced',C3_APPROVAL_POLICY=INDEPENDENT_POLICY)
    def reanalyse():
        payload_file=out/'verified-payloads.json'
        write(payload_file,[dict(day=d,endpoint=e,rows=r) for (d,e),r in recovered['rows'].items()])
        # The production calculation, ingestion, 35% exclusion, ranking, geometry,
        # chart renderer and metadata all execute from scratch on verified raw rows.
        prefix='import c3_source_archive,json,time,urllib.request\n'
        prefix+='payloads={(r["day"],r["endpoint"]):r["rows"] for r in json.load(open('+repr(str(payload_file))+'))}\n'
        prefix+='c3_source_archive.collect_source=lambda *a,**kw:(payloads,'+repr(recovered['provenance'])+')\n'
        prefix+='time.sleep=lambda *a:None\n'
        prefix+='urllib.request.urlopen=lambda *a,**kw:(_ for _ in ()).throw(AssertionError("RAW_REPLAY_NETWORK_FORBIDDEN"))\n'
        code=prefix+embedded('Collect KRX sessions and render one classic image per stock')
        process=subprocess.run([sys.executable,'-c',code],cwd=work,env=env,capture_output=True,text=True)
        (out/'N-raw-collection.log').write_text(process.stdout+process.stderr)
        assert process.returncode==0,process.stdout[-500:]+process.stderr[-500:]
        receipt,geometry,pool=[json.loads((root/(n+'.json')).read_text()) for n in ['receipt','entry_geometry_audit','qualified_chart_pool']]
        assert receipt['source_integrity']['session_count']==60 and receipt['asof']==ASOF
        sessions=[b['date'] for b in pool['candidates'][0]['bars']] if pool['candidates'] else []
        blocked=recent_signals(ASOF,sessions,REPO/'receipts/c3_top5_daily',REPO/'reports/c3_paper/paper_ledger.json')
        geometry['candidates']=[c for c in geometry['candidates'] if c['code'] not in blocked]
        write(root/'entry_geometry_audit.json',geometry)
        write(root/'duplicate_signal_audit.json',dict(blocked_codes=sorted(blocked),sessions=20))
        financial,selection=rebuild_financial(good,root,geometry,pool)
        save(root,report(receipt,geometry,selection,financial))
        return receipt,geometry,pool,financial,selection
    state={}
    test('N','Full production market calculations rerun on all 165,952 raw rows; archived official financial responses re-evaluated',lambda:state.update(zip(['receipt','geometry','pool','financial','selection'],reanalyse())))
    def finish():
        selected=state['selection']
        assert selected['operational_status']=='CASH_NO_ELIGIBLE',selected.get('operational_status')
        from c3_top5_financial_preview import render
        images=render(state['pool'],selected,root/'financial_preview')
        write(root/'financial_preview/financial_preview_manifest.json',dict(asof=ASOF,images=images))
        process=subprocess.run([sys.executable,str(REPO/'scripts/c3_all_candidate_report.py'),
            '--pool',str(root/'qualified_chart_pool.json'),'--selection',str(root/'financial_selection_research.json'),
            '--financial',str(root/'financial_pool_gate.json'),'--out',str(root/'all_candidate_report')],env=env,capture_output=True,text=True)
        assert process.returncode==0,process.stderr
        for name in ['Build finance-first conditional signal delivery manifest','Validate delivery on every run; send only on scheduled main','Publish operational outcome without sending']:
            proc=subprocess.run([sys.executable,'-c',embedded(name)],cwd=work,env=env,capture_output=True,text=True)
            (out/(name.split()[0]+'.log')).write_text(proc.stdout+proc.stderr);assert proc.returncode==0,proc.stderr
        for script in ['c3_watch5_delivery.py','c3_review_delivery.py']:
            proc=subprocess.run([sys.executable,str(REPO/'scripts'/script),'--root',str(root)],cwd=work,env=env,capture_output=True,text=True)
            (out/(script+'.log')).write_text(proc.stdout+proc.stderr);assert proc.returncode==0,proc.stderr
        with patch.dict(os.environ,env,clear=True):
            from c3_delivery_outcome import finalize
            outcome=finalize(root)
        assert outcome['program_status']=='COMPLETED' and outcome['total_telegram_photos_sent']==0
        assert not (work/'receipts').exists()
    test('K','Recomputed actual market and financial evidence reaches normal CASH through all production delivery boundaries in DRY_RUN',finish)
    def separated():
        review=json.loads((root/'review_delivery_result.json').read_text())
        assert review['selected_count']<=5 and review['status'] in ('DRY_RUN','EMPTY')
        assert not state['selection']['selected']
        from PIL import Image
        for row in review['selected']:
            path=root/'review_unverified'/row['image']
            with Image.open(path) as image:assert image.size[0]==1400
            assert 'REVIEW' in row.get('signal','') or row.get('financial_verdict')=='REVIEW_REQUIRED'
    test('M','Actual unverified reference images remain separate from official TOP5; no financial promotion',separated)
    write(out/'summary.json',dict(asof=ASOF,source_run_id=46145202937,artifact_id=15263223371,sha256=SUCCESS_SHA,
        raw_verification=verification,scenarios=results,all_pass=all(r['status']=='PASS' for r in results),
        operating_reservations_created=False,telegram_photos_sent=0,
        fresh_live_api_test=False,scope='Actual raw-response replay and production DRY_RUN; main live run remains required'))
    print('C3_REAL_SOURCE_REGRESSION',len(results),'PASS',str(out))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--success',type=Path,required=True);p.add_argument('--failure',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.success,a.failure,a.out)
