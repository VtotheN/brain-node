# lado tuyo: manda pedidos cifrados por el issue. Uso: BRAIN_REPO=usuario/repo BRAIN_ISSUE=1 BRAIN_KEY=... python3 ask.py "pregunta"
import os, sys, time, json, secrets
from gb import gh, enc, dec
REPO,ISSUE,KEY=os.environ['BRAIN_REPO'],os.environ['BRAIN_ISSUE'],os.environ['BRAIN_KEY']; P=f'repos/{REPO}/issues/{ISSUE}'
def alive(maxage=300):
    try: b=gh(P)['body'] or ''; return b.startswith('BEAT ') and time.time()-int(b.split()[1])<maxage
    except Exception: return False
def chat(messages,max_tokens=512,timeout=1200):
    rid=secrets.token_hex(4)
    gh('-X','POST',P+'/comments','-f',f'body=REQ:{rid}:'+enc(json.dumps({'messages':messages,'max_tokens':max_tokens}),KEY))
    t=time.time()
    while time.time()-t<timeout:
        for c in gh(P+'/comments?per_page=100') or []:
            if c['body'].startswith(f'RES:{rid}:'): return json.loads(dec(c['body'].split(':',2)[2],KEY))
        time.sleep(3)
    raise TimeoutError('sin respuesta')
if __name__=='__main__':
    print(chat([{'role':'user','content':' '.join(sys.argv[1:])}])['choices'][0]['message']['content'])
