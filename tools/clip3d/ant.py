"""Mô hình anten nhóm theo kích thước HFSS (đơn vị 1 = 10 mm)."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
U=.1;C4=math.sqrt(.5)
V=dict(px=26.825/2,py=33.575/2,cp=7.9,dx=25.3/2,dy=29.3/2,cd=8.2,W=37.5,L=48,rf=7.375,rp=.45,ra=.95,rs=.65,wg1=3.5,wg2=2.825,go=2.05,lg=1.975,rim=4.35,tr=.475)
octa=lambda a,b,c:[(a,b-c),(a-c,b),(-(a-c),b),(-a,b-c),(-a,-(b-c)),(-(a-c),-b),(a-c,-b),(a,-(b-c))]
rot=lambda x,y:((x-y)*C4,(x+y)*C4)
class Q:pass
def mats():
    M=Q();M.fr4=mat('fr4','#1c6a45',.55,coat=.12);M.fr4b=mat('fr4b','#175638',.55,coat=.12);M.cu=mat('cu','#d9782a',.36,1);M.gold=mat('gold','#f2b632',.34,1);M.gnd=mat('gnd','#b98a56',.35,1);M.pin=mat('pin','#c8322c',.3,.6);M.gam=mat('gam','#9a62c4',.3,.6);M.alu=mat('alu','#c9ced2',.25,1);M.dark=mat('dark','#15181a',.4,coat=.3);M.white=mat('white','#e9edeb',.4);M.teflon=mat('tef','#f4f2ea',.5);M.sma=mat('sma','#e2b14a',.25,1);return M
def stage(power=1.0,floor=True,z=-3):
    S=bpy.context.scene;w=S.world
    try:w.use_nodes=True
    except Exception:pass
    n=w.node_tree.nodes;L=w.node_tree.links;bg=next((x for x in n if x.type=='BACKGROUND'),None)
    if not bg:
        bg=n.new('ShaderNodeBackground');wo=next((x for x in n if x.type=='OUTPUT_WORLD'),None) or n.new('ShaderNodeOutputWorld');L.new(bg.outputs[0],wo.inputs[0])
    tc=n.new('ShaderNodeTexCoord');sp=n.new('ShaderNodeSeparateXYZ');cr=n.new('ShaderNodeValToRGB');L.new(tc.outputs['Generated'],sp.inputs[0]);mr=n.new('ShaderNodeMapRange');mr.inputs[1].default_value=-1;L.new(sp.outputs[2],mr.inputs[0]);L.new(mr.outputs[0],cr.inputs[0]);lp=n.new('ShaderNodeLightPath');gm=n.new('ShaderNodeMapRange');gm.inputs[3].default_value=.75;gm.inputs[4].default_value=1.9;L.new(lp.outputs['Is Glossy Ray'],gm.inputs[0]);L.new(gm.outputs[0],bg.inputs[1]);L.new(cr.outputs[0],bg.inputs[0])
    e=cr.color_ramp.elements;e[0].position=0;e[0].color=srgb('#0b241e');e[1].position=1;e[1].color=srgb('#dfe9e6')
    for p,c in((.45,'#16382f'),(.62,'#9db4ae')):q=e.new(p);q.color=srgb(c)
    if floor:
        b=MB();sm=mat('stage','#123a31',.95);emis(sm)['Specular IOR Level'].default_value=0;b.box((0,0,z-.5),(900,900,1),sm);b.obj('stage')
    ls=[area((-14,-16,26),(16,10),7000*power,'#fff3e0',aim=(0,0,0)),area((24,8,18),(5,22),5200*power,'#cfe8ff',aim=(0,0,0)),area((-6,30,14),(34,3),5200*power,'#ffffff',aim=(0,0,1)),area((0,-30,6),(30,2),1200*power,'#e6f5c8',aim=(0,0,0))]
    for l in ls:l.visible_glossy=False
def prism(b,pts,z0,z1,m):
    i=len(b.v);n=len(pts);k=b.mi(m)
    for z in(z0,z1):b.v+=[(x*U,y*U,z*U) for x,y in pts]
    b.f.append([i+q for q in range(n)][::-1]);b.f.append([i+n+q for q in range(n)])
    for q in range(n):r=(q+1)%n;b.f.append([i+q,i+r,i+n+r,i+n+q])
    b.m+=[k]*(n+2);b.sm+=[False]*(n+2);b.uv+=[(.5,.5)]*(2*n+4*n)
def gam(q):
    r,go,lg,a,b=V['rf'],V['go'],V['lg'],V['wg1']/2,V['wg2']/2
    p=[(-(r+go),-a),(-(r+go),a),(-(r-lg),b),(-(r-lg),-b)]
    if q==1:p=[(-x,y) for x,y in p][::-1]
    if q==2:p=[(y,x) for x,y in p][::-1]
    if q==3:p=[(y,-x) for x,y in p]
    return [rot(*u) for u in p][::-1]
PINS=[rot(-V['rf'],0),rot(V['rf'],0),rot(0,-V['rf']),rot(0,V['rf'])]
def array(M,parent=None,nx=8,ny=2):
    """Trả 4 nhóm lớp: đáy, hộc phản xạ, lớp giữa, lớp trên (mỗi nhóm một object để tách lớp)."""
    G=[MB() for _ in range(4)];W,L=V['W'],V['L'];e=.12
    for i in range(nx):
        for j in range(ny):
            cx,cy=(i-(nx-1)/2)*W,(j-(ny-1)/2)*L;T=lambda p:[(x+cx,y+cy) for x,y in p];R=lambda a,b:T([(a,-b),(a,b),(-a,b),(-a,-b)][::-1][::-1])
            sq=lambda x0,y0,x1,y1:T([(x0,y0),(x1,y0),(x1,y1),(x0,y1)])
            g=.12;a,b=W/2-g,L/2-g
            prism(G[0],sq(-a,-b,a,b),-.8,0,M.fr4);prism(G[0],sq(-a,-b,a,b),0,.07,M.gnd)
            for p in PINS:
                G[0].cyl(((p[0]+cx)*U,(p[1]+cy)*U,.08*U),V['ra']*U,.04*U,M.dark,20);G[0].cyl(((p[0]+cx)*U,(p[1]+cy)*U,2.45*U),V['rp']*U,4.9*U,M.pin,16)
            G[0].cyl((cx*U,cy*U,2.6*U),V['rs']*U,5.2*U,M.alu,20)
            t=V['tr'];h=V['rim']
            for q in(sq(-a,-b,a,-b+t),sq(-a,b-t,a,b),sq(-a,-b+t,-a+t,b-t),sq(a-t,-b+t,a,b-t)):prism(G[1],q,.1,h,M.alu)
            prism(G[2],sq(-a,-b,a,b),4.9,5.3,M.fr4b);prism(G[2],T(octa(V['px'],V['py'],V['cp'])),5.3,5.3+e,M.cu)
            for q in range(4):prism(G[2],T(gam(q)),4.9-e,4.9,M.gam)
            prism(G[3],sq(-a,-b,a,b),7.2,8,M.fr4);prism(G[3],T(octa(V['dx'],V['dy'],V['cd'])),8,8+e,M.gold)
    return [g.obj(f'lop{i}',parent=parent) for i,g in enumerate(G)]
def butler(M,parent=None):
    d=json.load(open(DATA+'/butler.json'));X,Y=d['outline'][0][0],d['outline'][1][1]
    b=MB();b.box((0,0,-.08),(X*U,Y*U,.16),M.fr4);b.box((0,0,-.1635),(X*U-.02,Y*U-.02,.004),M.gnd);bd=b.obj('board',parent=parent)
    cu=bpy.data.curves.new('cu','CURVE');cu.dimensions='2D';cu.fill_mode='BOTH';cu.extrude=.006
    for p in d['top']:
        s=cu.splines.new('POLY');s.points.add(len(p)-1)
        for q,(x,y) in zip(s.points,p):q.co=((x-X/2)*U,(y-Y/2)*U,0,1)
        s.use_cyclic_u=True
    m=mat('cuflow','#df8a34',.38,1);cu.materials.append(m);o=bpy.data.objects.new('cu',cu);bpy.context.scene.collection.objects.link(o);o.location=(0,0,.006);o.parent=parent
    b=MB()
    for x,y,r in d['drill']:b.cyl(((x-X/2)*U,(y-Y/2)*U,.004),r*U,.02,M.dark if r<.8 else M.alu,16)
    b.obj('via',parent=parent)
    P={}
    for n,x,y in d['ports']:
        x,y=(x-X/2)*U,(y-Y/2)*U;P[n]=(x,y,0);s=MB();s.box((0,0,-.27),(.635,.635,.2),M.sma);s.cyl((0,0,-.62),.31,.6,M.sma,32)
        for k in range(6):s.cyl((0,0,-.45-.07*k),.335,.035,M.sma,32)
        s.cyl((0,0,-.925),.2,.02,M.teflon,24);s.cyl((0,0,-.94),.05,.04,M.sma,12);s.cyl((0,0,.03),.065,.09,M.alu,14)
        for a in(-.254,.254):
            for c in(-.254,.254):s.cyl((a,c,.02),.05,.07,M.alu,12)
        s.obj('sma',(x,y,0),parent=parent)
    return m,P
def flow(m,src,f0,f1,fps=24,speed=5):
    """Sóng sáng lan trên đường đồng từ cổng src (chỉ minh họa đường tín hiệu)."""
    n=m.node_tree.nodes;L=m.node_tree.links;b=next(x for x in n if x.type=='BSDF_PRINCIPLED');g=n.new('ShaderNodeNewGeometry');tc=n.new('ShaderNodeTexCoord');d=n.new('ShaderNodeVectorMath');d.operation='DISTANCE';L.new(tc.outputs['Object'],d.inputs[0]);d.inputs[1].default_value=src
    def F(op,a,c):
        x=n.new('ShaderNodeMath');x.operation=op
        for i,q in enumerate((a,c)):
            if isinstance(q,(int,float)):x.inputs[i].default_value=q
            else:L.new(q,x.inputs[i])
        return x.outputs[0]
    t=n.new('ShaderNodeValue');dist=d.outputs['Value'];s=F('SINE',F('MULTIPLY',F('SUBTRACT',dist,t.outputs[0]),2*math.pi/2.6),0);p=F('POWER',F('ADD',F('MULTIPLY',s,.5),.5),5);p=F('MULTIPLY',p,F('LESS_THAN',dist,t.outputs[0]))
    L.new(F('MULTIPLY',p,7),b.inputs['Emission Strength']);b.inputs['Emission Color'].default_value=srgb('#ffd27a')
    for f in(f0,f1):t.outputs[0].default_value=(f-f0)/fps*speed;t.outputs[0].keyframe_insert('default_value',frame=f)

def mcu(M,root):
    """Board điều khiển 142×122 mm: mặt in từ Gerber, linh kiện là khối minh họa. Trả hàm đổi pixel Gerber -> tọa độ."""
    W,H=14.2,12.25;PX,PY=1100,949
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
    return q
