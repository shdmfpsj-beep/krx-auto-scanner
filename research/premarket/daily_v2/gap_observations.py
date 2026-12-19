"""Annotated price observations, never substituted for formal structure points."""
from pathlib import Path
import json,zipfile,hashlib,sys
from statistics import mean
def observe(raw,classification):
    gap=json.loads(Path(__file__).parents[1].joinpath('dots_chart_input_gap_20261218.json').read_bytes())
    for p,key in ((raw,'source_sha256'),(classification,'classified_sha256')):
        if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=gap[key]: raise ValueError(key)
    with zipfile.ZipFile(classification) as c:
        pool={x['code']:x for x in json.loads(c.read('actual_classification.json'))['candidate_disposition']}
    rows=gap['rows']
    assert len(rows)==len(pool)==len({x['code'] for x in rows})
    bars={c:[] for c in pool}
    with zipfile.ZipFile(raw) as z:
        days=json.loads(z.read('krx_source_manifest.json'))['session_dates']
        assert days[-1]==gap['asof']
        for day in days[-20:]:
            for m in ('stk','ksq'):
                for x in json.loads(z.read(f'krx_live_attempt/{m}_bydd_trd_{day}.json'))['OutBlock_1']:
                    if x['ISU_CD'] in bars:
                        assert x['BAS_DD']==day
                        bars[x['ISU_CD']].append([int(x[k].replace(',','')) for k in ('TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')])
    for row in rows:
        code=row['code']
        b=bars[code]
        h,l,p,vol,value=b[-1]
        assert len(b)==20 and row['close']==pool[code]['close']==p and row['final_bucket']==pool[code]['bucket']
        def change(col):
            old=mean(x[col] for x in b[-10:-5])
            return round(100*(mean(x[col] for x in b[-5:])/old-1),2) if old else None
        g=row['reference_only']
        row.update(close_position_pct=round(100*(p-l)/(h-l),2) if h>l else None,volume_5v5_pct=change(3),value_5v5_pct=change(4),ref_test=None)
        if g:
            lo,hi=g['low'],g['high']
            row['ref_test']='CLOSE_BELOW' if p<lo else 'INSIDE' if p<=hi else 'CLOSE_ABOVE_AFTER_TOUCH' if l<=hi else 'ABOVE_NO_TOUCH'
            row['ref_r1_from_close_pct']=round(100*(g['r1']/p-1),2) if g.get('r1') else None
    return gap
if __name__=='__main__': print(json.dumps(observe(*sys.argv[1:]),ensure_ascii=False,indent=2))
