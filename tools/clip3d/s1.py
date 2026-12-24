"""Cảnh 1 (12 s): robot dừng giữa lối vì mất sóng, hai robot phía sau dừng theo."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wh import *
A=args();S=reset();FPS=24;N=12*FPS;S.frame_start=1;S.frame_end=N
M=materials();build(M,ceiling=True);LD=[m for m in bpy.data.meshes if m.name.startswith('load')]
X=LANE(3);R=[agv(M,f'r{i}',LD[k]) for i,k in enumerate((1,7,4))]
V=1.5;T0=5.0   # giây mất sóng
def ypos(i,t):
    ts=T0+.35*i;y0=[8.6,5.6,2.6][i];d=.8;v=V
    return y0+(v*t if t<ts else v*ts+v*(t-ts)-.5*v/d*(t-ts)**2 if t<ts+d else v*ts+.5*v*d)
for f in range(1,N+1):
    t=(f-1)/FPS
    for i,(r,l) in enumerate(R):r.location=(X,ypos(i,t),0);r.keyframe_insert('location',frame=f)
for i,(r,l) in enumerate(R):
    ts=T0+.35*i;c='#ff2a1a' if i==0 else '#ffa31a';led_key(l,1,'#23e58a',12);led_key(l,int(ts*FPS),'#23e58a',12)
    f=int(ts*FPS)+2;led_key(l,f,c,22)
    if i==0:
        k=0
        while f<N:led_key(l,f,c,22 if k%2==0 else 4);f+=9;k+=1
C=camera(30,dof=5,fstop=2.8)
K=[(0,(X+.95,17.8,.55)),(5,(X+1.05,20.6,.75)),(8,(X+1.1,21.2,1.5)),(12,(X+.9,21.6,2.5))];Q=[(0,(X,8.6,.8)),(5,(X-.05,16.3,.75)),(8,(X-.05,15.4,.7)),(12,(X-.1,12.8,.6))]
for f in range(1,N+1):
    t=(f-1)/FPS;cam_at(C,f,path(K,t),path(Q,t),focus=(path(K,t)-Vector((X,ypos(0,t)+.6,.4))).length)
setup_render(A,S)
if A.get('track'):track(S,{'r0':lambda:R[0][0].matrix_world.translation+Vector((0,0,1.45)),'r1':lambda:R[1][0].matrix_world.translation+Vector((0,0,1.6)),'r2':lambda:R[2][0].matrix_world.translation+Vector((0,0,1.6))},A['track'],1,N)
render(A,S,'s1')
