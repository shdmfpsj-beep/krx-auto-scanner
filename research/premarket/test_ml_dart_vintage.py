from datetime import datetime
from unittest import TestCase

import ml_dart_vintage as v

CORP='00001001'
STOCK='000001'
RECEIPT='20261117000001'
CUTOFF=datetime.fromisoformat('20261125T153000+0900')


def record(ep,params,payload,receipt=None,at='2026-11-25T02:00:00+00:00'):
    p={'status':'000',**payload}
    return {'observed_at':at,'identity':{'endpoint':ep,'params':{'corp_code':CORP,**params},
                                         'receipt':receipt}, 'payload':p, 'sha256':v.digest(p)}


class VintageTest(TestCase):
    def fixture(self, period='분기보고서 (2026.09)', no=RECEIPT):
        comp=record(v.COMPANY,{}, {'stock_code':STOCK,'corp_code':CORP,'induty_code':'201'})
        rpt={'report_nm':period,'rcept_no':no,'rcept_dt':no[:8],'stock_code':STOCK,
             'corp_code':CORP}
        ls=record(v.LIST,{'last_reprt_at':'N','pblntf_ty':'A','bgn_de':'20230101',
                          'end_de':'20261125'},
                  {'list':[rpt],'total_count':1,'total_page':1,'page_no':1})
        rows=[{'account_id':tag,'account_detail':'-','sj_div':'IS' if section=='IS_OR_CIS' else section,
               'corp_code':CORP,'rcept_no':RECEIPT,'reprt_code':'11014','bsns_year':'2026',
               'currency':'KRW','thstrm_amount':'12,001'} for tag,(_,section) in v.FIELDS.items()]
        ac=record(v.ACCOUNTS,{'fs_div':'CFS','bsns_year':'2026','reprt_code':'11014'},
                  {'list':rows},RECEIPT)
        return comp,ls,ac

    def test_valid_mapped_issuer_and_literal_receipt(self):
        a=v.features(self.fixture(),CUTOFF,{STOCK})
        self.assertEqual(a[STOCK]['dart_industry_as_observed'],'201')
        self.assertEqual(a[STOCK]['financial']['receipt'],RECEIPT)
        self.assertEqual(a[STOCK]['financial']['operating_profit'],12001)
        self.assertEqual(v.features(self.fixture(),CUTOFF,{'000999'}),{})

    def test_corrupted_and_future_accounts_are_unavailable(self):
        c,l,a=self.fixture()
        self.assertIsNone(v.features([c,l,a|{'sha256':'0'*64}],CUTOFF)[STOCK]['financial'])
        b=a|{'observed_at':'2026-11-25T06:30:01+00:00','source_observed_at':a['observed_at']}
        self.assertIsNone(v.features([c,l,b],CUTOFF)[STOCK]['financial'])

    def test_vintage_rejects_attachment_revision_and_same_day(self):
        for n,title in [(RECEIPT,'[첨부정정]분기보고서 (2026.09)'),
                        ('20261125000001','분기보고서 (2026.09)')]:
            q=self.fixture(title,n)
            self.assertIsNone(v.features(q,CUTOFF)[STOCK]['financial'])

    def test_unbounded_list_rejects(self):
        c,l,a=self.fixture()
        l['identity']['params']['end_de']='20261123'
        self.assertIsNone(v.features([c,l,a],CUTOFF)[STOCK]['financial'])
