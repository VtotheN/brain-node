"""Depurador: reemplaza secretos/identificadores por marcadores ANTES de salir de tu Mac, y los restaura en la respuesta.
El mapa vive solo en ~/.qwen-scrub.json (0600). El nodo remoto nunca ve el original."""
import os, re, json, getpass
MAP=os.path.expanduser('~/.qwen-scrub.json')
WORDS=set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'bip39_en.txt')).read().split())
USER=getpass.getuser(); HOME=os.path.expanduser('~')
EXTRA=[l.strip() for l in open(os.path.expanduser('~/.qwen-blocklist')).read().splitlines() if l.strip()] if os.path.exists(os.path.expanduser('~/.qwen-blocklist')) else []
RULES=[  # (tipo, regex) en orden: lo mas especifico primero
 ('PRIVKEY',r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----'),
 ('APIKEY',r'\b(?:sk-[A-Za-z0-9_\-]{20,}|sk-ant-[A-Za-z0-9_\-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{35}|xox[baprs]-[A-Za-z0-9\-]{10,}|hf_[A-Za-z0-9]{30,}|eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})'),
 ('CRED',r'(?i)(?:password|passwd|secret|token|api[_-]?key|authorization)\s*[:=]\s*["\']?[^\s"\']{8,}'),
 ('SECRET',r'\b(?:0x)?[0-9a-fA-F]{64}\b'),
 ('SECRET',r'\b[1-9A-HJ-NP-Za-km-z]{64,90}\b'),
 ('ADDR',r'\b0x[0-9a-fA-F]{40}\b'),
 ('ADDR',r'\b[1-9A-HJ-NP-Za-km-z]{32,44}\b'),
 ('EMAIL',r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b'),
 ('IP',r'\b(?!127\.0\.0\.1\b|0\.0\.0\.0\b)(?:\d{1,3}\.){3}\d{1,3}\b'),
 ('HOME',re.escape(HOME)),
]
def _load():
    try: return json.load(open(MAP))
    except Exception: return {'n':0,'fwd':{},'rev':{}}
def _save(m):
    fd=os.open(MAP,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600); os.write(fd,json.dumps(m).encode()); os.close(fd)
def _ph(m,kind,val):
    if val in m['fwd']: return m['fwd'][val]
    m['n']+=1; p=f'<{kind}_{m["n"]}>'; m['fwd'][val]=p; m['rev'][p]=val; return p
def _mnemonics(text,m):
    toks=list(re.finditer(r'[a-z]+',text)); out=[]; i=0
    while i<len(toks):
        j=i
        while j<len(toks) and toks[j].group() in WORDS and (j==i or text[toks[j-1].end():toks[j].start()]==' '): j+=1
        if j-i>=12: out.append((toks[i].start(),toks[j-1].end())); i=j
        else: i+=1
    for a,b in reversed(out): text=text[:a]+_ph(m,'SEED',text[a:b])+text[b:]
    return text
def scrub_text(t,m,stats):
    if not isinstance(t,str) or not t: return t
    n0=m['n']; before=t
    t=_mnemonics(t,m)
    for kind,rx in RULES:
        t=re.sub(rx,lambda mo:_ph(m,kind,mo.group()),t,flags=re.S)
    for w in EXTRA: t=re.sub(re.escape(w),lambda mo:_ph(m,'TERM',mo.group()),t,flags=re.I)
    if USER and len(USER)>2: t=re.sub(r'(?<=/Users/)'+re.escape(USER)+r'\b',lambda mo:_ph(m,'USER',mo.group()),t)
    if t!=before: stats['n']+=len(re.findall(r'<[A-Z]+_\d+>',t))-len(re.findall(r'<[A-Z]+_\d+>',before))
    return t
def _walk(o,f):
    if isinstance(o,str): return f(o)
    if isinstance(o,list): return [_walk(x,f) for x in o]
    if isinstance(o,dict): return {k:(_walk(v,f) if k not in ('type','id','name','role','model','media_type','tool_use_id') else v) for k,v in o.items()}
    return o
def scrub_request(q):
    m=_load(); st={'n':0}; q=_walk(q,lambda s:scrub_text(s,m,st)); _save(m); return q,st['n']
PH=re.compile(r'[<\[\(]?\b((?:PRIVKEY|APIKEY|CRED|SECRET|ADDR|EMAIL|IP|HOME|SEED|TERM|USER)_\d+)\b[>\]\)]?')   # tolera <X_1>, [X_1], (X_1), X_1
def unscrub_text(t,m): return PH.sub(lambda mo:m['rev'].get('<'+mo.group(1)+'>',mo.group()),t) if isinstance(t,str) else t
def unscrub_response(r):
    m=_load(); return _walk(r,lambda s:unscrub_text(s,m))
