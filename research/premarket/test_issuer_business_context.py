from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from issuer_business_context import attach_pump_business, load_pump_business, parse_product


class BusinessContextTests(TestCase):
    section = """
    2026.01.01 ~ 2026.09.30 (단위 : 백만원, %)
    <table><tr><th>품목</th><th>매출액</th><th>매출비율</th></tr>
    <tr><td>화장품 용기 외</td><td>329,694</td><td>99.2</td></tr>
    <tr><td>건강기능식품 외</td><td>2,703</td><td>0.8</td></tr>
    <tr><td>합계</td><td>332,397</td><td>100.0</td></tr></table>
    """

    def test_exact_disclosed_sales_only_and_bad_percent_rejected(self):
        result = parse_product(self.section)
        self.assertEqual(result['reported_product_sales_share_pct'],99.2)
        self.assertEqual(result['product_sales_krw'],329_694_000_000)
        for bad in ('98.2','99.9', '0.8'):
            with self.assertRaisesRegex(ValueError,'SHARE_NOT_RECONCILED'):
                parse_product(self.section.replace('99.2',bad))
        with self.assertRaisesRegex(ValueError,'PERIOD_OR_UNIT'):
            parse_product(self.section.replace('2026.09.30','2026.12.31'))

    def test_unpinned_html_never_read_as_a_verified_filing(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp)/'spoof.html'
            file.write_text(self.section,encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'HASH_MISMATCH'):
                load_pump_business(file, file)

    def test_only_matching_dated_filing_attaches_without_changing_rows(self):
        rows = [{'code':'251970','tier':None,'growth':{
                  'receipt':'20261116001860','period':'11014','corp_code':'00761059','division':'CFS'}}]
        original = {'asof':'20261208','top':[],'watch':[], 'review':rows, 'trade_approved':False,
                    'decision':'REVIEW_DATA_PENDING'}
        with patch('issuer_business_context.load_pump_business',return_value={'scope':'PRODUCT_SALES_ONLY'}):
            newer = attach_pump_business(original,None,None)
            self.assertEqual(newer['issuer_product_sales_context']['251970']['scope'],'PRODUCT_SALES_ONLY')
            self.assertIs(newer['review'], rows)
            self.assertEqual(newer['decision'],original['decision'])
            for row in (rows[0]|{'code':'000001'}, rows[0]|{'growth':{'receipt':'20261116001860'}}):
                altered = original|{'review':[row]}
                self.assertIs(attach_pump_business(altered,None,None),altered)
            earlier = original|{'asof':'20261116'}
            self.assertIs(attach_pump_business(earlier,None,None),earlier)
