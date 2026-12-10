import numpy as np, pickle, matplotlib, warnings; warnings.filterwarnings('ignore')
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.colors import Normalize
plt.rcParams['font.family']='DejaVu Sans'
import rt, ana
from ana import fspl, frame, local, g_ceil, L_RACKREF, L_FLOOR
P=ana.P; inrack=ana.inrack; res=ana.res; shp=(80,120)
OUT='../report-v7/'; BL='#1f4e79'; OR='#c55a11'; RED='#c00000'
D=pickle.load(open('sim7.pkl','rb'))
m_=~inrack; aisle=m_&(P[:,1]>5)&(P[:,1]<33)
X3=(11.35,29.35,47.35); X4=(11.35,24.85,38.35,51.85)
def racks(ax,lw=0.4):
    for x in rt.RX0: ax.add_patch(Rectangle((x,5),1.2,28,fc='#9aa5b1',ec='#5f6b77',lw=lw,zorder=3))
# ---- maps
fig,axs=plt.subplots(1,3,figsize=(11,3.0),dpi=200)
for ax,(nm,title,pos,mk) in zip(axs,[('A3','3 small cell gắn trần',[(x,19) for x in X3],'^'),('W3','3 AisleBeam trên tường (đồng bộ gNB)',[(x,0.6) for x in X3],'s'),('A4','Đối chứng: 4 small cell gắn trần',[(x,19) for x in X4],'^')]):
    s=D[(nm,12)].copy(); s[inrack]=np.nan
    im=ax.imshow(s.reshape(shp),origin='lower',extent=[0,60,0,40],cmap='RdYlGn',vmin=-10,vmax=40,zorder=1)
    racks(ax,0.3)
    for (x,y) in pos: ax.plot(x,y,mk,color=BL,ms=7,mec='white',zorder=5)
    a=D[(nm,12)][aisle]
    ax.set_title(f'{title}\nphủ SINR>10 dB: {np.mean(a>10)*100:.0f}%  ·  SINR 5%: {np.percentile(a,5):.1f} dB',fontsize=7.5)
    ax.set_xticks([0,20,40,60]); ax.set_yticks([0,20,40]); ax.tick_params(labelsize=6)
cb=fig.colorbar(im,ax=axs,shrink=0.85,pad=0.015); cb.set_label('SINR (dB)',fontsize=7); cb.ax.tick_params(labelsize=6)
plt.savefig(OUT+'fig_maps.png',bbox_inches='tight'); plt.close()
# ---- routing at aisle between nodes
c=3e8; f=3.8e9; lam=c/f; k=2*np.pi/lam; DH=37.5e-3; DV=45e-3; LP=12; LOSS=4.5
for x in (11.35,29.35): res[f'c{x}']=rt.trace((x,19,9.5)); res[f'w{x}']=rt.trace((x,0.3,9.5))
target=np.argmin(np.hypot(P[:,0]-20.25,P[:,1]-28.25)); R=P[target]
def g_arr(d,fr,s):
    ph,th,yl,zl=local(d,fr); ge=6-np.minimum(12*(ph/70)**2+12*(th/70)**2,25); m=np.arange(8)
    AFh=np.abs(np.exp(1j*(k*DH*np.outer(yl,m)-k*DH*m*s)).sum(1))**2/8; AFv=np.abs(1+np.exp(1j*k*DV*zl))**2/2
    return ge+10*np.log10(AFh+1e-9)+10*np.log10(AFv+1e-9)
BT=np.array([s*(2*i-1)*np.pi/8/(k*DH) for i in (1,2,3,4) for s in (1,-1)]); FR=frame(90,25)
def paths_for(node,gainfn,PT):
    L=[]
    for p in res[node]:
        if not p['valid'][target]: continue
        g=gainfn(p['dir'][[target]])[0]
        loss=fspl(p['L'][target])+p['nrk']*L_RACKREF+p['nfl']*L_FLOOR+p['pen'][target]*LP
        L.append((PT+g-loss,[c_[target] for c_ in p['chain']]))
    return sorted(L,key=lambda t:-t[0])
def tot(pl): return 10*np.log10(sum(10**(t[0]/10) for t in pl))
best=None
for x in (11.35,29.35):
    for s in BT:
        pl=paths_for(f'w{x}',lambda d,s=s:g_arr(d,FR,s),20-LOSS)
        if best is None or tot(pl)>tot(best[0]): best=(pl,x,np.degrees(np.arcsin(s)))
cand=[(paths_for(f'c{x}',g_ceil,20),x) for x in (11.35,29.35)]
pa,xa=max(cand,key=lambda t:tot(t[0]))
pd,xw,bdeg=best
print('A3 serving',xa,tot(pa),'others',[round(tot(c_[0]),1) for c_ in cand],'SINR',D[('A3',12)][target])
print('W3 serving',xw,bdeg,tot(pd),'SINR',D[('W3',12)][target])
fig,axs=plt.subplots(1,2,figsize=(9.6,4.0),dpi=200)
norm=Normalize(-115,-60); cmap=plt.cm.plasma
for ax,pl,title,tx,mk,sinr in [(axs[0],pa,'Giải pháp cũ: small cell gắn trần',(xa,19),'^',D[('A3',12)][target]),
                               (axs[1],pd,f'AisleBeam trên tường (beam lệch {abs(bdeg):.1f}°)',(xw,0.6),'s',D[('W3',12)][target])]:
    racks(ax)
    for pw,ch in pl[:8][::-1]:
        xy=np.array(ch)[:,:2]; ax.plot(xy[:,0],xy[:,1],color=cmap(norm(pw)),lw=0.8+2.2*norm(pw),zorder=4,alpha=0.9)
    others=[(x,19) for x in X3 if x!=xa] if mk=='^' else [(x,0.6) for x in X3 if x!=xw]
    for o in others:
        if o[0]<40: ax.plot(*o,mk,color='#7f7f7f',ms=8,mec='white',zorder=6)
    ax.plot(*tx,mk,color=BL,ms=9,mec='white',zorder=6); ax.plot(R[0],R[1],'s',color=OR,ms=8,mec='k',zorder=6)
    ax.text(R[0]+1,R[1]+1.6,f'AGV\nPr = {tot(pl):.0f} dBm\nSINR = {sinr:.1f} dB',fontsize=7,color=OR,zorder=7,bbox=dict(fc='white',ec='none',alpha=0.85,pad=1))
    ax.set_xlim(0,40); ax.set_ylim(0,40); ax.set_aspect('equal'); ax.set_title(title,fontsize=9); ax.tick_params(labelsize=7)
sm=plt.cm.ScalarMappable(norm=norm,cmap=cmap); cb=fig.colorbar(sm,ax=axs,shrink=0.8,pad=0.02); cb.set_label('Công suất từng tia (dBm)',fontsize=8); cb.ax.tick_params(labelsize=7)
plt.savefig(OUT+'fig_routing.png',bbox_inches='tight'); plt.close()
