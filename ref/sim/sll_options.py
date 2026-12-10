import numpy as np
c=299.792458; f=3.8; lam=c/f; k=2*np.pi/lam
dx=37.5; dy=42; N=8; M=2
th=np.radians(np.arange(0,90.01,0.5)); ph=np.radians(np.arange(0,360,1.0))
TH,PH=np.meshgrid(th,ph,indexing='ij'); dOm=np.sin(TH)*np.radians(0.5)*np.radians(1.0)
U=np.sin(TH)*np.cos(PH); V=np.sin(TH)*np.sin(PH)
betas=[-(2*m-1)*np.pi/N for m in range(-N//2+1,N//2+1)]
def field(w,beta,q,Ugrid=U,Vgrid=V,THg=TH):
    af=sum(w[n]*np.exp(1j*(k*dx*n*Ugrid+n*beta)) for n in range(N))
    afy=sum(np.exp(1j*k*dy*m*Vgrid) for m in range(M))
    return np.abs(af*afy)*np.cos(THg)**q
tc=np.radians(np.arange(-90,90.01,0.1))
def cutf(w,beta,q):
    u=np.sin(tc); af=sum(w[n]*np.exp(1j*(k*dx*n*u+n*beta)) for n in range(N))
    return np.abs(af)*np.abs(np.cos(tc))**q
def metrics(w,q,combine=False,label=""):
    w=np.array(w,float)
    beams=[]
    if combine:  # adjacent-beam combining with 3 dB hybrids: excitation = sum of two Butler beams
        bl=[]
        for i in range(N-1):
            b1,b2=betas[i],betas[i+1]
            ex=np.array([np.exp(1j*(n-3.5)*b1)+np.exp(1j*(n-3.5)*b2) for n in range(N)])/np.sqrt(2)
            bl.append(ex)
        exs=bl
    else:
        exs=[np.array([np.exp(1j*n*b) for n in range(N)]) for b in betas]
    res=[]
    for ex in exs:
        we=w*ex
        u=np.sin(tc); af=np.abs(sum(we[n]*np.exp(1j*k*dx*n*u) for n in range(N)))*np.abs(np.cos(tc))**q
        db=20*np.log10(af/af.max()+1e-12); i0=af.argmax(); ang=np.degrees(tc[i0])
        l=r=i0
        while l>0 and db[l]>-3: l-=1
        while r<len(db)-1 and db[r]>-3: r+=1
        hp=(r-l)*0.1
        l2=r2=i0
        while l2>0 and db[l2-1]<db[l2]: l2-=1
        while r2<len(db)-1 and db[r2+1]<db[r2]: r2+=1
        sll=max(db[:l2].max() if l2>0 else -99, db[r2+1:].max() if r2<len(db)-1 else -99)
        # directivity (front hemisphere) 
        afg=sum(we[n]*np.exp(1j*k*dx*n*U) for n in range(N)); afy=sum(np.exp(1j*k*dy*m*V) for m in range(M))
        E2=np.abs(afg*afy)**2*np.cos(TH)**(2*q)
        D=10*np.log10(4*np.pi*E2.max()/np.sum(E2*dOm))
        loss=-10*np.log10(np.sum(np.abs(w)**2)/N)  # resistive taper loss (Butler gives equal power per column)
        res.append(dict(ang=ang,hp=hp,sll=sll,D=D,G=D-loss,db=db))
    res.sort(key=lambda r:r['ang'])
    # crossover between adjacent beams (inner)
    xo=[]
    for a,b in zip(res[:-1],res[1:]):
        m=(a['ang']+b['ang'])/2; i=int(round((m+90)/0.1)); xo.append(a['db'][i])
    nb=len(res); inner=res[1:-1]
    print(f"{label:38s} angles={[round(r['ang'],1) for r in res]}")
    print(f"   HPBW inner {min(r['hp'] for r in inner):.1f}-{max(r['hp'] for r in inner):.1f}°  SLL inner worst {max(r['sll'] for r in inner):.1f}  outer {max(res[0]['sll'],res[-1]['sll']):.1f}  xover worst(inner) {min(xo[1:-1]):.1f}  taperloss {(-10*np.log10(np.sum(w**2)/N)):.2f} dB")
    def near(a): return min(res,key=lambda r:abs(abs(r['ang'])-a))
    print(f"   G(D-taper, no feed/ohmic) near 7.6: {near(7.6)['G']:.1f}  near 41: {near(41)['G']:.1f}  near 67: {near(67)['G']:.1f}")

metrics([1]*8,1.2,label="A: uniform q=1.2 (v7)")
metrics([0.8,0.8,1,1,1,1,0.8,0.8],1.2,label="B: pad -1.9dB 4 cot bien, q=1.2")
metrics([0.85,0.85,1,1,1,1,0.85,0.85],0.8,label="C: pad -1.4dB + phan tu rong q=0.8")
metrics([1]*8,1.2,combine=True,label="D: ghep beam ke (hybrid)")
