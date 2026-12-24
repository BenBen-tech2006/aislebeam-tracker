import common, numpy as np, itertools, json
from lib import *
Z=np.load(WORK+'/cand_omni.npz'); pos=Z['pos']; res={}
ex=[np.argmin(np.hypot(pos[:,0]-x,pos[:,1]-19.0)) for x in (11.35,29.35,47.35)]
print('existing idx',ex,pos[ex].tolist())
def stat(O):
    S=O.max(0); I=O.sum(0)-S; s=db(S/(I+N))[AISLE]; return dict(lost=float(100*(s<3).mean()),lt6=float(100*(s<6).mean()),p5=float(np.percentile(s,5)),p10=float(np.percentile(s,10)),med=float(np.median(s)))
for lp in (6,12,18):
    O=Z[f'lp{lp}']; r={}
    r['3cell']=stat(O[ex])
    add=[]
    for c in range(len(pos)):
        if c in ex: continue
        add.append((c,stat(O[ex+[c]])))
    add.sort(key=lambda a:(a[1]['lost'],-a[1]['p5']))
    r['4_them_1_top']=[dict(pos=pos[c].tolist(),**v) for c,v in add[:6]]; r['4_them_1_worst']=dict(pos=pos[add[-1][0]].tolist(),**add[-1][1])
    # best 4 of all 36 (chunked)
    combs=np.array(list(itertools.combinations(range(len(pos)),4))); Ga=np.flatnonzero(AISLE); Oa=O[:,Ga]
    lost=np.zeros(len(combs)); p5=np.zeros(len(combs))
    for a in range(0,len(combs),2000):
        cb=combs[a:a+2000]; X=Oa[cb]            # (m,4,G)
        S=X.max(1); I=X.sum(1)-S; s=db(S/(I+N)); lost[a:a+2000]=100*(s<3).mean(1); p5[a:a+2000]=np.percentile(s,5,axis=1)
    o=np.lexsort((-p5,lost)); r['4_toi_uu_top']=[dict(pos=pos[combs[i]].tolist(),lost=float(lost[i]),p5=float(p5[i])) for i in o[:5]]
    # 4 đều (aisle-centre gần 7.5/22.5/37.5/52.5)
    tgt=[7.5,22.5,37.5,52.5]; idu=[int(np.argmin(np.where(pos[:,1]==19.0,abs(pos[:,0]-t),1e9))) for t in tgt]; r['4_deu']=dict(pos=pos[idu].tolist(),**stat(O[idu]))
    # 6 = 3 hiện có + 3 thêm tham lam
    cur=list(ex)
    for _ in range(3):
        best=min((c for c in range(len(pos)) if c not in cur),key=lambda c:(stat(O[cur+[c]])['lost'],-stat(O[cur+[c]])['p5'])); cur.append(best)
    r['6_tham_lam']=dict(pos=pos[cur].tolist(),**stat(O[cur]))
    res[f'lp{lp}']=r
json.dump(res,open(WORK+'/static_layout.json','w'),indent=1)
for lp in res:
    r=res[lp]; print(lp,'3cell',{k:round(v,1) for k,v in r['3cell'].items()})
    print('  +1 best',r['4_them_1_top'][:3]); print('  +1 worst',r['4_them_1_worst'])
    print('  4 opt',r['4_toi_uu_top'][:2]); print('  4 deu',r['4_deu']); print('  6',r['6_tham_lam'])
