"""Cảnh 3b (12,5 s): robot tới gần vùng yếu ở cuối lối (x≈20, y≈36); nút 2 bật sẵn búp −15° trước 4 s, đúng bảng tra mô phỏng."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wh import *
A=args();S=reset();FPS=24;LEAD=3.6;N=300;S.frame_start=1;S.frame_end=N
M=materials();build(M,ceiling=False,wall1=False);LD=[m for m in bpy.data.meshes if m.name.startswith('load')]
Y0=36.0;TIN=6.0+LEAD;TON=2.0+LEAD;r,l=agv(M,'r0',LD[1]);o2,_=agv(M,'r1',LD[4]);o3,_=agv(M,'r2',LD[7])
o,m=lobe(2,R=58);aim_lobe(o,1);z,zm=zone()
def go(ob,p,t,f,v=1.5):drive(ob,p,max(t,0),v);ob.keyframe_insert('location',frame=f);ob.keyframe_insert('rotation_euler',frame=f)
for f in range(1,N+1):
    t=(f-1)/FPS;go(r,[(18.7-1.5*TIN,Y0,0),(LANE(3),Y0,0),(LANE(3),10,0)],t,f);go(o2,[(LANE(6),8,0),(LANE(6),37.4,0),(50,37.4,0)],t,f);go(o3,[(LANE(1),24,0),(LANE(1),5,0)],t,f)
    lobe_key(m,f,smooth((t-TON)/.7));v=zm.node_tree.nodes['str'].outputs[0];v.default_value=.62-.32*smooth((t-TON-.4)/1);v.keyframe_insert('default_value',frame=f)
lobe_time(m,1,N);lin(m.node_tree)
C=camera(30)
K=[(0,(12.5,49.5,8.0)),(LEAD+1.5,(17.5,49.8,9.6)),(LEAD+5.5,(20.2,50.5,11.6)),(12.5,(22.6,50.2,12.6))];Q=[(0,(9.0,34.4,1.2)),(LEAD+1.5,(15.6,33.8,1.5)),(LEAD+5.5,(20.0,32.4,2.6)),(12.5,(21.2,30.2,3.1))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(Q,t))
setup_render(A,S)
if A.get('track'):track(S,{'r0':lambda:r.matrix_world.translation+Vector((0,0,1.5)),'node':NODES[1],'zone':(20.4,33.5,0)},A['track'],1,N)
render(A,S,'s3b')
