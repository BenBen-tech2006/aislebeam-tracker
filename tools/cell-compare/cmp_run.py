"""So sánh AisleBeam với thêm cell trần: cùng quỹ đạo 30 AGV (seed 1..12), cùng fading, cùng anten chốt (Butler v9-g07 + mảng g2), xuyên kệ 6/12/18 dB."""
import common, sys, os, json, time, numpy as np, multiprocessing as mp
import engine_cmp as engine
import exp2
import dyn_spec_check as d
import dyn_v9g07 as v
from dyn_mcu_policy import FINAL
from lib import *
from aislesim.channel import Channel, ChannelConfig
_z=np.load(WORK+'/cand_omni.npz'); Z={k:_z[k] for k in _z.files}; POS=Z['pos']
def idx(x,y): return int(np.argmin(np.hypot(POS[:,0]-x,POS[:,1]-y)))
EX=[idx(11.35,19),idx(29.35,19),idx(47.35,19)]
# layout = list chỉ số ứng viên
LAY={
 '3cell':EX,
 '3cell+cell@15.85':EX+[idx(15.85,19)],
 '3cell+cell@42.85':EX+[idx(42.85,19)],
 '3cell+cell_toi_uu_y':EX+[idx(42.85,28.5)],
 '4cell_toi_uu':[idx(x,19) for x in (11.35,24.85,38.35,51.85)],
 '4cell_deu':[idx(x,19) for x in (6.85,20.35,38.35,51.85)],
 '6cell':EX+[idx(42.85,28.5),idx(15.85,19),idx(6.85,19)],
}
PN=dict(**FINAL,pre=True,lead=4.0,pre_dwell_min=10.0)
POLS={'nen':dict(rescue=False),'final':FINAL,'pre4':PN}
SC={ # tên: (layout, chính sách, nodes)
 '3cell':('3cell','nen',(0,1,2)),
 '3cell+3node':('3cell','pre4',(0,1,2)),'3cell+3node_final':('3cell','final',(0,1,2)),
 '3cell+1node_x11':('3cell','pre4',(0,)),'3cell+1node_x29':('3cell','pre4',(1,)),'3cell+1node_x47':('3cell','pre4',(2,)),
 '3cell+1node_x29_final':('3cell','final',(1,)),
 '3cell+cell@15.85':('3cell+cell@15.85','nen',(0,1,2)),'3cell+cell@42.85':('3cell+cell@42.85','nen',(0,1,2)),'3cell+cell_toi_uu_y':('3cell+cell_toi_uu_y','nen',(0,1,2)),
 '4cell_toi_uu':('4cell_toi_uu','nen',(0,1,2)),'4cell_deu':('4cell_deu','nen',(0,1,2)),'6cell':('6cell','nen',(0,1,2)),
 '4cell+3node':('3cell+cell@42.85','pre4',(0,1,2)),
}
_zone={}
def zone(lp):
    if lp not in _zone:
        O=Z[f'lp{lp}'][EX]; S=O.max(0); I=O.sum(0)-S; _zone[lp]=db(S/(I+N))
    return _zone[lp]
def job(a):
    sc,lp,seed=a; lay,pol,nodes=SC[sc]
    O=Z[f'lp{lp}'][LAY[lay]]
    ch=Channel(ChannelConfig(lp_db=float(lp)),v.beams(lp,0.0),O,INRACK)
    tr=exp2.load_tr(seed,int(os.environ.get('NAGV',30))); sim=engine.Sim(ch,tr,{**exp2.BASE,**POLS[pol],'nodes':nodes},seed,ch.omni); r=sim.run()
    s=r['sinr']; T,n=s.shape; dt=sim.dt; srv=r['srv'].astype(int); nc=O.shape[0]
    y=sim.xy[:,:,1]; zb=zone(lp)[sim.G]<3; za=zb&(y>=5)
    rate=engine.sinr_to_rate(s)
    load=np.stack([(srv==c).sum(1) for c in range(nc)],1)           # (T,nc)
    ld=np.take_along_axis(load,srv,1)
    tpf=rate/10; tpl=rate/np.maximum(ld,1)
    q=lambda x,p: float(np.percentile(x,p))
    ev=r['ev']; w=[e['wait'] for e in ev if e['wait'] is not None]
    return (sc,lp,seed),dict(za=int(za.sum()),lost_za=int((s[za]<3).sum()),lost_all=int((s<3).sum()),n=int(s.size),lost_y5=int(((s<3)&(y>=5)).sum()),lt6_y5=int(((s<6)&(y>=5)).sum()),
        p5f=q(tpf,5),p10f=q(tpf,10),mf=float(tpf.mean()),l4f=float((tpf<4).mean()),l5f=float((tpf<5).mean()),
        p5l=q(tpl,5),p10l=q(tpl,10),ml=float(tpl.mean()),l4l=float((tpl<4).mean()),l5l=float((tpl<5).mean()),
        s5=q(s,5),sm=q(s,50),lost_s_xe_gio=float((s<3).sum()*dt/n/(T*dt/3600)),nev=len(ev),nbeamed=len(w),wait=float(np.mean(w)) if w else 0.0,
        load_p95=q(ld,95),load_max=int(ld.max()))
if __name__=='__main__':
    names=sys.argv[1].split(',') if len(sys.argv)>1 and sys.argv[1]!='all' else list(SC)
    lps=[int(x) for x in sys.argv[2].split(',')] if len(sys.argv)>2 else [6,12,18]
    seeds=list(range(1,int(sys.argv[3])+1)) if len(sys.argv)>3 else list(range(1,13))
    out=sys.argv[4] if len(sys.argv)>4 else WORK+'/cmp.json'
    jobs=[(sc,lp,s) for lp in lps for sc in names for s in seeds]; jobs.sort(key=lambda j:-len(SC[j[0]][1]))
    t=time.time()
    with mp.Pool(4) as p: rows=dict(p.map(job,jobs,chunksize=1))
    res={}
    for (sc,lp) in sorted({(k[0],k[1]) for k in rows}):
        V=[rows[(sc,lp,s)] for s in seeds]; m=lambda k: float(np.mean([x[k] for x in V])); S=lambda k: sum(x[k] for x in V)
        res[f'{lp}/{sc}']=dict(mat_song_trong_vung_nen_pct=100*S('lost_za')/S('za'),mat_song_moi_o_pct=100*S('lost_all')/S('n'),mat_song_s_xe_gio=m('lost_s_xe_gio'),
            tp_p5_chia10=m('p5f'),tp_p10_chia10=m('p10f'),tp_tb_chia10=m('mf'),duoi4_chia10_pct=100*m('l4f'),duoi5_chia10_pct=100*m('l5f'),
            tp_p5_theo_tai=m('p5l'),tp_p10_theo_tai=m('p10l'),tp_tb_theo_tai=m('ml'),duoi4_theo_tai_pct=100*m('l4l'),duoi5_theo_tai_pct=100*m('l5l'),
            sinr_p5=m('s5'),sinr_med=m('sm'),tp_p5_chia10_ss=[float(np.mean([V[i]['p5f'] for i in range(j,len(V),2)])) for j in (0,1)],
            tp_p5_theo_tai_ss=[float(np.mean([V[i]['p5l'] for i in range(j,len(V),2)])) for j in (0,1)],su_kien=S('nev'),duoc_beam=S('nbeamed'),cho_tb=m('wait'),tai_p95=m('load_p95'))
    json.dump(res,open(out,'w'),ensure_ascii=False,indent=1)
    for k,x in res.items(): print(k,round(x['mat_song_trong_vung_nen_pct'],1),round(x['mat_song_s_xe_gio'],1),'p5/10',round(x['tp_p5_chia10'],2),'p5load',round(x['tp_p5_theo_tai'],2),'<4',round(x['duoi4_chia10_pct'],2),flush=True)
    print('xong',round(time.time()-t))
