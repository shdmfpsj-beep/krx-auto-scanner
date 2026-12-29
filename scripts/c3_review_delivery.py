"""Separate unverified reference images and receipts; never authorizes a buy."""
import argparse
import json
import os
from pathlib import Path
from c3_watch5_delivery import run, write


# User preference: do not send legacy C3 financially unverified reference images.
# Keep TOP5, WATCH5, SWING and their original delivery paths unchanged.
REFERENCE_TELEGRAM_ENABLED = False


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=Path('output/c3_top5'))
    root=parser.parse_args().root
    if REFERENCE_TELEGRAM_ENABLED:
        result=run(root,review=True)
    else:
        selection=json.loads((root/'financial_selection_research.json').read_text())
        result=dict(schema='C3_REVIEW_DELIVERY_V1',status='NOT_APPLICABLE',stage='COMPLETE',
            asof=selection.get('asof'),run_id=os.environ.get('GITHUB_RUN_ID'),
            selected=[],selected_count=0,photos=[],telegram_photos_sent=0,
            trade_approved=False,automatic_retry=False,reason='USER_DISABLED_LEGACY_REFERENCE_TELEGRAM')
        write(root/'review_delivery_result.json',result)
    print('C3_REVIEW_DELIVERY',json.dumps({k:result.get(k) for k in
        ('status','stage','asof','selected_count','telegram_photos_sent','reason','exception_type')}))
    raise SystemExit(1 if result['status'] in ('ERROR','PARTIAL_ERROR') else 0)


if __name__=='__main__':
    main()
