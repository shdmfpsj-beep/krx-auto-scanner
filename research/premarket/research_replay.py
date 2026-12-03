#!/usr/bin/env python3
"""Replay the isolated NEXTGEN research overlay. No change to selection or delivery."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import attention_context as attention
import attention_persistence as persistence
import direction_context as direction
import pivot_timing_audit as timing
import preview_package as preview
from scanner import CODE, digest_check, load_archives, valid_day

SCHEMA = 'NEXTGEN_RESEARCH_REPLAY_V1'
FLAG_OFF = dict(production_changed=False, delivery_enabled=False,
                order_enabled=False, selection_modified=False)
NATIVE = 'ARCHIVED_NEXTGEN'
OBSERVED = 'ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE'


def cutoff(panel, asof):
    frame, calendar, bars, provenance = panel
    if asof not in calendar:
        raise ValueError('ASOF_NOT_IN_VERIFIED_PRICE_CALENDAR')
    return (frame.loc[frame.day <= asof].copy(), calendar[:calendar.index(asof)+1],
            {k:v for k,v in bars.items() if k[0] <= asof}, provenance)


def native_status(path, asof):
    with ZipFile(path) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError('NATIVE_ARCHIVE_HAS_DUPLICATES')
        result = json.loads(z.read('execution_outcome.json'))
    state, count = result.get('operational_status'), result.get('selected_count')
    if (result.get('asof') != asof or result.get('program_status') != 'COMPLETED'
            or type(count) is not int or
            not ((state == 'CASH_NO_ELIGIBLE' and count == 0) or (state == 'TOP5_READY' and 1 <= count <= 5))):
        raise ValueError('NEEDS_MATCHING_COMPLETED_CASH_OR_TOP5_ARCHIVE')
    return state, count


def preserve_native(before, after, selected_count):
    first, last = attention.indexed(before), attention.indexed(after)
    if first.keys() != last.keys():
        raise ValueError('REPLAY_CHANGES_SYMBOLS')
    for code, row in first.items():
        if any(k not in last[code] or last[code][k] != v for k, v in row.items()):
            raise ValueError('REPLAY_CHANGES_ARCHIVED_FIELDS')
        if row['record_source'] not in (NATIVE, OBSERVED):
            raise ValueError('UNKNOWN_REPLAY_SOURCE')
        if row['record_source'] == OBSERVED and (
                row['archived_native_price_fields'] is not None or row['archived_native_decision'] is not None):
            raise ValueError('OBSERVATION_CANNOT_HAVE_NATIVE_PLAN_OR_VERDICT')
    top = sum((r['archived_native_decision'] or {}).get('top5') is True for r in last.values())
    if top != selected_count:
        raise ValueError('ARCHIVED_TOP5_COUNT_MISMATCH')
    return dict(Counter(r['record_source'] for r in last.values()))


def write_json(path, data):
    blob = (json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False,
                       indent=2) + '\n').encode()
    with path.open('xb') as f:
        f.write(blob)
    return hashlib.sha256(blob).hexdigest()


def run(*, enabled=False, asof=None, sources=(), native=None, native_sha=None,
        codes=(), font=None, out=None):
    if not enabled:
        return {'schema':SCHEMA, 'state':'DISABLED_NO_FILES_TOUCHED'} | FLAG_OFF
    if not isinstance(asof,str) or not valid_day(asof) or not sources or any(
            x is None for x in (native,native_sha,font,out)):
        raise ValueError('ENABLE_REQUIRES_ASOF_PINNED_ARCHIVES_FONT_OUTPUT')
    if not codes or len(codes) > 5 or len(set(codes)) != len(codes) or any(
            not CODE.fullmatch(c) for c in codes):
        raise ValueError('ONE_TO_FIVE_UNIQUE_ARCHIVED_CODES_REQUIRED')
    target = preview.output_target(out)
    digest_check(native,native_sha)
    state, count = native_status(native,asof)
    panel = load_archives(sources)
    df, calendar, bars, provenance = cutoff(panel,asof)
    del panel
    base = attention.from_price_panel(asof,df,calendar,provenance,native,native_sha)
    known = {r['code'] for r in base['rows'] if r['record_source'] == NATIVE}
    if not set(codes) <= known:
        raise ValueError('PREVIEW_REQUIRES_ARCHIVED_NEXTGEN_CODES')
    untouched = deepcopy(base['rows'])
    audit = timing.from_price_panel(calendar,bars,provenance,[(native,native_sha)])
    integrated = timing.augment_sidecar(base,audit)
    markets, metrics = direction.benchmark_window(df,calendar,asof)
    integrated = direction.enrich(integrated,provenance,markets,metrics)
    integrated = persistence.enrich(integrated,provenance,persistence.current_context(df,calendar,asof))
    counts = preserve_native(untouched,integrated['rows'],count)

    with TemporaryDirectory(prefix='.nextgen-replay-',dir=target.parent) as tmp:
        tmp = Path(tmp)
        sidecar = tmp/'integrated_sidecar.json'
        sidecar_sha = write_json(sidecar,integrated)
        staging = tmp/'research-preview-payload'
        packaged = preview.run(enabled=True,native=native,native_sha=native_sha,
                               sidecar=sidecar,sidecar_sha=sidecar_sha,codes=codes,font=font,out=staging)
        if (packaged['asof'] != asof or packaged['native_reported_photos_verified']['TOP5'] != count
                or packaged['state'] != 'RESEARCH_ONLY_VERIFIED'):
            raise ValueError('REPLAY_PREVIEW_BOUNDARY_MISMATCH')
        sidecar.replace(staging/sidecar.name)
        report = {'schema':SCHEMA,'state':'RESEARCH_ONLY_VERIFIED','asof':asof,
                  'native_status':state,'native_selected_count':count,'source_sha256':native_sha,
                  'price_inputs':provenance,'price_sessions_through_cutoff':len(calendar),
                  'price_cutoff':calendar[-1],'rows_by_source':counts,
                  'sidecar_sha256':sidecar_sha,'preview_files':packaged['files'],
                  'preview_manifest_sha256':hashlib.sha256((staging/'research_manifest.json').read_bytes()).hexdigest(),
                  'stages':['PINNED_KRX_PANEL','ASOF_CUTOFF','NATIVE_ATTENTION_JOIN','STRUCTURE_TIMING',
                            'RELATIVE_DIRECTION','ATTENTION_PERSISTENCE','NATIVE_FIELDS_PARITY',
                            'ISOLATED_PNG_BOUNDARY']} | FLAG_OFF
        write_json(staging/'replay_manifest.json',report)
        for path,sha in sources:
            digest_check(path,sha)
        digest_check(native,native_sha)
        preview.publish_package(staging,target)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--enable-replay',action='store_true')
    p.add_argument('--asof')
    p.add_argument('--archive',nargs=2,action='append',default=[])
    p.add_argument('--native',type=Path)
    p.add_argument('--native-sha')
    p.add_argument('--code',action='append',default=[])
    p.add_argument('--font',type=Path)
    p.add_argument('--out',type=Path)
    a = p.parse_args()
    print(json.dumps(run(enabled=a.enable_replay,asof=a.asof,
          sources=[(Path(f),h) for f,h in a.archive],native=a.native,native_sha=a.native_sha,
          codes=a.code,font=a.font,out=a.out),ensure_ascii=False))


if __name__ == '__main__':
    main()
