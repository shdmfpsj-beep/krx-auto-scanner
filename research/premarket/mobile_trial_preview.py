"""Offline mobile preview of verified native and explicitly unapproved trial results."""
import argparse
import base64
import hashlib
import html
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from evidence_pin import verify_native_evidence
from scanner import digest_check, valid_day

_CODE = re.compile(r'^[0-9A-Z]{6}$')
_SAFE_PNG = re.compile(r'^[0-9A-Za-z_]+\.png$')
_ROOT = {'top5':'all_candidate_report','watch5':'watch5','review':'review'}
_NEEDED = ('trade_approved','delivery_enabled','live_selection_changed')


def _by_code(rows):
    result = {}
    for row in rows:
        code = row.get('code')
        if not isinstance(code,str) or not _CODE.fullmatch(code) or code in result:
            raise ValueError('INVALID_OR_DUPLICATE_CODE')
        result[code] = row
    return result


def _study_codes(trial, asof, count):
    comp = trial['comparison']
    if (trial.get('version') != 'ULTIMATE_RESEARCH_TRIAL_0_1'
            or any(trial.get(k) is not False for k in _NEEDED)
            or comp.get('status') != 'VERIFIED_ARCHIVED_COMPARISON'
            or comp.get('asof') != asof or comp.get('native_top5_count') != count
            or comp.get('additional_trade_approved_count') != 0):
        raise ValueError('TRIAL_NOT_A_MATCHED_READ_ONLY_COMPARISON')
    review = _by_code(trial['research_entry_plans'])
    watch = _by_code(trial['research_watch_only'])
    if (len(review) != comp['additional_technical_count'] or set(review)&set(watch)
            or any(r.get('trade_approved') is not False or
                   r.get('finance') != 'PENDING_INDEPENDENT_ISSUER_REVIEW' for r in review.values())
            or any(r.get('trade_approved') is not False or
                   r.get('state') != 'WATCH_ONLY_NO_ENTRY_NO_FINANCE' for r in watch.values())):
        raise ValueError('TRIAL_ROW_NOT_READ_ONLY')
    return watch, review


def _native_names(z, asof):
    rows = {}
    for part in ('stk','ksq'):
        key = f'krx_source/{part}_bydd_trd_{asof}.json'
        for row in json.loads(z.read(key))['OutBlock_1']:
            code = str(row['ISU_CD'])
            if row['BAS_DD'] != asof or code in rows:
                raise ValueError('AMBIGUOUS_MARKET_IDENTITY')
            rows[code] = row['ISU_NM']
    return rows


def render(z, trial, asof, *, chart_codes=(), chart_sink=None):
    """Use only images and identities reconciled to a pinned archive, not new charts."""
    out = json.loads(z.read('execution_outcome.json'))
    manifest = json.loads(z.read('all_candidate_report/manifest.json'))
    n = out['selected_count']
    if (out.get('asof') != asof or out.get('program_status') != 'COMPLETED'
            or out.get('operational_status') not in ('TOP5_READY','CASH_NO_ELIGIBLE')
            or type(n) is not int or not 0 <= n <= 5
            or (n == 0) != (out['operational_status'] == 'CASH_NO_ELIGIBLE')
            or manifest.get('schema') != 'C3_ALL_CANDIDATES_V2' or manifest.get('asof') != asof):
        raise ValueError('NATIVE_RESULT_NOT_MATCHED')
    candidates = _by_code(manifest['candidates'])
    channels = out['delivery_channels']
    groups = {k:_by_code(channels[k]['images']) for k in _ROOT}
    if (len(groups['top5']) != n or set(groups['top5']) != set(manifest['selected_codes'])
            or sum(map(len,groups.values())) != len(set().union(*groups.values()))):
        raise ValueError('NATIVE_CHANNEL_MEMBERSHIP_NOT_MATCHED')
    requested=set(chart_codes)
    if (bool(requested) != (chart_sink is not None) or len(requested) != len(chart_codes)
            or not requested.issubset(groups['top5'])):
        raise ValueError('STANDALONE_CHART_REQUIRES_ARCHIVED_TOP5')
    watch, review = _study_codes(trial,asof,n)
    native_codes = set().union(*groups.values())
    if native_codes & (set(watch)|set(review)):
        raise ValueError('TRIAL_DUPLICATES_NATIVE_CARD')
    names = _native_names(z,asof)
    esc = html.escape

    def native(k, code):
        c = candidates[code]
        if c['name'] != names[code]:
            raise ValueError('ARCHIVED_NAME_NOT_MATCHED')
        shown = esc(c['name'])
        image = ''
        if k == 'top5':
            rec = groups[k][code]
            f = rec['image']
            if (c.get('top5') is not True or c.get('financial_verdict') != 'PASS'
                    or c.get('geometry_validated') is not True or c.get('image') != f
                    or not _SAFE_PNG.fullmatch(f)):
                raise ValueError('TOP5_NOT_ARCHIVED_APPROVED')
            lo,hi,stop=(c[x] for x in ('entry_low','entry_high','stop_ref'))
            if not 0<stop<lo<=hi or 100*(hi-stop)>5*hi:
                raise ValueError('NATIVE_BAND_UNVERIFIED')
            p = f'{_ROOT[k]}/{f}'
            if z.getinfo(p).file_size > 4_000_000:
                raise ValueError('NATIVE_PNG_TOO_LARGE')
            data = z.read(p)
            if not data.startswith(b'\x89PNG\r\n\x1a\n') or hashlib.sha256(data).hexdigest() != rec['image_sha256']:
                raise ValueError('NATIVE_PNG_NOT_MATCHED')
            # Reuse the verified pixels without exporting archived PNG metadata.
            with Image.open(io.BytesIO(data)) as source:
                if source.size != (1400,1710) or source.format != 'PNG' or source.is_animated:
                    raise ValueError('NATIVE_PNG_DISPLAY_FORMAT_NOT_MATCHED')
                clean = Image.frombytes('RGBA', source.size, source.convert('RGBA').tobytes())
            pixels = io.BytesIO()
            clean.save(pixels, format='PNG', optimize=True)
            png = pixels.getvalue()
            if code in requested:
                chart_sink[code] = png
            enc = base64.b64encode(png).decode('ascii')
            image = f'<details><summary>기존 차트 1장 보기</summary><img alt="{shown} 보관 차트" src="data:image/png;base64,{enc}"></details>'
        return f'<li><strong>{shown} ({code})</strong><p>기존 NEXTGEN 기록</p>{image}</li>'

    def study(code,label):
        return f'<li><strong>{esc(names[code])} ({code})</strong><p>{label}</p></li>'

    top = ''.join(native('top5',k) for k in groups['top5']) or '<li>CASH: 기존 적격 TOP5 없음</li>'
    w = ''.join(native('watch5',k) for k in groups['watch5'])+''.join(study(k,'연구 관찰 · 진입가 없음') for k in watch)
    r = ''.join(native('review',k) for k in groups['review'])+''.join(study(k,'연구 기술 후보 · 독립 재무 미승인 · 정식 후보/체결 아님') for k in review)
    sections = ''.join(f'<section><h2>{tag}</h2><ul>{rows or "<li>없음</li>"}</ul></section>' for tag,rows in [('TOP5',top),('WATCH',w),('REVIEW',r)])
    day = f'{asof[:4]}-{asof[4:6]}-{asof[6:]}'
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:;"><title>ULTIMATE 연구 미리보기</title><style>body{{font:16px/1.5 system-ui,sans-serif;max-width:44rem;margin:auto;padding:1rem;background:#f7f8fb;color:#152138}}section{{background:#fff;border:1px solid #dbe0ea;border-radius:10px;padding:.55rem 1rem;margin:1rem 0}}li{{margin-bottom:.8rem}}p{{margin:.2rem 0}}img{{display:block;width:100%;height:auto}}</style><main><h1>ULTIMATE 연구 미리보기</h1><p>{day} 종가 기준 · 보관 자료 · 실전 발송 화면 아님</p><p>신규 승인 0건. 당일 봉 또는 구간 접촉은 실제 체결을 뜻하지 않습니다.</p>{sections}</main></html>"""


def chart_outputs(pairs, page):
    """Reject destination aliases, pre-existing files, and duplicate requests."""
    if len(pairs) > 5:
        raise ValueError('STANDALONE_CHART_LIMIT')
    result = {}
    paths = {page.resolve()}
    if pairs and (page.exists() or page.is_symlink() or not page.parent.is_dir()):
        raise ValueError('PREVIEW_OUTPUT_UNAVAILABLE')
    for code,dest in pairs:
        path = Path(dest)
        key = path.resolve()
        if (not _CODE.fullmatch(code) or code in result or key in paths
                or path.suffix.lower() != '.png' or path.exists() or path.is_symlink()
                or not path.parent.is_dir()):
            raise ValueError('STANDALONE_CHART_OUTPUT_INVALID_OR_ALREADY_PRESENT')
        result[code] = path
        paths.add(key)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--asof',required=True)
    p.add_argument('--native',nargs=2,required=True,metavar=('ZIP','SHA256'))
    p.add_argument('--trial',nargs=2,required=True,metavar=('JSON','SHA256'))
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--chart',action='append',default=[],nargs=2,metavar=('NATIVE_TOP5_CODE','PNG'),
                   help='also export this verified original chart without metadata (repeatable)')
    args = p.parse_args()
    if not valid_day(args.asof):
        p.error('invalid trade date')
    native,nsha = Path(args.native[0]),args.native[1]
    trial,tsha = Path(args.trial[0]),args.trial[1]
    verify_native_evidence(native,nsha,args.asof)
    digest_check(trial,tsha)
    try:
        destinations = chart_outputs(args.chart,args.out)
    except (ValueError,OSError,RuntimeError) as err:
        p.error(str(err))
    captured = {} if destinations else None
    with ZipFile(native) as z:
        page = render(z,json.loads(trial.read_text(encoding='utf-8')),args.asof,
                      chart_codes=tuple(destinations),chart_sink=captured)
    if destinations and set(captured) != set(destinations):
        raise ValueError('STANDALONE_CHARTS_NOT_CAPTURED')
    with args.out.open('x',encoding='utf-8') as sink:
        sink.write(page+'\n')
    for code,path in destinations.items():
        with path.open('xb') as sink:
            sink.write(captured[code])


if __name__ == '__main__':
    main()
