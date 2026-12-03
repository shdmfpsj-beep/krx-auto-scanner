#!/usr/bin/env python3
"""Offline premarket research only. No network, credentials, ledger, orders or delivery."""
import argparse
import csv
import hashlib
import json
import math
import re
from bisect import bisect_right
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pandas as pd

from paired import PRIMARY_ENTRY_WINDOW, paired

MARKETS = {'stk': 'KOSPI', 'ksq': 'KOSDAQ'}
INPUT = re.compile(r'krx_source/(stk|ksq)_bydd_trd_(\d{8})\.json\Z')
CODE = re.compile(r'[0-9A-Z]{6}\Z')
WINDOWS = (1, 3, 5, 10, 20)
HOLD = 20
TURN_FLOOR = 2_000_000_000
REQUIRED = {'BAS_DD','ISU_CD','ISU_NM','MKT_NM','TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC',
            'TDD_CLSPRC','ACC_TRDVAL','FLUC_RT','LIST_SHRS'}
V = 'C3_PREMARKET_RESEARCH_V1'


@dataclass(frozen=True)
class Bar:
    o: int
    h: int
    l: int
    c: int
    shares: int
    change: float


@dataclass(frozen=True)
class Plan:
    day: str
    code: str
    name: str
    market: str
    low: int
    high: int
    stop: int
    resistance: int | None
    range_ratio: float | None = None
    median_turnover: int | None = None

    def __post_init__(self):
        if not CODE.fullmatch(self.code) or not (0 < self.stop < self.low <= self.high):
            raise ValueError('INVALID_PLAN_PRICES_OR_CODE')
        if (self.high - self.stop)*100 > self.high*5:
            raise ValueError('RISK_ABOVE_FIVE_PERCENT')
        if self.resistance is not None and self.resistance <= self.high:
            raise ValueError('NO_ROOM_TO_RESISTANCE')


def integer(x):
    return int(str(x).replace(',', ''))


def valid_day(x):
    return datetime.strptime(x, '%Y%m%d').strftime('%Y%m%d') == x


def digest_check(path, expected):
    with path.open('rb') as f:
        actual=hashlib.file_digest(f,'sha256').hexdigest()
    if not re.fullmatch(r'[0-9a-f]{64}',expected) or actual!=expected:
        raise ValueError('ARCHIVE_SHA256_MISMATCH')
    return actual


def load_archives(specs, min_rows=(500, 800)):
    blocks, provenance = {}, []
    for path, expected in specs:
        actual = digest_check(path,expected)
        per_archive = {}
        with ZipFile(path) as z:
            for info in z.infolist():
                m = INPUT.fullmatch(info.filename)
                if m is None:
                    continue
                market, day = MARKETS[m[1]], m[2]
                if (day, market) in per_archive or not valid_day(day) or info.file_size > 12_000_000:
                    raise ValueError('INVALID_KRX_MEMBER')
                raw = json.loads(z.read(info)).get('OutBlock_1')
                if not isinstance(raw, list) or len(raw) < min_rows[market == 'KOSDAQ']:
                    raise ValueError('SHORT_KRX_MARKET')
                rows = {}
                for r in raw:
                    if not isinstance(r, dict) or REQUIRED.difference(r) or r['BAS_DD'] != day or r['MKT_NM'] != market:
                        raise ValueError('ROW_SOURCE_IDENTITY_MISMATCH')
                    code = str(r['ISU_CD'])
                    if not CODE.fullmatch(code) or code in rows:
                        raise ValueError('INVALID_OR_DUPLICATE_SYMBOL')
                    rows[code] = tuple(str(r[k]) for k in sorted(REQUIRED))
                per_archive[day, market] = rows
        days = {d for d,_ in per_archive}
        if not days or len(per_archive) != 2*len(days):
            raise ValueError('MARKET_PAIR_MISSING')
        if blocks and not days.intersection(d for d,_ in blocks):
            raise ValueError('ARCHIVES_MUST_OVERLAP')
        for key, rows in per_archive.items():
            if key in blocks and blocks[key] != rows:
                raise ValueError('ARCHIVE_OVERLAP_CONFLICT')
            blocks[key] = rows
        provenance.append({'zip':path.name, 'sha256':actual, 'sessions':len(days), 'first':min(days), 'last':max(days)})
    calendar = sorted({d for d,_ in blocks})
    if len(calendar) < 21:
        raise ValueError('REQUIRES_21_SOURCE_SESSIONS')
    seen, table, bars = set(), [], {}
    fields = sorted(REQUIRED)
    for (day, market), rows in sorted(blocks.items()):
        for code, record in rows.items():
            if (day, code) in seen:
                raise ValueError('DUPLICATE_SYMBOL_ACROSS_MARKETS')
            seen.add((day, code))
            r = dict(zip(fields, record))
            try:
                o,h,l,c,turn,shares = (integer(r[k]) for k in
                    ['TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVAL','LIST_SHRS'])
                change = float(r['FLUC_RT'].replace(',', ''))
                if not (0 < l <= min(o,c) <= max(o,c) <= h and turn > 0 and shares > 0 and math.isfinite(change)):
                    continue
            except (TypeError, ValueError):
                continue
            bars[day, code] = Bar(o,h,l,c,shares,change)
            table.append((day,code,r['ISU_NM'],market,c,h,l,turn,shares,change))
    if not table:
        raise ValueError('NO_VALID_PRICE_ROWS')
    df = pd.DataFrame(table,columns='day code name market c h l turn shares change'.split())
    return df, calendar, bars, provenance


def features(df, calendar):
    x = df.sort_values(['code','day']).copy()
    x['ix'] = x.day.map({d:i for i,d in enumerate(calendar)})
    g = x.groupby('code',sort=False)
    def roll(col,n,op,lag=0):
        return g[col].transform(lambda s:getattr(s.shift(lag).rolling(n),op)())
    x['liquid'] = roll('turn',20,'median',1)
    x['support'] = roll('l',5,'min')
    x['resistance'] = roll('h',20,'max',1)
    spread = roll('h',20,'max')-roll('l',20,'min')
    x['compression'] = (roll('h',5,'max')-x.support)/spread.where(spread>0)
    x['m5'] = x.c/g.c.shift(5)-1
    prior = g.c.shift(1)
    x['invalid_step'] = ((100*(x.c/prior-1)-x.change).abs()>.08) | x.shares.ne(g.shares.shift(1))
    bad_steps = x.groupby('code',sort=False).invalid_step.transform(lambda s:s.rolling(20).sum())
    return x[(x.ix-g.ix.shift(20)==20)&bad_steps.eq(0)&
             (x.liquid>=TURN_FLOOR)&x.change.between(-5,5,inclusive='neither')&
             x.m5.lt(.12)&x.compression.notna()&~x.name.str.contains('스팩',na=False)]


def make_plan(row):
    # Conservative ready-made limit at the close at most; never chase.
    stop = int(row.support)-1
    low = max(int(row.support)+1, math.ceil(row.c*.98))
    high = int(row.c)
    try:
        return Plan(row.day,row.code,row.name,row.market,low,high,stop,int(row.resistance),
                    round(float(row.compression),4),int(row.liquid))
    except ValueError:
        return None


def select(x, calendar, mode, allowed=None, maximum=5, confirmed_session=None):
    final, prior_ix = {}, {}
    dates = list(calendar)
    ix = {d:i for i,d in enumerate(dates)}
    for day, group in x.groupby('day',sort=True):
        if confirmed_session is not None and day > confirmed_session:
            continue
        if mode == 'compression':
            group=group[group.compression<=.55].sort_values(['compression','liquid','code'],ascending=[True,False,True])
        else:
            group=group.sort_values(['turn','code'],ascending=[False,True])
        for row in group.itertuples(index=False):
            if ix[day]-prior_ix.get(row.code,-100)>20 and (allowed is None or row.code in allowed.get(day,set())):
                plan=make_plan(row)
                if plan is not None:
                    bucket=final.setdefault(day,[])
                    bucket.append(plan)
                    prior_ix[row.code]=ix[day]
                    if len(bucket)>=maximum:
                        break
    return final


def replay(p, calendar, bars, window, enter_bps=15, exit_bps=25, hold=HOLD):
    out={'day':p.day,'code':p.code,'window':window}
    def done(state, **kw):
        return out|{'state':state}|kw
    start=bisect_right(calendar,p.day)
    entry=None
    last=bars.get((p.day,p.code))
    if last is None:
        return done('SOURCE_GAP')
    for j in range(start,start+window):
        if j>=len(calendar):
            return done('CENSORED_BEFORE_ENTRY')
        d=calendar[j]
        current=bars.get((d,p.code))
        if not comparable(last,current):
            return done('SOURCE_GAP_OR_CORPORATE_ACTION')
        last=current
        if current.o<=p.stop:
            return done('PASS_OPEN_BELOW_STOP')
        if current.o<p.low:
            return done('AMBIGUOUS_OPEN_BELOW_ZONE')
        # A touch does not establish fill; OHLC cannot certify order liquidity.
        if current.l<p.high or p.low<=current.o<=p.high:
            if current.l<=p.stop:
                return done('AMBIGUOUS_ENTRY_AND_STOP')
            entry=(j,p.high)
            break
        if current.c<p.stop:
            return done('PASS_INVALIDATED')
    if entry is None:
        return done('PASS_NO_FILL')
    k,price=entry
    entry_day=calendar[k]
    peak=last.c
    trough=last.l
    for j in range(k,k+hold):
        if j>=len(calendar):
            return done('CENSORED_AFTER_ENTRY',entry_day=entry_day)
        d=calendar[j]
        b=bars.get((d,p.code))
        if j!=k and not comparable(last,b):
            return done('SOURCE_GAP_OR_CORPORATE_ACTION',entry_day=entry_day)
        peak=max(peak,b.c)
        trough=min(trough,b.l)
        if b.c<p.stop or j==k+hold-1:
            # Close confirmation makes the next opening price the executable proxy.
            if j+1>=len(calendar):
                return done('CENSORED_AFTER_ENTRY',entry_day=entry_day)
            exday=calendar[j+1]
            ex=bars.get((exday,p.code))
            if not comparable(b,ex):
                return done('SOURCE_GAP_OR_CORPORATE_ACTION',entry_day=entry_day)
            ret=ex.o*(1-exit_bps/10000)/(price*(1+enter_bps/10000))-1
            return done('MODELED_EXIT',entry_day=entry_day,entry_price_assumed=price,exit_day=exday,
                        exit_price_assumed=ex.o,exit_reason='CLOSE_STOP' if b.c<p.stop else 'TIME_EXIT',
                        net_pct=round(ret*100,6),max_close_gain_pct=round((peak/price-1)*100,6),
                        max_adverse_pct=round((min(trough,ex.o)/price-1)*100,6))
        last=b
    raise AssertionError('UNREACHABLE')


def comparable(a,b):
    return a is not None and b is not None and a.shares==b.shares and abs(100*(b.c/a.c-1)-b.change)<.08


def summary(rows):
    result=[r for r in rows if r['state']=='MODELED_EXIT']
    solid_plan=[r for r in rows if r['state']=='MODELED_EXIT' or r['state'].startswith(('AMBIGUOUS','PASS'))]
    vals=[r['net_pct'] for r in result]
    def mean(seq):
        return round(sum(seq)/len(seq),4) if seq else None
    return {'signals':len(rows),'states':dict(Counter(r['state'] for r in rows)),
            'modeled_exits':len(result),'modeled_fill_pct_of_resolved':round(100*len(result)/len(solid_plan),2) if solid_plan else None,
            'mean_net_pct':mean(vals),'median_net_pct':round(float(pd.Series(vals).median()),4) if vals else None,
            'win_pct':mean([100*(x>0) for x in vals]),'worst_net_pct':min(vals,default=None),
            'reach_10pct_close_count':sum(r['max_close_gain_pct']>=10 for r in result),
            'reach_20pct_close_count':sum(r['max_close_gain_pct']>=20 for r in result)}


def baseline_by_date(specs, calendar, markets):
    dates, provenance={},[]
    for path, expected in specs:
        actual=digest_check(path,expected)
        with ZipFile(path) as z:
            required=['candidate_decisions.json','execution_outcome.json']
            if any(z.namelist().count(f)!=1 or z.getinfo(f).file_size>5_000_000 for f in required):
                raise ValueError('BASELINE_ARCHIVE_SCHEMA_UNAVAILABLE')
            dec,out=[json.loads(z.read(f)) for f in required]
            original_sha=actual
            if 'archive_provenance.json' in z.namelist():
                if (z.namelist().count('archive_provenance.json')!=1 or
                        z.getinfo('archive_provenance.json').file_size>4096):
                    raise ValueError('INVALID_BASELINE_CAPSULE_PROVENANCE')
                src=json.loads(z.read('archive_provenance.json'))
                original_sha=src.get('original_sha256','')
                if src.get('schema')!='C3_PREMARKET_BASELINE_CAPSULE_V1' or not re.fullmatch(r'[0-9a-f]{64}',original_sha):
                    raise ValueError('INVALID_BASELINE_CAPSULE_PROVENANCE')
        day=dec.get('asof')
        status=out.get('operational_status')
        if (day not in calendar or day!=out.get('asof') or day in dates or
                status!=dec.get('operational_status') or out.get('program_status')!='COMPLETED' or
                status not in ('TOP5_READY','CASH_NO_ELIGIBLE')):
            raise ValueError('BASELINE_REQUIRES_DISTINCT_COMPLETED_OPERATIONAL_DATE')
        rows=[r for r in dec['candidates'] if r.get('top5') is True]
        if (len(rows)!=out.get('selected_count') or (status=='CASH_NO_ELIGIBLE' and rows) or
                (status=='TOP5_READY' and not 1<=len(rows)<=5)):
            raise ValueError('BASELINE_SELECTION_COUNT_MISMATCH')
        plans=[]
        for r in rows:
            code=r['code']
            if r.get('financial_verdict') not in ('PASS','QUALIFIED'):
                raise ValueError('BASELINE_FINANCIAL_APPROVAL_MISSING')
            prices=[r[k] for k in ('entry_low','entry_high','stop_ref')]
            if any(not isinstance(v,(int,float)) or not math.isfinite(v) or int(v)!=v for v in prices):
                raise ValueError('BASELINE_INVALID_PRICES')
            plans.append(Plan(day,code,r['name'],markets[day,code],*map(int,prices),None))
        if len({p.code for p in plans})!=len(plans):
            raise ValueError('DUPLICATE_BASELINE_SYMBOL')
        dates[day]=plans
        provenance.append({'zip':path.name,'sha256':actual,'original_sha256':original_sha,'asof':day,'status':status})
    return dates,provenance


def admission_file(path, asof):
    data=json.loads(path.read_text())
    if data.get('asof')!=asof or data.get('kind')!='OWNER_VERIFIED_POINT_IN_TIME_ADMISSION':
        raise ValueError('DATED_ADMISSION_MISMATCH')
    rows=data.get('issuers')
    if not isinstance(rows,dict):
        raise ValueError('DATED_ADMISSION_REQUIRED')
    return {asof:{c for c,s in rows.items() if CODE.fullmatch(c) and
                 s.get('financial_decision')=='PASS' and s.get('biotech') is False and
                 s.get('ordinary_stock') is True and s.get('verified_asof')==asof}}


def run(specs, out, mode, requested_asof=None, basepaths=(), admissions=None, enter_bps=15, exit_bps=25):
    df, calendar, bars, archives = load_archives(specs)
    asof=requested_asof or calendar[-1]
    if asof not in calendar or calendar.index(asof)<20:
        raise ValueError('ASOF_WITHOUT_20_PRIOR_SESSIONS')
    # Preview deliberately discards all data after asof before building features.
    used_dates=calendar[:calendar.index(asof)+1]
    x=features(df[df.day<=asof],used_dates)
    if mode=='preview':
        allowed=admission_file(admissions,asof) if admissions else None
        technical=select(x,used_dates,'compression')
        # Until admission and 20-session prior actual signal history are supplied,
        # no preview is executable or classed as a live recommendation.
        rows=technical.get(asof,[])
        fixed=allowed.get(asof,set()) if allowed else set()
        status='NO_TECHNICAL_CANDIDATE' if not rows else ('RESEARCH_PREVIEW_WITH_PARTIAL_GATES' if admissions else 'RESEARCH_PREVIEW_ONLY')
        report={'schema':V,'mode':mode,'asof':asof,'status':status,'archives':archives,
                'orders_enabled':False,'telegram_enabled':False,'entry_validity_sessions':1,
                'plans':[asdict(p)|{'risk_pct':round(100*(p.high-p.stop)/p.high,3),
                         'admission':('OWNER_SNAPSHOT_MATCH' if p.code in fixed else 'UNVERIFIED'),
                         'action':'RESEARCH_ONLY'} for p in rows]}
    else:
        technical=select(x,used_dates,'compression')
        reference=select(x,used_dates,'turnover')
        actual,baseline_provenance=baseline_by_date(basepaths,used_dates,df.set_index(['day','code']).market.to_dict()) if basepaths else ({},[])
        all_cohorts={'compression':technical,'turnover_proxy':reference}
        if actual:
            all_cohorts|={'archived_top5':actual,'compression_on_archived_dates':{d:technical.get(d,[]) for d in actual},
                          'turnover_proxy_on_archived_dates':{d:reference.get(d,[]) for d in actual}}
        second_idx=20+(max(0,len(used_dates)-21-HOLD)*2//3)
        report={'schema':V,'mode':mode,'asof':asof,'status':'RESEARCH_ONLY_NOT_VALIDATED_FOR_LIVE',
                'calendar_sessions':len(used_dates),'first_date':used_dates[0],'archives':archives,
                'fees_bps':{'entry':enter_bps,'exit':exit_bps},'hold_sessions':HOLD,'holdout_first_signal_day':used_dates[min(second_idx,len(used_dates)-1)],
                'technical_universe_only':True,'suggested_risk_limit_pct':5,
                'archived_top5_supplied_dates':sorted(actual),'baseline_archives':baseline_provenance,'cohorts':{}}
        details=[]
        for name, selection in all_cohorts.items():
            report['cohorts'][name]={}
            for w in WINDOWS:
                eligible_days=used_dates[20:max(20,len(used_dates)-w-HOLD)]
                mature=set(eligible_days)
                results=[replay(p,used_dates,bars,w,enter_bps,exit_bps) for d,ps in selection.items() for p in ps]
                r=[v for v in results if v['day'] in mature]
                details.extend([{'cohort':name,'full_followup':v['day'] in mature}|v for v in results])
                report['cohorts'][name][str(w)]={'comparable_signal_days':len(mature if name in ('compression','turnover_proxy') else mature.intersection(actual)),
                    'mature':summary(r),'later_slice':summary([v for v in r if v['day']>=report['holdout_first_signal_day']]),
                    'all_including_right_censored':summary(results)}
        mature_primary=used_dates[20:max(20,len(used_dates)-PRIMARY_ENTRY_WINDOW-HOLD)]
        report['matched_primary']=paired(set(mature_primary).intersection(actual),used_dates,details)
        with (out/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
            wri=csv.writer(f)
            wri.writerow(['cohort','entry_window','scope','signal_days','signals','modeled_exits','ambiguous',
                          'no_fill','mean_net_pct','median_net_pct','worst_net_pct','close_up_10','close_up_20'])
            for cohort,windows in report['cohorts'].items():
                for window,v in windows.items():
                    for scope in ['mature','later_slice']:
                        m=v[scope]
                        wri.writerow([cohort,window,scope,v['comparable_signal_days'] if scope=='mature' else None,
                                      m['signals'],m['modeled_exits'],sum(n for k,n in m['states'].items() if k.startswith('AMBIGUOUS')),
                                      m['states'].get('PASS_NO_FILL',0),m['mean_net_pct'],m['median_net_pct'],m['worst_net_pct'],
                                      m['reach_10pct_close_count'],m['reach_20pct_close_count']])
        (out/'replay_details.json').write_text(json.dumps(details,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['preview','backtest'])
    p.add_argument('--archive',action='append',nargs=2,required=True,metavar=('ZIP','SHA256'))
    p.add_argument('--asof')
    p.add_argument('--baseline-archive',dest='baseline',action='append',nargs=2,default=[],metavar=('ZIP','SHA256'))
    p.add_argument('--admission',type=Path)
    p.add_argument('--entry-bps',type=int,default=15)
    p.add_argument('--exit-bps',type=int,default=25)
    p.add_argument('--out',type=Path,required=True,help='New research-only directory')
    args=p.parse_args()
    out=args.out.resolve()
    if out.exists() or any(part in {'c3_top5','receipts','ledger','.github'} for part in out.parts):
        p.error('Use a new isolated output directory')
    if not (0<=args.entry_bps<=500 and 0<=args.exit_bps<=500):
        p.error('Invalid cost assumption')
    if (args.mode=='preview' and args.baseline) or (args.mode=='backtest' and args.admission):
        p.error('Baseline is backtest-only; admission is preview-only')
    out.mkdir(parents=True)
    try:
        res=run([(Path(path),sha) for path,sha in args.archive],out,args.mode,args.asof,[(Path(path),sha) for path,sha in args.baseline],
                args.admission,args.entry_bps,args.exit_bps)
    except (ValueError, OSError, KeyError, TypeError, BadZipFile) as e:
        (out/'error.json').write_text(json.dumps({'schema':V,'status':'SOURCE_OR_INPUT_ERROR','reason':str(e)},ensure_ascii=False)+'\n')
        raise SystemExit(f'RESEARCH_STOPPED: {e}')
    print(json.dumps({'status':res['status'],'asof':res['asof'],'report':str(out/'report.json')},ensure_ascii=False))


if __name__=='__main__':
    main()
