import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE]
sys.path[:0]=[REPO+'/system/sim-agv']
import numpy as np
from aislesim import channel as C
_s=np.array([k*(np.pi/4)/(C.K*C.DH) for k in range(-3,4)])   # beta=0,±45,±90,±135 deg/cột (phương án B, cáp TTD)
C.BEAM_SIN=_s[np.argsort(-np.degrees(np.arcsin(_s)))]
C.BEAM_DEG=[round(float(-np.degrees(np.arcsin(s))),1) for s in C.BEAM_SIN]
NB=7
