# 2026-12-17 research: with_finance compatibility
Checked 2026-12-19 KST. No operating or branch changes outside DOTS research.
 
- WORK 8a7415c directly imports `with_finance` from the scoring module. The pinned scoring blob 9441b87 does not define it. Executing that exact import in isolation raised ImportError; this is not a full WORK boot.
- Chat 421ad01 uses its existing [fixed score adapter](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/421ad01e03b04d835c3f53efa29a07392d47a89a/research/premarket/work_fixed_score_adapter.py), which imports only `score, WEIGHTS` from that module and implements `with_finance` locally. That is the route used by the already verified 31-symbol offline replay (294e8df).
- DOTS scoring blob 87e8d24386120f52cb27be5716d7b04936612666 contains a different historical research helper. It calls reweight and changes the scales to structure 35, growth 5, sector 15, turnover 25, relative strength 20 before overlaying auxiliary points. Do not copy that helper into WORK or Chat. Recommend preserving the fixed adapter path, with the existing source-evidence gating at its caller.
- Nine executed assertions passed. Inputs to the component tests were synthetic; issuer scores were not recalculated. A missing sector stays null; observed weight then 80/100, no full score. Missing finance stays null; observed weight then 75/100. Arbitrary auxiliary points do not overwrite the fixed-score component.
- No new official industry input; existing 74/80 market-day coverage and expiry remain unchanged. This compatibility evidence does not certify prices, approve trades, or establish holding-period returns.

## Observed proof
```json
{
  "checks": [
    "fixed_weights",
    "work_direct_import_fails",
    "chat_adapter_import",
    "fixed_full_score",
    "no_evidence_no_growth",
    "missing_sector_stays_null",
    "auxiliary_points_not_injected",
    "growth_cap",
    "legacy_reweight_changes_components"
  ],
  "work_import_error": "cannot import name 'with_finance'",
  "fixed": {
    "components": {
      "structure": 30,
      "growth": 20,
      "sector": 10,
      "turnover": 9,
      "relative_strength": 4
    },
    "evidence": [
      "structure",
      "growth",
      "sector",
      "turnover",
      "relative_strength"
    ],
    "observed_weight": 100,
    "observed_points": 73,
    "full_score": 73,
    "finance": {
      "evidence": [],
      "weight": 25,
      "points": 20
    }
  },
  "legacy": {
    "components": {
      "structure": 30,
      "turnover": 15,
      "relative_strength": 16,
      "sector": 7.5,
      "growth": 4
    },
    "evidence": [
      "structure",
      "turnover",
      "relative_strength",
      "sector",
      "growth"
    ],
    "growth_basis": null,
    "observed_points": 72.5,
    "observed_weight": 100,
    "full_score": 72.5,
    "finance": {
      "weight": 5,
      "points": 4,
      "evidence": []
    }
  },
  "no_growth": {
    "components": {
      "structure": 30,
      "growth": null,
      "sector": 10,
      "turnover": 9,
      "relative_strength": 4
    },
    "evidence": [
      "structure",
      "sector",
      "turnover",
      "relative_strength"
    ],
    "observed_weight": 75,
    "observed_points": 53,
    "full_score": null,
    "finance": {
      "evidence": [],
      "weight": 0,
      "points": null
    }
  },
  "no_sector": {
    "components": {
      "structure": 30,
      "growth": 20,
      "sector": null,
      "turnover": 9,
      "relative_strength": 4
    },
    "evidence": [
      "structure",
      "growth",
      "turnover",
      "relative_strength"
    ],
    "observed_weight": 80,
    "observed_points": 63,
    "full_score": null,
    "finance": {
      "evidence": [],
      "weight": 25,
      "points": 20
    }
  }
}
```

## Offline reproduction
Use `ultimate_shadow_score.py`, `work_fixed_score_adapter.py` and `work_krx_classify.py` from 421ad01 (save latter as `chat_copy.py`); copy WORK 8a7415c `work_krx_classify.py` as `work_copy.py`. Place the two research files `ultimate_shadow_score.py` and `ultimate_finance_aux.py` from 294e8df in a local `dots/` directory. Run this as `python test_compat.py`:

```python
import importlib.util,json,sys
from pathlib import Path
from ultimate_shadow_score import WEIGHTS, score
from work_fixed_score_adapter import with_finance

expected=dict(structure=35,growth=25,sector=20,turnover=15,relative_strength=5)
assert WEIGHTS==expected
checks=['fixed_weights']
work_line=next(l for l in Path('work_copy.py').read_text().splitlines() if l.startswith('from ultimate_shadow_score import'))
try:
    exec(work_line,{})
except ImportError as e:
    error=str(e)
    assert "cannot import name 'with_finance'" in error
else:
    raise AssertionError('expected missing import')
checks.append('work_direct_import_fails')
assert 'from work_fixed_score_adapter import score, with_finance' in Path('chat_copy.py').read_text()
checks.append('chat_adapter_import')
p=dict(components=dict(structure=30,growth=20,sector=10,turnover=9,relative_strength=4))
a=dict(weight=5,points=4,evidence=())
f=with_finance(p,a)
assert f['full_score']==73 and f['observed_weight']==100 and f['components']==p['components']
checks.append('fixed_full_score')
n=with_finance(p,dict(weight=0,points=None,evidence=()))
assert n['components']['growth'] is None and n['observed_weight']==75 and n['full_score'] is None
checks.append('no_evidence_no_growth')
b=dict(components=p['components']|{'sector':None})
m=with_finance(b,a)
assert m['components']['sector'] is None and m['observed_weight']==80 and m['full_score'] is None
checks.append('missing_sector_stays_null')
assert with_finance(p,dict(weight=25,points=999,evidence=()))['components']['growth']==20
checks.append('auxiliary_points_not_injected')
try:
    with_finance(dict(components=p['components']|{'growth':26}),a)
except AssertionError:
    pass
else:
    raise AssertionError('cap failed')
checks.append('growth_cap')
sys.path.insert(0,str(Path('dots').resolve()))
spec=importlib.util.spec_from_file_location('dots_shadow',Path('dots/ultimate_shadow_score.py'))
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
l=old.with_finance(p,a)
assert old.PROPOSED_WEIGHTS!=expected and l['components']!=f['components']
checks.append('legacy_reweight_changes_components')
print(json.dumps({'checks':checks,'work_import_error':"cannot import name 'with_finance'",'fixed':f,'legacy':l,'no_growth':n,'no_sector':m},allow_nan=False))
```
