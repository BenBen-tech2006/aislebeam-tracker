"""Như dyn_sidelobe_fleet.py nhưng cho HPBW (co/giãn bảo toàn năng lượng) và lệch hướng: xem có làm tệ thông lượng 5% xấu nhất của cả đội xe không. A9 + C1 ở mép spec, hao ngoài Butler 2,7 dB."""
import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path[:0]=[HERE,HERE+'/sim_core']
import json, numpy as np, multiprocessing as mp
import dyn_spec_check as d
from dyn_spec_check import WORK
orig=d.beams
def beams2(case,lp):
    if not case.startswith('Y'): return orig(case,lp)
    k=('B',case,lp)
    if k in d._cache: return d._cache[k]
    kind,val=case[1:].split('_'); val=float(val); cuts=[]
    for i,g in enumerate(d.G0):
        if kind=='stretch': g=np.interp(d.PK[i]+(d.th0-d.PK[i])/val,d.th0,g)-10*np.log10(val)
        elif kind=='point': g=np.interp(d.th0-val*(1 if i%2 else -1),d.th0,g)
        cuts.append(g)
    B=d.beams_meas([(d.th0,g) for g in cuts],lp)*10**(-(d.IL[None,:,None]+d.XO+d.SPEC_SHIFT)/10)*100
    d._cache[k]=B; return B
d.beams=beams2
if __name__=='__main__':
    cases=['sat_spec+0','Ystretch_0.7','Ystretch_1.5','Ystretch_2.0','Ypoint_4','Ypoint_8']; out={}
    jobs=[(c,lp,1.0,0.0,s) for lp in (12,18) for c in cases for s in d.SEEDS]
    with mp.Pool(4) as p: rows=dict(p.map(d.job,jobs,chunksize=6))
    for lp in (12,18):
        for c in cases:
            v=[rows[(c,lp,1.0,0.0,s)] for s in d.SEEDS]; za=sum(x[0] for x in v)
            out[f'xuyen_ke_{lp}dB/{c}']=dict(mat_song=round(100*sum(x[1] for x in v)/za,1),tp_p5=round(float(np.mean([x[4] for x in v])),2),duoi5mbps_pct=round(100*float(np.mean([x[6] for x in v])),1))
            print(lp,c,out[f'xuyen_ke_{lp}dB/{c}'])
    json.dump(out,open(WORK+'/dyn_shape_fleet.json','w'),ensure_ascii=False,indent=1)
