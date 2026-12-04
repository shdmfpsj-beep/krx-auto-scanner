import unittest
from statistics import mean
from bos_support import verify_p5_bos
from scanner import Bar


class BOSSupportTest(unittest.TestCase):
    def setUp(self):
        self.code = '000001'
        self.days = [str(i) for i in range(26)]
        self.bars = {}
        close = 100
        for i,d in enumerate(self.days):
            c = 121 if i == 24 else 100
            self.bars[d,self.code] = Bar(100, 120 if i==11 else 123 if i==24 else 105,
                  {5:75,17:85}.get(i,95),c,10,100*(c/close-1))
            close=c
        def p(k,kind,price):
            return dict(id=f'33:{kind}:{k}',kind=kind,center=k,known=k+3,price=price,degree='MAJOR')
        prior,high,low = p(5,'L',75),p(11,'H',120),p(17,'L',85)
        trace = [{'t':i} for i in range(26)]
        trace[23] |= dict(direction='UP_CANDIDATE',epoch=1)
        trace[24] |= dict(direction='UPTREND',epoch=2,events=['BOS_UP'],origin_verified=True,
                          protected_low_active=True,protected_low=85,major_high=high,major_low=low)
        self.row = dict(code=self.code,structure=dict(trace=trace,pivots=[prior,high,low]))
        self.pivots = {v['id']:v for v in [prior,high,low]}
        w = .25*mean([10]*11+[25,20,28])
        self.plan = dict(pattern='P5',trigger=24,support=dict(id='P5:24',known=24,low=85-w,high=85+w,
                         role='PROTECTED_HL',source_ids=['BOS_UP:24'],rationale='NEW_UP_BOS_PROTECTED_LOW'))

    def assert_valid(self):
        self.assertEqual(24,verify_p5_bos(self.row,self.plan,self.days,self.bars,self.pivots))

    def test_observed_bos_reconstructs_fixed_support(self):
        self.assert_valid()

    def test_maturity_does_not_use_later_price(self):
        del self.bars['25',self.code]
        self.assert_valid()

    def test_hypothetical_source_not_recognized(self):
        self.plan['support']['source_ids']=['BOS_UP:25']
        with self.assertRaisesRegex(ValueError,'INVALID_NATIVE_P5_SUPPORT'):
            self.assert_valid()

    def test_pre_breakout_close_does_not_verify(self):
        self.bars['24',self.code]=Bar(100,123,95,119,10,19)
        with self.assertRaisesRegex(ValueError,'BOS_CLOSE_OR_PROTECTED_LOW_NOT_VERIFIED'):
            self.assert_valid()

    def test_altered_band_does_not_verify(self):
        self.plan['support']['high']+=1
        with self.assertRaisesRegex(ValueError,'BOS_SUPPORT_RANGE_NOT_VERIFIED'):
            self.assert_valid()

    def test_phase_missing_in_downtrend(self):
        self.row['structure']['trace'][23]['direction']='DOWNTREND'
        with self.assertRaisesRegex(ValueError,'BOS_CLOSE_OR_PROTECTED_LOW_NOT_VERIFIED'):
            self.assert_valid()
