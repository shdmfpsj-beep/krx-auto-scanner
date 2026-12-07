"""Descriptive D-5…D-1 audit for archived KRX OHLCV, never a rank or BUY approval."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

import pandas as pd

from scanner import comparable, load_archives
from ml_intelligence import original_volume


def snapshots(price, bars, calendar, cases):
    """Compute factors using each observation's prior 20 sessions and its own bar."""
    boards = defaultdict(dict)
    for row in price[["day","market","code","turn","volume"]].itertuples(index=False):
        boards[row.market,row.day][row.code] = (row.turn,row.volume)
    result = []
    for code, market, anchor in cases:
        if anchor not in calendar:
            raise ValueError('EVENT_NOT_IN_PINNED_CALENDAR')
        end = calendar.index(anchor)  # date anchor only; no event-day observations used
        if end < 25:
            raise ValueError("REQUIRES_25_SESSIONS_BEFORE_EVENT")
        for i in range(end-5,end):
            window = calendar[i-20:i+1]
            day = window[-1]
            daily = [boards[market,d] for d in window]
            current = daily[-1]
            eligible = {}
            for symbol in sorted(set.intersection(*(set(x) for x in daily))):
                series = [bars[d,symbol] for d in window]
                if all(comparable(a,b) for a,b in zip(series,series[1:])):
                    eligible[symbol] = series
            report = dict(ticker=code,market=market,event_date=anchor,asof=day,
                          offset=i-end,benchmark_n=len(eligible),state="INCOMPLETE_OR_NONCOMPARABLE")
            series = eligible.get(code)
            if series and all(pd.notna(x[code][1]) and x[code][1]>0 for x in daily):
                # Board benchmark = median 5-session return of continuous comparable series.
                relative = 100*(series[-1].c/series[-6].c -
                                median(s[-1].c/s[-6].c for s in eligible.values()))
                total = sum(t for t,_ in current.values())  # all valid turnover rows that day
                spread = lambda s: max(x.h for x in s)-min(x.l for x in s)
                base = spread(series[-20:])
                turn, vol = current[code]
                report.update(state="DESCRIPTION_ONLY",close=series[-1].c,volume=int(vol),
                              traded_value_krw=int(turn),board_share_bps=10000*turn/total,
                              relative_return_5d_pp=relative,
                              range5_over_range20=spread(series[-5:])/base if base else None,
                              higher_low_5_vs_previous_5=min(x.l for x in series[-5:])>
                                                        min(x.l for x in series[-10:-5]),
                              turnover_vs_prior20_median=turn/median(x[code][0] for x in daily[:-1]))
            result.append(report)
    return result


def run(archive, sha, cases):
    price, days, bars, provenance = load_archives([(archive,sha)])
    price["volume"] = original_volume(archive,price)
    return dict(schema="C3_PIT_CASE_FACTORS_V1",status="RESEARCH_DESCRIPTION_ONLY",
                source=provenance[0],observations=snapshots(price,bars,days,cases))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--case",action="append",nargs=3,metavar=("CODE","MARKET","YYYYMMDD"),required=True)
    args = parser.parse_args()
    from scanner import CODE, valid_day
    if any(not CODE.fullmatch(c) or m not in {"KOSPI","KOSDAQ"} or not valid_day(d)
           for c,m,d in args.case):
        parser.error("each case needs a valid code, board and YYYYMMDD date")
    print(json.dumps(run(args.archive,args.sha256,args.case),indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
