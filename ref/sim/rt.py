import numpy as np, itertools, pickle
c=3e8; f=3.8e9; lam=c/f; k=2*np.pi/lam
W,D,H=60.0,40.0,10.0
RX_H=0.5
# racks: x0..x0+1.2, y 5..33, z 0..8
RX0=np.arange(4,58,4.5); RW=1.2; RY=(5.0,33.0); RH=8.0
boxes=np.array([[x,RY[0],0,x+RW,RY[1],RH] for x in RX0])
L_RACKREF=6.0; L_FLOOR=8.0
# planes: (axis, coord, normal_sign, lo1,hi1, lo2,hi2) other axes in order
planes=[]
for x in RX0:
    planes.append((0,x,-1,RY[0],RY[1],0,RH,'rack'))       # left face, normal -x
    planes.append((0,x+RW,+1,RY[0],RY[1],0,RH,'rack'))    # right face, normal +x
planes.append((2,0.0,+1,0,W,0,D,'floor'))
FLOOR=len(planes)-1
# sequences
seqs=[()]
seqs+= [(i,) for i in range(len(planes))]
nR=len(RX0)
aisles=[(2*i+1,2*(i+1)) for i in range(nR-1)]   # right face of rack i, left face of rack i+1
for a,b in aisles:
    for n in range(2,7):
        seqs.append(tuple([a,b][j%2] for j in range(n)))
        seqs.append(tuple([b,a][j%2] for j in range(n)))
for i in range(2*nR):
    seqs.append((FLOOR,i)); seqs.append((i,FLOOR))
# grid
xs=np.arange(0.25,W,0.5); ys=np.arange(0.25,D,0.5)
GX,GY=np.meshgrid(xs,ys); P=np.stack([GX.ravel(),GY.ravel(),np.full(GX.size,RX_H)],1)
inrack=np.zeros(len(P),bool)
for b in boxes: inrack|=(P[:,0]>=b[0])&(P[:,0]<=b[3])&(P[:,1]>=b[1])&(P[:,1]<=b[4])
def reflect(pt,pl):
    ax,cc=pl[0],pl[1]; q=pt.copy(); q[...,ax]=2*cc-q[...,ax]; return q
def npen(A,B):
    # count boxes crossed by segment A->B (N,3)
    d=B-A; cnt=np.zeros(len(A),int)
    with np.errstate(divide='ignore',invalid='ignore'):
        for b in boxes:
            t0=np.zeros(len(A)); t1=np.ones(len(A))
            for ax in range(3):
                lo,hi=b[ax],b[ax+3]
                da=d[:,ax]; a=A[:,ax]
                ta=(lo-a)/da; tb=(hi-a)/da
                tmin=np.minimum(ta,tb); tmax=np.maximum(ta,tb)
                par=np.abs(da)<1e-12
                inside=(a>lo)&(a<hi)
                tmin=np.where(par,np.where(inside,-np.inf,np.inf),tmin)
                tmax=np.where(par,np.where(inside,np.inf,-np.inf),tmax)
                t0=np.maximum(t0,tmin); t1=np.minimum(t1,tmax)
            hit=(t1-t0)>1e-3
            cnt+=hit
    return cnt
def trace(tx):
    """returns list of path dicts: valid,length,dir,nrack,nfloor,npen, pts(for drawing)"""
    T=np.broadcast_to(np.array(tx,float),P.shape).copy()
    out=[]
    for s in seqs:
        # images
        imgs=[T]
        for pi in s: imgs.append(reflect(imgs[-1],planes[pi]))
        # back-trace
        pts=[None]*len(s); nxt=P.copy(); valid=np.ones(len(P),bool)
        for j in range(len(s)-1,-1,-1):
            pl=planes[s[j]]; ax,cc=pl[0],pl[1]
            I=imgs[j+1]; dd=nxt-I
            with np.errstate(divide='ignore',invalid='ignore'):
                t=(cc-I[:,ax])/dd[:,ax]
            valid&=(t>1e-6)&(t<1-1e-6)
            Q=I+t[:,None]*dd
            o=[a for a in range(3) if a!=ax]
            valid&=(Q[:,o[0]]>=pl[3])&(Q[:,o[0]]<=pl[4])&(Q[:,o[1]]>=pl[5])&(Q[:,o[1]]<=pl[6])
            pts[j]=Q; nxt=Q
        chain=[T]+pts+[P]
        # side checks
        for j,pi in enumerate(s):
            pl=planes[pi]; ax=pl[0]; sg=pl[2]
            valid&=((chain[j][:,ax]-chain[j+1][:,ax])*sg>1e-6)&((chain[j+2][:,ax]-chain[j+1][:,ax])*sg>1e-6)
        if not valid.any(): continue
        L=np.zeros(len(P)); pen=np.zeros(len(P),int)
        for j in range(len(chain)-1):
            L+=np.linalg.norm(chain[j+1]-chain[j],axis=1)
            pen+=npen(chain[j],chain[j+1])
        d0=chain[1]-chain[0]; d0=d0/np.linalg.norm(d0,axis=1,keepdims=True)
        nfl=sum(1 for pi in s if pi==FLOOR); nrk=len(s)-nfl
        out.append(dict(seq=s,valid=valid,L=L,dir=d0,nrk=nrk,nfl=nfl,pen=pen,chain=[c_.copy() for c_ in chain]))
    return out
if __name__=='__main__':
    nodes={'ceil1':(15.85,19,9.5),'ceil2':(42.85,19,9.5),
           'corner1':(0.3,0.3,9.5),'corner2':(59.7,0.3,9.5),
           'wall1':(15.85,0.3,9.5),'wall2':(42.85,0.3,9.5)}
    res={}
    for n,tx in nodes.items():
        res[n]=trace(tx); print(n,len(res[n]),'path types')
    pickle.dump(dict(res=res,P=P,inrack=inrack,shape=GX.shape,xs=xs,ys=ys,nodes=nodes),open('rt.pkl','wb'))
