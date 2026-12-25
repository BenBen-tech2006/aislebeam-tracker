"""Ráp clip: tính mốc thời gian theo lời đọc, dựng khung (comp.cjs), trộn tiếng, xuất MP4.
build.py plan VOICE_DIR FRAMES_DIR | audio VOICE_DIR | mux OUT"""
import json,sys,os,wave,glob,subprocess,numpy as np
H=os.path.dirname(os.path.abspath(__file__));W=os.environ.get('WORK','/home/user/out');os.makedirs(W,exist_ok=True)
N=json.load(open(H+'/../src/narr.json'))
# cảnh: độ dài tối thiểu (s), trễ trước câu đầu, thư mục khung, ngắt/mờ
SC=[('s0',8,2.8),('s1',9.4,.5),('se',9,.4),('s2',12.6,.4),('s3a',4.2,.25),('s3n',6.3,.3),('s3b',11.2,.7),('s3c',4.6,.5),('s3d',7.6,.3),('s4a',9.7,.3),('s4b',6.4,.3),('s4c',4.7,.3),('s4d',6.2,.3),('s5a',8,.4),('s5',13.4,.4),('s6',11,.4),('s8',9.4,.4),('s7',30,.5)]
MV={'se':('s1',150,288),'s5a':('s4b',60,200),'s5':('s4b',60,200),'s8':('s3c',10,110),'s7':('s1',150,288)}   # nền mờ chuyển động
FIRST={'s0','s1','se','s2','s3a','s4a','s5a','s6','s8','s7'};LAST={'s0','s1','se','s2','s3d','s4d','s5','s6','s8','s7'};GAP=.45
def dur(p):
    with wave.open(p) as w:return w.getnframes()/w.getframerate()
def trim(p):
    """Cắt lặng đầu/cuối, trả mảng float và tần số."""
    with wave.open(p) as w:sr=w.getframerate();a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768;a=a[::w.getnchannels()]
    k=np.flatnonzero(np.abs(a)>.012);i,j=max(0,k[0]-int(.04*sr)),min(len(a),k[-1]+int(.12*sr));return a[i:j],sr
if sys.argv[1]=='plan':
    V,F=sys.argv[2:4];t=0;pe=-9;sc=[];cue={};subs=[]
    for s,mn,lead in SC:
        c=max(t+lead,pe+.3) # lời cảnh trước được phép tràn nhẹ sang cảnh sau
        for i,q,txt,_ in N:
            if q!=s:continue
            c+={'n7c':.3,'n7e':.7,'n7f':1.6}.get(i,0) # nghỉ thêm để đọc bảng
            a,sr=trim(f'{V}/{i}.wav');d=len(a)/sr;cue[i]=c
            # phụ đề dài tách theo câu, chia thời gian theo số chữ
            import re
            P=re.split(r'(?<=[.!?])\s+(?=[A-ZĐÂÊÔƠƯÁÀẢÃẠ])',txt);P2=[]
            for p in P:
                if len(p)>78 and ', ' in p:
                    m=min((k for k in range(len(p)) if p[k:k+2]==', '),key=lambda k:abs(k-len(p)/2));P2+=[p[:m+1],p[m+1:].strip()]
                else:P2.append(p)
            L=sum(map(len,P2));u=c
            for p in P2:e=u+d*len(p)/L;subs.append([round(u,3),round(e,3),p]);u=e
            c+=d+GAP;pe=c-GAP
        n=len(glob.glob(f'{F}/{s}/*.jpg'));d=round(min(mn,n/24)*24)/24 if s[:2] in('s0','s1','s3','s4') else round(max(mn,c-GAP+(2.6 if s=='s7' else .45)-t)*24)/24 # cảnh Blender không kéo dài
        o=dict(id=s,t0=round(t*24)/24,d=d,first=s in FIRST,last=s in LAST)
        if s in MV:o.update(dir=MV[s][0],mv=MV[s][1:])
        else:o.update(dir=s,n=n)
        print(s,round(t,2),d,'khung',n,'cần',round(d*24),'lời tới',round(c-GAP-t,2));sc.append(o);t+=d
    json.dump(dict(scenes=sc,cue=cue,subs=subs,total=t),open(W+'/tl.json','w'),ensure_ascii=False);print('tổng',t)
if sys.argv[1]=='audio':
    V=sys.argv[2];tl=json.load(open(W+'/tl.json'));sr=48000;n=int(tl['total']*sr)+sr;v=np.zeros(n,np.float32)
    for i,c in tl['cue'].items():
        a,r=trim(f'{V}/{i}.wav');assert r==sr,r
        a=a*(10**(-20/20)/np.sqrt(np.mean(a[np.abs(a)>.02]**2)));f=int(.01*sr);a[:f]*=np.linspace(0,1,f);a[-f:]*=np.linspace(1,0,f);k=int(c*sr);v[k:k+len(a)]+=a
    # nhạc nền tự tổng hợp (không dùng nhạc có bản quyền): hợp âm đệm + gảy nhẹ, 84 bpm
    rng=np.random.default_rng(2);t=np.arange(n)/sr;m=np.zeros((n,2),np.float32);bar=60/84*4
    CH=[(45,52,57,60,64),(41,48,53,57,60),(48,55,60,64,67),(43,50,55,59,62)];hz=lambda p:440*2**((p-69)/12)
    seg=int((bar+1.2)*sr);tt=np.arange(seg)/sr;env=np.clip(tt/.9,0,1)*np.clip((bar+1.2-tt)/1.2,0,1)
    for b in range(int(tl['total']/bar)+1):
        k=int(b*bar*sr);C=CH[b%4]
        for j,p in enumerate(C):
            for ch in(0,1):
                w=np.zeros(seg,np.float32)
                for h,g in((1,1),(2,.32),(3,.1)):w+=g*np.sin(2*np.pi*hz(p)*h*(1+(.0009 if ch else -.0009)*(j%2*2-1))*tt+rng.random()*6)
                e=min(n,k+seg);m[k:e,ch]+=(w*env)[:e-k]*(.05 if j else .075)
        if b>=0:
            for q in range(8):
                p=C[[1,3,4,2,3,4,2,3][q]]+12;d=int(1.1*sr);x=np.arange(d)/sr;g=np.sin(2*np.pi*hz(p)*x+.6*np.sin(2*np.pi*hz(p)*2*x)*np.exp(-x*9))*np.exp(-x*4.2)*np.clip(x/.004,0,1)*.045;s0=k+int(q*bar/8*sr)
                if s0>=n:break
                e=min(n,s0+d);pan=.35+.3*(q%2);m[s0:e,0]+=g[:e-s0]*(1-pan);m[s0:e,1]+=g[:e-s0]*pan
    # nhạc mở đầu: to hơn lúc chưa có lời, thêm tiếng chuông khi bộ phát ghép xong (tự tổng hợp)
    m*=(1+.35*np.clip((3.4-t)/1.2,0,1))[:,None].astype(np.float32)
    for a,p in((4.62,69),(4.72,76),(4.82,81),(4.95,88)):
        k=int(a*sr);d=int(2.6*sr);x=np.arange(d)/sr;g=(np.sin(2*np.pi*hz(p)*x)+.35*np.sin(2*np.pi*hz(p)*2.76*x)*np.exp(-x*5))*np.exp(-x*2.2)*np.clip(x/.004,0,1)*.05;m[k:k+d,0]+=g;m[k:k+d,1]+=g
    # tiếng động nhẹ theo cảnh
    T0={s['id']:s['t0'] for s in tl['scenes']};fx=np.zeros(n,np.float32)
    def whoosh(at,d=.8,g=.06):
        k=int(at*sr);L=int(d*sr);x=rng.normal(size=L).astype(np.float32);c=np.cumsum(x);y=c-np.convolve(c,np.ones(220)/220,'same');y/=np.abs(y).max();fx[k:k+L]+=y*np.sin(np.pi*np.linspace(0,1,L))**2*g
    def tone(at,f0,f1,d=.35,g=.07):
        k=int(at*sr);L=int(d*sr);x=np.linspace(0,1,L);fx[k:k+L]+=np.sin(2*np.pi*np.cumsum(f0+(f1-f0)*x)/sr)*np.exp(-4*x)*np.clip(x*40,0,1)*g
    whoosh(.9,2.6,.05);whoosh(2.7,1.7,.08);tone(4.35,150,70,.5,.16);tone(5.2,440,880,.6,.04)
    for q in(5,5.38,5.76):tone(T0['s1']+q,620,420,.28,.08)
    whoosh(T0['s3b']+5.5,1.2,.09);tone(T0['s3b']+5.7,440,880,.6,.06);whoosh(T0['s3n']+2.6,1,.06);tone(T0['s3d']+3.9,880,440,.5,.05);whoosh(T0['s4a']+4.6,2.2,.06)
    for i in range(7):tone(T0['s4d']+.8+.55*i,520*2**(i/12*2),520*2**(i/12*2),.3,.035)
    for s in tl['scenes']:
        if s['first'] and s['t0']>0:whoosh(s['t0']-.25,.6,.035)
    e=np.convolve(np.abs(v[::48]),np.ones(400)/400,'same');duck=1-.62*np.clip(e/.03,0,1);duck=np.interp(np.arange(n),np.arange(len(duck))*48,duck)
    g=np.clip(t/1.5,0,1)*np.clip((tl['total']-t)/2.5,0,1)
    o=np.stack([v,v],1)+(m*.55*duck[:,None]+fx[:,None])*g[:,None];o=np.tanh(o*1.1)/1.1;o=o[:int(tl['total']*sr)]
    with wave.open(W+'/mix.wav','wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(sr);w.writeframes((np.clip(o,-1,1)*32767).astype(np.int16).tobytes())
    f=lambda x:'%02d:%02d:%02d,%03d'%(x//3600,x//60%60,x%60,round(x%1*1000)%1000)
    open(W+'/clip.srt','w').write('\n'.join(f'{i+1}\n{f(a)} --> {f(b)}\n{s}\n' for i,(a,b,s) in enumerate(tl['subs'])))
if sys.argv[1]=='mux':
    P=sorted(glob.glob(W+'/part*.mp4'));open(W+'/l.txt','w').write(''.join(f"file '{p}'\n" for p in P))
    subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',W+'/l.txt','-i',W+'/mix.wav','-c:v','copy','-af','loudnorm=I=-16:TP=-1.5:LRA=9','-ar','48000','-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest',sys.argv[2]],check=True)
