from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from entry_context_review import SOURCES, annotate, run


def inputs():
    day='20261201'
    expiry='2026-12-02T15:30:00+09:00'
    code='123456'
    base={'code':code,'name':'Example','entry_low':98,'entry_high':100,'stop_ref':95}
    o={'code':code,'first_selected_date':day,'initial_entry_low':98,'initial_entry_high':100,
       'initial_structural_stop':95}
    details={'plan_id':'PLAN1','original_plan':o,'entry_valid_until':expiry}
    p=base|details|{'entry_status':'NEAR_ENTRY','geometry_validated':True,'close':101,
                    'bars':[{}]*59+[{'date':day,'close':101}]}
    s=base|details|{'technical_status':'NEAR_ENTRY','asof_close':101}
    d=base|{'top5':True,'financial_verdict':'PASS','status':'NEAR_ENTRY'}
    m=d|{'geometry_validated':True,'asof_close':101,'entry_valid_until':expiry,'plan_id':'PLAN1'}
    state='TOP5_READY'
    return tuple({'schema':sch,'asof':day}|fields for (_,sch),fields in zip(SOURCES,(
        {'candidates':[p],'entry_valid_until':expiry},{'selected':[s],'operational_status':state},
        {'candidates':[d],'operational_status':state},
        {'candidates':[m],'selected_codes':[code],'entry_valid_until':expiry})))


class EntryContextReviewTests(TestCase):
    def test_default_cli_reads_and_writes_nothing(self):
        f=Path(__file__).with_name('entry_context_review.py')
        p=subprocess.run([sys.executable,str(f),'--root','missing','--out','invalid'],
                         capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(p.stdout)['state'],'DISABLED_NO_IO')

    def test_approved_existing_row_only(self):
        data=inputs()
        before=deepcopy(data)
        r=annotate(*data)
        self.assertEqual(data,before)
        self.assertFalse(r['delivery_enabled'])
        self.assertFalse(r['selection_modified'])
        (row,)=r['explanation_by_existing_code'].values()
        self.assertEqual(row['observation'],'SNAPSHOT_CLOSE_ABOVE_BAND_NO_CHASE')
        self.assertEqual(row['planned_risk_pct_at_archived_upper'],5)
        self.assertEqual(row['gap_pct_of_snapshot_close'],.9901)
        self.assertFalse(row['intraday_fill_confirmed'])

    def test_archived_cash_is_never_promoted(self):
        data=inputs()
        data[1].update(operational_status='CASH_NO_ELIGIBLE',selected=[])
        data[2]['operational_status']='CASH_NO_ELIGIBLE'
        data[3]['selected_codes']=[]
        for q in data[2:]:
            q['candidates'][0]['top5']=False
        self.assertEqual(annotate(*data)['explanation_by_existing_code'],{})

    def test_refuses_wrong_session_finance_membership_or_band(self):
        cases=[(1,None,'asof','20261130','INPUT_SCHEMA'),
               (2,'candidates','financial_verdict','REVIEW_REQUIRED','APPROVED_FINANCE'),
               (3,None,'selected_codes',[],'TOP5_MEMBERSHIP'),
               (1,'selected','stop_ref',96,'BAND_CHANGED'),
               (0,'candidates','entry_high',200,'EXCEEDS_CAP'),
               (3,'candidates','asof_close',102,'SNAPSHOT_CLOSE')]
        for ix, group,key,v,err in cases:
            data=inputs()
            r=data[ix][group][0] if group else data[ix]
            r[key]=v
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,err):
                annotate(*data)

    def test_source_and_existing_output_never_overwritten(self):
        with TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            root=tmp/'inputs'
            for (name,_),doc in zip(SOURCES,inputs()):
                f=root/name
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_text(json.dumps(doc))
            name='research-entry-context-demo.json'
            with self.assertRaisesRegex(ValueError,'OUTSIDE_SOURCE'):
                run(enabled=True,root=root,out=root/name)
            out=tmp/name
            with patch.object(Path,'read_bytes',side_effect=[b'{}']*4),                  patch('entry_context_review.annotate',side_effect=ValueError('invalid')):
                with self.assertRaisesRegex(ValueError,'invalid'):
                    run(enabled=True,root=root,out=out)
            self.assertFalse(out.exists())
            raw=[(root/f).read_bytes() for f,_ in SOURCES]
            with patch.object(Path,'read_bytes',side_effect=raw+[b'{}']):
                with self.assertRaisesRegex(ValueError,'SOURCE_CHANGED'):
                    run(enabled=True,root=root,out=out)
            self.assertFalse(out.exists())
            result=run(enabled=True,root=root,out=out)
            self.assertEqual(json.loads(out.read_text()),result)
            with self.assertRaises(FileExistsError):
                run(enabled=True,root=root,out=out)
