"""Loopback-only connection loss fixture. Never publish recovered fixture data."""
import hashlib,json,threading,urllib.request,zipfile,tempfile
from datetime import datetime,timezone
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from c3_source_archive import LiveKRX,ENDPOINTS
from nextgen_resume_source import collect_resumed

def exercise(archive):
    assert hashlib.sha256(archive.read_bytes()).hexdigest()=='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as z:
        root=Path(tmp)
        day='20261218'
        prefix='krx_live_attempt/'
        receipt=json.loads(z.read('receipt.json'))
        receipt.update(status='PARTIAL')
        def checkpoint(name,pairs,key):
            f=root/name
            with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as out:
                out.writestr('receipt.json',json.dumps(receipt))
                for path,content in pairs: out.writestr(path,content)
            return [('work_partial',day,hashlib.sha256(f.read_bytes()).hexdigest(),key,str(f))]
        base=checkpoint('base.zip',((n,z.read(n)) for n in z.namelist() if n.startswith(prefix) and day not in n and n.endswith('.json')),'1')
        calls=[]
        fail=ENDPOINTS['KOSDAQ']
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                ep=self.path[1:]
                calls.append(ep)
                if ep==fail and calls.count(ep)==1:
                    self.close_connection=True
                    return
                body=z.read(prefix+ep+'_'+day+'.json')
                self.send_response(200)
                self.send_header('Content-Length',str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            def opener(req,timeout):
                assert req.full_url.endswith('basDd='+day)
                ep=req.full_url.split('?')[0].split('/')[-1]
                assert ep in ENDPOINTS.values()
                return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f'http://127.0.0.1:{server.server_port}/{ep}',timeout=5)
            def pause(_): raise ValueError('KRX_TRANSPORT_RETRY_DEFERRED')
            def run(folder,archives):
                live=LiveKRX('fixture',folder/'krx_live_attempt',{'requests':[]},opener=opener,pause=pause)
                return collect_resumed(day,folder,archives,datetime.now(timezone.utc),live)
            first=root/'attempt'
            try: run(first,base)
            except ValueError as err: assert str(err)=='KRX_TRANSPORT_RETRY_DEFERRED',err
            else: raise AssertionError('failure not detected')
            diag=json.loads((first/'resume_source_diagnostics.json').read_text())
            assert diag['preserved_slots']==119 and diag['pending_slots']==1
            partial=checkpoint('partial.zip',((prefix+p.name,p.read_bytes()) for p in (first/'krx_live_attempt').glob('*.json')),'2')
            payloads,proof=run(root/'resume',partial)
            assert proof['reused']==119 and proof['requested']==1 and len(payloads)==120
            assert calls==list(ENDPOINTS.values())+[fail]
            for (d,e),v in payloads.items():
                assert v==json.loads(z.read(prefix+e+'_'+d+'.json'))['OutBlock_1']
            print('LOOPBACK_DROP_RECOVERED',calls,119,1,120)
            server.shutdown()
if __name__=='__main__': exercise(Path('fixture.zip'))
