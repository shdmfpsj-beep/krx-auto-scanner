#!/usr/bin/env python3
"""Offline separation test for archived production PNGs and research previews."""
import argparse
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageChops

from attention_context import indexed
from mobile_preview import META, PROD_META, PROD_SIZE, SCHEMA_PREVIEW, original_chart, sha_bytes
from scanner import digest_check

WRAPPERS=(
    ('watch5','watch','C3_WATCH5_MANIFEST_V1','c3_watch5',(1400,1810),'watch_delivery_result.json'),
    ('review_unverified','review','C3_REVIEW_MANIFEST_V1','c3_review',(1400,1870),'review_delivery_result.json'),
)


def safe_bytes(z,name):
    info=z.getinfo(name)
    if info.file_size>16_000_000:
        raise ValueError('CHART_SIZE_LIMIT')
    return z.read(info)


def production_image(png, size, expected_sha, asof, code, wrapper=None, expected_wrapper=None):
    if sha_bytes(png)!=expected_sha:
        raise ValueError('PRODUCTION_PNG_HASH_MISMATCH')
    with Image.open(io.BytesIO(png)) as im:
        if META in im.info:
            raise ValueError('RESEARCH_PNG_NOT_PRODUCTION')
        if im.format!='PNG' or im.size!=size:
            raise ValueError('PRODUCTION_PNG_FORMAT_OR_SIZE_MISMATCH')
        identity=json.loads(im.info.get(PROD_META,'{}'))
        if identity.get('code')!=code or identity.get('asof')!=asof:
            raise ValueError('PRODUCTION_PNG_IDENTITY_MISMATCH')
        if wrapper:
            audit=json.loads(im.info.get(wrapper,'{}'))
            if (audit!=expected_wrapper or audit.get('candidate')!=identity
                    or audit.get('trade_approved') is not False):
                raise ValueError('PRODUCTION_WRAPPER_GATE_MISMATCH')
            return audit['source_image_sha256']
    return None


def expected_wrapper_size(suffix,row):
    if suffix=='review':
        return (1400,1870)
    if suffix=='watch':
        return (1400,1990) if row.get('watch_observation') else (1400,1810)
    raise ValueError('UNKNOWN_PRODUCTION_WRAPPER')


def delivery_set(report, asof):
    if report.get('asof')!=asof:
        raise ValueError('DELIVERY_ASOF_MISMATCH')
    return indexed(report.get('photos', []))


def verify_research(z,path,asof,archive_sha):
    m=re.fullmatch(r'research_preview_(\d{8})_([A-Z0-9]{6})\.png',path.name)
    if not m or m[1]!=asof:
        raise ValueError('RESEARCH_PREVIEW_NAME_OR_ASOF_MISMATCH')
    code=m[2]
    with Image.open(path) as im:
        if im.format!='PNG' or im.size!=(PROD_SIZE[0],PROD_SIZE[1]+335) or set(im.info)!={META}:
            raise ValueError('RESEARCH_PREVIEW_WRONG_FORMAT_OR_METADATA')
        meta=json.loads(im.info[META])
        original,_,original_sha=original_chart(z,asof,code)
        expected={'schema':SCHEMA_PREVIEW,'asof':asof,'code':code,
                  'source_chart_sha256':original_sha,'source_archive_sha256':archive_sha,'delivery_enabled':False}
        if meta!=expected:
            raise ValueError('RESEARCH_PREVIEW_SOURCE_IDENTITY_MISMATCH')
        if ImageChops.difference(im.convert('RGB').crop((0,0,*PROD_SIZE)),original).getbbox():
            raise ValueError('RESEARCH_PREVIEW_CHANGED_SOURCE_PIXELS')
        payload=path.read_bytes()
        # Fail even with a matching hash, proving the research namespace cannot pass.
        try:
            production_image(payload,PROD_SIZE,sha_bytes(payload),asof,code)
        except ValueError as exc:
            if str(exc)!='RESEARCH_PNG_NOT_PRODUCTION':
                raise
        else:
            raise AssertionError('RESEARCH_PREVIEW_ACCEPTED_AS_PRODUCTION')
        return code


def run(path,sha,research_paths=()):
    archive_sha=digest_check(path,sha)
    with ZipFile(path) as z:
        if len(set(z.namelist()))!=len(z.namelist()):
            raise ValueError('DUPLICATE_PRODUCTION_ARCHIVE_MEMBER')
        all_manifest=json.loads(z.read('all_candidate_report/manifest.json'))
        asof=all_manifest['asof']
        if not re.fullmatch(r'\d{8}',asof) or all_manifest.get('schema')!='C3_ALL_CANDIDATES_V2':
            raise ValueError('INVALID_PRODUCTION_MANIFEST')
        candidates=indexed(all_manifest['candidates'])
        original_sha={}
        for code in candidates:
            _,_,original_sha[code]=original_chart(z,asof,code)
        deliveries=delivery_set(json.loads(z.read('delivery_result.json')),asof)
        if set(deliveries)!=set(all_manifest['selected_codes']):
            raise ValueError('TOP5_RECORDED_DELIVERY_DIFFERS_FROM_SELECTED')
        for code,receipt in deliveries.items():
            candidate=candidates[code]
            if (receipt['image']!=candidate['image'] or receipt['image_sha256']!=original_sha[code]
                    or candidate.get('top5') is not True or candidate.get('financial_verdict')!='PASS'):
                raise ValueError('TOP5_DELIVERY_IMAGE_OR_ADMISSION_MISMATCH')
            png=safe_bytes(z,'all_candidate_report/'+candidate['image'])
            production_image(png,PROD_SIZE,original_sha[code],asof,code)
        counts={'TOP5':len(deliveries)}
        for folder,suffix,schema,meta,_,result in WRAPPERS:
            man=json.loads(z.read(folder+'/manifest.json'))
            if man['schema']!=schema or man['asof']!=asof or man['trade_approved'] is not False:
                raise ValueError('SUPPLEMENTARY_MANIFEST_GATE_MISMATCH')
            selected=indexed(man['selected'])
            photos=delivery_set(json.loads(z.read(result)),asof)
            if set(photos)!=set(selected):
                raise ValueError('SUPPLEMENTARY_RECORDED_DELIVERY_MISMATCH')
            for code,row in selected.items():
                if row['image']!=f'{code}_{suffix}.png' or row['source_image_sha256']!=original_sha[code]:
                    raise ValueError('WRAPPER_SOURCE_DOES_NOT_IDENTIFY_ORIGINAL')
                if photos[code]['image']!=row['image'] or photos[code]['image_sha256']!=row['image_sha256']:
                    raise ValueError('WRAPPER_RECORDED_PHOTO_HASH_MISMATCH')
                p=safe_bytes(z,folder+'/'+row['image'])
                size=expected_wrapper_size(suffix,row)
                if production_image(p,size,row['image_sha256'],asof,code,meta,
                                    row[f'{suffix}_identity'])!=original_sha[code]:
                    raise ValueError('WRAPPER_EMBEDDED_SOURCE_HASH_MISMATCH')
            counts[suffix.upper()]=len(photos)
        matched=[verify_research(z,p,asof,archive_sha) for p in research_paths]
        if len(set(matched))!=len(matched):
            raise ValueError('DUPLICATE_RESEARCH_SYMBOL')
    if digest_check(path,archive_sha)!=archive_sha:
        raise ValueError('ORIGINAL_ARCHIVE_MODIFIED')
    return {'schema':'NEXTGEN_PREVIEW_DELIVERY_ISOLATION_AUDIT_V1','asof':asof,
            'archive_sha256':archive_sha,'verified_native_charts':len(candidates),
            'verified_recorded_photos':counts,'research_previews_excluded_from_production':len(matched),
            'attempted_sends':0,'production_changed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',type=Path,required=True)
    p.add_argument('--native-sha',required=True)
    p.add_argument('--research-preview',type=Path,action='append',default=[])
    a=p.parse_args()
    print(json.dumps(run(a.native,a.native_sha,a.research_preview),ensure_ascii=False))


if __name__=='__main__':
    main()
