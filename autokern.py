"""Automatic kerning computed from the glyph outlines themselves.

For every pair, the horizontal gap between the right edge of the left glyph and the left
edge of the right glyph is measured row by row. The pair is kerned so that its effective
gap (a blend of the narrowest gap and the mean gap) matches the gap between two straight
stems (H H). Nothing is taken from any other font.
"""
import numpy as np
from fontTools.pens.basePen import BasePen

ROWS_FR = np.linspace(-0.3, 1.2, 116)  # sample heights, as fractions of cap height
REACH = 0.15                          # a glyph's edge counts this far (x cap height) above/below its ink
CAP_GAP = 1.2                         # gaps wider than this x the H-H gap count as this
W_MIN = 0.8                          # weight of the narrowest gap in the blend
STRENGTH = 0.9                        # how much of the measured difference is kerned away
FLOOR = 0.35                          # never closer than this x the H-H gap
MIN_KERN = 12                         # smaller corrections are dropped


class _Flatten(BasePen):
    def __init__(self, gs):
        super().__init__(gs)
        self.segs, self.cur, self.start = [], None, None

    def _moveTo(self, p):
        self.cur = self.start = p

    def _lineTo(self, p):
        self.segs.append((self.cur, p)); self.cur = p

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur
        for i in range(1, 9):
            t = i / 8; m = 1 - t
            q = (m**3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t**3 * p3[0],
                 m**3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t**3 * p3[1])
            self._lineTo(q)

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur
        for i in range(1, 9):
            t = i / 8; m = 1 - t
            q = (m * m * p0[0] + 2 * m * t * p1[0] + t * t * p2[0], m * m * p0[1] + 2 * m * t * p1[1] + t * t * p2[1])
            self._lineTo(q)

    def _closePath(self):
        if self.cur != self.start:
            self._lineTo(self.start)


def profile(gs, name, cap):
    """(left edge, right distance from advance) per row; nan where the glyph has no ink near that row."""
    pen = _Flatten(gs)
    gs[name].draw(pen)
    adv = gs[name].width
    ROWS = ROWS_FR * cap
    lo = np.full(len(ROWS), np.nan); hi = np.full(len(ROWS), np.nan)
    for (x0, y0), (x1, y1) in pen.segs:
        if y0 == y1:
            continue
        a, b = sorted((y0, y1))
        idx = np.where((ROWS >= a) & (ROWS <= b))[0]
        if not len(idx):
            continue
        xs = x0 + (ROWS[idx] - y0) * (x1 - x0) / (y1 - y0)
        lo[idx] = np.fmin(lo[idx], xs); hi[idx] = np.fmax(hi[idx], xs)
    # let the edge reach a little above/below the ink, sloping away (an envelope)
    reach = REACH * cap
    step = ROWS[1] - ROWS[0]
    L = lo.copy(); R = adv - hi
    n = int(reach / step)
    for k in range(1, n + 1):
        pen_ = k * step * 1.0
        for sgn in (1, -1):
            sl = np.roll(lo, sgn * k); sr = np.roll(adv - hi, sgn * k)
            if sgn > 0:
                sl[:k] = np.nan; sr[:k] = np.nan
            else:
                sl[-k:] = np.nan; sr[-k:] = np.nan
            L = np.fmin(L, sl + pen_); R = np.fmin(R, sr + pen_)
    return L, R


def pair_kern(Ra, Lb, g0):
    g = Ra + Lb
    g = g[~np.isnan(g)]
    if not len(g):
        return 0
    eff = W_MIN * g.min() + (1 - W_MIN) * np.minimum(g, CAP_GAP * g0).mean()
    k = min(0.0, STRENGTH * (g0 - eff))   # kerning only tightens; the sidebearings already set the rhythm
    k = max(k, FLOOR * g0 - g.min())       # ...but never into a collision
    return k


def compute(gs, names, cap, ref=("H", "H")):
    prof = {n: profile(gs, n, cap) for n in names}
    La, Ra = profile(gs, ref[0], cap); Lb, Rb = profile(gs, ref[1], cap)
    g0 = np.nanmin(Ra + Lb)
    low_punct = {"period", "comma", "quotesinglbase", "quotedblbase", "ellipsis"}
    out = {}
    for a in names:
        for b in names:
            k = pair_kern(prof[a][1], prof[b][0], g0)
            if a in low_punct and b.endswith("tonos") and k < -240:
                k = -240
            if abs(k) >= MIN_KERN:
                out[(a, b)] = int(round(k / 2) * 2)
    return out, g0


def apply_pairs(font, pairs, extra_fea=""):
    """Install a precomputed kerning dict {(a, b): val} (plus optional mark/mkmk/GDEF feature code)
    into the font's GPOS (and GDEF) table."""
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    for tag in ("GPOS",) + (("GDEF",) if extra_fea else ()):
        if tag in font:
            del font[tag]
    lines = [f"  pos {a} {b} {v};" for (a, b), v in sorted(pairs.items())]
    fea = (
        "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
        "languagesystem grek dflt;\nlanguagesystem cyrl dflt;\n"
        "feature kern {\n" + "\n".join(lines) + "\n} kern;\n" + extra_fea
    )
    addOpenTypeFeaturesFromString(font, fea, tables=["GPOS", "GDEF"] if extra_fea else ["GPOS"])
    return len(pairs)


def apply(font, names, cap):
    """Replace the font's kerning with pairs computed from its own outlines."""
    pairs, g0 = compute(font.getGlyphSet(), names, cap)
    return apply_pairs(font, pairs)
