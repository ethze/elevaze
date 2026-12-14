"""Measure stems, proportions and spacing of a font in cap-height units (capH = 1000)."""
import sys
import numpy as np
from PIL import Image, ImageDraw
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.basePen import BasePen

class Poly(BasePen):
    def __init__(s, gs, tf):
        super().__init__(gs); s.polys=[]; s.cur=[]; s.tf=tf
    def _moveTo(s,p): s.cur=[s.tf(p)]
    def _lineTo(s,p): s.cur.append(s.tf(p))
    def _curveToOne(s,a,b,c):
        p0=s._getCurrentPoint()
        for t in np.linspace(0,1,12)[1:]:
            x=(1-t)**3*p0[0]+3*(1-t)**2*t*a[0]+3*(1-t)*t*t*b[0]+t**3*c[0]
            y=(1-t)**3*p0[1]+3*(1-t)**2*t*a[1]+3*(1-t)*t*t*b[1]+t**3*c[1]
            s.cur.append(s.tf((x,y)))
    def _closePath(s): s.polys.append(s.cur); s.cur=[]

def load(path):
    f=TTFont(path); gs=f.getGlyphSet(); cm=f.getBestCmap()
    capH=getattr(f['OS/2'],'sCapHeight',0) or None
    if not capH:
        bp=BoundsPen(gs); gs[cm[ord('H')]].draw(bp); capH=bp.bounds[3]
    return f,gs,cm,capH

def raster(gs,name,capH,S=1000):
    k=S/capH
    bp=BoundsPen(gs); gs[name].draw(bp)
    if not bp.bounds: return None,None
    x0,y0,x1,y1=bp.bounds
    W=int((x1-x0)*k)+4; H=int(S*1.6)
    tf=lambda p:((p[0]-x0)*k+2, H-(p[1]*k+S*0.3))
    pp=Poly(gs,tf); gs[name].draw(pp)
    im=Image.new('1',(W,H),0); d=ImageDraw.Draw(im)
    # even-odd fill via XOR of each contour
    acc=np.zeros((H,W),bool)
    for poly in pp.polys:
        m=Image.new('1',(W,H),0); ImageDraw.Draw(m).polygon(poly,fill=1); acc^=np.array(m)
    return acc,(x0,k,S,H)

def runs(line):
    out=[];start=None
    for i,v in enumerate(line):
        if v and start is None: start=i
        if not v and start is not None: out.append(i-start); start=None
    if start is not None: out.append(len(line)-start)
    return out

def measure(path):
    f,gs,cm,capH=load(path); k=1000/capH; hm=f['hmtx']
    r={}
    a,(x0,kk,S,H)=raster(gs,cm[ord('I')],capH); row=a[int(H-(S*0.3+S*0.5))]; r['stem_I']=runs(row)[0]
    a,_=raster(gs,cm[ord('H')],capH); col=a[:,a.shape[1]//2]; r['bar_H']=runs(col)[0]
    a,_=raster(gs,cm[ord('E')],capH); col=a[:,int(a.shape[1]*0.75)]; r['arms_E']=runs(col)
    a,_=raster(gs,cm[ord('O')],capH); row=a[int(H-(S*0.3+S*0.5))]; r['O_sides']=runs(row); col=a[:,a.shape[1]//2]; r['O_topbot']=runs(col)
    print(path.split('/')[-1], {k_:v for k_,v in r.items()})
    widths={}
    for ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789':
        g=cm[ord(ch)]; adv=hm[g][0]; bp=BoundsPen(gs); gs[g].draw(bp); b=bp.bounds
        widths[ch]=(round(adv*k), round(b[0]*k), round((b[2]-b[0])*k), round((adv-b[2])*k))
    return r,widths

res={}
for p in sys.argv[1:]: res[p]=measure(p)
ps=list(res)
print('\nchar | ' + ' | '.join(f'{p.split("/")[-1][:18]:>22}' for p in ps) + '   (adv lsb w rsb, capH=1000)')
for ch in res[ps[0]][1]:
    print(f'  {ch}  | ' + ' | '.join(f'{str(res[p][1][ch]):>22}' for p in ps))
import statistics as st
for p in ps:
    w=res[p][1]; print(p.split('/')[-1], 'mean adv',round(st.mean(v[0] for v in w.values())),'mean bbox w',round(st.mean(v[2] for v in w.values())),'mean sb',round(st.mean((v[1]+v[3])/2 for v in w.values())), 'H sb', w['H'][1], w['H'][3], 'O sb', w['O'][1], w['O'][3])
