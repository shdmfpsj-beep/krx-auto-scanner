"""Build research-only growth input from preserved DART evidence."""
import argparse,hashlib,json
from pathlib import Path
def build(e,day):
    originals={r['code']:r for r in e['original_statements']}
    rows=[]
    for r in e['rows']:
        try:
            x=r['interim']; a=originals[r['code']]['interim']; p=a['payload']; i=a['identity']
            h=hashlib.sha256(json.dumps(p,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            if not (h==a['sha256']==x['source_sha256'] and i['receipt']==x['receipt'] and i['params']==dict(bsns_year=day[:4],corp_code=x['corp_code'],fs_div='CFS',reprt_code='11014') and x['filing_date'].replace('-','')<=day and p['status']=='000'): continue
            def pair(k,fields=('thstrm_add_amount','frmtrm_add_amount')):
                rr=[z for z in p['list'] if z['account_id']==k and z['currency']=='KRW' and z['rcept_no']==x['receipt']]
                if len(rr)!=1: raise ValueError('ambiguous account')
                return tuple(int(rr[0][k]) for k in fields)
            s,t=pair('ifrs-full_Revenue'); o,q=pair('dart_OperatingIncomeLoss')
            if min(s,t)<=0: continue
            sy=100*(s/t-1); oy=100*(o/q-1) if q>0 else None; m=100*o/s; delta=m-100*q/t
            f=lambda v,k:max(0,min(1,v/k))
            score=8*f(sy,20)+(8*f(oy,30) if o>0 and oy is not None else 8 if o>0 and q<=0 else 0)+5*f(m,15)+4*f(delta,4)
            quarter=None
            try:
                cs,ps=pair('ifrs-full_Revenue',('thstrm_amount','frmtrm_q_amount')); co,po=pair('dart_OperatingIncomeLoss',('thstrm_amount','frmtrm_q_amount'))
                if min(cs,ps)>0:
                    quarter=dict(sales_yoy=100*(cs/ps-1),op_yoy=100*(co/po-1) if po>0 else None,margin=100*co/cs,margin_change=100*(co/cs-po/ps),turnaround=co>0 and po<=0)
            except (KeyError,TypeError,ValueError,ZeroDivisionError): pass
            rows.append(dict(code=r['code'],score_period='NINE_MONTH_CUMULATIVE',quarter=quarter,score=score,research_only=True,receipt=x['receipt'],source_sha256=h,sales_yoy=sy,op_yoy=oy,margin=m,margin_change=delta))
        except (KeyError,TypeError,ValueError,ZeroDivisionError): continue
    return dict(asof=day,rows=rows,point_in_time_certified=False)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('evidence','asof','output'): p.add_argument('--'+k,required=True)
    a=p.parse_args()
    Path(a.output).write_text(json.dumps(build(json.loads(Path(a.evidence).read_text()),a.asof),ensure_ascii=False,indent=2))
