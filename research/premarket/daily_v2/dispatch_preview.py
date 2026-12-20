"""Join dated DOTS evidence and prepare offline C3 photo previews. No transport."""
import base64,json,hashlib,sys,zipfile,re,html
from pathlib import Path
from collections import Counter
from build_v3_chart_observations import build,attach_to_brief
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'scripts'))
from c3_telegram_notify import validate_photos

def archived(name,digest):
    if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest: raise ValueError(name)
    return zipfile.ZipFile(name)

def run(frozen):
    out=Path('handoff')
    out.mkdir(exist_ok=True)
    if frozen:
        focus=archived('focus.zip','a02293e7ec87ba5de2a3e5191c99c66caee440b069d4f11f6fc71d04317bb421')
        photos=archived('v3.zip','9241c1903ac51869a6729279b0221faf392560ae3dc988444dd4f278592aafd5')
        d=json.loads(focus.read('decision.json'))
        root=Path(__file__).resolve().parent.parent
        obs=build(*(json.loads((root/f'dots_{k}_20261218.json').read_bytes()) for k in ('v3_phone','structure_diagnostics','official_sector')))
        d=attach_to_brief(d,obs)
        print(obs['chart_input_counts'])
        (out/'observations.json').write_text(json.dumps(obs,ensure_ascii=False))
    else:
        d=json.loads(Path('layers/decision.json').read_bytes())
    assert all(d[k] is False for k in ('trade_approved','delivery_authorized','orders_enabled'))
    rows={r['code']:r for r in d['rows']}
    cards={}
    for p in d['previews']:
        c=p['code']
        assert re.fullmatch('[0-9A-Z]{6}',c) and p['photo']==c+'.png' and p['send'] is False and c not in cards
        assert p['bucket']==rows[c]['bucket'] and p['bucket'] in ('TOP A','TOP B','WATCH')
        name='telegram_preview/'+p['photo']
        path=out/p['photo']
        path.write_bytes(photos.read(name) if frozen else (Path('v3')/name).read_bytes())
        cards[c]=dict(file=path.name,sha256=validate_photos([path])[0],method='sendPhoto',send=False)
    top=[r['code'] for r in rows.values() if r['bucket'] in ('TOP A','TOP B')]
    assert len(top)<=5 and set(top)<=cards.keys()
    summary=dict(asof=d['asof'],counts=d['counts'],sector=d['official_sector_state'],top=top,previews=cards,
                 delivery_authorized=False,orders_enabled=False,send_queue=[])
    (out/'preview.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    esc=html.escape
    page=['<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>V3 관찰 근거</title><style>body{margin:auto;padding:16px;max-width:600px;background:#f3f6fa;color:#123450;font:16px/1.6 system-ui}summary{cursor:pointer;font-weight:700}details,header{background:white;border-radius:14px;padding:14px;margin:10px 0}header{background:#103047;color:white}a{color:#006756}input{width:100%;padding:10px;font:inherit}</style>',
          f'<header>강현AI PRO　/　{d["asof"]}<h2>관찰 근거와 사진 미리보기</h2>TOP {len(top)} · 사진 {len(cards)}장 · 무발송<br>섹터 {esc(d["official_sector_state"])}<br>분석 시한 {esc(next(iter(rows.values()))["expiry"] if rows else "해당 없음")}</header>',
          '<p>전일 지지 회복과 참고 가격구간 회복은 별도 관찰입니다. 가격폭과 거래량 감소만으로 돌파를 확정하지 않습니다.</p><input type="search" placeholder="종목명 또는 코드" oninput="for(const e of document.querySelectorAll(\'details\'))e.hidden=!e.querySelector(\'summary\').textContent.split(\'\\n\')[0].toLowerCase().includes(this.value.trim().toLowerCase())">']
    for c,r in sorted(rows.items(),key=lambda item:(item[0] not in top,item[0] not in cards,item[0])):
        o=r.get('dots_chart_observation')
        flags=[]
        if r['recovery']:flags.append('전일 지지 회복')
        if o and 'SUPPORT_TEST_CLOSE_RECOVERY_OBSERVED' in o['chart_observations']:flags.append('참고 구간 회복')
        if r['compression']:flags.append('가격폭·거래량 감소')
        if r['diag']['structure']:flags.append('가격 구조 확인')
        desc=' · '.join(flags) or '상세 근거'
        link=f'<br><a href="{c}.png">사진 열기</a>' if c in cards else ''
        page.append(f'<details><summary>{esc(r["name"])} {c} · {esc(r["bucket"])}<br>{desc}</summary>'+ '<br>'.join(esc(t) for t in [r['reason'],r['prices'],r['condition'],r['targets'],r['score'],r['trend']])+link+'</details>')
    (out/'index.html').write_text('\n'.join(page))
    standalone='\n'.join(page)
    for c in cards:
        encoded=base64.b64encode((out/(c+'.png')).read_bytes()).decode()
        standalone=standalone.replace(f'<a href="{c}.png">사진 열기</a>',f'<img loading="lazy" width="100%" alt="{c}" src="data:image/png;base64,{encoded}">')
    (out/'V3_observations.html').write_text(standalone)
    print('C3_PHOTO_ONLY_PREVIEW',len(cards),'TOP',len(top),'QUEUE',0)
if __name__=='__main__':run('--frozen' in sys.argv)
