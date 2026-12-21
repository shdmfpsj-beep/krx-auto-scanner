"""Build a same-date, no-send SWING evidence request from authorized exports.

No KRX login, new data fetch, issuer research, public upload or credential
change happens here. Price/industry evidence must originate in the authorized
producer; hashes and full market coverage are independently checked.
"""
import csv
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime, timedelta
from swing_private_handoff import (KST, MARKETS, date, sha, require, safe_zip,
    read_market, packed, json_bytes, checked_write)

SESSION_URL='https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020101'
FIELDS={'시가':'TDD_OPNPRC','고가':'TDD_HGPRC','저가':'TDD_LWPRC',
        '종가':'TDD_CLSPRC','거래량':'ACC_TRDVOL','거래대금':'ACC_TRDVAL'}


def csv_rows(payload):
    for enc in ('utf-8-sig','cp949'):
        try:
            text=payload.decode(enc)
            break
        except UnicodeDecodeError:
            pass
    else:
        raise ValueError('CSV_ENCODING')
    out={}
    for row in csv.DictReader(io.StringIO(text)):
        c=row['종목코드'].strip()
        require(re.fullmatch('[0-9A-Z]{6}',c) and c not in out,'CSV_CODE_DUPLICATE')
        out[c]=row
    require(bool(out),'CSV_EMPTY')
    return out


def number(x):
    x=str(x).replace(',','').strip()
    require(re.fullmatch(r'[+-]?\d+',x) is not None,'CSV_NOT_INTEGER')
    return int(x)


def current_raw(source, source_sha, day):
    with safe_zip(source) as z:
        m=json.loads(z.read('krx_source_manifest.json'))
    days=m['session_dates']
    require(days[-1]==day,'SOURCE_DATE')
    if 'files' in m:
        files=read_market(source,source_sha,days,source_only=True)
    else:
        # The already archived historical raw producer uses per-response meta
        # rather than the later manifest files list.
        from c3_source_archive import check_rows
        require(sha(source)==source_sha and m['schema']=='C3_RESEARCH_RESUMED_RAW_SOURCE_V1'
                and m['verification']['valid'] is True and len(days)==60
                and days==sorted(set(days)), 'LEGACY_RAW_SCOPE')
        files={}
        with safe_zip(source) as z:
            receipt=json.loads(z.read('receipt.json'))
            require(receipt['asof']==day and receipt['status']=='COMPLETE'
                    and receipt['trade_approved'] is False and receipt['delivery_authorized'] is False,
                    'LEGACY_RAW_RECEIPT')
            for d in days:
                for market,e in MARKETS.items():
                    n=f'{e}_{d}.json';prefix='krx_live_attempt/'+n[:-5]
                    binary=z.read(prefix+'.json');meta=json.loads(z.read(prefix+'.meta.json'))
                    rows=json.loads(binary)['OutBlock_1']
                    require((meta['sha256'],meta['asof'],meta['endpoint'],meta['rows'],meta['http_status'])==
                            (sha(binary),d,e,len(rows),200),'LEGACY_RAW_MEMBER')
                    check_rows(rows,d,market);files[n]=binary
    raw={}
    for market, endpoint in MARKETS.items():
        rows=json.loads(files[f'{endpoint}_{day}.json'])['OutBlock_1']
        raw[market]={r['ISU_CD']:r for r in rows}
    return days,raw


def validate_session(csv_data, receipt_data, raw, day):
    r=json.loads(receipt_data)
    require(r['url']==SESSION_URL and str(r['active_screen'])=='12001'
            and r['screenId']=='MDCSTAT015' and r['trdDd']==day
            and r['mktId']=='ALL' and str(r['share'])=='1' and str(r['money'])=='1'
            and r['sha256']==sha(csv_data),'REGULAR_RECEIPT_SCOPE')
    captured=datetime.fromisoformat(r['observed_at'])
    require(captured.tzinfo is not None and captured.astimezone(KST).date()>date(day).date(),
            'REGULAR_HISTORIC_DATE')
    table=csv_rows(csv_data)
    require(all(r['시장구분'] in ('KOSPI','KOSDAQ','KOSDAQ GLOBAL','KONEX') for r in table.values()),'REGULAR_UNKNOWN_MARKET')
    table={c:r for c,r in table.items() if r['시장구분']!='KONEX'}
    require(set(table)==set().union(*(set(x) for x in raw.values())),'REGULAR_FULL_COVERAGE')
    for market,rows in raw.items():
        for c,row in rows.items():
            ref=table[c]
            require(ref['시장구분']==market or (market=='KOSDAQ' and ref['시장구분']=='KOSDAQ GLOBAL'),'REGULAR_MARKET')
            require(all(number(ref[k])==number(row[v]) for k,v in FIELDS.items()),
                    'REGULAR_OHLCV_VALUE_MISMATCH')
    return len(table),r


def session_pack(source_sha,day,csv_data,receipt_data,raw):
    count,r=validate_session(csv_data,receipt_data,raw,day)
    rec=sha(receipt_data)
    manifest=dict(asof=day,price_set=source_sha,session=dict(asof=day,
        url=r['url'],complete=True,market_scope=sorted(raw),observed_at=r['observed_at'],
        format='MDCSTAT015_CSV',sha256=sha(csv_data),download_receipt_sha256=rec,
        compared_rows=count))
    return packed({'session.csv':csv_data,'manifest.json':json_bytes(manifest),rec:receipt_data})


def validate_sector(delta,raw,day):
    with safe_zip(delta) as z:
        audit=json.loads(z.read('audit.json'))
        require(len(audit)==2 and {a['market'] for a in audit}==set(raw),'SECTOR_TWO_MARKETS')
        require(set(z.namelist())=={'audit.json',*(f'sector_history/{day}/{m}.csv' for m in raw)},'SECTOR_MEMBERS')
        count=0
        for a in audit:
            market=a['market']
            body=z.read(f'sector_history/{day}/{market}.csv')
            require(a['day']==day and a['matched'] is True and a['sha256']==sha(body),'SECTOR_AUDIT_SCOPE')
            if 'download_receipt' in a:
                require(sha(json_bytes(a['download_receipt']))==a['receipt_sha256'],'SECTOR_RECEIPT_HASH')
            table=csv_rows(body);rows=raw[market]
            require(set(table)==set(rows) and a['count']==len(table),'SECTOR_FULL_COVERAGE')
            for c,row in rows.items():
                ref=table[c]
                require((ref['시장구분']==market or (market=='KOSDAQ' and ref['시장구분']=='KOSDAQ GLOBAL')) and bool(ref['업종명'].strip())
                        and number(ref['종가'])==number(row['TDD_CLSPRC']),'SECTOR_ROW_MISMATCH')
            count+=len(table)
    return count


def sector_pack(day,raw,exports,receipts,now):
    """Pack the authorized KRX 12025 two-market exports and verify exact rows."""
    from urllib.parse import urlsplit
    require(set(exports)==set(receipts)==set(raw),'SECTOR_TWO_MARKETS')
    entries={};audit=[]
    for market,body in exports.items():
        r=receipts[market]
        captured=datetime.fromisoformat(r['observed_at'])
        url=urlsplit(r['url'])
        require(str(r['active_screen'])=='12025' and r['trdDd']==day
                and r['market']==market and r['sha256']==sha(body)
                and url.scheme=='https' and url.hostname=='data.krx.co.kr'
                and captured.tzinfo is not None and date(day)<=captured<=now,
                'SECTOR_EXPORT_SCOPE')
        entries[f'sector_history/{day}/{market}.csv']=body
        audit.append(dict(day=day,market=market,sha256=sha(body),
                          count=len(csv_rows(body)),captured_at=r['observed_at'],matched=True,
                          receipt_sha256=sha(json_bytes(r)),download_receipt=r))
    entries['audit.json']=json_bytes(audit)
    out=packed(entries)
    validate_sector(out,raw,day)
    return out


def history_from_checkout(repo, commit, days, day, now):
    """Read the complete tree of the pinned authorized main checkout, never write it."""
    from c3_balanced_validation import recent_signals
    require(re.fullmatch('[a-f0-9]{40}',commit),'HISTORY_COMMIT_PIN')
    def git(*args):
        return subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True).stdout
    require(git('rev-parse','HEAD').decode().strip()==commit,'HISTORY_HEAD_PIN')
    stamp=git('show','-s','--format=%cI',commit).decode().strip()
    t=datetime.fromisoformat(stamp)
    # Commit age alone is not staleness: pin must be the main ref resolved
    # by the authorized same-run checkout, even if main has not changed.
    require(t<=now,'HISTORY_FUTURE')
    receipt_prefix='receipts/c3_top5_daily/'
    ledger_name='reports/c3_paper/paper_ledger.json'
    paths=git('ls-tree','-r','--name-only',commit,'--',receipt_prefix,ledger_name).decode().splitlines()
    require(ledger_name in paths and any(x.startswith(receipt_prefix) for x in paths)
            and len(paths)==len(set(paths)) and all(
        x==ledger_name or x.startswith(receipt_prefix) for x in paths),'HISTORY_INVENTORY')
    entries={p:git('show',commit+':'+p) for p in sorted(paths)
             if p==ledger_name or p.endswith('.json')}
    return history_from_inventory(entries,commit,stamp,days,day,now,recent_signals)


def history_from_inventory(entries,commit,stamp,days,day,now,reader):
    """The inventory must come from the complete pinned tree, not an arbitrary subset."""
    prior=days[-21:-1]
    require(len(prior)==20 and days[-1]==day,'HISTORY_SESSIONS')
    prefix='receipts/c3_top5_daily/'
    ledger='reports/c3_paper/paper_ledger.json'
    require(ledger in entries and isinstance(json.loads(entries[ledger]).get('positions'),dict),'HISTORY_LEDGER')
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp); receipts=root/'receipts';receipts.mkdir()
        reservations=[]
        for p,body in entries.items():
            if p==ledger:
                (root/'ledger.json').write_bytes(body);continue
            require(p.startswith(prefix) and re.fullmatch(r'[A-Za-z0-9_.-]+\.json',p[len(prefix):]),
                    'HISTORY_PATH')
            v=json.loads(body)
            require(isinstance(v.get('asof'),str) and re.fullmatch(r'\d{8}',v['asof']),'HISTORY_RECEIPT_DATE')
            if v['asof'] in prior:
                require(isinstance(v.get('selected_codes'),list)
                        and all(re.fullmatch('[0-9A-Z]{6}',c) for c in v['selected_codes']),'HISTORY_RECEIPT')
            (receipts/Path(p).name).write_bytes(body)
            if v['asof'] in prior:reservations.append(v['asof'])
        blocked=sorted(reader(day,days,receipts,root/'ledger.json'))
    require(all(re.fullmatch('[0-9A-Z]{6}',c) for c in blocked),'HISTORY_BLOCKED_CODE')
    inventory=[dict(path=p,sha256=sha(b)) for p,b in sorted(entries.items())]
    return dict(commit=commit,commit_time=stamp,files=len(entries),
                inventory_sha256=sha(json_bytes(inventory)),verified=True,
                blocked=blocked,sessions=prior,reservations=sorted(set(reservations)))


def make_snapshot(day,source_sha,history,expiry,now,disposition=None):
    """Technical observation scope; never manufacture issuer clearance or live approval."""
    require(history['verified'] is True and len(history['sessions'])==20,'HISTORY_UNVERIFIED')
    end=datetime.fromisoformat(expiry)
    require(end.tzinfo is not None and end.astimezone(KST).date()>date(day).date()
            and now<end and end.astimezone(KST).strftime('%H:%M:%S')=='15:30:00','EXPIRY')
    rows=[]
    if disposition is not None:
        require(disposition['asof']==day and disposition['source_sha256']==source_sha
                and disposition['trade_approved'] is False
                and disposition['delivery_authorized'] is False,'DISPOSITION_SCOPE')
        # Preserve current known veto/technical records, without promoting issuer clearance.
        for row in disposition['candidate_disposition']:
            r=dict(row)
            require(r['asof']==day and r['signal_date']==day,'DISPOSITION_DATE')
            r.update(core_pass=False,legacy_observation_only=True,trade_approved=False)
            rows.append(r)
    require(len({r['code'] for r in rows})==len(rows),'DISPOSITION_DUPLICATE')
    return dict(asof=day,source_sha256=source_sha,source_complete=True,
        regular_session_certified=True,duplicate_scope_verified=True,signal_active=True,
        official_sector_roster_verified=True,official_sector_certified=False,expiry=expiry,history=history,
        candidate_disposition=rows,technical_observation_only=True,decision='RESEARCH_PREVIEW',
        trade_approved=False,delivery_authorized=False,orders_enabled=False)


class DailyEvidence:
    """Callable request producer / private input reader for run_new_session."""
    def __init__(self, previous_request, read_previous, store, session_csv, session_receipt,
                 sector_zip, history_reader, session_plan, now, disposition=None):
        self.previous_request=previous_request;self.read_previous=read_previous
        self.store=store;self.session_csv=session_csv;self.session_receipt=session_receipt
        self.sector_zip=sector_zip;self.history_reader=history_reader
        self.session_plan=session_plan;self.now=now;self.disposition=disposition
        self.current={}

    def download(self,name):
        return self.current[name] if name in self.current else self.read_previous(name)

    def __call__(self,source,day):
        from copy import deepcopy
        require(self.now.astimezone(KST)>=date(day)+timedelta(days=1,hours=8),'PRE_0800')
        pin=sha(source);days,raw=current_raw(source,pin,day)
        request=deepcopy(self.previous_request)
        require(request['asof']==days[-2] and request['trade_approved'] is False
                and request['delivery_authorized'] is False,'PREVIOUS_SCOPE')
        if request.get('deltas'):
            require(request['deltas'][-1]['asof']==days[-2],'DELTA_CHAIN')
        receipt=json.loads(self.session_receipt)
        observed=datetime.fromisoformat(receipt['observed_at'])
        require(observed.tzinfo is not None and observed<=self.now,'REGULAR_FUTURE_RECEIPT')
        session=session_pack(pin,day,self.session_csv,self.session_receipt,raw)
        require(validate_sector(self.sector_zip,raw,day)==sum(len(r) for r in raw.values()),'SECTOR_COUNT')
        history=self.history_reader(days,day,self.now)
        require(history['sessions']==days[-21:-1] and history['verified'] is True,'HISTORY_DATE')
        plan=self.session_plan(self.now,day)
        require(plan['asof']==day,'CALENDAR_DATE')
        snapshot=make_snapshot(day,pin,history,plan['entry_valid_until'],self.now,self.disposition)
        self.current={f'KRX_session_{day}.zip':session,
                      f'KRX_12025_delta_{day}.zip':self.sector_zip,
                      f'V3_session_classification_{day}.json':json_bytes(snapshot)}
        delta=dict(asof=day,previous=days[-2],raw_sha256=pin,session_dates=days,
            session_sha256=sha(session),issuer_snapshot_sha256=sha(self.current[f'V3_session_classification_{day}.json']))
        delta['12025_delta_sha256']=sha(self.sector_zip)
        request.setdefault('deltas',[]).append(delta);request['asof']=day
        # Preserve verified dated evidence privately before returning a request.
        checked_write(self.store,f'SWING_EVIDENCE_{day}.zip',packed({
            **self.current,'request.json':json_bytes(request)}))
        return request


def restore_request(result_zip,day,expected_sha):
    """Read the finalized prior request from the preserved private result ZIP."""
    require(sha(result_zip)==expected_sha,'PREVIOUS_RESULT_HASH')
    with safe_zip(result_zip) as z:
        receipt=json.loads(z.read('receipt.json'))
        r=json.loads(z.read('request.json'))
        require(r['asof']==receipt['asof']==day and receipt['status']=='PRIVATE_PREVIEW_READY'
                and r['trade_approved'] is False and r['delivery_authorized'] is False
                and r['deltas'][-1]['market_sha256']==receipt['market_sha256'],
                'PREVIOUS_REQUEST_SCOPE')
        return r
