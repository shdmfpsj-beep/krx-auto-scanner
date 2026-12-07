"""Offline mobile preview of verified native and explicitly unapproved trial results."""
import argparse
import base64
import hashlib
import html
import io
import json
import re
from math import isfinite
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from evidence_pin import verify_native_evidence
from scanner import digest_check, valid_day
from pivot_timing_audit import audit_band, safe_integer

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


def price_text(value):
    if type(value) not in (int,float) or not isfinite(value) or value <= 0:
        return '미확인'
    return f'{value:,.0f}원'


def metrics_html(fields):
    return '<dl>'+''.join(f'<dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd>'
                          for k,v in fields)+'</dl>'


def signed_stat(v, unit):
    if type(v) not in (int,float) or not isfinite(v):
        return '미확인'
    return f'{v:+.3f}{unit}' if unit=='%p' else f'{v:.3f}{unit}'


def research_details(row):
    geometry=audit_band(row['entry_low'],row['entry_high'],row['structural_stop_close_rule'])
    lo,hi,stop=(geometry[k] for k in ('entry_low','entry_high','fixed_stop'))
    r1=safe_integer(row['first_resistance'])
    r2=row.get('second_resistance')
    if (not geometry['whole_native_band_within_cap'] or r1<=hi
            or (r2 is not None and safe_integer(r2)<=r1)
            or row.get('outside_band')!='PASS'):
        raise ValueError('INVALID_PREVIEW_RESEARCH_GEOMETRY')
    route=str(row.get('independent_signal') or '')
    names={'COMPRESSED_REPAIR_WITH_RELATIVE_TURNOVER':'가격 압축 해소·거래대금 증가·상대강도 회복'}
    return metrics_html([
        ('선정 근거',names.get(route,route or '미확인')),
        ('당시 매수범위',f'{lo:,}~{hi:,}원'),
        ('구조 지지 하단 / 종가 손절',price_text(stop)),
        ('구간 상단 기준 계획 손절 위험',f"{geometry['risk_pct_at_original_upper']:.2f}%"),
        ('저항 R1 / R2',f'{price_text(r1)} / {price_text(r2)}'),
        ('R1까지 가격 여력',f'{100*(r1-hi)/hi:.2f}% (예상 수익률 아님)'),
        ('시장 대비 5일 상대강도',signed_stat(row.get('observed_market_relative_5d_pp'),'%p')),
        ('시장 내 거래대금 점유율 변화',signed_stat(row.get('observed_turnover_share_multiple'),'배')),
        ('유효기간','기준일 다음 정규장 15:30까지 · 미도달 PASS'),
    ])


def chart_markup(png,label):
    enc=base64.b64encode(png).decode('ascii')
    name=html.escape(label)
    return f'<details><summary>{name} 보기</summary><img alt="{name}" src="data:image/png;base64,{enc}"></details>'


def render(z, trial, asof, *, chart_codes=(), chart_sink=None, research_chart=None, research_sink=None):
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
            image = chart_markup(png, '기존 NEXTGEN 보관 차트')
        extra=''
        if k=='top5':
            extra=metrics_html([
                ('당시 매수범위',f'{lo:,}~{hi:,}원'),
                ('구조 지지 / 종가 손절',f"{price_text(c.get('support'))} / {price_text(stop)}"),
                ('구간 상단 기준 계획 손절 위험',f'{100*(hi-stop)/hi:.2f}%'),
                ('저항 R1 / R2',f"{price_text(c.get('r1_ref'))} / {price_text(c.get('r2_ref'))}"),
                ('기존 선정 근거',str(c.get('hypothesis') or '미확인')),
                ('유효기간',str(c.get('entry_valid_until') or '미확인')),
            ])
        note={'top5':'기존 NEXTGEN 선정 당시 기록 · 현재 매수 신호 아님',
              'watch5':'기존 NEXTGEN · 관찰, 신규 진입가 없음',
              'review':'기존 NEXTGEN · 독립 재무 검토 필요'}[k]
        return f'<li><strong>{shown} ({code})</strong><p>{note}</p>{extra}{image}</li>'

    def study(code,label,details=''):
        return f'<li><strong>{esc(names[code])} ({code})</strong><p>{label}</p>{details}</li>'

    def research_card(code,row):
        extra=''
        if 'entry_low' in row or research_chart is not None:
            extra=research_details(row)
        if research_chart is not None:
            png=research_chart(z,asof,code,names[code],row)
            if research_sink is not None:
                research_sink[code]=png
            extra+=chart_markup(png,'ULTIMATE 연구 차트 · 매수 미승인')
        return study(code,'ULTIMATE 기술 후보 · 독립 재무 미승인 · 실전 매수 및 체결 아님',extra)

    top = ''.join(native('top5',k) for k in groups['top5']) or '<li>CASH: 기존 적격 TOP5 없음</li>'
    w = ''.join(native('watch5',k) for k in groups['watch5'])+''.join(study(k,'ULTIMATE 관찰 · 진입가 없음') for k in watch)
    r = ''.join(native('review',k) for k in groups['review'])+''.join(research_card(k,row) for k,row in review.items())
    sections = ''.join(f'<section><h2>{tag}</h2><ul>{rows or "<li>없음</li>"}</ul></section>' for tag,rows in [('TOP5',top),('WATCH',w),('REVIEW',r)])
    day = f'{asof[:4]}-{asof[4:6]}-{asof[6:]}'
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:;"><title>ULTIMATE 연구 미리보기</title><style>body{{font:16px/1.5 system-ui,sans-serif;max-width:44rem;margin:auto;padding:1rem;background:#f7f8fb;color:#152138}}section{{background:#fff;border:1px solid #dbe0ea;border-radius:10px;padding:.55rem 1rem;margin:1rem 0}}li{{margin-bottom:.8rem}}p{{margin:.2rem 0}}dl{{display:grid;grid-template-columns:minmax(7.5rem,1fr) 1.25fr;gap:.18rem .55rem;font-size:.88rem;margin:.5rem 0}}dt{{color:#435166}}dd{{margin:0;overflow-wrap:anywhere}}img{{display:block;width:100%;height:auto}}</style><main><h1>ULTIMATE 연구 미리보기</h1><p>{day} 종가 기준 · 보관 자료 · 실전 발송 화면 아님</p><p>NEXTGEN 기존 TOP5 {n}건 · ULTIMATE 추가 기술 후보 {len(review)}건 · 추가 매수 승인 0건</p><p>더 최근 거래일 결과를 뜻하지 않습니다. 구간 접촉과 실제 체결은 다릅니다.</p>{sections}</main></html>"""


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
    p.add_argument('--include-research-charts',action='store_true')
    p.add_argument('--research-chart',action='append',default=[],nargs=2,
                   metavar=('UNAPPROVED_RESEARCH_CODE','PNG'))
    args = p.parse_args()
    if not valid_day(args.asof):
        p.error('invalid trade date')
    native,nsha = Path(args.native[0]),args.native[1]
    trial,tsha = Path(args.trial[0]),args.trial[1]
    verify_native_evidence(native,nsha,args.asof)
    digest_check(trial,tsha)
    try:
        paths = chart_outputs(args.chart+args.research_chart,args.out)
        destinations = {code:paths[code] for code,_ in args.chart}
        research_destinations = {code:paths[code] for code,_ in args.research_chart}
    except (ValueError,OSError,RuntimeError) as err:
        p.error(str(err))
    study_chart=None
    if args.include_research_charts or research_destinations:
        from research_trial_chart import chart_png
        study_chart=chart_png
    captured = {} if destinations else None
    study_captured={} if research_destinations else None
    with ZipFile(native) as z:
        page = render(z,json.loads(trial.read_text(encoding='utf-8')),args.asof,
                      chart_codes=tuple(destinations),chart_sink=captured,research_chart=study_chart,research_sink=study_captured)
    if destinations and set(captured) != set(destinations):
        raise ValueError('STANDALONE_CHARTS_NOT_CAPTURED')
    if research_destinations and not research_destinations.keys()<=study_captured.keys():
        raise ValueError('STANDALONE_RESEARCH_CHART_REQUIRES_REVIEW')
    with args.out.open('x',encoding='utf-8') as sink:
        sink.write(page+'\n')
    for code,path in destinations.items():
        with path.open('xb') as sink:
            sink.write(captured[code])
    for code,path in research_destinations.items():
        with path.open('xb') as sink:
            sink.write(study_captured[code])


if __name__ == '__main__':
    main()
