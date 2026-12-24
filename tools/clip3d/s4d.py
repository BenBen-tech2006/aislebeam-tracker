"""Cảnh 4d (8 s): bảy búp mở lần lượt từ mảng, dạng búp lấy từ pattern mô phỏng (công suất tuyến tính)."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
import wh
A=args();S=reset();FPS=24;N=8*FPS;S.frame_start=1;S.frame_end=N
M=mats();[emis(m).__getitem__('Metallic').__setattr__('default_value',.2) for m in(M.gold,M.cu)];stage(.6,z=-6);root=empty();G=array(M,root)
root.rotation_euler=(-math.pi/2,0,0)   # mặt phát +z của mảng -> +y
COL=['#e4572e','#f08a3c','#f4c24a','#e6f5c8','#7ee2a8','#3fb6d6','#4b7df0'];L=[]
for k in range(7):
    o,m=wh.lobe(k,R=30 if k==3 else 30*10**((max(wh.pattern(k).values())-13.47)/11),col=COL[k]);o.scale=(1,1,.55);L.append((o,m));wh.lobe_time(m,1,N,speed=5)
for f in range(1,N+1):
    t=(f-1)/FPS
    for i,k in enumerate((3,2,4,1,5,0,6)):wh.lobe_key(L[k][1],f,smooth((t-.7-.55*i)/.6)*.85)
for o,m in L:wh.lin(m.node_tree)
area((-10,55,30),(40,30),9000,'#fff4e2',aim=(0,0,0));C=camera(35);K=[(0,(-22,38,21)),(4,(-12,45,36)),(8,(0,33,52))];T=[(0,(0,3,0)),(4,(0,11,0)),(8,(0,13.5,0))]   # nhìn từ phía trước để thấy mặt patch
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(T,t))
setup_render(A,S)
if A.get('track'):
    pk=[max(wh.pattern(k),key=wh.pattern(k).get) for k in range(7)];print(pk);track(S,{f'b{k}':(math.sin(math.radians(a))*(18.5 if k in(1,2,3,4,5) else 15),math.cos(math.radians(a))*(18.5 if k in(1,2,3,4,5) else 15),0) for k,a in enumerate(pk)},A['track'],1,N)
render(A,S,'s4d')
