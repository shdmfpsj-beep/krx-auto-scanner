"""KRX API first, verified same-session raw archive second; never reuse signals."""
import collections
import hashlib
import io
import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ENDPOINTS = {'KOSPI': 'stk_bydd_trd', 'KOSDAQ': 'ksq_bydd_trd'}
FLOORS = {'KOSPI': 500, 'KOSDAQ': 800}
REPOSITORY = 'shdmfpsj-beep/krx-auto-scanner'
ARTIFACT = 'c3-top5-daily-classic-per-stock'
LIMIT = 100_000_000


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def expected_sessions(asof):
    import exchange_calendars as xc
    day = datetime.strptime(asof, '%Y%m%d').date()
    cal = xc.get_calendar('XKRX', start=str(day-timedelta(days=160)), end=str(day+timedelta(days=10)))
    days = [d.strftime('%Y%m%d') for d in cal.sessions_in_range(str(day-timedelta(days=105)), str(day))][-60:]
    if len(days) != 60 or days[-1] != asof:
        raise ValueError('SOURCE_EXPECTED_60_SESSIONS_INVALID')
    return days


def verified_zip(client, artifact):
    expected = artifact.get('digest', '')
    if artifact.get('expired') or not re.fullmatch(r'sha256:[0-9a-f]{64}', expected):
        raise ValueError('SOURCE_ARCHIVE_DIGEST_MISSING')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args): return None
    request = urllib.request.Request('https://api.github.com/repos/'+REPOSITORY+'/actions/artifacts/'+str(artifact['id'])+'/zip',
        headers={'Authorization': 'Bearer '+client.token, 'Accept': 'application/vnd.github+json'})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
            binary = response.read(LIMIT+1)
    except urllib.error.HTTPError as error:
        if error.code != 302: raise ValueError('SOURCE_ARCHIVE_HTTP') from None
        url = error.headers.get('Location', '')
        host = urllib.parse.urlparse(url).hostname or ''
        if not url.startswith('https://') or not host.endswith(('.blob.core.windows.net', '.actions.githubusercontent.com', '.githubusercontent.com', '.amazonaws.com')):
            raise ValueError('SOURCE_ARCHIVE_REDIRECT')
        with urllib.request.urlopen(url, timeout=45) as response: binary = response.read(LIMIT+1)
    if len(binary) > LIMIT or hashlib.sha256(binary).hexdigest() != expected[7:]:
        raise ValueError('SOURCE_ARCHIVE_SHA256_MISMATCH')
    return binary


def check_rows(rows, day, market):
    if not isinstance(rows, list) or len(rows) < FLOORS[market]:
        raise ValueError('SOURCE_MARKET_MISSING_'+day+'_'+market)
    seen = set(); excluded = collections.Counter()
    for row in rows:
        if not isinstance(row, dict): raise ValueError('SOURCE_ROW_NOT_OBJECT')
        if str(row.get('BAS_DD', '')).replace('-', '') != day:
            raise ValueError('SOURCE_ROW_DATE_MISMATCH_'+day+'_'+market)
        if row.get('MKT_NM') != market: raise ValueError('SOURCE_ROW_MARKET_MISMATCH')
        code = row.get('ISU_CD', '')
        if not isinstance(code, str) or not re.fullmatch('[A-Z0-9]{6}', code):
            raise ValueError('SOURCE_ROW_CODE_INVALID')
        if code in seen: raise ValueError('SOURCE_DUPLICATE_ROW_'+day+'_'+market)
        seen.add(code)
        if not isinstance(row.get('ISU_NM'), str) or not row['ISU_NM'].strip():
            raise ValueError('SOURCE_ROW_NAME_MISSING')
        try:
            o, h, l, c, vol, val = [float(str(row[k]).replace(',', '').strip()) for k in
                ('TDD_OPNPRC', 'TDD_HGPRC', 'TDD_LWPRC', 'TDD_CLSPRC', 'ACC_TRDVOL', 'ACC_TRDVAL')]
        except (KeyError, TypeError, ValueError): raise ValueError('SOURCE_REQUIRED_FIELD_MISSING') from None
        if not all(math.isfinite(v) and v >= 0 for v in (o,h,l,c,vol,val)):
            raise ValueError('SOURCE_NONFINITE_OR_NEGATIVE_VALUE')
        if vol == val == 0 and (o == h == l == 0 or (min(o,h,l,c)>0 and l<=min(o,c) and h>=max(o,c))):
            excluded['NO_TRADING_OR_SUSPENSION_UNCONFIRMED'] += 1
        elif min(o,h,l,c)<=0 or vol<=0 or val<=0 or l>min(o,c) or h<max(o,c):
            raise ValueError('SOURCE_INVALID_OHLCV_ORDER')
    return dict(rows=len(rows), excluded=dict(excluded))


def validate_payloads(payloads, days):
    result = []
    for day in days:
        coverage = {'date': day}
        for market, endpoint in ENDPOINTS.items():
            coverage[market] = check_rows(payloads.get((day, endpoint)), day, market)
        result.append(coverage)
    return dict(valid=True, session_count=60, first_session=days[0], last_session=days[-1],
        coverage=result, regular_session_price_certified=False, corporate_actions_certified=False,
        invalid_row_policy='Existing zero-turnover exclusions retained; never filled',
        price_discontinuity_policy='Existing >35pct series exclusion applied by production calculations')


def archive_payloads(binary, expected_sha256, asof):
    if hashlib.sha256(binary).hexdigest() != expected_sha256:
        raise ValueError('SOURCE_ARCHIVE_SHA256_MISMATCH')
    days = expected_sessions(asof); payloads = {}; files = {}
    with zipfile.ZipFile(io.BytesIO(binary)) as source:
        names = source.namelist()
        if len(names)!=len(set(names)) or any(Path(n).is_absolute() or '..' in Path(n).parts for n in names):
            raise ValueError('SOURCE_ARCHIVE_UNSAFE_PATH')
        if sum(i.file_size for i in source.infolist()) > 400_000_000:
            raise ValueError('SOURCE_ARCHIVE_EXPANDED_SIZE')
        # Legacy archives predate a manifest. Their receipt and per-response hashes
        # provide the same checks; neither candidate pools nor selected CSVs are read.
        receipt = json.loads(source.read('receipt.json'))
        if receipt.get('asof') != asof: raise ValueError('SOURCE_ARCHIVE_TARGET_MISMATCH')
        integrity = receipt.get('source_integrity', {})
        if (integrity.get('session_count') != 60 or integrity.get('first_session') != days[0]
            or integrity.get('last_session') != asof): raise ValueError('SOURCE_ARCHIVE_SESSIONS_MISMATCH')
        for day in days:
            for market, endpoint in ENDPOINTS.items():
                name = endpoint+'_'+day+'.json'; meta_name = endpoint+'_'+day+'.meta.json'
                try:
                    raw = source.read('krx_source/'+name)
                    meta_raw = source.read('krx_source/'+meta_name)
                    meta = json.loads(meta_raw)
                except KeyError: raise ValueError('SOURCE_ARCHIVE_RESPONSE_MISSING_'+day+'_'+market) from None
                expected_url='https://data-dbg.krx.co.kr/svc/apis/sto/'+endpoint+'?basDd='+day
                if (meta.get('file')!=name or meta.get('endpoint')!=endpoint or meta.get('asof')!=day
                    or meta.get('source_url')!=expected_url or meta.get('sha256')!=hashlib.sha256(raw).hexdigest()):
                    raise ValueError('SOURCE_ARCHIVE_RESPONSE_INTEGRITY')
                try:
                    observed=datetime.fromisoformat(meta['observed_at_utc'])
                    if observed.utcoffset() is None: raise ValueError()
                except (KeyError,TypeError,ValueError): raise ValueError('SOURCE_ARCHIVE_COLLECTION_TIME_MISSING') from None
                obj=json.loads(raw)
                rows=obj.get('OutBlock_1') if isinstance(obj,dict) else None
                if not isinstance(rows,list) or meta.get('rows')!=len(rows):
                    raise ValueError('SOURCE_ARCHIVE_RESPONSE_COUNT')
                payloads[(day,endpoint)]=rows;files[name]=raw;files[meta_name]=meta_raw
    verification=validate_payloads(payloads,days)
    return payloads,files,verification


def exclusive_bytes(path, binary):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    try:
        with path.open('xb') as stream: stream.write(binary)
    except FileExistsError:
        if path.read_bytes()!=binary: raise ValueError('SOURCE_ORIGINAL_OVERWRITE_FORBIDDEN') from None


class LiveKRX:
    def __init__(self, key, capture, diagnostics, opener=None, pause=None):
        self.key=key;self.capture=Path(capture);self.diagnostics=diagnostics
        self.opener=opener or urllib.request.urlopen;self.pause=pause or time.sleep

    def fetch(self, day, endpoint):
        if not self.key: raise ValueError('KRX_KEY_MISSING')
        url='https://data-dbg.krx.co.kr/svc/apis/sto/'+endpoint+'?basDd='+day
        request=urllib.request.Request(url,headers={'AUTH_KEY':self.key,'Accept':'application/json'})
        row=dict(date=day,endpoint=endpoint,attempts=[],status='REQUESTED')
        self.diagnostics['requests'].append(row)
        market=next(m for m,e in ENDPOINTS.items() if e==endpoint)
        delays=(10,30,60)
        for attempt in range(4):
            started=time.monotonic()
            record=dict(attempt=attempt+1)
            row['attempts'].append(record)
            try:
                with self.opener(request,timeout=45) as response:
                    raw=response.read(12*1024*1024+1)
                    row.update(http_status=response.status,content_type=response.headers.get('Content-Type','')[:80])
                if len(raw)>12*1024*1024: raise ValueError('KRX_RESPONSE_TOO_LARGE')
                row.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
                record.update(http_status=row['http_status'],bytes=len(raw),sha256=row['sha256'])
                name=endpoint+'_'+day+'.json'
                try:
                    obj=json.loads(raw);rows=obj.get('OutBlock_1') if isinstance(obj,dict) else None
                except (ValueError,TypeError):
                    rows=None
                if not isinstance(rows,list):
                    exclusive_bytes(self.capture/'rejected'/(name+'.attempt'+str(attempt+1)),raw)
                    row['status']='INVALID_RESPONSE'
                    raise ValueError('KRX_INVALID_RESPONSE')
                record['rows']=len(rows)
                row.update(rows=len(rows),reported_dates=sorted({str(r.get('BAS_DD','')) for r in rows if isinstance(r,dict)}))
                if len(rows)<FLOORS[market]:
                    exclusive_bytes(self.capture/'rejected'/(name+'.attempt'+str(attempt+1)),raw)
                    row['status']='EMPTY_OUTBLOCK' if not rows else 'PARTIAL_OUTBLOCK'
                    record['status']=row['status']
                    if attempt==3: raise ValueError('SOURCE_MARKET_MISSING_'+day+'_'+market)
                else:
                    check_rows(rows,day,market)
                    exclusive_bytes(self.capture/name,raw)
                    meta=dict(file=name,source_url=url,asof=day,endpoint=endpoint,rows=len(rows),sha256=row['sha256'],
                        observed_at_utc=datetime.now(timezone.utc).isoformat(),http_status=row['http_status'],content_type=row['content_type'])
                    exclusive_bytes(self.capture/(endpoint+'_'+day+'.meta.json'),json.dumps(meta).encode())
                    row['status']='RECEIVED'
                    record['status']='RECEIVED'
                    return rows
            except urllib.error.HTTPError as error:
                record.update(http_status=error.code)
                if error.code not in (408,429,500,502,503,504) or attempt==3:
                    row.update(status='HTTP_ERROR',http_status=error.code)
                    raise ValueError('KRX_HTTP_'+str(error.code)) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                record.update(exception_type=type(error).__name__)
                if attempt==3:
                    row['status']='TRANSPORT_ERROR'
                    raise ValueError('KRX_TRANSPORT_'+type(error).__name__) from None
            finally:
                record['elapsed_seconds']=round(time.monotonic()-started,3)
            self.pause(delays[attempt])



def same_session_archive(client, asof, diagnostics, download=verified_zip):
    listing=client.call('actions/workflows/c3_top5_daily_telegram.yml/runs?per_page=100')
    runs=listing.get('workflow_runs')
    if not isinstance(runs,list): raise ValueError('SOURCE_ARCHIVE_HISTORY_UNAVAILABLE')
    # A bounded search only accepts fully verified raw panels; incompleteness
    # cannot authorize a send (the independent admission guard checks all history).
    for run in runs:
        if (run.get('status')!='completed' or run.get('head_branch')!='main'
            or run.get('event') not in ('workflow_dispatch','schedule')): continue
        if str(run.get('created_at',''))[:10].replace('-','') < asof: continue
        listing=client.call('actions/runs/'+str(run['id'])+'/artifacts?per_page=100')
        artifacts=listing.get('artifacts',[])
        if listing.get('total_count',len(artifacts))!=len(artifacts): raise ValueError('SOURCE_ARCHIVE_LIST_INCOMPLETE')
        for item in artifacts:
            if item.get('name')!=ARTIFACT or item.get('expired'): continue
            record=dict(run_id=run['id'],artifact_id=item['id'],sha256=item.get('digest'),asof=asof)
            diagnostics['archives_checked'].append(record)
            try:
                binary=download(client,item)
                payloads,files,validation=archive_payloads(binary,item['digest'][7:],asof)
            except (OSError,ValueError,KeyError,zipfile.BadZipFile) as error:
                record.update(valid=False,reason=str(error) if isinstance(error,ValueError) and str(error).startswith('SOURCE_') else type(error).__name__)
                continue
            record.update(valid=True,session_count=60)
            return payloads,files,dict(source='VERIFIED_SAME_SESSION_ARCHIVE',original_run_id=run['id'],
                artifact_id=item['id'],sha256=item['digest'][7:],asof=asof,verification=validation)
    raise ValueError('SOURCE_NO_VERIFIED_SAME_SESSION_ARCHIVE')


def collect_source(asof, root, env=None, client=None, live=None):
    env=os.environ if env is None else env;root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    days=expected_sessions(asof)
    diagnostics=dict(asof=asof,requests=[],archives_checked=[],first_error=None)
    # Keep partial/failed live bytes separate from recovered originals.
    capture=root/'krx_live_attempt'
    provider=live or LiveKRX(env.get('KRX_AUTH_KEY',''),capture,diagnostics)
    try:
        payloads={}
        for day in reversed(days):
            for market,endpoint in ENDPOINTS.items():payloads[(day,endpoint)]=provider.fetch(day,endpoint)
            for market,endpoint in ENDPOINTS.items():check_rows(payloads[(day,endpoint)],day,market)
        validation=validate_payloads(payloads,days)
        provenance=dict(source='LIVE_KRX_API',asof=asof,verification=validation)
        files={p.name:p.read_bytes() for p in capture.glob('*.json')}
        if len(files)!=240:raise ValueError('SOURCE_LIVE_CAPTURE_INCOMPLETE')
    except (OSError,ValueError,KeyError) as error:
        diagnostics['first_error']=str(error) if isinstance(error,ValueError) else type(error).__name__
        try:
            if client is None:
                from c3_operating_recovery import GitHub
                if not env.get('GH_TOKEN'): raise ValueError('SOURCE_ARCHIVE_ACCESS_UNAVAILABLE')
                client=GitHub(env['GH_TOKEN'])
            payloads,files,provenance=same_session_archive(client,asof,diagnostics)
        except (OSError,ValueError,KeyError,zipfile.BadZipFile) as recovery:
            diagnostics.update(source='SOURCE_DATA_ERROR',recovery_error=str(recovery) if isinstance(recovery,ValueError) else type(recovery).__name__)
            write(root/'source_collection_diagnostics.json',diagnostics)
            raise ValueError('SOURCE_DATA_ERROR') from None
    for name,binary in files.items():exclusive_bytes(root/'krx_source'/name,binary)
    external_capture=env.get('C3_KRX_CAPTURE_DIR')
    if external_capture and Path(external_capture).resolve()!=(root/'krx_source').resolve():
        for name,binary in files.items():exclusive_bytes(Path(external_capture)/name,binary)
    manifest=dict(schema='C3_VERIFIED_RAW_SOURCE_V1',**provenance,session_dates=days,
        files=[dict(file=n,sha256=hashlib.sha256(b).hexdigest()) for n,b in sorted(files.items())])
    write(root/'krx_source_manifest.json',manifest)
    diagnostics.update(source=provenance['source'],verification=provenance['verification'])
    write(root/'source_collection_diagnostics.json',diagnostics)
    return payloads,provenance


def source_failure(root, receipt, run_id):
    """An explicit terminal result with evidence of no delivery attempts."""
    root=Path(root);asof=receipt.get('asof') or receipt.get('session_policy',{}).get('asof')
    state='SOURCE_DATA_ERROR' if receipt.get('stage')=='DATA_COLLECTION' else 'ERROR'
    receipt.update(asof=asof,status=state,decision='ERROR',source='SOURCE_DATA_ERROR' if state=='SOURCE_DATA_ERROR' else receipt.get('source'))
    write(root/'receipt.json',receipt)
    channels={}
    for family,name in [('top5','delivery_result'),('watch5','watch_delivery_result'),('review','review_delivery_result')]:
        result=dict(asof=asof,run_id=str(run_id),status='NOT_ATTEMPTED_SOURCE_ERROR',stage='SOURCE_PREFLIGHT',
            selected=[],selected_count=0,photos=[],telegram_photos_sent=0,reservation_path=None,sent_receipt_path=None)
        write(root/(name+'.json'),result);channels[family]=dict(result,message_ids=[],images=[])
    diagnostics=root/'source_collection_diagnostics.json'
    diagnostic=json.loads(diagnostics.read_text()) if diagnostics.is_file() else {}
    result=dict(asof=asof,run_id=str(run_id),operational_status=state,program_status='ERROR',
        source=receipt['source'],first_error=diagnostic.get('first_error') or receipt.get('error'),failure_stage=receipt.get('stage'),
        source_validated=False,downstream_started=False,selected_count=0,telegram_photos_sent=0,
        total_telegram_photos_sent=0,delivery_channels=channels,delivery_reconciliation_errors=[])
    write(root/'execution_outcome.json',result)
    return result
