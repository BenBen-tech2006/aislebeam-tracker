import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE,HERE+'/sim_core']
import sys,json; from lib import *
R=json.load(open(REPO+'/data/antenna/real/mang-20261221-a9-c1-2x8-7beam/result.json'))
th0=np.array(R['curves']['beams_scan'][0]['theta_deg'])
G0=[np.array(c['gain_db']) for c in R['curves']['beams_scan']]
IL=np.array([b['loss_il_db'] for b in R['beams']]); PK=np.array([b['peak_deg'] for b in R['beams']]); HP=np.array([b['hpbw_az_deg'] for b in R['beams']])
O=np.load(WORK+'/O.npy'); XO=2.5
def run(tag,cuts,extra=0.0,mask=None,verbose=True):
    # cuts: list of gain arrays on grid th0 ; tổn hao chuỗi = IL_b + XO + extra
    B=beams_meas([(th0,g) for g in cuts])
    B=B*10**(-(IL[None,:,None]+XO+extra)/10)   # B ở Pt=0 dBm -> trừ chain loss; after_static cộng +20 dBm với loss=0
    if mask is not None: B[:,~mask]=1e-30
    b,a,n,k=after_static(O,B,0.0); r=kpis(b,a)
    if verbose: print(f'{tag:34s} ge3 {r["ge3"]:5.1f} ge6 {r["ge6"]:5.1f} ge10 {r["ge10"]:5.1f}',flush=True)
    return r
if __name__=='__main__':
    out={}
    out['ref']=run('A9+C1 (IL+2.5)',G0)
    print('--- HPBW co/giãn, bảo toàn năng lượng (đỉnh −10log s)')
    for s in (0.7,0.85,1.0,1.2,1.5,2.0):
        cs=[np.interp(PK[i]+(th0-PK[i])/s,th0,G0[i])-10*np.log10(s) for i in range(7)]
        out[f'hpbw_x{s}']=run(f'HPBW x{s} ({HP.min()*s:.1f}-{HP.max()*s:.1f}°)',cs)
    print('--- lệch hướng đều mọi beam (độ)')
    for d in (0,2,4,6,8):
        cs=[np.interp(th0-d,th0,g) for g in G0]; out[f'point_{d}']=run(f'lệch {d}°',cs)
        cs=[np.interp(th0-d*(1 if i%2 else -1),th0,G0[i]) for i in range(7)]; out[f'pointalt_{d}']=run(f'lệch ±{d}° xen kẽ',cs)
    print('--- sàn sidelobe = đỉnh − S dB ngoài ±1.5 HPBW')
    for S in (13,11,9,7,5,3):
        cs=[]
        for i,g in enumerate(G0):
            far=np.abs(th0-PK[i])>1.5*HP[i]; g2=g.copy(); g2[far]=np.maximum(g[far],g.max()-S); cs.append(g2)
        out[f'sll_{S}']=run(f'SLL sàn −{S} dB',cs)
    print('--- thêm tổn hao beam ngoài ±49° (chỉ idx 0,6)')
    for x in (0,3,6,10,30):
        cs=[g-(x if i in (0,6) else 0) for i,g in enumerate(G0)]; out[f'outer_{x}']=run(f'beam ngoài −{x} dB',cs)
    print('--- thêm tổn hao mọi beam')
    for x in (0,2,4,6,8,10,12): out[f'all_{x}']=run(f'mọi beam −{x} dB',G0,x)
    json.dump({k:{a:float(b) for a,b in v.items()} for k,v in out.items()},open(WORK+'/sens_static.json','w'),indent=1)
