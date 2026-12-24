"""Cảnh 4a (13 s): mảng 2×8 xoay, rồi tách ba lớp mạch."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
from wh import lin
A=args();S=reset();FPS=24;N=13*FPS;S.frame_start=1;S.frame_end=N
M=mats();stage();root=empty((0,0,0));G=array(M,root);OFF=[0,2.2,5.6,9.6]
for f in range(1,N+1):
    t=(f-1)/FPS
    for k,o in enumerate(G):u=smooth((t-4.6-.25*k)/2.2)-smooth((t-11.4)/1.6)*.0;o.location=(0,0,OFF[k]*u);o.keyframe_insert('location',frame=f)
    root.rotation_euler=(0,0,math.radians(-28+4.2*t));root.keyframe_insert('rotation_euler',frame=f)
C=camera(50,dof=40,fstop=2)
K=[(0,(6,-27,10)),(4.4,(2,-37,21)),(8,(0,-50,19)),(13,(-3,-49,15.5))];T=[(0,(1.5,0,0)),(4.4,(0,0,0)),(8,(0,0,4.4)),(13,(0,0,4.6))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(T,t))
setup_render(A,S)
def P(k,x,y,z):return lambda:G[k].matrix_world@Vector((x*U,y*U,z*U))
if A.get('track'):track(S,{'tren':P(3,150,-20,7.6),'giua':P(2,150,-20,5.1),'hoc':P(1,150,-20,2.2),'day':P(0,150,-20,-.4),'pp':P(3,-131,-24,8),'pc':P(2,-131,-24,5.3),'c':P(3,0,0,8)},A['track'],1,N)
render(A,S,'s4a')
