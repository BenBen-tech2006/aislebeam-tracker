import numpy as np, warnings, pickle; warnings.filterwarnings('ignore')
exec(open('sim2.py').read().split("BM_ideal=")[0].replace("print('Butler","pass#"))
X6=(6.85,15.85,24.85,33.85,42.85,51.85); X4=(11.35,24.85,38.35,51.85); X3=(11.35,29.35,47.35)
for x in set(X6+X4+X3):
    if f'c{x}' not in res: res[f'c{x}']=rt.trace((x,19,9.5))
FR_DOWN=frame(90,90)   # normal -z, columns along x
LOSS=4.5
def omni_maps(xs): return np.stack([pmap(f'c{x}',g_ceil) for x in xs])
def beamed_ceil(xs): return [np.stack([pmap(f'c{x}',lambda d,s=s:g_arr(d,FR_DOWN,s,False),20-LOSS) for s in BT_SIN]) for x in xs]
WB=[np.stack([pmap(n,lambda d,s=s,fr=fr:g_arr(d,fr,s,False),20-LOSS) for s in BT_SIN]) for n,fr in zip(WALL,FRW)]
def mc_omni(M,ag):
    M=M[:,ag]; srv=M.argmax(0); n=np.bincount(srv,minlength=M.shape[0]); act=n>0
    S=M[srv,np.arange(len(ag))]; I=(M*act[:,None]).sum(0)-S
    s=10*np.log10(S/(I+NOISE_DL)); return s, rate(s)/n[srv]
def mc_sync(BMs,ag):
    """per-slot synced: each cell beams to one of its AGVs at a time; interference averaged over other cells' AGVs"""
    best=np.stack([bm[:,ag].max(0) for bm in BMs]); srv=best.argmax(0); n=np.bincount(srv,minlength=len(BMs))
    bidx=np.array([BMs[srv[i]][:,ag[i]].argmax() for i in range(len(ag))])
    S=best.max(0); I=np.zeros(len(ag))
    for j,bm in enumerate(BMs):
        mine=np.where(srv==j)[0]
        if len(mine)==0: continue
        Ij=bm[bidx[mine]][:,ag].mean(0)   # avg over which of its AGVs it serves
        I+=np.where(srv!=j,Ij,0)
    s=10*np.log10(S/(I+NOISE_DL)); return s, rate(s)/n[srv]
def mc_adapt_wall(ag):
    best=np.stack([bm[:,ag].max(0) for bm in WB]); srv=best.argmax(0); pat=[]
    WIDE=[pmap(n,lambda d,fr=fr:g_sector(d,fr)) for n,fr in zip(WALL,FRW)] if not hasattr(mc_adapt_wall,'W') else mc_adapt_wall.W
    mc_adapt_wall.W=WIDE
    for j,bm in enumerate(WB):
        mine=ag[srv==j]
        if len(mine)==0: pat.append(np.zeros(len(ag))); continue
        B=np.unique(bm[:,mine].argmax(0)); pat.append(bm[B[0]][ag] if len(B)==1 else WIDE[j][ag]*10**(-2/10))
    pat=np.stack(pat); S=pat[srv,np.arange(len(ag))]; I=pat.sum(0)-S; n=np.bincount(srv,minlength=2)
    s=10*np.log10(S/(I+NOISE_DL)); return s, rate(s)/n[srv]
O2=np.stack([pmap(n,g_ceil) for n in ('ceil1','ceil2')]); O4=omni_maps(X4); O6=omni_maps(X6)
B4=beamed_ceil(X4); B6=beamed_ceil(X6); B3=beamed_ceil(X3)
CF={'A2: 2 cell trần omni':lambda ag:mc_omni(O2,ag),
    'A4: 4 cell trần omni':lambda ag:mc_omni(O4,ag),
    'A6: 6 cell trần omni':lambda ag:mc_omni(O6,ag),
    'W2: 2 AisleBeam tường, MQTT hẹp/rộng':mc_adapt_wall,
    'W2s: 2 AisleBeam tường, đồng bộ gNB':lambda ag:mc_sync(WB,ag),
    'H4: 4 cell trần + anten lái búp, đồng bộ':lambda ag:mc_sync(B4,ag),
    'H6: 6 cell trần + anten lái búp, đồng bộ':lambda ag:mc_sync(B6,ag)}
rng=np.random.default_rng(7); R={}
print('N  | cấu hình | SINR p5 | SINR med | tput/AGV p5 | med | %AGV >=5Mbps | %AGV>=10Mbps')
for N in (10,20,30):
    acc={k_:([],[]) for k_ in CF}
    for _ in range(300):
        ag=rng.choice(AIDX,N,replace=False)
        for k_,fn in CF.items():
            s,r=fn(ag); acc[k_][0].extend(s); acc[k_][1].extend(r)
    for k_,(s,r) in acc.items():
        s=np.array(s); r=np.array(r); R[(N,k_)]=(s,r)
        print(f'{N:2d} | {k_:40s} | {np.percentile(s,5):6.1f} | {np.median(s):6.1f} | {np.percentile(r,5):6.1f} | {np.median(r):6.1f} | {np.mean(r>=5)*100:5.1f} | {np.mean(r>=10)*100:5.1f}')
pickle.dump(R,open('sim5.pkl','wb'))
