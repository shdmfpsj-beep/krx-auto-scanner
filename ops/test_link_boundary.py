import json, re
from unittest import TestCase
from preopen_slack_wire import fingerprint
from preopen_fit import post, length
from diagnose_labels import inspect_reply

class LinkBoundary(TestCase):
    def setUp(self):
        self.raw=r'{"rows":[{"source":"https\u003a\u002f\<http://u002fwww.example.org|u002fwww.example.org>\u002fitem?id=12"}]}'

    def test_exact_labels(self):
        text,count=inspect_reply(self.raw)
        self.assertEqual(count,1)
        self.assertEqual(json.loads(text)['rows'][0]['source'],'https://www.example.org/item?id=12')

    def test_ambiguous_labels_block(self):
        for bad in (self.raw.replace("|u002fwww.","|u002fother."),self.raw.replace("http:","https:"),
                    self.raw.replace("source","finding"),self.raw+" trailing",
                    self.raw.replace('"rows":','"rows":[],"rows":')):
            with self.assertRaises(ValueError):inspect_reply(bad)

    def test_url_escape_roundtrip(self):
        u='https://www.example.org/a.b?x=1'
        raw=json.dumps(u).replace(':',r'\u003a').replace('/',r'\u002f').replace('.',r'\u002e')
        self.assertFalse(any(c in raw for c in ':/.' ))
        self.assertEqual(json.loads(raw),u)

    def test_both_sizes(self):
        for v in (False,True):
            p=dict(packet_id='TEST-v1',candidates=[dict(code='123456')])
            if v:p.update(schema='catalyst-v2-review-request',request_id='TEST-new',
                          cutoff='2026-12-24T08:35:00+09:00',codes=['123456'])
            t=post(dict(payload=p,fingerprint=fingerprint(p),tasks="a"*(4120 if v else 80)))
            self.assertIn(r'\u002e',t)
            self.assertLessEqual(length(t),4900)
