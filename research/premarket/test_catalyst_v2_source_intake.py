import csv
import io
import json
import unittest
import zipfile
from datetime import datetime
from global_catalyst_v2 import KST, digest
from catalyst_v2_source_intake import select_source, REPO_ID

class SourceIntakeTests(unittest.TestCase):
    def setUp(self):
        self.cutoff=datetime(2026,12,28,8,35,tzinfo=KST)
        self.sha="a"*40
        self.r={"id":7,"head_sha":self.sha,"head_branch":"main","status":"completed","conclusion":"success",
                "created_at":"2026-12-27T23:05:00Z","updated_at":"2026-12-27T23:20:00Z"}
        status={"schema":"global_sector_discovery_v1","collected_at_utc":"2026-12-27T23:06:00Z",
                "sector_observations":{"steel":{"articles_observed":1}}}
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            z.writestr("global_sector_news_status.json",json.dumps(status))
            z.writestr("global_sector_articles.csv","url,title,sector_id,seen_at_utc\nhttps://example.com/a,title,steel,2026-12-27T23:00:00Z\n")
        self.blob=b.getvalue()
        self.a={"name":"global-sector-morning","id":9,"expired":False,
                "created_at":"2026-12-27T23:19:00Z","updated_at":"2026-12-27T23:19:00Z",
                "size_in_bytes":len(self.blob),"digest":"sha256:"+digest(self.blob),
                "workflow_run":{"id":7,"head_sha":self.sha,"head_branch":"main","repository_id":REPO_ID,"head_repository_id":REPO_ID}}
        self.downloads=0
    def fetch(self,path,binary=False):
        if binary:
            self.downloads+=1
            return self.blob
        if "workflows/" in path:return {"total_count":1,"workflow_runs":[self.r]}
        return {"total_count":1,"artifacts":[self.a]}
    def test_upload_and_digest_gates_background(self):
        snap,record=select_source("gdelt",self.cutoff,self.fetch)
        self.assertEqual(record["status"],"BACKGROUND_ONLY")
        self.assertEqual(record["tag"],"UNKNOWN")
        self.assertFalse(record["source_truth_verified"])
        self.assertEqual(self.downloads,1)
        self.assertIsNotNone(snap)
    def test_start_stamp_cannot_override_late_upload(self):
        self.r["updated_at"]="2026-12-27T23:40:00Z"
        self.a.update(created_at="2026-12-27T23:39:00Z",updated_at="2026-12-27T23:39:00Z")
        snap,record=select_source("gdelt",self.cutoff,self.fetch)
        self.assertEqual(record["status"],"AFTER_CUTOFF")
        self.assertIsNone(snap)
        self.assertEqual(self.downloads,0)
    def test_tampered_archive_rejected(self):
        self.blob+=b"tampered"
        with self.assertRaisesRegex(ValueError,"ZIP_HASH"):
            select_source("gdelt",self.cutoff,self.fetch)
    def test_wrong_repository_not_used(self):
        self.a["workflow_run"]["repository_id"]=987
        snap,record=select_source("gdelt",self.cutoff,self.fetch)
        self.assertEqual(record["status"],"MISSING")
        self.assertIsNone(snap)
        self.assertEqual(self.downloads,0)
    def test_partial_list_rejected(self):
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_RUN_LIST"):
            select_source("gdelt",self.cutoff,lambda _:{"total_count":2,"workflow_runs":[self.r]})

if __name__=="__main__":unittest.main()
