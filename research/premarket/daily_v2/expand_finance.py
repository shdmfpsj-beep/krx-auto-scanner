"""Collect new issuer evidence only. No ranking, orders, delivery or historical approvals."""
import hashlib,json,os,re,time,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from dart_financial_screen import corp_codes

def fetch(batch,year,key):
    params=dict(crtfc_key=key,corp_code=','.join(batch),bsns_year=str(year),reprt_code='11014')
    try:
        with urlopen('https://opendart.fss.or.kr/api/fnlttMultiAcnt.json?'+urlencode(params),timeout=25) as response:
            data=json.loads(response.read(10000000))
        status=data.get('status','')
        return (status if re.fullmatch('[0-9]{3}',status) else 'INVALID'),data.get('list',[])
    except Exception as exc:
        return type(exc).__name__,[]

def main():
    d=Path(__file__).parent.parent
    gap=json.loads((d/'dots_chart_input_gap_20261218.json').read_text())
    assert hashlib.sha256(Path('raw.zip').read_bytes()).hexdigest()==gap['source_sha256']
    skip={x['code'] for x in gap['rows']}
    codes=set()
    with zipfile.ZipFile('raw.zip') as z:
        for ep in ('stk','ksq'):
            codes.update(x['ISU_CD'] for x in json.loads(z.read('krx_live_attempt/'+ep+'_bydd_trd_20261218.json'))['OutBlock_1'])
    key=os.environ.get('DART_API_KEY')
    if not key: raise ValueError('DART_KEY_NOT_AVAILABLE')
    try: mapping=corp_codes(key)
    except Exception as e: raise ValueError('CORP_LIST_'+type(e).__name__) from None
    ids=sorted({mapping[c] for c in codes-skip if c in mapping})
    assert ids
    results=defaultdict(dict)
    stats=Counter()
    report=dict(asof=gap['asof'],source_sha256=gap['source_sha256'],universe=len(codes),existing=len(skip),additional_mapped=len(ids),responses=stats,rows=results,trade_approved=False,delivery_authorized=False,decision='HOLD',point_in_time_certified=False)
    for year in (2026,2025):
        group=ids if year==2026 else sorted({mapping[c] for c in results})
        for start in range(0,len(group),80):
            batch=group[start:start+80]
            status,rows=fetch(batch,year,key)
            stats[status]+=1
            for x in rows:
                c=x.get('stock_code')
                if c not in codes-skip or mapping.get(c)!=x.get('corp_code') or mapping[c] not in batch: continue
                if x.get('bsns_year')!=str(year) or x.get('reprt_code')!='11014' or x.get('sj_div') not in ('IS','CIS'): continue
                receipt=x.get('rcept_no','')
                if not re.fullmatch('[0-9]{14}',receipt) or receipt[:8]>gap['asof']: continue
                name=x.get('account_nm','').replace(' ','')
                field={'매출액':'sales','영업이익':'op','영업이익(손실)':'op'}.get(name)
                amount=str(x.get('thstrm_add_amount','')).replace(',','')
                div=x.get('fs_div')
                if div not in ('CFS','OFS') or not field or not re.fullmatch('-?[0-9]+',amount) or x.get('currency')!='KRW': continue
                row=results[c].setdefault(str(year),{}).setdefault(div,{}).setdefault(receipt,{})
                v=int(amount)
                row[field]=v if row.get(field,v)==v else None
            Path('finance.json').write_text(json.dumps(report,ensure_ascii=False))
            print(year,start,status,len(results),flush=True)
            if status not in ('000','013'): raise ValueError('DART_RESPONSE_'+status)
            time.sleep(.35)
    print('EVIDENCE_ONLY',len(ids),len(results),stats)
if __name__=='__main__':main()
