"""Work-only technical research preview. Never emits approval, delivery or native evidence."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED
from zoneinfo import ZoneInfo

import combined_discovery as u
from c3_nextgen_operating import build, normalize_payloads
from c3_source_archive import expected_sessions
from c3_top5_session_policy import session_plan
import scanner

FORMAT = 'C3_ULTIMATE_WORK_TECHNICAL_PREVIEW_V1'
MARKETS = {'stk': 'KOSPI', 'ksq': 'KOSDAQ'}
RAW = re.compile(r'krx_live_attempt/(stk|ksq)_bydd_trd_(\d{8})\.json\Z')
KST = ZoneInfo('Asia/Seoul')

class PriceReadView(BytesIO):
    name = 'work-price-view-not-a-native-receipt.zip'
    def open(self, mode):
        if mode != 'rb':
            raise ValueError('READ_ONLY')
        return BytesIO(self.getvalue())

def pinned_work(path, verified, pin, raw_pin):
    if any(not re.fullmatch('[0-9a-f]{64}', h) for h in (pin, raw_pin)):
        raise ValueError('WORK_REQUIRES_EXTERNAL_SHA256_PINS')
    if (verified.get('archive_sha256'), verified.get('raw_set_sha256'),
        verified.get('origin'), verified.get('state'), verified.get('verified_payloads')) != (
            pin, raw_pin, 'WORK_NO_SEND_CHECKPOINT', 'RESEARCH_DAILY_SOURCE_VERIFIED', 120
    ) or any(verified.get(k) is not False for k in (
            'trade_approved','native_production_receipt','send_telegram',
            'regular_session_certified','corporate_actions_certified')):
        raise ValueError('WORK_ONLY_VERIFIED_PAIR_REQUIRED')
    if path.stat().st_size > 100_000_000:
        raise ValueError('WORK_ZIP_SIZE')
    raw_archive = path.read_bytes()
    if sha256(raw_archive).hexdigest() != pin:
        raise ValueError('WORK_ZIP_SHA_MISMATCH')
    asof = verified['asof']
    days = sorted(expected_sessions(asof))
    expected = {(d, m) for d in days for m in MARKETS.values()}
    payloads, digests, view = {}, {}, PriceReadView()
    observations = {r['market']:r for r in verified['data']}
    if len(verified['data']) != 2 or set(observations) != set(MARKETS.values()):
        raise ValueError('WORK_CURRENT_PAIR_METADATA_REQUIRED')
    with ZipFile(BytesIO(raw_archive)) as z, ZipFile(view, 'w', ZIP_DEFLATED) as dest:
        names = z.namelist()
        if len(names)!=len(set(names)) or sum(m.file_size for m in z.infolist())>400_000_000:
            raise ValueError('WORK_INVALID_ZIP')
        for n in ('receipt.json','shared_panel.json'):
            if z.getinfo(n).file_size > 1_000_000:
                raise ValueError('WORK_RECEIPT_SIZE')
        rec = json.loads(z.read('receipt.json'))
        shared = json.loads(z.read('shared_panel.json'))
        if tuple(rec.get(k) for k in ('schema','status','asof','run_id','run_attempt','delivery_authorized',
            'regular_session_certified','corporate_actions_certified')) != (
                'C3_WORK_KRX_CHECKPOINT_V1','COMPLETE',asof,str(verified['run_id']),
                str(verified['attempt']),False,False,False
        ) or any(rec.get(k) is not False for k in (
            'delivery_authorized','regular_session_certified','corporate_actions_certified'
        )) or tuple(shared.get(k) for k in ('schema','asof')) != (
                'C3_WORK_SHARED_RAW_PANEL_V1',asof
        ) or any(shared.get(k) is not False for k in ('trade_approved','orders_enabled')):
            raise ValueError('WORK_NO_SEND_RECEIPT_MISMATCH')
        for n in names:
            if not (m := RAW.fullmatch(n)):
                continue
            ep = m[1] + '_bydd_trd'
            k = (m[2], MARKETS[m[1]])
            if k not in expected or k in digests or z.getinfo(n).file_size > 12_000_000:
                raise ValueError('WORK_BAD_RAW_SLOT')
            raw = z.read(n)
            digests[k] = sha256(raw).hexdigest()
            rows = json.loads(raw)['OutBlock_1']
            payloads[m[2],ep] = rows
            if m[2] == asof:
                o = observations[k[1]]
                metaname = n.removesuffix('.json') + '.meta.json'
                if z.getinfo(metaname).file_size > 100_000:
                    raise ValueError('WORK_METADATA_SIZE')
                meta = json.loads(z.read(metaname))
                if (meta.get('asof'),meta.get('endpoint'),meta.get('observed_at_utc'),meta.get('sha256'),meta.get('rows')) != (
                    asof,ep,o['observed_at'],digests[k],len(rows)
                ) or (o['source_sha256'],o['rows']) != (digests[k],len(rows)):
                    raise ValueError('WORK_TARGET_METADATA_MISMATCH')
            dest.writestr('krx_source/'+n.split('/')[-1], raw)
    if set(digests) != expected or len(expected) != 120:
        raise ValueError('WORK_UNPAIRED_RAW_PANEL')
    if sha256('\n'.join(f'{d}:{m}:{s}' for (d,m),s in sorted(digests.items())).encode()).hexdigest() != raw_pin:
        raise ValueError('WORK_RAW_SET_DIGEST_MISMATCH')
    return asof, payloads, view

def reference(row):
    if row.get('trade_approved') is not False:
        raise ValueError('WORK_UNEXPECTED_TRADE_APPROVAL')
    props = ('code','name','entry_status','close','entry_low','entry_high','stop_ref','r1_ref','r2_ref',
             'risk_pct','entry_valid_until')
    return {k:row.get(k) for k in props} | {
        'state':'REVIEW_MISSING_APPROVAL_EVIDENCE' if row['entry_status']!='WATCH' else 'WATCH',
        'trade_approved':False
    }

def run(path, verified, pin, raw_pin, *, cutoff):
    if cutoff.utcoffset() is None:
        raise ValueError('WORK_CUTOFF_REQUIRES_TIME_ZONE')
    asof,payloads,view=pinned_work(path,verified,pin,raw_pin)
    stamp=cutoff.astimezone(KST)
    expiry=session_plan(stamp,asof)['entry_valid_until']
    latest_observations=verified['data']
    if len(latest_observations)!=2 or {r['market'] for r in latest_observations}!=set(MARKETS.values()):
        raise ValueError('WORK_CURRENT_PAIR_METADATA_REQUIRED')
    if any(datetime.fromisoformat(x['observed_at']) > cutoff for x in latest_observations):
        raise ValueError('WORK_SOURCE_AFTER_PREVIEW_CUTOFF')
    frame,days,bars,_=scanner.load_archives([(view,sha256(view.getvalue()).hexdigest())])
    series,_,latest,_=normalize_payloads(payloads,days)
    envelope,analyses,ng=build(series,raw_pin,expiry)
    by_code={r['code']:r for r in analyses}
    existing={r['code'] for r in envelope['candidates']}
    if len(by_code)!=len(analyses) or any(r.get('trade_approved') is not False for r in analyses):
        raise ValueError('WORK_TECHNICAL_IDENTITY')
    _,relative=u.benchmark_window(frame,days,asof)
    staged,_=u.observe_stages(frame,days,asof)
    attention=u.metrics_for_date(frame,days,asof)
    rank=u.rank_transitions(frame,days,asof)
    recent=frame[frame.day.isin(days[-25:])]
    turnover={(d,k):int(t) for d,k,t in recent[['day','code','turn']].itertuples(index=False,name=None)}
    totals={m:g.groupby('day').turn.sum().to_dict() for m,g in recent.groupby('market')}
    primary,compressed,extra=Counter(),Counter(),[]
    for k,(market,close,att) in attention.items():
        row=by_code.get(k)
        timing=staged.get(k,(None,None,None))[2]
        movement=rank.get(k,(None,None,None))[2]
        route=u.component(att,relative.get(k),timing,movement)
        if not row or row['market']!=market or row['metrics']['close']!=close:
            if route:
                primary['NO_STRUCTURAL_MATCH']+=1
            continue
        gate=u.admission_block(row,k in existing,False) # duplicate never certified: report below
        repair=u.compressed_setup(days,bars,k,{d:turnover.get((d,k)) for d in days[-25:]},totals[market],relative.get(k))
        geometry=None
        if repair:
            if gate not in (None,'NATIVE_20_SESSION_RELATIVE_STRENGTH'):
                compressed[gate]+=1
            elif att.get('data')!='OBSERVED' or att.get('flag')=='PRICE_ALREADY_EXPANDED':
                compressed['NOT_CURRENTLY_OBSERVED_OR_ALREADY_EXPANDED']+=1
            else:
                geometry=u.compressed_band(row,days,bars,repair)
                compressed['GEOMETRY_REVIEW' if geometry else 'NO_SAFE_BAND']+=1
        if geometry:
            route=u.REPAIR_ROUTE
        elif route:
            if gate:
                primary[gate]+=1
                continue
            geometry=u.assess_geometry(row,days,bars,close)
            if geometry is None:
                primary['NO_SAFE_APPROACHABLE_CONFIRMED_BAND']+=1
                continue
            if route=='EMERGING_RELATIVE_RANK_AFTER_TURNOVER' and not u.route_recovery(days,bars,k,geometry,None):
                primary['NO_CONFIRMED_FIRST_RECOVERY']+=1
                continue
            primary['GEOMETRY_REVIEW']+=1
        if geometry:
            extra.append({'code':k,'name':row['name'],'route':route,'geometry':geometry,
                          'state':'REVIEW_MISSING_APPROVAL_EVIDENCE','trade_approved':False})
    return {'schema':FORMAT,'asof':asof,'entry_valid_until':expiry,'source':'WORK_NO_SEND_CHECKPOINT',
        'run_id':verified['run_id'],'raw_set_sha256':raw_pin,'verified_payloads':len(payloads),
        'raw_symbols':len(latest),'nextgen_full_history_symbols':len(analyses),
        'decision':'REVIEW_MISSING_APPROVAL_EVIDENCE','reason':'WORK_FINANCE_NOT_ADJUDICATED',
        'nextgen_technical_states':ng['states'],'nextgen_price_references':[
            reference(r) for r in envelope['candidates'] if r['geometry_validated']],
        'ultimate_technical_routes_checked':['PRIMARY_INTERSECTION','COMPRESSED_REPAIR'],
        'primary_funnel':dict(primary),'compression_funnel':dict(compressed),
        'ultimate_extra_technical_review':extra,'top':[],
        'native_production_receipt':False,'trade_approved':False,'orders_enabled':False,'delivery_enabled':False,
        'finance_state':'UNVERIFIED','duplicate_state':'UNVERIFIED','restriction_state':'UNVERIFIED',
        'sector_state':'UNVERIFIED','regular_session_certified':False,'corporate_actions_certified':False}

def main():
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--work-archive', required=True,type=Path)
    ap.add_argument('--work-verification',required=True,type=Path)
    ap.add_argument('--archive-sha256',required=True)
    ap.add_argument('--raw-set-sha256',required=True)
    ap.add_argument('--cutoff',required=True,type=datetime.fromisoformat)
    a=ap.parse_args()
    print(json.dumps(run(a.work_archive,json.loads(a.work_verification.read_bytes()),
        a.archive_sha256,a.raw_set_sha256,cutoff=a.cutoff), ensure_ascii=False,sort_keys=True,allow_nan=False))

if __name__=='__main__':
    main()
