import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE]
import sys,numpy as np
import patch7
NB=patch7.NB
sys.path.insert(0,REPO+'/system/sim-agv')
from aislesim.channel import ChannelConfig, load, rate_mbps, GRID, NX, NY, BEAM_DEG
CACHE=WORK+'/cache'
def get(lp=12.0):
    return load(ChannelConfig(lp_db=lp,cache_dir=CACHE),verbose=False)
def db(x): return 10*np.log10(np.maximum(x,1e-30))
def aisle_mask(ch):
    ys=(np.arange(NY*NX)//NX+0.5)*GRID
    xs=(np.arange(NY*NX)%NX+0.5)*GRID
    return (~ch.inrack)&(ys>5)&(ys<33), xs, ys
def static_maps(ch):
    O=ch.omni; srv=O.argmax(0); S=O.max(0); I=O.sum(0)-S; N=ch.noise_mw
    base=db(S/(I+N))
    B=ch.beam                          # (3,8,G)
    flat=B.reshape(3*NB,-1); bi=flat.argmax(0); Sb=flat.max(0)
    after=db((S+Sb)/(I+N))
    aft_all=db((S[None,None,:]+B)/(I[None,None,:]+N)).reshape(3*NB,-1)
    return dict(base=base,srv=srv,S=S,I=I,after=after,node=bi//NB,beam=bi%NB,Sb=Sb,aft_all=aft_all)
if __name__=='__main__':
    for lp in (8,12,18):
        ch=get(lp); m,xs,ys=aisle_mask(ch); M=static_maps(ch)
        b=M['base'][m]; a=M['after'][m]
        print(lp,'aisle cells',m.sum(),'base<3 %.1f%% <10 %.1f%% p5 %.1f | after: <3 %.1f%% <10 %.1f%% p5 %.1f | rescued(<10→>=10) %.1f%% of weak'%(
          (b<3).mean()*100,(b<10).mean()*100,np.percentile(b,5),(a<3).mean()*100,(a<10).mean()*100,np.percentile(a,5),
          ((b<10)&(a>=10)).sum()/max(1,(b<10).sum())*100))
        w=b<3; print('   lost<3: after>=10 %.1f%% after>=3 %.1f%%'%((a[w]>=10).mean()*100,(a[w]>=3).mean()*100))

def get_wide(lp=12.0, loss_wide=2.0, force=False):
    """Cổng rộng mặc định của mỗi nút: 1 cột phần tử (không có AF ngang), 20 dBm − loss_wide. Bản đồ mW (3, G)."""
    import os, warnings
    from aislesim import channel as C
    p=f'{CACHE}/wide_lp{lp:g}_l{loss_wide:g}.npz'
    if os.path.exists(p) and not force: return np.load(p)['w']
    rt=C._import_rt(); fr=C.frame(90,25.0); out=[]
    def gw(d):
        ph,th,yl,zl=C.local(d,fr); ge=6-np.minimum(12*(ph/70)**2+12*(th/70)**2,25)
        AFv=np.abs(1+np.exp(1j*C.K*C.DV*zl))**2/2
        return ge+10*np.log10(AFv+1e-9)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        for x in (11.35,29.35,47.35):
            paths=rt.trace((x,0.3,9.5)); out.append(C._pmap(paths,gw,20.0-loss_wide,lp,len(rt.P)))
    w=np.stack(out); np.savez_compressed(p,w=w); return w
def static_maps_wide(ch,wide):
    O=wide; srv=O.argmax(0); S=O.max(0); I=O.sum(0)-S; N=ch.noise_mw
    base=db(S/(I+N)); flat=ch.beam.reshape(3*NB,-1); 
    # cứu: robot chuyển sang cell của nút j: S=wide_j+beam, I=Σ wide_c (c≠j)
    j_=np.arange(3)[:,None,None]; Sj=wide[:,None,:]+ch.beam; Ij=(wide.sum(0)[None,None,:]-wide[:,None,:])
    aft=db(Sj/(Ij+N)).reshape(3*NB,-1); bi=aft.argmax(0)
    return dict(base=base,srv=srv,S=S,I=I,after=aft.max(0),node=bi//NB,beam=bi%NB,Sb=flat.max(0),aft_all=aft,Sw=O)
