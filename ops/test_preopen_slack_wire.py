"""Network-free regression test for the proposed Slack transport adapter."""
import unittest
from preopen_slack_wire import build_post,verify_root,adapt_replies,fingerprint

class WireTests(unittest.TestCase):
    def setUp(self):
        self.req={"payload":{"candidates":[{"total":62.0}]},"fingerprint":""}
        self.req["fingerprint"]=fingerprint(self.req["payload"])
        self.cfg=dict(channel_id="CTEST",thread_ts="100.0",gpt_app="ATEST",attribution_member="UTEST")
        self.root=dict(channel="CTEST",ts="100.0",thread_ts="100.0",app_id="ATEST",
                       text=build_post(self.req,"[TEST]")+" *다음을 사용하여 보냄* <@UTEST>")
        self.reply=dict(channel="CTEST",ts="101.0",thread_ts="100.0",app_id="ATEST",
                        text='{"role":"GPT","trigger":"MANUAL"} *다음을 사용하여 보냄* <@UTEST>')
    def test_exact_root(self): self.assertTrue(verify_root(self.root,self.req,**self.cfg))
    def test_float_changed(self):
        root=dict(self.root,text=self.root["text"].replace("62.0","62"))
        with self.assertRaisesRegex(ValueError,"REQUEST_FINGERPRINT"):
            verify_root(root,self.req,**self.cfg)
    def test_edited_root_rejected(self):
        with self.assertRaisesRegex(ValueError,"ROOT_IDENTITY"):
            verify_root(dict(self.root,edited={"ts":"102.0"}),self.req,**self.cfg)
    def test_unknown_root_footer(self):
        with self.assertRaisesRegex(ValueError,"ROOT_WRAPPER"):
            verify_root(dict(self.root,text=self.root["text"].replace("UTEST","UOTHER")),self.req,**self.cfg)
    def test_verified_gpt_wrapper(self):
        updated=adapt_replies([self.reply],**self.cfg)[0]
        self.assertEqual(updated["text"],'{"role":"GPT","trigger":"MANUAL"}')
    def test_edited_reply_preserved(self):
        x=dict(self.reply,edited={"ts":"102.0"})
        self.assertEqual(adapt_replies([x],**self.cfg),[x])
    def test_wrong_app_preserved(self):
        x=dict(self.reply,app_id="AOTHER")
        self.assertEqual(adapt_replies([x],**self.cfg),[x])
    def test_wrong_member_preserved(self):
        x=dict(self.reply,text=self.reply["text"].replace("UTEST","UOTHER"))
        self.assertEqual(adapt_replies([x],**self.cfg),[x])
    def test_duplicate_replies_not_deduplicated(self):
        x=[self.reply,dict(self.reply,ts="102.0")]
        self.assertEqual(len(adapt_replies(x,**self.cfg)),2)
    def test_arbitrary_extra_text_preserved(self):
        x=dict(self.reply,text=self.reply["text"].replace("} ","} extra "))
        self.assertEqual(adapt_replies([x],**self.cfg),[x])

if __name__=="__main__": unittest.main()
