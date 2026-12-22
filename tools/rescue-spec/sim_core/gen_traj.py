import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE]
import time,numpy as np
sys.path.insert(0,REPO+'/system/sim-agv')
from aislesim.fleet import Fleet
seed=int(sys.argv[1]); N=30; dt=0.5; T=3600
rng=np.random.default_rng(seed); fl=Fleet(N,[f"i{i}" for i in range(N)],rng,err_per_h=1.0)
n=int(T/dt); XY=np.zeros((n,N,2),np.float32); V=np.zeros((n,N),np.float32); ST=np.zeros((n,N),np.int8)
names=['IDLE','MOVING','LOADING','UNLOADING','CHARGING','ERROR']
t0=time.time()
for k in range(n):
    fl.step(dt)
    for i,a in enumerate(fl.agvs):
        XY[k,i]=a.pos(); V[k,i]=a.v; ST[k,i]=names.index(a.state) if a.state in names else 0
np.savez_compressed(WORK+f'/traj{seed}.npz',xy=XY,v=V,st=ST,dt=dt)
print(seed,time.time()-t0)
