#!/usr/bin/env python3
# chat interactivo con tu nodo: python3 chat.py   (lee ../.brain_key y ../.brain_issue)
import os, sys, time
os.environ.setdefault('BRAIN_REPO','VtotheN/brain-node')
os.environ.setdefault('BRAIN_ISSUE',open(os.path.join(os.path.dirname(__file__),'../.brain_issue')).read().strip())
os.environ.setdefault('BRAIN_KEY',open(os.path.join(os.path.dirname(__file__),'../.brain_key')).read().strip())
from ask import chat, alive
if not alive(): print('nodo dormido: gh workflow run brain.yml --repo VtotheN/brain-node -f issue=1'); sys.exit(1)
h=[]
while True:
    try: q=input('\ntu> ')
    except EOFError: break
    h.append({'role':'user','content':q}); t=time.time(); r=chat(h,max_tokens=int(os.environ.get('MAXTOK',600)))
    a=r['choices'][0]['message']['content']; h.append({'role':'assistant','content':a}); tm=r.get('timings',{})
    print(f"\n{a}\n[{time.time()-t:.0f}s | {tm.get('predicted_per_second',0):.1f} t/s | pp {tm.get('prompt_per_second',0):.0f} t/s]")
