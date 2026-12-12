"""Classify the last KRX attempt, never infer publication from a network failure."""
def transport(row):
    a=(row.get('attempts') or [{}])[-1]
    code=a.get('http_status',row.get('http_status'))
    if code in (401,403):return 'AUTH_OR_ACCESS_DENIED'
    if code==429:return 'RATE_LIMITED'
    if a.get('exception_type')=='TimeoutError' or code in (408,504):return 'TIMEOUT'
    if a.get('exception_type') in ('URLError','ConnectionError','ConnectionResetError'):return 'NETWORK_ERROR'
    if code is not None and code!=200:return 'BAD_RESPONSE'
    if row.get('status')=='RECEIVED':return 'RECEIVED'
    if row.get('status')=='EMPTY_OUTBLOCK' and code==200:return 'NO_ROWS_RETURNED'
    if row.get('status') in ('INVALID_RESPONSE','PARTIAL_OUTBLOCK','HTTP_ERROR'):return 'BAD_RESPONSE'
    return 'UNRESOLVED_VALIDATION_OR_INTERNAL'
