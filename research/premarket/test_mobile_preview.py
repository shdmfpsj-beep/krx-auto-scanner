import io
import json
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageChops, PngImagePlugin

from mobile_preview import composite, original_chart, sha_bytes, value_lines
from pivot_timing_audit import audit_band


class TestMobilePreview(unittest.TestCase):
    def setUp(self):
        self.asof='20261201'
        self.i={'asof':self.asof,'asof_close':1000,'code':'000001','entry_low':975,'entry_high':1000,
                'stop_ref':950,'status':'NEAR_ENTRY','financial_verdict':'PASS','top5':True}
        self.r={'code':'000001','close':1000,'record_source':'ARCHIVED_NEXTGEN',
                'archived_native_decision':{k:self.i[k] for k in ('status','financial_verdict','top5')},
                'archived_native_price_fields':{k:self.i[k] for k in ('entry_low','entry_high','stop_ref')}|{'entry_status':'NEAR_ENTRY'},
                'archived_structure_timing':{'risk_audit':audit_band(975,1000,950)},
                'attention_context':{'data':'OBSERVED','market_share_5d_vs_prior20_multiple':1.49,'turnover_rank_move_5d_pp':12.9}}

    def test_gate_and_same_archive_price_cannot_be_replaced_by_sidecar(self):
        with self.assertRaisesRegex(ValueError,'SIDECAR_NATIVE_GATE_MISMATCH'):
            value_lines(self.asof,self.r|{'archived_native_decision':{'top5':False}},self.i)
        with self.assertRaisesRegex(ValueError,'SIDECAR_NATIVE_PRICE_MISMATCH'):
            value_lines(self.asof,self.r,self.i|{'stop_ref':951})

    def test_top5_keeps_known_prices_without_pretending_to_be_filled(self):
        lines=value_lines(self.asof,self.r,self.i)
        self.assertIn('기준일 종가',lines[0])
        self.assertIn('950원',lines[1])
        self.assertIn('순매수 수급이 아님',lines[3])
        self.r['archived_structure_timing']['risk_audit']['risk_pct_at_original_upper']=4.9
        with self.assertRaisesRegex(ValueError,'ARCHIVED_RISK'):
            value_lines(self.asof,self.r,self.i)

    def test_optional_direction_label_does_not_change_original_prices(self):
        bare=value_lines(self.asof,self.r,self.i)
        r=self.r|{'direction_context':{'label':'ATTENTION_WITH_COUNTEREVIDENCE',
                  'scope':'DESCRIPTIVE_NOT_SCORE_OR_ADMISSION'}}
        contextual=value_lines(self.asof,r,self.i)
        self.assertEqual(contextual[:2],bare[:2])
        self.assertIn('가격 강세와 불일치',contextual[2])

    def test_turnover_persistence_and_price_warning_can_share_one_line(self):
        r=self.r|{'direction_context':{'label':'ATTENTION_WITH_COUNTEREVIDENCE',
                  'scope':'DESCRIPTIVE_NOT_SCORE_OR_ADMISSION'},
                  'attention_persistence_context':{'label':'ONE_DAY_DOMINANT_SHOCK',
                  'scope':'DESCRIPTIVE_NOT_SCORE_OR_ADMISSION'}}
        emitted=value_lines(self.asof,r,self.i)
        self.assertIn('가격 강세와 불일치',emitted[2])
        self.assertIn('하루 집중',emitted[2])
        self.assertEqual(emitted[:2],value_lines(self.asof,self.r,self.i)[:2])

    def test_missing_financial_approval_cannot_get_footer_entry_numbers(self):
        i=self.i|{'status':'REVIEW_REQUIRED','financial_verdict':'REVIEW_REQUIRED','top5':False}
        r=self.r|{'archived_native_decision':{k:i[k] for k in ('status','financial_verdict','top5')}}
        lines=value_lines(self.asof,r,i)
        self.assertIn('재무 확인',lines[0])
        self.assertNotIn('950원',lines[1])

    def test_original_chart_verified_by_manifest_hash_and_identity(self):
        raw=io.BytesIO()
        meta=PngImagePlugin.PngInfo()
        meta.add_text('c3_candidate',json.dumps(self.i))
        Image.new('RGB',(1400,1710),'white').save(raw,format='PNG',pnginfo=meta)
        payload=raw.getvalue()
        def fixtures(digest):
            archive=io.BytesIO()
            with ZipFile(archive,'w') as z:
                item=self.i|{'image':'01_000001_all_candidate.png','image_sha256':digest}
                z.writestr('all_candidate_report/manifest.json',json.dumps(
                    {'schema':'C3_ALL_CANDIDATES_V2','asof':self.asof,'candidates':[item]}))
                z.writestr('all_candidate_report/'+item['image'],payload)
            archive.seek(0)
            return ZipFile(archive)
        with fixtures(sha_bytes(payload)) as z:
            checked,_,_=original_chart(z,self.asof,'000001')
            self.assertEqual(checked.size,(1400,1710))
        with fixtures('0'*64) as z:
            with self.assertRaisesRegex(ValueError,'ORIGINAL_CHART_DIGEST_MISMATCH'):
                original_chart(z,self.asof,'000001')

    def test_footer_preserves_original_pixels(self):
        font=Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
        if not font.exists():
            self.skipTest('Korean font not installed')
        src=Image.new('RGB',(1400,1710),'white')
        canvas=composite(src,('A','B','C','D'),'E',font)
        self.assertEqual(canvas.size,(1400,2045))
        self.assertIsNone(ImageChops.difference(src,canvas.crop((0,0,*src.size))).getbbox())


if __name__=='__main__':
    unittest.main()
