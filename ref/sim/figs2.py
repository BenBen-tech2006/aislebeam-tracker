import numpy as np, pickle, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.colors import Normalize
import ana
from ana import *
plt.rcParams['font.family']='DejaVu Sans'
P=ana.P; inrack=ana.inrack; shp=pickle.load(open('rt.pkl','rb'))['shape']
out=pickle.load(open('ana.pkl','rb'))
names=list(CFG.keys()); LP=12
m=~inrack; aisle=m&(P[:,1]>5)&(P[:,1]<33)
def racks(ax,lw=0.4):
    for x in rt_x: ax.add_patch(Rectangle((x,5),1.2,28,fc='#9aa5b1',ec='#5f6b77',lw=lw,zorder=3))
import rt; rt_x=rt.RX0
NODEPOS={'ceil':[(15.85,19),(42.85,19)],'sector':[(15.85,0.3),(42.85,0.3)],'beam_c':[(0.3,0.3),(59.7,0.3)],'beam_w':[(15.85,0.3),(42.85,0.3)]}
keys=['ceil','sector','beam_c','beam_w']; mk=['^','s','D','s']
# ---- heatmaps
fig,axs=plt.subplots(2,2,figsize=(10,6.6),dpi=200)
for ax,nm,kk,mm in zip(axs.ravel(),names,keys,mk):
    s=out[(nm,LP)][0].copy(); s[inrack]=np.nan
    im=ax.imshow(s.reshape(shp),origin='lower',extent=[0,60,0,40],cmap='RdYlGn',vmin=-10,vmax=40,zorder=1)
    racks(ax)
    for (x,y) in NODEPOS[kk]: ax.plot(x,y,mm,color='#1f4e79',ms=8,mec='white',zorder=5)
    a=out[(nm,LP)][0][aisle]
    ax.set_title(f'{nm}\nphủ SINR>10 dB: {np.mean(a>10)*100:.0f}%  ·  SINR 5%: {np.percentile(a,5):.1f} dB',fontsize=8.5)
    ax.set_xticks([0,20,40,60]); ax.set_yticks([0,20,40]); ax.tick_params(labelsize=7)
cb=fig.colorbar(im,ax=axs,shrink=0.8,pad=0.02); cb.set_label('SINR (dB)',fontsize=8); cb.ax.tick_params(labelsize=7)
plt.savefig('fig_sinr_maps.png',bbox_inches='tight'); plt.close()
# ---- CDF
fig,ax=plt.subplots(figsize=(6.4,3.2),dpi=200)
cols=['#c00000','#7f7f7f','#c55a11','#1f4e79']
for nm,cc in zip(names,cols):
    a=np.sort(out[(nm,LP)][0][aisle]); ax.plot(a,np.arange(1,len(a)+1)/len(a),color=cc,lw=1.8,label=nm)
ax.axvline(10,color='k',ls=':',lw=0.8); ax.text(10.5,0.03,'ngưỡng 10 dB',fontsize=7)
ax.set_xlim(-20,60); ax.set_xlabel('SINR trong lối đi (dB)'); ax.set_ylabel('CDF'); ax.grid(alpha=0.3); ax.legend(fontsize=7,loc='upper left')
plt.tight_layout(); plt.savefig('fig_cdf.png'); plt.close()
# ---- routing for one AGV
target=np.argmin(np.hypot(P[:,0]-24.75,P[:,1]-28.25)); R=P[target]
def paths_for(node,gainfn):
    L=[]
    for p in ana.res[node]:
        if not p['valid'][target]: continue
        g=gainfn(p['dir'][[target]])[0]
        loss=fspl(p['L'][target])+p['nrk']*L_RACKREF+p['nfl']*L_FLOOR+p['pen'][target]*LP
        L.append((PT+g-loss,[c_[target] for c_ in p['chain']],p['pen'][target],p['seq']))
    return sorted(L,key=lambda t:-t[0])
pa=paths_for('ceil1',g_ceil)
fr=frame(90,25)
bp=[sum(10**(t[0]/10) for t in paths_for('wall1',lambda d,b=b:g_array(d,fr,b))) for b in CODE]
bb=CODE[int(np.argmax(bp))]
pd=paths_for('wall1',lambda d:g_array(d,fr,bb))
fig,axs=plt.subplots(1,2,figsize=(10,4.2),dpi=200)
norm=Normalize(-110,-50); cmap=plt.cm.plasma
for ax,pl,title,tx,mm in [(axs[0],pa,'Giải pháp cũ: small cell gắn trần',(15.85,19),'^'),(axs[1],pd,f'AisleBeam trên tường (beam {bb:+.1f}°)',(15.85,0.3),'s')]:
    racks(ax)
    for pw,ch,pen,seq in pl[:8][::-1]:
        xy=np.array(ch)[:,:2]; ax.plot(xy[:,0],xy[:,1],color=cmap(norm(pw)),lw=0.8+2.2*norm(pw),zorder=4,alpha=0.9)
    ax.plot(*tx,mm,color='#1f4e79',ms=9,mec='white',zorder=6); ax.plot(R[0],R[1],'s',color='#c55a11',ms=8,mec='k',zorder=6)
    tot=10*np.log10(sum(10**(t[0]/10) for t in pl))
    ax.text(R[0]+1,R[1]+1.2,f'AGV\nPr = {tot:.0f} dBm',fontsize=7.5,color='#c55a11',zorder=7,bbox=dict(fc='white',ec='none',alpha=0.85,pad=1))
    ax.set_xlim(0,40); ax.set_ylim(0,40); ax.set_aspect('equal'); ax.set_title(title,fontsize=9); ax.tick_params(labelsize=7)
    print(title,'total',tot,[(round(t[0],1),t[2],len(t[3])) for t in pl[:6]])
sm=plt.cm.ScalarMappable(norm=norm,cmap=cmap); cb=fig.colorbar(sm,ax=axs,shrink=0.8,pad=0.02); cb.set_label('Công suất từng tia (dBm)',fontsize=8); cb.ax.tick_params(labelsize=7)
plt.savefig('fig_routing.png',bbox_inches='tight'); plt.close()
