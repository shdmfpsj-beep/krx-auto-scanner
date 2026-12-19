"""Reported fills compared with raw ranges. Outcomes never enter selection."""
import json,zipfile,sys,hashlib
from pathlib import Path
def replay(path):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988':
        raise ValueError('scope')
    result=[]
    with zipfile.ZipFile(path) as z:
        bars={}
        for n in sorted(z.namelist()):
            if n.startswith('krx_live_attempt/stk_bydd_trd_') and n.endswith('.json') and not n.endswith('.meta.json'):
                for x in json.loads(z.read(n))['OutBlock_1']:
                    if x['ISU_CD'] in ('280360','013580'):
                        bars.setdefault(x['ISU_CD'],{})[x['BAS_DD']]=[int(x[k].replace(',','')) for k in ('TDD_LWPRC','TDD_HGPRC','TDD_CLSPRC')]
    for c,day,buy,exit_day,sell,stop in [('280360','20261203',126000,'20261216',None,None),('013580','20261215',27300,'20261217',26300,26500)]:
        b=bars[c]
        before=sorted(d for d in b if d<day)
        after=sorted(d for d in b if d>day)
        closes=[b[d][2] for d in before]
        pct=lambda v:round((v/buy-1)*100,3)
        result.append(dict(code=c,signal=before[-1],ma5=sum(closes[-5:])/5,ma20=sum(closes[-20:])/20,entry_day=day,buy=buy,entry_range=b[day][:2],entry_possible=b[day][0]<=buy<=b[day][1],reported_exit_day=exit_day,exit_range=b[exit_day][:2],exit_price=sell,reported_gross_pct=pct(sell) if sell else None,first_close_below_stop=next((d for d in [day]+after if stop and b[d][2]<stop),None),close_returns_after_entry={i:pct(b[after[i-1]][2]) if len(after)>=i else None for i in (5,10,20)}))
    return result
if __name__=='__main__':print(json.dumps(replay(sys.argv[1]),indent=2))
