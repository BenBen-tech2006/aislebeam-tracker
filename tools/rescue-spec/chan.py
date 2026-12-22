import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE,HERE+'/sim_core']
"""Dò tia 1 lần (3 nút tường + 3 cell trần), lưu paths để thử nhiều mô hình gain beam."""
import sys, pickle, warnings, numpy as np
sys.path.insert(0, REPO+'/system/sim-agv'); sys.path.insert(0, REPO+'/ref/sim')
warnings.simplefilter('ignore')
from aislesim import channel as C
rt = C._import_rt()
if __name__=='__main__':
    out={}
    import time; t=time.time()
    for j,x in enumerate(C.ChannelConfig().node_x):
        out[('node',j)] = rt.trace((x,0.3,9.5)); print('node',j,time.time()-t,flush=True)
        out[('ceil',j)] = rt.trace((x,19.0,9.5))
    os.makedirs(WORK,exist_ok=True)
    pickle.dump(dict(paths=out,inrack=rt.inrack.copy()),open(WORK+'/paths.pkl','wb'))
