import numpy as np, warnings; warnings.filterwarnings('ignore')
exec(open('sim5.py').read().split("rng=np.random.default_rng(7)")[0])
for x in X3: res[f'w{x}']=rt.trace((x,0.3,9.5))
W3=[np.stack([pmap(f'w{x}',lambda d,s=s:g_arr(d,frame(90,25),s,False),20-LOSS) for s in BT_SIN]) for x in X3]
O3=omni_maps(X3)
CF={'A3: 3 cell trần omni':lambda ag:mc_omni(O3,ag),'W3s: 3 AisleBeam tường, đồng bộ':lambda ag:mc_sync(W3,ag)}
rng=np.random.default_rng(7)
for N in (10,20,30):
    acc={k_:([],[]) for k_ in CF}
    for _ in range(300):
        ag=rng.choice(AIDX,N,replace=False)
        for k_,fn in CF.items():
            s,r=fn(ag); acc[k_][0].extend(s); acc[k_][1].extend(r)
    for k_,(s,r) in acc.items():
        s=np.array(s); r=np.array(r)
        print(f'{N:2d} | {k_:34s} | {np.percentile(s,5):6.1f} | {np.median(s):6.1f} | {np.percentile(r,5):6.1f} | {np.median(r):6.1f} | {np.mean(r>=5)*100:5.1f} | {np.mean(r>=10)*100:5.1f}')
