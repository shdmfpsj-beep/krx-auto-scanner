"""Reproduce the pinned Chat implementation, without executing its workflow.
Pass the unmodified entry_outcomes.py from Chat commit 200d205 as argv[1].
"""
import ast, json, sys
from pathlib import Path
from datetime import datetime
from dots_recovery_ab_20261218 import evaluate

def run(source):
    tree=ast.parse(Path(source).read_text())
    function=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='observation']
    assert len(function)==1
    ns=dict(datetime=datetime)
    exec(compile(ast.Module(body=function,type_ignores=[]),source,'exec'),ns)
    row=dict(bucket='TOP A',duplicate_clear_20d=True,band=[100,101],stop=96,entry_valid_until='2026-10-12T15:30:00+09:00')
    old=ns['observation']
    evidence={}
    for n in (5,10,20):
        bars=[(f'202610{12+j:02d}',100,102,99,100) for j in range(n)]
        bars[-1]=(bars[-1][0],100,101,94,95)
        bars.append(('NEXT_SESSION',90,94,89,91))
        clean=[dict(zip(('open','high','low','close'),x[1:])) for x in bars]
        seen=old(row,bars)['windows'][n]
        correct=evaluate(clean,100,101,96,n); pending=evaluate(clean[:-1],100,101,96,n)
        assert seen['exit_basis']=='HORIZON_CLOSE' and seen['gross_pct']==-5
        assert correct==dict(pct=-10.0,stop=True) and pending is None
        assert evaluate([dict(open=102,close=100)]*n,100,101,96,n) is None
        evidence[n]=dict(existing=seen,expected_liquidation=correct,next_open_missing=pending)
    result=dict(status='REPRODUCED',chat_commit='200d20512897b8b5502c5c722322d70347e42994',synthetic_only=True,
        defect='STOP_ON_HORIZON_LAST_CLOSE_SUBSTITUTES_UNEXECUTABLE_CLOSE_FOR_NEXT_OPEN',
        suggested_contract='Load N+1 when available; if stop is first observed at N close, show close mark separately and price liquidation at the next open, or mark liquidation pending.',
        outcomes=evidence)
    Path('dots_horizon_exit_audit_20261218.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS: horizon-boundary stop regression reproduced for 5, 10, 20')
if __name__=='__main__':run(sys.argv[1])
