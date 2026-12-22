import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE,HERE+'/sim_core']
import sys, pickle, json, numpy as np
import chan
from chan import C, rt
db=lambda x: 10*np.log10(np.maximum(x,1e-30))
D=pickle.load(open(WORK+'/paths.pkl','rb')); P=D['paths']; INRACK=D['inrack']
NXY=C.NX*C.NY; GRID=C.GRID
xs=(np.arange(NXY)%C.NX+0.5)*GRID; ys=(np.arange(NXY)//C.NX+0.5)*GRID
AISLE=(~INRACK)&(ys>5)&(ys<33)
FR=C.frame(90,25.0)
N=10**(C.NOISE_DL_DBM/10)
def pmap(paths,gfn,pt,lp):
    return C._pmap(paths,gfn,pt,lp,NXY)
def omni(lp=12.0):
    return np.stack([pmap(P[('ceil',j)],C.g_ceil,20.0,lp) for j in range(3)])
# --- mô hình A: AF lý tưởng (mô hình gốc của sim) ---
W_B=np.array(C.TAPERS['B'],float)
def beams_ideal(sin_list,lp=12.0,w=W_B):
    out=[]
    for j in range(3):
        out.append(np.stack([pmap(P[('node',j)],lambda d,s=s:C.g_arr(d,FR,s,w),0.0,lp) for s in sin_list]))
    return np.stack(out)   # mW tại Pt=0 dBm, chưa trừ loss -> nhân 10^((20-L)/10)
S7=np.array([k*(np.pi/4)/(C.K*C.DH) for k in range(-3,4)]); S7=S7[np.argsort(-np.degrees(np.arcsin(S7)))]
# --- mô hình B: pattern đo (cắt ngang, trước IL) + hệ số đứng của mô hình gốc ---
def elev(d):
    ph,th,yl,zl=C.local(d,FR)
    ge=-np.minimum(12*(th/70)**2,25)          # phần đứng của búp phần tử, 0 tại th=0
    AFv=np.abs(1+np.exp(1j*C.K*C.DV*zl))**2/2
    return ge+10*np.log10(AFv+1e-9)
def beams_meas(cuts,lp=12.0):
    """cuts: list 7 (theta_deg array, gain_db array) trước IL; trả mW tại Pt=0 dBm, gain đã gồm mọi thứ trừ chain loss."""
    out=[]
    for j in range(3):
        row=[]
        for (th_c,g_c) in cuts:
            def gf(d,th_c=th_c,g_c=g_c):
                ph,th,yl,zl=C.local(d,FR)
                ang=np.degrees(np.arcsin(np.clip(-yl,-1,1)))   # beam_deg = -ph
                return np.interp(ang,th_c,g_c)+elev(d)
            row.append(pmap(P[('node',j)],gf,0.0,lp))
        out.append(np.stack(row))
    return np.stack(out)
def after_static(O,B,loss_db,beam_mask=None):
    """B (3,nb,G) mW ở Pt=0 dBm; công suất nút 20 dBm, trừ loss_db. Trả after SINR tốt nhất, node, beam."""
    srv=O.argmax(0); S=O.max(0); I=O.sum(0)-S
    base=db(S/(I+N))
    Bm=B*10**((20-loss_db)/10)
    if beam_mask is not None: Bm=Bm[:,beam_mask]
    nb=Bm.shape[1]
    aft=db((S[None,None,:]+Bm)/(I[None,None,:]+N)).reshape(3*nb,-1)
    bi=aft.argmax(0)
    return base,aft.max(0),bi//nb,bi%nb
def kpis(base,after,mask=AISLE):
    lost=mask&(base<3)
    r=dict(lost_pct=100*lost.sum()/mask.sum(),n_lost=int(lost.sum()))
    for th in (3,6,10): r[f'ge{th}']=100*(after[lost]>=th).mean()
    r['p5_all']=float(np.percentile(np.maximum(base,after)[mask],5)); r['p5_base']=float(np.percentile(base[mask],5))
    return r

def beams_meas_pen(cuts,pen_fn,lp=12.0,beam_sel=None):
    """như beams_meas nhưng cộng pen_fn(angle_deg) (dB, <=0) lên gain mọi beam theo góc ngang."""
    out=[]
    for j in range(3):
        row=[]
        for bi,(th_c,g_c) in enumerate(cuts):
            def gf(d,th_c=th_c,g_c=g_c):
                ph,th,yl,zl=C.local(d,FR)
                ang=np.degrees(np.arcsin(np.clip(-yl,-1,1)))
                return np.interp(ang,th_c,g_c)+elev(d)+pen_fn(ang)
            row.append(pmap(P[('node',j)],gf,0.0,lp))
        out.append(np.stack(row))
    return np.stack(out)
