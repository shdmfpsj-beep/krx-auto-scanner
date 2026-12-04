from unittest import TestCase

from combined_discovery import admission_block, independent_components


class OpportunityFunnelTests(TestCase):
    def test_hard_blockers_not_replaced_by_signal(self):
        base={'pharmaceutical_biotech_excluded':False,'overheated':False,'opportunity_scope':True,
              'trade_approved':False,'metrics':{'value20':2e9,'rs':.01}}
        self.assertIsNone(admission_block(base,False,False))
        self.assertEqual(admission_block(base,True,True),'NATIVE_20_SESSION_DUPLICATE')
        self.assertEqual(admission_block(base,True,False),'ALREADY_IN_NATIVE_PIPELINE')
        self.assertEqual(admission_block(base|{'pharmaceutical_biotech_excluded':None},False,False),
                         'BIO_EXCLUDED_OR_UNKNOWN')
        self.assertEqual(admission_block(base|{'overheated':True},False,False),'NATIVE_HEAT_OR_UNKNOWN')
        self.assertEqual(admission_block(base|{'opportunity_scope':False,
                                              'metrics':{'value20':2e9,'rs':-.01}},False,False),
                         'NATIVE_20_SESSION_RELATIVE_STRENGTH')

    def test_count_labels_are_mutually_unambiguous(self):
        a={'data':'OBSERVED','flag':'OBSERVED_ATTENTION_PICKUP'}
        s={'stage':'EARLY_TURNOVER_AFTER_COMPRESSION'}
        p={'positive_and_top_quartile':True}
        x={'transition_pass':True}
        self.assertEqual(independent_components(a,p,s,x),('TURNOVER','ESTABLISHED_PRICE'))
        self.assertEqual(independent_components(a,None,s,x),('TURNOVER','EMERGING_PRICE'))
        self.assertEqual(independent_components({'data':'MISSING'},p,s,x),())
