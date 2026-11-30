import os,sys,socket,struct,time,json,subprocess,statistics,collections
sys.argv=[sys.argv[0],'m']+sys.argv[1:]
import netprobe as N
me=int(sys.argv[2]); RUN=N.RUN; REPO=N.REPO
sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); sock.bind(('0.0.0.0',51000))
mp=N.stun(sock); ip=subprocess.run(['curl','-s','ifconfig.me'],capture_output=True,text=True).stdout
cpu=subprocess.run("lscpu | grep 'Model name' | sed 's/.*: *//'",shell=True,capture_output=True,text=True).stdout.strip()
print('node',me,'udp',mp,'ip',ip,cpu,flush=True)
subprocess.run(['gh','issue','comment','1','--repo',REPO,'--body','MESH%s %d %s'%(RUN,me,N.enc(json.dumps({'udp':mp,'cpu':cpu})))],capture_output=True)
peers={}
def refresh():
    out=subprocess.run(['gh','issue','view','1','--repo',REPO,'--json','comments','-q','.comments[-60:][].body'],capture_output=True,text=True).stdout
    for l in out.splitlines():
        if l.startswith('MESH%s '%RUN):
            _,n,e=l.split(' ',2); n=int(n)
            if n!=me and n not in peers: peers[n]=json.loads(N.dec(e))
t0=time.time()
while time.time()-t0<240:
    refresh()
    if len(peers)>=7: break
    time.sleep(4)
print('peers',sorted(peers),flush=True)
rt=collections.defaultdict(list); sent={}; seq=0; sock.settimeout(0.02); t1=time.time(); last=0
while time.time()-t1<70:
    if time.time()-last>0.15:
        last=time.time(); seq+=1
        if int(last)%10==0 and len(peers)<7: refresh()
        for n,p in peers.items():
            sent[(n,seq)]=time.time()
            try: sock.sendto(b'p %d %d'%(me,seq),tuple(p['udp']))
            except Exception: pass
    try: d,a=sock.recvfrom(100)
    except socket.timeout: continue
    except Exception: continue
    t=d.split()
    if t[0]==b'p': sock.sendto(b'q %d %d'%(me,int(t[2])) if False else b'q %d %d %d'%(me,int(t[1]),int(t[2])),a)
    elif t[0]==b'q':
        n=int(t[1]); s=int(t[3]) if len(t)>3 else 0
        k=(n,s)
        if k in sent: rt[n].append((time.time()-sent[k])*1000)
res={n:(round(statistics.median(v),1),len(v)) for n,v in rt.items()}
print('MESH_RESULT',me,cpu,json.dumps(res),flush=True)
