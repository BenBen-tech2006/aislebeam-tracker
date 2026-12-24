"""Cảnh 3n (6,5 s): nhìn dọc dãy kệ; trạm trần -> nút 2 -> búp −31° -> robot. Đường chuyển tiếp vẽ 2D khi ráp."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wh import *
A=args();S=reset();FPS=24;N=156;S.frame_start=1;S.frame_end=N
M=materials();build(M,ceiling=False,wall1=False);LD=[m for m in bpy.data.meshes if m.name.startswith('load')];X=LANE(3)
r,l=agv(M,'r0',LD[1]);o2,_=agv(M,'r1',LD[4]);o,m=lobe(1,R=40);aim_lobe(o,1);z,zm=zone();TON=2.7
zm.node_tree.nodes['str'].outputs[0].default_value=.5
for f in range(1,N+1):
    t=(f-1)/FPS;drive(r,[(28.6,2.4,0),(X,2.4,0),(X,30,0)],t);r.keyframe_insert('location',frame=f);r.keyframe_insert('rotation_euler',frame=f);o2.location=(LANE(6),9+1.5*t,0);o2.keyframe_insert('location',frame=f)
    lobe_key(m,f,smooth((t-TON)/.8))
lobe_time(m,1,N);lin(m.node_tree)
C=camera(28)
K=[(0,(23.5,36.0,18.0)),(6.5,(20.9,34.5,19.5))];Q=[(0,(25.0,9.0,3.6)),(6.5,(23.4,9.5,2.8))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(Q,t))
setup_render(A,S)
if A.get('track'):track(S,{'cell':(CELLS[1][0],CELLS[1][1],9.45),'node':NODES[1],'r0':lambda:r.matrix_world.translation+Vector((0,0,1.5)),'zone':(20.4,16,0)},A['track'],1,N)
render(A,S,'s3n')
