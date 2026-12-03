from unittest import TestCase

from attention_persistence import SCHEMA_PERSISTENCE
from staged_attention import enrich, sequence


class TestStagedAttention(TestCase):
    def setUp(self):
        self.days=['20261123','20261124','20261125','20261126','20261127']
        self.points={1:{'price_contained':True},2:{'turnover_step_only':True}}
        self.relative=[None,0,0,.9,.6]

    def test_known_date_separates_event_from_later_confirmation(self):
        closes=[99,100,100,102,103]
        early=sequence(self.days[:3],self.points,closes[:3],self.relative[:3])
        self.assertEqual(early['stage'],'EARLY_TURNOVER_AFTER_COMPRESSION')
        self.assertIsNone(early['followthrough_observed'])
        result=sequence(self.days,self.points,closes,self.relative)
        self.assertEqual(result['stage'],'PRICE_FOLLOWTHROUGH_OBSERVED')
        self.assertEqual(result['turnover_observed'],self.days[2])
        self.assertEqual(result['followthrough_observed'],self.days[3])
        self.assertEqual(result['known_asof'],self.days[4])

    def test_inverted_order_or_same_day_is_not_a_staged_signal(self):
        result=sequence(self.days,{2:{'turnover_step_only':True},4:{'price_contained':True}},
                        [100]*5,self.relative)
        self.assertEqual(result['stage'],'PRICE_SETUP_ONLY')
        simultaneous={4:{'turnover_step_only':True,'price_contained':True,'observed':True}}
        self.assertEqual(sequence(self.days,simultaneous,[100]*5,self.relative)['stage'],
                         'SIMULTANEOUS_NOT_STAGED')

    def test_refuses_extended_or_broken_sequence(self):
        for close,state in ((104,'ADVANCE_ALREADY_EXTENDED'),(98,'COMPRESSED_SETUP_LOST')):
            result=sequence(self.days,self.points,[100,100,100,101,close],self.relative)
            self.assertEqual(result['stage'],state)

    def test_pickup_on_breakdown_cannot_be_labeled_early(self):
        result=sequence(self.days[:3],self.points,[99,100,95],self.relative[:3])
        self.assertEqual(result['stage'],'COMPRESSED_SETUP_LOST')
        already_active={1:{'price_contained':True,'turnover_step_only':True},
                        2:{'turnover_step_only':True}}
        result=sequence(self.days[:3],already_active,[99,100,100],self.relative[:3])
        self.assertEqual(result['stage'],'UNLINKED_TURNOVER_STEP')

    def test_unconfirmed_or_market_wide_move_remains_unconfirmed(self):
        closes=[99,100,100,101,102]
        relative=[None,0,0,-.3,0]
        self.assertEqual(sequence(self.days[:4],self.points,closes[:4],relative[:4])['stage'],
                         'WAITING_FOR_PRICE_CONFIRMATION')
        self.assertEqual(sequence(self.days,self.points,closes,relative)['stage'],
                         'NO_FOLLOWTHROUGH_WITHIN_WINDOW')

    def test_overlay_only_adds_one_field_and_no_new_rows_or_approval(self):
        row={'record_source':'ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE','code':'000001',
             'close':100,'market':'KOSPI','archived_native_decision':None}
        date=self.days[4]
        aside={'asof':date,'rows':[row],'inputs':[],'order_enabled':False,
               'delivery_enabled':False,'selection_modified':False,'persistence_context_schema':SCHEMA_PERSISTENCE}
        event={'stage':'EARLY_TURNOVER_AFTER_COMPRESSION','known_asof':date}
        out=enrich(aside,[],{'000001':('KOSPI',100,event),
                             '000002':('KOSPI',200,event)},{})
        self.assertEqual(len(out['rows']),1)
        one=out['rows'][0]
        self.assertEqual(one['staged_attention_shadow']['existing_native_gate'],
                         'OBSERVATION_ONLY_NO_NATIVE_ADMISSION')
        self.assertEqual({k:v for k,v in one.items() if k!='staged_attention_shadow'},row)
        with self.assertRaisesRegex(ValueError,'IDENTITY'):
            enrich(aside,[],{'000001':('KOSPI',100,event|{'known_asof':'20261130'})},{})
