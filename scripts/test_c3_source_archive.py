"""Transport limits and terminal source failures; real ZIPs run in separate CI."""
import copy
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from c3_source_archive import LiveKRX, exclusive_bytes, source_failure


class Response(io.BytesIO):
    status=200
    headers={'Content-Type':'application/json'}


class SourceTests(unittest.TestCase):
    def test_empty_json_is_retried_bounded_and_preserved(self):
        with tempfile.TemporaryDirectory() as root:
            calls=[];pauses=[];diag={'requests':[]}
            def open(*a,**kw):calls.append(1);return Response(b'{"OutBlock_1":[]}')
            live=LiveKRX('do-not-log-key',root,diag,opener=open,pause=pauses.append)
            with self.assertRaisesRegex(ValueError,'SOURCE_MARKET_MISSING'):live.fetch('20261127','stk_bydd_trd')
            self.assertEqual(len(calls),4);self.assertEqual(pauses,[10,30,60])
            for i in range(1,5):self.assertEqual((Path(root)/'rejected'/f'stk_bydd_trd_20261127.json.attempt{i}').read_bytes(),b'{"OutBlock_1":[]}')
            self.assertFalse((Path(root)/'stk_bydd_trd_20261127.json').exists())
            self.assertEqual(diag['requests'][0]['status'],'EMPTY_OUTBLOCK')
            self.assertNotIn('do-not-log-key',json.dumps(diag))

    def test_http_auth_failure_is_not_retried(self):
        with tempfile.TemporaryDirectory() as root:
            def open(*a,**kw):raise urllib.error.HTTPError('https://example/',403,'denied',{},None)
            live=LiveKRX('private',root,{'requests':[]},opener=open,pause=lambda *a:self.fail('auth retry'))
            with self.assertRaisesRegex(ValueError,'KRX_HTTP_403'):live.fetch('20261127','stk_bydd_trd')

    def test_transient_network_retries_are_bounded_and_sanitized(self):
        with tempfile.TemporaryDirectory() as root:
            calls=[];pauses=[];diag={'requests':[]}
            def open(*a,**kw):calls.append(1);raise urllib.error.URLError('credential-containing message')
            live=LiveKRX('private',root,diag,opener=open,pause=pauses.append)
            with self.assertRaisesRegex(ValueError,'KRX_TRANSPORT_URLError'):live.fetch('20261127','stk_bydd_trd')
            self.assertEqual(len(calls),4);self.assertEqual(pauses,[10,30,60])
            self.assertNotIn('credential',json.dumps(diag))

    def test_invalid_body_is_not_retried_and_original_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as root:
            live=LiveKRX('private',root,{'requests':[]},opener=lambda *a,**kw:Response(b'<html>bad gateway</html>'),pause=lambda *a:self.fail('body retry'))
            with self.assertRaisesRegex(ValueError,'KRX_INVALID_RESPONSE'):live.fetch('20261127','stk_bydd_trd')
            path=Path(root)/'rejected'/'stk_bydd_trd_20261127.json.attempt1'
            self.assertEqual(path.read_bytes(),b'<html>bad gateway</html>')
            with self.assertRaisesRegex(ValueError,'OVERWRITE_FORBIDDEN'):exclusive_bytes(path,b'new')

    def test_first_source_failure_is_preserved_if_reconciliation_is_called(self):
        from c3_delivery_outcome import finalize
        with tempfile.TemporaryDirectory() as root:
            receipt=dict(stage='DATA_COLLECTION',asof='20261127',error='ValueError: ORIGINAL_SOURCE_ERROR',candidates=[],telegram_photos_sent=0)
            outcome=source_failure(root,receipt,'123')
            final=finalize(root)
            self.assertEqual(final,outcome)
            self.assertEqual(final['first_error'],'ValueError: ORIGINAL_SOURCE_ERROR')


if __name__=='__main__':unittest.main()
