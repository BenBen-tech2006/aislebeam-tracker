import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE,HERE+'/sim_core']
from dyn_sens import *
def job3(a):
    key,seed=a; v=json.loads(key); B=make(v); ch=Channel(cfg0,B,O,INRACK); tr=exp2.load_tr(seed,30)
    sim=engine.Sim(ch,tr,{**exp2.BASE},seed,ch.omni)
    if v.get('uncal'):
        chd=Channel(cfg0,make({}),O,INRACK); sim.SM['aft_all']=rc.static_maps_wide(chd,chd.omni)['aft_all']
    r=sim.run(); s=r['sinr']; s0=r['sinr0']; z=sim.SM['base'][sim.G]<3; za=z&(sim.xy[:,:,1]>=5)
    return key,seed,(int(za.sum()),int((s[za]<3).sum()),int((s0[za]<3).sum()),int((s[za]<6).sum()))
if __name__=='__main__':
    V=[dict(point=d,uncal=1) for d in (2,4,6,8)]+[dict(point=d,alt=1,uncal=1) for d in (4,8)]
    jobs=[(json.dumps(v,sort_keys=True),s) for v in V for s in SEEDS]
    with mp.Pool(4) as p: rows=p.map(job3,jobs)
    out={}
    for v in V:
        k=json.dumps(v,sort_keys=True); R_=[r[2] for r in rows if r[0]==k]; za=sum(r[0] for r in R_)
        out[k]=dict(mat_song=round(100*sum(r[1] for r in R_)/za,1),duoi6=round(100*sum(r[3] for r in R_)/za,1)); print(k,out[k],flush=True)
    json.dump(out,open(WORK+'/dyn_pointing_uncal.json','w'),ensure_ascii=False,indent=1)
