# T-014: chạy lại ray tracing với taper B (pi-pad -1.9 dB ở cột 1,2,7,8)
import numpy as np, pickle, warnings, time, sys, argparse; warnings.filterwarnings('ignore')
# Mặc định giống bản chạy 11/12: LOSS = 4.5 dB (mạch v7) + ~0.9 dB do π-pad đã nằm trong AF ⇒ tổng ≈ 5.4 dB.
# Độ nhạy theo suy hao Butler thực tế: python sim8.py --loss 6.4  (tổng ≈ 7.3 dB, Butler FR4 full-wave v2c xấu nhất)
_ap=argparse.ArgumentParser(); _ap.add_argument('--loss',type=float,default=4.5,help='suy hao mạch trước anten (dB), chưa gồm π-pad')
_ap.add_argument('--tag',default='',help='hậu tố tên file .pkl'); _A=_ap.parse_args()
t0=time.time()
import rt, ana
from ana import fspl, frame, local, g_ceil, L_RACKREF, L_FLOOR
P=ana.P; inrack=ana.inrack; res=ana.res
c=3e8; f=3.8e9; lam=c/f; k=2*np.pi/lam
DH=37.5e-3; DV=45e-3; NC=8; LOSS=_A.loss   # 4.5 dB mạch + ~0.9 dB do pi-pad (tính trong AF) ≈ 5.4 dB
W_TAPER=np.array([.8,.8,1,1,1,1,.8,.8]); W_UNI=np.ones(8)
m_=~inrack; aisle=m_&(P[:,1]>5)&(P[:,1]<33); AIDX=np.where(aisle)[0]
X3=(11.35,29.35,47.35); X4=(11.35,24.85,38.35,51.85)
for x in set(X3+X4): res[f'c{x}']=rt.trace((x,19,9.5))
for x in X3: res[f'w{x}']=rt.trace((x,0.3,9.5))
def pmap(node,gainfn,PT,LP):
    tot=np.zeros(len(P))
    for p in res[node]:
        v=p['valid']
        if not v.any(): continue
        loss=fspl(p['L'][v])+p['nrk']*L_RACKREF+p['nfl']*L_FLOOR+p['pen'][v]*LP
        tot[v]+=10**((PT+gainfn(p['dir'][v])-loss)/10)
    return tot
def g_arr(d,fr,s,w):
    ph,th,yl,zl=local(d,fr)
    ge=6-np.minimum(12*(ph/70)**2+12*(th/70)**2,25); m=np.arange(NC)
    AFh=np.abs((w*np.exp(1j*(k*DH*np.outer(yl,m)-k*DH*m*s))).sum(1))**2/NC
    AFv=np.abs(1+np.exp(1j*k*DV*zl))**2/2
    return ge+10*np.log10(AFh+1e-9)+10*np.log10(AFv+1e-9)
BT_SIN=np.array([s*(2*i-1)*np.pi/8/(k*DH) for i in (1,2,3,4) for s in (1,-1)])
FRW=frame(90,25); NOISE=10**((-174+80+9)/10)
def rate(s): return np.minimum(0.6*np.log2(1+10**(s/10)),5.5)*100*0.75
def omni(xs,LP):
    M=np.stack([pmap(f'c{x}',g_ceil,20,LP) for x in xs]); return M
def sinr_omni(M): S=M.max(0); return 10*np.log10(S/(M.sum(0)-S+NOISE))
def beam_maps(w,LP,PT=20-LOSS): return [np.stack([pmap(f'w{x}',lambda d,s=s:g_arr(d,FRW,s,w),PT,LP) for s in BT_SIN]) for x in X3]
def beam_cov(BM,seed=0):
    rng=np.random.default_rng(seed)
    best=np.stack([bm.max(0) for bm in BM]); srv=best.argmax(0); s=best.max(0); bidx=[bm.argmax(0) for bm in BM]; I=np.zeros(len(P))
    for j,bm in enumerate(BM):
        area=np.where((srv==j)&aisle)[0]; dr=rng.choice(area,40)
        I+=np.where(srv!=j,np.mean([bm[bidx[j][d]] for d in dr],0),0)
    return 10*np.log10(s/(I+NOISE))
# ---- 1) pattern: gain, HPBW, SLL của 8 beam (cắt ngang, đã gồm búp phần tử)
ph=np.linspace(-90,90,3601); r=np.radians(ph); m=np.arange(8); ge=6-np.minimum(12*(ph/70)**2,25)
print('=== PATTERN (gain đỉnh, HPBW, SLL so với đỉnh) ===')
PAT={}
for nm,w in (('uniform',W_UNI),('taper B',W_TAPER)):
    for b in sorted([-67.1,-41.1,-23.2,-7.6,7.6,23.2,41.1,67.1]):
        s=np.sin(np.radians(b)); AF=np.abs((w*np.exp(1j*k*DH*np.outer(np.sin(r)-s,m))).sum(1))**2/8
        g=ge+10*np.log10(AF+1e-9)+3; i0=g.argmax(); pk=g[i0]
        above=ph[g>=pk-3]; hp=above.max()-above.min()
        # SLL: đỉnh cục bộ lớn nhất ngoài búp chính (đến null đầu tiên mỗi bên)
        j=i0
        while j>0 and g[j-1]<g[j]: j-=1
        l=j; j=i0
        while j<len(g)-1 and g[j+1]<g[j]: j+=1
        rr=j; side=np.r_[g[:l],g[rr:]]
        # chỉ xét búp phụ của AF (bỏ qua phần suy giảm ngoài ±70° do búp phần tử)
        msk=np.r_[np.arange(0,l),np.arange(rr,len(g))]; msk=msk[np.abs(ph[msk])<=60]
        sll=(g[msk].max()-pk) if len(msk) else np.nan
        PAT[(nm,b)]=(pk,hp,sll)
        print(f'{nm:8s} beam {b:+6.1f}: gain {pk:5.1f} dBi  HPBW {hp:5.1f}°  SLL {sll:6.1f} dB')
pickle.dump(PAT,open('sim8_pat'+_A.tag+'.pkl','wb'))
# ---- 2) vùng phủ 1 AGV/nút, độ nhạy LP
OUT={}
print('\n=== PHỦ SINR>10 dB (1 AGV/nút) ===')
for LP in (8,12,18):
    M3=omni(X3,LP); M4=omni(X4,LP); sA3=sinr_omni(M3); sA4=sinr_omni(M4)
    res_={'A3':sA3,'A4':sA4}
    for nm,w in (('W3u',W_UNI),('W3t',W_TAPER)):
        res_[nm]=beam_cov(beam_maps(w,LP))
    for nm,s in res_.items():
        a=s[aisle]; OUT[(nm,LP)]=s
        print(f'LP{LP:2d} {nm}: cov10={np.mean(a>10)*100:5.1f}% p5={np.percentile(a,5):5.1f} med={np.median(a):5.1f} t5={np.percentile(rate(a),5):6.1f}')
    if LP==12:
        # UL: nền nhiễu = NF 5 dB + suy hao mạch (LOSS 4.5 → 9.5 dB, giống v7)
        A3u=np.stack([pmap(f'c{x}',g_ceil,23,LP) for x in X3]).max(0)
        for nm,w in (('W3u',W_UNI),('W3t',W_TAPER)):
            Wu=np.stack([np.stack([pmap(f'w{x}',lambda d,s=s:g_arr(d,FRW,s,w),23,LP) for s in BT_SIN]).max(0) for x in X3]).max(0)
            a=(10*np.log10(Wu)-(-174+73+5+LOSS))[aisle]; print(f'UL {nm}: p5={np.percentile(a,5):5.1f} med={np.median(a):5.1f}')
        a=(10*np.log10(A3u)-(-174+73+5))[aisle]; print(f'UL A3: p5={np.percentile(a,5):5.1f}')
pickle.dump(OUT,open('sim8'+_A.tag+'.pkl','wb'))
# ---- 3) nhiều AGV
print('\n=== NHIỀU AGV: throughput/AGV 5% (Mbps) ===')
def mc_omni(M,ag):
    M=M[:,ag]; srv=M.argmax(0); n=np.bincount(srv,minlength=M.shape[0]); act=n>0
    S=M[srv,np.arange(len(ag))]; I=(M*act[:,None]).sum(0)-S; s=10*np.log10(S/(I+NOISE)); return s,rate(s)/n[srv]
def mc_sync(BMs,ag):
    best=np.stack([bm[:,ag].max(0) for bm in BMs]); srv=best.argmax(0); n=np.bincount(srv,minlength=len(BMs))
    bidx=np.array([BMs[srv[i]][:,ag[i]].argmax() for i in range(len(ag))]); S=best.max(0); I=np.zeros(len(ag))
    for j,bm in enumerate(BMs):
        mine=np.where(srv==j)[0]
        if len(mine)==0: continue
        I+=np.where(srv!=j,bm[bidx[mine]][:,ag].mean(0),0)
    s=10*np.log10(S/(I+NOISE)); return s,rate(s)/n[srv]
M3=omni(X3,12); M4=omni(X4,12); BU=beam_maps(W_UNI,12); BT=beam_maps(W_TAPER,12)
CF={'A3 trần':lambda ag:mc_omni(M3,ag),'W3s đều (v7)':lambda ag:mc_sync(BU,ag),'W3s taper B':lambda ag:mc_sync(BT,ag),'A4 trần':lambda ag:mc_omni(M4,ag)}
rng=np.random.default_rng(7); R={}
for N in (10,20,30):
    acc={k_:([],[]) for k_ in CF}
    for _ in range(300):
        ag=rng.choice(AIDX,N,replace=False)
        for k_,fn in CF.items():
            s,rr_=fn(ag); acc[k_][0].extend(s); acc[k_][1].extend(rr_)
    for k_,(s,rr_) in acc.items():
        s=np.array(s); rr_=np.array(rr_); R[(N,k_)]=(s,rr_)
        print(f'{N:2d} | {k_:14s} | SINR p5 {np.percentile(s,5):5.1f} med {np.median(s):5.1f} | tput p5 {np.percentile(rr_,5):6.1f} med {np.median(rr_):6.1f} | >=5Mbps {np.mean(rr_>=5)*100:5.1f}% >=10 {np.mean(rr_>=10)*100:5.1f}%')
pickle.dump(R,open('sim8_mc'+_A.tag+'.pkl','wb'))
print('LOSS',LOSS,'done',time.time()-t0)
