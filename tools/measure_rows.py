# Per-glyph measurements from renders (cap height = 1000, x from the glyph's left ink edge):
# advance, bbox, horizontal ink runs at several heights and vertical ink runs at several x.
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
path, chars = sys.argv[1], sys.argv[2]
CAP = 1000
f = ImageFont.truetype(path, 1000); b = f.getbbox("H"); size = int(1000 * CAP / (b[3] - b[1]))
F = ImageFont.truetype(path, size); bH = F.getbbox("H")
tt = TTFont(path); cm = tt.getBestCmap(); upm = tt["head"].unitsPerEm; capu = None
def runs(v):
    idx = np.where(v)[0]
    if not len(idx): return []
    out, st, pv = [], idx[0], idx[0]
    for i in idx[1:]:
        if i != pv + 1: out.append((st, pv + 1)); st = i
        pv = i
    out.append((st, pv + 1)); return out
for ch in chars:
    im = Image.new("L", (3000, 2000), 0)
    base = 1300
    ImageDraw.Draw(im).text((300, base - bH[3]), ch, font=F, fill=255)
    a = np.array(im) > 127
    ys, xs = np.where(a); x0 = xs.min()
    adv = F.getlength(ch)
    left = 300 + (F.getbbox(ch)[0])  # pen origin + lsb
    lsb = x0 - 300
    Y = lambda yy: base - yy
    line = f"{ch} adv{round(adv)} lsb{lsb} w{xs.max()-x0+1} y{base-ys.max()-1}..{base-ys.min()}"
    hr = []
    for fy in (0.03, 0.15, 0.3, 0.45, 0.5, 0.55, 0.7, 0.85, 0.97):
        r = runs(a[int(base - fy * CAP)]); hr.append(f"h{int(fy*100)}:" + ",".join(f"{s-x0}-{e-x0}" for s, e in r))
    vr = []
    W = xs.max() - x0 + 1
    for fx in (0.05, 0.2, 0.35, 0.5, 0.65, 0.8, 0.95):
        c = runs(a[:, int(x0 + fx * W)]); vr.append(f"v{int(fx*100)}:" + ",".join(f"{base-e}-{base-s}" for s, e in c))
    print(line); print("   " + " ".join(hr)); print("   " + " ".join(vr))
