# puente HTTP local -> GitHub. router.py lo usa como REMOTE_URL=http://127.0.0.1:8090
import json
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from ask import chat, alive
class H(BaseHTTPRequestHandler):
    def _j(self,c,o):
        b=json.dumps(o).encode(); self.send_response(c); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._j(200,{'ok':True}) if self.path=='/health' and alive() else self._j(503,{'ok':False})
    def do_POST(self):
        q=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
        try: self._j(200,chat(q['messages'],q.get('max_tokens',512)))
        except Exception as e: self._j(502,{'error':str(e)})
    def log_message(self,*a): pass
ThreadingHTTPServer(('127.0.0.1',8090),H).serve_forever()
