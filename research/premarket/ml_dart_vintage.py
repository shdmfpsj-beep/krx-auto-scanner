"""Extract only provable raw OpenDART vintages in a pinned archive, never approvals."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re
from zipfile import ZipFile

from scanner import digest_check

KST=timezone(timedelta(hours=9))
COMPANY='company.json'
LIST='list.json'
ACCOUNTS='fnlttSinglAcntAll.json'
PERIOD=re.compile(r'(\[[^\]]+\]\s*)?(사업|반기|분기)보고서\s*\((\d{4})\.(\d{2})\)')
CLEAN_ID=re.compile('[0-9]{8}')
FILING_ID=re.compile('[0-9]{14}')
FIELDS={'ifrs-full_Assets':('assets','BS'),
        'ifrs-full_Liabilities':('liabilities','BS'),
        'ifrs-full_Equity':('equity','BS'),
        'dart_OperatingIncomeLoss':('operating_profit','IS_OR_CIS')}


def digest(payload):
    return sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True,
                            separators=(',',':')).encode()).hexdigest()


def corpus(records, cutoff):
    if cutoff.utcoffset() is None:
        raise ValueError('TIMEZONE_REQUIRED')
    out=defaultdict(list)
    for rec in records:
        try:
            ts=datetime.fromisoformat(rec['observed_at'])
            identity=rec['identity']
            payload=rec['payload']
            params=identity['params']
            corp=params['corp_code']
            ep=identity['endpoint']
            if (ts.utcoffset() is None or ts>cutoff or not CLEAN_ID.fullmatch(corp)
                   or payload.get('status')!='000' or digest(payload)!=rec['sha256']):
                continue
            if ep in {COMPANY,LIST,ACCOUNTS}:
                out[ep,corp].append((ts,identity,payload))
        except (KeyError,TypeError,ValueError,AttributeError):
            continue
    return out


def unique_latest(rows):
    if not rows:
        return None
    latest=max(x[0] for x in rows)
    best=[x for x in rows if x[0]==latest]
    if len({digest([x[1],x[2]]) for x in best})!=1:
        return None
    return best[0]


def select_body(entries, corp, stock, date):
    """Only current-cutoff date full, prior-day bounded issuer lists qualify."""
    yesterday=(date-timedelta(days=1)).strftime('%Y%m%d')
    day=date.strftime('%Y%m%d')
    valid=[]
    for ts,i,p in entries:
        args=i['params']
        rows=p.get('list')
        if (ts.astimezone(KST).date()==date and args.get('last_reprt_at')=='N'
            and args.get('pblntf_ty')=='A' and isinstance(rows,list)
            and str(p.get('total_page'))=='1' and str(p.get('page_no'))=='1'
            and str(p.get('total_count'))==str(len(rows)) and
            isinstance(args.get('bgn_de'),str) and args['bgn_de']<=str(date.year-1)+'0101'
            and args.get('end_de') in {yesterday,day}):
            valid.append((ts,i,p))
    top=unique_latest(valid)
    if top is None:
        return None
    reports=[]
    for r in top[2]['list']:
        no=r.get('rcept_no','')
        f=r.get('rcept_dt','')
        if (r.get('corp_code')!=corp or r.get('stock_code')!=stock or
               not isinstance(no,str) or not FILING_ID.fullmatch(no) or f!=no[:8]):
            return None
        if f>=day:  # Dates alone cannot prove that same-day disclosures were visible.
            continue
        hit=PERIOD.fullmatch(r.get('report_nm') or '')
        if not hit:
            return None   # Unclassified regular filing could be a newer amendment.
        amended,kind,year,month=hit.groups()
        report={('사업','12'):'11011',('반기','06'):'11012',
                ('분기','03'):'11013',('분기','09'):'11014'}.get((kind,month))
        if report is None or year+month>=day[:6]:
            return None
        reports.append((year+month,no,amended,year,report))
    if not reports:
        return None
    period,no,amend,year,report=max(reports,key=lambda x:x[:2])
    if sum(r[1]==no for r in reports)!=1 or (amend or '').strip() not in ('','[기재정정]'):
        return None
    return no,year,report


def metrics(rows, body, corp):
    if body is None:
        return None
    receipt,year,report=body
    choices=[]
    for ts,i,p in rows:
        args=i['params']
        if (i.get('receipt')==receipt and args.get('bsns_year')==year
                and args.get('reprt_code')==report and args.get('fs_div')=='CFS'):
            choices.append((ts,i,p))
    winner=unique_latest(choices)
    if winner is None or not isinstance(winner[2].get('list'),list):
        return None
    data=defaultdict(list)
    for r in winner[2]['list']:
        acct=r.get('account_id')
        if acct not in FIELDS or r.get('account_detail') not in ('','-',None):
            continue
        name,statement=FIELDS[acct]
        if r.get('sj_div') not in (('IS','CIS') if statement=='IS_OR_CIS' else (statement,)):
            continue
        text=r.get('thstrm_amount')
        if (r.get('corp_code')!=corp or r.get('rcept_no')!=receipt or
            r.get('reprt_code')!=report or r.get('bsns_year')!=year or
            r.get('currency')!='KRW' or not isinstance(text,str) or
            not re.fullmatch(r'-?\d+',text.replace(',',''))):
            return None
        data[name].append(int(text.replace(',','')))
    if any(len(data[metric])!=1 for metric,_ in FIELDS.values()):
        return None
    return {'receipt':receipt,'report_code':report,**{k:v[0] for k,v in data.items()}}


def features(records,cutoff,universe=None):
    index=corpus(records,cutoff)
    day=cutoff.astimezone(KST).date()
    out={}
    for ep,corp in index:
        if ep!=COMPANY:
            continue
        row=unique_latest(index[ep,corp])
        if not row:
            continue
        company=row[2]
        stock=company.get('stock_code','')
        if (company.get('corp_code')!=corp or not isinstance(stock,str) or not re.fullmatch('[0-9]{6}',stock) or
            (universe is not None and stock not in universe)):
            continue
        sector=company.get('induty_code','')
        industry=sector if isinstance(sector,str) and re.fullmatch('[0-9]{2,6}',sector) else None
        financial=metrics(index.get((ACCOUNTS,corp),()),select_body(index.get((LIST,corp),()),corp,stock,day),corp)
        if stock in out:
            raise ValueError('DUPLICATE_STOCK_ISSUER_MAPPING')
        out[stock]={'dart_industry_as_observed':industry,'financial':financial}
    return out


def archive_records(path,sha):
    digest_check(path,sha)
    with ZipFile(path) as z:
        names=[n for n in z.namelist() if re.fullmatch(r'financial_cache/(?:observations/[0-9]+/)?[0-9a-f_]+\.json',n)]
        if len(names)!=len(set(names)):
            raise ValueError('DUPLICATE_DART_MEMBERS')
        return [json.loads(z.read(n)) for n in names]
