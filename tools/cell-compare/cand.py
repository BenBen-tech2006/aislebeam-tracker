"""Dò tia cho các vị trí cell trần ứng viên (tâm 12 lối đi × y 9,5/19/28,5), lưu bản đồ công suất 3 mức xuyên kệ."""
import common, numpy as np, warnings, time
from lib import *
import chan
rt=chan.rt
AX=[6.85+4.5*k for k in range(12)]; YS=[9.5,19.0,28.5]
cands=[(x,y) for y in YS for x in AX]
out={lp:[] for lp in (6,12,18)}; t=time.time()
for (x,y) in cands:
    with warnings.catch_warnings():
        warnings.simplefilter('ignore'); paths=rt.trace((x,y,9.5))
    for lp in out: out[lp].append(pmap(paths,C.g_ceil,20.0,lp))
    print(x,y,round(time.time()-t),flush=True)
np.savez_compressed(WORK+'/cand_omni.npz',pos=np.array(cands),**{f'lp{lp}':np.stack(v) for lp,v in out.items()})
