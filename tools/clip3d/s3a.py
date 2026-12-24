"""Cảnh 3a (4,5 s): cận cảnh nút AisleBeam trên cột, cao 9,5 m."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wh import *
A=args();S=reset();FPS=24;N=108;S.frame_start=1;S.frame_end=N
M=materials();build(M);X,Y,Z=NODES[1];area((X-1.2,2.2,9.3),(.8,.8),35,'#ffffff',aim=(X,Y,Z))
C=camera(35,dof=1,fstop=5.6)
K=[(0,(X+.62,1.05,9.12)),(1.8,(X+.35,1.35,9.0)),(4.5,(X-2.6,5.2,7.6))];Q=[(0,(X,Y,Z)),(1.8,(X,Y,Z)),(4.5,(X,Y,Z-.45))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(Q,t))
setup_render(A,S)
if A.get('track'):track(S,{'node':(X,Y,Z)},A['track'],1,N)
render(A,S,'s3a')
