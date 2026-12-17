"""SLL 8 beam Butler v4e (S-param full-wave, sim) ghep far-field nhung (2x8 A4, HFSS, sim).
Nguon: butler_v4e_{bare,withSMA}.s16p (B1..B8, A1..A8) + E:/Antenna Papers/_array_opt/results/array/test_a4_2x8 (ff_*_PortN, S_*.s32p).
Trong so cot m = S[A(m+1), Bk] (gom IL/pha thuc cua Butler); 2 hang giong nhau; taper B = -1.9 dB cot 1,2,7,8 (pad sau Butler).
Gain tinh voi cong suat vao Butler 1 W (da gom IL Butler + pad). Cat phi=0, theta -90..90.  python -X utf8 sll_v4e.py"""
import os,re,csv,json,sys,numpy as np,skrf as rf
HERE=os.path.dirname(os.path.abspath(__file__)); D="E:/Antenna Papers/_array_opt/results/array/test_a4_2x8/"
ETA=376.7303; K=4*np.pi/(2*ETA); s2=.5**.5; col=np.tile(np.arange(8),2); db=lambda x:10*np.log10(np.maximum(x,1e-12))
FR=(("3p6",3.6),("3p7",3.7),("3p8",3.8),("3p9",3.9))
def ff(t,p):
    r=list(csv.reader(open(D+"ff_%s_Port%d_1.csv"%(t,p)))); h=r[0]; d=np.array([[float(v) for v in q] for q in r[1:] if q]); E=np.zeros((len(d),2),complex)
    for i,c in enumerate(h):
        m=re.match(r"(re|im)\(rE(Theta|Phi)\)\s*\[(\w+)\]",c)
        if m: E[:,0 if m.group(2)=="Theta" else 1]+=d[:,i]*{"V":1.,"mV":1e-3,"uV":1e-6,"kV":1e3}[m.group(3)]*(1 if m.group(1)=="re" else 1j)
    return d[:,0],E
def sll_of(c,i):
    l=m=i
    while l>0 and c[l-1]<c[l]: l-=1
    while m<len(c)-1 and c[m+1]<c[m]: m+=1
    o=np.r_[c[:l],c[m+1:]]; return (o.max()-c[i]) if len(o) else -99.
def hp(c,i):
    l=m=i
    while l>0 and c[l]>c[i]-3: l-=1
    while m<len(c)-1 and c[m]>c[i]-3: m+=1
    return m-l
TAP={"deu":np.ones(8),"taperB":np.array([.8035,.8035,1,1,1,1,.8035,.8035])}
SRC={}
for nm in("bare","withSMA"): SRC[nm]=rf.Network(os.path.join(HERE,f"butler_v4e_{nm}.s16p"))
rows=[]
for t,f in FR:
    Q=[[ff(t,2*k+p+1) for k in range(16)] for p in(0,1)]; th=Q[0][0][0]; E=np.array([[e for _,e in q] for q in Q])   # E[p,k,theta,2]
    for src,nw in list(SRC.items())+[("ideal",None)]:
        for k in range(8):
            if nw is not None:
                j=np.argmin(abs(nw.f-f*1e9)); w=nw.s[j,8:,k]
            else:
                beta=np.deg2rad([-22.5,157.5,-112.5,67.5,-67.5,112.5,-157.5,22.5][k]); w=np.exp(1j*beta*np.arange(8))/np.sqrt(8)   # Butler ly tuong, khong IL
            for tn,tw in TAP.items():
                a=(w*tw)[col]
                for p in(0,1):
                    F=np.tensordot(a,E[p],1); g=K*np.array([abs(s2*(F[:,0]+F[:,1]))**2,abs(s2*(F[:,0]-F[:,1]))**2]); q=np.unravel_index(g.argmax(),g.shape)[0]; c=db(g[q]); i=int(c.argmax())
                    rows.append(dict(f=f,src=src,taper=tn,beam=f"B{k+1}",pol=p+1,theta=float(th[i]),G=float(c[i]),SLL=float(sll_of(c,i)),HPBW=int(hp(c,i)),IL=float(-db((abs(w)**2).sum()))))
with open(os.path.join(HERE,"sll_v4e.csv"),"w",newline="") as fh:
    wr=csv.DictWriter(fh,fieldnames=list(rows[0])); wr.writeheader(); [wr.writerow({k:(round(v,2) if isinstance(v,float) else v) for k,v in r.items()}) for r in rows]
json.dump(rows,open(os.path.join(HERE,"sll_v4e.json"),"w"),indent=1)
# bang tom tat: SLL xau nhat theo beam (cac pol, tan so 3.7-3.9) va theo tan so
print("src taper beam  theta  G_min..G_max  SLL_worst(3.7-3.9)  | SLL theo f 3.6/3.7/3.8/3.9 (xau nhat 2 pol)")
for src in("ideal","withSMA"):
    for tn in TAP:
        for k in range(8):
            R=[r for r in rows if r["src"]==src and r["taper"]==tn and r["beam"]==f"B{k+1}"]; inb=[r for r in R if r["f"]>=3.7]
            print(f"{src:8s} {tn:6s} B{k+1} {np.median([r['theta'] for r in inb]):6.1f}  {min(r['G'] for r in inb):5.1f}..{max(r['G'] for r in inb):5.1f}  {max(r['SLL'] for r in inb):6.1f}  | "+" / ".join(f"{max(r['SLL'] for r in R if r['f']==f):6.1f}" for _,f in FR))
