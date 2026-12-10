import numpy as np, warnings; warnings.filterwarnings('ignore')
exec(open('sim2.py').read().split("rng=np.random.default_rng(1)")[0].replace("print('Butler","pass#").replace("    a=single_cov(BM)[aisle]; print","    pass#").replace("    a=ul(ml,nf)[aisle]; print","    pass#"))
# wide mode: feed 1 column pair -> ~element pattern, gain 6+3 dBi, loss 2 dB (SP2T + cable)
def g_wide(d,fr):
    ph,th,yl,zl=local(d,fr); ge=6-np.minimum(12*(ph/70)**2+12*(th/70)**2,25)
    AFv=np.abs(1+np.exp(1j*k*DV*zl))**2/2; return ge+10*np.log10(AFv+1e-9)
WIDE=[pmap(n,lambda d,fr=fr:g_wide(d,fr),20-2.0) for n,fr in zip(WALL,FRW)]
SC=single_cov(BM_bt)
def mc_adaptive(BM,ag):
    best=np.stack([bm[:,ag].max(0) for bm in BM]); srv=best.argmax(0); pat=[]; modes=[]
    for j,bm in enumerate(BM):
        mine=ag[srv==j]
        if len(mine)==0: pat.append(np.zeros(len(ag))); modes.append('-'); continue
        B=np.unique(bm[:,mine].argmax(0))
        if len(B)==1: pat.append(bm[B[0]][ag]); modes.append('n')
        else: pat.append(WIDE[j][ag]); modes.append('w')
    pat=np.stack(pat); S=pat[srv,np.arange(len(ag))]; I=pat.sum(0)-S
    sinr=10*np.log10(S/(I+NOISE_DL)); n=np.bincount(srv,minlength=2)
    return sinr, rate(sinr)/n[srv], modes
def mc_sync(ag):
    best=np.stack([bm[:,ag].max(0) for bm in BM_bt]); srv=best.argmax(0); n=np.bincount(srv,minlength=2)
    s=SC[ag]; return s, rate(s)/n[srv]
rng=np.random.default_rng(1)
for N in (2,6,10,20):
    A=([],[]); S_=([],[]); W=0; T=0
    for _ in range(300):
        ag=rng.choice(AIDX,N,replace=False)
        s,r,mo=mc_adaptive(BM_bt,ag); A[0].extend(s); A[1].extend(r); W+=mo.count('w'); T+=sum(1 for x in mo if x!='-')
        s,r=mc_sync(ag); S_[0].extend(s); S_[1].extend(r)
    for nm,(s,r) in [('D-BT hẹp/rộng thích ứng',A),('D-BT đồng bộ gNB (NCR)',S_)]:
        s=np.array(s); r=np.array(r)
        print(f'{N:3d} | {nm:24s} | {np.percentile(s,5):6.1f} | {np.median(s):6.1f} | {np.percentile(r,5):7.1f} | {np.median(r):7.1f}' + (f' | tỉ lệ dùng beam rộng {W/T*100:.0f}%' if 'thích' in nm else ''))
