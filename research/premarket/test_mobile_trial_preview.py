import unittest
from mobile_trial_preview import _by_code, _study_codes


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


if __name__=='__main__':
    unittest.main()
