"""Cảnh 4c (6 s): board điều khiển (MCU + SP8T) 142×122 mm, mặt in từ Gerber; linh kiện là khối minh họa."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
A=args();S=reset();FPS=24;N=6*FPS;S.frame_start=1;S.frame_end=N
M=mats();stage(.75,z=-1.4);root=empty();W,H=14.2,12.25;PX,PY=1100,949
q=mcu(M,root)
for f in range(1,N+1):root.rotation_euler=(0,0,math.radians(-34+5*(f-1)/FPS));root.keyframe_insert('rotation_euler',frame=f)
C=camera(50,dof=20,fstop=2.8);K=[(0,(2,-14,5.5)),(6,(0,-18,12))];T=[(0,(2.5,0,0)),(6,(0,0,0))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(T,t))
setup_render(A,S)
if A.get('track'):
    w=lambda x,y,z:(lambda:root.matrix_world@Vector((*q(x,y),z)));track(S,{'stm':w(390,452,.2),'esp':w(108,140,.35),'sp1':w(844,264,.15),'sp2':w(844,703,.15),'seg':w(680,440,.8)},A['track'],1,N)
render(A,S,'s4c')
