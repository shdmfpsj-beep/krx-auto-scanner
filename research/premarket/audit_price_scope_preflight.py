"""Research preflight checks. All fixtures lack common rights clearance."""
import ast, copy, json, sys, zipfile
from pathlib import Path
def run(source, report):
    tree=ast.parse(Path(source).read_text(encoding='utf-8'))
    f=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='preview')
    ns={}
    exec(compile(ast.Module(body=[f],type_ignores=[]),source,'exec'),ns)
    with zipfile.ZipFile(report) as z:
        c=json.loads(z.read('WORK_20261211_results.json'))['contract']
    assert c['corporate_actions_certified'] is False
    def reason(v):
        # Calling the gate must stop before the authorized request, selections or chart code.
        try: ns['preview'](None,{'asof':c['asof']},v,{},None,{}, {})
        except ValueError as e: return str(e)
        raise AssertionError('unexpected preflight success')
    incorrect=copy.deepcopy(c)
    incorrect['price_scope']['verified_dates']=['20261210']
    missing={k:v for k,v in c.items() if k!='price_scope'}
    result=dict(actual=reason(c), wrong_date=reason(incorrect), missing_scope=reason(missing))
    assert result==dict(actual='MARKET_SCOPE',wrong_date='SESSION_SCOPE',missing_scope='MARKET_SCOPE')
    print(json.dumps(result))
if __name__=='__main__':run(*sys.argv[1:])
