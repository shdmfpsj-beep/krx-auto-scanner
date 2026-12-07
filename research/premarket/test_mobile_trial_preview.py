import base64
import hashlib
import io
import json
import re
import unittest
from unittest.mock import patch
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, PngImagePlugin
from mobile_trial_preview import _by_code, _study_codes, chart_outputs, render, research_details


def comparison():
    return {'version':'ULTIMATE_RESEARCH_TRIAL_0_1','trade_approved':False,
            'delivery_enabled':False,'live_selection_changed':False,
            'comparison':{'status':'VERIFIED_ARCHIVED_COMPARISON','asof':'20261204',
                          'native_top5_count':1,'additional_trade_approved_count':0,
                          'additional_technical_count':1},
            'research_entry_plans':[{'code':'004370','trade_approved':False,
                                      'finance':'PENDING_INDEPENDENT_ISSUER_REVIEW'}],
            'research_watch_only':[{'code':'005300','trade_approved':False,
                                    'state':'WATCH_ONLY_NO_ENTRY_NO_FINANCE'}]}


class MobileTrialTests(unittest.TestCase):
    def test_distinct_classes(self):
        w,r=_study_codes(comparison(),'20261204',1)
        self.assertEqual((set(w),set(r)),({'005300'},{'004370'}))

    def test_mismatch_never_produces_cards(self):
        for day,n in [('20261203',1),('20261204',0)]:
            with self.subTest(day=day,n=n),self.assertRaisesRegex(ValueError,'MATCHED'):
                _study_codes(comparison(),day,n)

    def test_nothing_approved_or_duplicated(self):
        for cases in ('approve','duplicate','finance','bad_count'):
            x=comparison()
            if cases=='approve':
                x['research_entry_plans'][0]['trade_approved']=True
            elif cases=='duplicate':
                x['research_watch_only'][0]['code']='004370'
            elif cases=='finance':
                x['research_entry_plans'][0]['finance']='PASS'
            else:
                x['comparison']['additional_technical_count']=2
            with self.subTest(cases=cases),self.assertRaisesRegex(ValueError,'ROW_NOT_READ_ONLY'):
                _study_codes(x,'20261204',1)

    def test_index_rejects_untrusted_ids_and_duplicate_keys(self):
        for ids in (['000001','000001'],['<bad>'],[123456]):
            with self.subTest(ids=ids),self.assertRaisesRegex(ValueError,'CODE'):
                _by_code([{'code':v} for v in ids])


    def test_standalone_is_native_pixels_only_and_matches_html_chart(self):
        meta=PngImagePlugin.PngInfo()
        meta.add_text('sentinel','archive-only')
        raw=io.BytesIO()
        Image.new('RGB',(1400,1710),color=(1,2,3)).save(raw,format='PNG',pnginfo=meta)
        original=raw.getvalue()
        attached={'code':'002790','image':'native.png','image_sha256':hashlib.sha256(original).hexdigest()}
        outcome={'asof':'20261204','program_status':'COMPLETED','operational_status':'TOP5_READY',
                 'selected_count':1,'delivery_channels':{'top5':{'images':[attached]},
                 'watch5':{'images':[]},'review':{'images':[]}}}
        item={'code':'002790','name':'Native','top5':True,'geometry_validated':True,
              'financial_verdict':'PASS','image':'native.png','entry_low':96,'entry_high':100,'stop_ref':95}
        manifest={'asof':'20261204','schema':'C3_ALL_CANDIDATES_V2','selected_codes':['002790'],
                  'candidates':[item]}
        with ZipFile(io.BytesIO(),'w') as z:
            z.writestr('execution_outcome.json',json.dumps(outcome))
            z.writestr('all_candidate_report/manifest.json',json.dumps(manifest))
            z.writestr('all_candidate_report/native.png',original)
            captured={}
            with patch('mobile_trial_preview._native_names',return_value={'002790':'Native','005300':'Watch','004370':'Review'}):
                page=render(z,comparison(),'20261204',chart_codes=('002790',),chart_sink=captured)
            with Image.open(io.BytesIO(captured['002790'])) as clean, Image.open(io.BytesIO(original)) as src:
                self.assertEqual((clean.size,clean.info),((1400,1710),{}))
                self.assertEqual(clean.tobytes(),src.convert('RGBA').tobytes())
            self.assertEqual(base64.b64decode(re.search(r'data:image/png;base64,([^"]+)',page).group(1)),captured['002790'])
            for code in ('005300','004370'):
                with self.subTest(code=code),self.assertRaisesRegex(ValueError,'ARCHIVED_TOP5'):
                    render(z,comparison(),'20261204',chart_codes=(code,),chart_sink={})

    def test_research_geometry_is_labeled_without_inventing_r2(self):
        row={'entry_low':98,'entry_high':100,'structural_stop_close_rule':95,
             'first_resistance':112,'outside_band':'PASS',
             'observed_market_relative_5d_pp':.8,'observed_turnover_share_multiple':1.2}
        out=research_details(row)
        self.assertIn('112원 / 미확인',out)
        self.assertIn('5.00%',out)
        self.assertIn('미도달 PASS',out)
        for bad in ({'structural_stop_close_rule':94},{'first_resistance':99},
                    {'second_resistance':111},{'outside_band':'BUY'}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                research_details({**row,**bad})

    def test_standalone_destinations_are_distinct_and_preflighted(self):
        page=Path('/tmp/ultimate-mobile-standalone-test.html')
        a='/tmp/ultimate-mobile-standalone-code-a.png'
        b='/tmp/ultimate-mobile-standalone-code-b.png'
        pair=[('002790',a),('005300',b)]
        real_resolve=Path.resolve
        with patch.object(Path,'exists',return_value=False),patch.object(Path,'is_symlink',return_value=False):
            self.assertEqual(chart_outputs(pair,page),{code:Path(dest) for code,dest in pair})
            for invalid in ([pair[0],pair[0]],[pair[0],('005300',a)],
                            [pair[0],('005300',a.replace('/tmp/','/tmp/../tmp/'))],
                            [('002790',str(page))],pair*3):
                with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                    chart_outputs(invalid,page)
            def names(path,*args,**kwargs):
                return Path(a) if path == Path(b) else real_resolve(path,*args,**kwargs)
            with patch.object(Path,'resolve',names),self.assertRaisesRegex(ValueError,'INVALID'):
                chart_outputs(pair,page)


if __name__=='__main__':
    unittest.main()
