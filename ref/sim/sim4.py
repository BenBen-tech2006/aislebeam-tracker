import numpy as np, warnings; warnings.filterwarnings('ignore')
exec(open('sim3.py').read().split("rng=np.random.default_rng(1)")[0])
res['back1']=rt.trace((15.85,39.7,9.5)); res['back2']=rt.trace((42.85,39.7,9.5))
W4=['wall1','wall2','back1','back2']; F4=[frame(90,25),frame(90,25),frame(270,25),frame(270,25)]
BM4=[np.stack([pmap(n,lambda d,s=s,fr=fr:g_arr(d,fr,s,False),20-4.5) for s in BT_SIN]) for n,fr in zip(W4,F4)]
def single_cov_n(BM,seed=0):
    rng=np.random.default_rng(seed)
    best=np.stack([bm.max(0) for bm in BM]); srv=best.argmax(0); s=best.max(0); bidx=[bm.argmax(0) for bm in BM]
    I=np.zeros(len(P))
    for j,bm in enumerate(BM):
        area=np.where((srv==j)&aisle)[0]; dr=rng.choice(area,40)
        I+=np.where(srv!=j,np.mean([bm[bidx[j][d]] for d in dr],0),0)
    return 10*np.log10(s/(I+NOISE_DL)), srv
SC4,srv4=single_cov_n(BM4); a=SC4[aisle]
print('4 AisleBeam BT (2 trước+2 sau) NCR: cov10=%.1f p5=%.1f med=%.1f'%(np.mean(a>10)*100,np.percentile(a,5),np.median(a)))
rng=np.random.default_rng(1)
for N in (6,10,20):
    s_,r_=[],[]
    for _ in range(300):
        ag=rng.choice(AIDX,N,replace=False); sv=srv4[ag]; n=np.bincount(sv,minlength=4)
        s=SC4[ag]; s_.extend(s); r_.extend(rate(s)/n[sv])
    s_=np.array(s_); r_=np.array(r_)
    print(f'{N:3d} | 4 AisleBeam NCR | {np.percentile(s_,5):6.1f} | {np.median(s_):6.1f} | {np.percentile(r_,5):7.1f} | {np.median(r_):7.1f}')
