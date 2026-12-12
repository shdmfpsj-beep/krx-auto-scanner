from unittest import TestCase
from work_krx_minrisk_documents import current_opinion
class CurrentOpinion(TestCase):
    def test_current_not_prior(self):
        r=[dict(bsns_year='제11기 (당기)',adt_opinion='적정'),dict(bsns_year='제10기 (전기)',adt_opinion='의견거절')]
        self.assertEqual(current_opinion(r)['state'],'UNMODIFIED_OPINION_OBSERVED')
        self.assertEqual(current_opinion(r)['prior_rows_not_used'],1)
    def test_use_verified_cover_term_or_unknown(self):
        r=[dict(bsns_year='제11기',adt_opinion='적정'),dict(bsns_year='제10기',adt_opinion='의견거절')]
        self.assertEqual(current_opinion(r)['state'],'UNKNOWN')
        self.assertEqual(current_opinion(r,'11')['state'],'UNMODIFIED_OPINION_OBSERVED')
    def test_current_bad(self):
        self.assertEqual(current_opinion([dict(bsns_year='제11기 (당기)',adt_opinion='의견거절')])['state'],'ADVERSE_OPINION_OBSERVED')
