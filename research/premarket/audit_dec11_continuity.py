"""Count independent identity/price diagnostics, not corporate-action classifications."""
from collections import Counter
from hashlib import sha256
from zipfile import ZipFile
from pathlib import Path
import json,sys

RAW='4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7'
RESULT='ded59a5219e754e0c36abdbf7bb3d861cc6fdead55dcca4260e7e43b8687d6ee'


def table(z,day):
    out={}
    for market,ep in [('KOSPI','stk'),('KOSDAQ','ksq')]:
        for r in json.loads(z.read(f'krx_live_attempt/{ep}_bydd_trd_{day}.json'))['OutBlock_1']:
            c=r['ISU_CD']
            assert c not in out and r['BAS_DD']==day and r['MKT_NM']==market
            out[c]=(market, *(int(r[k]) for k in ('LIST_SHRS','TDD_CLSPRC','CMPPREVDD_PRC')))
    return out


def audit(raw_path, result_path):
    assert sha256(raw_path.read_bytes()).hexdigest()==RAW
    assert sha256(result_path.read_bytes()).hexdigest()==RESULT
    with ZipFile(raw_path) as z:
        prev=table(z,'20261210')
        today=table(z,'20261211')
    with ZipFile(result_path) as z:
        result=json.loads(z.read('20261211/daily_decision.json'))
    flags={}
    counts=Counter()
    for c,(market,shares,close,delta) in today.items():
        if c not in prev or prev[c][0]!=market:
            key='PRIOR_MISSING_OR_MARKET_CHANGED'
        else:
            share_flag=prev[c][1]!=shares
            ref_flag=prev[c][2]!=close-delta
            key=('BOTH' if share_flag and ref_flag else 'SHARES_ONLY' if share_flag else
                 'REF_ONLY' if ref_flag else 'NO_DIAGNOSTIC')
        counts[key]+=1
        if key!='NO_DIAGNOSTIC':
            flags[c]=key
    probes={c:flags[c] for c in ['114810','293580','000990','0091L0']}
    overlap=sorted(set(flags)&{x['code'] for x in result['candidate_disposition']})
    assert (len(prev),len(today),len(prev.keys()&today.keys()),len(flags))==(2770,2770,2769,20)
    assert counts=={'SHARES_ONLY':17,'REF_ONLY':1,'BOTH':1,'PRIOR_MISSING_OR_MARKET_CHANGED':1,'NO_DIAGNOSTIC':2750}
    assert probes=={'114810':'REF_ONLY','293580':'BOTH','000990':'SHARES_ONLY','0091L0':'PRIOR_MISSING_OR_MARKET_CHANGED'}
    assert prev['114810'][2]==8780 and today['114810'][2]-today['114810'][3]==8390
    assert not overlap and set(prev)-set(today)=={'001527'}
    return dict(counts=counts,examples=probes,overlap=overlap,prior_only=sorted(set(prev)-set(today)),
                true_positive_rate=None,proves_absence=False)


if __name__=='__main__':
    print(json.dumps(audit(*(Path(p) for p in sys.argv[1:])),indent=2))
