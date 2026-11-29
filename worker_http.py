#!/usr/bin/env python3
"""Worker SIN GitHub: corre junto a llama-server en cualquier maquina con internet (la tuya, la de un amigo, Kaggle, un VPS...).
Habla HTTP directo; todo el contenido va cifrado de extremo a extremo (X25519 efimero + BRAIN_KEY), asi que el tunel/proxy del medio solo ve texto cifrado."""
import os, json, time, urllib.request, urllib.error
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from gb import newkey, derive, pack, unpack
KEY=os.environ['BRAIN_KEY']; LLAMA=os.environ.get('LLAMA','http://127.0.0.1:8080'); PORT=int(os.environ.get('PORT','8100'))
RPEM,RPUB=newkey(); RUN=str(int(time.time())); sessions={}
class H(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def _j(self,c,o):
        b=json.dumps(o).encode(); self.send_response(c); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path=='/pub': return self._j(200,{'run':RUN,'pub':RPUB,'ts':int(time.time())})
        self._j(404,{})
    def do_POST(self):
        q=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))) or b'{}')
        if self.path=='/hello':
            if len(sessions)>256: sessions.pop(next(iter(sessions)))
            try: sessions[q['cid']]=derive(RPEM,q['cpub'],KEY); return self._j(200,{'ok':1})
            except Exception: return self._j(400,{'ok':0})
        if self.path=='/req':
            K=sessions.get(q.get('cid'))
            if not K: return self._j(409,{'error':'sin sesion'})
            try: req=unpack(q['blob'],K)
            except Exception: return self._j(400,{'error':'no descifra'})
            try:
                r=urllib.request.Request(LLAMA+req['path'],data=json.dumps(req['body']).encode(),headers={'Content-Type':'application/json'})
                try: resp=urllib.request.urlopen(r,timeout=3600); out={'status':resp.status,'body':resp.read().decode()}
                except urllib.error.HTTPError as e: out={'status':e.code,'body':e.read().decode()}
            except Exception as e: out={'status':502,'body':json.dumps({'error':str(e)})}
            return self._j(200,{'blob':pack(out,K)})
        self._j(404,{})
    def log_message(self,*a): pass
if __name__=='__main__': print('worker http en :%d'%PORT,flush=True); ThreadingHTTPServer(('0.0.0.0',PORT),H).serve_forever()
