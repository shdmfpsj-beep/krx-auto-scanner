#!/usr/bin/env python3
"""Render a research-only explanation strip after the original archived chart pixels."""
import argparse
import hashlib
import io
import json
import math
import re
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

from attention_context import SCHEMA, indexed
from scanner import CODE, digest_check
from pivot_timing_audit import audit_band

SCHEMA_PREVIEW='NEXTGEN_RESEARCH_MOBILE_PREVIEW_V1'
PROD_META='c3_candidate'
META='research_nextgen_preview'
PROD_SIZE=(1400,1710)
PERSISTENCE_TEXT={
    'ONE_DAY_DOMINANT_SHOCK':'하루 집중',
    'FIRST_SUSTAINED_PICKUP_IN_4_WINDOWS':'최근 누적 확인',
    'SUSTAINED_PICKUP_OBSERVED_IN_PRIOR_WINDOWS':'이전부터 누적',
}
DIRECTION_TEXT={
    'ATTENTION_WITH_COUNTEREVIDENCE':'가격 강세와 불일치',
    'ATTENTION_WITHOUT_PRICE_CONFIRMATION':'가격 강세 미확인',
    'ATTENTION_AND_PRICE_STRENGTH_ALIGNED':'가격 상대강세 동반',
}


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def original_chart(z, asof, code):
    manifest=json.loads(z.read('all_candidate_report/manifest.json'))
    if manifest.get('schema')!='C3_ALL_CANDIDATES_V2' or asof!=manifest.get('asof'):
        raise ValueError('ORIGINAL_CHART_ASOF_OR_SCHEMA_MISMATCH')
    item=indexed(manifest['candidates'])[code]
    name=item['image']
    if not re.fullmatch(r'\d+_'+code+r'_all_candidate\.png',name):
        raise ValueError('UNSAFE_OR_MISMATCHED_CHART_NAME')
    meta=z.getinfo('all_candidate_report/'+name)
    if meta.file_size>16_000_000:
        raise ValueError('SOURCE_CHART_TOO_LARGE')
    data=z.read(meta)
    if sha_bytes(data)!=item['image_sha256']:
        raise ValueError('ORIGINAL_CHART_DIGEST_MISMATCH')
    im=Image.open(io.BytesIO(data))
    if im.format!='PNG' or im.size!=PROD_SIZE:
        raise ValueError('ORIGINAL_CHART_FORMAT_OR_SIZE_MISMATCH')
    info=json.loads(im.info.get(PROD_META,'{}'))
    if info.get('asof')!=asof or info.get('code')!=code:
        raise ValueError('ORIGINAL_CHART_IDENTITY_MISMATCH')
    for k in ('entry_low','entry_high','stop_ref','status','top5'):
        if info.get(k)!=item.get(k):
            raise ValueError('ORIGINAL_CHART_FIELDS_MISMATCH_'+k)
    return im.convert('RGB'), info, item['image_sha256']


def value_lines(asof, row, info):
    decision=row.get('archived_native_decision') or {}
    prices=row.get('archived_native_price_fields') or {}
    structure=row.get('archived_structure_timing') or {}
    observation=row.get('attention_context') or {}
    if (row['code']!=info.get('code') or asof!=info.get('asof') or
            row['close']!=info.get('asof_close')):
        raise ValueError('SIDECAR_CHART_IDENTITY_MISMATCH')
    if row.get('record_source')!='ARCHIVED_NEXTGEN':
        raise ValueError('UNVERIFIED_OBSERVATION_HAS_NO_PRODUCTION_CHART')
    if any(prices.get(k)!=info.get(k) for k in ('entry_low','entry_high','stop_ref')):
        raise ValueError('SIDECAR_NATIVE_PRICE_MISMATCH')
    if any(decision.get(k)!=info.get(k) for k in ('financial_verdict','status','top5')):
        raise ValueError('SIDECAR_NATIVE_GATE_MISMATCH')
    official=decision.get('financial_verdict')=='PASS' and decision.get('top5') is True
    if official and structure.get('risk_audit',{}).get('whole_native_band_within_cap') is True:
        low,high,stop=(prices[k] for k in ('entry_low','entry_high','stop_ref'))
        verified=audit_band(low,high,stop)
        if structure['risk_audit']!=verified or not verified['whole_native_band_within_cap']:
            raise ValueError('ARCHIVED_RISK_EVIDENCE_MISMATCH')
        pct=verified['risk_pct_at_original_upper']
        if prices.get('entry_status')=='NEAR_ENTRY':
            title='기존 TOP5 | 기준일 종가가 범위 위'
        else:
            title='기존 TOP5 | 원본 계획'
        price=f'관심 범위 {low:,}–{high:,}원  ·  종가 손절 {stop:,}원 ({pct:.2f}%)'
    elif decision.get('financial_verdict')=='REVIEW_REQUIRED':
        title='재무 확인 필요 | 참고 기록'
        price='정식 매수 계획 아님'
    else:
        title='관찰 기록 | 정식 매수 계획 아님'
        price='검증된 정식 매수 구간을 이 설명에 표시하지 않음'
    if observation.get('data')=='OBSERVED':
        share=observation['market_share_5d_vs_prior20_multiple']
        move=observation['turnover_rank_move_5d_pp']
        if not math.isfinite(share) or not math.isfinite(move):
            raise ValueError('ATTENTION_NOT_FINITE')
        direction=row.get('direction_context') or {}
        qualifier=(DIRECTION_TEXT.get(direction.get('label')) if
                   direction.get('scope')=='DESCRIPTIVE_NOT_SCORE_OR_ADMISSION' else None)
        shape=row.get('attention_persistence_context') or {}
        duration=(PERSISTENCE_TEXT.get(shape.get('label')) if
                  shape.get('scope')=='DESCRIPTIVE_NOT_SCORE_OR_ADMISSION' else None)
        explanation=' · '.join(x for x in (qualifier,duration) if x) or f'순위 백분위 {move:+.1f}점'
        context=f'거래대금 시장 비중 {share:.2f}배  ·  {explanation}'
    else:
        context='거래대금 변화: 확인 가능한 연속 자료 부족'
    known=structure.get('price_structure_first_known')
    structure_line=f'지지 구조 확인 {known[4:6]}/{known[6:8]}' if known else '검증된 지지·진입 구조 없음'
    return (title, price, context, structure_line+'  ·  거래대금은 순매수 수급이 아님')


def composite(src, lines, footer, font_path):
    canvas=Image.new('RGB',(src.width,src.height+335),'#F3F7FB')
    canvas.paste(src,(0,0))
    y=src.height
    d=ImageDraw.Draw(canvas)
    d.rectangle((0,y,src.width,y+7),fill='#006776')
    size=(44,36,36,33,28)
    content=tuple(lines)+(footer,)
    for i,(line,sz) in enumerate(zip(content,size)):
        f=ImageFont.truetype(str(font_path),sz,index=1 if str(font_path).lower().endswith('.ttc') else 0)
        if d.textlength(line,font=f)>src.width-96:
            raise ValueError('TEXT_WOULD_CLIP')
        d.text((48,y+22+57*i),line,font=f,fill='#006776' if i==0 else '#192B3E')
    return canvas


def run(native, native_sha, sidecar, code, font, out):
    data=json.loads(sidecar.read_text())
    asof=data['asof']
    if (data.get('schema')!=SCHEMA or data.get('structure_audit_schema')!='NEXTGEN_PIVOT_TIMING_AUDIT_V1'
            or any(data.get(k) is not False for k in ('delivery_enabled','order_enabled','selection_modified'))):
        raise ValueError('NEEDS_UNSENT_INTEGRATED_RESEARCH_SIDECAR')
    digest=digest_check(native,native_sha)
    if digest!=data['native_sha256'] or not CODE.fullmatch(code):
        raise ValueError('SIDECAR_ARCHIVE_DIGEST_OR_CODE_MISMATCH')
    row=indexed(data['rows'])[code]
    with ZipFile(native) as z:
        if len(set(z.namelist()))!=len(z.namelist()):
            raise ValueError('DUPLICATE_NATIVE_ARCHIVE_MEMBER')
        chart, info, source_sha=original_chart(z,asof,code)
    lines=value_lines(asof,row,info)
    canvas=composite(chart,lines,f'{asof[:4]}.{asof[4:6]}.{asof[6:]} 종가 기준  |  과거 자료 · 연구 시안 · 발송용 아님',font)
    out.mkdir(parents=True,exist_ok=True)
    target=out/f'research_preview_{asof}_{code}.png'
    metadata={'schema':SCHEMA_PREVIEW,'asof':asof,'code':code,'source_chart_sha256':source_sha,
              'source_archive_sha256':digest,'delivery_enabled':False}
    info_map=PngImagePlugin.PngInfo()
    info_map.add_text(META,json.dumps(metadata,sort_keys=True))
    with target.open('xb') as f:
        canvas.save(f,format='PNG',pnginfo=info_map)
    return target,metadata


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',type=Path,required=True)
    p.add_argument('--native-sha',required=True)
    p.add_argument('--sidecar',type=Path,required=True)
    p.add_argument('--code',required=True)
    p.add_argument('--font',type=Path,required=True)
    p.add_argument('--out-dir',type=Path,required=True)
    a=p.parse_args()
    f,receipt=run(a.native,a.native_sha,a.sidecar,a.code,a.font,a.out_dir)
    print(json.dumps(receipt|{'path':str(f),'png_sha256':sha_bytes(f.read_bytes())}))


if __name__=='__main__':
    main()
