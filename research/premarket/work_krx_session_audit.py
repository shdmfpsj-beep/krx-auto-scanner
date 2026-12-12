"""Offline integrity checks for WORK session artifacts. Never authorizes delivery."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import json
import re
from PIL import Image

BASELINE = '20261210'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_offline(doc):
    require(all(doc[k] is False for k in ('live_delivery', 'trade_approved',
                'production_applied', 'orders_enabled')) and
            type(doc['telegram_sends']) is int and doc['telegram_sends'] == 0, 'SIDE_EFFECT')


def audit(folder, *, expected_day=None):
    folder = Path(folder)
    day = expected_day or folder.name
    require(datetime.strptime(day, '%Y%m%d').strftime('%Y%m%d') == day, 'DATE')
    def read(name):
        return json.loads((folder / (name + '.json')).read_bytes())
    d, market, contract = map(read, ('daily_decision', 'market', 'ultimate_delivery'))
    check_offline(d)
    check_offline(contract)
    pin = d['source_sha256']
    require(d['asof'] == day == contract['asof'] and re.fullmatch('[a-f0-9]{64}', pin)
            and contract['source_sha256'] == pin and contract['verified_panel'] is True
            and contract['delivery_authorized'] is False and contract['decision'] == d['decision'],
            'CONTRACT')
    require(all(type(d[k]) is int for k in ('requested','reused')) and
            0 <= d['requested'] <= 2 and d['requested'] + d['reused'] == 120, 'SOURCE_COUNT')
    scope = d['duplicate_scope']
    days = scope['calendar_sessions']
    require(scope['asof'] == day and len(days) == 20 and sorted(set(days)) == days
            and days[-1] < day, 'HISTORY')
    rows = d['candidate_disposition']
    by = {x['code']: x for x in rows}
    require(len(by) == len(rows) and len(market) == d['market'] > 0 and
            sum(v != 'INCOMPLETE_OR_DISCONTINUOUS' for v in market.values()) == d['full_history']
            and {k:v for k,v in market.items() if v not in
                 ('INCOMPLETE_OR_DISCONTINUOUS','NOT_SHORTLISTED')} ==
            {k:x['bucket'] for k,x in by.items()} and
            dict(Counter(x['bucket'] for x in rows)) == d['disposition_counts'], 'MARKET')
    for key, buckets in [('review',{'REVIEW'}), ('watch',{'WATCH'}), ('top',{'TOP A','TOP B'})]:
        require(sorted(d[key], key=lambda x:x['code']) ==
                sorted((x for x in rows if x['bucket'] in buckets), key=lambda x:x['code']), 'GROUP')
    require([x['code'] for x in contract['top']] == [x['code'] for x in d['top']]
            and len(d['top']) <= 5 and (not d['top'] or
            (d['signal_active'] is True and d['decision'] == 'RESEARCH_TOP')), 'TOP')
    expected = {}
    for c, x in by.items():
        check_offline(x)
        require(re.fullmatch('[A-Z0-9]{6}', c) and x['signal_date'] == x['asof'] == day
                and x['no_pursuit'] is True and x['allow_split_entry'] is False
                and x['outside_band'] == 'PASS', 'POLICY')
        if x['bucket'] == 'EXCLUDED':
            continue
        require(x['bucket'] in ('TOP A','TOP B','REVIEW','WATCH') and
                c not in scope['blocked_codes'], 'DUPLICATE_OR_BUCKET')
        if x['band'] is not None:
            lo, hi = x['band']
            stop = x['stop']
            require(0 < stop < lo <= hi and 100*(hi-stop) <= 5*hi and
                    abs(x['risk_pct'] - 100*(hi-stop)/hi) < 1e-7, 'STOP')
        else:
            require(not x['bucket'].startswith('TOP'), 'NO_BAND')
        expected[c] = c + '_ULTIMATE_' + x['bucket'].replace(' ', '_') + '.png'
    charts = folder / 'charts'
    require(len(d['charts']) == len(expected) and
            {f['code']:f['image'] for f in d['charts']} == expected and
            ({p.name for p in charts.iterdir()} if charts.exists() else set()) ==
            set(expected.values()), 'CHART_SET')
    for f in d['charts']:
        path = charts / f['image']
        require(not path.is_symlink() and sha256(path.read_bytes()).hexdigest() == f['sha256']
                and f['expired'] is (not d['signal_active']), 'CHART_HASH_OR_EXPIRY')
        with Image.open(path) as im:
            require(im.format == 'PNG', 'PNG')
            require(json.loads(im.info['chart']) == [day, f['code'],
                    by[f['code']]['bucket'].replace(' ', '_'), d['archive_expiry']], 'CHART_ID')
            im.verify()
    return dict(asof=day, source_sha256=pin, market=len(market), charts=len(expected),
                review_prices=dict(Counter(x['price_state'] for x in d['review'])),
                counts=d['disposition_counts'], decision=d['decision'],
                unverified=[k for k,v in d['proof'].items() if v is not True],
                core_pending=dict(Counter(r for x in rows for r in x['core_risk_reasons'])),
                delivery_authorized=False)


def compare(reports):
    dates, pins = {}, {}
    for item in reports:
        day, pin = item['asof'], item['source_sha256']
        require(dates.setdefault(day, pin) == pin and pins.setdefault(pin, day) == day,
                'CONFLICTING_DATE_OR_SOURCE')
    new = sorted(day for day in dates if day > BASELINE)
    return dict(unique_new_session_dates=new, remaining=max(0, 2-len(new)),
                scope='OUTPUT_INTEGRITY_ONLY', delivery_authorized=False)


if __name__ == '__main__':
    import sys
    if not sys.argv[1:]:
        raise SystemExit('Provide one or more YYYYMMDD session directories')
    reports = [audit(p) for p in sys.argv[1:]]
    print(json.dumps(dict(sessions=reports, **compare(reports)), indent=2))
