import os, json, subprocess, gzip, base64, hashlib, tempfile
def gh(*a):
    r=subprocess.run(['gh','api',*a],capture_output=True,text=True)
    if r.returncode: raise RuntimeError(r.stderr[:300])
    return json.loads(r.stdout) if r.stdout.strip() else None
def _ossl(args,s,key):
    r=subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-a','-A','-pass','env:GB_K']+args,input=s.encode(),capture_output=True,env={**os.environ,'GB_K':key})
    if r.returncode: raise ValueError('crypto')
    return r.stdout.decode()
enc=lambda s,k:_ossl([],s,k)
dec=lambda s,k:_ossl(['-d'],s,k)
CH=58000   # limite de un comentario: 65536
def pack(obj,key):
    blob=enc(base64.b64encode(gzip.compress(json.dumps(obj).encode())).decode(),key)
    return [blob[i:i+CH] for i in range(0,len(blob),CH)] or ['']
def unpack(parts,key): return json.loads(gzip.decompress(base64.b64decode(dec(''.join(parts),key))))
def post(P,kind,rid,obj,key):
    ps=pack(obj,key)
    for i,p in enumerate(ps): gh('-X','POST',P+'/comments','-f',f'body={kind}:{rid}:{i}/{len(ps)}:{p}')
def parse(body):
    try: k,rid,pos,chunk=body.split(':',3); i,n=pos.split('/'); return k,rid,int(i),int(n),chunk
    except Exception: return None
def gather(comments,kind):
    """{rid: {'n':n,'parts':{i:chunk},'ids':[...]}} solo de ese kind"""
    out={}
    for c in comments:
        p=parse(c['body'])
        if not p or p[0]!=kind: continue
        d=out.setdefault(p[1],{'n':p[3],'parts':{},'ids':[]}); d['parts'][p[2]]=p[4]; d['ids'].append(c['id'])
    return out
def complete(d): return len(d['parts'])==d['n']
def parts_list(d): return [d['parts'][i] for i in range(d['n'])]

# --- secreto hacia adelante: X25519 efimero por sesion, mezclado con la clave maestra ---
def _run(cmd,inp=None):
    r=subprocess.run(cmd,input=inp,capture_output=True)
    if r.returncode: raise ValueError('openssl: '+r.stderr.decode()[:200])
    return r.stdout
def newkey():
    pem=_run(['openssl','genpkey','-algorithm','X25519']); pub=_run(['openssl','pkey','-pubout','-outform','DER'],pem)
    return pem, base64.b64encode(pub).decode()
def derive(pem,peer_b64,master):
    with tempfile.TemporaryDirectory() as d:
        kp,pp=os.path.join(d,'k'),os.path.join(d,'p'); open(kp,'wb').write(pem); open(pp,'wb').write(base64.b64decode(peer_b64))
        sh=_run(['openssl','pkeyutl','-derive','-inkey',kp,'-peerkey',pp,'-peerform','DER'])
    return hashlib.sha256(sh+master.encode()).hexdigest()
