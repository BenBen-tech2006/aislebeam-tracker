"""Texture sinh thủ tục (không dùng ảnh ngoài): thùng carton, sàn bê tông, gỗ, bản đồ vùng mất sóng."""
import json,sys,os,numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
T=os.path.join(os.path.dirname(os.path.abspath(__file__)),'tex')
rng=np.random.default_rng(5)
def noise(w,h,octs=(4,8,16,32,64,128),fall=.6):
    o=np.zeros((h,w),np.float32);a=1;s=0
    for k in octs:
        n=Image.fromarray((rng.random((max(2,h*k//w),k))*255).astype(np.uint8)).resize((w,h),Image.BICUBIC)
        o+=a*np.asarray(n,np.float32)/255;s+=a;a*=fall
    return o/s
F='/usr/share/fonts/opentype/inter/Inter-Bold.otf'
def carton(i,base):
    n=noise(512,512);fib=rng.random((512,1))*.5+rng.random((512,512))*.5
    v=(.86+.22*(n-.5)+.07*(fib-.5))[...,None]*np.array(base,np.float32)
    im=Image.fromarray(np.clip(v,0,255).astype(np.uint8));d=ImageDraw.Draw(im,'RGBA')
    d.rectangle((0,226,512,286),fill=(214,190,140,150));d.line((0,256,512,256),fill=(70,45,20,120),width=2)
    if i%4!=3:
        x=300 if i%2 else 40;d.rectangle((x,320,x+165,440),fill=(238,238,232,255))
        for k in range(26):
            if rng.random()<.62:d.rectangle((x+12+k*5.4,332,x+14+k*5.4+rng.random()*2,385),fill=(20,20,20,255))
        for k in range(3):d.rectangle((x+12,396+k*13,x+60+rng.random()*80,401+k*13),fill=(90,90,90,255))
    ink=(60,38,18,190);x=60 if i%2 else 330
    for dx in(0,58):
        d.polygon([(x+dx+22,60),(x+dx,92),(x+dx+44,92)],fill=ink);d.rectangle((x+dx+14,92,x+dx+30,132),fill=ink)
    d.rectangle((x-6,140,x+108,147),fill=ink)
    im.filter(ImageFilter.GaussianBlur(.6)).save(f'{T}/carton{i}.png')
for i,b in enumerate([(196,150,98),(182,136,86),(206,164,112),(170,124,78)]):carton(i,b)
# sàn bê tông mài: màu + nhám (1 ảnh = 12 m)
n=noise(2048,2048,(3,6,12,24,64,200,700),.68);sp=rng.random((2048,2048))
c=np.clip(128+70*(n-.5)*1.3+9*(sp-.5),0,255);col=np.stack([c*1.0,c*1.0,c*.97],-1).astype(np.uint8)
im=Image.fromarray(col);d=ImageDraw.Draw(im,'RGBA')
for k in range(140):
    x,y=rng.random(2)*2048;L=rng.random()*300;d.line((x,y,x+rng.normal(0,12),y+L),fill=(40,40,40,int(8+rng.random()*22)),width=int(1+rng.random()*4))
for k in(0,1024):d.line((k,0,k,2048),fill=(50,50,50,150),width=4);d.line((0,k,2048,k),fill=(50,50,50,150),width=4)
im.save(f'{T}/floor.jpg',quality=88);r=noise(1024,1024,(4,9,20,60,200),.75);Image.fromarray(np.clip(70+190*(r-.35),30,200).astype(np.uint8)).save(f'{T}/floor_r.png')
w=noise(512,512,(2,4),.5)*.5+np.repeat(noise(8,512,(8,),1)[:,:1],512,1)*.0+rng.random((512,1))*.25+.3*np.sin(np.arange(512)[:,None]/6+6*noise(512,512,(3,6)))*.3+.2
Image.fromarray(np.clip(np.clip(w,0,1)[...,None]*np.array([205,160,105]),0,255).astype(np.uint8)).save(f'{T}/wood.png')
# vùng mất sóng (SINR < 3 dB) từ bảng mô phỏng
g=json.load(open('/mnt/project-files/rev-wic/sim/rescue/rescue_grid_v9g07.json'))
a=np.array([[np.nan if v is None else v for v in r] for r in g['sinr_truoc']],float)
for _ in range(3):   # lấp ô trong kệ bằng láng giềng ngang
    m=np.isnan(a);p=np.pad(a,1,constant_values=np.nan)
    a=np.where(m,np.nanmean(np.stack([p[1:-1,:-2],p[1:-1,2:]]),0),a)
m=np.asarray(Image.fromarray(a.astype(np.float32)).resize((1200,800),Image.BICUBIC))
al=np.clip((3.2-m)/1.0,0,1);yy,xx=np.mgrid[0:800,0:1200];stripe=.72+.28*(((xx+yy)//14)%2)
im=np.zeros((800,1200,4),np.uint8);im[...,0]=255;im[...,1]=58;im[...,2]=36;im[...,3]=(al*stripe*255)
Image.fromarray(im[::-1]).save(f'{T}/zone.png')   # hàng 0 ảnh = y lớn
print('ok',np.nanmin(a),al.mean())
