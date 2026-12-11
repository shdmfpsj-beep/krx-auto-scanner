"""Ordinary pushes remain offline audits. Explicit new request is no-send only."""
import json
import os
import re
from datetime import date
from pathlib import Path

def mode(event, payload):
    if event=='workflow_dispatch':
        target=(payload.get('inputs') or {}).get('asof')
    elif event=='push':
        message=(payload.get('head_commit') or {}).get('message','')
        m=re.fullmatch(r'Work: validate source (\d{8})',message)
        if not m:
            return False,'20261210'
        target=m[1]
    else:
        raise ValueError('UNSUPPORTED_EVENT')
    if not isinstance(target,str) or not re.fullmatch(r'\d{8}',target):
        raise ValueError('EXACT_TARGET_DATE_REQUIRED')
    date.fromisoformat(target)
    return True,target

if __name__=='__main__':
    live,target=mode(os.environ['GITHUB_EVENT_NAME'],json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text()))
    with open(os.environ['GITHUB_OUTPUT'],'a') as f: f.write(f'live={str(live).lower()}\n')
    with open(os.environ['GITHUB_ENV'],'a') as f: f.write(f'TARGET_DATE={target}\n')
