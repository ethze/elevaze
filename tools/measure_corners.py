# Measure corner geometry from renders only (no outline data): for every corner of the outer
# shape and of each counter, the curve's extent along x (rx) and y (ry) and its squareness kappa
# (the cubic handle ratio that puts the curve's 45-degree point where the render has it;
# circle = 0.552, bigger = squarer). Units: cap height = 1000.
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont

CAP = 1500  # render scale: cap height in pixels


def render(path, ch):
    f = ImageFont.truetype(path, 1000)
    b = f.getbbox("H")
    F = ImageFont.truetype(path, int(1000 * CAP / (b[3] - b[1])))
    bH = F.getbbox("H")
    im = Image.new("L", (5200, 2700), 0)
    ImageDraw.Draw(im).text((200, 500 - bH[1]), ch, font=F, fill=255)
    a = np.array(im) > 127
    ys, xs = np.where(a)
    return np.pad(a[ys.min():ys.max() + 1, xs.min():xs.max() + 1], 4)


def corners_of(mask):
    """mask: True inside the shape. Returns dict corner -> (rx, ry, kappa) in cap/1000 units."""
    ys, xs = np.where(mask)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    out = {}
    for name, (cx, cy, sx, sy) in {"TL": (x0, y0, 1, 1), "TR": (x1, y0, -1, 1),
                                   "BL": (x0, y1, 1, -1), "BR": (x1, y1, -1, -1)}.items():
        rx = ry = None
        for i in range(0, x1 - x0):
            col = mask[:, cx + sx * i]
            c = np.where(col)[0]
            if not len(c):
                continue
            e = c.min() if sy > 0 else c.max()
            if abs(e - cy) <= 1:
                rx = i
                break
        for j in range(0, y1 - y0):
            row = mask[cy + sy * j]
            r = np.where(row)[0]
            if not len(r):
                continue
            e = r.min() if sx > 0 else r.max()
            if abs(e - cx) <= 1:
                ry = j
                break
        k = None
        if rx and ry and rx > 6 and ry > 6:
            for t in np.linspace(0, 0.6, 600):
                px, py = int(round(cx + sx * t * rx)), int(round(cy + sy * t * ry))
                if mask[py, px]:
                    k = (4 - 8 * t) / 3
                    break
        s = 1000 / CAP
        out[name] = (round((rx or 0) * s), round((ry or 0) * s), None if k is None else round(k, 3))
    return out, (x0, y0, x1, y1)


def holes(mask):
    """Counters: label the background at 1/6 resolution (PIL floodfill is slow), then map back."""
    k = 6
    H, W = mask.shape
    small = Image.fromarray((~mask).astype(np.uint8) * 255).resize((W // k, H // k), Image.BOX)
    sm = np.array(small) > 200            # clearly background
    bg = Image.fromarray(sm.astype(np.uint8) * 255).copy()
    ImageDraw.floodfill(bg, (0, 0), 128)
    res, val = [], 10
    while val < 120:
        arr = np.array(bg)
        ys, xs = np.where(arr == 255)
        if not len(ys):
            break
        ImageDraw.floodfill(bg, (int(xs[0]), int(ys[0])), val)
        comp = np.array(bg) == val
        if comp.sum() > 40:
            # grow by one small pixel, scale up, keep only real background pixels
            g = comp.copy()
            g[1:] |= comp[:-1]; g[:-1] |= comp[1:]; g[:, 1:] |= comp[:, :-1]; g[:, :-1] |= comp[:, 1:]
            big = np.kron(g, np.ones((k, k), bool))
            full = np.zeros_like(mask)
            full[:big.shape[0], :big.shape[1]] = big
            res.append(full & ~mask)
        val += 1
    return sorted(res, key=lambda m: np.where(m)[0].min())


if __name__ == "__main__":
    path = sys.argv[1]
    for ch in sys.argv[2]:
        m = render(path, ch)
        oc, ob = corners_of(m)
        line = f"{ch} outer " + " ".join(f"{k}:{v[0]}x{v[1]} k{v[2]}" for k, v in oc.items())
        for i, h in enumerate(holes(m)):
            hc, hb = corners_of(h)
            line += f" | hole{i} " + " ".join(f"{k}:{v[0]}x{v[1]} k{v[2]}" for k, v in hc.items())
        print(line)
