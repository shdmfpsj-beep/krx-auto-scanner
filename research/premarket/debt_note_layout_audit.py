"""Read-only note-structure diagnosis; never inserts a debt figure or qualifies a stock."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from c3_dart_document_evidence import download_document
from c3_dart_normalization import compact, current_column, original_document, tables_with_context

TOPICS=('재무활동','차입금','자본관리','자본구조','사채','이자비용')
BUCKETS=('차입금','사채','리스부채','기초','기말','합계','현금흐름','비현금')

def layouts(section):
    result=[]
    for table in tables_with_context(section):
        rows=table['rows']
        context=compact(table['context']+' '+table['metadata'])
        row_labels=set()
        seen=set()
        for row in rows:
            seen.update(w for w in BUCKETS if any(w in compact(cell) for cell in row))
            row_labels.update(w for w in BUCKETS if row and w in compact(row[0]))
        terms=[w for w in TOPICS if w in context]
        if not terms or not ({'차입금','사채','리스부채'}&seen):
            continue
        result.append(dict(index=table['index'],topic_keywords=terms,
                          table_label_keywords=sorted(seen),first_column_keywords=sorted(row_labels),
                          unit=table['unit'],width=max(map(len,rows)),
                          row_count=len(rows),current_column=current_column(table),
                          metadata_current='당기' in compact(table['metadata']),
                          metadata_previous='전기' in compact(table['metadata'])))
    return result

def collect(identities, key, fetch=download_document):
    if not re.fullmatch('[A-Za-z0-9]{40}',key or ''):
        raise ValueError('MISSING_DART_CONFIGURATION')
    if not 1<=len(identities)<=3 or len({x['ticker'] for x in identities})!=len(identities):
        raise ValueError('INVALID_BOUNDED_SAMPLE')
    result=[]
    for i in identities:
        if not (i['report_code']=='11011' and i['division']=='CFS' and
                i['fiscal_year']==2025 and i['filing_date']<='2026-12-09' and
                re.fullmatch('[0-9]{14}',i['receipt_no'])):
            raise ValueError('INVALID_PINNED_ANNUAL_IDENTITY')
        public={k:i[k] for k in ('ticker','receipt_no','filing_date')}
        try:
            source=fetch('document.xml',i['receipt_no'],'11011',key)
            _,section,_=original_document(source,i)
            result.append(dict(**public, document_sha256=sha256(source).hexdigest(),
                               state='ORIGINAL_ANNUAL_SCOPE_VERIFIED',tables=layouts(section)))
        except Exception as e:
            # An HTTP exception may carry confidential URL parameters; never print it.
            result.append(dict(**public,state='DOCUMENT_NOT_VERIFIED',failure_class=type(e).__name__))
    return dict(role='RESEARCH_DEBT_LAYOUT_ONLY',asof='20261209',financial_pass_changed=False,
                trade_approved=False,raw_documents_retained=False,samples=result)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('samples',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    r=collect(json.loads(a.samples.read_text()),os.environ.get('DART_API_KEY'))
    a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    print('DEBT_NOTE_LAYOUT_AUDIT',[(i['ticker'],i['state'],len(i.get('tables',[]))) for i in r['samples']])
    if not all(i['state']=='ORIGINAL_ANNUAL_SCOPE_VERIFIED' for i in r['samples']):
        raise SystemExit(2)
if __name__=='__main__':
    main()
