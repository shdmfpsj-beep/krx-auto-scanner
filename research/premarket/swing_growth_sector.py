"""Point-in-time research overlay; never grants a trade or mutates a native decision."""
import argparse
from collections import defaultdict
from datetime import datetime
from html import escape
import json
from pathlib import Path
import re
from statistics import median
from zipfile import ZipFile

from swing_core_finance import compare, day, indexed, number, payload_hash, read
from scanner import digest_check

PERIODS = {'11013': 1, '11012': 2, '11014': 3}
REVENUE = {'ifrs-full_Revenue', 'ifrs_Revenue',
           'ifrs-full_RevenueFromContractsWithCustomers', 'ifrs_RevenueFromContractsWithCustomers'}
OP = {'dart_OperatingIncomeLoss', 'ifrs-full_OperatingProfitLoss'}
# Sparse, dated exceptions from primary issuer evidence, not a complete business roster.
BUSINESS_EXCLUSIONS = {
    '0126Z0': ('20260320', 'PHARMA_BIO_PRIMARY_BUSINESS',
               'https://www.samsungepisholdings.com/newsroom/newsroomView.do?idx=537'),
}


def business_exclusion(code, asof):
    record = BUSINESS_EXCLUSIONS.get(code)
    return record[1:] if record and day(record[0]) < day(asof) else None


def quarter(entry, issuer, asof, cutoff):
    """Use quarterly YoY cells, not latest quarter vs prior full year or YTD."""
    ident = entry.get('identity') or {}
    params = ident.get('params') or {}
    basis = issuer.get('decision_basis') or {}
    sig, receipt = basis.get('interim_sha256'), issuer.get('interim_receipt_no')
    payload = entry.get('payload') or {}
    count = PERIODS.get(params.get('reprt_code'))
    div = issuer.get('statement_division')
    if (not count or not isinstance(receipt, str) or not re.fullmatch(r'\d{14}', receipt)
            or basis.get('source_validated') is not True or sig != entry.get('sha256')
            or payload_hash(payload) != sig or payload.get('status') != '000'
            or ident.get('endpoint') != 'fnlttSinglAcntAll.json' or ident.get('receipt') != receipt
            or not issuer.get('corp_code') or params.get('corp_code') != issuer['corp_code']
            or div not in ('CFS', 'OFS') or params.get('fs_div') != div
            or (issuer.get('disclosure_version') or {}).get('attachment_review_required') is True):
        return None
    try:
        seen = datetime.fromisoformat(entry['observed_at'])
        filed = day(receipt[:8])
        if not (filed == day(issuer['interim_filing_date']) < day(asof)
                and seen.utcoffset() is not None and cutoff.utcoffset() is not None
                and filed <= seen.date() and seen <= cutoff):
            return None
    except (ValueError, TypeError, KeyError):
        return None
    rows = [r for r in payload.get('list', []) if r.get('sj_div') in ('IS', 'CIS')
            and r.get('rcept_no') == receipt and r.get('currency') == 'KRW']

    def amounts(ids, priority=None):
        matches = [r for r in rows if r.get('account_id') in ids]
        # Only prefer explicitly reported total revenue, not a narrower revenue line.
        if priority and any(r['account_id'] in priority for r in matches):
            matches = [r for r in matches if r['account_id'] in priority]
        vals = {tuple(number(r.get(k)) for k in
                      ('thstrm_amount', 'frmtrm_q_amount', 'thstrm_add_amount')) for r in matches}
        return next(iter(vals)) if len(vals) == 1 else (None, None, None)

    sales, prev_sales, ytd_sales = amounts(REVENUE, {'ifrs-full_Revenue', 'ifrs_Revenue'})
    op, prev_op, ytd_op = amounts(OP)
    if sales is None or sales <= 0 or prev_sales is None or prev_sales <= 0 or op is None or prev_op is None:
        return None
    margin, prev_margin = op/sales, prev_op/prev_sales
    prev_quarters_margin = ((ytd_op-op)/(ytd_sales-sales)
                            if count > 1 and ytd_op is not None and ytd_sales is not None
                            and ytd_sales > sales else None)
    # A single profit rebound is not evidence that one-offs are absent.
    current_and_prior_q_average_profit = count > 1 and ytd_op is not None and ytd_op > op > 0
    if op > 0 and prev_op <= 0:
        state = 'TURNAROUND_REPORTED'
    elif op > 0 and sales > prev_sales and margin > prev_margin:
        state = 'PROFITABLE_GROWTH_REPORTED'
    elif op > 0:
        state = 'PROFITABLE_MIXED'
    else:
        state = 'NONPROFITABLE_QUARTER'
    return {'state': state, 'receipt': receipt, 'period': params['reprt_code'], 'division': div,
            'corp_code': params['corp_code'], 'fiscal_year': params.get('bsns_year'),
            'basis': 'VERIFIED_STANDALONE_QUARTER_YOY',
            'sales_yoy_pct': 100*(sales/prev_sales-1), 'op_yoy_pct': 100*(op/prev_op-1) if prev_op > 0 else None,
            'operating_profit_krw': op, 'margin_pct': 100*margin,
            'margin_yoy_pp': 100*(margin-prev_margin),
            'margin_vs_previous_quarters_pp': 100*(margin-prev_quarters_margin) if prev_quarters_margin is not None else None,
            'positive_vs_prior_quarters_aggregate': bool(current_and_prior_q_average_profit),
            'recurrence': 'ONE_OFFS_NOT_VERIFIED'}


def classification_coverage(raw, roster):
    """Measure membership coverage separately from the presence of the ticker row."""
    if set(raw) != set(roster):
        raise ValueError('INCOMPLETE_ASOF_SECTOR_ROSTER')
    totals = [0, 0]
    count = [0, 0]
    for code, (turn, _) in raw.items():
        if type(turn) is not int or turn < 0:
            raise ValueError('INVALID_TURNOVER')
        label = roster[code]
        if label is not None and (not isinstance(label, str) or not re.fullmatch(r'[\w.:-]{1,32}', label)):
            raise ValueError('INVALID_INDUSTRY_CODE')
        known = int(label is not None)
        count[known] += 1
        totals[known] += turn
    return {'classified_tickers': count[1], 'total_tickers': sum(count),
            'classified_turnover_krw': totals[1], 'total_turnover_krw': sum(totals)}


def require_classification(raw, roster, scope):
    coverage = classification_coverage(raw, roster)
    if not coverage['total_tickers'] or coverage['classified_tickers'] != coverage['total_tickers']:
        raise ValueError('INCOMPLETE_SECTOR_CLASSIFICATION:' + scope + ':'
                         + f"{coverage['classified_tickers']}/{coverage['total_tickers']} tickers,"
                         + f"{coverage['classified_turnover_krw']}/{coverage['total_turnover_krw']} turnover")
    return coverage


def sector_pulse(dates, raw, roster):
    """Aggregate daily share on exact complete universes; no turnover-as-net-flow claim."""
    if not 10 <= len(dates) <= 40 or dates != sorted(set(dates)) or set(dates) != set(raw) or set(dates) != set(roster):
        raise ValueError('REQUIRES_10_TO_40_EXACT_MARKET_SESSIONS')
    series = defaultdict(dict)
    for d in dates:
        require_classification(raw[d], roster[d], d)
        values, returns = defaultdict(int), defaultdict(list)
        total = 0
        basket = []
        for code, (turn, change) in raw[d].items():
            total += turn
            sector = roster[d][code]
            values[sector] += turn
            if turn > 0 and change is not None:
                returns[sector].append(change)
                basket.append(change)
        if total <= 0 or not basket:
            raise ValueError('EMPTY_MARKET_DAY')
        for sector, peers in returns.items():
            if len(peers) >= 8:
                series[sector][d] = (values[sector]/total, median(peers)-median(basket),
                                     sum(v > 0 for v in peers)/len(peers), values[sector])
    out = {}
    for sector, rows in series.items():
        if set(rows) != set(dates):
            continue
        x = [rows[d] for d in dates]
        windows = {}
        for horizon in (5, 10, 20):
            # A same-length trailing baseline is necessary to compare turnover.
            if len(x) < 2*horizon:
                windows[str(horizon)] = None
                continue
            now, prior = x[-horizon:], x[-2*horizon:-horizon]
            pp = 100*(sum(v[0] for v in now)-sum(v[0] for v in prior))/horizon
            rs, breadth = (sum(v[i] for v in now)/horizon for i in (1, 2))
            turn_new, turn_old = (sum(v[3] for v in w)/horizon for w in (now, prior))
            windows[str(horizon)] = {
                'share_change_pp': pp, 'rs_median_daily_pp': rs, 'breadth': breadth,
                'avg_turnover_krw': turn_new, 'prev_avg_turnover_krw': turn_old,
                'leading': pp > 0 and rs > 0 and breadth >= .55 and turn_new > turn_old,
            }
        complete = all(w is not None for w in windows.values())
        # Emerging sectors need not already have led for 20 sessions.
        leading = complete and windows['5']['leading'] and windows['10']['leading']
        out[sector] = windows['5'] | {
            'leading_5_only': windows['5']['leading'], 'leading': leading, 'windows': windows,
            'coverage': 'COMPLETE_5_10_20' if complete else 'INSUFFICIENT_HISTORY',
        }
    return out


def link_sector(segment, pulse, q, asof):
    """Require identified filed operating segment, material revenue, and actual segment profit."""
    if (not segment or not q or q['operating_profit_krw'] <= 0
            or any(segment.get(k) != q.get(k) or not q.get(k)
                   for k in ('receipt', 'corp_code', 'period', 'division'))
            or segment.get('receipt_namespace') != 'DART'):
        return None
    share = segment.get('external_revenue_share')
    operating_profit = number(segment.get('segment_operating_profit_krw'))
    if (type(share) not in (float, int) or not .25 <= share <= 1 or operating_profit is None
            or operating_profit <= 0 or segment.get('source') != 'OPENDART_VERIFIED_SEGMENT_DISCLOSURE'
            or not segment.get('document_locator') or not day(segment['receipt'][:8]) < day(asof)):
        return None
    industry = pulse.get(segment.get('industry'))
    return industry if industry and industry.get('leading') is True and (
        industry.get('coverage') == 'COMPLETE_5_10_20') else None


def rank_bonus(q, leader):
    if not q or q['operating_profit_krw'] <= 0:
        return 0
    bonus = {'PROFITABLE_GROWTH_REPORTED': 5, 'TURNAROUND_REPORTED': 3,
             'PROFITABLE_MIXED': 1}.get(q['state'], 0)
    if q['positive_vs_prior_quarters_aggregate'] and (q['margin_vs_previous_quarters_pp'] or 0) > 0:
        bonus += 1
    return bonus + (3 if leader else 0)


def sector_peer_diagnostics(dates, raw, roster, pulse, codes):
    """Extra evidence labels only; same trusted daily roster, never extra score.

    Average daily percentage-point difference vs the median of other
    same-industry names, not a compounded-return difference or net flows.
    Leave unverified if the sector changes or fewer than eight peers trade.
    """
    requested=set(codes)
    active={code:roster[dates[-1]].get(code) for code in requested}
    wanted={v for v in active.values() if v is not None}
    peers={}
    for d in dates:
        by=defaultdict(list)
        for code,(turn,change) in raw[d].items():
            group=roster[d][code]
            if group in wanted and turn>0 and type(change) in (int,float):
                by[group].append((code,change))
        peers[d]=by
    result={}
    for code,sector in sorted(active.items()):
        values={}
        for horizon in (5,10,20):
            if len(dates)<2*horizon or not sector or sector not in pulse:
                continue
            now,prior=dates[-horizon:],dates[-2*horizon:-horizon]
            baseline=pulse[sector]['windows'].get(str(horizon))
            if not baseline or any(roster[d].get(code)!=sector for d in now+prior):
                continue
            offsets=[]
            for d in now:
                others=[chg for k,chg in peers[d][sector] if k!=code]
                turn,chg=raw[d][code]
                if len(others)<8 or not turn or chg is None:
                    break
                offsets.append(chg-median(others))
            old=sum(raw[d][code][0] for d in prior)
            turnover=100*(sum(raw[d][code][0] for d in now)/old-1) if old>0 else None
            values[str(horizon)]={'sector_vs_market_mean_daily_pp':baseline['rs_median_daily_pp'],
                'sector_turnover_share_change_pp':baseline['share_change_pp'],
                'issuer_vs_same_industry_mean_daily_pp':sum(offsets)/horizon if len(offsets)==horizon else None,
                'issuer_avg_turnover_change_pct':turnover}
        result[code]={'industry':sector,'coverage':'VERIFIED_DATED_ROSTER' if values else 'UNVERIFIED_OR_INSUFFICIENT',
                      'windows':values,'turnover_is_net_flow':False,'extra_score':0}
    return result


def market_bundle(z, path, sha, asof, cutoff, *, peer_context=None, peer_codes=()):
    """Consume independently authenticated normalized evidence, never current sector labels."""
    from math import isfinite
    digest_check(path, sha)
    body = json.loads(path.read_text(encoding='utf-8'))
    membership = body.get('membership')
    if not isinstance(membership, dict) or not 10 <= len(membership) <= 40:
        raise ValueError('INVALID_DATED_SECTOR_MEMBERSHIP_WINDOW')
    watched = read(z, 'krx_source_manifest.json')['session_dates'][-len(membership):]
    seen = datetime.fromisoformat(body['observed_at'])
    if (not watched or watched[-1] != asof or body.get('schema') != 'ULTIMATE_VERIFIED_SECTOR_EVIDENCE_V1'
            or body.get('asof') != asof
            or body.get('membership_source') != 'KRX_OFFICIAL_DATED_INDUSTRY_MEMBERSHIP'
            or seen.utcoffset() is None or seen > cutoff or set(body['membership']) != set(watched)):
        raise ValueError('SECTOR_EVIDENCE_NOT_POINT_IN_TIME')
    raw, roster = {}, {}
    for d in watched:
        raw[d] = {}
        codes_by_market = {}
        for market in ('stk', 'ksq'):
            codes_by_market[market] = []
            for r in read(z, f'krx_source/{market}_bydd_trd_{d}.json')['OutBlock_1']:
                code = r['ISU_CD']
                if code in raw[d] or r['BAS_DD'] != d:
                    raise ValueError('DUPLICATE_OR_WRONG_DATE_KRX_ROW')
                change = r.get('FLUC_RT')
                try:
                    change = float(change.replace(',', ''))
                    change = change if isfinite(change) else None
                except (AttributeError, ValueError):
                    change = None
                raw[d][code] = number(r.get('ACC_TRDVAL')), change
                codes_by_market[market].append(code)
        roster[d] = {k: r.get('industry') for k,r in indexed(body['membership'][d], 'code').items()}
        if set(raw[d]) != set(roster[d]):
            raise ValueError('INCOMPLETE_ASOF_SECTOR_ROSTER:' + d)
        for market, codes in codes_by_market.items():
            require_classification({c: raw[d][c] for c in codes},
                                   {c: roster[d][c] for c in codes}, f'{d}/{market}')
    pulse = sector_pulse(watched, raw, roster)
    if peer_context is not None:
        peer_context.update(sector_peer_diagnostics(watched, raw, roster, pulse, peer_codes))
    return pulse, indexed(body.get('segments', []), 'code')


def run(path, sha, asof, completed_at, sector=None):
    core = compare(path, sha, asof, completed_at)
    from math import isfinite
    cutoff = datetime.fromisoformat(completed_at)
    with ZipFile(path) as z:
        native = indexed(read(z, 'candidate_decisions.json')['candidates'], 'code')
        gate = read(z, 'financial_pool_gate.json')
        issuer = indexed(gate['researched']+gate['excluded'], 'ticker')
        cache = defaultdict(list)
        wanted = {(r.get('decision_basis') or {}).get('interim_sha256') for r in issuer.values()}-{None}
        for member in z.namelist():
            if re.fullmatch(r'financial_cache/[a-f0-9]{64}\.json', member):
                entry = read(z, member)
                if entry.get('sha256') in wanted:
                    cache[entry['sha256']].append(entry)
        pulse, segments = market_bundle(z, *sector, asof, cutoff) if sector else ({}, {})
    rows = []
    for x in core['rows']:
        k = x['code']
        n, r = native[k], issuer[k]
        sig = (r.get('decision_basis') or {}).get('interim_sha256')
        q = next((v for e in cache[sig] if (v := quarter(e, r, asof, cutoff)) is not None), None)
        leader = link_sector(segments.get(k), pulse, q, asof)
        tech = n.get('opportunity_score')
        if type(tech) not in (int,float) or not isfinite(tech):
            raise ValueError('NATIVE_TECHNICAL_SCORE_UNAVAILABLE')
        blocked_business = business_exclusion(k, asof)
        hard = x['status'] == 'FAIL' or n['financial_verdict'] == 'REJECTED_FINANCIAL_RISK'
        excluded = hard or bool(blocked_business)
        risk = n.get('risk_pct')
        geometry = (x['technical_eligible'] and type(risk) in (int,float) and 0 < risk <= 5
                    and all(type(n.get(field)) is int for field in ('stop_ref', 'entry_low','entry_high'))
                    and 0 < n['stop_ref'] < n['entry_low'] <= n['entry_high']
                    and 100*(n['entry_high']-n['stop_ref'])/n['entry_high'] <= 5)
        rows.append({'code': k, 'name': n['name'], 'quarter': q, 'sector_link': leader,
                     'growth_bonus': rank_bonus(q, leader) if not excluded else 0,
                     'research_sector_component_20': 20 if leader and not excluded else 0,
                     'research_sector_component_status': ('VERIFIED_LINK' if leader and not excluded else
                                                          'NO_POINTS_UNVERIFIED_OR_EXCLUDED'),
                     'base': tech, 'old': n['financial_verdict'], 'core': x['status'],
                     'legacy_financial_quality': n.get('financial_quality_score'),
                     'price_status': n['technical_status'], 'entry': [n.get('entry_low'), n.get('entry_high')],
                     'stop': n.get('stop_ref'), 'risk_pct': risk, 'reasons': n.get('reasons', []),
                     'comparison_pool': ('EXCLUDED_BUSINESS' if blocked_business else
                                         'BLOCKED_RISK' if hard else 'RESEARCH_OBSERVATION'),
                     'business_exclusion': blocked_business,
                     'entry_eligible': bool(geometry and not excluded and x['status'] == 'CORE_PASS'),
                     'trade_approved': False})
    population = [r for r in rows if r['comparison_pool'] == 'RESEARCH_OBSERVATION']
    by_base = sorted(population, key=lambda r:(-r['base'],r['code']))
    by_growth = sorted(population, key=lambda r:(-r['base']-r['growth_bonus'],r['code']))
    old_quality = sorted([r for r in population if r['legacy_financial_quality'] is not None],
                         key=lambda r:(-r['legacy_financial_quality'],r['code']))
    for i,r in enumerate(by_base, 1):
        r['technical_rank'] = i
    for i,r in enumerate(by_growth, 1):
        r['research_rank'] = i
    for i,r in enumerate(old_quality, 1):
        r['legacy_quality_rank_context_only'] = i
    digest_check(path,sha)
    return {'asof': asof, 'archive_sha256': sha, 'source': 'NATIVE_KRX_AND_ARCHIVED_OPENDART',
            'scope': 'PAIRED_NEXTGEN_FINANCIAL_COHORT_ONLY', 'market_sector_evidence': bool(pulse),
            'market_sector_input_loaded': sector is not None,
            'market_sector_horizons_verified': [n for n in (5, 10, 20)
                if any(x['windows'][str(n)] is not None for x in pulse.values())],
            'industry_links': sum(bool(r['sector_link']) for r in rows),
            'data_count': len(rows), 'quarter_count': sum(bool(r['quarter']) for r in rows),
            'native_counts': core['original_counts'], 'native_delivered': core['old_delivery_counts'],
            'technical_eligible': core['technical_eligible'],
            'old_technical_top5': [r['code'] for r in by_base[:5]], 'growth_observation_top5': [r['code'] for r in by_growth[:5]],
            'rank_moves': sum(r['technical_rank'] != r['research_rank'] for r in population),
            'eligible_count': sum(r['entry_eligible'] for r in rows), 'trade_approved': False,
            'rows': by_growth+[r for r in rows if r['comparison_pool'] != 'RESEARCH_OBSERVATION']}


def mobile(page, report):
    label = day(report['asof']).isoformat() + ' 종가 기준'
    if (label not in page or page.count('</main>') != 1 or 'id="growth-sector"' in page
            or report.get('trade_approved') is not False):
        raise ValueError('WRONG_DATE_OR_NOT_RESEARCH_PREVIEW')
    def pct(x, unit='%'):
        return '미확인' if x is None else f'{x:+.1f}{unit}'

    statuses = {'PROFITABLE_GROWTH_REPORTED':'매출 증가·흑자·마진 개선',
                'TURNAROUND_REPORTED':'영업흑자 전환', 'PROFITABLE_MIXED':'영업흑자·성장 혼조',
                'NONPROFITABLE_QUARTER':'분기 영업적자'}
    cards = []
    for r in report['rows']:
        q = r['quarter']
        if r['comparison_pool'] == 'BLOCKED_RISK':
            ranks = '중대한 위험 확인 · 후보 제외'
        elif r['comparison_pool'] == 'EXCLUDED_BUSINESS':
            ranks = '제약·바이오 제외 · 회사 공식 자료 확인'
        else:
            ranks = f"연구 관찰 순위 {r['technical_rank']} → {r['research_rank']}"
        if q:
            sales = pct(q['sales_yoy_pct'])
            op = pct(q['op_yoy_pct']) if q['op_yoy_pct'] is not None else '비율 비교 불가(전년 영업이익 0 이하)'
            reason = (f"{statuses[q['state']]} · 매출 {sales} · 영업이익 {op} · "
                      f"영업이익률 {q['margin_pct']:.1f}% ({pct(q['margin_yoy_pp'],'%p')}) · 공시 {q['receipt']}")
        else:
            reason = '동일 분기 매출·영업이익 불완전 또는 공시 근거 미확인'
        band = ''
        if all(type(value) is int for value in [*r['entry'], r['stop']]) and type(r['risk_pct']) in (int,float):
            lo,hi = r['entry']
            band = f" · 기존 참고 범위 {lo:,}~{hi:,}원 · 손절 {r['stop']:,}원 · 계획위험 {r['risk_pct']:.2f}%"
        sector = '주도 섹터와 이익 연결 확인' if r['sector_link'] else '주도 섹터 수혜 미확인'
        if r['business_exclusion']:
            sector += f' · <a href="{escape(r["business_exclusion"][1], quote=True)}">사업 근거</a>'
        cards.append(f"<article><h3>{escape(r['name'])} {escape(r['code'])}</h3><p>{ranks} · 매수 미승인</p>"
                     f"<p>{escape(reason)}<br>{sector}{band}</p></article>")
    section = (f'<section id="growth-sector"><h2>성장·수익성·주도 섹터 · 연구판</h2>'
               f"<p>기존 재무 심사 {report['data_count']}종목의 같은 시점 자료 비교. 분기 실적 확인 "
               f"{report['quarter_count']}종목, 기술 기준 매수 적격 {report['technical_eligible']}종목, "
               f"신규 정식 후보 {report['eligible_count']}종목. 기존 실전 전달과 무관합니다.</p>"
               "<p>거래대금은 시장 관심도의 대리 지표이며 순자금 유입과 다릅니다. "
               "섹터 보너스는 기준일 전체 업종 자료와 분기 사업부 이익 근거를 함께 확인한 경우에만 부여합니다. "
               "일회성 영업이익은 별도 확인되지 않았습니다. 아래는 관찰 우선순위이며 상승 확률이 아닙니다.</p>"
               + ''.join(cards) + '</section>')
    return page.replace('</main>', section + '</main>', 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native', nargs=2, required=True, metavar=('ZIP','SHA256'))
    p.add_argument('--asof', required=True)
    p.add_argument('--completed-at', required=True)
    p.add_argument('--sector-evidence', nargs=2, metavar=('JSON','SHA256'))
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--preview', nargs=3, metavar=('OLD_HTML','SHA256','NEW_HTML'))
    a = p.parse_args()
    s = (Path(a.sector_evidence[0]), a.sector_evidence[1]) if a.sector_evidence else None
    report = run(Path(a.native[0]), a.native[1], a.asof, a.completed_at, s)
    page = None
    if a.preview:
        source = Path(a.preview[0])
        digest_check(source, a.preview[1])
        page = mobile(source.read_text(encoding='utf-8'), report)
    with a.out.open('x', encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    if page is not None:
        with Path(a.preview[2]).open('x', encoding='utf-8') as f:
            f.write(page)


if __name__ == '__main__':
    main()
