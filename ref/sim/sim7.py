# v7 (09/12/2026): mảng BIÊN ĐỘ ĐỀU, suy hao mạch giả định LOSS = 4.5 dB.
# Đã thay bằng sim8.py (T-014, taper B π-pad, tổng ≈ 5.4 dB) – xem ref/README.md, mục "v7 so với sim8".
# Suy hao Butler FR4 full-wave hiện là 3.5–3.9 dB ⇒ tổng 6.9–7.3 dB, cao hơn 4.5 dB ở đây: chạy sim8.py --loss 6.4.
import numpy as np, pickle, warnings, time; warnings.filterwarnings('ignore')
t0=time.time()
import rt, ana
from ana import fspl, frame, local, g_ceil, L_RACKREF, L_FLOOR
P=ana.P; inrack=ana.inrack; res=ana.res
c=3e8; f=3.8e9; lam=c/f; k=2*np.pi/lam
DH=37.5e-3; DV=45e-3; NC=8; LOSS=4.5   # v7, biên độ đều; KHÔNG còn là số hiện hành (xem đầu file)
m_=~inrack; aisle=m_&(P[:,1]>5)&(P[:,1]<33); AIDX=np.where(aisle)[0]
X3=(11.35,29.35,47.35); X4=(11.35,24.85,38.35,51.85)
for x in set(X3+X4): res[f'c{x}']=rt.trace((x,19,9.5))
for x in X3: res[f'w{x}']=rt.trace((x,0.3,9.5))
print('traced',time.time()-t0)
def pmap(node,gainfn,PT,LP):
    tot=np.zeros(len(P))
    for p in res[node]:
        v=p['valid']
        if not v.any(): continue
        loss=fspl(p['L'][v])+p['nrk']*L_RACKREF+p['nfl']*L_FLOOR+p['pen'][v]*LP
        tot[v]+=10**((PT+gainfn(p['dir'][v])-loss)/10)
    return tot
def g_arr(d,fr,sin_s):
    ph,th,yl,zl=local(d,fr)
    ge=6-np.minimum(12*(ph/70)**2+12*(th/70)**2,25)
    m=np.arange(NC); psi=-k*DH*m*sin_s
    AFh=np.abs(np.exp(1j*(k*DH*np.outer(yl,m)+psi)).sum(1))**2/NC
    AFv=np.abs(1+np.exp(1j*k*DV*zl))**2/2
    return ge+10*np.log10(AFh+1e-9)+10*np.log10(AFv+1e-9)
BT_SIN=np.array([s*(2*i-1)*np.pi/8/(k*DH) for i in (1,2,3,4) for s in (1,-1)])
FRW=frame(90,25)
NOISE_DL=10**((-174+80+9)/10)
def rate(s): return np.minimum(0.6*np.log2(1+10**(s/10)),5.5)*100*0.75
def omni_sinr(xs,LP):
    M=np.stack([pmap(f'c{x}',g_ceil,20,LP) for x in xs]); S=M.max(0); I=M.sum(0)-S
    return 10*np.log10(S/(I+NOISE_DL)), M
def beam_cov(BM,seed=0):
    rng=np.random.default_rng(seed)
    best=np.stack([bm.max(0) for bm in BM]); srv=best.argmax(0); s=best.max(0); bidx=[bm.argmax(0) for bm in BM]
    I=np.zeros(len(P))
    for j,bm in enumerate(BM):
        area=np.where((srv==j)&aisle)[0]; dr=rng.choice(area,40)
        I+=np.where(srv!=j,np.mean([bm[bidx[j][d]] for d in dr],0),0)
    return 10*np.log10(s/(I+NOISE_DL)), srv, bidx
OUT={}
for LP in (8,12,18):
    sA3,MA3=omni_sinr(X3,LP); sA4,_=omni_sinr(X4,LP)
    W3=[np.stack([pmap(f'w{x}',lambda d,s=s:g_arr(d,FRW,s),20-LOSS,LP) for s in BT_SIN]) for x in X3]
    sW3,srv,bidx=beam_cov(W3)
    for nm,s in [('A3',sA3),('W3',sW3),('A4',sA4)]:
        a=s[aisle]; OUT[(nm,LP)]=s
        print(f'LP{LP} {nm}: cov10={np.mean(a>10)*100:5.1f}% p5={np.percentile(a,5):5.1f} med={np.median(a):5.1f} t5={np.percentile(rate(a),5):6.1f}')
    if LP==12:
        OUT['W3maps']=W3; OUT['srv']=srv; OUT['bidx']=bidx
        # uplink
        A3u=np.stack([pmap(f'c{x}',g_ceil,23,LP) for x in X3]).max(0)
        W3u=np.stack([np.stack([pmap(f'w{x}',lambda d,s=s:g_arr(d,FRW,s),23,LP) for s in BT_SIN]).max(0) for x in X3]).max(0)
        for nm,mp,nf in [('UL A3',A3u,5),('UL W3',W3u,9.5)]:
            a=(10*np.log10(mp)-(-174+73+nf))[aisle]; print(f'{nm}: p5={np.percentile(a,5):5.1f} med={np.median(a):5.1f}')
pickle.dump(OUT,open('sim7.pkl','wb'))
print('done',time.time()-t0)
