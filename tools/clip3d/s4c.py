"""Cảnh 4c (6 s): board điều khiển (MCU + SP8T) 117,4×122 mm, dựng từ file STEP của Khang (25/12)."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
from mcu_step import mcu_step
A=args();S=reset();FPS=24;N=6*FPS;S.frame_start=1;S.frame_end=N
M=mats();stage(.75,z=-1.4);root=empty()
q=mcu_step(M,root)
for f in range(1,N+1):root.rotation_euler=(0,0,math.radians(-34+5*(f-1)/FPS));root.keyframe_insert('rotation_euler',frame=f)
C=camera(50,dof=20,fstop=2.8);K=[(0,(2,-13,5.8)),(6,(.5,-17,11.5))];T=[(0,(1.6,0,0)),(6,(.3,0,0))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(T,t))
setup_render(A,S)
if A.get('track'):
    w=lambda x,y,z:(lambda:root.matrix_world@Vector((*q(x,y),z)));track(S,{'stm':w(56.9,57.8,.2),'esp':w(43,83.3,.35),'sp1':w(109.5,88.5,.12),'sp2':w(109.4,30.9,.12),'seg':w(88,60,.85)},A['track'],1,N)
render(A,S,'s4c')
