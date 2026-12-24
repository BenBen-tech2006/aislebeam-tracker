"""Hàm dùng chung cho các cảnh Blender của clip AisleBeam (bpy 5.2, Cycles hoặc EEVEE)."""
import bpy,math,os,json,sys
from mathutils import Vector,Matrix
HERE=os.path.dirname(os.path.abspath(__file__));TEX=os.path.join(HERE,'tex');DATA=os.path.join(HERE,'data')
def args():
    a=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    return dict(x.split('=',1) for x in a if '=' in x)
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;w=bpy.data.worlds.new('W');s.world=w;return s
def srgb(h):
    h=h.lstrip('#');f=lambda c:c/12.92 if c<=.04045 else((c+.055)/1.055)**2.4
    return tuple(f(int(h[i:i+2],16)/255) for i in(0,2,4))+(1,)
def img(name,cs='sRGB'):
    i=bpy.data.images.get(name) or bpy.data.images.load(os.path.join(TEX,name));i.colorspace_settings.name=cs;return i
def mat(name,col='#888888',rough=.5,metal=0,tex=None,scale=None,rtex=None,emit=None,es=0,coat=0,bump=0,obj=False,trans=0,alpha=1,rnd=0):
    m=bpy.data.materials.new(name)
    try:m.use_nodes=True
    except Exception:pass
    n=m.node_tree.nodes;L=m.node_tree.links;b=next(x for x in n if x.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value=srgb(col);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal
    b.inputs['Coat Weight'].default_value=coat;b.inputs['Transmission Weight'].default_value=trans;b.inputs['Alpha'].default_value=alpha
    if emit:b.inputs['Emission Color'].default_value=srgb(emit);b.inputs['Emission Strength'].default_value=es
    vec=None
    if tex or rtex or bump:
        tc=n.new('ShaderNodeTexCoord');mp=n.new('ShaderNodeMapping');L.new(tc.outputs['Object' if obj else 'UV'],mp.inputs[0])
        if scale:mp.inputs['Scale'].default_value=(scale,)*3
        vec=mp.outputs[0]
    if tex:
        t=n.new('ShaderNodeTexImage');t.image=img(tex);L.new(vec,t.inputs[0]);out=t.outputs[0]
        if rnd:
            oi=n.new('ShaderNodeObjectInfo');hv=n.new('ShaderNodeHueSaturation');mr=n.new('ShaderNodeMapRange')
            mr.inputs['To Min'].default_value=1-rnd;mr.inputs['To Max'].default_value=1+rnd
            L.new(oi.outputs['Random'],mr.inputs[0]);L.new(mr.outputs[0],hv.inputs['Value']);L.new(out,hv.inputs['Color']);out=hv.outputs[0]
        L.new(out,b.inputs['Base Color'])
    if rtex:
        t=n.new('ShaderNodeTexImage');t.image=img(rtex,'Non-Color');L.new(vec,t.inputs[0]);L.new(t.outputs[0],b.inputs['Roughness'])
    if bump:
        z=n.new('ShaderNodeTexNoise');z.inputs['Scale'].default_value=40;L.new(vec,z.inputs['Vector']);bp=n.new('ShaderNodeBump');bp.inputs['Strength'].default_value=bump;L.new(z.outputs[0],bp.inputs['Height']);L.new(bp.outputs[0],b.inputs['Normal'])
    return m
def emis(m):return next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED').inputs
class MB:
    """Gộp nhiều khối vào một mesh; UV mỗi mặt 0..1."""
    def __init__(s):s.v=[];s.f=[];s.m=[];s.uv=[];s.mats=[];s.sm=[]
    def mi(s,m):
        if m not in s.mats:s.mats.append(m)
        return s.mats.index(m)
    def box(s,c,d,m,rz=0,uvs=None):
        i=len(s.v);k=s.mi(m);x,y,z=(q/2 for q in d);cr,sr=math.cos(rz),math.sin(rz)
        for sx,sy,sz in((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)):
            a,b=sx*x,sy*y;s.v.append((c[0]+a*cr-b*sr,c[1]+a*sr+b*cr,c[2]+sz*z))
        for f in((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            s.f.append([i+q for q in f]);s.m.append(k);s.uv+=[(0,0),(1,0),(1,1),(0,1)];s.sm.append(False)
    def cyl(s,c,r,h,m,n=24,ax='z',r2=None):
        i=len(s.v);k=s.mi(m);r2=r if r2 is None else r2
        def P(a,rr,t):
            u,v=rr*math.cos(a),rr*math.sin(a)
            return {'z':(c[0]+u,c[1]+v,c[2]+t),'x':(c[0]+t,c[1]+u,c[2]+v),'y':(c[0]+v,c[1]+t,c[2]+u)}[ax]
        for t,rr in((-h/2,r),(h/2,r2)):
            for q in range(n):s.v.append(P(2*math.pi*q/n,rr,t))
        for q in range(n):
            a,b=q,(q+1)%n;s.f.append([i+a,i+b,i+n+b,i+n+a]);s.m.append(k);s.uv+=[(q/n,0),((q+1)/n,0),((q+1)/n,1),(q/n,1)];s.sm.append(True)
        s.f.append([i+q for q in range(n)][::-1]);s.f.append([i+n+q for q in range(n)]);s.m+=[k,k];s.uv+=[(.5,.5)]*(2*n);s.sm+=[False]*2
    def mesh(s,name):
        me=bpy.data.meshes.new(name);me.from_pydata(s.v,[],s.f)
        for m in s.mats:me.materials.append(m)
        me.polygons.foreach_set('material_index',s.m);me.polygons.foreach_set('use_smooth',s.sm)
        u=me.uv_layers.new();u.data.foreach_set('uv',[q for p in s.uv for q in p]);me.update();return me
    def obj(s,name,loc=(0,0,0),bevel=0,seg=2,parent=None):
        return place(s.mesh(name),loc,bevel=bevel,seg=seg,parent=parent)
def place(me,loc=(0,0,0),rot=(0,0,0),bevel=0,seg=2,parent=None,scale=None):
    o=bpy.data.objects.new(me.name,me);bpy.context.scene.collection.objects.link(o);o.location=loc;o.rotation_euler=rot
    if scale:o.scale=scale
    if parent:o.parent=parent
    if bevel:
        b=o.modifiers.new('b','BEVEL');b.width=bevel;b.segments=seg;b.limit_method='ANGLE'
    return o
def empty(loc=(0,0,0),parent=None):
    o=bpy.data.objects.new('E',None);bpy.context.scene.collection.objects.link(o);o.location=loc;o.parent=parent;return o
def area(loc,size,power,col='#ffffff',aim=None,shape='RECTANGLE',spread=180,rot=None):
    l=bpy.data.lights.new('A','AREA');l.shape=shape;l.size=size[0];l.size_y=size[1];l.energy=power;l.color=srgb(col)[:3];l.spread=math.radians(spread)
    o=bpy.data.objects.new('A',l);bpy.context.scene.collection.objects.link(o);o.location=loc
    if aim is not None:o.rotation_euler=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    if rot:o.rotation_euler=rot
    return o
def camera(lens=35,dof=None,fstop=4):
    s=bpy.context.scene;c=bpy.data.cameras.new('C');c.lens=lens;c.clip_end=500;c.clip_start=.02;o=bpy.data.objects.new('C',c);s.collection.objects.link(o);s.camera=o
    if dof:c.dof.use_dof=True;c.dof.aperture_fstop=fstop;c.dof.focus_distance=dof
    return o
def smooth(t):t=min(1,max(0,t));return t*t*t*(t*(6*t-15)+10)
def path(keys,t):
    """keys: [(t,(giá trị...))]; nội suy mượt kiểu Catmull-Rom."""
    if t<=keys[0][0]:return Vector(keys[0][1])
    if t>=keys[-1][0]:return Vector(keys[-1][1])
    i=next(k for k in range(len(keys)-1) if keys[k][0]<=t<=keys[k+1][0])
    t0,p1=keys[i];t1,p2=keys[i+1];p1,p2=Vector(p1),Vector(p2)
    tp,p0=keys[i-1] if i else keys[i];tn,p3=keys[i+2] if i+2<len(keys) else keys[i+1];p0,p3=Vector(p0),Vector(p3)
    h=t1-t0;m1=(p2-p0)/(t1-tp)*h if i else Vector([0]*len(p1));m2=(p3-p1)/(tn-t0)*h if i+2<len(keys) else Vector([0]*len(p1))
    u=(t-t0)/h;return p1*(2*u**3-3*u*u+1)+m1*(u**3-2*u*u+u)+p2*(-2*u**3+3*u*u)+m2*(u**3-u*u)
def cam_at(o,f,pos,tgt,focus=None):
    o.location=pos;o.rotation_euler=(Vector(tgt)-Vector(pos)).to_track_quat('-Z','Y').to_euler('XYZ',o.rotation_euler) if f>1 else (Vector(tgt)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    o.keyframe_insert('location',frame=f);o.keyframe_insert('rotation_euler',frame=f)
    if o.data.dof.use_dof:o.data.dof.focus_distance=focus or (Vector(tgt)-Vector(pos)).length;o.data.dof.keyframe_insert('focus_distance',frame=f)
def setup_render(A,s,fps=24):
    s.render.resolution_x=int(A.get('w',1920));s.render.resolution_y=int(A.get('h',1080));s.render.resolution_percentage=100;s.render.fps=fps
    s.view_settings.view_transform='AgX'
    try:s.view_settings.look='AgX - Medium High Contrast'
    except Exception as e:print('look',e)
    if A.get('engine','cycles')=='cycles':
        s.render.engine='CYCLES';c=s.cycles;c.samples=int(A.get('spp',32));c.use_denoising=True;c.max_bounces=int(A.get('b',5));c.diffuse_bounces=3;c.glossy_bounces=3;c.transparent_max_bounces=16;c.use_adaptive_sampling=True;c.adaptive_threshold=.05;c.caustics_reflective=c.caustics_refractive=False;s.render.use_persistent_data=True
    else:
        s.render.engine='BLENDER_EEVEE';e=s.eevee;e.taa_render_samples=int(A.get('spp',24))
        try:e.shadow_pool_size='1024'
        except Exception as x:print('pool',x)
        e.use_raytracing=A.get('rt','1')=='1';e.use_shadows=True;e.shadow_ray_count=1;e.shadow_step_count=4
        try:e.fast_gi_method='GLOBAL_ILLUMINATION';e.ray_tracing_options.resolution_scale='2'
        except Exception as x:print('eevee',x)
    s.render.use_motion_blur=A.get('mb','0')=='1';s.render.motion_blur_shutter=.4
def track(s,pts,path_json,f0,f1):
    """Ghi tọa độ màn hình của các điểm theo khung hình để đặt nhãn 2D khi ráp."""
    from bpy_extras.object_utils import world_to_camera_view as W
    out={k:[] for k in pts}
    for f in range(f0,f1+1):
        s.frame_set(f)
        for k,fn in pts.items():
            p=fn() if callable(fn) else fn;q=W(s,s.camera,Vector(p));out[k].append([round(q.x,4),round(1-q.y,4),round(q.z,2)])
    json.dump({'f0':f0,'pts':out},open(path_json,'w'))
def render(A,s,name):
    out=A.get('out','/tmp/r');os.makedirs(f'{out}/{name}',exist_ok=True)
    fr=A.get('f','');fs=[int(x) for x in fr.split(',')] if fr and '-' not in fr else list(range(*(lambda a,b:(int(a),int(b)+1))(*fr.split('-')))) if fr else list(range(s.frame_start,s.frame_end+1))
    s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=95
    import time
    for f in fs[::int(A.get('step',1))]:
        p=f'{out}/{name}/{f:04d}.jpg'
        if os.path.exists(p) and A.get('skip','1')=='1':continue
        t=time.time();s.frame_set(f);s.render.filepath=p;bpy.ops.render.render(write_still=True);print('FRAME',name,f,round(time.time()-t,1),flush=True)
