import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
import construct as C
from PIL import Image, ImageDraw
from fontTools.pens.basePen import BasePen
import numpy as np
class Poly(BasePen):
    def __init__(s): super().__init__(None); s.polys=[]; s.cur=None
    def _moveTo(s,p): s.polys.append([p]); s.cur=p
    def _lineTo(s,p): s.polys[-1].append(p); s.cur=p
    def _curveToOne(s,a,b,c):
        p0=s.cur
        for i in range(1,17):
            t=i/16; m=1-t
            s.polys[-1].append((m**3*p0[0]+3*m*m*t*a[0]+3*m*t*t*b[0]+t**3*c[0], m**3*p0[1]+3*m*m*t*a[1]+3*m*t*t*b[1]+t**3*c[1]))
        s.cur=c
    def _closePath(s): pass
names = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + "zero one two three four five six seven eight nine".split()
W = [("Thin",72,64),("Regular",192,161),("Bold",490,376),("Black",600,410)]
S = 0.06; lh = 130
img = Image.new("L", (2600, lh * len(W) * 2 + 20), 255)
for wi, (st, v, h) in enumerate(W):
    x = 10; y = 10 + wi * 2 * lh
    for n in names:
        p, l, r = C.build(n, v, h)
        pen = Poly(); p.draw(pen)
        w = p.bounds[2]
        if x + w * S > 2590: x = 10; y += lh
        acc = np.zeros((lh, int(w * S) + 4), bool)
        for poly in pen.polys:
            im = Image.new("1", acc.shape[::-1], 0)
            ImageDraw.Draw(im).polygon([(2 + q[0] * S, lh - 15 - q[1] * S) for q in poly], fill=1)
            acc ^= np.array(im)
        tile = Image.fromarray(np.where(acc, 0, 255).astype(np.uint8))
        img.paste(tile, (int(x), int(y)), Image.fromarray((acc * 255).astype(np.uint8)))
        x += w * S + 18
img.save(sys.argv[1])
