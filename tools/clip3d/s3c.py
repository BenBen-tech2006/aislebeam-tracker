"""Cảnh 3c (5 s): cùng chỗ robot từng dừng ở cảnh 1, nay chạy qua dưới búp −31° của nút 2."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wh import *
A=args();S=reset();FPS=24;N=5*FPS;S.frame_start=1;S.frame_end=N
M=materials();build(M);LD=[m for m in bpy.data.meshes if m.name.startswith('load')];X=LANE(3)
r,l=agv(M,'r0',LD[1]);o,m=lobe(1,R=34);aim_lobe(o,1);lobe_key(m,1,1);lobe_time(m,1,N);lin(m.node_tree)
C=camera(30,dof=5,fstop=4)
K=[(0,(X+.95,20.4,.8)),(5,(X+1.05,21.4,1.0))];Q=[(0,(X,13.0,1.1)),(5,(X-.2,17.2,.9))]
for f in range(1,N+1):
    t=(f-1)/FPS;r.location=(X-.25,11.6+1.5*t,0);r.keyframe_insert('location',frame=f);cam_at(C,f,path(K,t),path(Q,t),focus=(path(K,t)-Vector((X,12.2+1.5*t,.4))).length)
setup_render(A,S)
if A.get('track'):track(S,{'r0':lambda:r.matrix_world.translation+Vector((0,0,1.45))},A['track'],1,N)
render(A,S,'s3c')
