import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE]
sys.path[:0]=[REPO+'/system/sim-agv']
import numpy as np, rc, engine, json, itertools, multiprocessing as mp, collections
SEEDS=[1,2,3,4,5,6,7,8]
BASE=dict(mode='wide',K=2,share=4,fallback='any',prio='fifo',policy='off')
def load_tr(seed,N=30):
    t=dict(np.load(WORK+f'/traj{seed}.npz')); 
    if N<30: t=dict(xy=t['xy'][:,:N],v=t['v'][:,:N],st=t['st'][:,:N],dt=t['dt'])
    return t
def metrics(sim,r):
    s=r['sinr']; z=sim.SM['base'][sim.G]<3; y=sim.xy[:,:,1]; za=z&(y>=5); zf=z&(y<5)
    V=engine.visits(sim,r); L=[x for x in V if x['dur']>=8 and x['y']>=5]
    ev=r['ev']
    return dict(nz=int(z.sum()),z3=int((s[z]<3).sum()),z6=int((s[z]<6).sum()),no=int((~z).sum()),o3=int((s[~z]<3).sum()),o6=int((s[~z]<6).sum()),
        na=int(za.sum()),a3=int((s[za]<3).sum()),a6=int((s[za]<6).sum()),nf=int(zf.sum()),f3=int((s[zf]<3).sum()),f6=int((s[zf]<6).sum()),
        g3=int((s<3).sum()),gn=int(s.size),
        L_n=len(L),L_out=float(sum(x['out_s'] for x in L)),L_dur=float(sum(x['dur'] for x in L)),L_zero=int(sum(x['out_s']<=1.0 for x in L)),
        waits=[e['wait'] for e in ev if e['wait'] is not None],
        trec=[e['t_rec']-e['t0'] for e in ev if e['t_rec'] is not None and e['t_beam'] is not None],
        alerts=sum(e['t_alert'] is not None and not e.get('skipped') for e in ev),beamed=sum(e['t_beam'] is not None for e in ev),
        skipped=sum(bool(e.get('skipped')) for e in ev),def_sw=r['def_sw'],qmax=int(r['qlen'].max()),
        tp_z=float(np.mean(engine.sinr_to_rate(s[z]))) if z.any() else 0.0,
        sinr_z=[float(x) for x in np.percentile(s[z],[5,50])] if z.any() else [0,0])
def job(a):
    lp,cfg,seed,N=a; ch=rc.get(lp); tr=load_tr(seed,N); sim=engine.Sim(ch,tr,{**BASE,**cfg},seed,ch.omni); r=sim.run(); return (lp,json.dumps(cfg,sort_keys=True),N,seed,metrics(sim,r))
def agg(rows):
    out={}
    key=lambda x:(x[0],x[1],x[2])
    for k,grp in itertools.groupby(sorted(rows,key=key),key=key):
        g=[x[4] for x in grp]; S=lambda n:float(sum(m[n] for m in g))
        W=np.concatenate([m['waits'] for m in g]) if any(m['waits'] for m in g) else np.array([np.nan])
        T=np.concatenate([m['trec'] for m in g]) if any(m['trec'] for m in g) else np.array([np.nan])
        sz=np.array([m['sinr_z'] for m in g]).mean(0)
        out[k]=dict(trong_vung_p3=S('z3')/S('nz'),trong_vung_p6=S('z6')/S('nz'),ngoai_vung_p3=S('o3')/S('no'),ngoai_vung_p6=S('o6')/S('no'),
            trong_day_p3=S('a3')/max(S('na'),1),trong_day_p6=S('a6')/max(S('na'),1),loi_ngang_p3=S('f3')/max(S('nf'),1),
            toan_doi_p3=S('g3')/S('gn'),
            luot_dai_ty_le_mat_song=S('L_out')/max(S('L_dur'),1),luot_dai_khong_mat_song=S('L_zero')/max(S('L_n'),1),
            cho_tb=float(np.nanmean(W)),cho_p95=float(np.nanpercentile(W,95)),phuc_hoi_p50=float(np.nanpercentile(T,50)),phuc_hoi_p95=float(np.nanpercentile(T,95)),
            canh_bao_gio=S('alerts')/len(g),duoc_beam_gio=S('beamed')/len(g),bo_qua_gio=S('skipped')/len(g),doi_beam_mac_dinh_gio=S('def_sw')/len(g),qmax=int(max(m['qmax'] for m in g)),
            tp_trong_vung_tb=float(np.mean([m['tp_z'] for m in g])),sinr_trong_vung_p5=float(sz[0]),sinr_trong_vung_med=float(sz[1]))
    return out
def run(cfgs,lps=(12,),Ns=(30,),seeds=SEEDS):
    jobs=[(lp,c,s,N) for lp in lps for c in cfgs for N in Ns for s in seeds]
    with mp.Pool(4) as p: rows=p.map(job,jobs)
    return agg(rows)
if __name__=='__main__':
    which=sys.argv[1]
    if which=='policy':
        cfgs=[{'rescue':False}]+[{'K':K,'policy':pol} for K in (1,2) for pol in ('off','nearest','farthest','densest','zone')]
        A=run(cfgs); json.dump({f'{k[0]}|{k[1]}|{k[2]}':v for k,v in A.items()},open('res_policy2.json','w'),indent=1)
        for k,v in A.items(): print(k[1],{a:round(b,3) for a,b in v.items() if a in('trong_vung_p3','ngoai_vung_p3','trong_day_p3','toan_doi_p3','cho_tb','phuc_hoi_p50','doi_beam_mac_dinh_gio','canh_bao_gio','duoc_beam_gio')})
    if which=='abl':
        cfgs=[{'rescue':False},{'K':1,'share':1,'fallback':'best'},{'K':2,'share':1,'fallback':'best'},{'K':1,'share':4,'fallback':'best'},{'K':1,'share':1,'fallback':'any'},
              {'K':2,'share':4,'fallback':'any'},{'K':2,'share':4,'fallback':'any','prio':'stay'},{'K':2,'share':4,'fallback':'any','prio':'sev'},
              {'K':2,'share':4,'fallback':'any','icic':10},{'K':2,'share':4,'fallback':'any','collat':'drop'},{'K':2,'share':4,'fallback':'any','T_max':20.0},
              {'K':2,'share':4,'fallback':'any','T_det':0.5,'T_rep':0.0},{'K':2,'share':4,'fallback':'any','T_det':2.0},{'K':2,'share':4,'fallback':'any','T_det':3.0},
              {'K':2,'share':4,'fallback':'any','pos_err':1.5},{'K':2,'share':4,'fallback':'any','pos_err':3.0}]
        A=run(cfgs); json.dump({f'{k[0]}|{k[1]}|{k[2]}':v for k,v in A.items()},open('res_abl.json','w'),indent=1)
        for k,v in A.items(): print(k[1],{a:round(b,3) for a,b in v.items() if a in('trong_vung_p3','ngoai_vung_p3','trong_day_p3','cho_tb','cho_p95','phuc_hoi_p50','phuc_hoi_p95','canh_bao_gio','duoc_beam_gio')})
    if which=='lp':
        cfgs=[{'rescue':False},{'K':2,'share':4,'fallback':'any'},{'K':2,'share':4,'fallback':'any','icic':10}]
        A=run(cfgs,lps=(8,18)); json.dump({f'{k[0]}|{k[1]}|{k[2]}':v for k,v in A.items()},open('res_lp.json','w'),indent=1)
        for k,v in A.items(): print(k[0],k[1],{a:round(b,3) for a,b in v.items() if a in('trong_vung_p3','ngoai_vung_p3','trong_day_p3','toan_doi_p3')})
    if which=='fleet':
        cfgs=[{'rescue':False},{'K':2,'share':4,'fallback':'any'}]
        A=run(cfgs,Ns=(10,20)); json.dump({f'{k[0]}|{k[1]}|{k[2]}':v for k,v in A.items()},open('res_fleet.json','w'),indent=1)
        for k,v in A.items(): print(k[2],k[1],{a:round(b,3) for a,b in v.items() if a in('trong_vung_p3','ngoai_vung_p3','trong_day_p3','toan_doi_p3','cho_tb')})
