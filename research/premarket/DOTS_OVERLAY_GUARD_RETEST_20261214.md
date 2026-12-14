# DOTS 날짜 보호 수정 독립 재검증 | 2026-12-14 18:55 KST 예약

채팅 개발 커밋 23fa6ac5247c5fa1ee62db66d511155a02e2cd56. GitHub 동결 원본 무발송 49258603118 성공, artifact 16736572214 SHA-256 GitHub 메타데이터 7966e15d610d9d83a951e328aa1120c5e73479a3db6a1ff26ac19b6ac24f9268. Smoke 49258603112 성공. GitHub output bytes 자체는 이번에는 내려받지 않았다. 같은 pin으로 이전 12/11 원본 및 old overlay를 로컬 재사용했다.

독립 로컬 검증에서 미래 봉·중복 봉·기준일 봉 누락에 차트·거래대금·상대강도 미산출, 서로 다른 pool 기준일 및 반복 성장행 거부, 기존 후보 밖 합성 종목 WATCH이며 진입가와 손절 없음. 31종목의 분류·총점·세부 배점 동일, 그룹 기준 변경으로 14종목의 구·신 순위 쌍만 달라짐(교집합 증거끼리 비교). 실제 입력의 outside_pool은 0. 거래 적격·성과 개선 증거 없음. 아직 허용 날짜는 YYYYMMDD 형식/순서만 검사하고 공식 거래일 캘린더·별도 geometry 증거·공시 시점 인증을 대체하지 않는다.

WORK 8a7415c / 49229855114 유지. 다음 신규 원본은 12/15 08:00 KST 이후 WORK 공식 자료 및 별도 무발송 검증 증거로만 검증. 기존 4계획과 현대글로비스 참고구간을 바꾸지 않는다. 이번 자동 회차에서 신규 KRX/DART 요청, 예약 변경, 운영 브랜치 변경 또는 주문 없음.

재현: 위 핀의 chat_integrated_overlay.py를 fixed.py로 보존. 기존 DOTS 4e354c4 재현에 쓰인 replay.json, pool.json, growth.json, overlay.json을 ../market-overlay-1827에 놓는다. 이전 결과가 일치하는지 다음 코드로 확인한다.

```python
import copy,json
from pathlib import Path
from fixed import score
load=lambda k:json.loads(Path('../market-overlay-1827/'+k+'.json').read_text())
a,p,g,o=map(load,('replay','pool','growth','overlay'))
d='20261211'
r=score(a,p,g,d)
assert len(r['rows'])==31 and not r['trade_approved'] and not r['used_to_select_candidates']
assert {x['code']:(x['decision'],x['points'],x['new_components']) for x in r['rows']}=={x['code']:(x['decision'],x['points'],x['new_components']) for x in o['rows']}
def raises(fn):
 try: fn()
 except ValueError:return
 raise AssertionError('not rejected')
raises(lambda:score(a,dict(p,asof='20261231'),g,d))
raises(lambda:score(a,p,dict(g,rows=g['rows']+[g['rows'][0]]),d))
for mode in ('future','duplicate','stale'):
 q=copy.deepcopy(p)
 v=next(x for x in q['candidates'] if x.get('geometry_validated') and len(x.get('bars',[]))>=20 and next((u['new_components']['structure'] for u in r['rows'] if u['code']==x['code']),None) is not None)
 b=v['bars']
 if mode=='future':b[-2]['date']='2026-12-31'
 if mode=='duplicate':b[-2]['date']=b[-1]['date']
 if mode=='stale':b.pop()
 row=next(x for x in score(a,q,g,d)['rows'] if x['code']==v['code'])
 assert all(row['new_components'][k] is None for k in ('structure','turnover','relative_strength'))
z=score(a,p,dict(g,rows=g['rows']+[dict(code='000001',research_only=True,score=25)]),d)
assert any(x['code']=='000001' and x['entry'] is None and x['stop'] is None and not x['approved'] for x in z['outside_pool'])
assert len(z['rows'])==31
print(json.dumps({'frozen_rows_unchanged':31,'rank_pair_changes':sum((x['old_rank'],x['new_rank'])!=(y['old_rank'],y['new_rank']) for x,y in zip(r['rows'],o['rows'])),'guard_cases':7,'outside_pool_actual':len(r['outside_pool']),'trade_approved':False},ensure_ascii=False))
```
