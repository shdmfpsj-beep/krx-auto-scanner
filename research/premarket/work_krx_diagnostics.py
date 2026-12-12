def transport(row):
    a=(row.get('attempts') or [{}])[-1]
    if row.get('status')=='RECEIVED':return 'RECEIVED'
    if a.get('exception_type')=='TimeoutError' or a.get('http_status') in (408,504):return 'TIMEOUT'
    if a.get('exception_type'):return 'NETWORK_ERROR'
    if row.get('status')=='EMPTY_OUTBLOCK' and row.get('http_status')==200:return 'NO_ROWS_RETURNED'
    if row.get('status') in ('INVALID_RESPONSE','PARTIAL_OUTBLOCK','HTTP_ERROR') or a.get('http_status',200)!=200:return 'BAD_RESPONSE'
    return 'UNRESOLVED_VALIDATION_OR_INTERNAL'
