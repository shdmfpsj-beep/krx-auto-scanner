#!/usr/bin/env python3
"""Check archived NEXTGEN evidence timing without backdating trade geometry."""
import argparse
import json
import math
import re
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

from attention_context import SCHEMA as ATTENTION_SCHEMA, indexed
from scanner import comparable, digest_check, load_archives


def safe_integer(x):
    if not isinstance(x,(int,float)) or isinstance(x,bool) or not math.isfinite(x) or int(x)!=x or x<=0:
        raise ValueError('INVALID_NATIVE_INTEGER_PRICE')
    return int(x)


def valid_index(x, n):
    if type(x) is not int or not 0<=x<n:
        raise ValueError('INPUT_INDEX_OUTSIDE_ARCHIVED_BARS')
    return x


def next_observed_day(day, calendar):
    i=calendar.index(day)
    return calendar[i+1] if i+1<len(calendar) else None


def checked_pivots(pivots, dates, calendar):
    output={}
    for p in pivots:
        identity=p['id']
        if identity in output:
            raise ValueError('DUPLICATE_PIVOT_EVIDENCE')
        center=valid_index(p['center'],len(dates))
        known=valid_index(p['known'],len(dates))
        if (center>=known or p['occurred']!=center or p['confirmed']!=known
                or p['recognized']!=known or p['available_from']!=known+1):
            raise ValueError('PIVOT_CAUSAL_INDEX_MISMATCH')
        if any(p[k]!=expected for k,expected in (
            ('occurred_date',dates[center]),('confirmed_date',dates[known]),('recognized_date',dates[known])
        )):
            raise ValueError('PIVOT_CAUSAL_DATE_MISMATCH')
        known_day=dates[known]
        use=next_observed_day(known_day,calendar)
        if known+1<len(dates):
            if use!=dates[known+1] or p['usable_date']!=dates[known+1] or p['usable_on_next_observed_session']:
                raise ValueError('PIVOT_AVAILABLE_DATE_MISMATCH')
        elif p['usable_date'] is not None or not p['usable_on_next_observed_session']:
            raise ValueError('PIVOT_MUST_WAIT_NEXT_SESSION')
        output[identity]={'known_index':known,'occurred_date':dates[center],
                          'confirmed_date':known_day,'usable_date':use}
    return output


def resolve_support(support, pivots, dates):
    known=valid_index(support['known'],len(dates))
    sources=support['source_ids']
    if not isinstance(sources,list) or not sources or len(sources)!=len(set(sources)):
        raise ValueError('MISSING_OR_DUPLICATE_SUPPORT_SOURCES')
    validated=[]
    for source in sources:
        if source in pivots:
            p=pivots[source]
            index=p['known_index']
            evidence=('PIVOT',p['confirmed_date'])
        else:
            event=re.fullmatch(r'CLOSE_BREAK:(\d+)',source)
            if event is None:
                raise ValueError('UNSUPPORTED_SUPPORT_SOURCE')
            index=valid_index(int(event[1]),len(dates))
            evidence=('CLOSE_BREAK',dates[index])
        if index>known:
            raise ValueError('SUPPORT_USES_FUTURE_EVIDENCE')
        validated.append(evidence)
    return known,validated


def audit_band(lo, hi, stop):
    lo,hi,stop=map(safe_integer,(lo,hi,stop))
    if not stop<lo<=hi:
        raise ValueError('NATIVE_BAND_OR_STOP_INVALID')
    limit=(100*stop)//95
    # Show exactly whether the archived band complies. Never alter the stop
    # or issue an alternative order, even where a mathematical subset exists.
    within=hi<=limit
    return {'entry_low':lo,'entry_high':hi,'fixed_stop':stop,
            'max_price_under_same_stop_5pct_math':limit,
            'whole_native_band_within_cap':within,
            'band_intersects_5pct_cap':lo<=limit,
            'risk_pct_at_original_upper':round(100*(hi-stop)/hi,4)}


def next_session_observation(band, before, after):
    if not band['whole_native_band_within_cap']:
        return 'BAND_NOT_WITHIN_FIXED_RISK_CAP'
    if after is None:
        return 'NEXT_SESSION_BAR_UNAVAILABLE'
    if not comparable(before,after):
        return 'DAY_NOT_COMPARABLE_OR_CORPORATE_ACTION'
    lo,hi,stop=(band[k] for k in ('entry_low','entry_high','fixed_stop'))
    if after.o<=stop:
        return 'PASS_OPEN_AT_OR_BELOW_STOP'
    if after.o<lo:
        if after.h<lo:
            return 'PASS_BAND_NOT_REACHED'
        if after.h==lo and after.l>stop:
            return 'TOUCH_ONLY_NOT_A_FILL'
        return 'AMBIGUOUS_OPEN_BELOW_BAND'
    if after.l<=stop:
        return 'AMBIGUOUS_BAND_AND_STOP_SAME_DAY'
    if after.o<=hi or after.l<hi:
        return 'DAILY_BAR_INSIDE_OR_CROSSED_BAND_NOT_A_FILL'
    if after.l==hi:
        return 'TOUCH_ONLY_NOT_A_FILL'
    return 'PASS_BAND_NOT_REACHED'


def audit_native_row(row, asof, calendar, price_bars):
    result={'code':row['code'],'native_entry_status':row.get('entry_status'),
            'first_broker_eligible_date':None, 'trade_approved_by_audit':False}
    if row.get('geometry_validated') is not True:
        return result|{'evidence':'NO_ARCHIVED_VALID_GEOMETRY'}
    source=row['bars']
    dates=[b['date'] for b in source]
    plan=row['original_plan']
    if not dates or dates!=sorted(set(dates)) or dates[-1]!=asof:
        raise ValueError('ARCHIVED_BAR_DATES_NOT_CAUSAL')
    expected=calendar[calendar.index(asof)-len(dates)+1:calendar.index(asof)+1]
    if dates!=expected:
        raise ValueError('NATIVE_BAR_WINDOW_NOT_CONTIGUOUS')
    for b in source:
        px=price_bars.get((b['date'],row['code']))
        if px is None or (px.o,px.h,px.l,px.c)!=tuple(b[key] for key in ('open','high','low','close')):
            raise ValueError('NATIVE_BAR_PRICE_NOT_VERIFIED')
    if plan['first_selected_date']!=asof or plan['code']!=row['code']:
        raise ValueError('ORIGINAL_PLAN_DATE_OR_CODE_MISMATCH')
    if (row.get('support_structure')!=plan['initial_support'] or
        [row.get(k) for k in ('entry_low','entry_high','stop_ref','r1_ref','r2_ref')]!=
        [plan[k] for k in ('initial_entry_low','initial_entry_high','initial_structural_stop','initial_r1','initial_r2')]):
        raise ValueError('ORIGINAL_PLAN_NOT_IDENTICAL')
    pivots=checked_pivots(row['confirmed_pivots'],dates,calendar)
    known,evidence=resolve_support(plan['initial_support'],pivots,dates)
    trigger=dates.index(plan['signal_observed_date'])
    if known>trigger:
        raise ValueError('SIGNAL_PRECEDES_SUPPORT_CONFIRMATION')
    band=audit_band(plan['initial_entry_low'],plan['initial_entry_high'],plan['initial_structural_stop'])
    valid_to=datetime.fromisoformat(row['entry_valid_until'])
    if valid_to.utcoffset() is None or valid_to.utcoffset().total_seconds()!=32400:
        raise ValueError('ARCHIVED_EXPIRY_NOT_KST')
    expiry_date=valid_to.strftime('%Y%m%d')
    candidate_from=next_observed_day(asof,calendar)
    if candidate_from is not None and expiry_date<candidate_from:
        raise ValueError('ARCHIVED_PLAN_EXPIRES_BEFORE_VALID_SESSION')
    return result|{'evidence':'VERIFIED_ARCHIVED_PLAN' if band['whole_native_band_within_cap']
                   else 'ARCHIVED_BAND_NOT_WITHIN_5_PCT_NO_CANDIDATE',
        'price_structure_first_known':dates[known],
        'price_structure_first_observable_next_session':next_observed_day(dates[known],calendar),
        'pattern_signal_observed':dates[trigger],
        'pattern_signal_first_observable_next_session':next_observed_day(dates[trigger],calendar),
        'original_geometry_first_archived':asof,
        'native_pattern':plan['initial_pattern'],
        'native_support_bounds':[plan['initial_support']['low'],plan['initial_support']['high']],
        'archived_geometry_first_observable_next_session':candidate_from,
        'archived_expiry':row['entry_valid_until'],
        'support_evidence':evidence,'risk_audit':band,
        'subsequent_bar_observation_only':next_session_observation(
            band,price_bars.get((asof,row['code'])),price_bars.get((candidate_from,row['code'])))}


def previous_snapshot(current, prior):
    earlier=prior.get(current['code'],[])
    if not earlier:
        return {'status':'NO_EARLIER_ARCHIVED_ROW'}
    proved=[p for p in earlier if p['evidence']=='VERIFIED_ARCHIVED_PLAN']
    compared=('pattern_signal_observed','price_structure_first_known',
              'native_pattern','native_support_bounds','support_evidence')
    match=next((p for p in proved if all(p[k]==current[k] for k in compared)
                and p['risk_audit']['fixed_stop']==current['risk_audit']['fixed_stop']),None)
    if match:
        return {'status':'EARLIER_ARCHIVED_MATCHING_FIXED_STOP_BAND',
                'earlier_asof':match['snapshot_asof']}
    if proved:
        return {'status':'EARLIER_VERIFIED_BAND_BUT_DIFFERENT_STRUCTURE_OR_STOP',
                'earlier_asof':proved[-1]['snapshot_asof']}
    latest=earlier[-1]
    return {'status':'EARLIER_ROW_WITHOUT_VERIFIED_PRICE_BAND',
            'earlier_asof':latest['snapshot_asof'],
            'native_reasons':latest['native_plan_diagnostics']['reasons']
                             if latest.get('native_plan_diagnostics') else []}


def scoped_diagnostics(z, asof, selected_codes):
    rows={}
    with z.open('nextgen_full_market.jsonl') as f:
        for line in f:
            if len(line)>2_000_000:
                raise ValueError('NATIVE_MARKET_LINE_TOO_LARGE')
            row=json.loads(line)
            code=row['code']
            if code not in selected_codes:
                continue
            if code in rows or row['asof']!=asof:
                raise ValueError('NATIVE_DIAGNOSTICS_ASOF_OR_DUPLICATE_MISMATCH')
            plan=row.get('representative_plan')
            diag=(None if not plan else {
                'reasons':plan['reasons'],'pattern_signal_observed':plan['trigger_date'],
                'geometry_state':plan['state'],'diagnostic_flag_only':True})
            rows[code]=(row['market'],diag)
    return rows


def run(prices, archives):
    _,calendar,bars,provenance=load_archives(prices)
    return from_price_panel(calendar, bars, provenance, archives)


def from_price_panel(calendar, bars, provenance, archives):
    outputs=[]
    for path,sha in archives:
        digest=digest_check(path,sha)
        with ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()) or 'nextgen_full_market.jsonl' not in z.namelist():
                raise ValueError('NEEDS_UNIQUE_NEXTGEN_ARCHIVE')
            pool=json.loads(z.read('qualified_chart_pool.json'))
            asof=pool['asof']
            if pool.get('schema')!='C3_NEXTGEN_OPERATING_V2' or asof not in calendar:
                raise ValueError('UNVERIFIED_NEXTGEN_SNAPSHOT')
            rows=indexed(pool['candidates'])
            diagnostics=scoped_diagnostics(z,asof,rows)
        checked=[]
        for code,r in rows.items():
            market,diag=diagnostics.get(code,(r['market'],None))
            if market!=r['market']:
                raise ValueError('NATIVE_DIAGNOSTICS_MARKET_MISMATCH')
            checked.append(audit_native_row(r,asof,calendar,bars)|{'snapshot_asof':asof,
                           'native_plan_diagnostics':diag})
        outputs.append({'asof':asof,'archive_sha256':digest,'rows':checked})
    outputs.sort(key=lambda s:s['asof'])
    if len({o['asof'] for o in outputs})!=len(outputs):
        raise ValueError('DUPLICATE_ARCHIVED_ASOF')
    # Only independent archived snapshots can show an earlier computed price band.
    prior={}
    for out in outputs:
        for row in out['rows']:
            if row['evidence']=='VERIFIED_ARCHIVED_PLAN':
                row['earlier_snapshot_evidence']=previous_snapshot(row,prior)
        for row in out['rows']:
            prior.setdefault(row['code'],[]).append(row)
    return {'schema':'NEXTGEN_PIVOT_TIMING_AUDIT_V1','purpose':'RESEARCH_ONLY',
            'delivery_enabled':False,'orders_enabled':False,'prices':provenance,'snapshots':outputs}


def augment_sidecar(attention, audit):
    if attention.get('schema')!=ATTENTION_SCHEMA:
        raise ValueError('NOT_RESEARCH_ATTENTION_SIDECAR')
    if any(attention.get(k) is not False for k in ('delivery_enabled','order_enabled','selection_modified')):
        raise ValueError('UNSAFE_ATTENTION_SIDECAR')
    selected=[s for s in audit['snapshots'] if s['asof']==attention['asof']]
    if len(selected)!=1 or attention['native_sha256']!=selected[0]['archive_sha256']:
        raise ValueError('ATTENTION_ASOF_OR_NATIVE_ARCHIVE_MISMATCH')
    timing=indexed(selected[0]['rows'])
    rows=indexed(attention['rows'])
    if set(timing)!={k for k,v in rows.items() if v.get('record_source')=='ARCHIVED_NEXTGEN'}:
        raise ValueError('NATIVE_TIMING_SYMBOL_SET_MISMATCH')
    merged=[]
    for code,r in rows.items():
        q=timing.get(code)
        if q and q.get('risk_audit'):
            fields=r['archived_native_price_fields']
            if (q['risk_audit']['fixed_stop'],q['risk_audit']['entry_high'],q['risk_audit']['entry_low'])!=(
                    fields['stop_ref'],fields['entry_high'],fields['entry_low']):
                raise ValueError('TIMING_CHANGES_NATIVE_PRICE_FIELDS')
        # Future-bar observations and archive comparisons are historical research,
        # not material to show as information available before a live session.
        safe=None if q is None else {k:v for k,v in q.items() if k not in (
            'subsequent_bar_observation_only','earlier_snapshot_evidence','native_plan_diagnostics',
            'first_broker_eligible_date','price_structure_first_observable_next_session',
            'pattern_signal_first_observable_next_session','archived_geometry_first_observable_next_session')}
        merged.append(r|{'archived_structure_timing':safe})
    return attention|{'structure_audit_schema':audit['schema'],'rows':merged}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',action='append',required=True,nargs=2)
    p.add_argument('--native',action='append',required=True,nargs=2)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--attention',type=Path,help='optional verified preexisting research JSON to attach timing')
    p.add_argument('--combined-out',type=Path)
    a=p.parse_args()
    specs=lambda rows:[(Path(f),d) for f,d in rows]
    if bool(a.attention)!=bool(a.combined_out):
        p.error('--attention and --combined-out are required together')
    report=run(specs(a.archive),specs(a.native))
    combined=augment_sidecar(json.loads(a.attention.read_text()),report) if a.attention else None
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')
    if combined is not None:
        with a.combined_out.open('x',encoding='utf-8') as f:
            json.dump(combined,f,ensure_ascii=False,allow_nan=False,indent=2)
            f.write('\n')


if __name__=='__main__':
    main()
