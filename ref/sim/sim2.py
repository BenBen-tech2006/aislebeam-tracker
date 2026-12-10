import numpy as np, pickle, warnings
warnings.filterwarnings('ignore')
import rt, ana
from ana import fspl, frame, local, g_ceil, g_sector, L_RACKREF, L_FLOOR, CFG
P=ana.P; inrack=ana.inrack; res=ana.res
c=3e8; f=3.8e9; lam=c/f; k=2*np.pi/lam
LP=12; DH=37.5e-3; DV=45e-3; NC=8
m_=~inrack; aisle=m_&(P[:,1]>5)&(P[:,1]<33); AIDX=np.where(aisle)[0]
for x in (11.35,24.85,38.35,51.85):
    res[f'c{x}']=rt.trace((x,19,9.5))
def pmap(node,gainfn,PT=20.0):
    tot=np.zeros(len(P))
    for p in res[node]:
        v=p['valid']
        if not v.any(): continue
        loss=fspl(p['L'][v])+p['nrk']*L_RACKREF+p['nfl']*L_FLOOR+p['pen'][v]*LP
        tot[v]+=10**((PT+gainfn(p['dir'][v])-loss)/10)
    return tot
def g_arr(d,fr,sin_s,quant):
    ph,th,yl,zl=local(d,fr)
    ge=6-np.minimum(12*(ph/70)**2+12*(th/70)**2,25)
    m=np.arange(NC); psi=-k*DH*m*sin_s
    if quant: q=2*np.pi/64; psi=np.round(np.mod(psi,2*np.pi)/q)*q
    AFh=np.abs(np.exp(1j*(k*DH*np.outer(yl,m)+psi)).sum(1))**2/NC
    AFv=np.abs(1+np.exp(1j*k*DV*zl))**2/2
    return ge+10*np.log10(AFh+1e-9)+10*np.log10(AFv+1e-9)
FRW=[frame(90,25),frame(90,25)]; WALL=['wall1','wall2']
PS_SIN=np.sin(np.radians(np.arange(-45,45.1,7.5)))
BT_SIN=np.array([s*(2*i-1)*np.pi/8/(k*DH) for i in (1,2,3,4) for s in (1,-1)])
print('Butler beams deg',np.round(np.degrees(np.arcsin(BT_SIN)),1))
def beam_maps(sins,quant,loss,PT=20.0):
    return [np.stack([pmap(n,lambda d,s=s,fr=fr:g_arr(d,fr,s,quant),PT-loss) for s in sins]) for n,fr in zip(WALL,FRW)]
NOISE_DL=10**((-174+80+9)/10)
def rate(sinr_db): return np.minimum(0.6*np.log2(1+10**(sinr_db/10)),5.5)*100*0.75
out={}
# ---------- single-AGV-per-node coverage (as v5), interference: other node serves random AGV in its half (40 draws)
def single_cov(BM,seed=0):
    rng=np.random.default_rng(seed)
    best=np.stack([bm.max(0) for bm in BM]); srv=best.argmax(0); s=best.max(0); bidx=[bm.argmax(0) for bm in BM]
    I=np.zeros(len(P))
    for j,bm in enumerate(BM):
        area=np.where((srv==j)&aisle)[0]; dr=rng.choice(area,40)
        I+=np.where(srv!=j,np.mean([bm[bidx[j][d]] for d in dr],0),0)
    return 10*np.log10(s/(I+NOISE_DL))
BM_ideal=beam_maps(PS_SIN,True,0.0); BM_ps=beam_maps(PS_SIN,True,7.5); BM_bt=beam_maps(BT_SIN,False,4.5)
for nm,BM in [('D lý tưởng (v5, chưa trừ suy hao mạch)',BM_ideal),('D-PS: phase shifter, trừ 7.5 dB',BM_ps),('D-BT: Butler 8x8 + SP8T, trừ 4.5 dB',BM_bt)]:
    a=single_cov(BM)[aisle]; print(f'{nm:45s} cov10={np.mean(a>10)*100:5.1f}% p5={np.percentile(a,5):5.1f} med={np.median(a):5.1f}')
# ---------- uplink SNR (noise-limited), UE 23 dBm, 20 MHz, node NF 5 dB + feed loss
def ul(maps_list,nf):
    best=np.max(np.stack(maps_list),0); N=-174+73+nf
    return 10*np.log10(best)-N
ceil2=[pmap(n,g_ceil,23) for n in ('ceil1','ceil2')]
ceil4=[pmap(f'c{x}',g_ceil,23) for x in (11.35,24.85,38.35,51.85)]
ULps=beam_maps(PS_SIN,True,0.0,23); ULbt=beam_maps(BT_SIN,False,0.0,23)
for nm,ml,nf in [('UL 2 small cell trần',ceil2,5),('UL 4 small cell trần',ceil4,5),('UL D-PS (NF 5+7.5)',[b.max(0) for b in ULps],12.5),('UL D-BT (NF 5+4.5)',[b.max(0) for b in ULbt],9.5)]:
    a=ul(ml,nf)[aisle]; print(f'{nm:30s} UL SNR p5={np.percentile(a,5):5.1f} med={np.median(a):5.1f}  >10dB={np.mean(a>10)*100:5.1f}%')
# ---------- multi-AGV Monte Carlo
C2=[pmap(n,g_ceil) for n in ('ceil1','ceil2')]; C4=[pmap(f'c{x}',g_ceil) for x in (11.35,24.85,38.35,51.85)]
SEC=[pmap(n,lambda d,fr=fr:g_sector(d,fr)) for n,fr in zip(WALL,FRW)]
def mc_cells(maps,ag):
    M=np.stack(maps)[:,ag]; srv=M.argmax(0); S=M.max(0); I=M.sum(0)-S
    sinr=10*np.log10(S/(I+NOISE_DL)); n=np.bincount(srv,minlength=len(maps))
    return sinr, rate(sinr)/n[srv]
def mc_multibeam(BM,ag):
    best=np.stack([bm[:,ag].max(0) for bm in BM]); srv=best.argmax(0)
    pat=[]
    for j,bm in enumerate(BM):
        mine=ag[srv==j]
        if len(mine)==0: pat.append(np.zeros(len(ag))); continue
        B=np.unique(bm[:,mine].argmax(0)); pat.append(bm[B][:,ag].mean(0))
    pat=np.stack(pat); S=pat[srv,np.arange(len(ag))]; I=pat.sum(0)-S
    sinr=10*np.log10(S/(I+NOISE_DL)); n=np.bincount(srv,minlength=2)
    return sinr, rate(sinr)/n[srv]
rng=np.random.default_rng(1)
print('\nN_AGV | cấu hình | SINR p5 | SINR med | tput/AGV p5 | tput/AGV med')
MC={}
for N in (2,6,10,20):
    acc={k_:([],[]) for k_ in ('A: 2 cell trần','A4: 4 cell trần','B: 2 sector tường','D-BT multi-beam')}
    for _ in range(300):
        ag=rng.choice(AIDX,N,replace=False)
        for k_,fn in [('A: 2 cell trần',lambda:mc_cells(C2,ag)),('A4: 4 cell trần',lambda:mc_cells(C4,ag)),('B: 2 sector tường',lambda:mc_cells(SEC,ag)),('D-BT multi-beam',lambda:mc_multibeam(BM_bt,ag))]:
            s,r=fn(); acc[k_][0].extend(s); acc[k_][1].extend(r)
    for k_,(s,r) in acc.items():
        s=np.array(s); r=np.array(r); MC[(N,k_)]=(s,r)
        print(f'{N:3d} | {k_:18s} | {np.percentile(s,5):6.1f} | {np.median(s):6.1f} | {np.percentile(r,5):7.1f} | {np.median(r):7.1f}')
pickle.dump(dict(MC=MC),open('sim2.pkl','wb'))
