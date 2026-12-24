"""Cảnh 4b (9 s): mạch Butler 8×8 v9-g07, đồng lấy từ file DXF; sóng sáng vào cổng B8 (búp 0°)."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
from wh import lin
A=args();S=reset();FPS=24;N=9*FPS;S.frame_start=1;S.frame_end=N
M=mats();stage(.8,z=-1.6);root=empty();m,P=butler(M,root);flow(m,P['B8'],30,N,speed=3.2);lin(m.node_tree)
for f in range(1,N+1):root.rotation_euler=(0,0,math.radians(24-5.5*(f-1)/FPS));root.keyframe_insert('rotation_euler',frame=f)
C=camera(50,dof=20,fstop=2.8);K=[(0,(3,-13,4.2)),(3.5,(1,-21,17)),(9,(0,-18.5,23.5))];T=[(0,(1.5,-3,0)),(3.5,(0,0,0)),(9,(0,.2,0))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(T,t))
setup_render(A,S)
if A.get('track'):track(S,{k:(lambda v=v:root.matrix_world@Vector((v[0],v[1],.15))) for k,v in P.items()},A['track'],1,N)
render(A,S,'s4b')
