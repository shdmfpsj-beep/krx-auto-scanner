"""Use standalone KRX filing rows and dated peer decisions. No changes to orders or signals."""
from v3_daily_join import score_snapshot, require, number
from ultimate_v3_confirmed_score import structure_points
from math import isclose
import re

def growth(src,day):
    f=src.get('official_statement_rows') or {}
    if (not src.get('source_url') or not re.fullmatch('[0-9]{14}',str(src.get('receipt')))
        or str(src['receipt'])[:8]>day or f.get('scope') not in ('CFS','OFS')
        or not re.fullmatch('[0-9a-f]{64}',str(f.get('payload_sha256')))
        or (f.get('period_order') or [])[:2]!=['q3_current','q3_prior']):
        return None
    a,b=f['sales_krw'][:2]
    c,d=f['operating_profit_krw'][:2]
    if not all(number(v) for v in (a,b,c,d)) or min(a,b,d)<=0:return None
    sales=100*(a-b)/b
    op=100*(c-d)/d
    margin=100*c/a
    prior=100*d/b
    q=src.get('quarterly') or {}
    for k,v in [('sales_yoy_pct',sales),('operating_profit_yoy_pct',op),('op_margin_pct',margin)]:
        if k in q and (not number(q[k]) or not isclose(q[k],v,abs_tol=.005)):return None
    # Existing WORK 25-point standalone formula (ultimate_shadow_score 81d4e3c6).
    def fraction(x,m):return min(1,max(0,x/m))
    return round(8*fraction(sales,20)+8*fraction(op,30)+5*fraction(margin,15)+4*fraction(margin-prior,4),6)

def operating(snapshot,intake,handoff):
    require(snapshot['source_sha256']==handoff['source_sha256'] and snapshot['asof']==handoff['asof'])
    require(handoff['trade_approved'] is False and handoff['delivery_authorized'] is False)
    out=score_snapshot(snapshot,intake)
    raw={r['code']:r for r in snapshot['candidate_disposition']}
    peers={r['code']:r for r in handoff['rows']}
    require(len(peers)==len(handoff['rows']) and peers.keys()<=raw.keys())
    for x in out['rows']:
        c=x['code']
        row=raw[c]
        src=row.get('source_growth') or {}
        p=x['points']
        matched=src.get('code')==c or (src.get('code') is None and src.get('status')=='MATCH'
            and src.get('source_url')=='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+str(src.get('receipt')))
        if p['growth'] is None and matched:
            p['growth']=growth(src,snapshot['asof'])
        peer=peers.get(c,{})
        if (p['sector'] is None and peer.get('peer_coverage')=='VERIFIED_DATED_ROSTER'
            and peer.get('multi_window_leading') is False and peer.get('krx_industry')):
            p['sector']=0
            x['sector_basis']='DATED_PEER_NOT_LEADING'
        x['missing']=[k for k,v in p.items() if v is None]
        x['total']=None if x['missing'] else round(sum(p.values()),6)
        x['rank']=None
        x['watch_score_65']=None
        x['reference_chart']=None
        x['reference_total']=None
        if x['bucket']!='WATCH':continue
        if set(x['missing'])<={'structure'}:
            x['watch_score_65']=round(sum(v for k,v in p.items() if k!='structure'),6)
        g=src.get('reference_geometry') or {}
        if (p['structure'] is None and g and matched and src.get('close',row['close'])==row['close']
            and g.get('expiry','')[:10].replace('-','')>=snapshot['asof']):
            value=structure_points(dict(band=[g.get('low'),g.get('high')],stop=g.get('stop'),
                r1=g.get('r1'),close=row['close'],price_state=src.get('native_state'),reasons=row.get('reasons',[])))
            if value is not None:
                x['reference_chart']=round(value,6)
                if x['watch_score_65'] is not None:x['reference_total']=round(x['watch_score_65']+value,6)
    ranked=sorted((x for x in out['rows'] if x['total'] is not None and x['bucket']!='EXCLUDED'),key=lambda x:-x['total'])
    for i,x in enumerate(ranked):
        x['rank']=ranked[i-1]['rank'] if i and ranked[i-1]['total']==x['total'] else i+1
    out.update(ranked=len(ranked),coverage={k:sum(x['points'][k] is not None for x in out['rows']) for k in out['weights']},
               watch65=sum(x['watch_score_65'] is not None for x in out['rows']),
               reference_count=sum(x['reference_total'] is not None for x in out['rows']),
               decision=snapshot['decision'],top_count=len(snapshot['top']))
    return out
