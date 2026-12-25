"""Board MCU + SP8T của Khang (25/12): linh kiện từ file STEP (data/mcu_step.npz), đường mạch, lớp phủ, chữ in từ Gerber (data/pcb_*.jpg, tạo bằng mk_pcb_tex.py). Chạy trực tiếp để ra ảnh xem thử."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
import numpy as np
LIT={'LH4','LV4'}
CX,CY=83.3,61.0   # tâm board trong hệ tọa độ Altium (mm)
OUT=[(24.6,0),(142,0),(142,122),(24.6,122),(24.6,95),(33.4,95),(33.4,71.5),(24.6,71.5)]   # viền board theo Gerber GKO
def pcb_mat(side):
    """Vật liệu mặt board: màu từ ảnh ghép Gerber; ảnh _m: R = đồng lộ mạ vàng, G = cao độ lớp đồng."""
    m=bpy.data.materials.new('pcb_'+side);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;b=next(x for x in n if x.type=='BSDF_PRINCIPLED')
    def img(f,raw=False):
        t=n.new('ShaderNodeTexImage');t.image=bpy.data.images.load(os.path.join(DATA,f),check_existing=True);t.interpolation='Cubic'
        if raw:t.image.colorspace_settings.name='Non-Color'
        return t
    l.new(img(f'pcb_{side}.jpg').outputs[0],b.inputs['Base Color']);q=n.new('ShaderNodeSeparateColor');l.new(img(f'pcb_{side}_m.png',True).outputs[0],q.inputs[0])
    l.new(q.outputs[0],b.inputs['Metallic']);b.inputs['Roughness'].default_value=.36;b.inputs['Coat Weight'].default_value=.2
    u=n.new('ShaderNodeBump');u.inputs['Strength'].default_value=.35;u.inputs['Distance'].default_value=.004;l.new(q.outputs[1],u.inputs['Height']);l.new(u.outputs[0],b.inputs['Normal']);return m
def pcb(root):
    k=len(OUT);T=1.65;V=[((x-CX)*.1,(y-CY)*.1,z*.1) for z in(0,-T) for x,y in OUT]
    F=[list(range(k)),list(range(k,2*k))[::-1]]+[[i,i+k,(i+1)%k+k,(i+1)%k] for i in range(k)]
    me=bpy.data.meshes.new('pcb');me.from_pydata(V,[],F)
    for m in(pcb_mat('top'),pcb_mat('bot'),mat('pcb_edge','#a8965c',.6)):me.materials.append(m)
    uv=me.uv_layers.new()
    for i,p in enumerate(me.polygons):
        p.material_index=min(i,2)
        for li in p.loop_indices:x,y=OUT[me.loops[li].vertex_index%k];uv.data[li].uv=((x-24.6)/117.4,y/122)
    place(me,parent=root)
def mcu_step(M,root):
    """Dựng board theo STEP, đơn vị cm, mặt trên ở z=0. Trả hàm đổi (x,y) mm của Altium sang tọa độ cảnh."""
    d=np.load(os.path.join(DATA,'mcu_step.npz'));metal={(.591,.638,.855):('#c9ced6',.3),(.597,.644,.863):('#c9ced6',.3),(.527,.527,.527):('#b9bcc0',.35),(.521,.521,.521):('#b9bcc0',.35),(.578,.578,.578):('#c4c7ca',.35),(.745,.745,.745):('#c4c7ca',.35),(.93,.745,.319):('#e0b04a',.3),(.973,.745,.266):('#e0b04a',.3),(1.,.624,.216):('#d9a441',.28),(.701,.658,.445):('#cfcabb',.35)}
    mt={}
    def mm(c):
        if c==('led',):return mat('ledon','#00dd22',emit='#35ff7a',es=5)
        c=tuple(round(float(x),3) for x in c)
        if c not in mt:
            k='s%d'%len(mt)
            if c==(0.,.216,0.):mt[c]=mat(k,'#0f6b3d',.38,coat=.35)
            elif c in metal:mt[c]=mat(k,metal[c][0],metal[c][1],1)
            else:mt[c]=mat(k,'#'+''.join('%02x'%round(255*min(1,(x**(1/2.2)))) for x in c),.45)
        return mt[c]
    pcb(root);by={};ov=of=0
    for i in range(len(d['n'])):
        a,b=d['nv'][i],d['nf'][i];n=d['n'][i];v,f=d['V'][ov:ov+a],d['F'][of:of+b];ov+=a;of+=b
        if n=='U8':continue                                   # khối 3D của U8 trong STEP bị lỗi (0,3 mm), dùng lại khối của U7
        if n=='Board':continue
        if n=='J_BOOT0':v=np.stack([39.9-(v[:,1]-112.55),53.95+(v[:,0]-46.3),v[:,2]],1).astype(np.float32)   # Gerber 25/12 dời header này xuống cạnh U6, xoay dọc
        k=('led',) if n in LIT else tuple(d['c'][i]);by.setdefault(k,[]).append((v,f))
        if n=='U7':by[k].append((v+np.float32([-.1,-57.6,0]),f))
    for c,L in by.items():
        o=0;V=[];F=[]
        for v,f in L:V.append(v);F.append(f+o);o+=len(v)
        V=(np.concatenate(V)-[CX,CY,0])*.1;F=np.concatenate(F);me=bpy.data.meshes.new('st');me.from_pydata(V.tolist(),[],F.tolist());me.materials.append(mm(c));place(me,parent=root)
    return lambda x,y:((x-CX)*.1,(y-CY)*.1)
if __name__=='__main__':
    A=args();S=reset();M=mats();stage(.75,z=-1.4);root=empty();mcu_step(M,root)
    if A.get('view')=='top':
        C=camera(50);cam_at(C,1,(0,-.01,19),(0,0,0));C.data.type='ORTHO';C.data.ortho_scale=14.2
    elif A.get('view')=='bot':
        root.rotation_euler=(0,math.pi,0);C=camera(50);cam_at(C,1,(0,-.01,19),(0,0,0))
    elif A.get('view')=='clip':
        root.rotation_euler=(0,0,math.radians(-10));C=camera(50,dof=20,fstop=2.8);cam_at(C,1,(.4,-17.4,11.2),(.4,0,0))
    else:
        root.rotation_euler=(0,0,math.radians(float(A.get('rz',-24))));C=camera(50,dof=20,fstop=5.6);cam_at(C,1,(1,-14.5,9.5),(.4,-.2,0))
    if A.get('white'):S.render.film_transparent=True;[bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.type=='MESH' and o.parent is None]
    S.frame_start=S.frame_end=1;setup_render(A,S);S.render.filepath=A['png'];S.render.image_settings.file_format='PNG';bpy.ops.render.render(write_still=True)
