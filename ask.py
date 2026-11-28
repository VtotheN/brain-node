# lado tuyo. BRAIN_REPO / BRAIN_ISSUE / BRAIN_KEY en el entorno.
import os, sys, time, json, secrets, datetime
from gb import gh, post, unpack, gather, complete, parts_list, newkey, derive
REPO,ISSUE,KEY=os.environ['BRAIN_REPO'],os.environ['BRAIN_ISSUE'],os.environ['BRAIN_KEY']; P=f'repos/{REPO}/issues/{ISSUE}'
iso=lambda t: datetime.datetime.fromtimestamp(t,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def alive(maxage=300):
    try: f=(gh(P)['body'] or '').split(); return f[0]=='BEAT' and time.time()-int(f[1])<maxage
    except Exception: return False
_s={'run':None,'pub':None}
def session():
    f=(gh(P)['body'] or '').split()
    if len(f)<4 or f[0]!='BEAT': raise RuntimeError('nodo dormido')
    if _s['run']!=f[2] or _s['pub']!=f[3]:
        pem,cpub=newkey(); cid=secrets.token_hex(4)
        gh('-X','POST',P+'/comments','-f',f'body=HELLO:{cid}:{cpub}:{f[2]}')
        _s.update(run=f[2],pub=f[3],cid=cid,K=derive(pem,f[3],KEY))
    return _s
def call(path,body,timeout=3600):
    s=session(); K=s['K']; rid=s['cid']+'.'+secrets.token_hex(4); t=time.time(); post(P,'REQ',rid,{'path':path,'body':body},K)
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
