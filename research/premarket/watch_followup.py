"""Read-only WATCH follow-up using separately pinned regular-session archives."""
import argparse
import json
from pathlib import Path
from statistics import median
from zipfile import ZipFile

from attention_context import indexed, metrics_for_date
from combined_discovery import INVALID_PLAN, _run_verified_panel, admission_block
from direction_context import benchmark_window
from research_replay import native_status
from scanner import CODE, load_archives, comparable, digest_check
from watch_first_retest import early_interest, track

MAX_SESSIONS = 5
NEW_TECHNICAL = 'TECHNICAL_ONLY_PENDING_ALL_EXISTING_GATES'


def enforce_consecutive(previous, calendar):
    if len(calendar)<2 or calendar[-2]!=previous or not previous<calendar[-1]:
        raise ValueError('FOLLOWUP_SESSION_GAP_OR_REORDER')


def open_receipt(path, sha):
    panel=load_archives([(path,sha)])
    day=panel[1][-1]
    status,count=native_status(path,day)
    with ZipFile(path) as z:
        p=json.loads(z.read('qualified_chart_pool.json'))
        dec=json.loads(z.read('candidate_decisions.json'))
        if (p.get('schema')!='C3_NEXTGEN_OPERATING_V2' or
                dec.get('schema')!='C3_CANDIDATE_DECISIONS_V1' or
                p.get('asof')!=day or dec.get('asof')!=day or dec.get('operational_status')!=status):
            raise ValueError('FOLLOWUP_NATIVE_ASOF_OR_SCHEMA_MISMATCH')
        pool=indexed(p['candidates'])
        decision=indexed(dec['candidates'])
        selected=[v for v in decision.values() if v.get('top5') is True]
        dup=json.loads(z.read('duplicate_signal_audit.json'))
        if (dup.get('sessions')!=20 or not isinstance(dup.get('blocked_codes'),list)
                or any(not isinstance(k,str) or not CODE.fullmatch(k) for k in dup['blocked_codes'])
                or not decision.keys()<=pool.keys() or len(selected)!=count
                or any(v.get('financial_verdict')!='PASS' for v in selected)):
            raise ValueError('INVALID_ARCHIVED_RECEIPT')
        blocked=set(dup['blocked_codes'])
        rows=indexed(map(json.loads,z.open('nextgen_full_market.jsonl')))
    digest_check(path,sha)
    return day,panel,pool,decision,blocked,rows,status,count


def make_mark(code, market, day, panel, totals, relative, att, pool, dec, blocked, native_row):
    f,days,bars,_=panel
    price=bars.get((day,code))
    if (not price or native_row is None or native_row.get('market')!=market
            or native_row.get('asof')!=day or native_row['metrics'].get('close')!=price.c
            or not relative or (relative['market'],relative['close'])!=(market,price.c)):
        raise ValueError('FOLLOWUP_PRICE_OR_NATIVE_DIVERGENCE')
    g=admission_block(native_row,code in pool,code in blocked)
    p=native_row.get('representative_plan') or {}
    structure_safe=not (p.get('valid') or INVALID_PLAN.intersection(
         (native_row.get('reasons') or [])+(p.get('reasons') or [])))
    allowed=(g in (None,'NATIVE_20_SESSION_RELATIVE_STRENGTH') and structure_safe
          and att is not None and att[:2]==(market,price.c) and att[2].get('data')=='OBSERVED'
          and att[2].get('flag')!='PRICE_ALREADY_EXPANDED')
    x=f[(f.day.isin(days[-13:])) & (f.market==market) & (f.code==code)]
    own=x.set_index('day').turn.to_dict()
    recent=days[-13:]
    if len(recent)!=13 or any(not own.get(d) or not totals.get(d) for d in recent):
        raise ValueError('FOLLOWUP_TURNOVER_INCOMPLETE')
    base=median(own[d] for d in recent[:10])
    share=median(own[d]/totals[d] for d in recent[:10])
    dated=[d for i,d in enumerate(recent) if i>=10
        and bars.get((recent[i-1],code)) is not None and bars.get((d,code)) is not None
        and comparable(bars[recent[i-1],code],bars[d,code])
        and own[d]>base and own[d]/totals[d]>share
        and bars[d,code].c>=bars[recent[i-1],code].c]
    return price,{'asof':day,'dated_attention_sessions':dated,
        'two_step_turnover_and_share_rise':early_interest(recent,own,totals),
        'relative_market_5d_pp':relative['relative_to_median_5d_pp'],
        'joint_observed':bool(dated) and relative['relative_to_median_5d_pp']>0,
        'native_gate':g,'native_financial_verdict':dec.get(code,{}).get('financial_verdict'),
        'research_gate_pass':allowed}


def restrict_handoff(state, plan, newest):
    if state!=NEW_TECHNICAL or plan is None:
        return state,None
    if newest.get('research_gate_pass') is not True:
        return 'NO_NEW_PLAN_NATIVE_OR_HARD_GATE',None
    return state,plan|{'finance_state':'PENDING_INDEPENDENT_ISSUER_REVIEW',
                       'outside_band':'PASS','trade_approved':False}


def run(anchor, follow):
    if len(follow)>MAX_SESSIONS:
        raise ValueError('FOLLOWUP_LIMIT_FIVE_SESSIONS')
    path,sha=anchor
    day,panel,*_=open_receipt(path,sha)
    a=_run_verified_panel(panel,path,sha)
    watches=a['research_watch_only']
    rows={r['code']:{'market':r['market'],'ref':r['price_structure_reference'],
                    'closes':[(day,panel[2][day,r['code']],False)],'timeline':[]}
          for r in watches}
    # Every day supplies its own native receipt and its own raw data. Prior
    # quotes cannot silently change between overlapping pinned archives.
    asof=day; baseline=[]
    for src,checksum in follow:
        d,p,pool,dec,blocked,raw,status,top=open_receipt(src,checksum)
        enforce_consecutive(asof,p[1])
        baseline.append({'asof':d,'native_status':status,'native_top5_unchanged':top})
        if rows:
            f,ds,b,_=p
            totals={m:g.groupby('day').turn.sum().to_dict()
                for m,g in f[f.day.isin(ds[-13:])].groupby('market')}
            _,direction=benchmark_window(f,ds,d)
            attention=metrics_for_date(f,ds,d)
            for k,row in rows.items():
                if b.get((asof,k))!=row['closes'][-1][1]:
                    raise ValueError('REVISED_OVERLAPPING_PRICE_BAR')
                px,e=make_mark(k,row['market'],d,p,totals[row['market']],direction.get(k),
                               attention.get(k),pool,dec,blocked,raw.get(k))
                row['closes'].append((d,px,e['joint_observed']))
                ref=row['ref']
                state,_=track(day,ref['entry_high'],ref['structural_stop'],row['closes'])
                row['timeline'].append(e|{'state_on_that_close':state})
        asof=d
    out=[]
    for k,row in rows.items():
        r=row['ref']
        state,plan=track(day,r['entry_high'],r['structural_stop'],row['closes'])
        state,plan=restrict_handoff(state,plan,row['timeline'][-1] if row['timeline'] else {})
        out.append({'code':k,'market':row['market'],'state':state,'technical_plan':plan,
                    'timeline':row['timeline'],'trade_approved':False})
    return {'schema':'ULTIMATE_WATCH_FOLLOWUP_V1','origin':day,'asof':asof,
            'verified_followup_sessions':len(follow),'awaiting_further_archives':len(follow)<MAX_SESSIONS,
            'native_baselines':baseline,'rows':out,'trade_approved':False,'delivery_enabled':False,
            'live_selection_changed':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--anchor',nargs=2,required=True,metavar=('ZIP','SHA256'))
    parser.add_argument('--follow',nargs=2,action='append',default=[],metavar=('ZIP','SHA256'))
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    pin=lambda x:(Path(x[0]),x[1])
    result=run(pin(args.anchor),[pin(x) for x in args.follow])
    with args.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
