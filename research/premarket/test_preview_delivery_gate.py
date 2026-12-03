import io
import json
import unittest

from PIL import Image, PngImagePlugin

from mobile_preview import META, PROD_META, sha_bytes
from preview_delivery_gate import delivery_set, expected_wrapper_size, production_image


class TestGate(unittest.TestCase):
    def payload(self, size, info):
        b=io.BytesIO()
        m=PngImagePlugin.PngInfo()
        for k,v in info.items():
            m.add_text(k,json.dumps(v))
        Image.new('RGB',size,'white').save(b,format='PNG',pnginfo=m)
        return b.getvalue()

    def test_research_marker_fails_even_with_correct_hash_and_production_dimensions(self):
        p=self.payload((1400,1710),{META:{'delivery_enabled':False}})
        with self.assertRaisesRegex(ValueError,'RESEARCH_PNG_NOT_PRODUCTION'):
            production_image(p,(1400,1710),sha_bytes(p),'20261201','000001')

    def test_wrong_code_and_wrong_hash_fail_for_native_png(self):
        p=self.payload((1400,1710),{PROD_META:{'code':'000001','asof':'20261201'}})
        with self.assertRaisesRegex(ValueError,'PRODUCTION_PNG_IDENTITY_MISMATCH'):
            production_image(p,(1400,1710),sha_bytes(p),'20261201','000002')
        with self.assertRaisesRegex(ValueError,'PRODUCTION_PNG_HASH_MISMATCH'):
            production_image(p,(1400,1710),'0'*64,'20261201','000001')

    def test_extended_watch_height_follows_native_observation_flag(self):
        self.assertEqual(expected_wrapper_size('watch',{'watch_observation':True}),(1400,1990))
        self.assertEqual(expected_wrapper_size('watch',{}),(1400,1810))
        self.assertEqual(expected_wrapper_size('review',{}),(1400,1870))

    def test_wrapper_requires_exact_id_and_never_approved(self):
        ident={'code':'000001','asof':'20261201'}
        w={'candidate':ident,'trade_approved':False,'source_image_sha256':'native'}
        p=self.payload((1400,1810),{PROD_META:ident,'c3_watch5':w})
        self.assertEqual(production_image(p,(1400,1810),sha_bytes(p),'20261201','000001','c3_watch5',w),'native')
        with self.assertRaisesRegex(ValueError,'PRODUCTION_WRAPPER_GATE_MISMATCH'):
            production_image(p,(1400,1810),sha_bytes(p),'20261201','000001','c3_watch5',w|{'trade_approved':True})

    def test_delivery_list_asof_and_duplicate(self):
        with self.assertRaisesRegex(ValueError,'DELIVERY_ASOF_MISMATCH'):
            delivery_set({'asof':'20261201'},'20261202')
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):
            delivery_set({'asof':'20261201','photos':[{'code':'000001'}]*2},'20261201')


if __name__=='__main__':
    unittest.main()
