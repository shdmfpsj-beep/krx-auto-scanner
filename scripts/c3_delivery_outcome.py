"""Account for actual outcomes of TOP5, WATCH5 and unverified references."""
import argparse
import json
import os
from pathlib import Path


def pre_delivery_failure(root,stage,error,run_id):
    """Retain a known pre-send failure without inventing selection/finance data."""
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    receipt=json.loads((root/'receipt.json').read_text())
    current=root/'execution_outcome.json'
    if current.is_file():
        prior=json.loads(current.read_text())
        if prior.get('first_error'):return prior
    asof=receipt.get('asof',receipt.get('session_policy',{}).get('asof'))
    channels={}
    for family,name in [('top5','delivery_result'),('watch5','watch_delivery_result'),('review','review_delivery_result')]:
        row=dict(asof=asof,run_id=str(run_id),status='NOT_ATTEMPTED_FINANCIAL_ERROR',
            stage='FINANCIAL_PREFLIGHT',photos=[],telegram_photos_sent=0,
            selected=[],selected_count=0,reservation_path=None,sent_receipt_path=None)
        (root/(name+'.json')).write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n')
        channels[family]=dict(row,message_ids=[])
    result=dict(asof=asof,run_id=str(run_id),program_status='ERROR',operational_status='HOLD_DATA_INCOMPLETE',
        failure_stage=stage,first_error=error,downstream_stopped=True,selection_completed=False,
        telegram_photos_sent=0,total_telegram_photos_sent=0,delivery_reconciliation_errors=[],
        delivery_channels=channels)
    current.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return result


def finalize(root):
    root=Path(root)
    def read(name):return json.loads((root/name).read_text())
    result={}
    try:
        result=read('execution_outcome.json')
        if result.get('operational_status')=='SOURCE_DATA_ERROR' and result.get('downstream_started') is False:
            # Selection is deliberately absent after a source failure. Preserve
            # its first cause and explicit no-attempt receipts without reading it.
            return result
        if (result.get('failure_stage')=='FINANCIAL_COLLECTION' and result.get('downstream_stopped') is True
            and result.get('first_error')=='FINANCIAL_COLLECTION_DID_NOT_COMPLETE'
            and result.get('selection_completed') is False and result.get('total_telegram_photos_sent')==0):
            for name in ('delivery_result.json','watch_delivery_result.json','review_delivery_result.json'):
                row=read(name)
                if (row.get('photos')!=[] or row.get('telegram_photos_sent')!=0
                    or row.get('status')!='NOT_ATTEMPTED_FINANCIAL_ERROR'
                    or row.get('reservation_path') or row.get('sent_receipt_path')):
                    raise ValueError('PRE_SEND_FAILURE_CHANNEL_INTEGRITY')
            return result
        selection=read('financial_selection_research.json')
        state=selection['operational_status'];channels={};failed=[]
        for family,file in [('top5','delivery_result.json'),('watch5','watch_delivery_result.json'),('review','review_delivery_result.json')]:
            data=read(file);photos=data.get('photos',[])
            count=selection['selected_count'] if family=='top5' else len(data.get('selected',[]))
            channels[family]=dict(status=data['status'],selected_count=count,telegram_photos_sent=len(photos),
                message_ids=[p.get('telegram_message_id') for p in photos],
                images=[{k:p.get(k) for k in ('code','image','image_sha256','destination_matches')} for p in photos],
                reservation_path=data.get('reservation_path'),sent_receipt_path=data.get('sent_receipt_path'),reason=data.get('reason'))
            if data.get('telegram_photos_sent',0)!=len(photos):failed.append(family+'_COUNT_MISMATCH')
            if state in ('TOP5_READY','CASH_NO_ELIGIBLE'):
                allowed=('SENT','DRY_RUN') if family=='top5' and state=='TOP5_READY' else ('CASH',) if family=='top5' else ('SENT','DRY_RUN','EMPTY','NOT_APPLICABLE')
                if data['status'] not in allowed:failed.append(family+'_DELIVERY_'+data['status'])
                if data['status']=='SENT' and (count!=len(photos) or not photos or any(
                    type(p.get('telegram_message_id')) is not int or p['telegram_message_id']<=0 or p.get('destination_matches') is not True for p in photos)):
                    failed.append(family+'_SENT_EVIDENCE_INVALID')
            elif photos:failed.append(family+'_SENT_DURING_HOLD_OR_ERROR')
        result.update(selection_operational_status=state,delivery_channels=channels,
            total_telegram_photos_sent=sum(r['telegram_photos_sent'] for r in channels.values()),
            delivery_reconciliation_errors=failed)
        if failed:result.update(operational_status='ERROR',program_status='ERROR')
    except (OSError,KeyError,ValueError,TypeError) as error:
        if result.get('first_error'):
            result.update(operational_status='ERROR',program_status='ERROR',error='DELIVERY_RECONCILIATION_'+type(error).__name__)
        else:
            result=dict(operational_status='ERROR',program_status='ERROR',error='DELIVERY_RECONCILIATION_'+type(error).__name__)
    root.mkdir(parents=True,exist_ok=True)
    (root/'execution_outcome.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print('C3_FINAL_DELIVERY_OUTCOME',json.dumps(result,ensure_ascii=False))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as stream:
            stream.write('\n### C3 final delivery outcome\n\n'+json.dumps(result,ensure_ascii=False)+'\n')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    r=finalize(p.parse_args().root);raise SystemExit(1 if r['operational_status']=='ERROR' else 0)
