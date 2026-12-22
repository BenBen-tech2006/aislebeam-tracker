import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE,HERE+'/sim_core']
import sys,json,time,numpy as np; import multiprocessing as mp
import rc, engine, exp2
from lib import *
from aislesim.channel import Channel, ChannelConfig
R=json.load(open(REPO+'/data/antenna/real/mang-20261221-a9-c1-2x8-7beam/result.json'))
th0=np.array(R['curves']['beams_scan'][0]['theta_deg']); G0=[np.array(c['gain_db']) for c in R['curves']['beams_scan']]
IL=np.array([b['loss_il_db'] for b in R['beams']]); PK=np.array([b['peak_deg'] for b in R['beams']]); HP=np.array([b['hpbw_az_deg'] for b in R['beams']])
O=np.load(WORK+'/O.npy'); Bi=np.load(WORK+'/Bi.npy'); cfg0=ChannelConfig(lp_db=12.0)
SEEDS=range(1,17); XO=2.5
def make(v):
    cs=[g.copy() for g in G0]
    if 'stretch' in v:
        s=v['stretch']; cs=[np.interp(PK[i]+(th0-PK[i])/s,th0,cs[i])-10*np.log10(s) for i in range(7)]
    if 'point' in v:
        d=v['point']; cs=[np.interp(th0-d*(1 if (i%2 or not v.get('alt')) else -1),th0,cs[i]) for i in range(7)]
    if 'sll' in v:
        S=v['sll']
        for i,g in enumerate(cs):
            far=np.abs(th0-PK[i])>1.5*HP[i]; cs[i]=g.copy(); cs[i][far]=np.maximum(g[far],g.max()-S)
    if 'outer' in v:
        cs=[g-(v['outer'] if i in (0,6) else 0) for i,g in enumerate(cs)]
    B=beams_meas([(th0,g) for g in cs])*10**(-(IL[None,:,None]+XO+v.get('extra',0.0))/10)*10**2  # 20 dBm = +20 dB trên 0 dBm; beams_meas ở Pt=0 dBm -> nhân 100 mW
    if 'drop' in v: B[:,v['drop']]=1e-30
    return B
def job(a):
    key,seed=a; v=json.loads(key)
    B=Bi*10**((20-6)/10) if v.get('ideal') else make(v)
    if v.get('ideal') and 'drop' in v: B[:,v['drop']]=1e-30
    ch=Channel(cfg0,B,O,INRACK); tr=exp2.load_tr(seed,30)
    sim=engine.Sim(ch,tr,{**exp2.BASE},seed,ch.omni); r=sim.run(); s=r['sinr']; s0=r['sinr0']
    z=sim.SM['base'][sim.G]<3; za=z&(sim.xy[:,:,1]>=5)
    return key,seed,(int(za.sum()),int((s[za]<3).sum()),int((s0[za]<3).sum()),int((s[za]<6).sum()))
if __name__=='__main__':
    V=[dict(ideal=1),dict(ideal=1,drop=[0,6]),dict(),dict(drop=[0,6])]
    V+=[dict(stretch=s) for s in (0.7,0.85,1.2,1.5,2.0)]
    V+=[dict(point=d) for d in (2,4,6,8)]+[dict(point=d,alt=1) for d in (4,8)]
    V+=[dict(sll=S) for S in (13,9,5,3)]
    V+=[dict(outer=x) for x in (3,6,10,30)]
    V+=[dict(extra=x) for x in (2,4,6,8)]
    jobs=[(json.dumps(v,sort_keys=True),s) for v in V for s in SEEDS]
    with mp.Pool(4) as p: rows=p.map(job,jobs)
    out={}
    for v in V:
        k=json.dumps(v,sort_keys=True); R_=[r[2] for r in rows if r[0]==k]; za=sum(r[0] for r in R_)
        out[k]=dict(nen=round(100*sum(r[2] for r in R_)/za,1),mat_song=round(100*sum(r[1] for r in R_)/za,1),duoi6=round(100*sum(r[3] for r in R_)/za,1),
                    ss=[round(100*sum(r[1] for r in R_[i::2])/sum(r[0] for r in R_[i::2]),1) for i in (0,1)])
        print(k,out[k],flush=True)
    json.dump(out,open(WORK+'/dyn_sens.json','w'),ensure_ascii=False,indent=1)
