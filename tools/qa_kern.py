# Kerning audit: for every pair of encoded glyphs, measure the optical gap AFTER kerning (same profile
# model as autokern.py) relative to that weight's own H-H gap, and list pairs that end up too tight
# (near-collision) or too loose. Usage: qa_kern.py [font.ttf ...]   (default: Thin Regular Bold Black)
import os, sys
import numpy as np
import unicodedata as ud
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import autokern as AK
from fontTools.ttLib import TTFont

TIGHT_MIN = 0.30   # narrowest gap below this x H-H gap: too tight
TIGHT_EFF = 0.55   # effective gap below this x H-H gap: too tight
LOOSE_EFF = 1.60   # effective gap above this x H-H gap: too loose (only pairs kerning can fix: both sides open)


def kern_pairs(f):
    out = {}
    if "GPOS" not in f:
        return out
    for lk in f["GPOS"].table.LookupList.Lookup:
        for st in lk.SubTable:
            if getattr(st, "ExtSubTable", None) is not None:
                st = st.ExtSubTable
            if lk.LookupType not in (2, 9) or not hasattr(st, "Format"):
                continue
            cov = st.Coverage.glyphs
            if st.Format == 1:
                for a, ps in zip(cov, st.PairSet):
                    for pv in ps.PairValueRecord:
                        v = pv.Value1.XAdvance if pv.Value1 and hasattr(pv.Value1, "XAdvance") else 0
                        out[(a, pv.SecondGlyph)] = v or 0
            elif st.Format == 2:
                c1 = st.ClassDef1.classDefs; c2 = st.ClassDef2.classDefs
                cl1 = {}
                for g in cov:
                    cl1.setdefault(c1.get(g, 0), []).append(g)
                cl2 = {}
                for g, c in c2.items():
                    cl2.setdefault(c, []).append(g)
                for i, rec in enumerate(st.Class1Record):
                    for j, r2 in enumerate(rec.Class2Record):
                        v = r2.Value1.XAdvance if r2.Value1 and hasattr(r2.Value1, "XAdvance") else 0
                        if v:
                            for a in cl1.get(i, []):
                                for b in cl2.get(j, []):
                                    out.setdefault((a, b), v)
    return out


def audit(path, show=12):
    f = TTFont(path)
    gs = f.getGlyphSet()
    cmap = f.getBestCmap()
    cap = f["OS/2"].sCapHeight
    PUNCT = set(".,:;!?¡¿-–—'\"‘’“”‚„()[]{}/\\&*«»‹›%#@")
    def text_char(c):
        k = ud.category(chr(c))
        return k in ("Lu", "Ll", "Lt", "Lo", "Nd") or chr(c) in PUNCT
    names = sorted({g for c, g in cmap.items() if text_char(c) and gs[g].width > 0})
    names = [n for n in names if f["glyf"][n].numberOfContours != 0]
    P = {n: AK.profile(gs, n, cap) for n in names}
    L = np.array([P[n][0] for n in names]); R = np.array([P[n][1] for n in names])
    g0 = np.nanmin(P["H"][1] + P["H"][0])
    kp = kern_pairs(f)
    idx = {n: i for i, n in enumerate(names)}
    K = np.zeros((len(names), len(names)))
    for (a, b), v in kp.items():
        if a in idx and b in idx:
            K[idx[a], idx[b]] = v
    G = R[:, None, :] + L[None, :, :] + K[:, :, None]               # gap per row after kerning
    valid = ~np.isnan(G)
    ink = lambda P_: ~np.isnan(P_)
    both = (~np.isnan(R))[:, None, :] & (~np.isnan(L))[None, :, :]
    has = both.sum(2) >= 0.3 * len(AK.ROWS_FR) * (1.0 / 1.5)   # the two glyphs face each other over >= 30% of cap height
    gmin = np.where(has, np.nanmin(np.where(valid, G, np.inf), 2), np.nan)
    capped = np.where(valid, np.minimum(G, AK.CAP_GAP * g0), np.nan)
    with np.errstate(invalid="ignore"), __import__('warnings').catch_warnings():
        __import__('warnings').simplefilter('ignore')
        mean = np.nanmean(capped, 2)
    eff = AK.W_MIN * gmin + (1 - AK.W_MIN) * mean
    tight = has & ((gmin < TIGHT_MIN * g0) | (eff < TIGHT_EFF * g0))
    loose = has & (eff > LOOSE_EFF * g0)
    ch = {g: chr(c) for c, g in cmap.items()}
    lab = lambda i, j: f"{ch.get(names[i], names[i])}{ch.get(names[j], names[j])}"
    ti = np.argwhere(tight); lo = np.argwhere(loose)
    ti = sorted(ti, key=lambda t: gmin[t[0], t[1]]); lo = sorted(lo, key=lambda t: -eff[t[0], t[1]])
    print(f"{os.path.basename(path)}: {len(names)} glyphs, {int(has.sum())} pairs, H-H gap {g0:.0f}, "
          f"kern pairs {len(kp)} | too tight {len(ti)} | too loose {len(lo)}")
    if ti:
        print("  tight:", " ".join(f"{lab(i, j)}({gmin[i, j] / g0:.2f}/{eff[i, j] / g0:.2f}|k{int(K[i, j])})" for i, j in ti[:show]))
    if lo:
        print("  loose:", " ".join(f"{lab(i, j)}({eff[i, j] / g0:.2f}|k{int(K[i, j])})" for i, j in lo[:show]))
    return len(ti), len(lo)


if __name__ == "__main__":
    paths = sys.argv[1:] or [os.path.join(HERE, "dist/ttf", f"Elevaze-{w}.ttf") for w in ("Thin", "Regular", "Bold", "Black")]
    for p in paths:
        audit(p)
