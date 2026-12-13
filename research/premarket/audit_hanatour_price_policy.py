"""Run pinned NEXTGEN/ULTIMATE price functions on the two archived 12/11 decisions."""
import ast
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import sys
from zipfile import ZipFile

NEXTGEN_ZIP = 'fd4efab06b412088dc4010bc91674d2315cd48091104c121265e6fdb396b25be'
WORK_ZIP = 'ded59a5219e754e0c36abdbf7bb3d861cc6fdead55dcca4260e7e43b8687d6ee'
RAW_ZIP = '4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7'
PRICE_SET = '72d7a4abb84555e7d92db7a4edca86f3237d7e16f29933ebc7f3e689f5c63b15'
CODES = ('473980', '439260', '011210', '039130')


def functions(path, *names):
    parsed = ast.parse(path.read_text())
    def selected(node):
        return (isinstance(node, ast.FunctionDef) and node.name in names
                or isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id in names for t in node.targets))
    out = {'isfinite': isfinite}
    exec(compile(ast.Module([n for n in parsed.body if selected(n)], []), str(path), 'exec'), out)
    return out


def read_zip(path, expected, name):
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError('WRONG_ARCHIVE')
    with ZipFile(path) as z:
        return json.loads(z.read(name))


def indexed(rows):
    out = {r['code']: r for r in rows}
    if len(out) != len(rows):
        raise ValueError('DUPLICATE_ROW')
    return out


def raw_panel(raw_zip, legacy_manifest):
    if sha256(raw_zip.read_bytes()).hexdigest() != RAW_ZIP:
        raise ValueError('WRONG_RAW_ARCHIVE')
    with ZipFile(raw_zip) as z:
        assert json.loads(z.read('shared_panel.json')) == legacy_manifest
        files = {Path(k).stem: z.read(k) for k in z.namelist()
                 if k.startswith('krx_live_attempt/') and k.endswith('.json') and not k.endswith('.meta.json')}
        assert len(files) == 120
    hashes = {k: sha256(v).hexdigest() for k,v in files.items()}
    assert sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest() == PRICE_SET
    board={}
    for market,ep in (('KOSPI','stk'),('KOSDAQ','ksq')):
        for row in json.loads(files[ep+'_bydd_trd_20261211'])['OutBlock_1']:
            assert row['ISU_CD'] not in board and row['BAS_DD']=='20261211'
            board[row['ISU_CD']] = (market,int(row['TDD_CLSPRC']))
    return board


def audit(legacy_zip, work_zip, raw_zip, ng_file, ult_file):
    old_src = read_zip(legacy_zip, NEXTGEN_ZIP, 'analysis/pool.json')
    new_src = read_zip(work_zip, WORK_ZIP, '20261211/daily_decision.json')
    assert old_src['asof'] == new_src['asof'] == '20261211'
    manifest = read_zip(legacy_zip, NEXTGEN_ZIP, 'checkpoint/shared_panel.json')
    board = raw_panel(raw_zip, manifest)
    assert new_src['source_sha256'] == PRICE_SET
    assert new_src['telegram_sends'] == 0 and new_src['trade_approved'] is False
    old = indexed(old_src['candidates'])
    new = indexed(new_src['candidate_disposition'])
    ng = functions(ng_file, 'entry_class')['entry_class']
    scope = functions(ult_file, 'proximity', 'finite', 'MAX_GAP_PCT', 'MAX_GAP_ATR')
    near = scope['proximity']
    rows=[]
    for code in CODES:
        a,b=old[code],new[code]
        lo,hi,stop,close,r1,r2=(int(v) if v is not None else None for v in (a['entry_low'],a['entry_high'],a['stop_ref'],a['close'],a['r1_ref'],a['r2_ref']))
        assert board[code]==(a['market'],close)
        assert (lo,hi,stop,close,r1,r2)==(*b['band'],b['stop'],b['close'],b['r1'],b['r2'])
        assert b['origin']=='NEXTGEN' and b['route']=='EXISTING_NEXTGEN_STRUCTURE'
        atr=b['atr14']
        ng_status=ng(lo,hi,close,valid=a['geometry_validated'])
        ultimate=near(close,lo,hi,stop,r1,atr)
        assert (ng_status,ultimate)==(a['entry_status'],b['price_state'])
        week=b['entry_quality']['nearer_weekly_resistance']
        if week is not None:
            assert any(w['price']==week and w['known_on']<=new_src['asof']
                       for w in b['weekly_context']['confirmed_weekly_resistances'])
        rows.append(dict(code=code, geometry=[lo,hi,stop,close,r1,r2], atr14=atr,
                         legacy_pct=100*max(0,close-hi)/close,
                         ultimate_pct=100*max(0,close-hi)/hi,
                         gap_atr=max(0,close-hi)/atr, nextgen=ng_status, ultimate=ultimate,
                         final=b['bucket'], weekly_resistance=week, expiry=b['entry_valid_until']))
    row=rows[-1]
    assert (row['nextgen'],row['ultimate'],row['final'])==('WATCH','NEAR_ENTRY','REVIEW')
    lo,hi,stop,close,r1,_=row['geometry']
    assert near(hi,lo,hi,stop,r1,row['atr14'])=='ENTRY_READY'
    assert near(hi,lo,hi,stop,r1,row['atr14']/2)=='ENTRY_READY'
    assert near(close,lo,hi,stop,r1,row['atr14']/2)=='TOO_FAR_ABOVE_BAND'
    assert near(r1,lo,hi,stop,r1,row['atr14'])=='RESISTANCE_ALREADY_REACHED'
    return {'asof':new_src['asof'],'decision':new_src['decision'],'rows':rows}


if __name__=='__main__':
    print(json.dumps(audit(*(Path(p) for p in sys.argv[1:])),ensure_ascii=False,indent=2))
