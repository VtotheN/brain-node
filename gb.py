import os, json, subprocess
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
