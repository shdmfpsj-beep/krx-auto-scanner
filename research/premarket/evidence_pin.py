"""Validate the downloaded native receipt and every pinned KRX source member."""
import hashlib
import json
import re
from zipfile import ZipFile


def verify_native_evidence(path, sha256, session):
    """Return scope without treating verified archive bits as session certification."""
    with path.open('rb') as file:
        if hashlib.file_digest(file, 'sha256').hexdigest() != sha256:
            raise ValueError('ARTIFACT_DIGEST_MISMATCH')
    with ZipFile(path) as zipfile:
        names = zipfile.namelist()
        if len(names) != len(set(names)):
            raise ValueError('DUPLICATE_ARCHIVE_MEMBER')
        data = json.loads(zipfile.read('krx_source_manifest.json'))
        receipt = json.loads(zipfile.read('execution_outcome.json'))
        verification = data['verification']
        days = data['session_dates']
        if (data.get('schema') != 'C3_VERIFIED_RAW_SOURCE_V1' or
                data.get('asof') != session or receipt.get('asof') != session or
                verification.get('valid') is not True or not days or days[-1] != session or
                sorted(set(days)) != days or len(days) != verification.get('session_count') or
                not all(isinstance(day, str) and re.fullmatch(r'[0-9]{8}', day) for day in days)):
            raise ValueError('PRICE_AND_NATIVE_DATE_EVIDENCE_MISMATCH')
        expected = {f'{market}_bydd_trd_{d}.json' for market in ('stk','ksq') for d in days}
        entries = data['files']
        allowed = expected | {p.removesuffix('.json') + '.meta.json' for p in expected}
        if (len(entries) != len(allowed) or {x['file'] for x in entries} != allowed or
            {name.removeprefix('krx_source/') for name in names
             if name.startswith('krx_source/') and name.endswith('.json')} != allowed):
            raise ValueError('INCOMPLETE_KRX_FILE_SET')
        for entry in entries:
            p = 'krx_source/' + entry['file']
            with zipfile.open(p) as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() != entry['sha256']:
                    raise ValueError('RAW_MEMBER_DIGEST_MISMATCH')
        return {'asof':session,'raw_member_count':len(expected),'session_count':len(days),
                'verified_manifest_members':len(allowed),
                'krx_source':data.get('source'),'native_status':receipt.get('operational_status'),
                'regular_session_certified':verification.get('regular_session_price_certified') is True,
                'corporate_actions_certified':verification.get('corporate_actions_certified') is True}
