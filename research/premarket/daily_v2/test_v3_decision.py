"""Contract cases only. No price data or rescoring."""
from classify_daily import validate_decision
from work_krx_dated import reviewed

def check(state,n,regular,history,ok):
    rows=[dict(code=str(i),bucket='TOP A' if i==0 else 'TOP B') for i in range(n)]
    try:
        validate_decision(dict(candidate_disposition=rows,top=rows,decision=state),
            dict(regular_session_certified=regular,duplicate_scope_verified=history),n)
    except ValueError:
        if ok:raise
    else:
        assert ok
if __name__=='__main__':
    for case in [('HOLD',0,False,True,True),('CASH',0,True,True,True),
                 ('RESEARCH_TOP',2,True,True,True),('RESEARCH_TOP',6,True,True,False),
                 ('RESEARCH_TOP',1,False,True,False),('RESEARCH_TOP',1,True,False,False),
                 ('HOLD',1,True,True,False)]:
        check(*case)
    print('WORK_DECISION_CONTRACT_7_OK')
