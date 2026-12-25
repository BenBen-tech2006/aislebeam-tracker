"""Lớp trạm trần của cảnh 3n (nền trong suốt, PNG), chồng lên khung đã render: chỉ dựng trạm và đèn, cùng máy quay với s3n.py."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wh import *
A=args();S=reset();M=materials()
for i in range(3):cell(M,CELLS[i])
area((30,20,26),(60,40),14000,'#fff6ea',rot=(0,0,0));area((-10,-12,22),(20,20),6000,'#dcebff',aim=(25,15,0))
C=camera(28);K=[(0,(23.5,36.0,18.0)),(6.5,(20.9,34.5,19.5))];Q=[(0,(25.0,9.0,3.6)),(6.5,(23.4,9.5,2.8))]
for f in range(1,157):t=(f-1)/24;cam_at(C,f,path(K,t),path(Q,t))
setup_render(A,S);S.render.film_transparent=True;S.render.use_border=True;S.render.use_crop_to_border=False   # chỉ dựng dải có trạm
S.render.border_min_x,S.render.border_max_x,S.render.border_min_y,S.render.border_max_y=0,1,.38,.64;S.render.image_settings.file_format='PNG';S.render.image_settings.color_mode='RGBA'
out=A.get('out','/tmp/tram');os.makedirs(out,exist_ok=True);a,b=(int(x) for x in A.get('f','1-156').split('-'))
for f in range(a,b+1,int(A.get('step',1))):S.frame_set(f);S.render.filepath=f'{out}/{f:04d}.png';bpy.ops.render.render(write_still=True)
