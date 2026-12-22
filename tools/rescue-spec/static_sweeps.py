"""Quét tĩnh (vị trí robot biết chính xác): tổn hao chuỗi, tập beam con, cắt góc, mô hình gain phẳng. In bảng + ghi static_basis.json."""
import json
from lib import *
R=json.load(open(REPO+'/data/antenna/real/mang-20261221-a9-c1-2x8-7beam/result.json'))
cuts=[(np.array(c['theta_deg']),np.array(c['gain_db'])) for c in R['curves']['beams_scan']]
O=np.load(WORK+'/O.npy'); Bi=np.load(WORK+'/Bi.npy'); Bm=beams_meas(cuts)
rd=lambda r:{k:round(float(v),1) for k,v in r.items() if k in('ge3','ge6','ge10','p5_all')}
out={'mo_hinh_goc_AF_ly_tuong_taper_B':{}, 'tap_beam_con_loss6':{}, 'pattern_A9C1_tong_hao_chuoi':{}, 'cat_goc_pattern_A9C1':{}, 'gain_phang_hieu_dung':{}}
for L in (0,2,4,5,6,7,8,9,10,12,14):
    b,a,n,k=after_static(O,Bi,L); out['mo_hinh_goc_AF_ly_tuong_taper_B'][str(L)]=rd(kpis(b,a))
for name,m in [('7 beam',[0,1,2,3,4,5,6]),('5 beam (bỏ ±49°)',[1,2,3,4,5]),('3 beam (0,±15°)',[2,3,4]),('1 beam (0°)',[3])]:
    mk=np.zeros(7,bool); mk[m]=True; b,a,n,k=after_static(O,Bi,6,mk); out['tap_beam_con_loss6'][name]=rd(kpis(b,a))
for L in (0,2,3,4,5,6,7,8,9,10):
    b,a,n,k=after_static(O,Bm,L); out['pattern_A9C1_tong_hao_chuoi'][str(L)]=rd(kpis(b,a))
for lim in (20,30,40,50,58):
    B=beams_meas_pen(cuts,lambda a,lim=lim:np.where(np.abs(a)>lim,-40.0,0.0)); b,a,n,k=after_static(O,B*10**(-5.5/10),0.0); out['cat_goc_pattern_A9C1'][f'|θ|>{lim}']=rd(kpis(b,a))
def flat(Gs,lim):
    res=[]
    for j in range(3):
        def gf(d):
            ph,th,yl,zl=C.local(d,FR); ang=np.degrees(np.arcsin(np.clip(-yl,-1,1)))
            return np.where(np.abs(ang)<=lim,Gs,-40.0)+elev(d)
        res.append(pmap(P[('node',j)],gf,0.0,12.0)[None])
    return np.stack(res)
for Gs in (4,5,6,7,8,9,10,11,12):
    b,a,n,k=after_static(O,flat(Gs,40),0.0); out['gain_phang_hieu_dung'][f'{Gs} dBi trong ±40°']=rd(kpis(b,a))
# đường bao của mô hình gốc trong ±θ (trước hao 6 dB) và của A9+C1
ph=np.radians(np.arange(-58,58.5,0.5)); yl=np.sin(ph); m=np.arange(8); G=[]
for s in S7:
    psi=-C.K*C.DH*m*s; AF=np.abs((W_B*np.exp(1j*(C.K*C.DH*np.outer(yl,m)+psi))).sum(1))**2/np.sum(W_B**2)
    G.append(6-np.minimum(12*(np.degrees(ph)/70)**2,25)+10*np.log10(AF+1e-9)+3.0103)
G=np.array(G); a=np.degrees(ph)
th=cuts[0][0]; GA=np.array([c[1] for c in cuts]); IL=np.array([b['loss_il_db'] for b in R['beams']])
out['duong_bao_nho_nhat_dBi']={f'±{l}°':{'mo_hinh_goc_truoc_hao6':round(float(G[:,np.abs(a)<=l].max(0).min()),2),'mo_hinh_goc_hieu_dung':round(float(G[:,np.abs(a)<=l].max(0).min()-6),2),
    'A9C1_truoc_IL':round(float(GA[:,np.abs(th)<=l].max(0).min()),2),'A9C1_sau_IL_Butler_SMA':round(float((GA-IL[:,None])[:,np.abs(th)<=l].max(0).min()),2)} for l in (20,30,40,49,58)}
# sử dụng beam và độ lệch góc của ô mất sóng
b,a_,n,k=after_static(O,Bi,6); lost=AISLE&(b<3); nx=np.array([11.35,29.35,47.35]); off=np.abs(np.degrees(np.arctan2(xs-nx[n],ys-0.3)))
out['su_dung_beam_o_mat_song']={'ti_le_theo_beam_idx0_6':[round(float(x),3) for x in np.bincount(k[lost],minlength=7)/lost.sum()],'lech_goc_toi_nut_p50_p90_p99_max':[round(float(x),1) for x in np.percentile(off[lost],[50,90,99,100])]}
json.dump(out,open(WORK+'/static_basis.json','w'),ensure_ascii=False,indent=1)
print(json.dumps(out,ensure_ascii=False,indent=1)[:6000])
