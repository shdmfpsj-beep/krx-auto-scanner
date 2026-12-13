"""Read-only joins between reviewed KIND exports, OpenDART event receipts and WORK.
A snapshot cannot certify an earlier session, future entry window or industry history.
"""
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import json,re
from work_krx_issuer_events import KINDS,interpret

KST=timezone(timedelta(hours=9))
SOURCES={
    'management':('investwarn/adminissue.do?method=searchAdminIssueList','지정일'),
    'halt':('investwarn/tradinghaltissue.do?method=searchTradingHaltIssueMain','번호'),
    'companies':('corpgeneral/corpList.do?method=loadInitPage','업종'),
    'review':('corpgeneral/delistRealInvstg.do?method=searchDelistRealInvstgMain','실질심사사유'),
    'issue':('corpgeneral/stockissuelist.do?method=loadInitPage','발행주식수')}

class Grid(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[];self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.row=[]
        if tag in ('th','td'):self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th'):
            self.row.append(''.join(self.cell).strip());self.cell=None
        if tag=='tr':self.rows.append(self.row)

def table(blob,kind,count):
    g=Grid()
    g.feed(blob.decode('cp949'));g.close()
    names,*rows=g.rows
    if not count or len(rows)!=count or len(set(names))!=len(names) or SOURCES[kind][1] not in names:
        raise ValueError('SOURCE_SCOPE')
    out={}
    for cells in rows:
        row=dict(zip(names,cells,strict=True))
        code=row['종목코드']
        if not re.fullmatch('[0-9A-Z]{6}',code) or (code in out and kind not in ('review','issue')):
            raise ValueError('ISSUER_KEY')
        out.setdefault(code,[]).append(row)
    return out

def observation(c,market,name,tables,first,day,observed):
    result={'observed_date':observed,'status':'CURRENT_LIST_ONLY','signal_day':day}
    for key in ('management','halt'):
        result[key]=('UNAVAILABLE' if key not in tables else
                    'LISTED' if c in tables[key] else 'NOT_IN_SNAPSHOT')
    if 'review' in tables:
        result['review_history']=[r['사유발생일'] for r in tables['review'].get(c,[])]
    if 'issue' in tables:
        result['share_events']=[]
        for row in tables['issue'].get(c,[]):
            date=datetime.strptime(row['상장(예정)일'],'%Y-%m-%d').strftime('%Y%m%d')
            result['share_events'].append(dict(date=date,reason=row['발행사유'],
                quantity=int(row['발행주식수'].replace(',','')),in_price_window=first<=date<=day))
    listing=tables.get('companies',{}).get(c)
    if listing:
        row=listing[0]
        if {'유가':'KOSPI','코스닥':'KOSDAQ'}.get(row['시장구분'])==market:
            result.update(industry=row['업종'],name_matches=row['회사명']==name,
                          products=row['주요제품'][:120],sector_basis='SNAPSHOT_ONLY_NO_HISTORICAL_BONUS')
    return result

def dart_rows(folder,index,c,corp,day,pin,cutoff):
    if index['asof']!=day or index['price_set']!=pin or index['trade_approved'] is not False:
        raise ValueError('EVENT_SCOPE')
    output={}
    for field,api in KINDS.items():
        try:
            record=index['observations'][c][field]
            buf=(folder/(c+'_'+api+'.json')).read_bytes()
            start=str(int(day[:4])-1)+'0101'
            observed=datetime.fromisoformat(record['observed'])
            if (record['code']!=c or record['query']!=dict(corp_code=corp,bgn_de=start,end_de=day)
                or record['url']!='https://opendart.fss.or.kr/api/'+api+'.json'
                or sha256(buf).hexdigest()!=record['sha256'] or observed>cutoff
                or observed.astimezone(KST).strftime('%Y%m%d')<day):raise ValueError('EVENT_SOURCE')
            state,refs=interpret(buf,corp,start,day)
            if (state,refs)!=(record['state'],record['receipts']):raise ValueError('EVENT_CONTENT')
            output[field]=dict(state=state,receipts=refs,sha256=record['sha256'],observed=record['observed'])
        except (KeyError,ValueError,AttributeError,OSError,TypeError):
            output[field]={'state':'UNVERIFIED'}
    return output

def attach(row,source,day,pin,cutoff):
    # Derived data is admitted only from a digest-pinned, dated, read-only WORK file.
    if not source:return
    if (source.get('asof')!=day or source.get('price_set')!=pin or
        source.get('trade_approved') is not False or datetime.fromisoformat(source['observed_at'])>cutoff):
        return
    item=source['rows'].get(row['code'])
    if not item or item['geometry_sha256']!=row['geometry_sha256'] or item['name']!=row['name']:return
    row['issuer_findings']['snapshot']=item['kind']
    row['issuer_findings']['targeted_events']=item.get('dart',{})
    if any(item['kind'][k]=='LISTED' for k in ('management','halt')) or any(
        x['state']=='NOTICE_REVIEW' for x in item.get('dart',{}).values()):
        row['snapshot_conflict']=True

# Only review commits may pin locally reconciled snapshots. No untrusted path override.
REVIEWED={'20261211':'7b0143ebc534ed5029616064d8989636376be7b68b50c6803e3ff7cbe28314e6'}

def load_snapshot(day):
    if day not in REVIEWED:return {}
    buf=Path(__file__).with_name('work_snapshot_'+day+'.json').read_bytes()
    if sha256(buf).hexdigest()!=REVIEWED[day]:raise ValueError('SNAPSHOT_HASH')
    return json.loads(buf)
