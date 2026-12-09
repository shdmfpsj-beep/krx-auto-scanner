"""Optional research-only context from an exact DART product-disclosure snapshot."""

from decimal import Decimal, ROUND_HALF_UP
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import re

CODE = '251970'
RECEIPT = '20261116001860'
DOC_ID = '11661708'
FILING_DAY = RECEIPT[:8]
PERIOD = '11014'
CORP = '00761059'
SOURCE = 'https://dart.fss.or.kr/dsaf001/main.do?rcpNo=' + RECEIPT
MAIN_SHA256 = '58ef63e9b965afba54930a1ba3ebe30ab29830705da960d87f4603fdb505efd0'
SECTION_SHA256 = '7ca083f994ad39cb5d9fa4d2ad6f77b1ac34d0a150d5ede5fab83bccce14ba1a'


class ProductTable(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.row = self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []

    def handle_data(self, text):
        if self.cell is not None:
            self.cell.append(text)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = self.cell = None


def parse_product(section):
    if (not re.search(r'2026\.01\.01\s*~\s*2026\.09\.30', section)
            or not re.search(r'단위\s*:\s*백만원,\s*%', section)):
        raise ValueError('DART_PRODUCT_PERIOD_OR_UNIT_NOT_MATCHED')
    table = ProductTable()
    table.feed(section)
    header = ['품목', '매출액', '매출비율']
    starts = [i for i, r in enumerate(table.rows) if r[:3] == header]
    if len(starts) != 1:
        raise ValueError('DART_PRODUCT_TABLE_NOT_UNIQUE')
    rows = [r[:3] for r in table.rows[starts[0]+1:starts[0]+4]]
    if [r[0] for r in rows] != ['화장품 용기 외', '건강기능식품 외', '합계']:
        raise ValueError('DART_PRODUCT_ROWS_NOT_MATCHED')
    if any(len(r) != 3 or not re.fullmatch(r'[1-9]\d{0,2}(?:,\d{3})*', r[1]) or
           not re.fullmatch(r'\d{1,3}\.\d', r[2]) for r in rows):
        raise ValueError('DART_PRODUCT_AMOUNT_NOT_MATCHED')
    first, second, total = [int(r[1].replace(',', '')) for r in rows]
    shares = [Decimal(r[2]) for r in rows]
    if (first + second != total or shares[2] != 100 or sum(shares[:2]) != 100 or
            any((100*Decimal(x)/total).quantize(Decimal('.1'), rounding=ROUND_HALF_UP) != y
                for x,y in zip((first, second), shares))):
        raise ValueError('DART_PRODUCT_SHARE_NOT_RECONCILED')
    return {'product': rows[0][0], 'period_start': '2026-01-01', 'period_end': '2026-09-30',
            'product_sales_krw': first * 1_000_000, 'total_sales_krw': total * 1_000_000,
            'reported_product_sales_share_pct': float(shares[0])}


def load_pump_business(main_path, section_path):
    def pinned(path, sha):
        path = Path(path)
        if path.stat().st_size > 1_000_000:
            raise ValueError('DART_HTML_TOO_LARGE')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError('DART_HTML_HASH_MISMATCH')
        return data.decode('utf-8')
    main = pinned(main_path, MAIN_SHA256)
    section = pinned(section_path, SECTION_SHA256)
    if ('<title>펌텍코리아/분기보고서/2026.11.16</title>' not in main or not re.search(
            r"""node2\['text'\] = "2\. 주요 제품 및 서비스";\s*node2\['id'\] = "11";\s*
node2\['rcpNo'\] = "20261116001860";\s*node2\['dcmNo'\] = "11661708";\s*
node2\['eleId'\] = "11";""".replace('\n', ''), main) or
            '<A name=\'toc1\'>2. 주요 제품 및 서비스</A>' not in section):
        raise ValueError('DART_PRODUCT_SECTION_ID_MISMATCH')
    return parse_product(section) | {
        'receipt': RECEIPT, 'document': DOC_ID, 'section': '11', 'source': SOURCE,
        'scope': 'PRODUCT_SALES_ONLY', 'segment_earnings_verified': False,
        'sector_leadership_verified_by_this_source': False,
    }


def attach_pump_business(report, main_path, section_path):
    # Only enrich the same issuer's independently matched quarterly filing.
    proof = load_pump_business(main_path, section_path)
    rows = [row for group in ('top', 'review', 'watch') for row in report[group]
            if row['code'] == CODE]
    if len(rows) != 1 or report.get('trade_approved') is not False:
        return report
    growth = rows[0].get('growth') or {}
    expected = {'receipt': RECEIPT, 'period': PERIOD, 'corp_code': CORP, 'division': 'CFS'}
    if (not FILING_DAY < report['asof'] or any(growth.get(k) != v for k,v in expected.items())):
        return report
    # Return a display-only overlay: do not modify any decision or issuer row.
    return report | {'issuer_product_sales_context': {CODE: proof}}
