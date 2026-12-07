from unittest import TestCase
from research_capture_intent import plan_capture, assess_observation

class CaptureIntentTests(TestCase):
    DAY = "20261207"
    def test_delayed_runner_cannot_roll_to_next_date(self):
        m = plan_capture(self.DAY, "regular", "2026-12-08T04:59:55+09:00")
        self.assertEqual((m["intended_session"], m["status"], m["wait_seconds"]),
                         ("2026-12-07", "MISSED_PLANNED_WINDOW", 0))

    def test_wait_is_bounded(self):
        self.assertEqual(plan_capture(self.DAY,"regular","2026-12-07T06:25:00Z")["wait_seconds"],495)
        self.assertEqual(plan_capture(self.DAY,"regular","2026-12-07T06:24:59Z")["wait_seconds"],0)
        self.assertEqual(plan_capture(self.DAY,"regular","2026-12-07T06:40:00Z")["status"],
                         "MISSED_PLANNED_WINDOW")

    def test_naive_and_invalid_intent_refused(self):
        for day, at in ((self.DAY, "2026-12-07T15:25"), ("20261206", "2026-12-06T15:25+09:00"),
                        ("2026-12-7", "2026-12-07T15:25+09:00")):
            with self.subTest(day=day, at=at), self.assertRaises(ValueError):
                plan_capture(day, "regular", at)

    def test_wrong_date_and_unavailable_are_not_capture_success(self):
        x = {"phase":"regular","asof":"2026-12-08","error":"SOURCE_UNAVAILABLE"}
        self.assertEqual(assess_observation(self.DAY,"regular",x)["status"], "CAPTURE_DATE_MISMATCH")
        self.assertEqual(assess_observation(self.DAY,"regular",x|{"asof":self.DAY})["status"],
                         "SOURCE_UNAVAILABLE")
        self.assertEqual(assess_observation(self.DAY,"regular",None)["status"],"NO_CAPTURE")

    def test_same_day_timestamps_and_layers_stay_separate(self):
        x = {"phase":"regular","asof":self.DAY,"captured_at_kst":"2026-12-07T06:34:00Z",
             "capture_completed_at_kst":"2026-12-07T06:38:00Z","stocks":{"123456":{}},
             "provider_session_scope_verified":True}
        a = assess_observation(self.DAY,"regular",x)
        self.assertEqual(a["status"],"REGULAR_WINDOW_OBSERVATION_NOT_SESSION_CERTIFICATION")
        self.assertFalse(a["source_session_verified"])
        self.assertEqual(assess_observation(self.DAY,"regular",
            x|{"capture_completed_at_kst":"2026-12-07T06:40:00Z"})["status"],"MISSED_PLANNED_WINDOW")
        self.assertEqual(assess_observation(self.DAY,"regular",
            x|{"capture_completed_at_kst":"2026-12-07T06:33:59Z"})["status"],"MISSED_PLANNED_WINDOW")
        self.assertEqual(assess_observation(self.DAY,"after",x)["status"],"CAPTURE_LAYER_MISMATCH")
        self.assertEqual(assess_observation(self.DAY,"after",x|{
            "phase":"after","captured_at_kst":"2026-12-07T11:30:00Z",
            "capture_completed_at_kst":"2026-12-07T11:31:00Z"})["status"],"AFTERMARKET_DIAGNOSTIC_ONLY")
        self.assertEqual(assess_observation(self.DAY,"regular",x|{"stocks":{}})["status"],"NO_CAPTURE_ROWS")

    def test_eod_is_not_regular_or_native_proof(self):
        x = {"asof":self.DAY,"schema":"C3_K100_KRX_OPENAPI_COLLECTION_V65",
             "official_dataset_usable":True,"krx_eod_authenticated":True,"official_market_rows":2772}
        a = assess_observation(self.DAY,"official_eod",x)
        self.assertEqual(a["status"],"OFFICIAL_DAILY_ROWS_RECHECK_SCOPE_AND_NATIVE")
        self.assertEqual(a["observed_rows"],2772)
        self.assertFalse(a["source_session_verified"])
        self.assertFalse(a["trade_approved"])
        self.assertEqual(assess_observation(self.DAY,"official_eod",x|{"official_market_rows":0})["status"],
                         "NO_USABLE_OFFICIAL_DAILY_ROWS")
