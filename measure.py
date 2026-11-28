import os, time, json, sys
os.environ.update(BRAIN_REPO='VtotheN/brain-node',BRAIN_ISSUE=open('../.brain_issue').read().strip(),BRAIN_KEY=open('../.brain_key').read().strip())
from ask import chat, alive
t0=time.time()
while not alive(): 
    if time.time()-t0>2400: print('nodo no desperto en 40 min'); sys.exit(1)
    time.sleep(20)
print(f'nodo vivo tras {time.time()-t0:.0f}s',flush=True)
for p in ('Explica en tres frases que es un mixture of experts.','Escribe una funcion en Python que invierta una lista enlazada.'):
    t=time.time(); r=chat([{'role':'user','content':p}],max_tokens=160); w=time.time()-t
    tm=r.get('timings',{}); print(f"wall={w:.1f}s  tg={tm.get('predicted_per_second',0):.2f} t/s  pp={tm.get('prompt_per_second',0):.1f} t/s  tokens={tm.get('predicted_n')}",flush=True)
    print(r['choices'][0]['message']['content'][:300].replace('\n',' '),flush=True)
