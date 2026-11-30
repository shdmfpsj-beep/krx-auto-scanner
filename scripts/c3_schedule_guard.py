"""Admit one real daily operation; recover missing events without retrying sends."""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from c3_operating_recovery import GitHub, REPOSITORY, WORKFLOW
from c3_top5_session_policy import session_plan, KST

RECOVERY_WORKFLOW='c3_operating_recovery.yml'
RECOVERY_CRONS={'27 23 * * 0-4','57 23 * * 0-4'}
PREFIX='scheduled-recovery-'
ACTIVE={'queued','in_progress','waiting','requested','pending'}
ADMISSION_FAILURES={
    'GUARD_SIGNAL_EXPIRED','GUARD_MANUAL_NOT_AUTHORIZED',
    'GUARD_PRIOR_ARTIFACT_UNVERIFIED','GUARD_PRIOR_ARCHIVE_INTEGRITY',
    'GUARD_PRIOR_ARCHIVE_REDIRECT','GUARD_RUN_HISTORY_INCOMPLETE',
    'GUARD_RECEIPT_STATE_UNVERIFIED',
}


def marker(client,path):
    value=client.call('contents/'+path+'?ref=main',optional=True)
    if value.get('http_status')==404:return None
    if 'content' not in value:raise ValueError('GUARD_RECEIPT_STATE_UNVERIFIED')
    try:return json.loads(base64.b64decode(value['content'],validate=False))
    except (ValueError,TypeError,KeyError):raise ValueError('GUARD_RECEIPT_INTEGRITY') from None


def archive_outcome(client,run,admission=False):
    listing=client.call('actions/runs/'+str(run['id'])+'/artifacts?per_page=100')
    artifacts=listing.get('artifacts',[])
    if not isinstance(artifacts,list) or listing.get('total_count',len(artifacts))!=len(artifacts):
        raise ValueError('GUARD_PRIOR_ARTIFACT_HISTORY_INCOMPLETE')
    matches=[a for a in artifacts if a['name']==('c3-daily-admission' if admission else 'c3-top5-daily-classic-per-stock') and not a.get('expired')]
    if len(matches)!=1:raise ValueError('GUARD_PRIOR_ARTIFACT_UNVERIFIED')
    item=matches[0];expected=item.get('digest','')
    if not re.fullmatch(r'sha256:[0-9a-f]{64}',expected):raise ValueError('GUARD_PRIOR_ARCHIVE_DIGEST_MISSING')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    request=urllib.request.Request('https://api.github.com/repos/'+REPOSITORY+'/actions/artifacts/'+str(item['id'])+'/zip',
        headers={'Authorization':'Bearer '+client.token,'Accept':'application/vnd.github+json'})
    try:
        with urllib.request.build_opener(NoRedirect).open(request,timeout=30) as response:binary=response.read(100_000_001)
    except urllib.error.HTTPError as error:
        if error.code!=302:raise ValueError('GUARD_PRIOR_ARCHIVE_HTTP') from None
        url=error.headers.get('Location','');host=urlparse(url).hostname or ''
        if not url.startswith('https://') or not host.endswith(('.blob.core.windows.net','.actions.githubusercontent.com','.githubusercontent.com','.amazonaws.com')):
            raise ValueError('GUARD_PRIOR_ARCHIVE_REDIRECT')
        # Never forward repository credentials to the artifact storage host.
        with urllib.request.urlopen(url,timeout=60) as response:binary=response.read(100_000_001)
    if len(binary)>100_000_000 or hashlib.sha256(binary).hexdigest()!=expected[7:]:raise ValueError('GUARD_PRIOR_ARCHIVE_INTEGRITY')
    names=['execution_outcome.json','receipt.json','financial_selection_research.json','delivery_result.json','watch_delivery_result.json','review_delivery_result.json']
    if admission:names=['admission.json']
    with zipfile.ZipFile(io.BytesIO(binary)) as source:
        if len(source.namelist())!=len(set(source.namelist())) or any(Path(n).is_absolute() or '..' in Path(n).parts for n in source.namelist()):raise ValueError('GUARD_PRIOR_ARCHIVE_PATH')
        result={'_archive':dict(run_id=run['id'],artifact_id=item['id'],sha256=expected[7:],verified=True)}
        for name in names:
            if name not in source.namelist():continue
            if source.getinfo(name).file_size>5_000_000:raise ValueError('GUARD_PRIOR_RESULT_SIZE')
            result[name]=json.loads(source.read(name))
    return result


def completed_state(data,asof):
    if not all(n+'.json' in data for n in ('execution_outcome','receipt','financial_selection_research')):
        return 'BLOCKED_PREVIOUS_HOLD_OR_ERROR'
    outcome,receipt,selection=[data[n+'.json'] for n in ('execution_outcome','receipt','financial_selection_research')]
    if receipt.get('asof')!=asof:return 'OTHER_DATE'
    if outcome.get('asof')!=asof or selection.get('asof')!=asof:raise ValueError('GUARD_PRIOR_RESULT_DATE_MISMATCH')
    if outcome.get('program_status')!='COMPLETED' or outcome.get('operational_status') not in ('TOP5_READY','CASH_NO_ELIGIBLE'):
        return 'BLOCKED_PREVIOUS_HOLD_OR_ERROR'
    preview=data['delivery_result.json'].get('delivery_mode')=='PREVIEW'
    for family,name in [('top5','delivery_result'),('watch5','watch_delivery_result'),('review','review_delivery_result')]:
        result=data[name+'.json'];photos=result.get('photos',[])
        count=selection['selected_count'] if family=='top5' else len(result.get('selected',[]))
        status=result.get('status')
        if result.get('asof')!=asof or result.get('telegram_photos_sent',0)!=len(photos):raise ValueError('GUARD_PRIOR_DELIVERY_INTEGRITY')
        if status=='DRY_RUN' and not photos:preview=preview or bool(count);continue
        if count==0 and status in ('CASH','EMPTY','NOT_APPLICABLE') and not photos:continue
        if status!='SENT' or count!=len(photos) or not photos:return 'BLOCKED_PREVIOUS_SEND_UNCERTAIN'
        if any(type(p.get('telegram_message_id')) is not int or p['telegram_message_id']<=0 or
            p.get('destination_matches') is not True or not re.fullmatch(r'[0-9a-f]{64}',p.get('image_sha256','')) for p in photos):
            raise ValueError('GUARD_PRIOR_SEND_EVIDENCE_INVALID')
    return 'PREVIEW_ONLY' if preview else 'SKIP_COMPLETED'


def verified_admission_only(data,asof,run,jobs):
    """A skipped execution job plus a hash-verified admission failure is no send.

    Old admission errors did not store a target date. Accept only named guard
    failures from a direct owner run, never a generic ERROR or an unknown retry.
    The caller must still verify complete history and all current-day markers.
    """
    row=data.get('admission.json',{})
    archive=data.get('_archive',{})
    top5=next(j for j in jobs if j['name']=='top5')
    admit=next(j for j in jobs if j['name']=='admit')
    if (run.get('run_attempt',1)!=1 or top5.get('conclusion')!='skipped' or top5.get('steps') not in (None,[])
        or row.get('execute') is not False or archive.get('verified') is not True
        or archive.get('run_id')!=run['id']):return None
    if (row.get('asof')==asof and admit.get('conclusion')=='success'
        and str(row.get('status','')).startswith(('BLOCKED_','SKIP_'))):
        return 'ADMISSION_ONLY_NO_EXECUTION'
    owner=lambda key:run.get(key,{}).get('login')=='shdmfpsj-beep'
    failed=[s for s in admit.get('steps',[]) if s.get('conclusion')=='failure']
    if (run.get('event')=='workflow_dispatch' and run.get('head_branch')=='main'
        and owner('actor') and owner('triggering_actor')
        and admit.get('conclusion')=='failure' and len(failed)==1
        and failed[0].get('name')=='Admit only a missing, current, unreserved daily operation'
        and row.get('status')=='ERROR_STATE_UNVERIFIED'
        and row.get('exception_type')=='ValueError' and row.get('reason') in ADMISSION_FAILURES
        and row.get('automatic_retry') is False):
        return 'VERIFIED_ADMISSION_FAILURE_NO_EXECUTION'
    return None


def verified_hold_no_send(data,asof,run_id=None):
    outcome=data['execution_outcome.json']
    selection=data['financial_selection_research.json']
    if (data['receipt.json'].get('asof')!=asof or outcome.get('asof')!=asof or
        selection.get('asof')!=asof or outcome.get('program_status')!='COMPLETED' or
        outcome.get('operational_status')!='HOLD_DATA_INCOMPLETE' or
        selection.get('operational_status')!='HOLD_DATA_INCOMPLETE' or
        selection.get('selected_count')!=0 or selection.get('selected')!=[] or
        selection.get('signals')!=[] or outcome.get('telegram_photos_sent')!=0 or
        outcome.get('total_telegram_photos_sent')!=0 or outcome.get('delivery_reconciliation_errors')!=[]):
        return False
    channel_ids={data[n+'.json'].get('run_id') for n in ('delivery_result','watch_delivery_result','review_delivery_result')}
    if len(channel_ids)!=1 or None in channel_ids or (run_id is not None and channel_ids!={str(run_id)}):return False
    for name,expected in [('delivery_result','HOLD'),('watch_delivery_result','BLOCKED'),('review_delivery_result','BLOCKED')]:
        row=data[name+'.json']
        if (row.get('asof',asof)!=asof or row.get('status')!=expected or
            (name=='delivery_result' and row.get('asof')!=asof) or
            (name!='delivery_result' and (row.get('stage')!='PREFLIGHT' or row.get('selected')!=[] or row.get('selected_count')!=0)) or
            row.get('telegram_photos_sent')!=0 or row.get('photos',[])!=[] or
            row.get('message_ids',[])!=[] or row.get('reservation_path') or row.get('sent_receipt_path')):
            return False
    return True


def prior_jobs(client,run):
    listing=client.call('actions/runs/'+str(run['id'])+'/jobs?per_page=100')
    jobs=listing.get('jobs')
    if not isinstance(jobs,list) or listing.get('total_count',len(jobs))!=len(jobs):raise ValueError('GUARD_PRIOR_JOB_HISTORY_INCOMPLETE')
    if sorted(j.get('name') for j in jobs)!=['admit','top5'] or any(j.get('status')!='completed' for j in jobs):
        raise ValueError('GUARD_PRIOR_JOB_STATE_UNVERIFIED')
    return jobs


def verified_pre_delivery_failure(data,asof,run,jobs):
    """Allow only source-stage failures or the validated zero-send financial HOLD.

    Legacy source failures lack a TOP5 delivery file. The actual skipped TOP5
    delivery step and blocked auxiliary channel files must prove no request ran.
    A generic ERROR, partial delivery or missing evidence never qualifies.
    """
    receipt=data.get('receipt.json',{});outcome=data.get('execution_outcome.json',{})
    if receipt.get('asof',receipt.get('session_policy',{}).get('asof'))!=asof:return False
    channels=('delivery_result.json','watch_delivery_result.json','review_delivery_result.json')
    if (outcome.get('failure_stage')=='FINANCIAL_COLLECTION' and outcome.get('asof')==asof
        and outcome.get('first_error')=='FINANCIAL_COLLECTION_DID_NOT_COMPLETE'
        and outcome.get('downstream_stopped') is True and outcome.get('selection_completed') is False
        and outcome.get('telegram_photos_sent')==outcome.get('total_telegram_photos_sent')==0):
        top5=next(j for j in jobs if j['name']=='top5')
        send=next((s for s in top5.get('steps',[]) if s.get('name')=='Validate delivery on every run; send only on scheduled main'),{})
        finance=next((s for s in top5.get('steps',[]) if s.get('name')=='Evaluate dated OpenDART evidence for selected TOP5 (research only)'),{})
        if send.get('conclusion')!='skipped' or finance.get('conclusion') not in ('failure','cancelled'):return False
        return all((row:=data.get(name,{})).get('asof')==asof and row.get('run_id')==str(run['id'])
            and row.get('status')=='NOT_ATTEMPTED_FINANCIAL_ERROR' and row.get('stage')=='FINANCIAL_PREFLIGHT'
            and row.get('telegram_photos_sent')==0 and row.get('selected')==[] and row.get('photos')==[]
            and not row.get('reservation_path') and not row.get('sent_receipt_path') and not row.get('message_ids')
            for name in channels)
    if all(n in data for n in channels) and 'financial_selection_research.json' in data:
        if verified_hold_no_send(data,asof,run['id']):return True
    if (receipt.get('stage')!='DATA_COLLECTION' or receipt.get('status') not in ('HOLD_ERROR','SOURCE_DATA_ERROR')
        or receipt.get('telegram_photos_sent')!=0 or receipt.get('candidates')!=[]
        or not str(receipt.get('error','')).startswith(('ValueError: TODAY_60_SESSION_SOURCE_INCOMPLETE',
            'ValueError: SOURCE_DATA_ERROR','ValueError: PARTIAL_MARKET_','ValueError: KRX_'))):return False
    top5=next(j for j in jobs if j['name']=='top5')
    send=next((s for s in top5.get('steps',[]) if s.get('name')=='Validate delivery on every run; send only on scheduled main'),{})
    if send.get('conclusion')!='skipped':return False
    for name in channels:
        row=data.get(name)
        if row is None:
            if name!='delivery_result.json':return False
            continue
        if (row.get('run_id')!=str(run['id']) or row.get('asof',asof)!=asof
            or row.get('status') not in ('BLOCKED','NOT_ATTEMPTED_SOURCE_ERROR')
            or row.get('stage') not in ('PREFLIGHT','SOURCE_PREFLIGHT')
            or row.get('telegram_photos_sent')!=0 or row.get('photos',[])!=[]
            or row.get('selected',[])!=[] or row.get('selected_count',0)!=0
            or row.get('reservation_path') or row.get('sent_receipt_path') or row.get('message_ids',[])!=[]):return False
    if outcome.get('total_telegram_photos_sent',0)!=0 or outcome.get('telegram_photos_sent',0)!=0:return False
    return True


def assess(client,env,clock=None,recover=False,load_archive=archive_outcome):
    clock=clock or datetime.now(timezone.utc)
    event=env.get('GITHUB_EVENT_NAME')
    preview=(not recover and str(env.get('C3_MANUAL_LIVE_DELIVERY','')).lower()!='true'
        and (event=='workflow_dispatch' or (event=='push' and env.get('GITHUB_REF_NAME')=='main')))
    if (not preview and env.get('GITHUB_REF_NAME')!='main') or env.get('GITHUB_REPOSITORY')!=REPOSITORY:
        raise ValueError('GUARD_MAIN_CONTEXT_REQUIRED')
    if recover and (event!='schedule' or env.get('GITHUB_RUN_ATTEMPT')!='1'):
        raise ValueError('GUARD_RECOVERY_CONTEXT_NOT_AUTHORIZED')
    if not recover and not preview and event not in ('schedule','workflow_dispatch'):raise ValueError('GUARD_EVENT_NOT_AUTHORIZED')
    plan=session_plan(clock,env.get('C3_MANUAL_ASOF','') if not recover else '')
    result=dict(asof=plan['asof'],entry_valid_until=plan['entry_valid_until'],execute=False,status='CHECKING',
        checked_at=clock.isoformat(),automatic_retry=False,orders_enabled=False)
    if preview:
        return dict(result,status='PREVIEW_ONLY',execute=True)
    if (recover or event=='schedule') and plan['entry_session']!=clock.astimezone(KST).strftime('%Y%m%d'):
        return dict(result,status='SKIP_NON_ENTRY_SESSION')
    if datetime.fromisoformat(plan['entry_valid_until'])<=clock:raise ValueError('GUARD_SIGNAL_EXPIRED')
    if env.get('GITHUB_RUN_ATTEMPT','1')!='1':raise ValueError('GUARD_RETRY_REQUIRES_REVIEW')
    if not recover and event=='workflow_dispatch':
        from c3_delivery_authorization import approved_manual_delivery
        if not approved_manual_delivery(env,plan['asof'],plan['entry_valid_until'],clock):raise ValueError('GUARD_MANUAL_NOT_AUTHORIZED')
    workflow=client.call('actions/workflows/'+WORKFLOW)
    if workflow.get('state')!='active':raise ValueError('GUARD_WORKFLOW_NOT_ACTIVE')
    run_list=client.call('actions/workflows/'+WORKFLOW+'/runs?per_page=100');runs=run_list.get('workflow_runs')
    if not isinstance(runs,list) or type(run_list.get('total_count')) is not int or run_list['total_count']<len(runs):
        raise ValueError('GUARD_RUN_HISTORY_INCOMPLETE')
    own=str(env.get('GITHUB_RUN_ID',''))
    running=[r['id'] for r in runs if str(r['id'])!=own and r.get('head_branch','main')=='main' and r['status'] in ACTIVE]
    if running:return dict(result,status='SKIP_RUNNING',source_run_ids=running)
    for family in ('c3_top5_daily','c3_watch5_daily','c3_review_daily'):
        for day in (plan['asof'],datetime.strptime(plan['asof'],'%Y%m%d').strftime('%Y-%m-%d')):
            for suffix in ('.json','.sent.json'):
                path='receipts/'+family+'/'+day+suffix;observed=marker(client,path)
                if observed is not None:
                    if str(observed.get('asof','')).replace('-','')!=plan['asof']:raise ValueError('GUARD_RECEIPT_DATE_MISMATCH')
                    return dict(result,status='SKIP_EXISTING_DELIVERY_RESERVATION',reservation_path=path,source_run_id=observed.get('run_id'))
    since=datetime.fromisoformat(plan['source_session_close'])
    relevant=[r for r in runs if str(r['id'])!=own and r.get('head_branch','main')=='main' and
        r.get('event') in ('schedule','workflow_dispatch') and datetime.fromisoformat(r['created_at'].replace('Z','+00:00'))>=since]
    if run_list['total_count']>len(runs) and (not runs or datetime.fromisoformat(runs[-1]['created_at'].replace('Z','+00:00'))>=since):
        raise ValueError('GUARD_RUN_HISTORY_INCOMPLETE')
    # Direct owner dispatch only. No automatic retries and no incident dates/IDs.
    manual_recovery=(not recover and event=='workflow_dispatch'
        and env.get('GITHUB_ACTOR')=='shdmfpsj-beep' and env.get('GITHUB_TRIGGERING_ACTOR')=='shdmfpsj-beep'
        and env.get('GITHUB_RUN_ATTEMPT')=='1' and not env.get('C3_OPERATION_REQUEST_ID')
        and not env.get('C3_MANUAL_ASOF'))
    proofs=[]
    for run in relevant:
        if run['status']!='completed':
            if not recover and int(run['id'])>int(own or '0'):continue
            return dict(result,status='SKIP_RUNNING',source_run_id=run['id'])
        # An explicitly dated different target is not today's operation.
        title=run.get('display_title','');dated=re.search(r'C3 TOP5 \+ WATCH5 (\d{8})',title)
        if dated and dated.group(1)!=plan['asof']:continue
        if manual_recovery or run.get('conclusion')!='success':
            if run.get('run_attempt',1)!=1:
                return dict(result,status='BLOCKED_PREVIOUS_ATTEMPTS_UNVERIFIED',source_run_id=run['id'])
            jobs=prior_jobs(client,run)
            if next(j for j in jobs if j['name']=='top5').get('conclusion')=='skipped':
                admission=load_archive(client,run,admission=True)
                proof=verified_admission_only(admission,plan['asof'],run,jobs)
                if proof:
                    proofs.append(dict(run_id=run['id'],proof=proof,archive=admission.get('_archive')))
                    continue
                return dict(result,status='BLOCKED_PREVIOUS_SEND_UNCERTAIN',source_run_id=run['id'])
        if not manual_recovery and run.get('conclusion')!='success':return dict(result,status='BLOCKED_PREVIOUS_FAILED_RUN',source_run_id=run['id'])
        data=load_archive(client,run)
        if manual_recovery and verified_pre_delivery_failure(data,plan['asof'],run,jobs):
            proofs.append(dict(run_id=run['id'],proof='VERIFIED_PRE_DELIVERY_FAILURE',archive=data.get('_archive')))
            continue
        state=completed_state(data,plan['asof'])
        if state not in ('OTHER_DATE','PREVIEW_ONLY'):return dict(result,status=state,source_run_id=run['id'])
    return dict(result,status='RUN',execute=True,recovery_proofs=proofs,history_complete=True)


def recover_missing(client,env,event,clock=None,load_archive=archive_outcome):
    if event.get('schedule') not in RECOVERY_CRONS:raise ValueError('GUARD_RECOVERY_CRON_NOT_APPROVED')
    result=assess(client,env,clock,recover=True,load_archive=load_archive)
    if not result['execute']:return result
    path='receipts/c3_dispatch_daily/'+result['asof']+'.json'
    if marker(client,path) is not None:return dict(result,execute=False,status='SKIP_EXISTING_OR_UNCERTAIN_DISPATCH',reservation_path=path)
    request_id=PREFIX+result['asof']+'-'+env['GITHUB_RUN_ID']
    reservation=dict(asof=result['asof'],run_id=env['GITHUB_RUN_ID'],operation_request_id=request_id,
        state='RESERVED_BEFORE_DISPATCH_NO_AUTOMATIC_RETRY',created_at=result['checked_at'])
    try:
        reserved=client.call('contents/'+path,method='PUT',payload=dict(branch='main',message='Reserve one missing C3 daily dispatch '+result['asof'],
            content=base64.b64encode(json.dumps(reservation).encode()).decode()))
        if reserved.get('content',{}).get('path')!=path or not re.fullmatch(r'[0-9a-f]{40}',reserved.get('content',{}).get('sha','')):
            raise ValueError('GUARD_DISPATCH_RESERVATION_UNVERIFIED')
    except urllib.error.HTTPError as error:
        if error.code in (409,422):return dict(result,execute=False,status='SKIP_EXISTING_OR_UNCERTAIN_DISPATCH',reservation_path=path)
        raise
    response=client.call('actions/workflows/'+WORKFLOW+'/dispatches',method='POST',payload=dict(ref='main',
        inputs=dict(asof=result['asof'],financial_model='balanced',live_delivery=True,operation_request_id=request_id)))
    if response.get('http_status')!=204:raise ValueError('GUARD_DISPATCH_NOT_ACCEPTED_NO_RETRY')
    return dict(result,status='DISPATCH_ACCEPTED',reservation_path=path,operation_request_id=request_id,dispatch_http_status=204)


def verify_parent(env,asof,client=None):
    match=re.fullmatch(re.escape(PREFIX+asof+'-')+r'(\d+)',env.get('C3_OPERATION_REQUEST_ID',''))
    if not match:raise ValueError('GUARD_RECOVERY_PARENT_INVALID')
    client=client or GitHub(env.get('GH_TOKEN',''))
    run=client.call('actions/runs/'+match.group(1))
    if (run.get('event')!='schedule' or run.get('run_attempt')!=1 or run.get('head_branch')!='main' or run.get('path')!='.github/workflows/'+RECOVERY_WORKFLOW
        or run.get('repository',{}).get('full_name')!=REPOSITORY):raise ValueError('GUARD_RECOVERY_PARENT_INVALID')
    reservation=marker(client,'receipts/c3_dispatch_daily/'+asof+'.json')
    if not reservation or reservation.get('run_id')!=match.group(1) or reservation.get('operation_request_id')!=env['C3_OPERATION_REQUEST_ID']:
        raise ValueError('GUARD_RECOVERY_PARENT_RESERVATION_MISMATCH')
    return True


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--recover',action='store_true');args=parser.parse_args()
    root=Path('output/c3_schedule_guard');root.mkdir(parents=True,exist_ok=True)
    try:
        client=GitHub(os.environ['GH_TOKEN'])
        result=(recover_missing(client,os.environ,json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())) if args.recover else assess(client,os.environ))
    except Exception as error:
        result=dict(status='ERROR_STATE_UNVERIFIED',execute=False,automatic_retry=False,exception_type=type(error).__name__,
            reason=str(error) if type(error) is ValueError and str(error).startswith('GUARD_') else 'GUARD_FAILURE_NO_AUTOMATIC_RETRY')
        try:
            result.update(session_plan(datetime.now(timezone.utc),os.environ.get('C3_MANUAL_ASOF','')),
                checked_at=datetime.now(timezone.utc).isoformat(),failure_stage='ADMISSION',
                downstream_started=False,telegram_photos_sent=0)
        except (ValueError,TypeError):pass
    (root/'admission.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as stream:stream.write('execute='+str(result['execute']).lower()+'\n')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as stream:stream.write('### C3 daily admission / missing-event recovery\n\n'+json.dumps(result,ensure_ascii=False)+'\n')
    print('C3_SCHEDULE_GUARD',json.dumps(result,ensure_ascii=False))
    raise SystemExit(1 if result['status']=='ERROR_STATE_UNVERIFIED' else 0)


if __name__=='__main__':main()
