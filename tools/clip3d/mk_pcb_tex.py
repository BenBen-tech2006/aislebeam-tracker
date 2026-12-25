"""Ghép ảnh lớp Gerber (trắng/đen, 40 px/mm) thành texture mặt trên, mặt dưới board điều khiển.
python mk_pcb_tex.py THU_MUC_PNG THU_MUC_RA"""
import sys,numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
D,O=sys.argv[1:3]
g=lambda k:np.asarray(Image.open(f'{D}/{k}.png').convert('L'),np.uint8)
hole=np.maximum.reduce([g('RoundHoles-Plated'),g('RoundHoles-NonPlated'),g('SlotHoles-Plated')])
C=lambda h:np.array([int(h[i:i+2],16) for i in(1,3,5)],np.float32)
def mix(a,b,m):return a+(b-a)*(m[...,None].astype(np.float32)/255)
for s,(cu,ma,si) in {'top':('GTL','GTS','GTO'),'bot':('GBL','GBS','GBO')}.items():
    cu,ma,si=g(cu),g(ma),g(si);H=cu.shape[0];out=np.empty(cu.shape+(3,),np.uint8)
    for a in range(0,H,512):
        q=slice(a,a+512);c,m,k,h=cu[q],ma[q],si[q],hole[q]
        base=mix(C('#0a4a2c')[None,None],C('#17824c'),c);bare=mix(C('#a99a6a')[None,None],C('#e6b85c'),c)
        x=base+(bare-base)*(m[...,None]/255.);x=mix(x,C('#f2f4f0'),(k*(1-m/255.)).astype(np.uint8));x=mix(x,C('#100d0a'),h);out[q]=x.astype(np.uint8)
    Image.fromarray(out).save(f'{O}/pcb_{s}.jpg',quality=93)
    met=(cu.astype(np.uint16)*ma//255*(255-hole.astype(np.uint16))//255).astype(np.uint8)
    # R: kim loại lộ, G: cao độ (đồng dưới lớp phủ), B: chữ in
    Image.merge('RGB',[Image.fromarray(met),Image.fromarray(cu),Image.fromarray(si)]).resize((cu.shape[1]//2,H//2),Image.BOX).save(f'{O}/pcb_{s}_m.png',compress_level=6)
