"""Kho 60×40×10 m đúng hình học mô phỏng: 12 kệ cao 8 m, 3 nút ở y=0,3 z=9,5, 3 cell trần y=19."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import random
RX=[4+4.5*i for i in range(12)];NODES=[(11.35,.3,9.5),(29.35,.3,9.5),(47.35,.3,9.5)];CELLS=[(11.35,19),(29.35,19),(47.35,19)];TILT=25
LANE=lambda i:RX[i]+1.2+1.65   # tim lối sau kệ i
class Mats:pass
def materials():
    M=Mats()
    M.floor=mat('floor',rough=.4,tex='floor.jpg',scale=1/12,rtex='floor_r.png',obj=True)
    M.wall=mat('wall','#c9ced0',.6);M.wall2=mat('wall2','#9aa3a8',.5,.4);M.steel=mat('steel','#6d7478',.4,.8);M.roof=mat('roof','#aeb5b8',.7)
    M.up=mat('up','#1c4f8f',.42,.15,coat=.3);M.beam=mat('beam','#e0661a',.42,.1,coat=.3);M.mesh=mat('mesh','#8f979b',.45,.7)
    M.cart=[mat(f'cart{i}',rough=.82,tex=f'carton{i}.png',rnd=.16) for i in range(4)]
    M.wood=mat('wood',rough=.8,tex='wood.png',rnd=.15);M.wrap=mat('wrap','#dfe8ec',.12,0,alpha=.22);M.blue=mat('tote','#2a5fa8',.45);M.grey=mat('tote2','#5c666b',.5)
    M.yel=mat('yel','#e9b30c',.55);M.white=mat('white','#eef1f0',.35,coat=.5);M.dark=mat('dark','#1b2022',.45,coat=.2);M.rub=mat('rub','#111314',.85);M.green=mat('green','#00463c',.35,coat=.6);M.red=mat('red','#b3140e',.35,coat=.5)
    M.glass=mat('glass','#07090c',.08,.3);M.led=mat('ledw','#ffffff',emit='#fff6e6',es=14);M.fr4=mat('fr4','#1f6b45',.35,coat=.4);M.cu=mat('cu','#e0a03c',.3,.9);M.alu=mat('alu','#c4c9cc',.32,.9)
    return M
def loads(M,rng):
    """8 kiểu pallet hàng 1,15×1,0 m, cao ≤1,25 m"""
    out=[]
    for k in range(8):
        b=MB()
        for x in(-.45,0,.45):
            for y in(-.5,0,.5):b.box((x,y,.065),(.1,.12,.09),M.wood)
        for i in range(6):b.box((-.45+.18*i,0,.125),(.12,1.15,.025),M.wood)
        for x in(-.45,0,.45):b.box((x,0,.01),(.1,1.15,.02),M.wood)
        z=.14
        if k==6:
            for l in range(3):
                for i in range(2):
                    for j in range(3):b.box((-.25+.5*i,-.37+.37*j,z+.16),(.46,.34,.3),M.blue if(i+j+l)%3 else M.grey)
                z+=.33
        else:
            nx,ny,h=[(2,2,.36),(2,3,.3),(3,3,.25),(1,2,.5),(2,3,.4),(3,4,.3),(0,0,0),(2,2,.55)][k];c=M.cart[k%4]
            for l in range(max(2,int(1.15/h))-(k%3==1)):
                for i in range(nx):
                    for j in range(ny):
                        if l>1 and rng.random()<.1:continue
                        b.box((-.48+(.96/nx)*(i+.5),-.55+(1.1/ny)*(j+.5),z+h/2),(.96/nx-.012,1.1/ny-.012,h-.006),c,rz=rng.uniform(-.012,.012))
                z+=h
        out.append(b.mesh(f'load{k}'))
    return out
def rack(M):
    b=MB();L=28;n=10
    for i in range(n+1):
        y=i*L/n
        for x in(.05,1.15):b.box((x,y,4),(.09,.07,8),M.up);b.box((x,y,.01),(.16,.16,.02),M.steel)
        for z in range(8):
            b.box((.6,y,.35+z),(1.05,.03,.04),M.up)
    for lv in(1.62,3.24,4.86,6.48):
        for x in(.05,1.15):b.box((x,L/2,lv-.06),(.05,L,.12),M.beam)
        for i in range(n):b.box((.6,(i+.5)*L/n,lv+.005),(1.05,L/n-.12,.012),M.mesh)
    for x in(.05,1.15):b.box((x,L/2,.06),(.05,L,.1),M.beam)
    for x in(-.12,1.32):b.box((x,-.12,.22),(.1,.3,.44),M.yel)
    return b.mesh('rack')
def build(M,ceiling=True,wall0=True,seed=3,fill=.93,wall1=True):
    rng=random.Random(seed);S=bpy.context.scene
    f=MB();f.box((30,20,-.05),(90,70,.1),M.floor);f.obj('floor')
    ln=MB()
    for i in range(11):
        for d in(-1.35,1.35):ln.box((LANE(i)+d,19,.002),(.08,28,.004),M.yel)
    for y in(.9,4.2,33.9,38.9):ln.box((30,y,.002),(58,.1,.004),M.yel)
    ln.obj('lines')
    W=MB()
    if wall0:W.box((30,-.1,5.25),(60.4,.2,10.5),M.wall)
    if wall1:W.box((30,40.1,5.25),(60.4,.2,10.5),M.wall);W.box((30,40-.02,.8),(60,.05,1.6),M.wall2)
    W.box((-.1,20,5.25),(.2,40,10.5),M.wall);W.box((60.1,20,5.25),(.2,40,10.5),M.wall)
    for x in range(0,61,3):
        if wall1:W.box((x,39.93,5),(.08,.1,10),M.wall2)
        if wall0:W.box((x,.05,5),(.08,.1,10),M.wall2)
    W.obj('wall')
    C=MB()
    for x in(2.35,11.35,20.35,29.35,38.35,47.35,56.35):
        C.box((x,.02,5),(.28,.3,10),M.steel)
        if wall1:C.box((x,39.9,5),(.28,.3,10),M.steel)
    C.obj('col')
    if ceiling:
        r=MB();r.box((30,20,10.4),(60,40,.1),M.roof)
        for y in range(0,41,5):
            r.box((30,y,10.25),(60,.12,.12),M.steel);r.box((30,y,9.85),(60,.08,.08),M.steel)
            for x in range(0,60,2):r.box((x+1,y,10.05),(.04,.04,.4),M.steel)
        for i in range(11):
            for j in range(7):r.box((LANE(i),4+j*5.3,9.68),(.16,1.5,.05),M.led);r.box((LANE(i),4+j*5.3,9.74),(.22,1.56,.07),M.white)
        r.obj('roof')
        for i in range(11):area((LANE(i),19.5,9.6),(.5,34),1100,'#fff4e2',rot=(0,0,0),spread=150)
        for y in(2.5,36.5):area((30,y,9.6),(56,.6),1500,'#fff4e2',rot=(0,0,0),spread=150)
    else:
        area((30,20,26),(60,40),14000,'#fff6ea',rot=(0,0,0));area((-10,-12,22),(20,20),6000,'#dcebff',aim=(25,15,0))
    R=rack(M);LD=loads(M,rng)
    for x in RX:
        place(R,(x,5,0))
        for i in range(10):
            for lv in(.12,1.63,3.25,4.87,6.49):
                for d in(.72,2.08):
                    if rng.random()<fill:
                        h=rng.uniform(.8,1.0) if lv<6 else rng.uniform(.75,1.05)
                        place(rng.choice(LD),(x+.6+rng.uniform(-.03,.03),5+i*2.8+d+rng.uniform(-.04,.04),lv),(0,0,rng.choice((0,math.pi))+rng.uniform(-.02,.02)),scale=(1,1,h))
    for c in CELLS:cell(M,c)
    for i,n in enumerate(NODES):node(M,n)
    w=S.world
    try:w.use_nodes=True
    except Exception:pass
    bg=next((x for x in w.node_tree.nodes if x.type=='BACKGROUND'),None) or w.node_tree.nodes.new('ShaderNodeBackground');bg.inputs[0].default_value=srgb('#aebfcd');bg.inputs[1].default_value=.35
def cell(M,c):
    """Trạm 5G treo trần, vẽ lớn hơn thật cho dễ nhìn (cùng mô hình với hình bìa thuyết minh)."""
    cr=mat('cellring','#00463c',rough=.35);cl=mat('cellled','#7ee2a8',emit='#7ee2a8',es=3.5);p=(c[0],c[1],9.45)
    b=MB();b.cyl((0,0,0),.62,.2,M.white,56);b.cyl((0,0,0),.635,.08,cr,56);b.cyl((0,0,.115),.34,.04,M.white,56);b.cyl((0,0,.14),.14,.02,cl,32)
    b.cyl((0,0,.3),.055,.36,M.steel);b.cyl((0,0,.5),.16,.05,M.steel,32);o=b.obj('cell',p,bevel=.02)
    for R,w in((.98,.045),(1.38,.035)):bpy.ops.mesh.primitive_torus_add(major_radius=R,minor_radius=w,major_segments=72,location=p);bpy.context.object.data.materials.append(cl)
    return o
def node(M,p):
    """Vỏ nút AisleBeam: mảng 300×96 mm phía trước, hộp mạch phía sau, giá đỡ lên cột."""
    e=empty(p);e.rotation_euler=(-math.radians(TILT),0,0)
    b=MB();b.box((0,-.045,0),(.36,.07,.24),M.white);b.box((0,-.005,0),(.33,.012,.126),M.dark);b.obj('nodebox',bevel=.008,parent=e)
    a=MB();a.box((0,.004,0),(.3,.0088,.096),M.fr4)
    for i in range(8):
        for j in range(2):a.cyl((-.13125+.0375*i,.009,-.024+.048*j),.0135,.0006,M.cu,8,'y')
    a.obj('arr',parent=e)
    q=MB()
    for x in(-.17,.17):
        for z in(-.108,.108):q.cyl((x,-.007,z),.0055,.006,M.alu,6,'y')
    q.cyl((.12,-.012,-.135),.011,.05,M.dark,20);q.cyl((-.12,-.012,-.135),.011,.05,M.dark,20);q.box((0,-.009,.088),(.07,.003,.014),M.green);q.obj('scr',parent=e)
    cb=bpy.data.curves.new('cab','CURVE');cb.dimensions='3D';cb.bevel_depth=.007
    for sx in(-.12,.12):
        sp=cb.splines.new('BEZIER');sp.bezier_points.add(2)
        for bp,c in zip(sp.bezier_points,((sx,-.076,-.125),(sx*.97,-.1,-.3),(sx*.8,-.118,-9.3))):bp.co=c;bp.handle_left_type=bp.handle_right_type='AUTO'
    cb.materials.append(M.rub);co=bpy.data.objects.new('cab',cb);bpy.context.scene.collection.objects.link(co);co.location=p
    g=MB();g.box((0,-.13,-.02),(.05,.14,.05),M.alu);g.obj('br',parent=e,bevel=.004);return e
def agv(M,name,load=None):
    """AGV nâng pallet 1,2×0,8 m; anten omni cao 0,5 m."""
    r=empty();r.name=name;led=mat('led_'+name,'#0a0a0a',emit='#23e58a',es=12)
    b=MB();b.box((0,0,.17),(.84,1.24,.2),M.white);b.obj('body',bevel=.05,seg=4,parent=r)
    b=MB();b.box((0,0,.07),(.8,1.2,.06),M.dark);b.box((0,0,.285),(.74,1.12,.03),M.dark)
    b.box((0,.632,.16),(.5,.02,.07),M.glass);b.box((0,.632,.21),(.6,.012,.012),M.glass);b.obj('trim',bevel=.012,parent=r)
    b=MB()
    for sx in(-1,1):b.box((sx*.4215,0,.235),(.006,1.1,.018),led);b.box((sx*.424,.0,.15),(.004,.62,.09),M.green)
    b.box((0,.624,.235),(.72,.006,.018),led);b.box((0,-.624,.235),(.72,.006,.018),led);b.obj('ledstrip',parent=r)
    b=MB()
    for sx in(-1,1):
        for y in(-.42,.42):b.cyl((sx*.3,y,.07),.07,.05,M.rub,24,'x')
    b.cyl((.36,.56,.315),.022,.03,M.red);b.cyl((-.33,.54,.33),.035,.06,M.glass,28);b.obj('wheels',parent=r)
    b=MB();b.cyl((.38,-.58,.34),.018,.08,M.dark);b.cyl((.38,-.58,.44),.007,.16,M.rub);b.obj('ant',parent=r)
    if load is not None:place(load,(0,-.02,.3),parent=r,scale=(.72,.98,.8))
    return r,led
def led_key(led,f,col,es):
    i=emis(led);i['Emission Color'].default_value=srgb(col);i['Emission Strength'].default_value=es
    i['Emission Color'].keyframe_insert('default_value',frame=f);i['Emission Strength'].keyframe_insert('default_value',frame=f)
def pattern(k):
    import glob;p=[l.split(',') for l in open(sorted(glob.glob(DATA+'/pat/beam_%d*.csv'%k))[0]) if l.strip() and l[0] in '-0123456789'];return {int(float(a)):float(g) for a,g in p}
def lobe(k,R=14,col='#7ee2a8',name=None,floor_db=11,na=121,ne=33):
    """Búp k từ pattern mô phỏng (cắt ngang) × dạng đứng HPBW 36°; bán kính theo dB."""
    G=pattern(k);mx=max(G.values());v=[];f=[];cols=[]
    for i in range(na):
        ph=-88+176*i/(na-1);g=G[int(round(ph))]-mx
        for j in range(ne):
            th=-60+120*j/(ne-1);d=g-min(12*(th/36)**2,40);r=R*10**(max(d,-40)/floor_db)
            p,t=math.radians(ph),math.radians(th);v.append((r*math.sin(p)*math.cos(t),r*math.cos(p)*math.cos(t),r*math.sin(t)))
    for i in range(na-1):
        for j in range(ne-1):a=i*ne+j;f.append((a,a+ne,a+ne+1,a+1))
    me=bpy.data.meshes.new(name or f'lobe{k}');me.from_pydata(v,[],f);me.polygons.foreach_set('use_smooth',[True]*len(f));me.validate();me.update()
    m=bpy.data.materials.new('lobe');
    try:m.use_nodes=True
    except Exception:pass
    n=m.node_tree.nodes;L=m.node_tree.links;n.clear();out=n.new('ShaderNodeOutputMaterial');mix=n.new('ShaderNodeMixShader');tr=n.new('ShaderNodeBsdfTransparent');em=n.new('ShaderNodeEmission')
    em.inputs[0].default_value=srgb(col);em.inputs[1].default_value=1.6
    lw=n.new('ShaderNodeLayerWeight');lw.inputs[0].default_value=.35;tc=n.new('ShaderNodeTexCoord');ln=n.new('ShaderNodeVectorMath');ln.operation='LENGTH';L.new(tc.outputs['Object'],ln.inputs[0])
    def M2(op,a,b,**k):
        x=n.new('ShaderNodeMath');x.operation=op
        for i,q in enumerate((a,b)):
            if isinstance(q,(int,float)):x.inputs[i].default_value=q
            else:L.new(q,x.inputs[i])
        return x.outputs[0]
    tv=n.new('ShaderNodeValue');tv.name='time';st=n.new('ShaderNodeValue');st.name='str'
    dist=ln.outputs['Value'];wave=M2('SINE',M2('MULTIPLY',M2('SUBTRACT',dist,tv.outputs[0]),2*math.pi/1.5),0);wave=M2('MULTIPLY',M2('POWER',M2('ADD',M2('MULTIPLY',wave,.5),.5),4),.16)
    front=M2('LESS_THAN',dist,M2('MULTIPLY',st.outputs[0],R*1.05));fade=M2('SUBTRACT',1.05,M2('DIVIDE',dist,R*1.25))
    fac=M2('MULTIPLY',M2('ADD',M2('ADD',M2('MULTIPLY',lw.outputs['Facing'],.34),.035),wave),M2('MULTIPLY',fade,M2('MULTIPLY',front,st.outputs[0])))
    L.new(fac,mix.inputs[0]);L.new(tr.outputs[0],mix.inputs[1]);L.new(em.outputs[0],mix.inputs[2]);L.new(mix.outputs[0],out.inputs[0])
    try:m.surface_render_method='BLENDED';m.use_transparent_shadow=True
    except Exception as e:print(e)
    me.materials.append(m);o=place(me);o.visible_shadow=False
    try:o.visible_diffuse=False;o.visible_glossy=False
    except Exception:pass
    tv.outputs[0].default_value=0
    return o,m
def lobe_key(m,f,s,t=None):
    v=m.node_tree.nodes['str'].outputs[0];v.default_value=s;v.keyframe_insert('default_value',frame=f)
def lobe_time(m,f0,f1,fps=24,speed=5):
    v=m.node_tree.nodes['time'].outputs[0]
    for f in(f0,f1):v.default_value=f/fps*speed;v.keyframe_insert('default_value',frame=f)
def lin(idb):
    """Đặt nội suy tuyến tính cho mọi keyframe của một datablock."""
    ad=idb.animation_data
    if not ad or not ad.action:return
    for l in ad.action.layers:
        for st in l.strips:
            for cb in st.channelbags:
                for c in cb.fcurves:
                    for k in c.keyframe_points:k.interpolation='LINEAR'
def zone(z=.012,es=1.5):
    m=bpy.data.materials.new('zone')
    try:m.use_nodes=True
    except Exception:pass
    n=m.node_tree.nodes;L=m.node_tree.links;n.clear();out=n.new('ShaderNodeOutputMaterial');mix=n.new('ShaderNodeMixShader');tr=n.new('ShaderNodeBsdfTransparent');em=n.new('ShaderNodeEmission');t=n.new('ShaderNodeTexImage');t.image=img('zone.png')
    v=n.new('ShaderNodeValue');v.name='str';v.outputs[0].default_value=.6;mu=n.new('ShaderNodeMath');mu.operation='MULTIPLY';L.new(t.outputs['Alpha'],mu.inputs[0]);L.new(v.outputs[0],mu.inputs[1])
    em.inputs[0].default_value=srgb('#ff3a24');em.inputs[1].default_value=es;L.new(mu.outputs[0],mix.inputs[0]);L.new(tr.outputs[0],mix.inputs[1]);L.new(em.outputs[0],mix.inputs[2]);L.new(mix.outputs[0],out.inputs[0])
    try:m.surface_render_method='BLENDED'
    except Exception:pass
    me=bpy.data.meshes.new('zone');me.from_pydata([(0,0,z),(60,0,z),(60,40,z),(0,40,z)],[],[(0,1,2,3)]);u=me.uv_layers.new();u.data.foreach_set('uv',[0,0,1,0,1,1,0,1]);me.materials.append(m);o=place(me);o.visible_shadow=False;return o,m

def aim_lobe(o,node):o.location=NODES[node];o.rotation_euler=(-math.radians(TILT),0,0)
def drive(r,pts,t,v=1.5):
    """Chạy theo đường gấp khúc bo góc 1,2 m; trả vị trí và hướng."""
    P=[Vector(p) for p in pts];s=v*t;Rr=1.2;seg=[]
    cur=P[0]
    for i in range(1,len(P)):
        d=(P[i]-P[i-1]).normalized()
        if i<len(P)-1:
            e=(P[i+1]-P[i]).normalized();a=P[i]-d*Rr;seg.append(('l',cur,a));seg.append(('c',a,P[i],P[i]+e*Rr));cur=P[i]+e*Rr
        else:seg.append(('l',cur,P[i]))
    for g in seg:
        L=(g[2]-g[1]).length if g[0]=='l' else math.pi/2*Rr
        if s<=L or g is seg[-1]:
            u=min(s/L,1)
            if g[0]=='l':p=g[1].lerp(g[2],u);d=(g[2]-g[1]).normalized()
            else:
                w=u*math.pi/2;d0=(g[2]-g[1]).normalized();d1=(g[3]-g[2]).normalized();p=g[1]+d0*Rr*math.sin(w)+d1*Rr*(1-math.cos(w));d=d0*math.cos(w)+d1*math.sin(w)
            break
        s-=L
    r.location=(p.x,p.y,0);r.rotation_euler=(0,0,math.atan2(-d.x,d.y));return p
