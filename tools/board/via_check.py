"""Kiểm tra via nhỏ (<0,3 mm) khi đẩy lên 0,30 mm: khe giữa hai lỗ và khoảng từ thành lỗ tới đồng khác.
Chạy: /tmp/gvenv/bin/python tools/board/via_check.py <thư mục Gerber đã giải nén>  (cần gerbonara, shapely, numpy)
"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from gerber_cu import *
import collections, numpy as np, json
from gerbonara.graphic_objects import Flash
from shapely.strtree import STRtree
st=LayerStack.open(sys.argv[1])
holes=[]
for dl in st.drill_layers:
    for o in dl.objects:
        if isinstance(o,Flash): holes.append((o.x*25.4,o.y*25.4,o.aperture.diameter*25.4,o.aperture.plated))
H=np.array([(h[0],h[1],h[2]) for h in holes])
small=np.where(H[:,2]<0.3-1e-6)[0]
NEW=0.30
# hole-to-hole
def h2h(newd):
    d=H[:,2].copy(); d[small]=newd
    X=H[:,0:2]; res=[]
    for i in range(len(H)):
        dist=np.hypot(X[:,0]-X[i,0],X[:,1]-X[i,1]); dist[i]=1e9
        e=dist-(d+d[i])/2
        j=int(np.argmin(e)); res.append((e[j],i,j))
    return res
for lab,nd in (('before',None),('after',NEW)):
    d=H[:,2].copy()
    if nd: d[small]=nd
    X=H[:,0:2]; worst=[]
    for i in range(len(H)):
        dist=np.hypot(X[:,0]-X[i,0],X[:,1]-X[i,1]); dist[i]=1e9
        e=dist-(d+d[i])/2; j=int(np.argmin(e))
        if j>i: worst.append((e[j],i,j))
    worst.sort()
    print('hole-to-hole',lab,'min edge gap',round(worst[0][0],3),'; <0.2:',sum(1 for w in worst if w[0]<0.2),'; <0.15:',sum(1 for w in worst if w[0]<0.15))
    if nd:
        for w in worst[:6]:
            i,j=w[1],w[2]; print('   ',round(w[0],3),holes[i][:3],holes[j][:3])
G={}
for n,k in [('top',('top','copper')),('bot',('bottom','copper')),('i1',('inner_1','copper')),('i2',('inner_2','copper'))]:
    G[n]=layer_geom(st.graphic_layers[k])
def parts(g): return list(g.geoms) if g.geom_type=='MultiPolygon' else [g]
out=collections.defaultdict(list)
for n in G:
    P=parts(G[n]); tree=STRtree(P)
    for i in small:
        x,y,d=H[i]; pt=Point(x,y)
        cand=tree.query(pt.buffer(1.0))
        inside=[k for k in cand if P[k].contains(pt)]
        if n in('top','bot'):
            # pad: nearest component containing center
            others=[P[k] for k in cand if k not in inside]
            dist=min((o.distance(pt) for o in others), default=9)
            out[n].append((i,d,'conn' if inside else 'nopad',dist))
        else:
            if inside:
                out[n].append((i,d,'conn',None))
            else:
                others=[P[k] for k in cand]
                dist=min((o.distance(pt) for o in others), default=9)
                out[n].append((i,d,'anti',dist))
json.dump({k:[(int(a),b,c,d) for a,b,c,d in v] for k,v in out.items()},open(os.devnull,'w'))
# report hole wall to other-net copper before/after on each layer
for n in out:
    rows=out[n]
    for lab,nd in (('before',None),('after',NEW)):
        vals=[]
        for i,d,t,dist in rows:
            if dist is None: continue
            r=(nd or d)/2
            vals.append(dist-r)
        vals=np.array(vals)
        print(n,lab,'n',len(vals),'min hole-wall→other copper',round(vals.min(),3),'<0.2:',int((vals<0.2).sum()),'<0.15:',int((vals<0.15).sum()),'<0.1:',int((vals<0.1).sum()))
