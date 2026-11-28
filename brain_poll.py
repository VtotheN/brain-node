# corre DENTRO del runner: lee REQ cifrados del issue, los pasa al llama-server local, publica RES cifrados
import os, time, json, urllib.request
from gb import gh, enc, dec
REPO,ISSUE,KEY=os.environ['REPO'],os.environ['ISSUE'],os.environ['BRAIN_KEY']
LLAMA=os.environ.get('LLAMA','http://127.0.0.1:8080'); end=time.time()+float(os.environ.get('MAX_S',20700))
P=f'repos/{REPO}/issues/{ISSUE}'; seen=set(); beat=0
cs=gh(P+'/comments?per_page=100') or []
done={c['body'].split(':',2)[1] for c in cs if c['body'].startswith('RES:')}
seen|={c['id'] for c in cs if c['body'].startswith('REQ:') and c['body'].split(':',2)[1] in done}
while time.time()<end:
    try:
        if time.time()-beat>90: gh('-X','PATCH',P,'-f',f'body=BEAT {int(time.time())}'); beat=time.time()
        cs=gh(P+'/comments?per_page=100') or []
    except Exception as e: print('gh:',e,flush=True); time.sleep(10); continue
    for c in cs:
        b=c['body']
        if c['id'] in seen or not b.startswith('REQ:'): continue
        seen.add(c['id']); _,rid,blob=b.split(':',2)
        try: payload=json.loads(dec(blob,KEY))
        except Exception: continue
        try:
            r=urllib.request.Request(LLAMA+'/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
            out=urllib.request.urlopen(r,timeout=1800).read().decode()
        except Exception as e: out=json.dumps({'error':str(e)})
        gh('-X','POST',P+'/comments','-f',f'body=RES:{rid}:'+enc(out,KEY)); print('respondido',rid,flush=True)
    time.sleep(4)
