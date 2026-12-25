import unittest,tempfile
from pathlib import Path
from datetime import timedelta
from test_global_catalyst_v2 import DAY,NOW,CUT,make_archive
from global_catalyst_v2 import digest
from catalyst_v2_bridge import prepare
from catalyst_v2_prepare_daily import prepare_once
from catalyst_v2_source_proof import bind

class EntryPointTests(unittest.TestCase):
    def test_one_build_and_stable_json(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); archive=root/"a.zip";make_archive(archive)
            calls=[]
            def build(*args):
                calls.append(1);return prepare(archive,DAY,now=NOW)
            p=prepare_once(root/"private",archive,DAY,"20261224",build=build,clock=lambda:NOW)
            q=prepare_once(root/"private",archive,DAY,"20261224",build=build,clock=lambda:NOW+timedelta(seconds=1))
            self.assertEqual(p,q);self.assertEqual(len(calls),1)
            self.assertTrue(p["prospective"] and p["no_send"])
            self.assertTrue((root/"private"/"20261224"/("catalyst_v2_"+DAY+".json")).is_file())

class ProofTests(unittest.TestCase):
    def setUp(self):
        self.orig=b"<html><body>Fixture issuer received confirmed order.</body></html>"
        self.biz=b"<html><body>Fixture business manufactures widgets.</body></html>"
        seen="2026-12-24T08:10:00+09:00"; pub="2026-12-24T07:00:00+09:00"
        self.o={"url":"https://example.com/news","body_sha256":digest(self.orig),"observed_at":seen,
                "available_at":pub,"content_type":"text/html"}
        self.b={"url":"https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261223000100",
                "body_sha256":digest(self.biz),"observed_at":seen,"available_at":pub,"content_type":"text/html","issuer_code":"000001"}
        self.row={"code":"000001","event_id":"fixture","source_url":self.o["url"],"business_source_url":self.b["url"],
                  "source_kind":"ORIGINAL_PUBLISHER","published_at":pub,"valid_until":"2026-12-25T08:35:00+09:00",
                  "tag":"TAILWIND","priced_in":"UNKNOWN","business_relation":"fixture widget order"}
        self.review={"reviewer_id":"R2","claimant_id":"R1","code":"000001","issuer_identifier":"000001",
                     "event_id":"fixture","tag":"TAILWIND","priced_in":"UNKNOWN","published_at":pub,
                     "business_relation":"fixture widget order","source_body_sha256":digest(self.orig),
                     "business_body_sha256":digest(self.biz),"original_claim_confirmed":True,"business_link_confirmed":True,
                     "source_excerpt":"Fixture issuer received confirmed order.",
                     "business_excerpt":"Fixture business manufactures widgets."}
    def call(self,reviewer="R2"):
        return bind(self.row,self.o,self.orig,self.b,self.biz,self.review,CUT,authenticated_reviewer=reviewer)
    def test_archived_bytes_and_review_bound(self):
        self.assertEqual(self.call()["status"],"ORIGINAL_BYTES_AND_INDEPENDENT_REVIEW_BOUND")
    def test_untrusted_review_or_late_capture_refused(self):
        self.assertEqual(self.call("R1")["tag"],"UNKNOWN")
        self.o["observed_at"]="2026-12-24T08:36:00+09:00"
        self.assertEqual(self.call()["tag"],"UNKNOWN")
    def test_wrong_company_and_excerpt_refused(self):
        self.b["issuer_code"]="000099";self.assertEqual(self.call()["tag"],"UNKNOWN")
        self.b["issuer_code"]="000001";self.review["source_excerpt"]="Not in the original."
        self.assertEqual(self.call()["tag"],"UNKNOWN")

if __name__=="__main__":unittest.main()
