"""Rule-based construction of the capitals and figures.

Every glyph is  silhouette - counters - aperture cuts,  built from a few primitives that all
share the same corner rule, so radii are identical everywhere and every weight comes from the
same formulas (no outline offsetting, no patching):

  rounded box   rrect()  each corner is ONE cubic from tangent point to tangent point
                         (rx, ry, squareness kappa); its ends are the curve's extrema
  bar / stem    box()
  diagonal      band()   a stroke between two straight edges; its thickness measured
                         perpendicular to the stroke equals the stem V

Proportions (positions, widths) were measured on target renders, in
units of cap height = 1000; nothing is taken from its outline data. Design units here are
cap height = 1000; build() scales to font units.
"""
import math
import pathops

CAP_UNITS = 1536

# ---- the rules -----------------------------------------------------------------------
# Every corner is an ellipse quadrant drawn as ONE cubic (rx, ry, squareness). Three families:
RO = (360, 360)      # round letters  O C G Q D U: symmetric outer squircle
RB = (300, 250)      # bowls on a stem  B P R: outer corner (ry = half a bowl of B)
RF = (310, 255)      # figures 0 2 3 5 6 8 9, plus S and J: compact outer corner
K_OUT = 0.66         # outer corner squareness (cubic handle ratio; circle = 0.552)
K_IN = 0.54          # minimum inner corner squareness (Thin starts near K_OUT and relaxes toward K_IN)
RI_K = 0.84          # inner scale factor f = max(1 - RI_K * mean_stroke / RO[0], RI_SCALE_MIN)
RI_SCALE_MIN = 0.25  # inner corners never collapse below 25% of their outer corner (even at Black)
RI_MIN = 40          # hard floor for any counter corner
SMALL = 0.83         # retained for preview metadata (RB_x / RO_x)
MIDBAR = 0.9         # middle bars of E F H A = MIDBAR x H
BOWLBAR = 0.9        # top/bottom bars of figures = BOWLBAR x H
HB = 245             # horizontal stem of the Bold master; middle bars below are measured at it:
#                      B 194, S 224, 2 219, 3 200, 5 198, 6 215, 8 204, 9 238 (each keeps its centre)


class P:
    """Per-weight parameters (design units)."""

    def __init__(self, V, H):
        self.V, self.H = V, H
        S = (V + H) / 2
        self.ro, self.rb, self.rf = RO, RB, RF
        self.in_scale = max(1.0 - RI_K * S / RO[0], RI_SCALE_MIN)
        self.ri = self.inner(RO)
        self.ri_b = self.inner(RB)
        self.ri_f = self.inner(RF)
        self.ri_s = self.ri_b   # alias for preview Ukur rules table
        self.ki = K_IN + (K_OUT - K_IN) * self.in_scale
        self.hm = H * MIDBAR
        self.hb = H * BOWLBAR
        self.hk = H / HB        # scales bar thicknesses measured at the Bold master

    def local_scale(self, r, sv=None, sh=None):
        """Scale factor for an inner corner given outer corner r and local stroke (sv, sh)."""
        if sv is None and sh is None:
            return self.in_scale
        rx, ry = (r, r) if not isinstance(r, tuple) else r
        rmean = max((rx + ry) / 2, 1.0)
        S = ((self.V if sv is None else sv) + (self.H if sh is None else sh)) / 2
        return max(1.0 - RI_K * S / rmean, 0.30)

    def inner(self, r, sv=None, sh=None):
        """Optically balanced counter corner for outer corner r and local stroke (sv, sh)."""
        rx, ry = (r, r) if not isinstance(r, tuple) else r
        sc = self.local_scale(r, sv, sh)
        floor = min(RI_MIN, 0.30 * min(rx, ry)) if (sv is not None or sh is not None) else RI_MIN
        return (max(rx * sc, floor), max(ry * sc, floor))

    def ki_for(self, r, sv=None, sh=None):
        """Optically balanced inner squareness matching local_scale(r, sv, sh)."""
        return K_IN + (K_OUT - K_IN) * self.local_scale(r, sv, sh)

    def ctr(self, x0, y0, x1, y1, r, k=None, **kw):
        """Counter: rounded box with optically balanced inner squareness."""
        return rrect(x0, y0, x1, y1, r, k=self.ki if k is None else k, **kw)

    def as_dict(self):
        return {k: v for k, v in vars(self).items()}


# ---- primitives ------------------------------------------------------------------------

def _corner(pen, p_from, corner, p_to, k):
    """One cubic from p_from to p_to bending around `corner` (both tangents point at it)."""
    (x0, y0), (cx, cy), (x1, y1) = p_from, corner, p_to
    pen.curveTo((x0 + k * (cx - x0), y0 + k * (cy - y0)), (x1 + k * (cx - x1), y1 + k * (cy - y1)), (x1, y1))


def q(v):
    """Snap a design-unit value to the font-unit grid, so equal radii stay equal after rounding."""
    return round(v * CAP_UNITS / T) * T / CAP_UNITS


def rrect(x0, y0, x1, y1, r=0, k=K_OUT, tl=None, tr=None, br=None, bl=None):
    """Rounded box. r / tl / tr / br / bl: a radius or (rx, ry); clamped to half the box.
    Box edges and radii sit on the font-unit grid."""
    x0, y0, x1, y1 = q(x0), q(y0), q(x1), q(y1)
    w, h = x1 - x0, y1 - y0
    def rad(v):
        v = r if v is None else v
        rx, ry = (v, v) if not isinstance(v, tuple) else v
        half = lambda v, lim: q(v) if q(v) <= lim else math.floor(lim * CAP_UNITS / T) * T / CAP_UNITS
        return half(rx, w / 2), half(ry, h / 2)
    TL, TR, BR, BL = rad(tl), rad(tr), rad(br), rad(bl)
    p = pathops.Path(); pen = p.getPen()
    pen.moveTo((x0, y0 + BL[1]))
    pen.lineTo((x0, y1 - TL[1]))
    if TL[0] > 0: _corner(pen, (x0, y1 - TL[1]), (x0, y1), (x0 + TL[0], y1), k)
    pen.lineTo((x1 - TR[0], y1))
    if TR[0] > 0: _corner(pen, (x1 - TR[0], y1), (x1, y1), (x1, y1 - TR[1]), k)
    pen.lineTo((x1, y0 + BR[1]))
    if BR[0] > 0: _corner(pen, (x1, y0 + BR[1]), (x1, y0), (x1 - BR[0], y0), k)
    pen.lineTo((x0 + BL[0], y0))
    if BL[0] > 0: _corner(pen, (x0 + BL[0], y0), (x0, y0), (x0, y0 + BL[1]), k)
    pen.closePath()
    return p


def box(x0, y0, x1, y1):
    x0, y0, x1, y1 = q(x0), q(y0), q(x1), q(y1)
    return poly([(x0, y0), (x0, y1), (x1, y1), (x1, y0)])


def poly(pts):
    p = pathops.Path(); pen = p.getPen()
    pen.moveTo(pts[0])
    for q in pts[1:]:
        pen.lineTo(q)
    pen.closePath()
    return p


def band(a, b, V, y0=-200, y1=1200):
    """Diagonal stroke whose LEFT edge runs through points a and b, thickness V measured
    perpendicular to it, extended to y0..y1 (clip afterwards)."""
    (ax, ay), (bx, by) = a, b
    s = (bx - ax) / (by - ay)                      # dx per dy
    w = V * math.sqrt(1 + s * s)                   # horizontal width giving perpendicular V
    X = lambda y: ax + (y - ay) * s
    return poly([(X(y0), y0), (X(y1), y1), (X(y1) + w, y1), (X(y0) + w, y0)])


def U(*ps):
    out = pathops.Path()
    for p in ps:
        out = pathops.op(out, p, pathops.PathOp.UNION, fix_winding=True)
    return out


def D(a, *bs):
    for b in bs:
        a = pathops.op(a, b, pathops.PathOp.DIFFERENCE, fix_winding=True)
    return a


def I(a, b):
    return pathops.op(a, b, pathops.PathOp.INTERSECTION, fix_winding=True)


def ctr(x0, y0, x1, y1, r, **kw):
    """Counter: rounded box with the counter squareness."""
    return rrect(x0, y0, x1, y1, r, k=K_IN, **kw)


def to_cut(r, d):
    """Corner (rx, ry) whose straight side is cut d units from its flat edge: the arc is shortened
    to end exactly on the cut line, so the terminal is a clean arc + a straight cut (never a
    piece of an arc)."""
    return (r[0], max(0.0, min(r[1], d)))


def waist(rx, ry, k):
    """Waist corner where an upper and a lower bowl meet at one point on the centre line (B R 3 8):
    a complete quadrant. Equals the measured Bold depth at k=1; for lighter weights (k<1) ry stays
    tall to track the larger inner bowl radius (zero dark waist knot), while rx eases gently."""
    if k >= 1.0:
        s = 0.50 + 0.50 * k
        return (rx * s, ry * s)
    return (rx * (0.62 + 0.38 * k), ry * (1.0 + 0.08 * (1.0 - k)))


def sscale(c0, c1, m_bold, k):
    """Slope compensation for diagonals at lighter weights (k<1): keeps perpendicular stroke thickness
    consistent with Bold even when a thinner stem makes the diagonal flatter; identity for k>=1."""
    if k >= 1.0:
        return 1.0
    m = abs((c1[0] - c0[0]) / (c1[1] - c0[1]))
    return math.hypot(1.0, m) / math.hypot(1.0, m_bold)


# Aperture rule: an aperture removes a stroke together with the corners on that side (they are
# drawn square, so nothing of an arc is left), and it is at least as wide as the neighbouring
# corner's rx, so the opposite piece ends exactly where that corner's arc ends.

# ---- glyphs: each returns (path, lsb, rsb); x starts at the ink's left edge ----------------
G = {}


def glyph(name, lsb=64, rsb=64):
    def deco(fn):
        G[name] = (fn, lsb, rsb)
        return fn
    return deco


T = 1000  # cap height


def ring(p, x0, y0, x1, y1, r, ri, top=None, bottom=None, **corners):
    """Silhouette minus its counter (stroke V left/right, H top/bottom unless given)."""
    top = p.H if top is None else top
    bottom = p.H if bottom is None else bottom
    return D(rrect(x0, y0, x1, y1, r, **corners), p.ctr(x0 + p.V, y0 + bottom, x1 - p.V, y1 - top, ri))


@glyph("O")
def _O(p): return ring(p, 0, 0, 1364, T, p.ro, p.ri)


@glyph("zero")
def _0(p): return ring(p, 0, 0, 1210, T, p.rf, p.ri_f)


@glyph("D")
def _D(p):
    W = 1286
    return D(rrect(0, 0, W, T, p.ro, tl=0, bl=0), p.ctr(p.V, p.H, W - p.V, T - p.H, p.ri, tl=0, bl=0))


@glyph("C")
def _C(p):
    W, c0, c1 = 1263, 381, 637                         # aperture on the right: c0..c1
    outer = rrect(0, 0, W, T, p.ro, tr=to_cut(p.ro, T - c1), br=to_cut(p.ro, c0))
    inner = p.ctr(p.V, p.H, W - p.V, T - p.H, p.ri, tr=to_cut(p.ri, T - p.H - c1), br=to_cut(p.ri, c0 - p.H))
    return D(outer, inner, box(W - p.V - 1, c0, W + 1, c1))


@glyph("G")
def _G(p):
    W, b0, b1, c1 = 1289, 474 - 0.4 * p.H, 474 + 0.4 * p.H, 669
    outer = rrect(0, 0, W, T, p.ro, tr=to_cut(p.ro, T - c1))
    inner = p.ctr(p.V, p.H, W - p.V, T - p.H, p.ri, tr=to_cut(p.ri, T - p.H - c1), br=to_cut(p.ri, b0 - p.H))
    return U(D(outer, inner, box(W - p.V - 1, b1, W + 1, c1)), box(592, b0, W - p.V / 2, b1))


@glyph("Q")
def _Q(p):
    W = 1358
    sl = -1.72                                         # tail direction: dx/dy
    lower = (654 - 420 * sl, sl)                       # lower edge through (654, 420)
    tail = strip(lower, (lower[0] + 451, sl), p.V, "l")
    q = 1 / -sl                                        # perpendicular cut lines: dx/dy = 1/1.72
    top = poly([(682 - 1500 * q, 500 - 1500), (682 + 1500 * q, 500 + 1500), (-3000, 3000), (-3000, -3000)])
    end = poly([(1380 - 1500 * q, 20 - 1500), (1380 + 1500 * q, 20 + 1500), (5000, 3000), (5000, -3000)])
    tail = clipT(D(tail, top, end), 0)
    # keep the full outer corner so Thin/Regular never collapse the bottom-right corner into a wedge
    return U(ring(p, 0, 0, W, T, p.ro, p.ri), tail)


@glyph("U")
def _U(p):
    W = 1263
    return D(rrect(0, 0, W, T, p.ro, tl=0, tr=0), p.ctr(p.V, p.H, W - p.V, T + 50, p.ri, tl=0, tr=0))


@glyph("J", lsb=37)
def _J(p):
    W = 1025
    u = D(rrect(0, 0, W, T, p.rf, tl=0, tr=0), p.ctr(p.V, p.H, W - p.V, T + 50, p.ri_f, tl=0, tr=0, bl=to_cut(p.ri_f, 417 - p.H)))
    return D(u, box(-1, 417, p.V + 1, T + 1))


@glyph("I", lsb=98, rsb=89)
def _I(p): return box(0, 0, p.V, T)


@glyph("H")
def _H(p):
    W = 1314
    return U(box(0, 0, p.V, T), box(W - p.V, 0, W, T), box(0, 506 - 0.6 * p.H, W, 506 + 0.6 * p.H))


@glyph("E", rsb=65)
def _E(p):
    return U(box(0, 0, p.V, T), box(0, T - p.H, 1047, T), box(0, 505 - p.hm / 2, 1012, 505 + p.hm / 2), box(0, 0, 1057, p.H))


@glyph("F", rsb=32)
def _F(p):
    return U(box(0, 0, p.V, T), box(0, T - p.H, 1034, T), box(0, 463 - p.H / 2, 996, 463 + p.H / 2))


@glyph("L", rsb=30)
def _L(p): return U(box(0, 0, p.V, T), box(0, 0, 989, p.H))


@glyph("T", lsb=37, rsb=31)
def _T(p):
    W = 1181
    return U(box(0, T - p.H * 1.05, W, T), box(W / 2 - p.V / 2, 0, W / 2 + p.V / 2, T))


@glyph("P", rsb=60)
def _P(p):
    W, b0 = 1180, 264
    bowl = rrect(0, b0, W, T, p.rb, tl=0, bl=0)
    return D(U(box(0, 0, p.V, T), bowl), p.ctr(p.V, b0 + p.H, W - p.V, T - p.H, p.ri_s, tl=0, bl=0))


@glyph("R", rsb=64)
def _R(p):
    k, c = p.V / VB, 390                                # waist on crossbar centre line (same waist rule as B)
    m0, m1 = c - p.H * 0.48, c + p.H * 0.48
    W = 1210
    up = rrect(0, c, W, T, p.rb, tl=0, bl=0, br=waist(168, 215, k))
    lo = rrect(0, 0, W, c, 0, tr=waist(168, 180, k))
    return D(
        U(up, lo),
        p.ctr(p.V, m1, W - p.V, T - p.H, p.ri_s, tl=0, bl=0),
        p.ctr(p.V, -10, W - p.V, m0, p.ri_s, tl=0, bl=0, br=0),
    )


@glyph("B", rsb=59)
def _B(p):
    k, c = p.V / VB, 500                               # waist on the centre line, x 1074 at Bold
    m0, m1 = c - 97 * p.hk, c + 97 * p.hk
    Wu, Wl = 1205, 1244
    up = rrect(0, c, Wu, T, p.rb, tl=0, bl=0, br=waist(Wu - 1074, 175, k))
    lo = rrect(0, 0, Wl, c, p.rb, tl=0, bl=0, tr=waist(Wl - 1074, 225, k))
    return D(U(up, lo), p.ctr(p.V, m1, Wu - p.V, T - p.H * 0.94, p.ri_s, tl=0, bl=0),
             p.ctr(p.V, p.H * 0.94, Wl - p.V, m0, p.ri_s, tl=0, bl=0))


@glyph("S")
def _S(p):
    Wu, Wl = 1146, 1175                                # upper bowl slightly narrower (same optical rule as B, 3, 8)
    m0, m1 = 503 - 112 * p.hk, 503 + 112 * p.hk
    hb = p.hb
    cw = max(p.V, p.rf[0]) + 1                         # aperture width (aperture rule)
    up = D(rrect(0, m0, Wu, T, p.rf, br=0, tr=to_cut(p.rf, T - 680)),
           p.ctr(p.V, m1, Wu - p.V, T - hb, p.ri_f, br=0, tr=to_cut(p.ri_f, T - hb - 680)),
           box(Wu - cw, m0, Wu + 1, 680))
    lo = D(rrect(0, 0, Wl, m1, p.rf, tl=0, bl=to_cut(p.rf, 327)),
           p.ctr(p.V, hb, Wl - p.V, m0, p.ri_f, tl=0, bl=to_cut(p.ri_f, 327 - hb)),
           box(-1, 327, cw, m1))
    return U(up, lo)


VB = 319   # stem of the Bold master; diagonal geometry below is measured at this stem


SLANT_T = 0.0   # set by the italic build: tan(slant). Diagonals then get their stem compensation.


def slant_comp(s):
    """Width factor for a stroke x = x0 + s*y so that, after the italic shear (and the sqrt(1+t^2) the
    italic build already gives every stem), its perpendicular thickness equals the upright one."""
    t = SLANT_T
    if not t:
        return 1.0
    return math.hypot(1, s + t) / math.hypot(1, s) / math.hypot(1, t)


def strip(e1, e2, V, anchor="l", y0=-200, y1=1200):
    """Stroke between two straight edges x = x0 + s*y measured at stem VB. For another stem the
    width scales by V/VB, keeping the left (anchor l) or right (anchor r) edge in place."""
    (a0, sa), (b0, sb) = e1, e2
    k = V / VB * slant_comp((sa + sb) / 2)
    A = lambda y: a0 + sa * y
    B = lambda y: b0 + sb * y
    if anchor == "l":
        L, R = A, lambda y: A(y) + (B(y) - A(y)) * k
    else:
        L, R = lambda y: B(y) - (B(y) - A(y)) * k, B
    return poly([(L(y0), y0), (L(y1), y1), (R(y1), y1), (R(y0), y0)])


class Diag:
    """Diagonal stroke along a centreline through c0 = (x, y) and c1, with horizontal widths w0 and
    w1 there (measured at VB; scaled by V/VB). Edges are straight lines; L(y) / R(y) give them."""

    def __init__(self, c0, c1, w0, w1, V):
        (self.x0, self.y0), (self.x1, self.y1) = c0, c1
        k = V / VB * slant_comp((self.x1 - self.x0) / (self.y1 - self.y0))
        self.w0, self.w1 = w0 * k, w1 * k

    def c(self, y):
        t = (y - self.y0) / (self.y1 - self.y0)
        return self.x0 + t * (self.x1 - self.x0), self.w0 + t * (self.w1 - self.w0)

    def L(self, y):
        c, w = self.c(y); return c - w / 2

    def R(self, y):
        c, w = self.c(y); return c + w / 2

    def path(self, y0=-300, y1=1300):
        return poly([(self.L(y0), y0), (self.L(y1), y1), (self.R(y1), y1), (self.R(y0), y0)])


def between(a, b, y0, y1):
    """Region from a's left edge to b's right edge between heights y0 and y1 (vertex flats, bars)."""
    return poly([(a.L(y0), y0), (a.L(y1), y1), (b.R(y1), y1), (b.R(y0), y0)])


def clipT(p, y0=0, y1=T, x0=-500, x1=3000):
    return I(p, box(x0, y0, x1, y1))


# Diagonal construction rule: a stroke's OUTER end keeps the target's silhouette position at every
# weight; where strokes meet (vertex, apex, stem join) their centrelines sit offset * V/VB from the
# meeting point, so joins always close; flat vertices are a measured height x H/HB.

@glyph("A", lsb=37, rsb=28)
def _A(p):
    k = p.V / VB
    l = Diag((0 + 170 * k, 0), (748.75 - 50.75 * k, T), 340, 340, p.V)
    r = Diag((1510 - 172.5 * k, 0), (748.75 + 50.75 * k, T), 345, 345, p.V)
    hull = between(l, r, 0, T)
    apex = I(hull, box(-500, T - 227 * p.hk, 3000, T))
    bar = I(hull, box(-500, 290 - p.hm / 2, 3000, 290 + p.hm / 2))
    return clipT(U(l.path(), r.path(), apex, bar))


@glyph("V", lsb=37, rsb=34)
def _V(p):
    k = p.V / VB
    a = Diag((0 + 165 * k, T), (713.5 - 48.5 * k, 0), 330, 330, p.V)
    b = Diag((1384 - 167 * k, T), (713.5 + 48.5 * k, 0), 334, 334, p.V)
    return clipT(U(a.path(), b.path(), between(a, b, 0, 249 * p.hk)))


@glyph("W", lsb=37, rsb=31)
def _W(p):
    k = p.V / VB
    s1 = Diag((0 + 158 * k, T), (616.25 - 82.75 * k, 0), 314, 309, p.V)
    s2 = Diag((616.25 + 82.75 * k, 0), (1023.5 - 49.5 * k, T), 294, 264, p.V)
    s3 = Diag((1023.5 + 49.5 * k, T), (1435 - 82 * k, 0), 250, 290, p.V)
    s4 = Diag((1435 + 82 * k, 0), (2051 - 169 * k, T), 308, 338, p.V)
    flats = U(between(s1, s2, 0, 205 * p.hk), between(s2, s3, T - 304 * p.hk, T), between(s3, s4, 0, 208 * p.hk))
    return clipT(U(s1.path(), s2.path(), s3.path(), s4.path(), flats))


@glyph("X", lsb=38, rsb=31)
def _X(p):
    # four arms, each tapering toward the crossing (outer edge steeper than the inner one)
    k = p.V / VB
    sll = sscale((211 * k, 0), (749 - 66 * k, 500), (749 - 66 - 211) / 500, k)
    slr = sscale((1517 - 221 * k, 0), (749 + 66 * k, 500), (1517 - 221 - 749 - 66) / 500, k)
    sul = sscale((23.8 + 210 * k, T), (749 - 53 * k, 500), (749 - 53 - 23.8 - 210) / 500, k)
    sur = sscale((1476 - 207.9 * k, T), (749 + 62 * k, 500), (1476 - 207.9 - 749 - 62) / 500, k)
    ll = Diag((211 * sll * k, 0), (749 - 66 * k, 500), 422.3 * sll, 358.3 * sll, p.V)
    lr = Diag((1517 - 221 * slr * k, 0), (749 + 66 * k, 500), 442 * slr, 385.6 * slr, p.V)
    ul = Diag((23.8 + 210 * sul * k, T), (749 - 53 * k, 500), 420 * sul, 370 * sul, p.V)
    ur = Diag((1476 - 207.9 * sur * k, T), (749 + 62 * k, 500), 415.8 * sur, 370.3 * sur, p.V)
    lo, hi = 500 + 20 * k, 500 - 20 * k
    return U(clipT(ll.path(), 0, lo), clipT(lr.path(), 0, lo), clipT(ul.path(), hi, T), clipT(ur.path(), hi, T))


@glyph("Y", lsb=38, rsb=29)
def _Y(p):
    W, k = 1495, p.V / VB
    cx = W / 2
    sw = p.V * 1.116
    m_bold = ((cx - VB * 1.116 / 2 + 353 / 2) - 420 / 2) / 650
    sc = sscale((210 * k, T), (cx - sw / 2 + 176.5 * k, 350), m_bold, k)
    w0, w1 = 353 * sc, 420 * sc                        # slope-compensated arm horizontal widths
    # arms meet the stem's outer edges EXACTLY at (cx ± sw/2, 350), clipped to their outer hull
    cm = 1.0                                           # italic stem compensation of the arms (fixed point)
    for _ in range(4):
        l = Diag((0 + w1 / 2 * k * cm, T), (cx - sw / 2 + w0 / 2 * k * cm, 350), w1, w0, p.V)
        cm = l.w0 / (w1 * k)
    cr = 1.0
    for _ in range(4):
        r = Diag((W - w1 / 2 * k * cr, T), (cx + sw / 2 - w0 / 2 * k * cr, 350), w1, w0, p.V)
        cr = r.w0 / (w1 * k)
    f = lambda y: l.R(y) - r.L(y)
    crotch = 350 + f(350) / (f(350) - f(1350)) * 1000
    arms = I(U(l.path(), r.path()), between(l, r, 350, T))
    return U(arms, box(cx - sw / 2, 0, cx + sw / 2, min(crotch, T)))


@glyph("N")
def _N(p):
    W, k = 1353, p.V / VB
    m_bold = ((W - VB - 13.3) - (VB - 15)) / T
    sc = sscale((p.V - 15 * k, T), (W - p.V - 13.3 * k, 0), m_bold, k)
    d = Diag((p.V - 15 * k, T), (W - p.V - 13.3 * k, 0), 383 * sc, 383 * sc, p.V)
    return U(box(0, 0, p.V, T), box(W - p.V, 0, W, T), clipT(d.path()))


@glyph("M", rsb=65)
def _M(p):
    W, k = 1639, p.V / VB
    cx = W / 2
    # symmetric central V: outer edges meet y=0 at cx ± 117*k (never crossing past each other)
    # clipped to between(a, b, 0, T) so the inner edges cannot poke through the opposite outer edge
    m_bold = ((cx - 117 + 148) - (VB + 65)) / T
    sc = sscale((p.V + 65 * k, T), (cx - 117 * k + 148 * k, 0), m_bold, k)
    w_top, w_bot = 316 * sc, 296 * sc
    a = Diag((p.V + 65 * k, T), (cx - 117 * k + w_bot / 2 * k, 0), w_top, w_bot, p.V)
    b = Diag((W - p.V - 65 * k, T), (cx + 117 * k - w_bot / 2 * k, 0), w_top, w_bot, p.V)
    v = I(U(a.path(), b.path(), between(a, b, 0, 374 * p.hk)), between(a, b, 0, T))
    return U(box(0, 0, p.V, T), box(W - p.V, 0, W, T), v)


@glyph("K", rsb=18)
def _K(p):
    k = p.V / VB
    yu, yl = 500 - 140 * k, 500 + 140 * k              # flat ends of the arms where they meet the stem
    m_up_b = ((1309 - 231.75) - (VB + 46)) / (T - 360)
    m_lo_b = ((1354.5 - 228.65) - (VB + 27.6)) / 640
    su = sscale((p.V + 46 * k, yu), (1309 - 231.75 * k, T), m_up_b, k)
    sl = sscale((1354.5 - 228.65 * k, 0), (p.V + 27.6 * k, yl), m_lo_b, k)
    wu0, wu1 = 415.5 * su, 463.5 * su
    wl0, wl1 = 457.3 * sl, 447.7 * sl
    # keep outer right tips anchored at 1309 / 1354.5 and left arm edges meeting stem cleanly
    up = Diag((p.V + 46 * k, yu), (1309 - wu1 / 2 * k, T), wu0, wu1, p.V)
    lo = Diag((1354.5 - wl0 / 2 * k, 0), (p.V + 27.6 * k, yl), wl0, wl1, p.V)
    # solid junction strictly inside stem + arm overlap (no pinhole and no overhang at any weight)
    join = poly([(0, yu), (0, yl), (min(up.L(yl), lo.R(yl)), yl), (min(lo.L(yu), up.R(yu)), yu)])
    return U(box(0, 0, p.V, T), clipT(up.path(), yu, T, 0), clipT(lo.path(), 0, yl, 0), join)


@glyph("Z", lsb=37, rsb=35)
def _Z(p):
    W, Wt, k = 1174, 1152, p.V / VB
    tb = p.H * 1.09
    w = 463                                            # diagonal horizontal width at VB
    # left edge hits (0, p.H) and right edge hits (Wt, T - tb) cleanly with zero micro-steps
    d = Diag((w / 2 * k, p.H), (Wt - w / 2 * k, T - tb), w, w, p.V)
    return U(box(0, T - tb, Wt, T), box(0, 0, W, p.H), clipT(d.path(), p.H / 2, T - tb / 2, 0, Wt))


@glyph("one", rsb=67)
def _1(p):
    # a level flag: a bar along the cap line running left from the stem, as thick as the letters' bars
    W = 817
    sx = W - p.V                                       # stem's left edge
    th = p.H * 1.09                                    # same as Z's top bar
    fl = 160 + 0.36 * p.V                              # flag about as long as the stem is wide at Bold: balanced
    return U(box(sx, 0, W, T), box(sx - fl, T - th, sx + 1, T))


def _scurve(pen, a, corner, b, k):
    """Single G1-continuous squircle cubic from tangent point a to b with intersection corner."""
    h1 = (a[0] + k * (corner[0] - a[0]), a[1] + k * (corner[1] - a[1]))
    h2 = (b[0] + k * (corner[0] - b[0]), b[1] + k * (corner[1] - b[1]))
    pen.curveTo(h1, h2, b)


@glyph("two")
def _2(p):
    # Optical geometric 2: clean 4.5 deg rising middle bar (s = 0.078) with exact G1 squircle transitions
    W = 1177
    s = 0.078
    hb = p.hb
    b_lo = p.H * 0.93
    m_h = 219 * p.hk
    m0_c = 352 - (m_h - 219) * 0.25                    # lower edge of middle bar at x = W/2
    m1_c = m0_c + m_h                                  # upper edge of middle bar at x = W/2
    m0 = lambda x: m0_c + s * (x - W / 2)
    m1 = lambda x: m1_c + s * (x - W / 2)

    rx, ry = p.rf
    rix, riy = p.ri_f
    ki = p.ki
    y_cut = 624

    # Clamp inner corners only if a tiny segment would ever invert
    y_m0_in = m0(p.V)
    riy_lo = min(riy, max(20.0, y_m0_in - b_lo - 4.0))
    rix_lo = min(rix, rix * (riy_lo / max(riy, 1.0)) if riy_lo < riy else rix)
    # Upper-left inner corner respects cut height y_cut
    tl_in = to_cut((rix, riy), T - hb - y_cut)
    tlx_in, tly_in = (tl_in, tl_in) if not isinstance(tl_in, tuple) else tl_in
    # Upper-right inner vertical span between top-right inner corner and slanted bar
    y_m1_in = m1(W - p.V)
    avail_ur = (T - hb) - y_m1_in
    if riy * 2 > avail_ur - 8.0:
        sc_ur = max(0.35, (avail_ur - 8.0) / (2.0 * riy))
        riy_ur, rix_ur = riy * sc_ur, rix * sc_ur
    else:
        riy_ur, rix_ur = riy, rix

    path = pathops.Path()
    pen = path.getPen()
    # Counter-clockwise single closed contour
    pen.moveTo((0, 0))
    pen.lineTo((W, 0))
    pen.lineTo((W, b_lo))
    pen.lineTo((p.V, b_lo))
    if y_m0_in - riy_lo > b_lo + 1.0:
        pen.lineTo((p.V, y_m0_in - riy_lo))
    # Inner bottom-left slanted squircle corner (vertical -> rising lower edge of middle bar)
    _scurve(pen, (p.V, y_m0_in - riy_lo), (p.V, y_m0_in), (p.V + rix_lo, m0(p.V + rix_lo)), ki)
    pen.lineTo((W - rx, m0(W - rx)))
    # Outer bottom-right slanted squircle corner (rising lower edge -> right vertical wall)
    _scurve(pen, (W - rx, m0(W - rx)), (W, m0(W)), (W, m0(W) + ry), K_OUT)
    pen.lineTo((W, T - ry))
    # Outer top-right squircle corner
    _scurve(pen, (W, T - ry), (W, T), (W - rx, T), K_OUT)
    pen.lineTo((rx, T))
    # Outer top-left squircle corner
    _scurve(pen, (rx, T), (0, T), (0, T - ry), K_OUT)
    pen.lineTo((0, y_cut))
    pen.lineTo((p.V, y_cut))
    if T - hb - tly_in > y_cut + 1.0:
        pen.lineTo((p.V, T - hb - tly_in))
    # Inner top-left squircle corner
    if tlx_in > 0 and tly_in > 0:
        _scurve(pen, (p.V, T - hb - tly_in), (p.V, T - hb), (p.V + tlx_in, T - hb), ki)
    else:
        pen.lineTo((p.V, T - hb))
    pen.lineTo((W - p.V - rix_ur, T - hb))
    # Inner top-right squircle corner
    _scurve(pen, (W - p.V - rix_ur, T - hb), (W - p.V, T - hb), (W - p.V, T - hb - riy_ur), ki)
    if T - hb - riy_ur > y_m1_in + riy_ur + 1.0:
        pen.lineTo((W - p.V, y_m1_in + riy_ur))
    # Inner bottom-right slanted squircle corner (right inner wall -> falling upper edge of middle bar)
    _scurve(pen, (W - p.V, y_m1_in + riy_ur), (W - p.V, y_m1_in), (W - p.V - rix_ur, m1(W - p.V - rix_ur)), ki)
    pen.lineTo((rx, m1(rx)))
    # Outer top-left slanted squircle corner (falling upper edge -> left vertical wall)
    _scurve(pen, (rx, m1(rx)), (0, m1(0)), (0, m1(0) - ry), K_OUT)
    pen.lineTo((0, 0))
    pen.closePath()
    return path


@glyph("three")
def _3(p):
    k, c = p.V / VB, 505                               # waist on the centre line, x 985 at Bold
    m0, m1 = c - 100 * p.hk, c + 100 * p.hk
    Wu, Wl = 1142, 1168
    up = D(rrect(0, c, Wu, T, p.rf, bl=0, br=waist(Wu - 985, 160, k)),
           p.ctr(p.V, m1, Wu - p.V, T - p.hb * 0.97, p.ri_f, bl=0), box(-1, c, p.V + 1, 653))
    lo = D(rrect(0, 0, Wl, c, p.rf, tl=0, tr=waist(Wl - 985, 210, k)),
           p.ctr(p.V, p.hb * 0.97, Wl - p.V, m0, p.ri_f, tl=0), box(-1, 362, p.V + 1, c))
    return D(U(up, lo), box(-1, m0, 461, m1))


@glyph("five")
def _5(p):
    W, b1 = 1159, 677
    bar = b1 - 198 * p.hk
    sx1 = 25 + p.V * 0.86
    s_sc = min(1.0, p.hk)
    rx_s, ry_s = 205 * (0.65 + 0.35 * s_sc), 68 * s_sc
    ry_in = min(ry_s, max(12, bar - 404 - 4))
    rx_in = 115 * (0.65 + 0.35 * s_sc)
    y_stem = max(404, bar - ry_in)                      # no dangling vertical tail below bar in Thin/Light
    top = U(box(25, T - p.hb, 1108, T), box(25, y_stem, sx1, T))
    # Carve clean tl scoop at (sx1, b1) without disturbing bl=p.rf at any weight
    scoop = D(box(sx1, b1 - ry_s, sx1 + rx_s, b1 + 1),
              rrect(sx1, b1 - ry_s - 50, sx1 + rx_s + 50, b1, 0, tl=(rx_s, ry_s)))
    bowl_out = D(rrect(0, 0, W, b1, p.rf, tl=0), scoop, box(-1, y_stem - 1, 25, b1 + 1))
    c_lo = p.ctr(p.V, p.hb, W - p.V, 350, p.ri_f, tl=0, tr=0, bl=to_cut(p.ri_f, 318 - p.hb))
    c_hi = p.ctr(sx1, 318, W - p.V, bar, p.ri_f, tl=(rx_in, ry_in), bl=0, br=0)
    bowl = D(bowl_out, c_lo, c_hi, box(-1, 318, max(p.V, sx1) + 1, y_stem))
    return U(top, bowl)


@glyph("six")
def _6(p):
    W, m0, m1 = 1194, 424, 424 + 215 * p.hk
    cw = max(p.V, p.rf[0]) + 1
    # terminal end: measured target Bold (716), full corner above it; past Bold the middle bar thickens, so the
    # cut rises with it and the aperture never gets narrower than Bold's (71)
    ycut = max(710, m1 + (710 - (424 + 215)))
    s_sc = min(1.0, p.hk)
    rx_s, ry_s = 205 * (0.65 + 0.35 * s_sc), 82 * s_sc
    ri_tl = (p.ri_f[0] * (0.58 + 0.42 * s_sc), p.ri_f[1] * (0.58 + 0.42 * s_sc))
    # Carve clean tl scoop at (p.V, m1) directly from intact rrect(0,0,W,m1,p.rf)
    scoop = D(box(p.V, m1 - ry_s, p.V + rx_s, m1 + 1),
              rrect(p.V, m1 - ry_s - 50, p.V + rx_s + 50, m1, 0, tl=(rx_s, ry_s)))
    lo = D(rrect(0, 0, W, m1, p.rf, tl=0), scoop, p.ctr(p.V, p.hb, W - p.V, m0, p.ri_f, tl=ri_tl))
    up = D(rrect(0, m0, W, T, p.rf, bl=0, br=0),
           p.ctr(p.V, m0 - 1, W - p.V, T - p.hb, p.ri_f, bl=0, br=0, tr=to_cut(p.ri_f, T - p.hb - ycut)),
           box(W - cw, m0, W + 1, ycut))
    return U(lo, up)


@glyph("nine", rsb=60)
def _9(p):
    W, m0, m1 = 1149, 585 - 238 * p.hk, 585
    cw = max(p.V, p.rf[0]) + 1
    # terminal end: measured target Bold (282), full corner below it; past Bold the aperture keeps Bold's height (69)
    ycut = min(max(278, p.rf[1]), m0 - ((585 - 238) - 278))
    s_sc = min(1.0, p.hk)
    rx_s, ry_s = 205 * (0.65 + 0.35 * s_sc), 82 * s_sc
    ri_br = (p.ri_f[0] * (0.58 + 0.42 * s_sc), p.ri_f[1] * (0.58 + 0.42 * s_sc))
    # Carve clean br scoop at (W - p.V, m0) directly from intact rrect(0,m0,W,T,p.rf)
    scoop = D(box(W - p.V - rx_s, m0 - 1, W - p.V, m0 + ry_s),
              rrect(W - p.V - rx_s - 50, m0, W - p.V, m0 + ry_s + 50, 0, br=(rx_s, ry_s)))
    up = D(rrect(0, m0, W, T, p.rf, br=0), scoop, p.ctr(p.V, m1, W - p.V, T - p.hb, p.ri_f, br=ri_br))
    lo = D(rrect(0, 0, W, m1, p.rf, tl=0, tr=0),
           p.ctr(p.V, p.hb, W - p.V, m1 + 1, p.ri_f, tl=0, tr=0, bl=to_cut(p.ri_f, ycut - p.hb)),
           box(-1, ycut, cw, m1))
    return U(up, lo)


@glyph("eight", lsb=65, rsb=63)
def _8(p):
    k, c = p.V / VB, 500                               # waists on the centre line, x 181 and 1013 at Bold
    W, m0, m1 = 1196, c - 102 * p.hk, c + 102 * p.hk
    up = D(rrect(20, c, W - 20, T, p.rf, bl=waist(181 - 20, 150, k), br=waist(W - 20 - 1013, 150, k)),
           p.ctr(20 + p.V, m1, W - 20 - p.V, T - p.hb, p.ri_f))
    lo = D(rrect(0, 0, W, c, p.rf, tl=waist(181, 205, k), tr=waist(W - 1013, 205, k)), p.ctr(p.V, p.hb, W - p.V, m0, p.ri_f))
    return U(up, lo)


@glyph("four", rsb=69)
def _4(p):
    W, k = 1231, p.V / VB
    b0, b1 = 301 - p.H / 2, 301 + p.H / 2
    sw = p.V * 0.9
    sc = 1057 - sw / 2                                 # stem centre
    d = Diag((0, 301 + 92 * k), (sc - 124 * k, T), 437, 437, p.V)
    return U(box(1057 - sw, 0, 1057, T), box(0, b0, W, b1), clipT(d.path(), b0, T, 0, 1057))


@glyph("seven", rsb=59)
def _7(p):
    W = 1095
    tb = p.H * 1.1
    s = (700 - 204) / (700 - 30)                       # diagonal slope dx/dy
    # right edge passes through (W, T - tb) cleanly; extend into the top bar so union always merges
    w_h = p.V * 0.9 * math.sqrt(1 + s * s)
    y_hi = T - tb / 2
    x_r = lambda y: W + (y - (T - tb)) * s
    diag = poly([(x_r(0) - w_h, 0), (x_r(y_hi) - w_h, y_hi), (x_r(y_hi), y_hi), (x_r(0), 0)])
    return U(box(0, T - tb, W, T), clipT(diag, 0, y_hi, 0, W))


# Target sidebearings (measured; cap height = 1000): left, right
MT_SB = {
    'A': (37, 28),
    'B': (64, 59),
    'C': (64, 61),
    'D': (64, 59),
    'E': (64, 65),
    'F': (64, 32),
    'G': (64, 61),
    'H': (64, 61),
    'I': (98, 89),
    'J': (37, 64),
    'K': (64, 18),
    'L': (64, 30),
    'M': (64, 65),
    'N': (64, 60),
    'O': (64, 63),
    'P': (64, 60),
    'Q': (64, 59),
    'R': (64, 64),
    'S': (64, 60),
    'T': (37, 31),
    'U': (64, 61),
    'V': (37, 34),
    'W': (37, 31),
    'X': (38, 31),
    'Y': (38, 29),
    'Z': (37, 35),
    'zero': (64, 58),
    'one': (64, 67),
    'two': (64, 63),
    'three': (64, 57),
    'four': (64, 69),
    'five': (64, 64),
    'six': (64, 62),
    'seven': (64, 59),
    'eight': (65, 63),
    'nine': (65, 60),
}


SLIVER_SWEEP, SLIVER_CHORD = 15.0, 60.0   # degrees, design units


def _sweep(p0, c1, c2, p3):
    """How far a cubic turns, in degrees (angle between its start and end tangents)."""
    t0 = (c1[0] - p0[0], c1[1] - p0[1]) if math.dist(c1, p0) > 1e-6 else (c2[0] - p0[0], c2[1] - p0[1])
    t1 = (p3[0] - c2[0], p3[1] - c2[1]) if math.dist(p3, c2) > 1e-6 else (p3[0] - c1[0], p3[1] - c1[1])
    d = abs(math.degrees(math.atan2(t1[1], t1[0]) - math.atan2(t0[1], t0[0]))) % 360
    return min(d, 360 - d)


def _sliver(p0, pts):
    """A leftover piece of arc: a cut crossed a corner right next to its tangent point."""
    return _sweep(p0, *pts) < SLIVER_SWEEP and math.dist(p0, pts[-1]) < SLIVER_CHORD


def _snap_sliver(segs, i, s):
    """Cut rule: drop the arc remnant segs[i] (from s); the edge before it runs straight on until it
    meets the edge after it, so the cut lands on a clean straight edge. False if they do not meet nearby."""
    n = len(segs)
    pop, ppts = segs[i - 1]
    nop, npts = segs[(i + 1) % n]
    e = segs[i][1][-1]
    a = ppts[-2] if pop == "curveTo" else segs[i - 2][1][-1]          # point behind s on the incoming edge
    b = npts[0]                                                          # point ahead of e on the outgoing edge
    d0 = (s[0] - a[0], s[1] - a[1]); d1 = (b[0] - e[0], b[1] - e[1])
    den = d0[0] * d1[1] - d0[1] * d1[0]
    if abs(den) <= 0.035 * math.hypot(*d0) * math.hypot(*d1):      # edges run on in line (< 2 deg)
        segs[i] = ("lineTo", [e])                                   # the remnant is just a straight run
        return True
    t = ((e[0] - s[0]) * d1[1] - (e[1] - s[1]) * d1[0]) / den
    x = (s[0] + t * d0[0], s[1] + t * d0[1])
    if t * math.hypot(*d0) < -1.0 or math.dist(x, s) > 2 * SLIVER_CHORD or math.dist(x, e) > 2 * SLIVER_CHORD:
        return False
    ppts[-1] = x
    del segs[i]
    return True


def tidy(path, eps=6.0, col=0.6):
    """Proper outlines: segments shorter than eps are merged into their neighbours (a short curve
    becomes a point), and points in the middle of a straight run are removed."""
    from fontTools.pens.recordingPen import RecordingPen
    rec = RecordingPen(); path.draw(rec)
    out = pathops.Path(); pen = out.getPen()
    conts, cur = [], None
    for op, args in rec.value:
        if op == "moveTo":
            cur = [args[0], []]
        elif op in ("lineTo", "curveTo"):
            cur[1].append([op, list(args)])
        elif op in ("closePath", "endPath"):
            if cur[1] and cur[1][-1][1][-1] != cur[0]:
                cur[1].append(["lineTo", [cur[0]]])
            conts.append(cur)
    dist = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])
    for start, segs in conts:
        changed = True
        while changed and len(segs) > 2:
            changed = False
            n = len(segs)
            for i in range(n):
                prev_end = segs[i - 1][1][-1]
                op, pts = segs[i]
                if dist(prev_end, pts[-1]) < eps:
                    # drop segment i; its end point becomes the previous segment's end
                    pe = segs[i - 1]
                    mid = pts[-1]
                    dx, dy = mid[0] - prev_end[0], mid[1] - prev_end[1]
                    if pe[0] == "curveTo":
                        pe[1][1] = (pe[1][1][0] + dx, pe[1][1][1] + dy)
                    pe[1][-1] = mid
                    del segs[i]
                    changed = True
                    break
                if op == "curveTo" and _sliver(prev_end, pts) and _snap_sliver(segs, i, prev_end):
                    changed = True
                    break
                if op == "lineTo" and segs[(i + 1) % n][0] == "lineTo":
                    a, b, c = prev_end, pts[-1], segs[(i + 1) % n][1][-1]
                    cr = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
                    if cr / max(dist(a, c), 1e-9) < col and (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) > 0:
                        del segs[i]
                        changed = True
                        break
        if len(segs) < 2:
            continue
        s0 = segs[-1][1][-1]
        pen.moveTo(s0)
        for op, pts in segs:
            getattr(pen, op)(*pts)
        pen.closePath()
    return out


def build(name, vstem, hstem):
    """Glyph `name` for a weight (stems in font units). Returns (path in font units with the
    ink starting at x=0, lsb, rsb in font units) or None if not constructed."""
    if name not in G:
        return None
    k = CAP_UNITS / T
    fn, lsb, rsb = G[name]
    path = fn(P(vstem / k, hstem / k))
    path = tidy(pathops.simplify(path, clockwise=True))
    x0 = path.bounds[0]
    out = pathops.Path()
    from fontTools.pens.transformPen import TransformPen
    path.draw(TransformPen(out.getPen(), (k, 0, 0, k, -x0 * k, 0)))
    return out, lsb * k, rsb * k


def params(vstem, hstem):
    k = CAP_UNITS / T
    return P(vstem / k, hstem / k).as_dict()


import construct_extra as _construct_extra  # noqa: E402, F401 (registers punctuation, symbols, Latin, marks)
import construct_paneuro as _construct_paneuro  # noqa: E402, F401 (registers Greek & Cyrillic)
import construct_more as _construct_more  # noqa: E402, F401 (registers arrows, currencies, technical, Asian Cyrillic, Greek polytonic marks)
