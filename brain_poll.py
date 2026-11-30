# corre DENTRO del runner: atiende pedidos cifrados del issue con el llama-server local. Relevo automatico entre runs.
import os, sys, time, json, subprocess, urllib.request, urllib.error, datetime
from gb import gh, post, unpack, gather, complete, parts_list, newkey, derive
REPO,ISSUE,KEY=os.environ['REPO'],os.environ['ISSUE'],os.environ['BRAIN_KEY']
LLAMA=os.environ.get('LLAMA','http://127.0.0.1:8080'); ME=int(os.environ.get('GITHUB_RUN_ID','0')); T0=time.time()
MAX_S=float(os.environ.get('MAX_S',20400)); RELAUNCH_AT=float(os.environ.get('RELAUNCH_AT',MAX_S-1500))
P=f'repos/{REPO}/issues/{ISSUE}'; handled=set(); beat=0; launched=False; maint=0
RPEM,RPUB=newkey(); sessions={}
def iso(t): return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def age(c): return time.time()-datetime.datetime.fromisoformat(c['created_at'].replace('Z','+00:00')).timestamp()
def owner():
    b=(gh(P) or {}).get('body') or ''; f=b.split()
    try: return int(f[2]),time.time()-int(f[1])
    except Exception: return 0,1e9
def serve(rid,d,K):
    try: req=unpack(parts_list(d),K)
    except Exception: return
    try:
        r=urllib.request.Request(LLAMA+req['path'],data=json.dumps(req['body']).encode(),headers={'Content-Type':'application/json'})
        try: resp=urllib.request.urlopen(r,timeout=3600); out={'status':resp.status,'body':resp.read().decode()}
        except urllib.error.HTTPError as e: out={'status':e.code,'body':e.read().decode()}
    except Exception as e: out={'status':502,'body':json.dumps({'error':str(e)})}
    post(P,'RES',rid,out,K); print('respondido',rid,out['status'],flush=True)
while time.time()-T0<MAX_S:
    try:
        o,oage=owner()
        if o>ME and oage<240: print('relevo: otro nodo (run %d) es el dueno, salgo'%o,flush=True); sys.exit(0)
        if time.time()-beat>90: gh('-X','PATCH',P,'-f',f'body=BEAT {int(time.time())} {ME} {RPUB}'); beat=time.time()
        if not launched and time.time()-T0>RELAUNCH_AT:
            subprocess.run(['gh','workflow','run','brain.yml','--repo',REPO,'-f',f'issue={ISSUE}']); launched=True; print('relanzado el siguiente nodo',flush=True)
        cs=gh(P+'/comments?per_page=100&since='+iso(time.time()-3600)) or []
    except SystemExit: raise
    except Exception as e: print('gh:',e,flush=True); time.sleep(10); continue
    for c in cs:
        h=c['body'].split(':')
        if h[0]=='HELLO' and len(h)==4 and h[3]==str(ME) and h[1] not in sessions:
            try: sessions[h[1]]=derive(RPEM,h[2],KEY)
            except Exception as e: print('hello invalido',e,flush=True)
    res=gather(cs,'RES'); req=gather(cs,'REQ')
    pend=[(rid,d) for rid,d in req.items() if rid not in handled and rid not in res and complete(d) and sessions.get(rid.split('.')[0])]
    last={}
    for rid,d in pend: last[rid.split('.')[0]]=rid
    for rid,d in pend:
        K=sessions[rid.split('.')[0]]
        if last[rid.split('.')[0]]!=rid: handled.add(rid); print('descartado pedido huerfano',rid,flush=True); continue
        handled.add(rid); serve(rid,d,K)
    if time.time()-maint>300:
        maint=time.time()
        for c in cs:
            if age(c)>1200 and c['body'][:4] in ('REQ:','RES:') or c['body'][:6]=='HELLO:':
                try: gh('-X','DELETE',f'repos/{REPO}/issues/comments/{c["id"]}')
                except Exception: pass
    time.sleep(3)
print('fin de vida; el relevo ya esta en marcha' if launched else 'fin sin relevo',flush=True)
