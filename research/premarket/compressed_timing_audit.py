"""Causal price-signal audit. Never reads a later day's native decision."""
import argparse
import json
from pathlib import Path

from compressed_reversal import explain
from direction_context import benchmark_window
from scanner import CODE, MARKETS, load_archives


def trace(panel, *, code, market, asof, count=6):
    frame, calendar, bars, _ = panel
    if (type(count) is not int or not 1<=count<=10 or not CODE.fullmatch(code)
            or market not in MARKETS.values() or asof not in calendar
            or list(calendar) != sorted(set(calendar))):
        raise ValueError('INVALID_ROUTE_AUDIT_REQUEST')
    last=calendar.index(asof)
    if last<count+23:
        raise ValueError('INSUFFICIENT_CAUSAL_HISTORY')
    rows=[]
    for i in range(last-count+1,last+1):
        day=calendar[i]
        prefix=calendar[:i+1]
        historical=frame.loc[frame.day.le(day)]
        own=historical.loc[historical.market.eq(market) & historical.day.isin(prefix[-25:])]
        terminal=historical.loc[historical.day.eq(day) & historical.code.eq(code)]
        if len(terminal)!=1 or terminal.iloc[0].market!=market:
            rows.append({'asof':day,'first_blocker':'SYMBOL_OR_MARKET_UNVERIFIED'})
            continue
        _,strength=benchmark_window(historical,prefix,day)
        # Bound every bar, turnover and relative input separately to avoid future use.
        slice_bars={(d,code):bars.get((d,code)) for d in prefix[-25:]}
        turn=own.loc[own.code.eq(code)].set_index('day').turn.to_dict()
        totals=own.groupby('day').turn.sum().to_dict()
        state,evidence=explain(prefix,slice_bars,code,turn,totals,strength.get(code))
        rows.append({'asof':day,'first_blocker':state,'signal':bool(evidence),
                     'base_first':evidence['base_first'] if evidence else None})
    return {'asof':asof,'rows':rows,'role':'PRICE_ONLY_ARCHIVE_TRACE',
            'native_eligibility_inferred':False,'trade_approved':False,'fill_inferred':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,required=True)
    for x in ('asof','code','market'):
        p.add_argument('--'+x,required=True)
    a=p.parse_args(); f,h=a.archive
    print(json.dumps(trace(load_archives([(Path(f),h)]),code=a.code,market=a.market,asof=a.asof)))
