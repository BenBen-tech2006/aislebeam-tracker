"""Dựng hình đồng (shapely) từ Gerber đọc bằng gerbonara: dùng cho via_check.py. Chỉ để kiểm tra nhanh, không thay DRC."""
import warnings; warnings.simplefilter('ignore')
import gerbonara, math
from gerbonara import LayerStack
from gerbonara import graphic_primitives as gp
from shapely.geometry import Point, LineString, Polygon, box
from shapely import affinity
from shapely.ops import unary_union
MM=gerbonara.utils.MM
def prim_geom(p):
    n=type(p).__name__
    if n=='Circle': return Point(p.x,p.y).buffer(p.r,resolution=16)
    if n=='Line': return LineString([(p.x1,p.y1),(p.x2,p.y2)]).buffer(p.width/2,resolution=16, cap_style=1)
    if n=='Rectangle':
        g=box(p.x-p.w/2,p.y-p.h/2,p.x+p.w/2,p.y+p.h/2)
        if getattr(p,'rotation',0): g=affinity.rotate(g,p.rotation,origin=(p.x,p.y),use_radians=True)
        return g
    if n=='ArcPoly':
        pts=list(p.outline)
        # arcs
        if getattr(p,'arc_centers',None) and any(a for a in p.arc_centers):
            out=[]
            for i,pt in enumerate(pts):
                out.append(pt)
                ac=p.arc_centers[i] if i < len(p.arc_centers) else None
                if ac:
                    (clockwise,(cx,cy))=ac
                    nxt=pts[(i+1)%len(pts)]
                    a0=math.atan2(pt[1]-cy,pt[0]-cx); a1=math.atan2(nxt[1]-cy,nxt[0]-cx)
                    r=math.hypot(pt[0]-cx,pt[1]-cy)
                    if clockwise:
                        while a1>=a0: a1-=2*math.pi
                    else:
                        while a1<=a0: a1+=2*math.pi
                    k=max(4,int(abs(a1-a0)/(math.pi/16)))
                    for j in range(1,k):
                        a=a0+(a1-a0)*j/k; out.append((cx+r*math.cos(a),cy+r*math.sin(a)))
            pts=out
        g=Polygon(pts)
        return g if g.is_valid else g.buffer(0)
    raise ValueError(n)
def layer_geom(layer):
    cur=None; geoms=[]
    # sequential polarity
    res=None
    items=[]
    for o in layer.objects:
        for p in o.to_primitives(unit=MM):
            items.append((p.polarity_dark,prim_geom(p)))
    # group consecutive same polarity
    res=Polygon()
    i=0
    while i<len(items):
        j=i; pol=items[i][0]
        while j<len(items) and items[j][0]==pol: j+=1
        u=unary_union([g for _,g in items[i:j]])
        res=res.union(u) if pol else res.difference(u)
        i=j
    return res
