"""Board MCU + SP8T từ file STEP của Khang (25/12): lưới đã chia tam giác ở data/mcu_step.npz. Chạy trực tiếp để ra ảnh xem thử."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ant import *
import numpy as np
LIT={'LH4','LV4'}
CX,CY=83.3,61.0   # tâm board trong hệ tọa độ Altium (mm)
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
    by={};ov=of=0
    for i in range(len(d['n'])):
        a,b=d['nv'][i],d['nf'][i];n=d['n'][i];v,f=d['V'][ov:ov+a],d['F'][of:of+b];ov+=a;of+=b
        if n=='U8':continue                                   # khối 3D của U8 trong STEP bị lỗi (0,3 mm), dùng lại khối của U7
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
