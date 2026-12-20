import json,sys
from rolling import seed,merge
from prior_support import observe
cache=seed(sys.argv[1])
assert all(not {'band','stop','r1','r2','close','bucket','reference_geometry','native_reasons','sector_score','entry_valid_until'}&set(g) for g in cache.values())
# Synthetic prices for wiring checks only.
day='20261221'
market={c:dict(name=g['name'],bars=[dict(date=day,close=12345)]) for c,g in cache.items()}
fresh={next(iter(cache)):dict(score=None,close=12345)}
test,skipped=merge(day,market,{},fresh,cache)
assert all(test[c]==q for c,q in fresh.items())
assert all(q['close']==12345 for q in test.values()) and not skipped
assert all(g['both_periods_growing'] for c,g in test.items() if c not in fresh)
k=next(c for c in test if c not in fresh)
market[k]['name']='MISMATCH'
assert k in merge(day,market,{},fresh,cache)[1]
assert k not in merge(day,market,{},fresh,cache)[0]
z=[dict(low=90,high=100,role='fixture')]
for low,close,target in [(94,109,'RECOVERY'),(85,88,'CLOSE_BELOW'),(101,110,'NO_TEST'),(95,96,'UNRESOLVED')]:
 assert observe(z,101,dict(low=low,close=close,high=111))['state']==target
print('ROLLING_INPUT_ONLY_OK',len(cache),len(test))
