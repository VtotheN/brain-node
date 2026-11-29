# lado tuyo. BRAIN_REPO / BRAIN_ISSUE / BRAIN_KEY en el entorno.
import os, sys, time, json, secrets, datetime
from gb import gh, post, unpack, gather, complete, parts_list, newkey, derive
KEY=os.environ['BRAIN_KEY']; URL=os.environ.get('BRAIN_URL','').rstrip('/')   # BRAIN_URL = modo SIN GitHub (worker_http.py)
if not URL: REPO,ISSUE=os.environ['BRAIN_REPO'],os.environ['BRAIN_ISSUE']; P=f'repos/{REPO}/issues/{ISSUE}'
import urllib.request
def _http(path,body=None,timeout=60):
    r=urllib.request.Request(URL+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(r,timeout=timeout).read())
iso=lambda t: datetime.datetime.fromtimestamp(t,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def alive(maxage=300):
    if URL:
        try: return time.time()-_http('/pub',timeout=8)['ts']<maxage
        except Exception: return False
    try: f=(gh(P)['body'] or '').split(); return f[0]=='BEAT' and time.time()-int(f[1])<maxage
    except Exception: return False
_s={'run':None,'pub':None}
def session():
    if URL: f=['BEAT','0']+[str(v) for v in (lambda d:(d['run'],d['pub']))(_http('/pub'))]
    else: f=(gh(P)['body'] or '').split()
    if len(f)<4 or f[0]!='BEAT': raise RuntimeError('nodo dormido')
    if _s['run']!=f[2] or _s['pub']!=f[3]:
        pem,cpub=newkey(); cid=secrets.token_hex(4)
        if URL: _http('/hello',{'cid':cid,'cpub':cpub})
        else: gh('-X','POST',P+'/comments','-f',f'body=HELLO:{cid}:{cpub}:{f[2]}')
        _s.update(run=f[2],pub=f[3],cid=cid,K=derive(pem,f[3],KEY))
    return _s
def call(path,body,timeout=3600):
    s=session(); K=s['K']
    if URL:
        from gb import pack
        return unpack(_http('/req',{'cid':s['cid'],'blob':pack({'path':path,'body':body},K)},timeout=timeout)['blob'],K)
    rid=s['cid']+'.'+secrets.token_hex(4); t=time.time(); post(P,'REQ',rid,{'path':path,'body':body},K)
    while time.time()-t<timeout:
        time.sleep(3)
        cs=gh(P+'/comments?per_page=100&since='+iso(t-120)) or []
        d=gather(cs,'RES').get(rid)
        if d and complete(d): return unpack(parts_list(d),K)
    raise TimeoutError('sin respuesta')
def chat(messages,max_tokens=512,timeout=1200):
    r=call('/v1/chat/completions',{'messages':messages,'max_tokens':max_tokens},timeout)
    return json.loads(r['body'])
if __name__=='__main__':
    print(chat([{'role':'user','content':' '.join(sys.argv[1:])}])['choices'][0]['message']['content'])
