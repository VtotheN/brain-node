# Puente: habla formato Anthropic (/v1/messages) con el CLI de Claude y manda todo por el buzon cifrado al nodo.
import os, json, time, threading, secrets
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from ask import call, alive
from scrub import scrub_request, unscrub_response
PORT=int(os.environ.get('BRIDGE_PORT','8091'))
import re
TC=re.compile(r'[<\[]+[^<>\[\]\n/{]{0,24}[>\]]+\s*(\{.*?\})\s*[<\[]+/[^<>\[\]\n]{0,24}[>\]]+',re.S)
def rescue_tools(resp,names):
    """Q2/Q3 a veces rompe la etiqueta <tool_call> (ej. <工具>): rescatar JSON {name,arguments} del texto."""
    out=[]; found=False
    for b in resp.get('content',[]):
        if b.get('type')!='text': out.append(b); continue
        t=b['text']; pos=0
        for m in TC.finditer(t):
            try: j=json.loads(m.group(1))
            except Exception: continue
            if j.get('name') not in names or not isinstance(j.get('arguments',{}),dict): continue
            pre=t[pos:m.start()].strip()
            if pre: out.append({'type':'text','text':pre})
            out.append({'type':'tool_use','id':'toolu_'+secrets.token_hex(8),'name':j['name'],'input':j.get('arguments',{})}); pos=m.end(); found=True
        rest=t[pos:].strip()
        if rest or pos==0: out.append({'type':'text','text':rest if pos else t})
    if found: resp=dict(resp,content=out,stop_reason='tool_use')
    return resp
def slim_tools(q):
    """Claude Code manda descripciones de herramientas de cientos de tokens; un 30B cuantizado se confunde y el prefill es lento."""
    def cut(t,n): 
        t=(t or '').strip().split('\n')[0]; return t[:n]
    def slim(sc):
        if isinstance(sc,dict):
            o={k:slim(v) for k,v in sc.items() if k not in ('$schema','additionalProperties')}
            if isinstance(o.get('description'),str): o['description']=cut(o['description'],70)
            return o
        if isinstance(sc,list): return [slim(x) for x in sc]
        return sc
    SHORT={'Write':'Crea un archivo NUEVO con el contenido dado (ruta absoluta).','Bash':'Ejecuta un comando de shell y devuelve la salida.','Read':'Lee un archivo (ruta absoluta).','Edit':'Reemplaza texto exacto en un archivo YA EXISTENTE (no crea archivos).'}
    if q.get('tools'):
        q=dict(q); q['tools']=[dict(t,description=SHORT.get(t['name'],cut(t.get('description'),140)),input_schema=slim(t.get('input_schema',{}))) for t in q['tools']]
    return q
def sse(ev,data): return f'event: {ev}\ndata: {json.dumps(data)}\n\n'.encode()
def synth(m):
    """respuesta completa -> eventos SSE de Anthropic"""
    u=m.get('usage',{}); yield sse('content_block_stop',{'type':'noop'}) if False else b''
    for i,b in enumerate(m.get('content',[])):
        if b.get('type')=='text':
            yield sse('content_block_start',{'type':'content_block_start','index':i,'content_block':{'type':'text','text':''}})
            t=b.get('text','')
            for k in range(0,len(t),48): yield sse('content_block_delta',{'type':'content_block_delta','index':i,'delta':{'type':'text_delta','text':t[k:k+48]}})
        elif b.get('type')=='tool_use':
            yield sse('content_block_start',{'type':'content_block_start','index':i,'content_block':{'type':'tool_use','id':b.get('id') or 'toolu_'+secrets.token_hex(8),'name':b['name'],'input':{}}})
            yield sse('content_block_delta',{'type':'content_block_delta','index':i,'delta':{'type':'input_json_delta','partial_json':json.dumps(b.get('input',{}))}})
        else: continue
        yield sse('content_block_stop',{'type':'content_block_stop','index':i})
    yield sse('message_delta',{'type':'message_delta','delta':{'stop_reason':m.get('stop_reason','end_turn'),'stop_sequence':None},'usage':{'output_tokens':u.get('output_tokens',0)}})
    yield sse('message_stop',{'type':'message_stop'})
class H(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def _json(self,c,o):
        b=json.dumps(o).encode(); self.send_response(c); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def _chunk(self,b):
        if b: self.wfile.write(f'{len(b):x}\r\n'.encode()+b+b'\r\n'); self.wfile.flush()
    def do_GET(self):
        if self.path=='/health': return self._json(200,{'ok':True,'nodo_vivo':alive()})
        if self.path.startswith('/v1/models'): return self._json(200,{'data':[{'id':'qwen3-30b-abliterated','type':'model','display_name':'Qwen3-30B-A3B abliterated'}]})
        self._json(404,{'error':'nf'})
    def do_HEAD(self): self.send_response(200); self.send_header('Content-Length','0'); self.end_headers()
    def do_POST(self):
        q=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))) or b'{}')
        if self.path.startswith('/v1/messages/count_tokens'):
            return self._json(200,{'input_tokens':max(1,len(json.dumps(q))//3)})
        if not self.path.startswith('/v1/messages'): return self._json(404,{'error':'nf'})
        stream=q.get('stream',False); q['stream']=False; box={}
        def work():
            try:
                q2,n=scrub_request(slim_tools(q)); print(f'depurados: {n} valores sensibles reemplazados antes de salir; req={len(json.dumps(q2))} chars (~{len(json.dumps(q2))//3} tok), msgs={len(q2.get("messages",[]))}',flush=True); open('/tmp/qwen-lastreq.json','w').write(json.dumps(q2))
                r=call('/v1/messages',q2)
                if r['status']==200: r['body']=json.dumps(rescue_tools(unscrub_response(json.loads(r['body'])),{t['name'] for t in q.get('tools',[])}))
                box['r']=r
            except Exception as e: box['e']=str(e)
        th=threading.Thread(target=work); th.start()
        if not stream:
            th.join(); r=box.get('r')
            return self._json(r['status'] if r else 502, json.loads(r['body']) if r else {'type':'error','error':{'type':'api_error','message':box.get('e','?')}})
        self.send_response(200); self.send_header('Content-Type','text/event-stream'); self.send_header('Cache-Control','no-cache'); self.send_header('Transfer-Encoding','chunked'); self.end_headers()
        mid='msg_'+secrets.token_hex(8)
        self._chunk(sse('message_start',{'type':'message_start','message':{'id':mid,'type':'message','role':'assistant','model':q.get('model','qwen'),'content':[],'stop_reason':None,'stop_sequence':None,'usage':{'input_tokens':0,'output_tokens':0}}}))
        try:
            while th.is_alive():
                th.join(8)
                if th.is_alive(): self._chunk(sse('ping',{'type':'ping'}))
            r=box.get('r')
            if not r or r['status']!=200: self._chunk(sse('error',{'type':'error','error':{'type':'api_error','message':(r or {}).get('body',box.get('e','?'))[:500]}}))
            else:
                for ev in synth(json.loads(r['body'])): self._chunk(ev)
            self.wfile.write(b'0\r\n\r\n'); self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError): pass
    def log_message(self,*a): pass
if __name__=='__main__': ThreadingHTTPServer(('127.0.0.1',PORT),H).serve_forever()
