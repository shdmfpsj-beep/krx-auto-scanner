"""Research-only TOP5, preserving original bands and independent safety decisions."""
import argparse
import hashlib
from collections import Counter
from datetime import datetime
from html import escape
import json
from math import isfinite
from pathlib import Path
from zipfile import ZipFile

from scanner import CODE, digest_check
from swing_core_finance import compare, day, indexed, listing_evidence, number, read
from swing_growth_sector import run as growth_replay

MAX_GAP_PCT = 3  # Above the band; never raises the actual buy ceiling.
MAX_GAP_ATR = 2/3  # No pursuit beyond these limits; an unvalidated research policy.


def finite(x):
    return type(x) in (int, float) and isfinite(x)


def proximity(close, low, high, stop, resistance, atr):
    if (not all(type(x) is int for x in (close, low, high, stop, resistance))
            or not 0 < stop < low <= high < resistance):
        return 'INVALID_GEOMETRY'
    if 20*(high-stop) > high:
        return 'STOP_RISK_ABOVE_5PCT'
    if close < low:
        return 'BELOW_BAND_NEEDS_NEW_CONFIRMATION'
    if close >= resistance:
        return 'RESISTANCE_ALREADY_REACHED'
    if close <= high:
        return 'ENTRY_READY'
    distance = close-high
    if (not finite(atr) or atr <= 0 or 100*distance > MAX_GAP_PCT*high
            or distance > MAX_GAP_ATR*atr):
        return 'TOO_FAR_ABOVE_BAND'
    return 'NEAR_ENTRY'


def assess(code, n, g, scan, quality, risk, blocked, expiry):
    plan = scan.get('representative_plan') or {}
    geometry = plan.get('geometry') or {}
    metrics = scan.get('metrics') or {}
    original = plan.get('original_plan') or {}
    targets = plan.get('targets') or {}
    low, high, stop, r1 = (g.get(k) for k in ('entry_low','entry_high','stop_ref','r1_ref'))
    close = number(str(g.get('asof_close', '')).removesuffix('.0'))
    matching = ((low, high, stop) == tuple(n.get(k) for k in ('entry_low','entry_high','stop_ref'))
                == tuple(geometry.get(k) for k in ('entry_low','entry_high','stop'))
                == tuple(original.get(k) for k in ('initial_entry_low','initial_entry_high','initial_structural_stop'))
                and r1 == targets.get('r1') and g.get('r2_ref') == targets.get('r2')
                and original.get('code') == code and original.get('source_id') == g.get('archive_source_id')
                and close == metrics.get('close') and g.get('entry_valid_until') == expiry)
    price_status = proximity(close, low, high, stop, r1, metrics.get('atr14'))
    growth_bonus = quality['growth_bonus']
    rs = metrics.get('rs')
    volume = plan.get('volume_phase') or {}
    # A single corroborating domain suffices; never add technical signals to the
    # archived technical score again. A sector bonus requires proven segment profit.
    supportive = ((finite(rs) and rs > 0) or growth_bonus >= 3
                  or volume.get('impulse_participation_expanded') is True
                  or volume.get('recovery_expansion') is True)
    reasons = []
    observation_only = scan.get('research_observation_only')
    if code in blocked:
        reasons.append('DUPLICATE_WITHIN_20_SESSIONS')
    if scan.get('pharmaceutical_biotech_excluded') is not False or quality.get('business_exclusion'):
        reasons.append('PHARMA_BIO_OR_SCREEN_UNVERIFIED')
    if scan.get('overheated') is not False:
        reasons.append('OVERHEAT_OR_UNVERIFIED')
    if risk['status'] == 'FAIL' or (n.get('financial_verdict') == 'REJECTED_FINANCIAL_RISK'
            and not (risk.get('risk_policy')=='WORK_MINIMAL_RISK_SHADOW_V1'
                     and (risk.get('research_archived_veto_reconciled') is True
                          or (risk['status']=='REVIEW_REQUIRED'
                              and 'PRIOR_HARD_RISK_RECONCILIATION_REQUIRED' in risk['pending'])))):
        reasons.append('HARD_FINANCIAL_OR_LISTING_RISK')
    if (not matching or g.get('geometry_validated') is not True
            or plan.get('valid') is not True or geometry.get('valid') is not True
            or plan.get('signal_not_backdated') is not True or plan.get('original_plan_changed') is not False
            or plan.get('reasons') or g.get('rejection_reasons')
            or plan.get('state') not in ('WATCH','ENTRY_READY','NEAR_ENTRY')
            or type(observation_only) is not bool
            or not isinstance(plan.get('trigger_date'),str) or plan['trigger_date'] > scan['asof']):
        reasons.append('UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE')
    if price_status not in ('ENTRY_READY','NEAR_ENTRY'):
        reasons.append(price_status)
    if not supportive:
        reasons.append('NO_CORROBORATING_UPSIDE_EVIDENCE')
    if not finite(quality['base']):
        reasons.append('NO_VERIFIED_TECHNICAL_SCORE')
    technically_viable = not reasons
    state = ('RESEARCH_TOP5_POOL' if technically_viable and not observation_only and risk['status']=='CORE_PASS' else
             'NEAR_OR_READY_PENDING_CORE' if technically_viable else 'NOT_SELECTED')
    if observation_only is True:
        reasons.append('LEGACY_FILTER_OBSERVATION_ONLY')
    if risk['status'] == 'REVIEW_REQUIRED':
        reasons += risk['pending'] or ['CORE_REVIEW_REQUIRED']
    return {'code':code,'name':n['name'],'price_state':price_status,'state':state,
            'technical_viable':technically_viable,'core_state':risk['status'],'reasons':reasons,
            'legacy_observation_only':observation_only is True,
            'legacy_filter_reasons':metrics.get('failed_legacy_filters') or [],
            'signal_date':plan.get('trigger_date'),'atr14':metrics.get('atr14'),
            'score':quality['base']+growth_bonus,'growth_bonus':growth_bonus,'growth':quality['quarter'],
            'sector_evidence':bool(quality['sector_link']),'market_rs_pct':100*rs if finite(rs) else None,
            'relative_volume':metrics.get('rvol'),'pattern':plan.get('pattern'),'close':close,
            'band':[low,high],'stop':stop,'r1':r1,'r2':g.get('r2_ref'),
            'risk_pct':100*(high-stop)/high if type(high) is int and high > 0 and type(stop) is int else None,
            'gap_above_pct':100*(close/high-1) if type(close) is int and type(high) is int and high>0 else None,
            'gap_atr':(close-high)/metrics['atr14'] if type(close) is int and type(high) is int
            and finite(metrics.get('atr14')) and metrics['atr14']>0 else None,
            'entry_valid_until':expiry,'trade_approved':False}


def get_geometry(z, asof):
    data = read(z,'entry_geometry_audit.json')
    if (data.get('asof') != asof or data.get('schema') != 'C3_NEXTGEN_OPERATING_V2'
            or not data.get('source_id')):
        raise ValueError('UNVERIFIED_NEXTGEN_GEOMETRY')
    return data, indexed(data['candidates'],'code')


def run(path, sha, asof, completed_at, listing=None, sector=None, *, use_research_minimal_risk=False):
    growth = growth_replay(path,sha,asof,completed_at,sector)
    core = compare(path,sha,asof,completed_at,listing,use_research_minimal_risk=True) if use_research_minimal_risk else compare(path,sha,asof,completed_at,listing)
    with ZipFile(path) as z:
        geometry, original = get_geometry(z,asof)
        native = indexed(read(z,'candidate_decisions.json')['candidates'],'code')
        exclusion = read(z,'duplicate_signal_audit.json')
        if (exclusion.get('sessions') != 20 or type(exclusion.get('blocked_codes')) is not list
                or any(not isinstance(c,str) or not CODE.fullmatch(c) for c in exclusion['blocked_codes'])
                or read(z,'receipt.json')['entry_valid_until'] != geometry['entry_valid_until']
                or not datetime.fromisoformat(completed_at) < datetime.fromisoformat(geometry['entry_valid_until'])):
            raise ValueError('DUPLICATE_WINDOW_OR_EXPIRY_UNVERIFIED')
        with z.open('nextgen_full_market.jsonl') as f:
            scan = {}
            for line in f:
                r = json.loads(line)
                if r['asof'] != asof or r['code'] in scan:
                    raise ValueError('DUPLICATE_OR_WRONG_DATE_MARKET_ROW')
                scan[r['code']] = r
    gr, risk = indexed(growth['rows'],'code'), indexed(core['rows'],'code')
    if not (native.keys() == original.keys() == gr.keys() == risk.keys() and native.keys() <= scan.keys()):
        raise ValueError('UNMATCHED_EVIDENCE_COHORT')
    rows = []
    for code,n in native.items():
        original[code]['archive_source_id'] = geometry['source_id']
        rows.append(assess(code,n,original[code],scan[code],gr[code],risk[code],
                           set(exclusion['blocked_codes']),geometry['entry_valid_until']))
    pool = sorted((r for r in rows if r['state']=='RESEARCH_TOP5_POOL'),key=lambda r:(-r['score'],r['code']))
    target = pool[:5]
    pending = sorted((r for r in rows if r['state']=='NEAR_OR_READY_PENDING_CORE'),
                     key=lambda r:(-r['score'],r['code']))
    counts = Counter(r['price_state'] for r in rows if r['technical_viable'])
    digest_check(path,sha)
    return {'asof':asof,'scope':'PAIRED_OFFICIAL_NEXTGEN_FINANCIAL_COHORT',
            'archive_sha256':sha,'completed_at':completed_at,
            'native_market_count':len(scan),'scored_financial_cohort':len(native),
            'old_research_technical_for_final_approval':core['technical_eligible'],
            'old_delivered_top5':core['old_delivery_counts']['top5'],
            'research_top5':target,'policy_eligible_pool':pool,
            'pending_core_review':pending,'technical_counts':dict(counts),
            'decision':'RESEARCH_TOP5' if target else 'CASH',
            'outside_band':'PASS','no_pursuit':True,'allow_split_entry':False,
            'trade_approved':False,'live_delivery':False,'rows':rows}


def render_chart(path, sha, asof, row, output):
    """Render only the unchanged, date-pinned WATCH geometry actually reviewed."""
    from matplotlib import pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib import font_manager
    from matplotlib.ticker import FuncFormatter

    digest_check(path,sha)
    code = row['code']
    if not row['technical_viable'] or row['trade_approved'] is not False or output.exists():
        raise ValueError('UNAPPROVED_CHART_SCOPE_OR_DESTINATION')
    with ZipFile(path) as z:
        _, pool = get_geometry(z,asof)
        g = pool[code]
        market = {'KOSPI':'stk','KOSDAQ':'ksq'}[g['market']]
        sessions = read(z,'krx_source_manifest.json')['session_dates']
        bars = g['bars']
        if [b['date'] for b in bars] != sessions or len(bars) < 60:
            raise ValueError('CHART_WINDOW_UNVERIFIED')
        for b in bars:
            match = [r for r in read(z,f'krx_source/{market}_bydd_trd_{b["date"]}.json')['OutBlock_1']
                     if r['ISU_CD']==code]
            fields = zip(('open','high','low','close','volume','value'),
                         ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL'))
            if (len(match)!=1 or match[0]['BAS_DD']!=b['date']
                    or any(number(match[0][key]) != b[col] for col,key in fields)):
                raise ValueError('CHART_RAW_PRICE_OR_VOLUME_MISMATCH')
    font = font_manager.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    fig,(ax,vol) = plt.subplots(2,1,figsize=(6.5,8.6),height_ratios=(3.7,1),sharex=True)
    fig.patch.set_facecolor('#f8fafc')
    fig.subplots_adjust(top=.80,bottom=.21,left=.17,right=.96,hspace=.06)
    fig.text(.08,.955,f"{row['name']}  {code}",fontproperties=font,fontsize=21,color='#152a40')
    fig.text(.08,.908,f"{day(asof).isoformat()} 종가 · {row['price_state']} · 연구용 / 매수 미승인",
             fontproperties=font,fontsize=11.5,color='#9a3412')
    fig.text(.08,.864,f"종가 {row['close']:,}원  |  범위 {row['band'][0]:,}–{row['band'][1]:,}원",
             fontproperties=font,fontsize=11)
    closes = [b['close'] for b in bars]
    start = len(bars)-27
    ids = list(range(start,len(bars)))
    for i in ids:
        b=bars[i]; o,c,l,h=b['open'],b['close'],b['low'],b['high']
        color='#b91c1c' if c>=o else '#1d4ed8'
        ax.vlines(i,l,h,color=color,linewidth=.85)
        ax.add_patch(Rectangle((i-.31,min(o,c)),.62,max(abs(c-o),35),facecolor=color))
        vol.bar(i,b['volume'],width=.65,color=color,alpha=.56)
    for period,color in [(5,'#8753ac'),(20,'#a14b16')]:
        ax.plot(ids,[sum(closes[i-period+1:i+1])/period if i+1>=period else float('nan') for i in ids],
                linewidth=1.15,color=color,label=f'MA{period}')
    ax.scatter(ids[-1],sum(closes[-60:])/60,s=23,color='#0f766e',marker='D',
               label='MA60 (as of)',zorder=6)
    ax.axhspan(*row['band'],color='#86efac',alpha=.21)
    for val,color,ls in ((row['stop'],'#991b1b','--'),(row['r1'],'#4f46e5','--'),(row['r2'],'#6366f1',':')):
        if type(val) is int:
            ax.axhline(val,color=color,linestyle=ls,linewidth=1.1)
    ax.legend(loc='upper left',fontsize=8,ncols=3,frameon=False)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{x:,.0f}'))
    vol.yaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{x/1000:,.0f}k'))
    ax.grid(axis='y',alpha=.19); vol.grid(axis='y',alpha=.16)
    ticks=ids[::6]
    vol.set_xticks(ticks,[bars[i]['date'][4:6]+'/'+bars[i]['date'][6:] for i in ticks],fontsize=8)
    ax.set_xlim(ids[0]-.8,ids[-1]+.8)
    fig.text(.08,.145,f"구조손절 {row['stop']:,}원 (종가 기준)  |  상단 계획위험 {row['risk_pct']:.2f}%",
             fontproperties=font,fontsize=11)
    r2=f"{row['r2']:,}원" if row['r2'] else '미확인'
    fig.text(.08,.105,f"R1 {row['r1']:,}원  |  R2 {r2}  |  기한 {row['entry_valid_until'][5:16].replace('T',' ')} KST",
             fontproperties=font,fontsize=10)
    disclaimer = ('핵심 안전 심사 보류 · 범위 미도달 PASS · 추격 금지'
                  if row['state']=='NEAR_OR_READY_PENDING_CORE'
                  else '연구 전용 · 범위 미도달 PASS · 추격 금지')
    fig.text(.08,.059,disclaimer,fontproperties=font,fontsize=10,color='#9a3412')
    fig.savefig(output,dpi=165,facecolor=fig.get_facecolor())
    plt.close(fig)


def render_mobile(page, report):
    if (page.count('</main>')!=1 or day(report['asof']).isoformat()+' 종가 기준' not in page
            or report.get('trade_approved') is not False):
        raise ValueError('WRONG_BASE_PREVIEW')
    body = f"<section><h2>실용 TOP5 · 연구 전용</h2><p>신규 연구 TOP5 {len(report['research_top5'])}건 · 매수가 접근 후 핵심 확인 보류 {len(report['pending_core_review'])}건</p>"
    for r in report['research_top5']+report['pending_core_review']:
        label = '핵심 안전자료 보류 · 미승인' if r['state']=='NEAR_OR_READY_PENDING_CORE' else '연구 TOP5 · 미승인'
        body += (f"<article><h3>{escape(r['name'])} {r['code']} · {r['price_state']}</h3><p>{label} · 원래 범위 "
                 f"{r['band'][0]:,}~{r['band'][1]:,}원 · 종가 {r['close']:,}원</p><p>구조손절 {r['stop']:,}원 · 계획 위험 "
                 f"{r['risk_pct']:.2f}% · R1 {r['r1']:,}원 · 미도달 PASS · 추격 금지</p></article>")
    return page.replace('</main>',body+'</section></main>',1)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',nargs=2,required=True)
    p.add_argument('--asof',required=True)
    p.add_argument('--completed-at',required=True)
    p.add_argument('--listing',nargs=2)
    p.add_argument('--sector',nargs=2)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--preview',nargs=3)
    p.add_argument('--charts',type=Path)
    a=p.parse_args()
    path,sha=Path(a.native[0]),a.native[1]
    l=listing_evidence(Path(a.listing[0]),a.listing[1],a.asof) if a.listing else None
    s=(Path(a.sector[0]),a.sector[1]) if a.sector else None
    report=run(path,sha,a.asof,a.completed_at,l,s)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,allow_nan=False,indent=2)
    if a.preview:
        page=Path(a.preview[0])
        digest_check(page,a.preview[1])
        with Path(a.preview[2]).open('x',encoding='utf-8') as f:
            f.write(render_mobile(page.read_text(),report))
    if a.charts:
        for row in report['research_top5']+report['pending_core_review']:
            render_chart(path,sha,a.asof,row,a.charts/f"{row['code']}_ULTIMATE_NEAR_ENTRY_연구.png")


if __name__=='__main__':
    main()
