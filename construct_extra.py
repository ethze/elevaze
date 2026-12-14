"""Rule-based construction of punctuation, symbols, icons, math operators, extra Latin, and marks.

Every glyph obeys the same geometry and corner rules as A-Z and 0-9 in construct.py:
- Corners are clean 1-cubic squircles via rrect() + p.ctr() + p.inner(r).
- Stroke weights follow a strict hierarchy derived from (V, H):
    Primary  : V, H            (punctuation, brackets, slashes, large glyphs)
    Medium   : Vm, Hm          (multi-layer symbols: $, %, &, #, currency, math)
    Fine     : Vf, Hf          (enclosed / dense icons: @, ©, ®, ™, ª, º, °, *)
    Math ops : Vop, Hop        (all operators share centerline YM = 480)
- Zero outline offsetting, zero ad-hoc quadratic curves.
"""
import math
import pathops
from fontTools.pens.transformPen import TransformPen

import construct as C
from construct import (
    T, VB, HB, K_OUT,
    P, q, rrect, box, poly, band, U, D, I, to_cut, waist, Diag, between, clipT, glyph, ring,
)

YM = 480   # universal vertical centerline for dashes, math operators, arrows, bullets


# ---- geometric transform helpers -----------------------------------------------------

def xform(path, m):
    out = pathops.Path()
    path.draw(TransformPen(out.getPen(), m))
    return out


def shift(path, dx, dy):
    return xform(path, (1, 0, 0, 1, dx, dy))


def flip_x(path, w=None):
    if w is None:
        b = path.bounds
        w = b[0] + b[2]
    return pathops.simplify(xform(path, (-1, 0, 0, 1, w, 0)), clockwise=True)


def rot180(path, w=None, h=None):
    b = path.bounds
    if w is None:
        w = b[0] + b[2]
    if h is None:
        h = b[1] + b[3]
    return pathops.simplify(xform(path, (-1, 0, 0, -1, w, h)), clockwise=True)


def stroke_levels(p):
    """Consistent stroke hierarchy for symbols and icons (never clogs even at Black)."""
    Vm = min(0.76 * p.V, 265)
    Hm = min(0.80 * p.H, 205)
    Vf = min(0.54 * p.V, 185)
    Hf = min(0.58 * p.H, 148)
    Vop = min(0.80 * p.V, 300)                     # operators keep up with the stems at Black
    Hop = min(0.85 * p.H, 235)
    return Vm, Hm, Vf, Hf, Vop, Hop


def sring(p, x0, y0, x1, y1, r, sv, sh, **corners):
    """Clean squircle ring with explicit vertical/horizontal stroke (sv, sh) and matched inner corner."""
    ri = p.inner(r, sv, sh)
    ki = p.ki_for(r, sv, sh)
    return D(rrect(x0, y0, x1, y1, r, **corners), p.ctr(x0 + sv, y0 + sh, x1 - sv, y1 - sh, ri, k=ki, **corners))


def dot_size(p):
    """Square dot width/height matching stem rhythm without vanishing in Thin."""
    w = max(p.V, 70)
    h = max(p.H, 68)
    return w, h


def _comma_shape(p, x0, y0):
    """Square dot with crisp slanted geometric tail (squared techno style)."""
    dw, _ = dot_size(p)
    dh = dw                                             # square dot
    td = 220 + 60 * p.hk                                # tail drop below dot
    # dot from y0..y0+dh, tail descending smoothly from right half to y0-td
    tail = poly([
        (x0 + 0.44 * dw, y0 + 2),
        (x0 + dw, y0 + 2),
        (x0 + 0.44 * dw, y0 - td),
        (x0 - 0.12 * dw, y0 - td),
    ])
    return U(box(x0, y0, x0 + dw, y0 + dh), tail)


def _quote_wedge(p, x0):
    """Straight apostrophe/quote: crisp tapered vertical wedge aligned to cap height."""
    dw, _ = dot_size(p)
    h = 470 + 95 * p.hk                                 # target: 565 long at Bold, a slight taper (315 -> 271)
    ins = 0.07 * dw
    return poly([(x0, T), (x0 + dw, T), (x0 + dw - ins, T - h), (x0 + ins, T - h)])


# ======================================================================================
# BATCH 1: Punctuation, Quotes, Brackets, Slashes, and Core Symbols (! ? $ % @ & #)
# ======================================================================================

# ---- Dots & stops --------------------------------------------------------------------

@glyph("period", lsb=64, rsb=64)
def _period(p):
    dw, _ = dot_size(p)
    return box(0, 0, dw, dw)


@glyph("periodcentered", lsb=64, rsb=64)
def _periodcentered(p):
    dw, _ = dot_size(p)
    return box(0, YM - dw / 2, dw, YM + dw / 2)


@glyph("bullet", lsb=70, rsb=70)
def _bullet(p):
    sz = 180 + 340 * p.hk                               # 238 (Thin) .. 520 (Bold)
    r = (0.38 * sz, 0.38 * sz)
    return rrect(0, YM - sz / 2, sz, YM + sz / 2, r)


@glyph("colon", lsb=64, rsb=64)
def _colon(p):
    dw, _ = dot_size(p)
    top = max(760, 2.35 * dw)
    return U(box(0, 0, dw, dw), box(0, top - dw, dw, top))


@glyph("comma", lsb=64, rsb=64)
def _comma(p):
    return _comma_shape(p, 0, 0)


@glyph("semicolon", lsb=64, rsb=64)
def _semicolon(p):
    dw, _ = dot_size(p)
    top = max(760, 2.35 * dw)
    return U(_comma_shape(p, 0, 0), box(0, top - dw, dw, top))


@glyph("ellipsis", lsb=64, rsb=64)
def _ellipsis(p):
    dw, _ = dot_size(p)
    gap = max(0.85 * dw, 140)
    return U(box(0, 0, dw, dw), box(dw + gap, 0, 2 * dw + gap, dw), box(2 * (dw + gap), 0, 3 * dw + 2 * gap, dw))


# ---- Quotes --------------------------------------------------------------------------

@glyph("quotesingle", lsb=55, rsb=55)
def _quotesingle(p):
    return _quote_wedge(p, 0)


@glyph("quotedbl", lsb=55, rsb=55)
def _quotedbl(p):
    dw, _ = dot_size(p)
    gap = max(0.28 * dw, 60)                            # target: 88 between the two marks
    return U(_quote_wedge(p, 0), _quote_wedge(p, dw + gap))


@glyph("quoteright", lsb=55, rsb=55)
def _quoteright(p):
    dw, _ = dot_size(p)
    return _comma_shape(p, 0, T - dw)


@glyph("quotedblright", lsb=55, rsb=55)
def _quotedblright(p):
    dw, _ = dot_size(p)
    gap = max(0.45 * dw, 115)
    step = dw + gap
    return U(_comma_shape(p, 0, T - dw), _comma_shape(p, step, T - dw))


@glyph("quoteleft", lsb=55, rsb=55)
def _quoteleft(p):
    g = _quoteright(p)
    b = g.bounds
    return rot180(g, b[0] + b[2], T + b[1])


@glyph("quotedblleft", lsb=55, rsb=55)
def _quotedblleft(p):
    g = _quotedblright(p)
    b = g.bounds
    return rot180(g, b[0] + b[2], T + b[1])


@glyph("quotesinglbase", lsb=64, rsb=64)
def _quotesinglbase(p):
    return _comma_shape(p, 0, 0)


@glyph("quotedblbase", lsb=64, rsb=64)
def _quotedblbase(p):
    dw, _ = dot_size(p)
    gap = max(0.45 * dw, 115)
    step = dw + gap
    return U(_comma_shape(p, 0, 0), _comma_shape(p, step, 0))


# ---- Exclamation & Question ----------------------------------------------------------

@glyph("exclam", lsb=70, rsb=70)
def _exclam(p):
    dw, dh = dot_size(p)
    dot_h = min(dw, 290)
    gap = max(125, 0.50 * p.H)
    stem_y0 = dot_h + gap
    # slight upward taper matching bold display exclamation marks (wider at top, clean at stem bottom)
    bot_w = p.V * 0.88
    ins = (p.V - bot_w) / 2
    stem = poly([(ins, stem_y0), (0, T), (p.V, T), (p.V - ins, stem_y0)])
    return U(box(0, 0, p.V, dot_h), stem)


@glyph("exclamdown", lsb=70, rsb=70)
def _exclamdown(p):
    return shift(rot180(_exclam(p)), 0, -240)


@glyph("question", lsb=55, rsb=55)
def _question(p):
    # Balanced open-counter squircle question mark (sleeker stroke & taller aperture, synced with ¿)
    W = 1020
    sv = min(p.V * 0.84, 300)
    sh_top = min(p.H * 0.84, 228)
    sh_mid = min(p.H * 0.74, 200)
    dot_h = min(max(sv * 0.94, 48), 245)
    gap = max(100, min(0.42 * p.H, 118))
    y_stem = dot_h + gap                                # bottom of the vertical stem above the dot
    sx0 = 460 - sv / 2                                  # stem left edge (optically centred under arch)
    sx1 = sx0 + sv
    m0 = max(y_stem + 68, 390 + 22 * p.hk)              # bottom of middle bar (open upper counter + crisp neck)
    m1 = m0 + sh_mid                                    # top of middle bar
    r_up = (280, 225)
    ri_up = p.inner(r_up, sv, sh_top)
    ki_up = p.ki_for(r_up, sv, sh_top)
    cw = max(sv, r_up[0]) + 1
    y_cut = 640
    up = D(
        rrect(0, m0, W, T, r_up, bl=0, tl=to_cut(r_up, T - y_cut)),
        p.ctr(sv, m1, W - sv, T - sh_top, ri_up, k=ki_up, bl=0, tl=to_cut(ri_up, T - sh_top - y_cut)),
        box(-1, m0, cw, y_cut),
    )
    # Elbow joins cleanly into both outer br tangent (x_out) and inner br tangent (x_in) with 0 broken arcs
    x_out = W - r_up[0]
    x_in = min(x_out, W - sv - ri_up[0])
    r_el = (min(175, max(40, x_in - sx0 - 4)), min(180, (m1 - y_stem) * 0.62))
    ri_el = p.inner(r_el, sv, sh_mid)
    ki_el = p.ki_for(r_el, sv, sh_mid)
    ri_el = (min(ri_el[0], max(12, x_out - sx1 - 4)), min(ri_el[1], max(12, m0 - y_stem - 4)))
    elbow = D(
        U(rrect(sx0, y_stem, x_in + 2, m1, 0, tl=r_el), box(sx0, y_stem, x_out, m0)),
        p.ctr(sx1, y_stem - 40, x_out + 2, m0, 0, tl=ri_el, k=ki_el),
    )
    body = U(D(up, box(-1, m0 - 1, x_in, m1)), elbow)
    dot = box(sx0, 0, sx1, dot_h)
    return U(body, dot)


@glyph("questiondown", lsb=55, rsb=55)
def _questiondown(p):
    return shift(rot180(_question(p)), 0, -240)


# ---- Dashes & Underscore -------------------------------------------------------------

@glyph("hyphen", lsb=55, rsb=55)
def _hyphen(p):
    h = p.H * 0.92
    w = 540
    return box(0, YM - h / 2, w, YM + h / 2)


@glyph("endash", lsb=55, rsb=55)
def _endash(p):
    h = p.H * 0.92
    w = 820
    return box(0, YM - h / 2, w, YM + h / 2)


@glyph("emdash", lsb=55, rsb=55)
def _emdash(p):
    h = p.H * 0.92
    w = 1360
    return box(0, YM - h / 2, w, YM + h / 2)


@glyph("underscore", lsb=40, rsb=40)
def _underscore(p):
    h = max(p.H * 0.72, 48)
    w = 1040
    return box(0, -180, w, -180 + h)


# ---- Brackets, Slashes, Bar, Guillemets ----------------------------------------------

@glyph("bracketleft", lsb=64, rsb=45)
def _bracketleft(p):
    W = 500
    sv = p.V * 0.86
    sh = p.H * 0.92
    return U(box(0, 0, sv, T), box(0, 0, W, sh), box(0, T - sh, W, T))


@glyph("bracketright", lsb=45, rsb=64)
def _bracketright(p):
    return flip_x(_bracketleft(p))


@glyph("parenleft", lsb=64, rsb=40)
def _parenleft(p):
    W = 500
    sv = p.V * 0.86
    sh = p.H * 0.92
    r = (350, 350)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    outer = rrect(0, 0, W + 400, T, r, tr=0, br=0)
    inner = p.ctr(sv, sh, W + 400, T - sh, ri, k=ki, tr=0, br=0)
    return I(D(outer, inner), box(0, 0, W, T))


@glyph("parenright", lsb=40, rsb=64)
def _parenright(p):
    return flip_x(_parenleft(p))


@glyph("braceleft", lsb=55, rsb=40)
def _braceleft(p):
    W = 600
    sv = min(p.V * 0.80, 250)
    sh = min(p.H * 0.84, 200)
    nib = 140                                           # middle pointer extends nib units left of stem
    c = T / 2
    r_end = (230, 210)
    ri_end, ki_end = p.inner(r_end, sv, sh), p.ki_for(r_end, sv, sh)
    # Upper & lower arms stop cleanly at y = c ± 130; middle nib curves meet at ONE exact point on y = c
    ry_m = 130
    r_mid = (nib, ry_m)
    ri_mid, ki_mid = p.inner(r_mid, sv, sh), p.ki_for(r_mid, sv, sh)
    up = I(
        D(rrect(nib, c, W + 300, T, 0, tl=r_end), p.ctr(nib + sv, c - 40, W + 300, T - sh, 0, k=ki_end, tl=ri_end)),
        box(nib, c + ry_m, W, T),
    )
    lo = I(
        D(rrect(nib, 0, W + 300, c, 0, bl=r_end), p.ctr(nib + sv, sh, W + 300, c + 40, 0, k=ki_end, bl=ri_end)),
        box(nib, 0, W, c - ry_m),
    )
    # Outer right edges of up_nib/lo_nib curve from (nib+sv, c±ry_m) to (sv, c) meeting at ONE point!
    # Left concave notches curve from (nib, c±(ry_m)) down to (0, c±sh/2) cleanly without crossing!
    up_nib = D(
        rrect(0, c, nib + sv, c + ry_m + 20, 0, br=r_mid),
        p.ctr(-200, c + sh / 2, nib, c + ry_m + 60, 0, k=ki_mid, br=to_cut(ri_mid, ry_m - sh / 2)),
    )
    lo_nib = D(
        rrect(0, c - ry_m - 20, nib + sv, c, 0, tr=r_mid),
        p.ctr(-200, c - ry_m - 60, nib, c - sh / 2, 0, k=ki_mid, tr=to_cut(ri_mid, ry_m - sh / 2)),
    )
    mid = I(U(up_nib, lo_nib), box(0, c - ry_m - 1, nib + sv, c + ry_m + 1))
    return U(up, lo, mid)


@glyph("braceright", lsb=40, rsb=55)
def _braceright(p):
    return flip_x(_braceleft(p))


@glyph("slash", lsb=35, rsb=35)
def _slash(p):
    W = 920
    sv = p.V * 0.88
    s = 0.62                                            # dx/dy
    w_h = sv * math.sqrt(1 + s * s)
    x0 = (W - T * s - w_h) / 2
    return clipT(poly([(x0, 0), (x0 + T * s, T), (x0 + T * s + w_h, T), (x0 + w_h, 0)]), 0, T, -200, W + 200)


@glyph("backslash", lsb=35, rsb=35)
def _backslash(p):
    return flip_x(_slash(p))


@glyph("bar", lsb=80, rsb=80)
def _bar(p):
    sv = p.V * 0.86
    return box(0, -240, sv, T)


def _chevron(p, x0, w, h, sv):
    """Single left-pointing chevron `<` centred vertically at YM."""
    y0, y1 = YM - h / 2, YM + h / 2
    s = (w - sv) / (h / 2)
    wh = sv * math.sqrt(1 + s * s)
    # ensure crisp join at left tip without overshooting
    top = poly([(x0, YM), (x0 + w - wh, y1), (x0 + w, y1), (x0 + wh, YM)])
    bot = poly([(x0, YM), (x0 + wh, YM), (x0 + w, y0), (x0 + w - wh, y0)])
    return I(U(top, bot), box(x0, y0, x0 + w, y1))


@glyph("guillemotleft", lsb=55, rsb=55)
def _guillemotleft(p):
    # the < wedge (flat upright point, upright-cut arms), smaller, two of them overlapping
    w, h = 470, 620
    a = _wedge_less(p, w, h)
    tv = max(min(stroke_levels(p)[4] * 1.2, 300), 52) * h / 840
    g = max(55, 0.5 * tv)                               # clear gap between the two wedges, everywhere
    step = 0.3 * w
    while step < 2 * w and not I(a, shift(a, step - g, 0)).bounds == (0, 0, 0, 0):
        step += 5
    return U(a, shift(a, step, 0))


@glyph("guillemotright", lsb=55, rsb=55)
def _guillemotright(p):
    return flip_x(_guillemotleft(p))


# ---- Priority Core Symbols: $, %, @, #, & -------------------------------------------

@glyph("dollar", lsb=60, rsb=60)
def _dollar(p):
    # Clean, open S with medium stroke + slender vertical bar (a crisp open $)
    Wu, Wl = 1230, 1260
    Vs = min(p.V * 0.80, 260)
    Hs = min(p.H * 0.82, 204)
    m0, m1 = 505 - Hs / 2, 505 + Hs / 2
    r = p.rf
    ri, ki = p.inner(r, Vs, Hs), p.ki_for(r, Vs, Hs)
    cw = max(Vs, r[0]) + 1
    up = D(
        rrect(0, m0, Wu, T, r, br=0, tr=to_cut(r, T - 690)),
        p.ctr(Vs, m1, Wu - Vs, T - Hs, ri, k=ki, br=0, tr=to_cut(ri, T - Hs - 690)),
        box(Wu - cw, m0, Wu + 1, 690),
    )
    lo = D(
        rrect(0, 0, Wl, m1, r, tl=0, bl=to_cut(r, 315)),
        p.ctr(Vs, Hs, Wl - Vs, m0, ri, k=ki, tl=0, bl=to_cut(ri, 315 - Hs)),
        box(-1, 315, cw, m1),
    )
    # Crisp slender vertical bar (0.52 V, capped at 170 so counters stay wide open even in Black)
    bw = max(min(p.V * 0.72, 235), 42)
    cx = Wl / 2
    bar = box(cx - bw / 2, -120, cx + bw / 2, 1110)
    return U(up, lo, bar)


@glyph("percent", lsb=55, rsb=55)
def _percent(p):
    # target %: a squircle ring high on the left, a full-height upright bar, a ring low on the right ("o|o")
    W, rw, rh = 1965, 751, 697
    return U(*_pct_rings(p, [(0, T - rh), (W - rw, 0)], rw, rh), _pct_bar(p, W / 2))


def _pct_rings(p, origins, rw, rh, k=1.0):
    sv = max(min(p.V * 0.82, 270) * k, 40)
    sh = max(min(p.H * 0.88, 220) * k, 36)
    r = (240, 220)
    return [sring(p, x, y, x + rw, y + rh, r, sv, sh) for x, y in origins]


def _pct_bar(p, cx):
    bw = max(min(p.V * 0.82, 270), 40)
    return box(cx - bw / 2, 0, cx + bw / 2, T)


@glyph("at", lsb=55, rsb=55)
def _at(p):
    # Pure squircle @: outer C-frame + concentric inner 'a' bowl + clean bottom-right U-turn (0 broken arcs!)
    W = 1440
    sv = min(p.V * 0.64, 205)
    sh = min(p.H * 0.66, 160)
    r_out = (340, 340)
    ri_out, ki_out = p.inner(r_out, sv, sh), p.ki_for(r_out, sv, sh)
    gap = max(110, 0.30 * p.V)                          # one gap all round the inner bowl: balanced
    y_open = sh + gap                                   # bottom gap = top gap
    x_tail = W - 260
    # Outer C-frame: stops cleanly on right at y_turn = y_open + 160 (well below top-right arc T - 340 = 660)
    y_turn = y_open + 160
    outer = D(
        rrect(0, 0, W, T, r_out, br=0),
        p.ctr(sv, sh, W - sv, T - sh, ri_out, k=ki_out, br=0),
        box(x_tail, -1, W + 1, y_turn),
    )
    # Inner 'a' bowl: crisp concentric squircle inside the frame with generous breathing gap
    gap_x = gap
    gap_y = gap
    ax0 = sv + gap_x
    ax1 = W - sv - gap_x * 0.82
    ay0 = y_open
    ay1 = T - sh - gap_y
    ra = (160, 150)
    ria, kia = p.inner(ra, sv, sh), p.ki_for(ra, sv, sh)
    inner_a = D(
        rrect(ax0, ay0, ax1, ay1, ra, tr=0, br=0),
        p.ctr(ax0 + sv, ay0 + sh, ax1 - sv, ay1 - sh, ria, k=kia, tr=0, br=0),
    )
    # Clean bottom-right turn joining right outer wall down to y_open and across to inner 'a' stem
    r_br = (min(160, (W - ax1 + sv) / 2), min(150, y_turn - ay0))
    ri_br, ki_br = p.inner(r_br, sv, sh), p.ki_for(r_br, sv, sh)
    turn = D(
        rrect(ax1 - sv, ay0, W, y_turn + 60, 0, br=r_br),
        p.ctr(ax1, ay0 + sh, W - sv, y_turn + 80, 0, k=ki_br, br=ri_br),
    )
    return U(outer, inner_a, turn)


@glyph("numbersign", lsb=55, rsb=55)
def _numbersign(p):
    # Two slanted stems + two crisp horizontal bars (zero heavy clog)
    sv = min(p.V * 0.74, 235)
    sh = min(p.H * 0.80, 195)
    W = max(1120, 1120 + 1.6 * (sv - 150))             # widens with the stroke: the counter stays open
    s = 0.14                                            # gentle forward slant dx/dy
    w_h = sv * math.sqrt(1 + s * s)
    x1 = 200
    x2 = W - 230 - w_h - T * s
    st1 = clipT(poly([(x1, 0), (x1 + T * s, T), (x1 + T * s + w_h, T), (x1 + w_h, 0)]), 0, T, 0, W)
    st2 = clipT(poly([(x2, 0), (x2 + T * s, T), (x2 + T * s + w_h, T), (x2 + w_h, 0)]), 0, T, 0, W)
    y_lo, y_hi = 305, 695
    b1 = box(0, y_lo - sh / 2, W - 70, y_lo + sh / 2)
    b2 = box(70, y_hi - sh / 2, W, y_hi + sh / 2)
    return U(st1, st2, b1, b2)


@glyph("ampersand", lsb=56, rsb=18)
def _ampersand(p):
    # Open-head squircle ampersand (open head) + signature sharp baseline-cut (lancip) crossing tail
    sv = min(p.V * 0.80, 300)
    sh = min(p.H * 0.82, 225)
    W = 1440
    Wlo = 1220
    Hlo = 545
    ux0, ux1 = 105, 1130
    y_cut = 655                                         # open upper-right terminal cut
    y_spur = 465                                        # lower-right vertical spur top cut
    # Solve diagonal slope m so centerline runs from upper-left waist (ux0 + sv*0.5, 590) to (W - w_h/2, 0)
    s_diag = (sv + sh) * 0.44
    m = (W - 180 - (ux0 + sv * 0.5)) / 590.0
    for _ in range(3):
        w_h = s_diag * math.hypot(1.0, m)
        m = ((W - w_h / 2) - (ux0 + sv * 0.5)) / 590.0
    w_h = s_diag * math.hypot(1.0, m)
    w_v = w_h / m
    y_top_0 = W / m                                     # diagonal top-edge y at x = 0
    y_top_l = (W - ux0) / m                             # diagonal top-edge y at x = ux0
    # Half-planes cleanly bounded by the diagonal's exact top and bottom edges (0 ledges/threads at any weight)
    diag_above = poly([(0, y_top_0), (W + 200, -200 / m), (W + 200, T + 50), (0, T + 50)])
    diag_below = poly([(0, y_top_0 - w_v), (W - w_h, 0), (W + 200, 0), (W + 200, -200), (0, -200)])
    leg_full = poly([(W - w_h, 0), (ux0, y_top_l - w_v), (ux0, y_top_l), (W, 0)])
    # Upper open hook (C-style head curving smoothly into diagonal on lower-left, 0 broken arcs)
    r_up = (240, 195)
    ri_up, ki_up = p.inner(r_up, sv, sh), p.ki_for(r_up, sv, sh)
    uy0 = 490
    up_outer = rrect(ux0, uy0, ux1, T, r_up, tr=to_cut(r_up, T - y_cut), br=0)
    up_inner = p.ctr(
        ux0 + sv, uy0 - 20, ux1 - sv, T - sh, ri_up, k=ki_up,
        tr=to_cut(ri_up, max(0, T - sh - y_cut)), br=0, bl=0,
    )
    up_right_cut = box(ux1 - sv - 1, uy0 - 20, ux1 + 10, y_cut)
    up = D(up_outer, up_inner, up_right_cut, diag_below)
    # Lower bowl: 0..Wlo, razor-flat baseline + trimmed cleanly along diagonal's top edge + vertical right spur
    r_lo = (255, 215)
    ri_lo, ki_lo = p.inner(r_lo, sv, sh), p.ki_for(r_lo, sv, sh)
    br_x = min(r_lo[0], Wlo - (W - w_h)) if (W - w_h) < Wlo - 90 else r_lo[0]
    lo_outer = rrect(0, 0, Wlo, Hlo, r_lo, tr=0, br=(br_x, r_lo[1]))
    lo_inner = p.ctr(sv, sh, Wlo - sv, Hlo - sh, ri_lo, k=ki_lo, tr=0)
    lo = D(lo_outer, lo_inner, diag_above)
    spur = I(box(Wlo - sv, 0, Wlo, y_spur), shift(diag_above, 0, -5))
    # Clip leg cleanly inside upper head's outer bl curve so left waist stays smooth & curved
    leg = I(leg_full, U(up_outer, box(ux0 + 160, 0, W + 10, T), lo_outer))
    return U(up, lo, spur, leg)


# ======================================================================================
# BATCH 2: Currency, Text Symbols, and Icons (16 glyphs)
# ======================================================================================

@glyph("cent", lsb=64, rsb=61)
def _cent(p):
    # Exact constructed C + slender vertical bar (same bar rule as $)
    c_path = C.G["C"][0](p)
    W = 1263
    bw = max(min(p.V * 0.56, 185), 42)
    cx = W / 2
    return U(c_path, box(cx - bw / 2, -120, cx + bw / 2, 1110))


@glyph("sterling", lsb=55, rsb=55)
def _sterling(p):
    # Clean squircle upper hook + vertical stem + flat base + horizontal crossbar
    W = 1140
    sv = min(p.V * 0.86, 285)
    sh = min(p.H * 0.90, 225)
    r = (300, 250)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    y_cut = 640
    # Upper arch from x=120..W-40, y=420..T, open at bottom and right below y_cut
    ax0, ax1 = 140, W - 40
    cw = max(sv, r[0]) + 1
    arch = D(
        rrect(ax0, 0, ax1, T, r, bl=0, br=0, tr=to_cut(r, T - y_cut)),
        p.ctr(ax0 + sv, -40, ax1 - sv, T - sh, ri, k=ki, bl=0, br=0, tr=to_cut(ri, T - sh - y_cut)),
        box(ax1 - cw, -1, ax1 + 1, y_cut),
    )
    base = box(0, 0, W, sh)
    bar_h = min(p.H * 0.78, 195)
    cross = box(0, 480 - bar_h / 2, 740, 480 + bar_h / 2)
    return U(arch, base, cross)


@glyph("yen", lsb=38, rsb=29)
def _yen(p):
    # Exact constructed Y + two balanced wide horizontal bars (upper bar synced to V-crotch, 1 contour across all 9 weights)
    W, k = 1495, p.V / VB
    cx = W / 2
    sw = p.V * 1.116
    m_bold = ((cx - VB * 1.116 / 2 + 353 / 2) - 420 / 2) / 650
    sc = C.sscale((210 * k, T), (cx - sw / 2 + 176.5 * k, 350), m_bold, k)
    w0, w1 = 353 * sc, 420 * sc
    l = Diag((0 + w1 / 2 * k, T), (cx - sw / 2 + w0 / 2 * k, 350), w1, w0, p.V)
    r = Diag((W - w1 / 2 * k, T), (cx + sw / 2 - w0 / 2 * k, 350), w1, w0, p.V)
    f = lambda y: l.R(y) - r.L(y)
    crotch = 350 + f(350) / (f(350) - f(1350)) * 1000
    y_path = C.G["Y"][0](p)
    bh = min(p.H * 0.80, 205)
    x0 = 135
    b2_y0 = crotch - 0.35 * bh
    b2_y1 = b2_y0 + bh
    b1_y0 = 165 + max(0, (200 - bh) * 0.22)             # crisp stem foot (165..200) below lower bar
    b1_y1 = b1_y0 + bh
    notch = poly([(l.R(T + 50), T + 50), (cx, crotch), (r.L(T + 50), T + 50)])
    b1 = box(x0, b1_y0, W - x0, b1_y1)
    b2 = D(box(x0, b2_y0, W - x0, b2_y1), notch)
    return U(y_path, b1, b2)


@glyph("florin", lsb=40, rsb=40)
def _florin(p):
    # Sleek geometric hooked ƒ (-185..1040) with subtle 6 deg forward lean for authentic function/florin feel
    sv = min(p.V * 0.72, 225)
    sh = min(p.H * 0.76, 185)
    sx = 225
    W = sx + sv + 225
    r = (195, 195)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    top_h = I(
        D(rrect(sx, 420, W + 240, 1040, 0, tl=r), p.ctr(sx + sv, 380, W + 240, 1040 - sh, 0, k=ki, tl=ri)),
        box(sx, 420, W, 1040),
    )
    bot_h = I(
        D(rrect(-240, -185, sx + sv, 480, 0, br=r), p.ctr(-240, -185 + sh, sx, 520, 0, k=ki, br=ri)),
        box(0, -185, sx + sv, 480),
    )
    bar_h = min(p.H * 0.72, 175)
    cross = box(55, 520 - bar_h / 2, W - 55, 520 + bar_h / 2)
    return xform(U(top_h, bot_h, cross), (1, 0, 0.10, 1, 0, 0))


@glyph("asterisk", lsb=55, rsb=55)
def _asterisk(p):
    # Clean 6-arm symmetric star aligned to upper zone (y = 500..1000)
    th = max(min(p.V * 0.66, 215), 36)
    R = max(250, th * 1.45)
    cx, cy = R, T - R
    arms = []
    for deg in (0, 60, 120):
        a = math.radians(deg)
        dx, dy = math.sin(a) * R, math.cos(a) * R
        nx, ny = math.cos(a) * (th / 2), -math.sin(a) * (th / 2)
        arms.append(poly([
            (cx - dx - nx, cy - dy - ny),
            (cx + dx - nx, cy + dy - ny),
            (cx + dx + nx, cy + dy + ny),
            (cx - dx + nx, cy - dy + ny),
        ]))
    return U(*arms)


@glyph("degree", lsb=50, rsb=50)
def _degree(p):
    # Clean squircle ring aligned to cap height
    sv = min(p.V * 0.66, 215)                           # stroke as heavy as the other symbols
    sh = min(p.H * 0.70, 175)
    S = max(460, 2 * sv / 0.66)                         # grows with the stroke so the hole stays open
    r = (S * 0.35, S * 0.35)
    return sring(p, 0, T - S, S, T, r, sv, sh)


@glyph("section", lsb=60, rsb=60)
def _section(p):
    # Two interlocked squircle S-halves with open central oval (-180..1020), 0 broken arcs!
    W = 860
    sv = min(p.V * 0.64, 205)
    sh = min(p.H * 0.64, 160)
    r = (220, 190)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    y0, y1 = -180, T                                    # top flush with the cap line
    # Middle closed squircle loop: y = 210..630; tl & br square so up's left wall & lo's right wall join cleanly
    rm = (200, 175)
    rim, kim = p.inner(rm, sv, sh), p.ki_for(rm, sv, sh)
    mid = D(
        rrect(0, 210, W, 630, rm, tl=0, br=0),
        p.ctr(sv, 210 + sh, W - sv, 630 - sh, rim, k=kim),
    )
    cw = max(sv, r[0]) + 1
    up = D(
        rrect(0, 630 - sh, W, y1, r, br=0, bl=0, tr=to_cut(r, y1 - 800)),
        p.ctr(sv, 630, W - sv, y1 - sh, ri, k=ki, br=0, bl=0, tr=to_cut(ri, y1 - sh - 800)),
        box(W - cw, 630 - sh - 1, W + 1, 800),
    )
    lo = D(
        rrect(0, y0, W, 210 + sh, r, tl=0, tr=0, bl=to_cut(r, 40 - y0)),
        p.ctr(sv, y0 + sh, W - sv, 210, ri, k=ki, tl=0, tr=0, bl=to_cut(ri, 40 - y0 - sh)),
        box(-1, 40, cw, 210 + sh + 1),
    )
    return U(up, mid, lo)


@glyph("paragraph", lsb=60, rsb=60)
def _paragraph(p):
    # Crisp geometric pilcrow (-180..1000): hollow squircle left bowl + double right stems + top bar
    W = 1020
    sv = min(p.V * 0.76, 250)
    sh = min(p.H * 0.80, 200)
    gap = max(110, 0.42 * p.V)
    r = (210, 200)
    x_st2 = W - sv
    x_st1 = x_st2 - gap - sv
    st1 = box(x_st1, -180, x_st1 + sv, T)
    st2 = box(x_st2, -180, x_st2 + sv, T)
    top = box(x_st1, T - sh, W, T)
    bowl = D(
        rrect(0, 360, x_st1 + sv, T, r, tr=0, br=0),
        p.ctr(sv, 360 + sh, x_st1, T - sh, p.inner(r, sv, sh), k=p.ki_for(r, sv, sh), tr=0, br=0),
    )
    return U(bowl, st1, st2, top)


@glyph("dagger", lsb=55, rsb=55)
def _dagger(p):
    W = 760
    sv = min(p.V * 0.72, 225)
    sh = min(p.H * 0.78, 195)
    cx = W / 2
    return U(box(cx - sv / 2, -200, cx + sv / 2, T), box(0, 710 - sh / 2, W, 710 + sh / 2))


def _enclosed_frame(p):
    """Shared Extended squircle frame for © and ® (matches our Extended O/C/R proportions)."""
    sv = min(p.V * 0.62, 200)                           # frame and the small letter share the symbol stroke
    sh = min(p.H * 0.62, 160)
    W = max(1240, 1240 + 2.2 * (sv - 124))              # widens with the stroke so the letter keeps room
    r = (340, 340)
    frame = sring(p, 0, 0, W, T, r, sv, sh)
    return W, sv, sh, frame


@glyph("copyright", lsb=55, rsb=55)
def _copyright(p):
    W, sv, sh, frame = _enclosed_frame(p)
    fv, fh = sv, sh
    sv, sh = 0.8 * sv, 0.8 * sh                          # the small letter a little lighter than its frame
    # Miniature Extended squircle C matching our main C proportion & aperture (0 broken arcs across all 9 weights)
    pad_x = max(110, 0.55 * fv + 50)                    # the letter keeps its proportions as the frame thickens
    pad_y = max(110, 0.55 * fh + 50)
    x0, x1 = fv + pad_x, W - fv - pad_x
    y0, y1 = fh + pad_y, T - fh - pad_y
    rc = (160, 150)
    ric, kic = p.inner(rc, sv, sh), p.ki_for(rc, sv, sh)
    c0, c1 = y0 + (y1 - y0) * 0.37, y0 + (y1 - y0) * 0.63
    c_out = rrect(x0, y0, x1, y1, rc, tr=to_cut(rc, y1 - c1), br=to_cut(rc, c0 - y0))
    c_in = p.ctr(x0 + sv, y0 + sh, x1 - sv, y1 - sh, ric, k=kic, tr=to_cut(ric, max(0, y1 - sh - c1)), br=to_cut(ric, max(0, c0 - y0 - sh)))
    mini_c = D(c_out, c_in, box(x1 - sv, c0, x1 + 1, c1))
    return U(frame, mini_c)


@glyph("registered", lsb=55, rsb=55)
def _registered(p):
    W, sv, sh, frame = _enclosed_frame(p)
    fv, fh = sv, sh
    sv, sh = 0.8 * sv, 0.8 * sh                          # the small letter a little lighter than its frame
    # Exact miniature version of our main R (vertical right leg + waist notch + rounded inner archway!)
    pad_x = max(115, 0.55 * fv + 52)
    pad_y = max(110, 0.55 * fh + 50)
    x0, x1 = fv + pad_x, W - fv - pad_x
    y0, y1 = fh + pad_y, T - fh - pad_y
    rw, rh = x1 - x0, y1 - y0
    k = p.V / VB
    yc = y0 + rh * 0.39
    m0, m1 = yc - sh * 0.48, yc + sh * 0.48
    rr = (min(145, rw * 0.25), min(122, rh * 0.25))
    rir, kir = p.inner(rr, sv, sh), p.ki_for(rr, sv, sh)
    sw_x = (0.62 + 0.38 * k) if k < 1.0 else (0.50 + 0.50 * k)
    wx = rw * 0.135 * sw_x
    wy_u = min(rh * 0.215, max(20, (y1 - yc) - rr[1] - 6))
    wy_l = min(rh * 0.180, max(20, (yc - y0) - 6))
    up = rrect(x0, yc, x1, y1, rr, tl=0, bl=0, br=(wx, wy_u))
    lo = rrect(x0, y0, x1, yc, 0, tr=(wx, wy_l))
    mini_r = D(
        U(up, lo),
        p.ctr(x0 + sv, m1, x1 - sv, y1 - sh, rir, k=kir, tl=0, bl=0),
        p.ctr(x0 + sv, y0 - 10, x1 - sv, m0, rir, k=kir, tl=0, bl=0, br=0),
    )
    return U(frame, mini_r)


@glyph("trademark", lsb=50, rsb=50)
def _trademark(p):
    # Miniature Extended T + M matching our main T (1.22:1) & M (1.63:1) aspect ratios
    y0, y1 = 540, T
    h = y1 - y0
    sv = max(min(p.V * 0.60, 185), 28)
    sh = max(min(p.H * 0.62, 150), 26)
    Wt = 560
    t_g = U(box(0, y1 - sh, Wt, y1), box(Wt / 2 - sv / 2, y0, Wt / 2 + sv / 2, y1))
    gap = 70
    mx0 = Wt + gap
    Wm = 750
    mcx = mx0 + Wm / 2
    # Slope-compensated central V matching our main M
    x_tl = mx0 + sv * 0.72
    x_bl = mcx - sv * 0.34
    s_m = (x_bl - x_tl) / h
    w_d = sv * 0.94 * math.hypot(1.0, s_m)
    a_pts = [(x_tl, y1), (x_bl, y0), (x_bl + w_d, y0), (x_tl + w_d, y1)]
    b_pts = [(mx0 + Wm - (x_tl - mx0) - w_d, y1), (mcx + sv * 0.34 - w_d, y0), (mcx + sv * 0.34, y0), (mx0 + Wm - (x_tl - mx0), y1)]
    hull = poly([(x_tl, y1), (x_bl, y0), (mcx + sv * 0.34, y0), (mx0 + Wm - (x_tl - mx0), y1)])
    v_m = I(U(poly(a_pts), poly(b_pts)), hull)
    m_g = U(box(mx0, y0, mx0 + sv, y1), box(mx0 + Wm - sv, y0, mx0 + Wm, y1), v_m)
    return U(t_g, m_g)


@glyph("ordfeminine", lsb=50, rsb=50)
def _ordfeminine(p):
    # Miniature Extended A (matching main A 1.46:1 proportion) + crisp underline bar (95-unit gap)
    W = 670
    y0, y1 = 540, T
    sv = max(min(p.V * 0.44, 132), 30)
    sh = max(min(p.H * 0.46, 110), 28)
    w_h = sv * 1.18
    cx = W / 2
    l = poly([(0, y0), (cx - w_h * 0.78, y1), (cx + w_h * 0.22, y1), (w_h, y0)])
    r = poly([(W - w_h, y0), (cx - w_h * 0.22, y1), (cx + w_h * 0.78, y1), (W, y0)])
    hull = poly([(0, y0), (cx - w_h * 0.78, y1), (cx + w_h * 0.78, y1), (W, y0)])
    bar = I(hull, box(0, y0 + 115, W, y0 + 115 + sh))
    mini_a = I(U(l, r, bar), hull)
    u_top = y0 - 95
    under = box(30, u_top - sh, W - 30, u_top)
    return U(mini_a, under)


@glyph("ordmasculine", lsb=50, rsb=50)
def _ordmasculine(p):
    # Miniature Extended squircle O (matching main O 1.35:1) + crisp underline bar (exact 95-unit gap)
    W = 640
    y0, y1 = 540, T
    sv = max(min(p.V * 0.44, 132), 30)
    sh = max(min(p.H * 0.46, 110), 28)
    mini_o = sring(p, 0, y0, W, y1, (165, 165), sv, sh)
    u_top = y0 - 95
    under = box(30, u_top - sh, W - 30, u_top)
    return U(mini_o, under)


@glyph("lozenge", lsb=55, rsb=55)
def _lozenge(p):
    # Crisp geometric hollow diamond (0..1000)
    W = 780
    cx, cy = W / 2, T / 2
    sv = min(p.V * 0.62, 185)
    # Normal offset inward for a diamond with half-width cx and half-height cy
    L = math.hypot(cx, cy)
    ix = sv * L / cy
    iy = sv * L / cx
    outer = poly([(cx, T), (W, cy), (cx, 0), (0, cy)])
    inner = poly([(cx, T - iy), (W - ix, cy), (cx, iy), (ix, cy)])
    return D(outer, inner)


@glyph("uni03BC", lsb=60, rsb=55)
def _mu(p):
    # Clean geometric micro sign (µ): straight left stem to -240 + squircle U-bowl (0 broken arcs!)
    W = 1040
    H_u = 780
    sv = min(p.V * 0.84, 270)
    sh = min(p.H * 0.86, 215)
    r = (260, 240)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    u_bowl = D(
        rrect(0, 0, W, H_u, r, tl=0, tr=0, bl=0),
        p.ctr(sv, sh, W - sv, H_u + 40, ri, k=ki, tl=0, tr=0),
    )
    desc = box(0, -240, sv, H_u)
    return U(u_bowl, desc)


# ======================================================================================
# BATCH 3: Math Operators & Technical Symbols (20 glyphs, unified centerline YM = 480)
# ======================================================================================

def _wave(p, x0, yc, w, amp, sh):
    """Clean geometric tilde/wave built from two straight-joined opposing strokes (zero jagged curves).
    Uses a crisp 3-segment slanted geometric wave in a squared techno style."""
    # 4 spine points: left rises to peak at 0.28*w, descends to valley at 0.72*w, rises to right
    # Built as clean polygonal stroke with vertical thickness sh (sharp vertical end-cuts!)
    x1, x2, x3 = x0 + 0.30 * w, x0 + 0.70 * w, x0 + w
    y_l, y_hi, y_lo, y_r = yc - amp * 0.30, yc + amp, yc - amp, yc + amp * 0.30
    top = [(x0, y_l + sh / 2), (x1, y_hi + sh / 2), (x2, y_lo + sh / 2), (x3, y_r + sh / 2)]
    bot = [(x3, y_r - sh / 2), (x2, y_lo - sh / 2), (x1, y_hi - sh / 2), (x0, y_l - sh / 2)]
    return poly(top + bot)


@glyph("plus", lsb=55, rsb=55)
def _plus(p):
    _, _, _, _, Vop, Hop = stroke_levels(p)
    W = 860
    cx = W / 2
    return U(box(0, YM - Hop / 2, W, YM + Hop / 2), box(cx - Vop / 2, YM - W / 2, cx + Vop / 2, YM + W / 2))


@glyph("equal", lsb=55, rsb=55)
def _equal(p):
    _, _, _, _, _, Hop = stroke_levels(p)
    W = 860
    sep = max(Hop * 1.15, 195)
    return U(box(0, YM + sep - Hop / 2, W, YM + sep + Hop / 2), box(0, YM - sep - Hop / 2, W, YM - sep + Hop / 2))


@glyph("notequal", lsb=55, rsb=55)
def _notequal(p):
    _, _, _, _, Vop, _ = stroke_levels(p)
    W = 860
    eq = _equal(p)
    sv = min(Vop * 0.66, 162)
    s = 0.42
    w_h = sv * math.sqrt(1 + s * s)
    h = 900
    y0, y1 = YM - h / 2, YM + h / 2
    cx = W / 2
    x_bot = cx - (h / 2) * s - w_h / 2
    sl = poly([(x_bot, y0), (x_bot + h * s, y1), (x_bot + h * s + w_h, y1), (x_bot + w_h, y0)])
    return U(eq, sl)


@glyph("uni00B5", lsb=60, rsb=55)
def _mu_sign(p):
    """U+00B5 Micro Sign (µ): authentic squircle cup (0..780) + straight right stem + left descender (-215..780)."""
    W = 1040
    H_mu = 780
    sv = min(p.V * 0.80, 265)
    sh = min(p.H * 0.84, 205)
    r = (235, 225)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    cup = D(
        rrect(0, 0, W, H_mu, r, tl=0, tr=0, br=0),
        p.ctr(sv, sh, W - sv, H_mu + 40, ri, k=ki, tl=0, tr=0),
    )
    desc = box(0, -215, sv, H_mu)
    return U(cup, desc)


@glyph("multiply", lsb=55, rsb=55)
def _multiply(p):
    # Clean X-style multiplication sign centred at YM: crisp horizontal flat tips (no clipped side bevels!)
    _, _, _, _, Vop, _ = stroke_levels(p)
    W = 860                                             # matches +, -, =, ÷ width
    h = 620                                             # extended X-like aspect ratio centred at YM
    y0, y1 = YM - h / 2, YM + h / 2
    sv = min(Vop * 0.86, 215)
    # Solve exact horizontal width w_h so diagonal runs cleanly from (0..w_h, y0) to (W-w_h..W, y1)
    # with perpendicular stroke thickness == sv
    w_h = sv * 1.38
    for _ in range(5):
        s = (W - w_h) / h
        w_h = min(W * 0.46, sv * math.sqrt(1 + s * s))
    a1 = poly([(0, y0), (W - w_h, y1), (W, y1), (w_h, y0)])
    a2 = flip_x(a1, W)
    return U(a1, a2)


@glyph("divide", lsb=55, rsb=55)
def _divide(p):
    _, _, _, _, Vop, Hop = stroke_levels(p)
    W = 860
    cx = W / 2
    dsz = max(min(Vop * 0.92, 225), 68)
    gap = max(Hop * 0.68, 125)
    bar = box(0, YM - Hop / 2, W, YM + Hop / 2)
    d_top = box(cx - dsz / 2, YM + Hop / 2 + gap, cx + dsz / 2, YM + Hop / 2 + gap + dsz)
    d_bot = box(cx - dsz / 2, YM - Hop / 2 - gap - dsz, cx + dsz / 2, YM - Hop / 2 - gap)
    return U(bar, d_top, d_bot)


@glyph("plusminus", lsb=55, rsb=55)
def _plusminus(p):
    _, _, _, _, Vop, Hop = stroke_levels(p)
    W = 860
    cx = W / 2
    # Plus sits above, minus bar cleanly at baseline y = 0..Hop
    h_plus = 660
    yp = 100 + Hop + 110 + h_plus / 2
    yp = min(yp, T - h_plus / 2)
    plus_g = U(box(0, yp - Hop / 2, W, yp + Hop / 2), box(cx - Vop / 2, yp - h_plus / 2, cx + Vop / 2, yp + h_plus / 2))
    minus_g = box(0, 0, W, Hop)
    return U(plus_g, minus_g)


@glyph("less", lsb=55, rsb=55)
def _less(p):
    return _wedge_less(p, 714, 840)


def _wedge_less(p, w, h, yc=YM):
    """target <: a heavy wedge, its point cut flat (an upright end 1.1 x the arm) and the arms' ends cut upright.
    Arms tv tall (298 at Bold); the notch between them reaches 0.68 tv from the flat point."""
    _, _, _, _, Vop, _ = stroke_levels(p)
    tv = max(min(Vop * 1.2, 300), 52) * min(1.0, h / 840)    # smaller wedges (≤ ≥) scale their arms
    tip = 1.1 * tv
    y0, y1 = yc - h / 2, yc + h / 2
    ax = 0.68 * tv
    return poly([(w, y0), (0, yc - tip / 2), (0, yc + tip / 2), (w, y1), (w, y1 - tv * 0.98),
                 (ax, yc), (w, y0 + tv * 1.02)])


@glyph("greater", lsb=55, rsb=55)
def _greater(p):
    return flip_x(_less(p))


@glyph("lessequal", lsb=55, rsb=55)
def _lessequal(p):
    _, _, _, _, Vop, Hop = stroke_levels(p)
    W = 820
    h_chev = 620
    # Consistent vertical gap above the bottom bar (matches ± rhythm across all weights)
    gap = max(125, 0.62 * Hop)
    y_bot = Hop + gap
    chev = shift(_wedge_less(p, W, h_chev), 0, y_bot - (YM - h_chev / 2))
    bar = box(0, 0, W, Hop)
    return U(chev, bar)


@glyph("greaterequal", lsb=55, rsb=55)
def _greaterequal(p):
    return flip_x(_lessequal(p))


@glyph("logicalnot", lsb=55, rsb=55)
def _logicalnot(p):
    _, _, _, _, Vop, Hop = stroke_levels(p)
    W = 920
    y_top = YM + 150
    y_bot = YM - 210
    return U(box(0, y_top - Hop, W, y_top), box(W - Vop, y_bot, W, y_top))


@glyph("asciitilde", lsb=55, rsb=55)
def _asciitilde(p):
    _, _, _, _, _, Hop = stroke_levels(p)
    return _wave(p, 0, YM, 860, 105, min(Hop * 0.90, 185))


@glyph("approxequal", lsb=55, rsb=55)
def _approxequal(p):
    _, _, _, _, _, Hop = stroke_levels(p)
    sh = min(Hop * 0.82, 165)
    sep = max(sh * 1.05, 165)
    return U(_wave(p, 0, YM + sep, 880, 75, sh), _wave(p, 0, YM - sep, 880, 75, sh))


@glyph("asciicircum", lsb=50, rsb=50)
def _asciicircum(p):
    # Clean geometric caret aligned to upper zone (y = 540..1000)
    W = 760
    y0, y1 = 540, T
    sv = min(p.V * 0.72, 220)
    cx = W / 2
    w_h = sv * 1.18
    l = poly([(0, y0), (cx - w_h * 0.5, y1), (cx + w_h * 0.5, y1), (w_h, y0)])
    r = flip_x(l, W)
    hull = poly([(0, y0), (cx - w_h * 0.5, y1), (cx + w_h * 0.5, y1), (W, y0)])
    return I(U(l, r), hull)


@glyph("infinity", lsb=55, rsb=55)
def _infinity(p):
    # Two clean squircle loops meeting symmetrically at center x = W/2
    W = 1320
    h = 560
    y0, y1 = YM - h / 2, YM + h / 2
    sv = min(p.V * 0.64, 195)
    sh = min(p.H * 0.68, 162)
    r = (210, 210)
    # Overlap the two rings by sv at center so they share one clean central vertical pillar!
    mid_x = W / 2
    left_loop = sring(p, 0, y0, mid_x + sv / 2, y1, r, sv, sh)
    right_loop = sring(p, mid_x - sv / 2, y0, W, y1, r, sv, sh)
    return U(left_loop, right_loop)


@glyph("integral", lsb=45, rsb=45)
def _integral(p):
    # Sleek tall geometric integral ∫ (-185..1085) with subtle 7 deg forward lean
    sv = min(p.V * 0.64, 195)
    sh = min(p.H * 0.68, 165)
    sx = 175
    W = sx + sv + 175
    r = (165, 175)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    top_h = I(
        D(rrect(sx, 400, W + 220, 1085, 0, tl=r), p.ctr(sx + sv, 360, W + 220, 1085 - sh, 0, k=ki, tl=ri)),
        box(sx, 400, W, 1085),
    )
    bot_h = I(
        D(rrect(-220, -185, sx + sv, 460, 0, br=r), p.ctr(-220, -185 + sh, sx, 500, 0, k=ki, br=ri)),
        box(0, -185, sx + sv, 460),
    )
    return xform(U(top_h, bot_h), (1, 0, 0.12, 1, 0, 0))


@glyph("partialdiff", lsb=55, rsb=55)
def _partialdiff(p):
    # Authentic geometric ∂: compact lower squircle loop + higher inset curved top arch (unmistakably ∂, never 'a')
    W = 1020
    sv = min(p.V * 0.72, 228)
    sh = min(p.H * 0.76, 185)
    m0 = 405
    m1 = m0 + sh
    r_lo = (265, 225)
    ri_lo, ki_lo = p.inner(r_lo, sv, sh), p.ki_for(r_lo, sv, sh)
    r_up = (310, 310)
    ri_up, ki_up = p.inner(r_up, sv, sh), p.ki_for(r_up, sv, sh)
    lo = D(rrect(0, 0, W, m1, r_lo, tr=0), p.ctr(sv, sh, W - sv, m0, ri_lo, k=ki_lo))
    # Upper arch starts inset on the left (x = 135) with an open curved upper-left tip -> true ∂ silhouette!
    x_tip = 135
    up = I(
        D(
            rrect(x_tip - 240, m0, W, T, r_up, bl=0, br=0, tl=0),
            p.ctr(x_tip - 240, m1, W - sv, T - sh, ri_up, k=ki_up, bl=0, br=0, tl=0),
        ),
        box(x_tip, m0, W, T),
    )
    return xform(U(lo, up), (1, 0, 0.06, 1, 0, 0))


@glyph("radical", lsb=40, rsb=40)
def _radical(p):
    # square root: tick, down stroke, long up stroke; every end cut horizontal, the whole sign
    # on the baseline and the cap line like the capitals around it
    W = 980
    y_bot, y_top = 0, T
    sv = min(p.V * 0.84, 290)
    sh = min(p.H * 0.86, 220)
    vx = 410
    hx = 240
    tick = box(0, 420 - sh, hx, 420)
    w_d = sv * 1.15
    down = clipT(poly([(hx - w_d, 420), (hx, 420), (vx + w_d * 0.45, y_bot), (vx - w_d * 0.55, y_bot)]), y_bot, 420, 0, W)
    s_up = (W - vx) / (y_top - y_bot)
    w_u = sv * math.sqrt(1 + s_up * s_up)
    up = clipT(poly([(vx - w_u * 0.45, y_bot), (vx + w_u * 0.55, y_bot), (W, y_top), (W - w_u, y_top)]), y_bot, y_top, 0, W)
    return U(tick, down, up)


@glyph("summation", lsb=55, rsb=55)
def _summation(p):
    # Clean geometric Sigma (0..1000): top/bottom bars + crisp central '>' meeting bars without notches
    W = 1080
    sv = min(p.V * 0.84, 270)
    sh = min(p.H * 0.90, 222)
    y_mid = T / 2
    cx = 560                                            # right edge of central '>' tip
    top = box(0, T - sh, W, T)
    bot = box(0, 0, W, sh)
    w_h = sv * 1.25
    # Left edges hit (0, T - sh) and (0, sh) cleanly so zero notch appears even at Thin!
    y_hi, y_lo = T - sh, sh
    s = (cx - w_h) / (y_hi - y_mid)                     # slope dx/dy from (0, y_hi) to (cx - w_h, y_mid)
    x_up = lambda y: (y_hi - y) * s
    x_lo = lambda y: (y - y_lo) * s
    d_up = poly([(x_up(T - sh / 2), T - sh / 2), (x_up(T - sh / 2) + w_h, T - sh / 2),
                 (cx, y_mid), (cx - w_h, y_mid)])
    d_lo = poly([(cx - w_h, y_mid), (cx, y_mid),
                 (x_lo(sh / 2) + w_h, sh / 2), (x_lo(sh / 2), sh / 2)])
    return U(top, bot, clipT(U(d_up, d_lo), sh / 2, T - sh / 2, 0, W))


@glyph("product", lsb=55, rsb=55)
def _product(p):
    """U+220F N-Ary Product (∏): clean geometric sans-serif (zero serif overhang), matching ∑ height & weight."""
    W = 1060
    sv = min(p.V * 0.84, 275)
    sh = min(p.H * 0.88, 220)
    return U(box(0, T - sh, W, T), box(0, 0, sv, T), box(W - sv, 0, W, T))


@glyph("pi", lsb=45, rsb=40)
def _pi_symbol(p):
    """U+03C0 Mathematical / Greek small Pi (π): clean straight left leg + smooth squircle right foot."""
    W = 1140
    H_pi = 780
    sv = min(p.V * 0.78, 248)
    sh = min(p.H * 0.80, 195)
    sh_foot = min(p.H * 0.68, 162)
    top = box(0, H_pi - sh, W, H_pi)
    # Clean straight vertical left leg (authentic geometric sans π, zero stubby boot!)
    x_l = 175
    left_leg = box(x_l, 0, x_l + sv, H_pi)
    # Smooth squircle right leg curving cleanly outward to the right at baseline
    x_r = W - 255 - sv
    r_r = (210, 235)
    ri_r, ki_r = p.inner(r_r, sv, sh_foot), p.ki_for(r_r, sv, sh_foot)
    right_leg = clipT(
        D(
            rrect(x_r, 0, W + 40, H_pi + 40, r_r, tl=0, tr=0, br=0),
            p.ctr(x_r + sv, sh_foot, W + 80, H_pi + 60, ri_r, k=ki_r, tl=0, tr=0, br=0),
        ),
        0, H_pi, x_r, W - 20,
    )
    return U(top, left_leg, right_leg)


# ======================================================================================
# BATCH 4: Extra Latin / Greek Letters (7) and Combining Diacritic Marks (7)
# ======================================================================================

@glyph("Oslash", lsb=64, rsb=63)
def _Oslash(p):
    # Exact constructed O + crisp diagonal slash extending cleanly past top & bottom
    o_path = C.G["O"][0](p)
    W = 1364
    sv = min(p.V * 0.62, 200)
    y0, y1 = -110, 1110
    s = (W - 220) / (y1 - y0)
    w_h = sv * math.sqrt(1 + s * s)
    cx = W / 2
    x_bot = cx - (T / 2 - y0) * s - w_h / 2
    x_top = cx + (y1 - T / 2) * s - w_h / 2
    slash = poly([(x_bot, y0), (x_top, y1), (x_top + w_h, y1), (x_bot + w_h, y0)])
    return U(o_path, slash)


@glyph("Lslash", lsb=45, rsb=30)
def _Lslash(p):
    # Exact constructed L + crisp slanted bar across the stem
    l_path = C.G["L"][0](p)
    sh = min(p.H * 0.72, 175)
    # Slanted bar rising from (-120, 420) to (p.V + 240, 620)
    x0, x1 = -120, p.V + 230
    y0, y1 = 430, 610
    bar = poly([(x0, y0 - sh / 2), (x0, y0 + sh / 2), (x1, y1 + sh / 2), (x1, y1 - sh / 2)])
    return U(l_path, bar)


@glyph("AE", lsb=37, rsb=65)
def _AE(p):
    # Constructed A fused seamlessly into constructed E (shared central stem at x_e)
    k = p.V / VB
    x_e = 990                                           # left edge of E's stem (shared with A's right side)
    We = 940                                            # width of E part
    # Left diagonal of A running from (0, 0) up to (x_e, T)
    l = Diag((0 + 170 * k, 0), (x_e + 170 * k, T), 340, 340, p.V)
    # Clip A's left leg so it stops cleanly inside E's vertical stem [x_e, x_e + p.V]
    a_leg = clipT(l.path(), 0, T, 0, x_e + p.V)
    a_hull = poly([(l.L(0), 0), (l.L(T), T), (x_e + p.V, T), (x_e + p.V, 0)])
    a_bar = I(a_hull, box(0, 290 - p.hm / 2, x_e + p.V, 290 + p.hm / 2))
    # E part starting at x_e
    e_stem = box(x_e, 0, x_e + p.V, T)
    e_top = box(x_e, T - p.H, x_e + We - 10, T)
    e_mid = box(x_e, 505 - p.hm / 2, x_e + We - 45, 505 + p.hm / 2)
    e_bot = box(x_e, 0, x_e + We, p.H)
    return U(a_leg, a_bar, e_stem, e_top, e_mid, e_bot)


@glyph("OE", lsb=64, rsb=65)
def _OE(p):
    # Constructed O left half fused seamlessly into constructed E (shared central stem at x_e)
    x_e = 1010                                          # left edge of shared central stem
    We = 940                                            # width of E part
    # Left O-half: rounded left corners (p.ro), square right corners fusing into central stem
    o_half = D(
        rrect(0, 0, x_e + p.V, T, p.ro, tr=0, br=0),
        p.ctr(p.V, p.H, x_e, T - p.H, p.ri, tr=0, br=0),
    )
    e_top = box(x_e, T - p.H, x_e + We - 10, T)
    e_mid = box(x_e, 505 - p.hm / 2, x_e + We - 45, 505 + p.hm / 2)
    e_bot = box(x_e, 0, x_e + We, p.H)
    return U(o_half, e_top, e_mid, e_bot)


@glyph("uni1E9E", lsb=64, rsb=58)
def _Eszett(p):
    # Capital sharp S (ẞ / U+00DF in caps-only): crisp geometric left stem + top squircle arch
    # + clean waist into lower B-style bowl (zero blobby offset!)
    W = 1280
    Wu = 1200
    k, c = p.V / VB, 520
    m0, m1 = c - 97 * p.hk, c + 97 * p.hk
    # Left vertical stem + upper squircle hood (open on lower-left? No, solid stem on left!)
    # Upper hood: left-top rounded (p.ro), right-top rounded (p.rb), waist into lower bowl
    up = rrect(0, c, Wu, T, p.rb, tl=p.ro, bl=0, br=waist(Wu - 1060, 165, k))
    lo = rrect(0, 0, W, c, p.rb, tl=0, bl=0, tr=waist(W - 1060, 210, k))
    # Inner counters: upper bowl open to bottom-left stem? Classic German ẞ has stem on left,
    # continuous open counter on lower-left OR two counters separated by middle spur, open at bottom-left!
    # Cleanest, most legible geometric ẞ: stem on left, open lower-left foot (box cut at x=V..560, y=0..H)!
    body = D(
        U(up, lo),
        p.ctr(p.V, m1, Wu - p.V, T - p.H * 0.94, p.ri_b, tl=p.ri, bl=0),
        p.ctr(p.V, p.H * 0.94, W - p.V, m0, p.ri_b, tl=0, bl=0),
        box(p.V - 1, -1, 560, p.H * 0.94 + 1),          # open bottom-left notch distinguishes ẞ from B!
        box(p.V - 1, m0 - 1, 560, m1 + 1),              # open middle-left into stem!
    )
    return U(body, box(0, 0, p.V, T - p.ro[1] + 20))


@glyph("uni03A9", lsb=55, rsb=55)
def _Omega(p):
    # Clean geometric Greek Omega (Ω): squircle arch meeting flat baseline feet at exact tangent (0 broken arcs!)
    W = 1320
    sv = min(p.V * 0.92, 295)
    sh = min(p.H * 0.94, 235)
    fw = 430
    ax0, ax1 = 50, W - 50
    gap = max(220, W - 2 * fw)
    gx0, gx1 = (W - gap) / 2, (W + gap) / 2
    r_top = (320, 320)
    r_bot = (min(260, gx0 - ax0), 260)
    ri_top, ki_top = p.inner(r_top, sv, sh), p.ki_for(r_top, sv, sh)
    ri_b = p.inner(r_bot, sv, sh)
    # Clamp inner bottom radius x so it ends strictly before gx0 (never nicked by the central cut!)
    ri_bot = (min(ri_b[0], max(0.0, gx0 - (ax0 + sv) - 2)), ri_b[1])
    y_bot = sh
    arch = D(
        rrect(ax0, y_bot, ax1, T, r_top, bl=r_bot, br=r_bot),
        p.ctr(ax0 + sv, y_bot + sh * 0.85, ax1 - sv, T - sh, ri_top, k=ki_top, bl=ri_bot, br=ri_bot),
        box(gx0, y_bot - 1, gx1, y_bot + sh * 0.85 + 1),
    )
    foot_l = U(box(0, 0, gx0, y_bot), box(ax0 + r_bot[0], 0, gx0, y_bot + sh * 0.85))
    foot_r = U(box(gx1, 0, W, y_bot), box(gx1, 0, ax1 - r_bot[0], y_bot + sh * 0.85))
    return U(arch, foot_l, foot_r)


@glyph("uni2206", lsb=45, rsb=45)
def _Delta(p):
    # Crisp geometric Increment / Delta triangle (0..1000)
    W = 1220
    k = p.V / VB
    l = Diag((0 + 165 * k, 0), (W / 2 - 46 * k, T), 330, 330, p.V)
    r = Diag((W - 165 * k, 0), (W / 2 + 46 * k, T), 330, 330, p.V)
    hull = between(l, r, 0, T)
    apex = I(hull, box(-200, T - 215 * p.hk, W + 200, T))
    base = I(hull, box(-200, 0, W + 200, p.H * 0.94))
    return clipT(U(l.path(), r.path(), apex, base), 0, T, 0, W)


# ---- Combining Diacritic Marks (7 marks, drawn in cap=1000 units at clean anchor y) --
# Note: in Michroma composites, upper marks receive a component y-offset of +384 (250 design units)
# except gravecomb which gets +444 (289 design units). So in the mark's own coordinates:
#   y_mark = CAP_LINE + gap - comp_y_offset
#   For +384 (+250 design units): y_base = 1000 + 100 - 250 = 850 (sits cleanly 100 units above Cap!)
#   For gravecomb (+444 = +289 design units): y_base = 1000 + 100 - 289 = 811!
#   For cedilla (comp_y = 0): sits directly below baseline y = -230..0!

def _accent_stroke(p):
    return max(min(p.V * 0.60, 185), 42)


def _acute_widths(p, w):
    """Acute/grave wedge: foot width wb, top width wt = 4/3 wb (target Bold 247 / 329 of a 415 x 232 mark)."""
    wb = min(w * 0.595, _accent_stroke(p) * 1.335)
    return wb, wb * 4 / 3


@glyph("acutecomb", lsb=0, rsb=0)
def _acutecomb(p):
    y0 = 820                                            # snug +70 above CAP (matches the target's +69)
    w, h = 415, 232
    wb, wt = _acute_widths(p, w)                       # target: a wedge flaring upward (247 -> 329 at Bold)
    return poly([(0, y0), (w - wt, y0 + h), (w, y0 + h), (wb, y0)])


@glyph("gravecomb", lsb=0, rsb=0)
def _gravecomb(p):
    y0 = 781                                            # -39 lower because Michroma *grave composites add +444 vs +384
    w, h = 415, 232
    wb, wt = _acute_widths(p, w)                       # the acute mirrored
    return poly([(0, y0 + h), (wt, y0 + h), (w, y0), (w - wb, y0)])


@glyph("uni0302", lsb=0, rsb=0)
def _circumflexcomb(p):
    # target: a flat-topped hat: outer trapezoid (550 x 163, roof inset 68), a pointed notch cut up from the
    # base between the two feet. Feet wb (197 at Bold), roof over the notch t (66 at Bold).
    y0 = 820
    w, h, inset = 550, 163, 68
    wb = min(w * 0.36, _accent_stroke(p) * 1.065)
    t = max(0.335 * wb, 30)
    cx = w / 2
    yt = h - t
    hw = max(0.0, cx - wb - 0.81 * yt)                 # the notch's sides rise at the target slope; at Bold they
    hat = poly([(0, y0), (inset, y0 + h), (w - inset, y0 + h), (w, y0)])   # meet in a point, lighter
    if hw < 8:                                         # weights keep a flat roof t thick
        notch = poly([(wb, y0 - 1), (cx, y0 + yt), (w - wb, y0 - 1)])
    else:
        notch = poly([(wb, y0 - 1), (cx - hw, y0 + yt), (cx + hw, y0 + yt), (w - wb, y0 - 1)])
    return D(hat, notch)


@glyph("tildecomb", lsb=0, rsb=0)
def _tildecomb(p):
    y0 = 836                                            # snug ~70 above CAP, compact Extended width
    w, h = 516, 229                                     # target tilde box 516 x 229
    sh = max(min(p.H * 0.6, 140), 38)
    amp = max(44, (h - sh) / 2 - 4)
    return _wave(p, 0, y0 + h / 2 - 12, w, amp, sh)


@glyph("uni0308", lsb=0, rsb=0)
def _dieresiscomb(p):
    # Tight target proportions: snug +70 above CAP, compact ~88 dot gap, sleek horizontal blocks
    y0 = 820
    dw = max(min(p.V * 0.64, 198), 64)
    dh = max(min(p.V * 0.59, 184), 60)
    gap = max(84, 0.45 * dw)
    return U(box(0, y0, dw, y0 + dh), box(dw + gap, y0, 2 * dw + gap, y0 + dh))


@glyph("uni030A", lsb=0, rsb=0)
def _ringcomb(p):
    y0 = 820                                            # +70 above CAP, the same mark line as every top accent
    S = 296                                             # target ring: 294 across, stroke ~102 all round
    sv = max(min(p.V * 0.33, 103), 32)
    sh = max(min(p.H * 0.42, 103), 30)
    return sring(p, 0, y0, S, y0 + S, (110, 110), sv, sh)


@glyph("uni0327", lsb=0, rsb=0)
def _cedillacomb(p):
    # target cedilla: a wedge hanging from the letter's bottom stroke, pointing down-left. Its foot on the
    # baseline is tw wide (209 at Bold), the tip 335 below; the barb half-way down sticks out to the left.
    # The depth stays, the wedge narrows with the weight (like the acute).
    tw = max(min(p.V * 0.655, 230), 95)                 # never a needle at Thin
    k = tw / 209
    D_ = 335
    return poly([(133 * k, 30), (342 * k, 30), (287 * k, -D_), (0, -169)])


# ======================================================================================
# BATCH 5: Modern Western European, Currency, Math, Superscripts & Fractions (18 glyphs)
# ======================================================================================

@glyph("Euro", lsb=45, rsb=61)
def _Euro(p):
    # Balanced Euro: squircle C with slightly lighter top/bottom bars + airy equally-spaced = crossbars
    W, c0, c1 = 1263, 330, 670
    sv = p.V
    sh = min(p.H * 0.88, 222)
    ri, ki = p.inner(p.ro, sv, sh), p.ki_for(p.ro, sv, sh)
    outer = rrect(0, 0, W, T, p.ro, tr=to_cut(p.ro, T - c1), br=to_cut(p.ro, c0))
    inner = p.ctr(sv, sh, W - sv, T - sh, ri, k=ki, tr=to_cut(ri, T - sh - c1), br=to_cut(ri, c0 - sh))
    c_path = D(outer, inner, box(W - sv - 1, c0, W + 1, c1))
    bh = max(min(p.H * 0.46, 112), 28)
    b_hi = box(-140, 612 - bh / 2, 840, 612 + bh / 2)
    b_lo = box(-140, 388 - bh / 2, 840, 388 + bh / 2)
    return U(c_path, b_hi, b_lo)


@glyph("minus", lsb=55, rsb=55)
def _minus(p):
    _, _, _, _, _, Hop = stroke_levels(p)
    W = 860
    return box(0, YM - Hop / 2, W, YM + Hop / 2)


@glyph("Eth", lsb=45, rsb=59)
def _Eth(p):
    # Exact constructed D + crisp horizontal crossbar cutting through the left stem
    d_path = C.G["D"][0](p)
    bh = min(p.H * 0.74, 182)
    bar = box(-140, 500 - bh / 2, 560, 500 + bh / 2)
    return U(d_path, bar)


@glyph("Thorn", lsb=64, rsb=58)
def _Thorn(p):
    # Vertical stem 0..T + centred squircle bowl (same RB / ri_b rules as P and B)
    W = 1180
    b0, b1 = 190, 810
    bowl = rrect(0, b0, W, b1, p.rb, tl=0, bl=0)
    return D(U(box(0, 0, p.V, T), bowl), p.ctr(p.V, b0 + p.H * 0.94, W - p.V, b1 - p.H * 0.94, p.ri_b, tl=0, bl=0))


@glyph("uni030C", lsb=0, rsb=0)
def _caroncomb(p):
    # Exact 180-deg flip of circumflex (sits at exact same height y=845..1070 above S, Z)
    g = _circumflexcomb(p)
    b = g.bounds
    return rot180(g, b[0] + b[2], b[1] + b[3])


@glyph("guilsinglleft", lsb=55, rsb=55)
def _guilsinglleft(p):
    return _wedge_less(p, 470, 620)


@glyph("guilsinglright", lsb=55, rsb=55)
def _guilsinglright(p):
    return flip_x(_guilsinglleft(p))


@glyph("brokenbar", lsb=80, rsb=80)
def _brokenbar(p):
    sv = p.V * 0.86
    gap = max(170, 0.72 * p.H)
    mid = (T - 240) / 2                                 # vertical centre of -240..1000 = 380
    return U(box(0, -240, sv, mid - gap / 2), box(0, mid + gap / 2, sv, T))


@glyph("daggerdbl", lsb=55, rsb=55)
def _daggerdbl(p):
    W = 760
    sv = min(p.V * 0.70, 220)
    sh = min(p.H * 0.74, 185)
    cx = W / 2
    return U(
        box(cx - sv / 2, -200, cx + sv / 2, T),
        box(0, 710 - sh / 2, W, 710 + sh / 2),
        box(0, 140 - sh / 2, W, 140 + sh / 2),
    )


def _slash_proj(path, s):
    """Exact (min, max) of (x - s*y) over all points on path's outline (samples cubics densely)."""
    from fontTools.pens.recordingPen import RecordingPen
    r = RecordingPen()
    path.draw(r)
    vals = []
    cur = None
    for op, a in r.value:
        if op == "moveTo":
            cur = a[0]
            vals.append(cur[0] - s * cur[1])
        elif op == "lineTo":
            cur = a[0]
            vals.append(cur[0] - s * cur[1])
        elif op == "curveTo":
            p0, p1, p2, p3 = cur, a[0], a[1], a[2]
            for i in range(1, 17):
                t = i / 16
                m = 1 - t
                x = m**3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t**3 * p3[0]
                y = m**3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t**3 * p3[1]
                vals.append(x - s * y)
            cur = p3
    return min(vals), max(vals)


@glyph("perthousand", lsb=55, rsb=55)
def _perthousand(p):
    # The % rule with a second low ring (same rings, same bar, same 128 gaps)
    rw, rh, g, bw = 600, 640, 120, 223                 # smaller rings so the three fit (2350 wide)
    x_bar = rw + g + bw / 2
    x_r1 = x_bar + bw / 2 + g
    x_r2 = x_r1 + rw + 100
    return U(*_pct_rings(p, [(0, T - rh), (x_r1, 0), (x_r2, 0)], rw, rh, k=0.8), _pct_bar(p, x_bar))


@glyph("currency", lsb=55, rsb=55)
def _currency(p):
    # Clean squircle ring centred at YM + 4 crisp 45-deg corner spurs
    sz = 640
    spur = 140
    W = sz + 2 * spur
    cx, cy = W / 2, YM
    sv = min(p.V * 0.56, 176)
    sh = min(p.H * 0.60, 148)
    r = (220, 220)
    body = sring(p, cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2, r, sv, sh)
    # Two diagonal bars across the ring, clipped to outer diamond/box, with inner ring kept open!
    th = min(p.V * 0.48, 145)
    arm_len = sz / 2 + spur
    spurs = []
    for deg in (45, 135):
        a = math.radians(deg)
        dx, dy = math.cos(a) * arm_len, math.sin(a) * arm_len
        nx, ny = -math.sin(a) * (th / 2), math.cos(a) * (th / 2)
        spurs.append(poly([
            (cx - dx - nx, cy - dy - ny),
            (cx + dx - nx, cy + dy - ny),
            (cx + dx + nx, cy + dy + ny),
            (cx - dx + nx, cy - dy + ny),
        ]))
    # Keep the inside of the squircle ring completely clean!
    hole = p.ctr(cx - sz / 2 + sv, cy - sz / 2 + sh, cx + sz / 2 - sv, cy + sz / 2 - sh, p.inner(r, sv, sh), k=p.ki_for(r, sv, sh))
    return D(U(body, *spurs), hole)


def _scaled_mini_digit(p, dname, y0):
    """Exact optical-compensated miniature of main digit 0..9 (height = 490, 100% same DNA)."""
    sc = 0.49
    sv = 29.0 + (p.V - 62.5) * 0.36
    sh = 27.0 + (p.H - 54.7) * 0.38
    p_eff = P(sv / sc, sh / sc)
    raw = C.G[dname][0](p_eff)
    return xform(raw, (sc, 0, 0, sc, 0, y0))


@glyph("uni00B9", lsb=42, rsb=42)
def _sup1(p):
    return _scaled_mini_digit(p, "one", 510)


@glyph("uni00B2", lsb=42, rsb=42)
def _sup2(p):
    return _scaled_mini_digit(p, "two", 510)


@glyph("uni00B3", lsb=42, rsb=42)
def _sup3(p):
    return _scaled_mini_digit(p, "three", 510)


_DIGIT_NAMES = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 7: "seven", 8: "eight"}


def _fraction(p, num, den):
    """Precomposed ¼, ½, ¾ using exact _scaled_mini_digit (100% identical to main digits & OpenType frac!)."""
    nh = 490
    s = 0.56
    hyp = math.sqrt(1 + s * s)
    s_sv = max(min(p.V * 0.48, 145), 34)
    w_h = s_sv * hyp
    G = 115                                             # exact equal perpendicular clearance on BOTH sides
    n_path = _scaled_mini_digit(p, _DIGIT_NAMES[num], T - nh)
    _, max_n = _slash_proj(n_path, s)
    c_left = max_n + G * hyp
    c_right = c_left + w_h
    slash = clipT(poly([(c_left, 0), (c_left + T * s, T), (c_right + T * s, T), (c_right, 0)]), 0, T, -200, 3000)
    d_base = _scaled_mini_digit(p, _DIGIT_NAMES[den], 0)
    min_d, _ = _slash_proj(d_base, s)
    dx = c_right - min_d + G * hyp
    d_path = shift(d_base, dx, 0)
    return U(n_path, slash, d_path)


@glyph("onequarter", lsb=50, rsb=50)
def _onequarter(p):
    return _fraction(p, 1, 4)


@glyph("onehalf", lsb=50, rsb=50)
def _onehalf(p):
    return _fraction(p, 1, 2)


@glyph("threequarters", lsb=50, rsb=50)
def _threequarters(p):
    return _fraction(p, 3, 4)


# ======================================================================================
# BATCH 6: Central/Eastern European, Turkish, Baltic, Romanian & Vietnamese
# ======================================================================================

@glyph("uni0304", lsb=0, rsb=0)
def _macroncomb(p):
    y0 = 830                                            # snug +80 above CAP (was +135)
    w = 540
    sh = max(min(p.H * 0.56, 138), 38)
    return box(0, y0, w, y0 + sh)


@glyph("uni0306", lsb=0, rsb=0)
def _brevecomb(p):
    y0, W, h = 820, 520, 190
    sv = max(min(p.V * 0.48, 132), 34)
    sh = max(min(p.H * 0.48, 110), 32)
    r = (190, 160)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    return D(
        rrect(0, y0, W, y0 + h + 80, r, tl=0, tr=0),
        p.ctr(sv, y0 + sh, W - sv, y0 + h + 120, ri, k=ki, tl=0, tr=0),
        box(-10, y0 + h, W + 10, y0 + h + 150),
    )


@glyph("uni0307", lsb=0, rsb=0)
def _dotaccentcomb(p):
    # Matches uni0308 dot geometry & height identically
    y0 = 820
    dw = max(min(p.V * 0.64, 198), 64)
    dh = max(min(p.V * 0.59, 184), 60)
    return box(0, y0, dw, y0 + dh)


@glyph("uni030B", lsb=0, rsb=0)
def _hungarumlautcomb(p):
    y0, w, h = 820, 320, 232
    s = max(min(p.V * 0.50, 148), 36)
    wb = min(w * 0.48, s * 1.12)                       # the acute's flaring wedge, twice
    wt = wb * 4 / 3
    gap = max(84, 0.45 * wb)
    a1 = poly([(0, y0), (w - wt, y0 + h), (w, y0 + h), (wb, y0)])
    return U(a1, shift(a1, wt + gap, 0))


@glyph("uni0309", lsb=0, rsb=0)
def _hookabovecomb(p):
    # Clean Vietnamese hook above (squircle ?-hook without dot, 1 contour across all 9 weights)
    W = 355
    y0, y_mid, y1 = 818, 898, 1120
    sv = max(min(p.V * 0.42, 112), 34)
    sh = max(min(p.H * 0.38, 80), 30)
    r = (92, 82)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    neck = box(W * 0.42 - sv / 2, y0, W * 0.42 + sv / 2, y_mid + sh)
    hook = D(
        rrect(0, y_mid, W, y1, r, bl=0, tl=0),
        p.ctr(-20, y_mid + sh, W - sv, y1 - sh, ri, k=ki, bl=0, tl=0),
    )
    return U(neck, hook)


@glyph("uni0323", lsb=0, rsb=0)
def _dotbelowcomb(p):
    sz = max(min(p.V * 0.62, 185), 58)
    return box(0, -85 - sz, sz, -85)


@glyph("uni0326", lsb=0, rsb=0)
def _commabelowcomb(p):
    # Crisp slanted geometric comma below baseline (Romanian Ș/Ț & Latvian Ģ/Ķ/Ļ/Ņ)
    w = max(min(p.V * 0.56, 165), 48)
    return poly([(55, -70), (55 + w, -70), (w * 0.72, -265), (0, -265)])


@glyph("uni0328", lsb=0, rsb=0)
def _ogonekcomb(p):
    # Clean curved squircle ogonek tail hanging off bottom-right (Polish/Lithuanian Ą Ę Į Ų)
    W = 310
    y_bot, y_top = -245, 15
    sv = max(min(p.V * 0.38, 104), 30)
    sh = max(min(p.H * 0.36, 74), 28)
    r = (115, 115)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    return D(
        rrect(0, y_bot, W, y_top, r, tl=0, tr=0, br=0),
        p.ctr(sv, y_bot + sh, W + 30, y_top + 30, ri, k=ki, tl=0, tr=0, br=0),
    )


@glyph("uni030C.alt", lsb=0, rsb=0)
def _caronaltcomb(p):
    # Right-side caron apostrophe for Slovak Ľ (sits cleanly in L's upper-right pocket)
    w = max(min(p.V * 0.56, 170), 48)
    return poly([(40, T), (40 + w, T), (w * 0.72, 745), (0, 745)])


@glyph("Hbar", lsb=45, rsb=45)
def _Hbar(p):
    # Exact constructed H + crisp upper horizontal crossbar (Maltese Ħ)
    h_path = C.G["H"][0](p)
    W = 1314
    bh = min(p.H * 0.70, 170)
    yc = 760
    return U(h_path, box(-125, yc - bh / 2, W + 125, yc + bh / 2))


@glyph("Tbar", lsb=45, rsb=45)
def _Tbar(p):
    # Exact constructed T + crisp middle horizontal crossbar (Sami Ŧ)
    t_path = C.G["T"][0](p)
    W = 1221
    bh = min(p.H * 0.74, 180)
    return U(t_path, box(W / 2 - 420, 480 - bh / 2, W / 2 + 420, 480 + bh / 2))


@glyph("Eng", lsb=64, rsb=64)
def _Eng(p):
    # Exact constructed N + clean squircle descending hook curving left from bottom of right stem
    n_path = C.G["N"][0](p)
    W = 1353
    y_bot = -245
    x0 = W - p.V - 230
    r = (195, 185)
    ri, ki = p.inner(r, p.V, p.H * 0.84), p.ki_for(r, p.V, p.H * 0.84)
    sh = min(p.H * 0.84, 195)
    hook = D(
        rrect(x0, y_bot, W, 60, r, tl=0, tr=0, bl=0),
        p.ctr(x0 - 30, y_bot + sh, W - p.V, 100, ri, k=ki, tl=0, tr=0, bl=0),
    )
    return U(n_path, hook)


def _vn_horn(p, x_join, y_join, w=235):
    """Crisp squircle Vietnamese horn curving right-and-up off the top-right shoulder of O/U."""
    sv = max(min(p.V * 0.56, 175), 42)
    sh = max(min(p.H * 0.56, 138), 38)
    h = 295
    r = (130, 130)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    return D(
        rrect(x_join, y_join, x_join + w, y_join + h, r, tl=0, tr=0, bl=0),
        p.ctr(x_join - 30, y_join + sh, x_join + w - sv, y_join + h + 30, ri, k=ki, tl=0, tr=0, bl=0),
    )


@glyph("Ohorn", lsb=64, rsb=35)
def _Ohorn(p):
    # Exact constructed O + Vietnamese horn anchored inside the right stroke wall (never poking the counter)
    o_path = C.G["O"][0](p)
    W = 1343
    x_join = W - 18 - p.V * 0.48
    horn = _vn_horn(p, x_join, 745, w=(W + 135) - x_join)
    return U(o_path, horn)


@glyph("Uhorn", lsb=64, rsb=35)
def _Uhorn(p):
    # Exact constructed U + Vietnamese horn cleanly overlapping top-right vertical stem. Like Ohorn, the
    # horn's far edge is fixed (W + 115, the same reach as Ohorn's) so the ink width is the same at every weight.
    u_path = C.G["U"][0](p)
    W = 1263
    x_join = W - p.V * 0.55
    horn = _vn_horn(p, x_join, 760, w=(W + 115) - x_join)
    return U(u_path, horn)


@glyph("uni20AB", lsb=64, rsb=64)
def _DongSign(p):
    """U+20AB Vietnamese Dong Sign (₫): exact constructed Eth (Đ) + crisp baseline underline."""
    eth = C.G["Eth"][0](p)
    sh = max(min(p.H * 0.72, 175), 42)
    y_top = -105
    under = box(140, y_top - sh, 1280, y_top)
    return U(eth, under)


# ======================================================================================
# BATCH 7 — OPENTYPE PRO PACK: zero.zero, zero.dot (ss01), fraction (U+2044), numr/dnom
# ======================================================================================

@glyph("zero.zero", lsb=50, rsb=50)
def _zero_slashed(p):
    """Slashed Zero (OpenType `zero`): crisp diagonal slash inside 0 counter, zero outer-edge notch."""
    W = 1210
    z_path = C.G["zero"][0](p)
    th = max(min(p.H * 0.54, 126), 44)
    dx, dy = W, T
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * (th / 2), dx / L * (th / 2)
    # Run diagonal generously through (0, 0) -> (W, T), then clip strictly inside solid stroke wall
    slash = poly([
        (-100 - nx, -100 - ny),
        (W + 100 - nx, T + 100 - ny),
        (W + 100 + nx, T + 100 + ny),
        (-100 + nx, -100 + ny),
    ])
    clip_box = rrect(p.V * 0.42, p.H * 0.42, W - p.V * 0.42, T - p.H * 0.42, p.rf)
    return U(z_path, I(slash, clip_box))


@glyph("zero.dot", lsb=50, rsb=50)
def _zero_dotted(p):
    """Dotted Zero (OpenType `ss01`): crisp centered squircle dot inside 0 counter."""
    W = 1210
    z_path = C.G["zero"][0](p)
    dw = max(min(p.V * 0.68, 192), 88)
    dh = max(min(p.H * 0.74, 192), 88)
    dot = rrect(W / 2 - dw / 2, T / 2 - dh / 2, W / 2 + dw / 2, T / 2 + dh / 2, (dw * 0.24, dh * 0.24))
    return U(z_path, dot)


@glyph("fraction", lsb=-175, rsb=-175)
def _fraction_slash(p):
    """Unicode Fraction Slash (U+2044) with symmetric negative sidebearings for tight numr/dnom tucking."""
    s = 0.56
    hyp = math.sqrt(1 + s * s)
    s_sv = max(min(p.V * 0.48, 145), 34)
    w_h = s_sv * hyp
    return clipT(poly([(0, 0), (T * s, T), (T * s + w_h, T), (w_h, 0)]), 0, T, -10, 2000)


for _dname in ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"):
    def _make_mini(dn, y0):
        return lambda p: _scaled_mini_digit(p, dn, y0)
    glyph(f"{_dname}.numr", lsb=42, rsb=42)(_make_mini(_dname, 510))
    glyph(f"{_dname}.dnom", lsb=42, rsb=42)(_make_mini(_dname, 0))
