"""Research only. Never sends orders or Telegram. Daily OHLC is not fill proof."""
import argparse
import csv
import json
import hashlib
import shutil
import os
from pathlib import Path
from datetime import datetime
import exchange_calendars as xc
import c3_balanced_validation as validation
from c3_source_archive import LiveKRX, ENDPOINTS

def sessions(start, end):
    return [x.strftime('%Y%m%d') for x in xc.get_calendar('XKRX').sessions_in_range(
        datetime.strptime(start,'%Y%m%d').date(), datetime.strptime(end,'%Y%m%d').date())]

def follow(signal, days, bars, window):
    lo, hi, stop = (float(signal[k]) for k in ('entry_low','entry_high','stop_ref'))
    if not 0 < stop < lo <= hi or (hi-stop)/hi > .05+1e-9:
        return dict(state='INVALID_GEOMETRY')
    entry=None
    prior_close=float(signal.get('asof_close') or 0)
    for n, day in enumerate(days[:window],1):
        b=bars.get(day)
        if b is None:return dict(state='DATA_INCOMPLETE')
        o,h,l,c=(float(str(b[k]).replace(',','')) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC'))
        if float(str(b['ACC_TRDVOL']).replace(',',''))<=0:continue
        if prior_close>0 and abs(c/prior_close-1)>.35:
            return dict(state='PRICE_DISCONTINUITY_REVIEW',date=day)
        prior_close=c
        if o<=stop:return dict(state='INVALIDATED_BEFORE_ENTRY',date=day)
        if l<=hi and h>=lo:
            if o<lo:return dict(state='GAP_BELOW_ZONE_AMBIGUOUS',date=day)
            entry=o if o<=hi else hi
            result=dict(state='TOUCH_ASSUMED_FILL',entry_date=day,wait_sessions=n,entry_price=entry,
                        entry_day_high_excluded=True)
            peak=max(entry,c); trough=min(entry,c)
            if c<stop:result.update(state='STOP_TRIGGERED',stop_date=day)
            for later in days[n:]:
                b2=bars.get(later)
                if b2 is None:return dict(result,state='DATA_INCOMPLETE_AFTER_ENTRY')
                if float(str(b2['ACC_TRDVOL']).replace(',',''))<=0:continue
                next_close=float(str(b2['TDD_CLSPRC']).replace(',',''))
                if c>0 and abs(next_close/c-1)>.35:
                    return dict(result,state='PRICE_DISCONTINUITY_REVIEW_AFTER_ENTRY',date=later)
                if result['state']=='STOP_TRIGGERED':
                    result.update(state='STOP_EXIT_ASSUMED',exit_date=later,exit_price=float(str(b2['TDD_OPNPRC']).replace(',','')))
                    break
                peak=max(peak,float(str(b2['TDD_HGPRC']).replace(',','')));trough=min(trough,float(str(b2['TDD_LWPRC']).replace(',','')))
                c=float(str(b2['TDD_CLSPRC']).replace(',',''))
                if c<stop:result.update(state='STOP_TRIGGERED',stop_date=later)
            result.update(peak_return_pct=100*(peak/entry-1),adverse_return_pct=100*(trough/entry-1),
                          mark_return_pct=100*(result.get('exit_price',c)/entry-1))
            return result
        if c<stop:return dict(state='INVALIDATED_BEFORE_ENTRY',date=day)
    return dict(state='PASS' if len(days)>=window else 'PENDING_OBSERVATION')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--start',default='20261101');p.add_argument('--end',default='20261130')
    p.add_argument('--through',required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    from zoneinfo import ZoneInfo
    if a.through>=datetime.now(ZoneInfo('Asia/Seoul')).strftime('%Y%m%d'):raise ValueError('OBSERVATION_MUST_BE_COMPLETED_PRIOR_DAY')
    if not a.start<=a.end<=a.through:raise ValueError('INVALID_RANGE')
    root=a.out.resolve();root.mkdir(parents=True,exist_ok=False)
    for key in ('TELEGRAM_BOT_TOKEN','TELEGRAM_CHAT_ID'):os.environ.pop(key,None)
    days=sessions(a.start,a.through);selected=[];daily=[];history={}
    seed=os.environ.get('C3_RESEARCH_SEED_RAW')
    if seed:
        source=Path(seed)
        if not source.is_dir() or not any(source.glob('*.meta.json')):
            raise ValueError('RESEARCH_SEED_RAW_MISSING')
        shutil.copytree(source,root/'shared_raw')
    os.environ['C3_RESEARCH_RAW_CACHE']=str(root/'shared_raw')
    os.environ['PYTHONPATH']=str(validation.REPO/'scripts')+os.pathsep+str(validation.REPO/'research/monthly_cache')
    # Monthly research needs selection evidence, not PNG or delivery rehearsal.
    original_subprocess=validation.subprocess.run
    def logged_subprocess(args,*args2,**kwargs):
        try:
            return original_subprocess(args,*args2,**kwargs)
        except validation.subprocess.CalledProcessError as exc:
            if isinstance(args,list) and any('c3_all_candidate_report.py' in str(x) for x in args):
                target=Path(args[args.index('--out')+1]).parent
                (target/'candidate_report_error.log').write_text(str(exc.stderr or '')+'\n'+str(exc.stdout or ''))
            raise
    validation.subprocess.run=logged_subprocess
    original_environment=validation.collection_environment
    def research_environment(folder,asof=None):
        env=original_environment(folder,asof)
        env['PYTHONPATH']=str(validation.REPO/'research/monthly_cache')+os.pathsep+str(validation.REPO/'scripts')
        env.pop('GH_TOKEN',None)
        return env
    validation.collection_environment=research_environment
    original=validation.recent_signals
    def research_history(asof, prior_sessions, receipts, ledger):
        prior=[d for d in prior_sessions if d<asof][-20:]
        # Seed only from pre-period receipts/ledger, never actual signals inside replay period.
        seed=original(a.start, [d for d in prior if d<a.start], receipts, ledger)
        return seed | {c for d in prior for c in history.get(d,[])}
    validation.recent_signals=research_history
    for day in [d for d in days if d<=a.end]:
        folder=root/day
        r=validation.run(folder,root/'financial_cache',live=True,asof=day,selection_only=True)
        daily.append(dict(asof=day,status=r.get('status'),decision=r.get('decision'),error=r.get('error')))
        if r.get('status')=='COMPLETE':
            s=json.loads((folder/'financial_selection_research.json').read_text())
            history[day]=[x['code'] for x in s['selected']]
            selected.extend(dict(x,signal_date=day) for x in s['selected'])
        validation.write(root/'daily.json',daily)
        validation.write(root/'signals.json',selected)
    from monthly_cache import CachedKRX
    diag={'requests':[]}; provider=CachedKRX(os.environ['KRX_AUTH_KEY'],root/'evaluation_raw',diag,root/'shared_raw')
    wanted={x['code'] for x in selected}; prices={c:{} for c in wanted}
    for day in days:
        if not wanted:break
        try:
            for market, endpoint in ENDPOINTS.items():
                for row in provider.fetch(day,endpoint):
                    if row['ISU_CD'] in wanted:prices[row['ISU_CD']][day]=row
        except Exception:
            for series in prices.values():series.pop(day,None)
        validation.write(root/'evaluation_diagnostics.json',diag)
    results=[]
    for s in selected:
        future=[d for d in days if d>s['signal_date']]
        expiry=str(s.get('entry_valid_until') or '')[:10].replace('-','')
        if len(expiry)==8 and expiry.isdigit() and expiry>=s['signal_date']:
            original_days=[d for d in future if d<=expiry]
            baseline=follow(s,future,prices[s['code']],len(original_days)) if original_days else dict(state='PASS' if a.through>=expiry else 'PENDING_OBSERVATION')
            if baseline['state']=='PASS' and a.through<expiry:baseline['state']='PENDING_OBSERVATION'
        else:baseline=dict(state='ORIGINAL_EXPIRY_UNKNOWN')
        results.append(dict(code=s['code'],name=s.get('name'),signal_date=s['signal_date'],window='ORIGINAL',original_valid_until=s.get('entry_valid_until'),research_extended_window=False,**baseline))
        for window in (1,3,5,10,20):
            results.append(dict(code=s['code'],name=s.get('name'),signal_date=s['signal_date'],
                window=window,original_valid_until=s.get('entry_valid_until'),
                research_extended_window=True,**follow(s,future,prices[s['code']],window)))
    validation.write(root/'followup.json',results)
    fields=sorted({k for row in results for k in row}) or ['code','state']
    with (root/'followup.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(results)
    stats=[]
    for window in ('ORIGINAL',1,3,5,10,20):
        group=[r for r in results if r['window']==window]
        filled=[r for r in group if 'entry_price' in r and 'peak_return_pct' in r]
        resolved=[r for r in group if r['state'] in ('PASS','INVALIDATED_BEFORE_ENTRY','TOUCH_ASSUMED_FILL','STOP_TRIGGERED','STOP_EXIT_ASSUMED')]
        stats.append(dict(window=window,signals=len(group),resolved=len(resolved),filled=len(filled),
            pending=sum(r['state']=='PENDING_OBSERVATION' for r in group),
            ambiguous_or_missing=len(group)-len(resolved)-sum(r['state']=='PENDING_OBSERVATION' for r in group),
            resolved_fill_rate_pct=100*len(filled)/len(resolved) if resolved else None,
            average_peak_pct=sum(r['peak_return_pct'] for r in filled)/len(filled) if filled else None,
            stop_count=sum(r['state'] in ('STOP_TRIGGERED','STOP_EXIT_ASSUMED') for r in filled),
            target_counts={str(t):sum(r['peak_return_pct']>=t for r in filled) for t in (10,15,20)}))
    validation.write(root/'window_statistics.json',stats)
    validation.write(root/'summary.json',dict(expected_days=len([d for d in days if d<=a.end]),
        completed_days=sum(x['status']=='COMPLETE' for x in daily),signals=len(selected),
        observation_through=a.through,telegram_sent=0,orders_enabled=False,
        status='INCOMPLETE' if any(x['status']!='COMPLETE' for x in daily) else 'REPLAY_COMPLETE',
        caveats=['OHLC touch is assumed fill, not actual execution','corporate actions require separate validation',
                 'gross returns, no fees','extended windows are research only']))
    if any(x['status']!='COMPLETE' for x in daily):raise SystemExit(2)
if __name__=='__main__':main()
