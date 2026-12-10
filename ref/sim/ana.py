import numpy as np, pickle, sys
D=pickle.load(open('rt.pkl','rb')); res=D['res']; P=D['P']; inrack=D['inrack']
c=3e8; f=3.8e9; lam=c/f; k=2*np.pi/lam
PT=20.0; NOISE=-174+10*np.log10(100e6)+9
L_RACKREF=6.0; L_FLOOR=8.0
def fspl(L): return 20*np.log10(4*np.pi*L/lam)
def frame(az,tilt):
    a,t=np.radians(az),np.radians(tilt)
    n=np.array([np.cos(a)*np.cos(t),np.sin(a)*np.cos(t),-np.sin(t)])
    h=np.array([-np.sin(a),np.cos(a),0.0]); v=np.cross(n,h); return n,h,v
def local(d,fr):
    n,h,v=fr; xl,yl,zl=d@n,d@h,d@v
    return np.degrees(np.arctan2(yl,xl)),np.degrees(np.arcsin(np.clip(zl,-1,1))),yl,zl
def g_ceil(d):
    el=np.degrees(np.arcsin(np.clip(-d[:,2],-1,1)))
    return 5-np.minimum(12*((el-45)/60)**2,20)
def g_sector(d,fr):
    ph,th,_,_=local(d,fr); return 10-np.minimum(12*(ph/65)**2+12*(th/40)**2,25)
DH=37.5e-3; DV=45e-3; NC=8
CODE=np.arange(-45,45.1,7.5)
def g_array(d,fr,phs):
    ph,th,yl,zl=local(d,fr)
    ge=6-np.minimum(12*(ph/70)**2+12*(th/70)**2,25)
    m=np.arange(NC)
    psi=-k*DH*m*np.sin(np.radians(phs)); q=2*np.pi/64; psi=np.round(np.mod(psi,2*np.pi)/q)*q
    AFh=np.abs(np.exp(1j*(k*DH*np.outer(yl,m)+psi)).sum(1))**2/NC
    AFv=np.abs(1+np.exp(1j*k*DV*zl))**2/2
    return ge+10*np.log10(AFh+1e-9)+10*np.log10(AFv+1e-9)
def node_power(paths,gainfn,LP):
    """linear mW per point, incoherent sum"""
    tot=np.zeros(len(P))
    for p in paths:
        v=p['valid']; 
        if not v.any(): continue
        g=gainfn(p['dir'][v])
        loss=fspl(p['L'][v])+p['nrk']*L_RACKREF+p['nfl']*L_FLOOR+p['pen'][v]*LP
        tot[v]+=10**((PT+g-loss)/10)
    return tot
def beam_powers(paths,fr,LP):
    return np.stack([node_power(paths,lambda d,b=b:g_array(d,fr,b),LP) for b in CODE])  # B x N
def evaluate(cfg,LP,seed=0):
    rng=np.random.default_rng(seed); nn=noise=10**(NOISE/10)
    if cfg['type'] in ('ceil','sector'):
        pw=[]
        for nd,fr in zip(cfg['nodes'],cfg['frames']):
            gf=g_ceil if cfg['type']=='ceil' else (lambda d,fr=fr:g_sector(d,fr))
            pw.append(node_power(res[nd],gf,LP))
        pw=np.stack(pw); s=pw.max(0); i=pw.sum(0)-s
        return 10*np.log10(s/(i+noise)), 10*np.log10(s/noise), pw.argmax(0)
    else:
        BP=[beam_powers(res[nd],fr,LP) for nd,fr in zip(cfg['nodes'],cfg['frames'])]
        best=np.stack([bp.max(0) for bp in BP]); srv=best.argmax(0); s=best.max(0)
        bidx=[bp.argmax(0) for bp in BP]
        # interference: other node serving random AGV in its own area (avg over 40 draws)
        I=np.zeros(len(P))
        for j,bp in enumerate(BP):
            area=np.where((srv==j)&~inrack)[0]
            draws=rng.choice(area,40)
            Ij=np.mean([bp[bidx[j][d]] for d in draws],0)
            I+=np.where(srv!=j,Ij,0)
        return 10*np.log10(s/(I+noise)),10*np.log10(s/noise),srv
CFG={
 'A: 2 small cell gắn trần (cũ)':dict(type='ceil',nodes=['ceil1','ceil2'],frames=[None,None]),
 'B: 2 sector cố định trên tường':dict(type='sector',nodes=['wall1','wall2'],frames=[frame(90,25),frame(90,25)]),
 'C: 2 AisleBeam ở 2 góc kho':dict(type='beam',nodes=['corner1','corner2'],frames=[frame(45,15),frame(135,15)]),
 'D: 2 AisleBeam trên tường đầu dãy kệ':dict(type='beam',nodes=['wall1','wall2'],frames=[frame(90,25),frame(90,25)]),
}
def tput(sinr): return np.minimum(0.6*np.log2(1+10**(sinr/10)),5.5)*100*0.75  # Mbps, 100MHz, 75% overhead/TDD factor
if __name__=='__main__':
    m=~inrack
    aisle=m&(P[:,1]>5)&(P[:,1]<33)
    out={}
    for LP in [8,12,18]:
        for name,cfg in CFG.items():
            sinr,snr,srv=evaluate(cfg,LP)
            out[(name,LP)]=(sinr,snr,srv)
            a=sinr[aisle]
            print(f"LP={LP:2d} {name:38s} cov>10dB(aisle)={np.mean(a>10)*100:5.1f}%  cov>0={np.mean(a>0)*100:5.1f}%  p5={np.percentile(a,5):6.1f}  med={np.median(a):5.1f}  tput5%={np.percentile(tput(a),5):6.1f} Mbps  SNRp5={np.percentile(snr[aisle],5):6.1f}")
    pickle.dump(out,open('ana.pkl','wb'))
