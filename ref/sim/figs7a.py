# Schematic figures (no ray-tracing data needed)
import numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Wedge
plt.rcParams['font.family']='DejaVu Sans'
BL='#1f4e79'; OR='#c55a11'; GR='#548235'; RED='#c00000'
OUT='../report-v7/'
racks=[(x,5,1.2,28,8) for x in np.arange(4,58,4.5)]
X3=(11.35,29.35,47.35)
AG=[(6.85,24,0),(15.85,14,0),(11.35,30,0),(20.35,26,1),(24.85,10,1),(33.85,29,1),(29.35,18,1),(38.35,12,2),(42.85,27,2),(51.85,17,2),(47.35,8,2)]
SERVED={0:1,1:5,2:8}   # node -> index of AGV served in this slot
# ---------- Fig 1: 3D scene
fig=plt.figure(figsize=(8,5),dpi=200); ax=fig.add_subplot(111,projection='3d',computed_zorder=False)
for (x,y,w,l,h) in racks:
    ax.bar3d(x,y,0,w,l,h,color='#b8c4d0',edgecolor='#7f8c99',linewidth=0.3,alpha=0.28,shade=False)
ants=[np.array([x,0,9.5]) for x in X3]
for a_ in ants:
    ax.scatter(*a_,s=110,c=BL,marker='s',depthshade=False,zorder=25); ax.plot([a_[0]]*2,[0,0],[0,9.5],color=BL,lw=1.5,zorder=24)
ax.text2D(0.03,0.70,'3 nút AisleBeam trên tường đầu dãy kệ (cao 9.5 m)',transform=ax.transAxes,color=BL,fontsize=8,bbox=dict(fc='white',ec='none',alpha=0.8,pad=1),zorder=30)
for i,(xa,ya,n) in enumerate(AG):
    srv=(SERVED[n]==i)
    ax.bar3d(xa-0.8,ya-0.8,0,1.6,1.6,0.8,color=OR if srv else '#f4b183',edgecolor='k',linewidth=0.3,zorder=20)
    if srv:
        a_=ants[n]; v=np.array([xa,ya,0.5])-a_
        for a in np.linspace(-0.035,0.035,7):
            rot=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
            p=a_+rot@v; ax.plot(*zip(a_,p),color=GR,alpha=0.6,lw=1.2,zorder=15)
sc=np.array([29.35,19,10]); ax.scatter(*sc,s=60,c=RED,marker='^',depthshade=False)
ax.text(30,25,11.2,'small cell gắn trần (giải pháp cũ)',color=RED,fontsize=7,bbox=dict(fc='white',ec='none',alpha=0.8,pad=1),zorder=30)
blk=np.array([42.85,27,0.5]); ax.plot(*zip(sc,blk),color=RED,ls='--',lw=1.2,zorder=15)
ax.text(44,32,1.8,'tia bị kệ chắn',color=RED,fontsize=7,bbox=dict(fc='white',ec='none',alpha=0.8,pad=1),zorder=30)
ax.text(52,6,3.0,'AGV',color=OR,fontsize=8,bbox=dict(fc='white',ec='none',alpha=0.8,pad=1),zorder=30)
ax.set_xlim(0,60); ax.set_ylim(0,40); ax.set_zlim(0,14)
ax.set_box_aspect((60,40,15)); ax.view_init(elev=24,azim=-52)
ax.set_xlabel('x (m)',fontsize=7); ax.set_ylabel('y (m)',fontsize=7); ax.set_zlabel('z (m)',fontsize=7); ax.tick_params(labelsize=6)
plt.tight_layout(); plt.savefig(OUT+'fig_3d.png',bbox_inches='tight'); plt.close()
# ---------- Fig 2: top view
BANG=[-67.1,-41.1,-23.2,-7.6,7.6,23.2,41.1,67.1]
fig,ax=plt.subplots(figsize=(7.4,4.6),dpi=200)
for (x,y,w,l,h) in racks: ax.add_patch(Rectangle((x,y),w,l,fc='#b8c4d0',ec='#7f8c99',zorder=1))
for xb in (20.35,38.35): ax.axvline(xb,color='#7f7f7f',ls=':',lw=0.9,zorder=1)
for j,nx in enumerate(X3):
    for b in BANG:
        r=np.radians(b); L=4.2
        ax.plot([nx,nx+L*np.sin(r)],[0.3,0.3+L*np.cos(r)],color=BL,lw=0.6,alpha=0.8,zorder=2)
    xa,ya,_=AG[SERVED[j]]; ang=np.degrees(np.arctan2(ya,xa-nx)); r=np.hypot(xa-nx,ya)
    ax.add_patch(Wedge((nx,0.3),r+2.5,ang-7,ang+7,fc=GR,alpha=0.45,ec=GR,zorder=3))
    ax.plot(nx,0.6,'s',color=BL,ms=9,mec='white',zorder=6); ax.text(nx,-2.2,f'Nút {j+1}',ha='center',fontsize=7.5,color=BL)
    ax.text(nx,36.5,f'vùng nút {j+1}',ha='center',fontsize=7,color='#555')
for i,(xa,ya,n) in enumerate(AG):
    srv=(SERVED[n]==i)
    ax.add_patch(Rectangle((xa-0.7,ya-0.7),1.4,1.4,fc=OR if srv else '#f4b183',ec='k',lw=1.0 if srv else 0.3,zorder=6))
ax.set_xlim(0,60); ax.set_ylim(-3.5,40); ax.set_aspect('equal'); ax.set_xlabel('x (m)',fontsize=8); ax.set_ylabel('y (m)',fontsize=8)
ax.tick_params(labelsize=7); plt.tight_layout(); plt.savefig(OUT+'fig_top.png'); plt.close()
# ---------- Fig 3: beam schedule timeline
cm=plt.cm.tab10; BC=[cm(i) for i in range(8)]
fig,ax=plt.subplots(figsize=(9,3.0),dpi=200); ax.axis('off'); ax.set_xlim(-14,100); ax.set_ylim(-1,24)
ax.text(-14,17.5,'Nút AisleBeam\n(beam đang bật)',fontsize=7,va='center')
ax.text(-14,9.0,'gNB → nút\n(lệnh beam)',fontsize=7,va='center',color=BL)
ax.text(-14,2.5,'AGV → gNB',fontsize=7,va='center',color=OR)
x=0
for b in range(8):
    ax.add_patch(Rectangle((x,15),2.6,5,fc=BC[b],ec='k',lw=0.4)); ax.text(x+1.3,17.5,f'{b+1}',ha='center',va='center',fontsize=6,color='white',weight='bold'); x+=2.8
ax.annotate('',xy=(0,21.5),xytext=(22.4,21.5),arrowprops=dict(arrowstyle='<->',lw=0.6)); ax.text(11.2,22.3,'SSB burst (mỗi 20 ms): quét 8 beam',ha='center',fontsize=6.5)
ax.annotate('',xy=(26,3.8),xytext=(14,14.5),arrowprops=dict(arrowstyle='->',lw=0.7,color=OR))
ax.text(27,2.5,'① mỗi AGV báo SSB (beam) mạnh nhất',fontsize=6.5,color=OR,va='center')
sched=[('AGV 4',3),('AGV 2',6),('AGV 4',3),('AGV 1',5),('AGV 7',1),('AGV 2',6),('AGV 9',4),('AGV 1',5)]
x0=26
for i,(u,b) in enumerate(sched):
    xs=x0+i*9
    ax.add_patch(Rectangle((xs,15),8.6,5,fc=BC[b-1],ec='k',lw=0.4,alpha=0.85))
    ax.text(xs+4.3,17.5,f'{u}\nbeam {b}',ha='center',va='center',fontsize=5.8,color='white',weight='bold')
    ax.annotate('',xy=(xs+0.3,14.6),xytext=(xs-2.5,9.8),arrowprops=dict(arrowstyle='->',lw=0.6,color=BL))
    ax.text(xs+4.3,21.0,f'slot {i+1}',fontsize=5.5,color='#555',ha='center')
ax.text(40,8.6,'② gNB lập lịch AGV cho từng slot và báo trước chỉ số beam (SCI của NCR)',fontsize=6.5,color=BL,va='center')
ax.text(40,6.0,'③ nút đổi beam đúng biên slot (0.5 ms), SP8T chuyển < 1 µs, ngắn hơn CP 2.3 µs',fontsize=6.5,color=BL,va='center')
plt.savefig(OUT+'fig_sync.png',bbox_inches='tight'); plt.close()
# ---------- Fig 6: multi-AGV bars
cfg=['A2\n2 cell trần','W2\n2 AisleBeam\nlệnh MQTT','W2s\n2 AisleBeam\nđồng bộ gNB','A3\n3 cell trần','W3s\n3 AisleBeam\nđồng bộ gNB','A4\n4 cell trần']
vals=np.array([[13.1,6.6,4.6],[11.7,5.8,4.0],[22.6,11.4,7.7],[11.6,6.0,4.2],[37.9,18.0,11.8],[42.3,25.7,18.6]])
sinr=[2.5,2.2,7.5,0.2,7.4,13.2]
fig,ax=plt.subplots(figsize=(8,3.6),dpi=200)
cols=['#9dc3e6','#5b9bd5','#1f4e79']; w=0.26
for j,(N,cc) in enumerate(zip((10,20,30),cols)):
    xx=np.arange(6)+(j-1)*w; ax.bar(xx,vals[:,j],w,color=cc,label=f'{N} AGV')
    for xi,v in zip(xx,vals[:,j]): ax.text(xi,v+0.6,f'{v:.0f}' if v>=10 else f'{v:.1f}',ha='center',fontsize=6)
ax.axhline(5,color=RED,ls='--',lw=1); ax.text(5.55,5.8,'yêu cầu 5 Mbps',color=RED,fontsize=7,ha='right')
for xb in (2.5,4.5): ax.axvline(xb,color='#999',ls=':',lw=0.8)
for xc,t in [(1,'2 radio'),(3.5,'3 radio'),(5,'4 radio')]: ax.text(xc,47,t,ha='center',fontsize=8,color='#555')
for i,s in enumerate(sinr): ax.text(i,-6.5,f'SINR 5%:\n{s} dB',ha='center',fontsize=6.5,color='#555')
ax.set_xticks(range(6)); ax.set_xticklabels(cfg,fontsize=7); ax.set_ylim(-9,50); ax.axhline(0,color='k',lw=0.8)
ax.set_ylabel('Throughput mỗi AGV,\n5% xấu nhất (Mbps)',fontsize=8); ax.tick_params(axis='y',labelsize=7)
ax.legend(fontsize=7,loc='upper left'); ax.grid(axis='y',alpha=0.3)
plt.tight_layout(); plt.savefig(OUT+'fig_agv.png'); plt.close()
# ---------- Fig 7: array
fig,(a1,a2)=plt.subplots(1,2,figsize=(8,2.6),dpi=200,gridspec_kw={'width_ratios':[3,1.3]})
L=24
a1.add_patch(Rectangle((-20,-25),340,110,fc='#eef2f6',ec='k',lw=0.6))
for i in range(8):
    for j in range(2):
        cx=20+37.5*i; cy=18+45*j
        a1.add_patch(Rectangle((cx-L/2,cy-L/2),L,L,fc='#d4a017',ec='k',lw=0.4))
        a1.plot([cx-4,cx+4],[cy-4,cy+4],'k',lw=0.6); a1.plot([cx-4,cx+4],[cy+4,cy-4],'k',lw=0.6)
    a1.text(20+37.5*i,-17,f'C{i+1}',ha='center',fontsize=6)
a1.annotate('',xy=(20,75),xytext=(57.5,75),arrowprops=dict(arrowstyle='<->',lw=0.7)); a1.text(38.7,78,'37.5 mm',ha='center',fontsize=6)
a1.annotate('',xy=(-10,18),xytext=(-10,63),arrowprops=dict(arrowstyle='<->',lw=0.7)); a1.text(-14,40,'45 mm',rotation=90,va='center',fontsize=6)
a1.text(150,-35,'≈ 320 × 110 mm, 16 phần tử; cột C1–C8 nối 8 cổng ra của ma trận Butler; mỗi phần tử 2 cổng ±45°',ha='center',fontsize=6.5)
a1.set_xlim(-25,325); a1.set_ylim(-42,90); a1.set_aspect('equal'); a1.axis('off'); a1.set_title('Mặt trước mảng 2×8',fontsize=8)
a2.add_patch(Rectangle((0,0),40,1.5,fc='#b87333')); a2.text(20,-3,'ground (Al/Cu)',ha='center',fontsize=6)
a2.add_patch(Rectangle((8,8),24,0.8,fc='#d4a017')); a2.text(20,10.5,'patch (PCB 1 lớp)',ha='center',fontsize=6)
a2.plot([15,15],[-6,8],'k',lw=1.2); a2.text(15.8,4,'probe',fontsize=6)
a2.annotate('',xy=(36,1.5),xytext=(36,8),arrowprops=dict(arrowstyle='<->',lw=0.6)); a2.text(37,4.5,'khe\nkhí\n~6 mm',fontsize=5.5)
a2.add_patch(Rectangle((12,-9),6,3,fc='#999')); a2.text(20,-9,'SMA',fontsize=6)
a2.set_xlim(-2,46); a2.set_ylim(-11,14); a2.axis('off'); a2.set_title('Mặt cắt phần tử',fontsize=8)
plt.tight_layout(); plt.savefig(OUT+'fig_array.png'); plt.close()
# ---------- Fig 8: Butler beams
k=2*np.pi*3.8e9/3e8; DH=37.5e-3
ph=np.linspace(-90,90,1801); r=np.radians(ph); m=np.arange(8)
ge=6-np.minimum(12*(ph/70)**2,25)
fig,ax=plt.subplots(figsize=(7.4,2.9),dpi=200)
info=[]
for i,b in enumerate(sorted(BANG)):
    s=np.sin(np.radians(b)); AF=np.abs(np.exp(1j*k*DH*np.outer(np.sin(r)-s,m)).sum(1))**2/8
    g=ge+10*np.log10(AF+1e-9)+3
    ax.plot(ph,g,color=BC[i],lw=1.3)
    pk=g.max(); ax.text(ph[g.argmax()],pk+0.8,f'{b:+.1f}°',ha='center',fontsize=6,color=BC[i])
    above=ph[g>=pk-3]; info.append((b,pk,above.max()-above.min()))
ax.set_xlim(-90,90); ax.set_ylim(-5,22); ax.set_xlabel('Góc phương vị so với pháp tuyến mảng (°)',fontsize=8); ax.set_ylabel('Gain (dBi)',fontsize=8)
ax.axvspan(-45,45,color='#e2efda',alpha=0.5,zorder=0); ax.text(0,20.6,'vùng lối đi chính (±45°)',ha='center',fontsize=6.5,color=GR)
ax.grid(alpha=0.3); ax.tick_params(labelsize=7)
plt.tight_layout(); plt.savefig(OUT+'fig_beams.png'); plt.close()
for b,pk,hp in info: print(f'beam {b:+6.1f}: peak {pk:5.1f} dBi, HPBW {hp:5.1f}')
# crossover between 7.6 and 23.2
def gb(b,x):
    s=np.sin(np.radians(b)); AF=np.abs(np.exp(1j*k*DH*np.outer(np.sin(np.radians(x))-s,m)).sum(1))**2/8
    return 6-np.minimum(12*(np.atleast_1d(x)/70)**2,25)+10*np.log10(AF)+3
xx=np.linspace(7.6,23.2,2000); d=np.abs(gb(7.6,xx)-gb(23.2,xx)); xc=xx[d.argmin()]
print('crossover 7.6/23.2 at',xc,'gain',gb(7.6,np.array([xc])),'vs peak',gb(7.6,np.array([7.6])))
xx=np.linspace(-7.6,7.6,2000); d=np.abs(gb(7.6,xx)-gb(-7.6,xx)); xc=xx[d.argmin()]
print('crossover ±7.6 at',xc,'gain',gb(7.6,np.array([xc])))
# ---------- Fig 9: back-end block diagram
fig,ax=plt.subplots(figsize=(8.6,3.4),dpi=200); ax.axis('off'); ax.set_xlim(0,100); ax.set_ylim(-5,38)
def box(x,y,w,h,t,c,ls='-'):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.4',fc=c,ec='k',lw=0.6,ls=ls)); ax.text(x+w/2,y+h/2,t,ha='center',va='center',fontsize=6.3)
def arr(x1,y1,x2,y2,c='k',ls='-'): ax.annotate('',xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle='->',lw=0.9,color=c,ls=ls))
box(1,24,17,10,'gNB 5G\n(PoC: srsRAN + USRP;\nthương mại: small cell/NCR)','#e7f1fb')
box(25,24,12,10,'Switch SP8T\n1 vào → 8 ra','#fbe5d6')
box(44,24,15,10,'Ma trận Butler 8×8\n(PCB, 8 beam cố định)','#fbe5d6')
box(66,24,14,10,'8 cột × chia dọc 1:2','#fbe5d6')
box(86,24,13,10,'Mảng anten\n2×8','#e2efda')
arr(18.4,29,24.6,29); ax.text(19,30.5,'1 cáp RF',fontsize=5.5)
for a,b in [(37.4,43.6),(59.4,65.6),(80.4,85.6)]:
    for dy in (-2,-0.7,0.7,2): arr(a,29+dy,b,29+dy)
ax.text(40.5,33.2,'1 trong 8',fontsize=5.5,ha='center'); ax.text(62.5,33.2,'8 đường',fontsize=5.5,ha='center')
box(25,4,18,10,'MCU STM32\nnhận lịch beam,\nđổi beam theo xung slot','#fff2cc')
arr(34,14.4,31,23.6,BL); ax.text(33.5,18.5,'3 bit GPIO',fontsize=5.5,color=BL)
box(1,4,17,10,'Scheduler gNB\nAGV nào, beam nào,\nslot nào','#fff2cc')
arr(18.4,10.5,24.6,10.5,BL); ax.text(18.6,12.2,'lịch beam\n(Ethernet)',fontsize=5.3,color=BL)
ax.plot([9,9],[23.6,14.4],color='k',lw=0.8); ax.text(9.8,19,'(trong gNB)',fontsize=5.3,color='#555')
arr(16,23.6,27,14.4,BL); ax.text(22.2,19.6,'xung biên slot\n(GPIO/PPS)',fontsize=5.3,color=BL)
box(50,4,22,10,'Fleet manager (tùy chọn)\nvị trí AGV → dự đoán beam\nkhi xe sắp đổi lối','#f2f2f2',ls='--')
ax.annotate('',xy=(9,3.4),xytext=(61,3.4),arrowprops=dict(arrowstyle='->',lw=0.9,color='#7f7f7f',ls='--',connectionstyle='arc3,rad=-0.18'))
box(78,4,21,10,'Phân cực thứ 2 (bản đầy đủ):\nthêm 1 SP8T + 1 Butler\n→ MIMO 2×2','#f2f2f2',ls='--')
plt.savefig(OUT+'fig_backend.png',bbox_inches='tight'); plt.close()
print('ok')
