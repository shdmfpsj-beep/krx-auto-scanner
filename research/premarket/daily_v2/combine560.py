"""Dec 18 expansion. Preserve prior decisions verbatim. No data recollection."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import json,zipfile,hashlib,os
from technical560 import PIN,DAY,inputs,inspect
from chat_finance_compat import install,WEIGHTS
from ultimate_shadow_score import score
from dart_financial_screen import REVENUE,OPERATING

def extract(file,member,pin):
    if hashlib.sha256(Path(file).read_bytes()).hexdigest()!=pin: raise ValueError(file)
    with zipfile.ZipFile(file) as z:
        if z.testzip() or len(z.namelist())!=len(set(z.namelist())):raise ValueError('archive')
        return json.loads(z.read(member))

def getamounts(rows,ids):
    values=[r for r in rows if r['currency']=='KRW' and r['account_id'] in ids and all('3분기' in str(r[k]).replace(' ','') for k in ('thstrm_nm','frmtrm_q_nm'))]
    totals=[r for r in values if r['account_id'] in ('ifrs-full_Revenue','ifrs_Revenue')]
    keys=('thstrm_amount','frmtrm_q_amount','thstrm_add_amount','frmtrm_add_amount')
    try: amounts={tuple(int(str(r[k]).replace(',','')) for k in keys) for r in totals or values}
    except (KeyError,TypeError,ValueError):return None
    return list(amounts.pop()) if len(amounts)==1 else None

def assess(old,q):
    if q['status']!='000':return {'status':q['status']}
    receipt=q['receipt']
    if receipt>=DAY or receipt not in old['2026']['CFS']:return {'status':'RECEIPT_CONFLICT'}
    sales=getamounts(q['rows'],REVENUE)
    op=getamounts(q['rows'],OPERATING)
    if not sales or not op:return {'status':'INCOMPLETE_OR_AMBIGUOUS'}
    for i,y in [(2,'2026'),(3,'2025')]:
        ref,=old[y]['CFS'].values()
        if (sales[i],op[i])!=(ref['sales'],ref['op']):return {'status':'COMPARATIVE_MISMATCH_'+y,'sales':sales,'op':op}
    if min(sales[2:]+op[2:])<=0:return {'status':'BAD_DENOMINATOR'}
    both=min(sales+op)>0 and all(v[0]>v[1] and v[2]>v[3] for v in (sales,op))
    m=100*op[2]/sales[2]
    gr=dict(sales_yoy_pct=100*(sales[2]/sales[3]-1),op_yoy_pct=100*(op[2]/op[3]-1),margin_pct=m,margin_yoy_pp=m-100*op[3]/sales[3],operating_profit_krw=op[2])
    points=score(dict(growth=gr),{},None)['components']['growth']
    return dict(status='MATCH',receipt=receipt,score=points,score_period='NINE_MONTH_CUMULATIVE',growth=gr,both_periods_growing=both,
        official_statement_rows=dict(sales_krw=sales,operating_profit_krw=op,scope='CFS',period_order=['q3_current','q3_prior','ytd_current','ytd_prior'],payload_sha256=q['payload_sha256']),
        source_url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+receipt,amendment_chain_verified=False)

def main():
    prior=extract('prior.zip','actual_classification.json','313437768d5ddfceb244c9e7fb7e86a0964d60ff87f6cf3d791dd3f74e6fa1e0')
    fin=extract('finance.zip','finance.json','fa6622f1d2d9406cdaefd55f1ad47c387008938682bb960fdffccf53762589c1')
    tech=extract('tech.zip','qualified_chart_pool.json','5fec3e8a22d5f2188759a415388c0d0844fa7191cd7ee31a8947b3732008031c')
    supplement=extract('quarter.zip','quarter.json',os.environ['QUARTER_SHA'])
    assert prior['source_sha256']==fin['source_sha256']==tech['source_id']==PIN and not prior['top']
    assert prior['history']['verified'] and not prior['trade_approved'] and not prior['delivery_authorized']
    classify=install()
    from ultimate_daily_work import excluded_business
    expiry=prior['expiry']
    base={x['code'] for x in prior['candidate_disposition']}
    assert len(base)==28 and not base.intersection(supplement) and len(supplement)==560
    blocked=set(prior['history']['blocked'])
    audit=[]; rows=[]; scan={}; raw={}
    for c,s,t in inputs():
        info=inspect(s,t,expiry)
        q=assess(fin['rows'][c],supplement[c])
        product=bool(info['kind_exclusion'] or excluded_business(c,DAY) or t['pharmaceutical_biotech_excluded'])
        use=bool(q.get('both_periods_growing') and not product)
        audit.append(dict(**info,financial=q,product_excluded=product,include=use))
        if not use:continue
        assert not info['native_verified'] and c not in base
        scan[c]=t
        raw[c]=(s['market'],info['close'])
        rows.append(dict(code=c,name=s['name'],close=info['close'],band=None,stop=None,r1=None,r2=None,route=None,signal_date=DAY,
            native_reasons=t['reasons'],reasons=[],growth=q['growth'],sector_evidence=None,core_state='UNKNOWN',issuer_findings={},
            work_finance=dict(local_flags=[],finance=dict(weight=25,points=q['score'],evidence=()),statement=None),
            source_growth=dict(**q,reference_geometry=info['reference_geometry']),legacy_observation_only=True))
    counts=dict(Counter(x['financial']['status'] for x in audit))
    Path('audit560.json').write_text(json.dumps(dict(counts=counts,rows=audit,trade_approved=False,delivery_authorized=False,weights=WEIGHTS,asof=DAY),ensure_ascii=False,allow_nan=False))
    print('AUDIT',counts,'INCLUDED',len(rows),flush=True)
    if not rows:raise ValueError('no changed classification input')
    new=classify(rows,scan,raw,blocked,{},{},dict(regular_session_certified=False,duplicate_scope_verified=True),DAY,PIN,expiry,datetime.now(timezone.utc).isoformat())
    assert not new['top'] and new['decision']=='HOLD'
    result=dict(prior)
    result['base_intake_sha256']=result.pop('intake_sha256')
    result.update(base_artifact=17307720854,finance_artifact=17314700242,quarter_sha256=os.environ['QUARTER_SHA'],amendment_chain_verified=False,signal_active=new['signal_active'])
    for k in ('watch','review','candidate_disposition'):result[k]=prior[k]+new[k]
    allrows=result['candidate_disposition']
    assert len({x['code'] for x in allrows})==len(allrows)==28+len(rows)
    result['disposition_counts']=dict(Counter(x['bucket'] for x in allrows))
    Path('actual_classification.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile('classified.zip','w') as z:z.write('actual_classification.json')
    print('COMBINED',result['disposition_counts'])
if __name__=='__main__':main()
