"""Cảnh 3d (8,5 s): robot ra khỏi vùng yếu; nút 1 (búp +15°) tắt sau đó."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wh import *
A=args();S=reset();FPS=24;N=204;S.frame_start=1;S.frame_end=N
M=materials();build(M,ceiling=False,wall1=False);LD=[m for m in bpy.data.meshes if m.name.startswith('load')]
r,l=agv(M,'r0',LD[1]);o,m=lobe(4,R=58);aim_lobe(o,0);z,zm=zone();TOUT=3.9
for f in range(1,N+1):
    t=(f-1)/FPS;drive(r,[(LANE(3),32.6,0),(LANE(3),36.4,0),(44,36.4,0)],t);r.keyframe_insert('location',frame=f);r.keyframe_insert('rotation_euler',frame=f)
    lobe_key(m,f,1-smooth((t-TOUT)/.7));v=zm.node_tree.nodes['str'].outputs[0];v.default_value=.3+.3*smooth((t-TOUT)/.8);v.keyframe_insert('default_value',frame=f)
lobe_time(m,1,N);lin(m.node_tree)
C=camera(30)
K=[(0,(25.5,47.0,7.0)),(5.5,(28.5,46.5,6.2)),(8.5,(31.5,46.6,6.6))];Q=[(0,(20.2,32,2.6)),(5.5,(23.0,34,1.8)),(8.5,(26.0,34.4,1.6))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(Q,t))
setup_render(A,S)
if A.get('track'):track(S,{'r0':lambda:r.matrix_world.translation+Vector((0,0,1.5)),'node':NODES[0]},A['track'],1,N)
render(A,S,'s3d')
