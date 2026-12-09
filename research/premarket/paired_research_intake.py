"""Build the next research release and prior fixed-band observation together.

Archive IDs and true job completion must be verified in Actions before supplying them.
This is local, research-only. It cannot trigger a workflow or certify a trade.
"""
import argparse
from dataclasses import dataclass
from datetime import date
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from reality_delivery_gate import make_receipt
from ultimate_reality import mobile, run, attach_pump_business


@dataclass(frozen=True)
class Source:
    day: str
    path: Path
    sha: str
    completed: str
    run_id: str
    artifact_id: str

    @classmethod
    def parse(cls, values):
        d,p,s,t,r,a=values
        if not re.fullmatch(r'[0-9]{8}',d) or date.fromisoformat(d).strftime('%Y%m%d')!=d:
            raise ValueError('INVALID_ORIGIN_DAY')
        return cls(d,Path(p),s,t,r,a)

    def follow(self):
        return (self.path,self.sha,self.completed,self.run_id,self.artifact_id)


def verify_pair(old,new):
    if (new.day<=old.day or old.path.resolve()==new.path.resolve() or old.sha==new.sha
            or old.run_id==new.run_id or old.artifact_id==new.artifact_id):
        raise ValueError('NEED_TWO_DIFFERENT_ORDERED_NATIVE_ARCHIVES')


def generate(source, directory, commit, next_=None, dart=None):
    follow=next_.follow() if next_ else None
    body=run(source.path,source.sha,source.day,source.completed,
             follow=follow[:3] if follow else None)
    if dart:
        body=attach_pump_business(body,*dart)
    key=source.day+('-followed' if follow else '-latest')
    report=directory/(key+'.json')
    preview=directory/(key+'.html')
    report.write_text(json.dumps(body,ensure_ascii=False,indent=2),encoding='utf-8')
    preview.write_text(mobile(body),encoding='utf-8')
    verified=make_receipt(source.path,source.sha,source.day,report,preview,commit,source.run_id,
                          source.artifact_id,source.completed,pump_dart=dart,follow_spec=follow)
    (directory/(key+'.receipt.json')).write_text(json.dumps(verified,ensure_ascii=False,indent=2),encoding='utf-8')
    return verified


def build(old,new,output,commit,prior_dart=None):
    verify_pair(old,new)
    if output.exists() or not output.parent.is_dir():
        raise ValueError('OUTPUT_MUST_BE_NEW_DIRECTORY_WITH_EXISTING_PARENT')
    with TemporaryDirectory(prefix='.paired-research-',dir=output.parent) as temp:
        stage=Path(temp)/'bundle'
        stage.mkdir()
        prior=generate(old,stage,commit,next_=new,dart=prior_dart)
        latest=generate(new,stage,commit)
        if (prior['verified_followup']['session']!=latest['session']
                or prior['verified_followup']['source_artifact_id']!=latest['source_artifact_id']
                or prior['trade_approved'] is not False or latest['trade_approved'] is not False):
            raise ValueError('PAIR_RECEIPTS_DO_NOT_MATCH')
        (stage/'bundle.json').write_text(json.dumps({'followed':prior,'latest':latest,
             'trade_approved':False,'artifacts_verified_in_actions_by_caller':False},
             ensure_ascii=False,indent=2),encoding='utf-8')
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    fields=('ASOF','ZIP','SHA256','COMPLETED_AT','RUN_ID','ARTIFACT_ID')
    p.add_argument('--old',nargs=6,required=True,metavar=fields)
    p.add_argument('--new',nargs=6,required=True,metavar=fields)
    p.add_argument('--research-commit',required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--prior-pump-dart',type=Path,nargs=2)
    a=p.parse_args()
    build(Source.parse(a.old),Source.parse(a.new),a.out,a.research_commit,a.prior_pump_dart)
