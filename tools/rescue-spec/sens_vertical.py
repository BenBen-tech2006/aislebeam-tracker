"""Độ nhạy theo búp đứng (co/giãn) và độ nghiêng xuống (tilt 25° ± lệch). Quét tĩnh, pattern ngang A9 + C1, tổn hao = IL + 2,5 dB."""
import json
import lib
from lib import *
R=json.load(open(REPO+'/data/antenna/real/mang-20261221-a9-c1-2x8-7beam/result.json'))
th0=np.array(R['curves']['beams_scan'][0]['theta_deg']); G0=[np.array(c['gain_db']) for c in R['curves']['beams_scan']]
IL=np.array([b['loss_il_db'] for b in R['beams']]); O=np.load(WORK+'/O.npy'); out={}
def run(tag,s=1.0,tilt_off=0.0):
    def el(d):
        ph,th,yl,zl=C.local(d,FR); th2=th-tilt_off
        ge=-np.minimum(12*(th2/(70*s))**2,25); zl2=np.sin(np.radians(th2)); AFv=np.abs(1+np.exp(1j*C.K*C.DV*zl2))**2/2
        return ge+10*np.log10(AFv+1e-9)
    lib.elev=el
    B=lib.beams_meas([(th0,g) for g in G0])*10**(-(IL[None,:,None]+2.5)/10)
    b,a,n,k=after_static(O,B,0.0); r=kpis(b,a); out[tag]={k_:round(float(r[k_]),1) for k_ in ('ge3','ge6','ge10')}; print(tag,out[tag])
run('ref')
for s in (0.7,0.85,1.2,1.5): run(f'bup_dung_x{s}',s=s)
for t in (-8,-4,4,8): run(f'tilt_lech_{t}',tilt_off=t)
json.dump(out,open(WORK+'/sens_vertical.json','w'),ensure_ascii=False,indent=1)
