#!/usr/bin/env python3
"""Default-off, all-or-nothing research chart package. No production integration."""
import argparse
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from mobile_preview import run as render, sha_bytes
from preview_delivery_gate import run as verify_boundary
from scanner import CODE, digest_check

SCHEMA='NEXTGEN_OFFLINE_PREVIEW_PACKAGE_V1'
PROTECTED={'all_candidate_report','watch5','review_unverified','financial_preview',
           'c3_top5','.github','delivery','telegram','production'}


def output_target(path):
    if path is None or not re.fullmatch(r'research-preview-[a-z0-9][a-z0-9-]{0,63}', path.name):
        raise ValueError('ISOLATED_RESEARCH_DIRECTORY_REQUIRED')
    parent=path.parent.resolve(strict=True)
    if any(k.lower() in PROTECTED for k in parent.parts):
        raise ValueError('OUTPUT_WITHIN_PRODUCTION_PATH')
    if not parent.is_dir():
        raise ValueError('PARENT_NOT_DIRECTORY')
    target=parent/path.name
    if target.exists() or target.is_symlink():
        raise FileExistsError('WILL_NOT_OVERWRITE_EXISTING_OUTPUT')
    return target


def publish_package(stage,target):
    # Reserve the exact output path without overwriting anyone else's directory.
    # Replace only that empty reservation with the complete validated package.
    target.mkdir()
    try:
        stage.replace(target)
    except BaseException:
        try:
            target.rmdir()
        except OSError:
            pass
        raise


def run(*,enabled=False,native=None,native_sha=None,sidecar=None,sidecar_sha=None,
        codes=(),font=None,out=None):
    if not enabled:
        return {'schema':SCHEMA,'state':'DISABLED_NO_FILES_TOUCHED',
                'production_changed':False,'delivery_enabled':False,'files':[]}
    if any(x is None for x in (native,native_sha,sidecar,sidecar_sha,font,out)):
        raise ValueError('PINNED_INPUTS_AND_ISOLATED_OUTPUT_REQUIRED')
    if not codes or len(set(codes))!=len(codes) or len(codes)>5 or any(not CODE.fullmatch(c) for c in codes):
        raise ValueError('ONE_TO_FIVE_UNIQUE_ARCHIVED_CODES_REQUIRED')
    target=output_target(out)
    archive=digest_check(native,native_sha)
    view=digest_check(sidecar,sidecar_sha)
    with TemporaryDirectory(prefix='.nextgen-preview-stage-',dir=target.parent) as scratch:
        stage=Path(scratch)/'complete'
        paths=[render(native,archive,sidecar,code,font,stage)[0] for code in codes]
        audit=verify_boundary(native,archive,paths)
        if audit['attempted_sends']!=0 or audit['research_previews_excluded_from_production']!=len(paths):
            raise ValueError('PREVIEW_BOUNDARY_NOT_VERIFIED')
        # Verify inputs again before releasing the output package.
        digest_check(native,archive)
        digest_check(sidecar,view)
        result={'schema':SCHEMA,'state':'RESEARCH_ONLY_VERIFIED','asof':audit['asof'],
                'native_sha256':archive,'research_input_sha256':view,
                'production_changed':False,'delivery_enabled':False,
                'native_reported_photos_verified':audit['verified_recorded_photos'],
                'files':[{'name':p.name,'sha256':sha_bytes(p.read_bytes())} for p in paths]}
        with (stage/'research_manifest.json').open('x',encoding='utf-8') as f:
            json.dump(result,f,ensure_ascii=False,sort_keys=True,indent=2)
            f.write('\n')
        publish_package(stage,target)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--enable-preview',action='store_true')
    p.add_argument('--native',type=Path)
    p.add_argument('--native-sha')
    p.add_argument('--sidecar',type=Path)
    p.add_argument('--sidecar-sha')
    p.add_argument('--code',action='append',default=[])
    p.add_argument('--font',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    report=run(enabled=a.enable_preview,native=a.native,native_sha=a.native_sha,sidecar=a.sidecar,
               sidecar_sha=a.sidecar_sha,codes=a.code,font=a.font,out=a.out)
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    main()
