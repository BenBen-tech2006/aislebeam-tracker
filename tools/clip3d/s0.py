"""Cảnh mở đầu (8 s): trọn bộ nút AisleBeam, các mạch ghép lại thành một khối rồi phát búp sóng.
Mảng, Butler, board điều khiển theo bản thiết kế; vỏ hộp, cáp và khối RF là minh họa."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
from mcu_step import mcu_step
import wh
A=args();S=reset();FPS=24;N=8*FPS;S.frame_start=1;S.frame_end=N
M=mats();[emis(m).__getitem__('Metallic').__setattr__('default_value',.25) for m in(M.gold,M.cu)];stage(.7,z=-15);H=empty()
wht=mat('vo','#e9ecea',.42,coat=.25);dk=mat('den','#15211d',.5);led=mat('led','#0b5c4f',.4,emit='#7ee2a8',es=1);cab=mat('cap','#2b2f33',.5);rfm=mat('rf','#b9c0c4',.35,.9)
def part():e=empty(parent=H);r=empty(parent=e);r.rotation_euler=(math.pi/2,0,math.pi);return e,r   # trục z của mạch -> +y (mặt trước)
E={}
E['bezel'],_=part();E['arr'],ra=part();E['bh'],rb=part();E['bv'],rv=part();E['mcu'],rm=part();E['rf'],_=part();E['shell'],_=part()
G=array(M,ra);cu,PH=butler(M,rb);_,PV=butler(M,rv);Q=mcu_step(M,rm)
def frame(b,W,Z,w,z,y0,y1,m):   # khung chữ nhật có cửa sổ
    for x,wx in(((W+w)/4,(W-w)/2),(-(W+w)/4,(W-w)/2)):b.box((x,(y0+y1)/2,0),(wx,y1-y0,Z),m)
    for q in((Z+z)/4,-(Z+z)/4):b.box((0,(y0+y1)/2,q),(w,y1-y0,(Z-z)/2),m)
b=MB();frame(b,36,20,31,10.6,-.2,1.05,wht);b.obj('bez',parent=E['bezel'],bevel=.18)
b=MB();b.box((0,1.07,8.1),(7,.06,.5),led);b.obj('ledbar',parent=E['bezel'])
b=MB();frame(b,36,20,34.8,18.8,-11.6,-.25,wht);b.box((0,-11.9,0),(36,.6,20),wht);b.obj('shell',parent=E['shell'],bevel=.2)
b=MB()
for i in range(15):b.box((-14+2*i,-12.7,0),(.35,1.1,15),rfm)
b.obj('fin',parent=E['shell'],bevel=.05)
b=MB();b.box((0,-10.3,0),(9,1.3,6),rfm)
for x in(-3,3):b.cyl((x,-9.4,2),.3,.6,M.sma,20,'y')
b.obj('rf',parent=E['rf'],bevel=.08)
#            vị trí cuối, độ tách, lúc bắt đầu ghép
POS=dict(bezel=(0,24,2.7),arr=(0,13,2.0),bh=(-2.6,4,1.3),bv=(-5.0,-5,.9),mcu=(-8.6,-13,1.1),rf=(0,-19,1.7),shell=(0,-29,2.4));D=1.7
LX=[0,1.6,3.6,6.2]                    # tách thêm bốn lớp của mảng
def off(k,t):y,d,t0=POS[k];return y+d*(1-smooth((t-t0)/D))
for f in range(1,N+1):
    t=(f-1)/FPS
    for k in E:E[k].location=(0,off(k,t),0);E[k].keyframe_insert('location',frame=f)
    for i,g in enumerate(G):g.location=(0,0,LX[i]*(1-smooth((t-.7)/1.5)));g.keyframe_insert('location',frame=f)
    H.rotation_euler=(0,0,math.radians(3*math.sin(t*.5)));H.keyframe_insert('rotation_euler',frame=f)
    if f==1:NL=emis(led)['Emission Strength']
    NL.default_value=1+22*smooth((t-4.7)/.5);NL.keyframe_insert('default_value',frame=f)
# cáp đồng trục: cập nhật theo vị trí mạch ở từng khung
cb=bpy.data.curves.new('cap','CURVE');cb.dimensions='3D';cb.bevel_depth=.13;cb.bevel_resolution=2;cb.resolution_u=10;cb.materials.append(cab);co=bpy.data.objects.new('cap',cb);S.collection.objects.link(co);co.parent=H
rt=lambda x,y,z:(-x,z,y)              # tọa độ mạch -> tọa độ hộp (cùng phép quay với part())
CB=[]
BN=(8,6,5,4,3,2,1)                     # thứ tự SMA từ trên xuống ở mỗi phân cực; cổng B7 nối tải
for g,(P,k) in enumerate(((PH,'bh'),(PV,'bv'))):
    for i in range(7):
        a=Q(136.5,(114.7,55.8)[g]-8.2*i);p=P[f'B{BN[i]}'];CB.append(('mcu',rt(*a,.95),k,rt(p[0],p[1],-.95),1,-1,None))
    s=1 if g==0 else -1
    for i in range(8):
        p=P[f'A{i+1}'];CB.append((k,rt(p[0],p[1],-.95),'arr',rt((i-3.5)*3.75,-2.4*s,-.15),-1,-1,s))
for _ in CB:sp=cb.splines.new('BEZIER');sp.bezier_points.add(1 if _[6] is None else 2)
def cables(scene,dep=None):
    t=(scene.frame_current-1)/FPS
    for sp,(k0,a,k1,c,s0,s1,side) in zip(cb.splines,CB):
        a=Vector(a)+Vector((0,off(k0,t),0));c=Vector(c)+Vector((0,off(k1,t),0));L=max(.8,min(4,abs(c.y-a.y)*.45));B=sp.bezier_points
        B[0].co=a;B[-1].co=c;v0=Vector((0,s0*L*(.35 if side else 1),0));v1=Vector((0,s1*L*(.35 if side else 1),0))
        B[0].handle_left=a-v0;B[0].handle_right=a+v0;B[-1].handle_left=c+v1;B[-1].handle_right=c-v1
        if side:
            m=Vector(((a.x*.55+c.x*.45),(a.y+c.y)/2,side*8.7));B[1].co=m;B[1].handle_left=m-Vector((0,L*.7,0));B[1].handle_right=m+Vector((0,L*.7,0))
bpy.app.handlers.frame_change_pre.append(cables)
# búp sóng khi đã ghép xong
o,lm=wh.lobe(3,R=34,col='#7ee2a8');o.location=(0,1.2,0);o.scale=(1,1,.6);o.parent=H;wh.lobe_time(lm,1,N,speed=6)
for f in range(1,N+1):wh.lobe_key(lm,f,smooth(((f-1)/FPS-5.2)/1.1)*.75)
wh.lin(lm.node_tree)
b=MB();b.box((0,-150,30),(2400,2,400),mat('nen','#123a31',.95));b.box((0,0,-16.2),(2600,2600,1),mat('nen2','#123a31',.95));b.obj('nen')   # phông nền
area((14,40,22),(30,22),8000,'#fff4e2',aim=(0,0,0));area((-40,-10,20),(8,30),6000,'#cfe8ff',aim=(0,0,0))
C=camera(38);K=[(0,(80,42,29)),(2.6,(58,48,22)),(4.6,(34,56,18)),(8,(16,66,15))];T=[(0,(0,-1.5,-1)),(2.6,(0,-1,.2)),(4.6,(0,-3,2.2)),(8,(0,0,2.4))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(T,t))
setup_render(A,S)
if A.get('track'):w=lambda k,p:(lambda:E[k].matrix_world@Vector(p));track(S,{'arr':w('arr',(0,1,5.6)),'but':w('bh',(0,0,8.6)),'mcu':w('mcu',(0,0,6.6)),'rf':w('rf',(0,0,-3.6)),'shell':w('shell',(0,-6,10.5))},A['track'],1,N)
render(A,S,'s0')
