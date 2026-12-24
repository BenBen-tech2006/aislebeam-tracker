import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..','..'))
WORK=os.environ.get('RESCUE_WORK','/tmp/rescue-spec')
sys.path[:0]=[HERE]
"""Động cơ mô phỏng cứu sóng: lớp nền (3 cell trần omni) + 3 nút AisleBeam cứu theo yêu cầu."""
import numpy as np, rc
def static_maps_wide2(ch,wide,nodes):
    O=wide; S=O.max(0); I=O.sum(0)-S; N=ch.noise_mw; base=db(S/(I+N)); nb=ch.beam[nodes]
    Sj=wide[nodes][:,None,:]+nb; Ij=(wide.sum(0)[None,None,:]-wide[nodes][:,None,:])
    aft=db(Sj/(Ij+N)).reshape(len(nodes)*NB,-1)
    return dict(base=base,srv=O.argmax(0),S=S,I=I,aft_all=aft)
NB=rc.NB
from aislesim.channel import GRID, NX, NY, BEAM_DEG, rate_mbps
db=rc.db
NODES=[(11.35,0.3,9.5),(29.35,0.3,9.5),(47.35,0.3,9.5)]
def gidx(xy):
    ix=np.clip((xy[...,0]/GRID).astype(int),0,NX-1); iy=np.clip((xy[...,1]/GRID).astype(int),0,NY-1); return iy*NX+ix
def sinr_to_rate(s): return np.minimum(0.6*np.log2(1+10**(np.asarray(s)/10)),5.5)*75.0   # Mbps toàn băng 100 MHz
DEF=dict(T_det=1.0, T_rep=1.0, theta_loss=3.0, theta_rec=5.0, theta_succ=6.0, theta_rel=6.0, rel_hold=1.0, T_max=60.0,
         K=1, share=1, prio='fifo', fallback='best', policy='off', pol_period=2.0, rescue=True, pos_err=0.0, fading=1.5, track=True, collat='count', mode='ceil', skip_s=3.0, rho=1.0, icic=0.0, mcu='base', att_set=(0.0,3.0,6.0,10.0), tp_thr=5.0, tp_guard=0.0, soft_w=0.0, tp_hi=6.0, review=True, pre=False, lead=4.0, lat_pre=0.5, pre_lag=0.5, pre_dwell_min=3.0, pre_pred='heading', hdg_err=0.0, cool=5.0, harm_w=1.0, tgt_db=None, att_w=0.0005, rev_dt=1.0)
def fade_series(T,n,sig,tau,dt,seed):
    rng=np.random.default_rng(seed+99); r=np.exp(-dt/tau); x=rng.standard_normal(n)*sig; out=np.zeros((T,n))
    for k in range(T): x=r*x+np.sqrt(1-r*r)*sig*rng.standard_normal(n); out[k]=x
    return out
class Sim:
    def __init__(s,ch,tr,cfg,seed=0,wide=None):
        s.ch=ch; s.cfg={**DEF,**cfg}; s.dt=float(tr['dt']); s.xy=tr['xy']; s.st=tr['st']; s.T,s.n=s.xy.shape[:2]
        s.G=gidx(s.xy); s.F=fade_series(s.T,s.n,s.cfg['fading'],2.0,s.dt,seed)
        s.nodes=list(s.cfg.get('nodes',(0,1,2))); s.nc=wide.shape[0]; s.SM=static_maps_wide2(ch,wide,s.nodes); s.BS=ch.beam; s.O=wide; s.N=ch.noise_mw
        s.rng=np.random.default_rng(seed+7); s.def_sw=0; s.att=np.zeros(s.n); s._cur=None; s.cool=np.zeros(s.n); s.n_review=0; s._pre=np.zeros(s.n,bool); s._ent=np.zeros(s.n,bool); s._pctx=None; s._perr={}; s.pre_stats=dict(trigger=0,expired=0,entered=0,cancel=0)
    # ---- dự đoán tĩnh (bảng tra từ khảo sát) ----
    def pred_after(s,g,j,b): return db((s.SM['S'][g]+s.BS[j,b,g])/(s.SM['I'][g]+s.N))
    def run(s):
        c=s.cfg; n,T,dt=s.n,s.T,s.dt; K=c['K']
        status=np.zeros(n,int)      # 0 ok,1 chờ báo (T_det),2 đã báo chờ beam,3 được phục vụ
        t0=np.full(n,-1.0); alert_at=np.full(n,np.inf); ghat=np.zeros(n,int)
        asg=[None]*n; t_asg=np.full(n,-1.0); served_since=np.full(n,-1.0); out_hold=np.zeros(n)
        lost=np.zeros(n,bool)                 # trạng thái mất sóng thực (có trễ hysteresis)
        ev=[]; evid=np.full(n,-1); pre=s._pre; entered=s._ent
        defb=[[-1]*K for _ in range(3)]; last_pol=-1e9
        sin_log=np.zeros((T,n),np.float32); sin0_log=np.zeros((T,n),np.float32); served_log=np.zeros((T,n),np.int8)
        qlen=np.zeros(T,int); nbeams=np.zeros(T,int); srv_log=np.zeros((T,n),np.int8)
        zone_static=s.SM['base']
        for k in range(T):
            t=k*dt; g=s.G[k]; f=s.F[k]
            O=s.O[:,g]; srv=O.argmax(0)
            beams={}   # (j,b)->dict(targets:set)
            for i in range(n):
                if status[i]==3:
                    j,b=asg[i]
                    if c['mode']=='wide': srv[i]=j
                    d=beams.setdefault((j,b),dict(tg=set(),relay=(j if c['mode']=='wide' else srv[i]))); d['tg'].add(i)
            load=np.bincount(srv,minlength=s.nc)
            I0=((O*(load>0)[:,None]).sum(0)-O[srv,np.arange(n)])*c['rho']
            Sx=O[srv,np.arange(n)]*10**(f/10)
            I0=np.where(status==3,I0*10**(-c['icic']/10),I0)
            sin0=db(Sx/(I0+s.N))
            # ----- beam mặc định (chỉ nút có ô trống) -----
            if c['policy']!='off' and t-last_pol>=c['pol_period']:
                last_pol=t; s._defaults(defb,k,g,srv,status,beams,K)
            act=dict(beams)
            for j in range(3):
                used=len({b for (jj,b) in beams if jj==j}); free=K-used
                for sl in range(min(free,K)):
                    b=defb[j][sl]
                    if b>=0 and (j,b) not in act: act[(j,b)]=dict(tg=set(),relay=j)
            # ----- SINR thực (có mọi beam) -----
            Sg=Sx.copy(); Ig=I0.copy()
            for (j,b),d in act.items():
                P=s.BS[j,b,g]*10**(-(float(s.att[list(d['tg'])].min()) if d['tg'] else 0.0)/10)
                m=np.array([(i in d['tg']) or (srv[i]==d['relay'] and c['collat']!='drop') for i in range(n)])
                if c['collat']=='drop': Sg+=np.where(m,P,0); continue
                Sg+=np.where(m,P,0); Ig+=np.where(m,0,P)
            sinr=db(Sg/(Ig+s.N)); s._cur=dict(Sg=Sg.copy(),Ig=Ig.copy(),sinr=sinr.copy(),srv=srv.copy(),g=g.copy()); sin_log[k]=sinr; sin0_log[k]=sin0; srv_log[k]=srv; served_log[k]=(status==3)
            # ----- máy trạng thái sự kiện -----
            for i in range(n):
                if not lost[i] and sinr[i]<c['theta_loss']:
                    lost[i]=True; t0[i]=t; evid[i]=len(ev)
                    ev.append(dict(i=i,t0=t,x0=float(s.xy[k,i,0]),y0=float(s.xy[k,i,1]),sinr0=float(sinr[i]),sinr_base=float(sin0[i]),
                                   t_alert=None,t_beam=None,t_rec=None,t_end=None,asg=None,sinr_after=None,state0=int(s.st[k,i]),
                                   node=None,beam=None,wait=None,end_by=None,leave_t=None,out_s=None,gstart=int(g[i]),cell=int(srv[i])))
                    if c['rescue'] and status[i]==0:
                        status[i]=1; alert_at[i]=t+c['T_det']
                        stal=s.rng.uniform(0,c['T_rep']); kk=max(0,k-int(round(stal/dt))); ghat[i]=gidx(s.xy[kk,i]+s._err())
                elif lost[i]:
                    e=ev[evid[i]]
                    if e['t_rec'] is None and sinr[i]>=c['theta_succ']: e['t_rec']=t
                    if sinr[i]>=c['theta_rec']:        # hết mất sóng
                        lost[i]=False; e['t_end']=t
                        if status[i]==1: status[i]=0; e['end_by']='tự khỏi trước khi báo'
                        elif status[i]==2: status[i]=0; e['end_by']='rời vùng khi đang chờ'
                        elif status[i]==3: e['end_by']='beam cứu'
                        else: e['end_by']='rời vùng'
            # ----- phát yêu cầu, gán beam -----
            for i in range(n):
                if status[i]==1 and pre[i] and t>=alert_at[i]-1e-9: status[i]=2
                elif status[i]==1 and t>=alert_at[i]-1e-9:
                    ev[evid[i]]['t_alert']=t
                    if s._exit_time(k,i)<c['skip_s']: status[i]=0; ev[evid[i]]['end_by']='bỏ qua (sắp rời vùng)'; ev[evid[i]]['skipped']=True
                    else: status[i]=2
            if c['pre']:
                for i in range(n):
                    if status[i]==0 and not lost[i] and t>=s.cool[i] and s.st[k,i]!=4:
                        fc=s._forecast(k,i)
                        if fc is not None and fc[0]<=c['lead'] and fc[1]>=c['pre_dwell_min']:
                            status[i]=1; alert_at[i]=t+c['lat_pre']; pre[i]=True; entered[i]=False; ghat[i]=fc[2]; s.pre_stats['trigger']+=1
                    elif status[i] in (1,2) and pre[i]:
                        fc=s._forecast(k,i)
                        if fc is None or fc[0]>c['lead']+1.0: status[i]=0; pre[i]=False; s.pre_stats['cancel']+=1
                        else: ghat[i]=fc[2]
            req=[i for i in range(n) if status[i]==2]
            if req:
                key={'fifo':lambda i:ev[evid[i]]['t0'],'sev':lambda i:sin0[i],
                     'stay':lambda i:(0 if s.st[k,i]!=1 else 1, ev[evid[i]]['t0'])}[c['prio']]
                for i in sorted(req,key=key):
                    if pre[i]: s._assign_pre(i,k,ghat[i],asg,beams,status,t_asg,served_since,ev,evid,t,srv,lost)
                    else: s._assign(i,k,ghat[i],asg,beams,status,t_asg,served_since,ev,evid,t,srv)
            # ----- theo dõi + nhả beam -----
            for i in range(n):
                if status[i]!=3: continue
                zs=zone_static[g[i]]
                if pre[i] and not entered[i]:
                    if zs<c['theta_rel']: entered[i]=True; s.pre_stats['entered']+=1
                    elif t-served_since[i]>c['lead']+3.0:
                        status[i]=0; asg[i]=None; pre[i]=False; s.pre_stats['expired']+=1
                        continue
                    else: continue
                out_hold[i]=out_hold[i]+dt if zs>=c['theta_rel'] else 0.0
                rel=out_hold[i]>=c['rel_hold']; to=(t-served_since[i])>=c['T_max']
                if rel or to:
                    status[i]=0; asg[i]=None; out_hold[i]=0; pre[i]=False; entered[i]=False
                    e=ev[evid[i]] if evid[i]>=0 else None
                    if e is not None: e['released']='rời vùng' if rel else 'hết thời gian giữ'
                    if lost[i] and e is not None and to: e['end_by']=e['end_by'] or 'hết thời gian giữ'
                elif c['track'] and abs((t-served_since[i])%1.0)<dt/2 and t>served_since[i]:
                    s._retrack(i,k,asg,beams,srv)
            if c['mcu']!='base' and c['review'] and abs((t/c['rev_dt'])-round(t/c['rev_dt']))<dt/2/c['rev_dt'] and t>0: s._review(t,beams,status,asg,ev,evid,lost)
            if lost.any() or True: qlen[k]=int((status==2).sum()); nbeams[k]=sum(1 for st_ in status if st_==3)
        for i in range(n):
            if lost[i]: ev[evid[i]]['t_end']=None
        return dict(def_sw=s.def_sw,ev=ev,srv=srv_log,sinr=sin_log,sinr0=sin0_log,served=served_log,qlen=qlen,nbeams=nbeams)
    def _exit_time(s,k,i):
        zs=s.SM['base']; p=s.xy[k,i]; q=s.xy[max(0,k-2),i]; v=(p-q)/(2*s.dt); sp=np.hypot(*v)
        if sp<0.1: return 1e9
        for tau in np.arange(0.5,30,0.5):
            q=gidx(p+v*tau)
            if (not s.ch.inrack[q]) and zs[q]>=s.cfg['theta_rel']: return tau
        return 1e9
    def _perror(s,i,k):
        e=s.cfg['pos_err']
        if e<=0: return np.zeros(2)
        key=(i,k//10)
        if key not in s._perr:
            a=s.rng.uniform(0,2*np.pi); s._perr[key]=e*np.array([np.cos(a),np.sin(a)])
        return s._perr[key]
    def _forecast(s,k,i):
        """Tracker liên tục: dự đoán robot i vào vùng mất sóng sau bao lâu. Trả (tau_vào, thời gian ở trong vùng, ô ngắm) hoặc None."""
        c=s.cfg; dt=s.dt; zs=s.SM['base']; rack=s.ch.inrack; lead=c['lead']
        taus=np.arange(0.0,lead+30.0+1e-9,dt); nl=int(round(c['pre_lag']/dt))
        if c['pre_pred']=='oracle':
            ks=np.minimum(k+np.round(taus/dt).astype(int),s.T-1); P=s.xy[ks,i].astype(float)
        else:
            kp=max(0,k-nl); eb=s._perror(i,k); p=s.xy[kp,i].astype(float)+eb; q=s.xy[max(0,kp-2),i].astype(float)+eb
            v=(p-q)/(2*dt); sp=float(np.hypot(*v))
            if sp<0.1: return None
            if c['hdg_err']>0:
                a=np.radians(s.rng.normal(0,c['hdg_err'])); v=np.array([v[0]*np.cos(a)-v[1]*np.sin(a),v[0]*np.sin(a)+v[1]*np.cos(a)])
            P=p[None,:]+v[None,:]*(taus+c['pre_lag'])[:,None]
        q=gidx(P); inz=(~rack[q])&(zs[q]<c['theta_loss']); out=(~rack[q])&(zs[q]>=c['theta_rel'])
        idx=np.where(inz&(taus<=lead+1e-9))[0]
        if len(idx)==0: return None
        a=idx[0]; ex=np.where(out&(np.arange(len(taus))>a))[0]; dwell=(taus[ex[0]]-taus[a]) if len(ex) else 99.0
        aim=q[min(a+int(round(1.0/dt)),len(q)-1)]
        return float(taus[a]),float(dwell),int(aim)
    def _assign_pre(s,i,k,gh,asg,beams,status,t_asg,served_since,ev,evid,t,srv,lost):
        c=s.cfg; K=c['K']
        if t<s.cool[i]: status[i]=0; s._pre[i]=False; return
        if c['mcu']!='base' and s._cur is not None:
            s._pctx=float(s.SM['base'][gh]); r=s._mcu_pick(i,gh,beams); s._pctx=None
            if r is None: return
            (j,b),a=r; s.att[i]=a
        else:
            cand=s._cands(gh); lst=cand[:1] if c['fallback']=='best' else cand[:3*NB]
            okc=[x for x in lst if x[2]>=c['theta_succ']] or lst[:1]; pick=None
            for (j,b,p) in okc:
                if (j,b) in beams and len(beams[(j,b)]['tg'])<c['share']: pick=(j,b); break
                if len({bb for (jj,bb) in beams if jj==j})<K and (j,b) not in beams: pick=(j,b); break
            if pick is None: return
            j,b=pick; s.att[i]=0.0
        d=beams.setdefault((j,b),dict(tg=set(),relay=(j if c['mode']=='wide' else srv[i]))); d['tg'].add(i)
        asg[i]=(j,b); status[i]=3; t_asg[i]=t; served_since[i]=t
        if lost[i] and evid[i]>=0:
            e=ev[evid[i]]
            if e['t_beam'] is None: e['t_beam']=t; e['node']=j; e['beam']=b; e['wait']=t-(e['t_alert'] if e['t_alert'] is not None else e['t0']); e['pre']=True
    def _err(s):
        e=s.cfg['pos_err']
        if e<=0: return np.zeros(2)
        a=s.rng.uniform(0,2*np.pi); return e*np.array([np.cos(a),np.sin(a)])
    def _cands(s,g):
        pr=s.SM['aft_all'][:,g].reshape(len(s.nodes),NB); 
        order=np.dstack(np.unravel_index(np.argsort(-pr,axis=None),pr.shape))[0]
        return [(int(s.nodes[j]),int(b),float(pr[j,b])) for j,b in order]
    def _tp_ok(s,x,g=0.0): return sinr_to_rate(x)/10.0>=s.cfg['tp_thr']+g      # ≥5 Mbps/robot (≈10 robot/cell), tức SINR ≥ ~0,65 dB
    def _review(s,t,beams,status,asg,ev,evid,lost):
        """Mỗi giây xem lại từng beam đang bật: nếu số robot bị nhiễu tụt dưới 5 Mbps > số robot được cứu qua 5 Mbps thì giảm công suất 3 dB, hết mức giảm thì nhả beam và cho robot chờ lại sau 'cool' giây."""
        c=s.cfg; cur=s._cur; n=s.n
        if cur is None: return
        Sg,Ig,sin,srv,g=cur['Sg'],cur['Ig'],cur['sinr'],cur['srv'],cur['g']; amax=max(c['att_set'])
        for (j,b),d in list(beams.items()):
            tg=[x for x in d['tg'] if status[x]==3 and not (s._pre[x] and not s._ent[x])]
            if not tg: continue
            a=float(s.att[tg].min()); P=s.BS[j,b,g]*10**(-a/10)
            isT=np.zeros(n,bool); isT[tg]=True; rel=(srv==j)&~isT; msig=isT|rel; mint=~msig
            Sw=np.where(msig,Sg-P,Sg); Iw=np.where(mint,Ig-P,Ig); sw=db(np.maximum(Sw,1e-30)/(np.maximum(Iw,1e-30)+s.N))
            rec=int((~s._tp_ok(sw)&s._tp_ok(sin)&msig).sum()); harm=int((s._tp_ok(sw)&~s._tp_ok(sin)&mint).sum())
            if c['harm_w']*harm>rec:
                s.n_review+=1
                if a+3.0<=amax: s.att[tg]=a+3.0
                else:
                    for x in tg:
                        status[x]=2 if lost[x] else 0; asg[x]=None; s.cool[x]=t+c['cool']
                        if evid[x]>=0: ev[evid[x]]['released']='nhiễu robot khác'
    def _mcu_pick(s,i,gh,beams):
        """Chính sách chọn beam của MCU có tính lợi ích ròng: ứng viên (nút, beam, giảm công suất) → số robot được cứu qua 5 Mbps trừ số robot bị nhiễu tụt dưới 5 Mbps."""
        c=s.cfg; mode=c['mcu']; cur=s._cur; n=s.n; K=c['K']; O=s.O
        Sg,Ig,sin,srv,g=cur['Sg'],cur['Ig'],cur['sinr'],cur['srv'],cur['g']
        atts=(0.0,) if mode=='netben' else tuple(c['att_set'])
        best=None; cand=s._cands(gh)[:3*NB]
        for (j,b,p) in cand:
            if (j,b) in beams:
                if len(beams[(j,b)]['tg'])>=c['share']: continue
            elif len({bb for (jj,bb) in beams if jj==j})>=K: continue
            tg=set(beams[(j,b)]['tg']) if (j,b) in beams else set()
            Sj=O[j,gh]; Ij=O.sum(0)[gh]-Sj
            for a in atts:
                f=10**(-a/10); pt=db((Sj+s.BS[j,b,gh]*f)/(Ij+s.N))
                if mode=='power':
                    if pt>=c['theta_succ']: best=(0,j,b,a); break
                    continue
                P=s.BS[j,b,g]*f; rel=(srv==j); oth=np.ones(n,bool); oth[i]=False
                for r in tg: oth[r]=False
                aft=np.where(rel,db((Sg+P)/(Ig+s.N)),db(Sg/(Ig+P+s.N)))
                sin_i=s._pctx if s._pctx is not None else sin[i]
                rec=((~s._tp_ok(sin))&s._tp_ok(aft)&oth&rel).sum()+(0 if s._tp_ok(sin_i) else int(s._tp_ok(pt)))
                gd=c['tp_guard']; harm=(s._tp_ok(sin,gd)&(~s._tp_ok(aft,gd))&oth&(~rel)).sum()
                soft=(np.clip(np.minimum(sinr_to_rate(sin)/10,c['tp_hi'])-np.minimum(sinr_to_rate(aft)/10,c['tp_hi']),0,None)*(oth&(~rel))).sum() if c['soft_w']>0 else 0.0
                U=rec-c['harm_w']*harm-c['soft_w']*soft+0.001*np.clip(pt-sin_i,0,12)-c['att_w']*a+(0.2 if pt>=(c['tgt_db'] if c['tgt_db'] is not None else c['theta_succ']) else 0.0)
                if best is None or U>best[0]: best=(U,j,b,a)
            if mode=='power' and best is not None: break
        if best is None: return None
        if mode!='power' and best[0]<=0: return None
        return (best[1],best[2]),best[3]
    def _assign(s,i,k,gh,asg,beams,status,t_asg,served_since,ev,evid,t,srv):
        c=s.cfg; K=c['K']
        if c['mcu']!='base' and s._cur is not None:
            if t<s.cool[i]: return
            r=s._mcu_pick(i,gh,beams)
            if r is None: return
            (j,b),a=r; s.att[i]=a
            d=beams.setdefault((j,b),dict(tg=set(),relay=(j if c['mode']=='wide' else srv[i]))); d['tg'].add(i)
            asg[i]=(j,b); status[i]=3; t_asg[i]=t; served_since[i]=t
            e=ev[evid[i]]
            if e['t_alert'] is None: e['t_alert']=t
            e['t_beam']=t; e['node']=j; e['beam']=b; e['wait']=t-e['t_alert']; return
        cand=s._cands(gh)
        pick=None
        if c['fallback']=='best': lst=cand[:1]
        elif c['fallback']=='node': lst=[x for x in cand if x[0]==cand[0][0]][:NB]
        else: lst=cand[:3*NB]
        okc=[x for x in lst if x[2]>=c['theta_succ']] or lst[:1]
        for (j,b,p) in okc:
            if (j,b) in beams and len(beams[(j,b)]['tg'])<c['share']: pick=(j,b); break
            if len({bb for (jj,bb) in beams if jj==j})<K and (j,b) not in beams: pick=(j,b); break
        if pick is None: return
        j,b=pick; d=beams.setdefault((j,b),dict(tg=set(),relay=(j if c['mode']=='wide' else srv[i]))); d['tg'].add(i)
        asg[i]=pick; status[i]=3; t_asg[i]=t; served_since[i]=t
        e=ev[evid[i]]; e['t_beam']=t; e['node']=j; e['beam']=b; e['wait']=t-e['t_alert']
    def _retrack(s,i,k,asg,beams,srv):
        j,b=asg[i]; stal=s.rng.uniform(0,s.cfg['T_rep']); kk=max(0,k-int(round(stal/s.dt))); g=gidx(s.xy[kk,i])
        P=s.BS[j,:,g]; nb=int(P.argmax())
        if nb!=b and P[nb]>P[b]*1.26 and len({bb for (jj,bb) in beams if jj==j and bb!=b})<s.cfg['K']:
            beams[(j,b)]['tg'].discard(i)
            if not beams[(j,b)]['tg']: del beams[(j,b)]
            d=beams.setdefault((j,nb),dict(tg=set(),relay=(j if s.cfg['mode']=='wide' else srv[i]))); d['tg'].add(i); asg[i]=(j,nb)
    def _defaults(s,defb,k,g,srv,status,beams,K):
        c=s.cfg; pol=c['policy']; base=s.SM['base']; node_of=s.SM['srv'][g]
        others=[i for i in range(s.n) if status[i]!=3 and s.st[k,i]!=4]
        for j in range(3):
            R=[i for i in others if node_of[i]==j]
            if not R: defb[j]=[-1]*K; continue
            nx,ny,_=NODES[j]; xy=s.xy[k]; d=np.array([np.hypot(xy[i,0]-nx,xy[i,1]-ny) for i in R])
            Pr=s.BS[j][:,g[R]]      # (8,m) mW
            if pol=='nearest': i=int(np.argmin(d)); order=[int(Pr[:,i].argmax())]
            elif pol=='farthest': i=int(np.argmax(d)); order=[int(Pr[:,i].argmax())]
            elif pol=='densest':
                cnt=np.bincount(Pr.argmax(0),minlength=NB); order=list(np.argsort(-cnt,kind='stable'))
            elif pol=='zone':
                b0=np.minimum(base[g[R]],10)
                u=np.array([np.maximum(np.minimum(s.SM['aft_all'][j*NB+b][g[R]],10)-b0,0).sum() for b in range(NB)]); order=list(np.argsort(-u,kind='stable'))
            else: order=[-1]
            row=[]
            for b in order:
                if b not in row: row.append(int(b))
            while len(row)<K: row.append(-1)
            if row[:K]!=defb[j]: s.def_sw+=1
            defb[j]=row[:K]

def visits(sim,res):
    """Lượt vào vùng mất sóng (theo bản đồ tĩnh, không phụ thuộc beam). Trả list dict."""
    zs=sim.SM['base']; z=zs[sim.G]<sim.cfg['theta_loss']; dt=sim.dt; sin=res['sinr']; out=[]
    for i in range(sim.n):
        k=0
        while k<sim.T:
            if z[k,i]:
                a=k
                while k<sim.T and z[k,i]: k+=1
                b=k; seg=sin[a:b,i]; sv=res['served'][a:b,i]
                rec=np.where(seg>=sim.cfg['theta_succ'])[0]
                out.append(dict(i=i,t=a*dt,dur=(b-a)*dt,out_s=float((seg<3).sum()*dt),n_served=float(sv.sum()*dt),
                                rec=(float(rec[0]*dt) if len(rec) else None),sin_mean=float(seg.mean()),
                                sin_end=float(seg[-1]),x=float(sim.xy[a,i,0]),y=float(sim.xy[a,i,1]),
                                moving_frac=float((sim.st[a:b,i]==1).mean()),
                                tp=float(np.mean(sinr_to_rate(seg)))))
            else: k+=1
    return out
