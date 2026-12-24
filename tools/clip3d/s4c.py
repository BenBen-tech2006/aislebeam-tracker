"""Cảnh 4c (6 s): board điều khiển (MCU + SP8T) 142×122 mm, mặt in từ Gerber; linh kiện là khối minh họa."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
A=args();S=reset();FPS=24;N=6*FPS;S.frame_start=1;S.frame_end=N
M=mats();stage(.75,z=-1.4);root=empty();W,H=14.2,12.25;PX,PY=1100,949
top=mat('mcu',rough=.4,tex='mcu_top.png',coat=.3)
b=MB();b.box((0,0,-.08),(W,H,.158),M.fr4);b.obj('pcb',parent=root)
me=bpy.data.meshes.new('t');me.from_pydata([(-W/2,-H/2,.002),(W/2,-H/2,.002),(W/2,H/2,.002),(-W/2,H/2,.002)],[],[(0,1,2,3)]);u=me.uv_layers.new();u.data.foreach_set('uv',[0,0,1,0,1,1,0,1]);me.materials.append(top);place(me,parent=root)
q=lambda x,y:((x/PX-.5)*W,(.5-y/PY)*H);s=lambda d:d/PX*W
ic=mat('ic','#1a1c1e',.55);sil=mat('sil','#c6cace',.35,.9);wht=mat('leg','#e8e8e2',.5);tan=mat('cap','#b08a5a',.6);seg=mat('seg','#101214',.3,coat=.5);ledg=mat('lg','#00dd22',emit='#35ff7a',es=6);ledo=mat('lo','#8a2a1a',.4)
b=MB()
def B(x0,y0,x1,y1,h,m,pad=0):c=q((x0+x1)/2,(y0+y1)/2);b.box((c[0],c[1],h/2+.004),(s(abs(x1-x0))-pad,s(abs(y1-y0))-pad,h),m)
B(35,70,180,208,.08,M.fr4b);B(46,82,170,200,.31,sil);B(38,12,180,70,.08,M.fr4b)      # ESP32-S3
B(340,403,440,502,.14,ic);B(829,248,860,280,.09,ic);B(829,687,860,719,.09,ic)       # STM32, 2 SP8T
B(606,116,634,190,.15,ic);B(606,762,634,836,.15,ic);B(172,556,202,634,.15,ic)
for y0 in(286,384,481,578):B(607,y0,752,y0+94,.75,seg)
for x,y in((103,279),(194,279),(191,356),(408,730),(408,798),(408,866)):B(x-23,y-23,x+23,y+23,.35,sil);c=q(x,y);b.cyl((c[0],c[1],.45),.17,.25,ic,24)
for x,y in((165,726),(165,802)):B(x-22,y-22,x+22,y+22,.3,ic)
B(20,566,82,634,.32,sil);B(10,846,122,912,1.05,ic);B(452,762,544,836,.5,M.white)
for i in range(8):
    for y0,on in((63,3),(706,3)):B(706,y0+26.6*i-6,727,y0+26.6*i+6,.09,ledg if i==on else ledo)
for y in(222,276,660,714):B(778,y-11,792,y+11,.09,tan)
for x in(797,825,893,921,320,350,427,458):B(x-11,478-6 if x>700 else 548,x+11,478+6 if x>700 else 560,.09,tan)
for x in(290,489):
    for y in(406,436,467,498):B(x-11,y-6,x+11,y+6,.09,tan)
for x0,y0,nx,ny,dx,dy in((215,36,4,1,19.5,0),(306,34,10,2,19.4,19),(510,36,4,1,19.6,0),(596,36,3,1,19.6,0),(35,280,1,14,0,19.4)):
    for i in range(nx):
        for j in range(ny):c=q(x0+i*dx,y0+j*dy);b.cyl((c[0],c[1],.42),.032,.8,M.sma,8);b.box((c[0],c[1],.13),(.25,.25,.25),ic)
b.obj('parts',parent=root,bevel=.012)
sm=MB();sm.box((0,0,.1),(.635,.635,.2),M.sma);sm.cyl((0,0,.55),.31,.75,M.sma,32)
for k in range(7):sm.cyl((0,0,.32+.085*k),.335,.04,M.sma,32)
sm.cyl((0,0,.93),.2,.02,M.teflon,24);sm.cyl((0,0,.945),.05,.04,M.sma,12);me=sm.mesh('sma')
for x,y in [(1050,65+62.5*i) for i in range(7)]+[(1050,515+62.6*i) for i in range(7)]+[(844,51),(844,898)]:c=q(x,y);place(me,(c[0],c[1],0),parent=root)
for f in range(1,N+1):root.rotation_euler=(0,0,math.radians(-34+5*(f-1)/FPS));root.keyframe_insert('rotation_euler',frame=f)
C=camera(50,dof=20,fstop=2.8);K=[(0,(2,-14,5.5)),(6,(0,-18,12))];T=[(0,(2.5,0,0)),(6,(0,0,0))]
for f in range(1,N+1):t=(f-1)/FPS;cam_at(C,f,path(K,t),path(T,t))
setup_render(A,S)
if A.get('track'):
    w=lambda x,y,z:(lambda:root.matrix_world@Vector((*q(x,y),z)));track(S,{'stm':w(390,452,.2),'esp':w(108,140,.35),'sp1':w(844,264,.15),'sp2':w(844,703,.15),'seg':w(680,440,.8)},A['track'],1,N)
render(A,S,'s4c')
