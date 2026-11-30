import os,sys,socket,struct,time,json,subprocess,threading,statistics
role=sys.argv[1]
def stun(sock):
    req=struct.pack('!HHI12s',0x0001,0,0x2112A442,os.urandom(12))
    for host in ('stun.l.google.com','stun.cloudflare.com'):
        try:
            sock.sendto(req,(socket.gethostbyname(host),19302 if 'google' in host else 3478)); sock.settimeout(3)
            d,_=sock.recvfrom(2048); i=20
            while i<len(d):
                t,l=struct.unpack('!HH',d[i:i+4])
                if t==0x0020:
                    port=struct.unpack('!H',d[i+6:i+8])[0]^0x2112; ip=socket.inet_ntoa(bytes(a^b for a,b in zip(d[i+8:i+12],struct.pack('!I',0x2112A442))))
                    return ip,port
                i+=4+l+(-l%4)
        except Exception as e: print('stun',host,e)
    return None
def tcp_rtt(host,port,n=20):
    c=socket.create_connection((host,port),timeout=30); c.settimeout(10); r=[]
    for _ in range(n):
        t=time.time(); c.sendall(b'x'); c.recv(1); r.append((time.time()-t)*1000); time.sleep(0.05)
    c.close(); return round(statistics.median(r),1),round(min(r),1),round(max(r),1)
def echo_server(port):
    s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.bind(('127.0.0.1',port)); s.listen(8)
    def h(c):
        try:
            while True:
                d=c.recv(4096)
                if not d: break
                c.sendall(d)
        except: pass
    while True:
        c,_=s.accept(); threading.Thread(target=h,args=(c,),daemon=True).start()
def punch(sock,peer,secs=20):
    sock.settimeout(0.05); rtts=[]; got=0; t0=time.time(); seq=0; sent={}
    while time.time()-t0<secs:
        seq+=1; sent[seq]=time.time()
        try: sock.sendto(b'ping %d'%seq,peer)
        except Exception as e: pass
        t1=time.time()
        while time.time()-t1<0.1:
            try: d,a=sock.recvfrom(100)
            except socket.timeout: continue
            except Exception: break
            if d.startswith(b'ping'): sock.sendto(b'pong'+d[4:],a)
            elif d.startswith(b'pong'):
                k=int(d[5:]); 
                if k in sent: rtts.append((time.time()-sent[k])*1000); got+=1
    return got,(round(statistics.median(rtts),1) if rtts else None)

RUN=os.environ['GITHUB_RUN_ID']; REPO=os.environ['REPO']; BK=os.environ['BK']
def enc(s): return subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-a','-A','-pass','env:BK'],input=s.encode(),capture_output=True,env=os.environ).stdout.decode()
def dec(s): return subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-a','-A','-pass','env:BK'],input=s.encode(),capture_output=True,env=os.environ).stdout.decode()
def post(kind,obj): subprocess.run(['gh','issue','comment','1','--repo',REPO,'--body','NET%s %s %s'%(RUN,kind,enc(json.dumps(obj)))],capture_output=True)
def peer(kind,timeout=300):
    t0=time.time()
    while time.time()-t0<timeout:
        out=subprocess.run(['gh','issue','view','1','--repo',REPO,'--json','comments','-q','.comments[-40:][].body'],capture_output=True,text=True).stdout
        for l in out.splitlines():
            if l.startswith('NET%s %s '%(RUN,kind)): return json.loads(dec(l.split(' ',2)[2]))
        time.sleep(4)
def grab(path,pat,secs=40):
    t0=time.time()
    import re
    while time.time()-t0<secs:
        try: m=re.search(pat,open(path).read())
        except FileNotFoundError: m=None
        if m: return m.group(0)
        time.sleep(1)
if __name__=='__main__':
    other='b' if role=='a' else 'a'
    threading.Thread(target=echo_server,args=(9000,),daemon=True).start()
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); sock.bind(('0.0.0.0',51000))
    me={'udp':stun(sock)}; print(role,'mapped udp',me['udp'],flush=True)
    if role=='a':
        subprocess.Popen('./bore local 9000 --to bore.pub >bore.log 2>&1',shell=True)
        subprocess.Popen('websocat -b --exit-on-eof ws-l:127.0.0.1:9001 tcp:127.0.0.1:9000 >ws.log 2>&1',shell=True)
        time.sleep(1)
        subprocess.Popen('cloudflared tunnel --url http://127.0.0.1:9001 --no-autoupdate >cf.log 2>&1',shell=True)
        me['bore']=grab('bore.log',r'bore\.pub:\d+'); me['cf']=grab('cf.log',r'[a-z0-9-]+\.trycloudflare\.com',60)
        print('a tunnels',me,flush=True)
    post(role,me)
    p=peer(other); print(role,'peer',{k:v for k,v in p.items()},flush=True)
    res={}
    def pj():
        res['udp_direct']=punch(sock,tuple(p['udp']),100)
    th=threading.Thread(target=pj); th.start()
    if role=='b':
        try: res['bore_rtt_ms(med,min,max)']=tcp_rtt(*p['bore'].split(':')[:1],int(p['bore'].split(':')[1]))
        except Exception as e: res['bore']=str(e)
        try:
            subprocess.Popen('websocat -b tcp-l:127.0.0.1:9002 wss://%s >ws2.log 2>&1'%p['cf'],shell=True); time.sleep(3)
            res['cloudflare_ws_rtt_ms(med,min,max)']=tcp_rtt('127.0.0.1',9002)
        except Exception as e: res['cf']=str(e)
    th.join()
    print(role,'RESULT',json.dumps(res),flush=True)
    post('done'+role,{'ok':1}); peer('done'+other,120)
