import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path[:0]=[HERE,HERE+'/sim_core']
"""Nhiễu phụ lên robot KHÔNG được cứu (5% xấu nhất cả đội xe): bức xạ ngoài búp chính (Xnosll: bỏ hết gain xa búp; Xsll_S: nâng sàn sidelobe lên đỉnh − S dB), A9 + C1 ở mép spec, hao ngoài Butler 2,7 dB."""
import json, numpy as np, multiprocessing as mp
import dyn_spec_check as d
from dyn_spec_check import WORK
HP=np.array([b['hpbw_az_deg'] for b in d.R['beams']])
orig=d.beams
def beams2(case,lp):
    if not case.startswith('X'): return orig(case,lp)
    k=('B',case,lp)
    if k in d._cache: return d._cache[k]
    kind=case.split('_')[0]; cuts=[]; S=float(case.split('_')[1]) if kind=='Xsll' else None
    for i,g in enumerate(d.G0):
        g=g.copy(); far=np.abs(d.th0-d.PK[i])>(1.5*HP[i] if kind=='Xnosll' else 1e9)
        if kind=='Xnosll': g[far]=-40.0
        if kind=='Xsll':
            far=np.abs(d.th0-d.PK[i])>1.5*HP[i]; g[far]=np.maximum(g[far],g.max()-S)   # nâng sàn sidelobe lên đỉnh − S (S nhỏ = tệ hơn)
        cuts.append(g)
    B=d.beams_meas([(d.th0,g) for g in cuts],lp)*10**(-(d.IL[None,:,None]+d.XO+d.SPEC_SHIFT)/10)*100
    d._cache[k]=B; return B
d.beams=beams2
if __name__=='__main__':
    cases=['ideal','sat_spec+0','Xnosll_','Xsll_13','Xsll_9','Xsll_7','Xsll_5']
    out={}
    jobs=[(c,lp,1.0,0.0,s) for lp in (12,18) for c in cases for s in d.SEEDS]
    with mp.Pool(4) as p: rows=dict(p.map(d.job,jobs,chunksize=6))
    for lp in (12,18):
        for c in cases:
            v=[rows[(c,lp,1.0,0.0,s)] for s in d.SEEDS]; za=sum(x[0] for x in v)
            out[f'xuyen_ke_{lp}dB/{c}']=dict(mat_song=round(100*sum(x[1] for x in v)/za,1),tp_p5=round(float(np.mean([x[4] for x in v])),2),duoi5mbps_pct=round(100*float(np.mean([x[6] for x in v])),1),nen_duoi5mbps_pct=round(100*float(np.mean([x[7] for x in v])),1))
            print(lp,c,'mất sóng',round(100*sum(x[1] for x in v)/za,1),'tp_p5',round(float(np.mean([x[4] for x in v])),2),'<5Mbps',round(100*float(np.mean([x[6] for x in v])),1),'nền',round(100*float(np.mean([x[7] for x in v])),1))
    json.dump(out,open(WORK+'/dyn_sidelobe_fleet.json','w'),ensure_ascii=False,indent=1)
