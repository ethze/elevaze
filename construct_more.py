"""Rule-based construction, Phase 3 coverage: arrows, more currencies, technical symbols, Asian Cyrillic
capitals, and the Greek polytonic mark clusters.

Same primitives and stroke rules as construct.py / construct_extra.py / construct_paneuro.py: every
glyph is built from boxes, polygons and squircle corners, symbols use stroke_levels(p), symbols sit on
the math axis (y = 480, the centre of + and -), and Cyrillic descenders reuse the Ц foot rule.
"""
import math

import construct as C
from construct import T, VB, rrect, box, poly, U, D, I, glyph, clipT
from construct_extra import stroke_levels, sring, shift, flip_x, rot180, xform, _wave, _accent_stroke

AXIS = 480                    # math axis: centre of plus / minus
FOOT_H = 185                  # Cyrillic descender depth (Ц rule)


def _foot_sv(p):
    return min(p.V * 0.82, 265)


def _seg(a, b, t):
    """Straight stroke of thickness t (perpendicular) from a to b, square ends."""
    (x0, y0), (x1, y1) = a, b
    L = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / L * t / 2, (x1 - x0) / L * t / 2
    return poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])


def _rot(path, deg, cx, cy):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return xform(path, (c, s, -s, c, cx - c * cx + s * cy, cy - s * cx - c * cy))


# ======================================================================================
# ARROWS (U+2190-2199): shaft = symbol bar, solid head; horizontal ones on the math axis
# ======================================================================================

def _arrow_t(p):
    _, Hm, _, _, _, _ = stroke_levels(p)
    return max(min(Hm, 205), 44)                       # the bar weight of the letters


ARROW_HEAD = 480                                       # head half-height: an arm runs ARROW_HEAD x sqrt(2)


def _arrow_right(p, L=1300, yc=AXIS, hh=None, t=None):
    # line arrow: a shaft and an open chevron head of the same thickness t. The head's arms run at
    # 45 degrees and meet in a sharp right-angle point (the corner of the diagonal arrows, turned);
    # their ends are cut upright.
    t = t or _arrow_t(p)
    if hh is None:
        hh = min(yc, T - yc, ARROW_HEAD) if 0 < yc < T else ARROW_HEAD
    H = 2000
    outer = poly([(L, yc), (L - H, yc + H), (L - H, yc - H)])
    inner = shift(outer, -t * math.sqrt(2), 0)
    head = I(D(outer, inner), box(L - hh, -2000, L + 1, 3000))   # arm ends cut upright at yc +- hh
    shaft = box(0, yc - t / 2, L - 0.8 * t, yc + t / 2)            # runs into the head
    return U(shaft, head)


@glyph("arrowright", lsb=64, rsb=64)
def _arrowright(p):
    return _arrow_right(p)


@glyph("arrowleft", lsb=64, rsb=64)
def _arrowleft(p):
    return flip_x(_arrow_right(p), 1300)


@glyph("arrowboth", lsb=64, rsb=64)
def _arrowboth(p):
    a = _arrow_right(p, 1500)
    return U(I(a, box(750, -500, 2000, 1500)), I(flip_x(a, 1500), box(-500, -500, 750, 1500)))


def _arrow_up(p):
    # vertical arrows span the cap height; built from a 1000-long arrow turned 90 degrees
    a = _arrow_right(p, T, 0)
    return xform(a, (0, 1, -1, 0, 0, 0))               # (x, y) -> (-y, x): points up, x in -330..330


@glyph("arrowup", lsb=64, rsb=64)
def _arrowup(p):
    return _arrow_up(p)


@glyph("arrowdown", lsb=64, rsb=64)
def _arrowdown(p):
    return xform(_arrow_up(p), (1, 0, 0, -1, 0, T))


@glyph("arrowupdn", lsb=64, rsb=64)
def _arrowupdn(p):
    hh = 380                                           # smaller heads: the shaft shows between them
    t = min(_arrow_t(p), (hh - 70) / (math.sqrt(2) + 0.4))   # ...and stay open at Black
    a = xform(_arrow_right(p, T, 0, hh=hh, t=t), (0, 1, -1, 0, 0, 0))
    down = xform(a, (1, 0, 0, -1, 0, T))
    return U(I(a, box(-600, T / 2, 600, 1500)), I(down, box(-600, -500, 600, T / 2)))


def _arrow_ne(p):
    # diagonal line arrow: the 45-degree head becomes a corner (one level arm on the cap line, one
    # upright arm on the right side, as long as the straight arrows' arms), so every end is cut level or upright; the shaft's tail is cut
    # level on the baseline
    t = _arrow_t(p)
    R = T + t * math.sqrt(2) / 2
    a = ARROW_HEAD * math.sqrt(2)                      # arms as long as the straight arrows' head arms
    corner = U(box(R - a, T - t, R, T), box(R - t, T - a, R, T))
    cx, cy = R - t / 2, T - t / 2                      # shaft centreline through the corner's middle
    w = t * math.sqrt(2) / 2
    shaft = poly([(cx - cy - w, 0), (cx - w, cy), (cx + w, cy), (cx - cy + w, 0)])
    return clipT(U(corner, shaft), 0, T, 0, R)


def _arrow_diag(p, deg):
    a = _arrow_ne(p)
    R = T + _arrow_t(p) * math.sqrt(2) / 2
    if deg == 45:
        return a
    if deg == 135:
        return flip_x(a, R)
    if deg == -45:
        return xform(a, (1, 0, 0, -1, 0, T))
    return xform(flip_x(a, R), (1, 0, 0, -1, 0, T))


@glyph("uni2197", lsb=64, rsb=64)
def _arrowNE(p):
    return _arrow_diag(p, 45)


@glyph("uni2196", lsb=64, rsb=64)
def _arrowNW(p):
    return _arrow_diag(p, 135)


@glyph("uni2198", lsb=64, rsb=64)
def _arrowSE(p):
    return _arrow_diag(p, -45)


@glyph("uni2199", lsb=64, rsb=64)
def _arrowSW(p):
    return _arrow_diag(p, -135)


# ======================================================================================
# CURRENCIES: letter + bars (bars use the symbol bar thickness Hf, reach past the letter)
# ======================================================================================

def _filled(path):
    """The glyph's silhouette with its counters filled in (outer contours only)."""
    from fontTools.pens.recordingPen import RecordingPen
    rec = RecordingPen(); path.draw(rec)
    conts, cur = [], None
    for op, a in rec.value:
        if op == "moveTo":
            cur = [(op, a)]
        elif op in ("closePath", "endPath"):
            conts.append(cur)
        else:
            cur.append((op, a))
    return _outer_union(conts)


def _signed(c):
    pts = [a[-1] for op, a in c]
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])) / 2


def _one(c):
    import pathops
    q = pathops.Path(); pen = q.getPen()
    for op, a in c:
        getattr(pen, op)(*a)
    pen.closePath()
    return q


def _outer_union(conts):
    # outer contours share the orientation of the largest contour; counters run the other way
    big = max(conts, key=lambda c: abs(_signed(c)))
    sgn = _signed(big) > 0
    return U(*[_one(c) for c in conts if (_signed(c) > 0) == sgn])


def _bar_t(p, cap=None):
    _, _, _, Hf, _, _ = stroke_levels(p)
    t = max(Hf, 40)
    return min(t, cap) if cap else t


def _contours(path):
    from fontTools.pens.recordingPen import RecordingPen
    rec = RecordingPen(); path.draw(rec)
    conts, cur = [], None
    for op, a in rec.value:
        if op == "moveTo":
            cur = [(op, a)]
        elif op in ("closePath", "endPath"):
            conts.append(_one(cur))
        else:
            cur.append((op, a))
    return conts


def _stubs(p, letter, ys, x0, x1, t=None, outside_only=False):
    """Currency bars: a bar shows only outside the letter's filled silhouette, so it never cuts a counter
    (same topology at every weight, no clogged counters at Black). outside_only keeps just the pieces that
    run in from beyond the letter's sides (never bridging open notches, e.g. W, N, S)."""
    t = _bar_t(p) if t is None else t
    bars = U(*[box(x0, y - t / 2, x1, y + t / 2) for y in ys])
    rest = D(bars, _filled(letter))
    if outside_only:
        keep = [c for c in _contours(rest) if c.bounds[0] <= x0 + 1 or c.bounds[2] >= x1 - 1]
        rest = U(*keep)
    return U(letter, rest)


@glyph("uni20BD", lsb=64, rsb=64)
def _ruble(p):
    # ₽: a P whose bowl stops at 0.45 cap (ruble proportion; symbol stroke Hm keeps the counter open at
    # Black), the bar cutting the stem in the middle of the room below the bowl
    Vm, Hm, _, _, _, _ = stroke_levels(p)
    W, b0 = 1180, 450
    sv, sh = p.V, max(Hm, 44)
    t = _bar_t(p)
    r = (min(p.rb[0], 300), min(p.rb[1], (T - b0) / 2))
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    bowl = D(rrect(0, b0, W, T, r, tl=0, bl=0), p.ctr(sv, b0 + sh, W - sv, T - sh, ri, k=ki, tl=0, bl=0))
    yb = b0 * 0.42
    return U(box(0, 0, sv, T), bowl, box(-230, yb - t / 2, sv + 380, yb + t / 2))


@glyph("uni20B1", lsb=64, rsb=64)
def _peso(p):
    # ₱: P + two bars reaching left of the stem
    return _stubs(p, C.G["P"][0](p), [785, 600], -230, 1180)


@glyph("uni20A9", lsb=64, rsb=64)
def _won(p):
    # ₩: W + two bars past both sides (never bridging the open notches)
    return _stubs(p, C.G["W"][0](p), [620, 390], -110, 2160, outside_only=True)


@glyph("uni20A6", lsb=64, rsb=64)
def _naira(p):
    # ₦: N + two bars past both stems
    return _stubs(p, C.G["N"][0](p), [620, 390], -110, 1463, outside_only=True)


@glyph("uni20B4", lsb=64, rsb=64)
def _hryvnia(p):
    # ₴: S + two bars at the heights where both sides of the S are solid (upper terminal, lower terminal)
    return _stubs(p, C.G["S"][0](p), [715, 288], -110, 1285, t=_bar_t(p, 70), outside_only=True)


@glyph("uni20BF", lsb=64, rsb=64)
def _bitcoin(p):
    # ₿: B + two vertical ticks above and below
    _, _, Vf, _, _, _ = stroke_levels(p)
    sv = max(Vf, 44)
    ticks = []
    for x in (300, 640):
        ticks += [box(x - sv / 2, T - 10, x + sv / 2, T + 150), box(x - sv / 2, -150, x + sv / 2, 10)]
    return U(C.G["B"][0](p), *ticks)


@glyph("uni20B8", lsb=64, rsb=64)
def _tenge(p):
    # ₸: T with a second bar above its bar
    W = 1181
    tb = p.H * 1.05
    gap = max(p.H * 0.85, 90)
    y1 = T - tb - gap
    return U(box(0, T - tb, W, T), box(0, y1 - tb, W, y1), box(W / 2 - p.V / 2, 0, W / 2 + p.V / 2, y1))


@glyph("uni20BA", lsb=64, rsb=64)
def _lira(p):
    # ₺: stem, two rising bars, and a squircle bowl foot turning up on the right (lira anchor)
    W, yb = 1120, 560
    k = p.V / VB
    sv = p.V
    r = p.rb
    ri, ki = p.inner(r, sv, p.H), p.ki_for(r, sv, p.H)
    x0 = 170                                            # stem's left edge; the bars reach left of it
    foot = D(rrect(x0, 0, W, yb, r, tl=0, tr=0), p.ctr(x0 + sv, p.H, W - sv, yb + 60, ri, k=ki, tl=0, tr=0))
    stem = box(x0, 0, x0 + sv, T)
    _, _, _, Hf, _, _ = stroke_levels(p)
    sh = max(Hf, 40)
    s = 0.36
    bars = U(*[poly([(0, y - sh / 2), (0, y + sh / 2), (x0 + sv + 360, y + sh / 2 + s * (x0 + sv + 360)),
                     (x0 + sv + 360, y - sh / 2 + s * (x0 + sv + 360))]) for y in (440, 640)])
    return U(foot, stem, clipT(bars, 0, T))


@glyph("uni20B9", lsb=64, rsb=64)
def _rupee(p):
    # ₹: top bar, a squircle bowl hanging from it on the right, a thinner second bar crossing the bowl,
    # and the leg running from the bowl's lower-left end down to the baseline. Two real counters at all weights.
    W = 1150
    Vm, Hm, _, Hf, _, _ = stroke_levels(p)
    sh, sh2, sv = max(Hm, 44), max(Hf, 40), max(Vm, 46)
    yb0 = 280                                          # bottom of the bowl's lower stroke
    bx = 0.32 * W                                      # bowl's open left end (= top of the leg)
    r = (min(p.rf[0], 300), min(p.rf[1], (T - yb0) / 2))
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    bowl = D(rrect(bx, yb0, W, T, r, tl=0, bl=0),
             p.ctr(bx - 10, yb0 + sh, W - sv, T - sh, ri, k=ki, tl=0, bl=0))
    ym = (yb0 + sh + T - sh) / 2                       # second bar centred in the space inside the bowl
    bars = U(box(0, T - sh, bx + 1, T), box(0, ym - sh2 / 2, W - sv + 1, ym + sh2 / 2))
    # leg: perpendicular thickness = the bowl's side stroke sv; horizontal width from its angle
    k = p.V / VB
    wh = sv
    for _ in range(6):
        x0c, x1c = bx + wh / 2, W - wh / 2
        ang = math.atan2(yb0 + sh / 2, x1c - x0c)
        wh = sv / math.sin(ang)
    leg = C.Diag((bx + wh / 2, yb0 + sh / 2), (W - wh / 2, 0), wh / k, wh / k, p.V)
    return U(bowl, bars, clipT(leg.path(), 0, yb0 + sh, bx, W))


@glyph("uni20BC", lsb=64, rsb=64)
def _manat(p):
    # ₼: squircle arch open at the bottom + a centre stem rising through its top
    W, Ht = 1240, 800
    Vm, Hm, _, _, _, _ = stroke_levels(p)
    sv, sh = max(Vm, 46), max(Hm, 44)
    arch = sring(p, 0, -600, W, Ht, p.rf, sv, sh)
    arch = clipT(arch, 0, Ht + 10, -10, W + 10)
    stem = box(W / 2 - sv / 2, 0, W / 2 + sv / 2, T)
    return U(arch, stem)


# ======================================================================================
# TECHNICAL SYMBOLS
# ======================================================================================

@glyph("uni2300", lsb=64, rsb=64)
def _diameter(p):
    # ⌀: squircle ring on the axis + slash running corner to corner past the ring
    Vm, Hm, Vf, _, _, _ = stroke_levels(p)
    S = 900
    y0 = AXIS - S / 2
    ring = sring(p, 0, y0, S, y0 + S, (300, 300), max(Vm, 44), max(Hm, 44))
    sl = _seg((-60, y0 - 60), (S + 60, y0 + S + 60), max(Vf, 42) * 1.1)
    return U(ring, sl)


def _prime(p, x0):
    dw = max(min(p.V * 0.62, 200), 60)
    h = 380
    return poly([(x0 + 90, T), (x0 + 90 + dw, T), (x0 + dw * 0.55, T - h), (x0, T - h)])


@glyph("minute", lsb=64, rsb=64)
def _minute(p):
    return _prime(p, 0)


@glyph("second", lsb=64, rsb=64)
def _second(p):
    dw = max(min(p.V * 0.62, 200), 60)
    return U(_prime(p, 0), _prime(p, dw + max(0.5 * dw, 90)))


def _butt(a, b, t):
    """Straight stroke a -> b of thickness t with square (perpendicular) ends."""
    return _seg(a, b, t)


def _fit_stroke(dx, dy, t):
    """Inset of a square-ended stroke's centre-line end so its corners stay inside the box."""
    L = math.hypot(dx, dy)
    return t / 2 * abs(dy) / L, t / 2 * abs(dx) / L        # (x inset, y inset)


def _check(p):
    # ✓: built like V (construct.Diag arms, flat vertex 249 x hk): every end cut horizontal,
    # the long arm flush with the cap line, the vertex flat on the baseline, the short arm ends at 580
    from construct import Diag, between, VB
    k = p.V / VB
    xv = 430                                           # vertex centre
    a = Diag((0 + 165 * k, 580), (xv - 48.5 * k, 0), 330, 330, p.V)
    b = Diag((1080 - 167 * k, T), (xv + 48.5 * k, 0), 334, 334, p.V)
    short = I(a.path(), box(-500, 0, 3000, 580))
    return clipT(U(short, b.path(), between(a, b, 0, 249 * p.hk)))


_check = glyph("uni2713", lsb=64, rsb=64)(_check)


@glyph("uni2717", lsb=64, rsb=64)
def _ballotx(p):
    # ✗: two crossing strokes built like X's arms (construct.Diag), ends cut horizontal on the
    # baseline and the cap line, outer corners at 0 and S
    from construct import Diag
    w = 330 * p.V / VB
    S = 760 + 0.85 * w                                 # the notches between the arms stay open at Black
    a = Diag((w / 2, T), (S - w / 2, 0), 330, 330, p.V)
    b = Diag((S - w / 2, T), (w / 2, 0), 330, 330, p.V)
    return clipT(U(a.path(), b.path()), 0, T, 0, S)


def _tri_up(S=920, H=860, yc=AXIS):
    return poly([(0, yc - H / 2), (S / 2, yc + H / 2), (S, yc - H / 2)])


@glyph("uni25B2", lsb=64, rsb=64)
def _tri_up_g(p):
    return _tri_up()


@glyph("uni25BC", lsb=64, rsb=64)
def _tri_down_g(p):
    return xform(_tri_up(), (1, 0, 0, -1, 0, 2 * AXIS))


@glyph("uni25B6", lsb=64, rsb=64)
def _tri_right_g(p):
    return poly([(0, AXIS - 460), (860, AXIS), (0, AXIS + 460)])


@glyph("uni25C0", lsb=64, rsb=64)
def _tri_left_g(p):
    return poly([(860, AXIS - 460), (0, AXIS), (860, AXIS + 460)])


SQ = 880


@glyph("uni25A0", lsb=64, rsb=64)
def _square_black(p):
    return rrect(0, AXIS - SQ / 2, SQ, AXIS + SQ / 2, (150, 150))


@glyph("uni25A1", lsb=64, rsb=64)
def _square_white(p):
    Vm, Hm, _, _, _, _ = stroke_levels(p)
    return sring(p, 0, AXIS - SQ / 2, SQ, AXIS + SQ / 2, (150, 150), max(Vm, 44), max(Hm, 44))


@glyph("uni25CF", lsb=64, rsb=64)
def _circle_black(p):
    return rrect(0, AXIS - SQ / 2, SQ, AXIS + SQ / 2, (SQ / 2, SQ / 2), k=0.56)


@glyph("uni25CB", lsb=64, rsb=64)
def _circle_white(p):
    Vm, Hm, _, _, _, _ = stroke_levels(p)
    sv = max(Vm, 44)
    outer = rrect(0, AXIS - SQ / 2, SQ, AXIS + SQ / 2, (SQ / 2, SQ / 2), k=0.56)
    r_in = SQ / 2 - sv
    inner = rrect(sv, AXIS - r_in, SQ - sv, AXIS + r_in, (r_in, r_in), k=0.56)
    return D(outer, inner)


# ======================================================================================
# ASIAN CYRILLIC CAPITALS (Kazakh, Uzbek, Tatar, Bashkir, Kyrgyz, Tajik, Azerbaijani, Chuvash, ...)
# ======================================================================================

def _right_foot(p, path):
    """Descender under the right end of a glyph's baseline ink (Қ Җ Ҳ): Ц foot depth and width."""
    f_sv = _foot_sv(p)
    b = I(path, box(-500, 0, 4000, 2)).bounds
    xr = b[2]
    return U(path, box(xr - f_sv, -FOOT_H, xr, 2))


def _stem_foot(p, path, W_body):
    """Ц-style foot to the right of a right stem ending at W_body (Ң Ҷ)."""
    W = W_body + 100
    f_sv = _foot_sv(p)
    return U(path, box(W_body - p.V, 0, W, p.H), box(W - f_sv, -FOOT_H, W, p.H))


def _centre_foot(p, path):
    """Short descender under the centre of the bottom stroke (Ҙ Ҫ)."""
    f_sv = _foot_sv(p) * 0.9
    b = path.bounds
    cx = (b[0] + b[2]) / 2
    return U(path, box(cx - f_sv / 2, -FOOT_H, cx + f_sv / 2, p.H * 0.5))


@glyph("uni0492", lsb=40, rsb=32)
def _CyrGheStroke(p):
    # Ғ: Г + a bar across the stem
    _, Hm, _, _, _, _ = stroke_levels(p)
    sh = max(p.hm, 40)
    return U(C.G["Gamma"][0](p), box(-200, 500 - sh / 2, p.V + 330, 500 + sh / 2))


@glyph("uni049A", lsb=64, rsb=18)
def _CyrKaDesc(p):
    return _right_foot(p, C.G["K"][0](p))


@glyph("uni0496", lsb=38, rsb=38)
def _CyrZheDesc(p):
    return _right_foot(p, C.G["uni0416"][0](p))


@glyph("uni04B2", lsb=38, rsb=31)
def _CyrHaDesc(p):
    return _right_foot(p, C.G["X"][0](p))


@glyph("uni04A2", lsb=64, rsb=40)
def _CyrEnDesc(p):
    return _stem_foot(p, C.G["H"][0](p), 1314)


@glyph("uni04B6", lsb=55, rsb=40)
def _CyrCheDesc(p):
    return _stem_foot(p, C.G["uni0427"][0](p), 1260)


@glyph("uni04B8", lsb=55, rsb=64)
def _CyrCheVert(p):
    # Ҹ: Ч + a vertical stroke through the middle of the cup's bottom bar
    _, _, Vf, _, _, _ = stroke_levels(p)
    sv = max(Vf, 42)
    cx = (p.V + 1260 - p.V) / 2
    return U(C.G["uni0427"][0](p), box(cx - sv / 2, 390 - 150, cx + sv / 2, 390 + p.H + 260))


@glyph("uni0498", lsb=45, rsb=55)
def _CyrZeDesc(p):
    return _centre_foot(p, C.G["uni0417"][0](p))


@glyph("uni04AA", lsb=64, rsb=64)
def _CyrEsDesc(p):
    return _centre_foot(p, C.G["C"][0](p))


@glyph("uni049C", lsb=64, rsb=18)
def _CyrKaVert(p):
    # Ҝ: К + a vertical stroke crossing the upper arm
    _, _, Vf, _, _, _ = stroke_levels(p)
    sv = max(Vf, 42)
    # rule: the stroke must show above AND below the upper arm. It sits at the rightmost x (from 1000 in)
    # where the arm's top leaves room for the upper extension; below, it runs past the arm's underside.
    k_path = C.G["K"][0](p)
    ext = max(140, p.H * 0.45)

    def arm(x):
        top = I(k_path, box(x - 1, 300, x + 1, T)).bounds[3]
        y = top
        while y > 0 and I(k_path, box(x - 1, y - 6, x + 1, y - 4)).area > 0:
            y -= 5
        return top, y                                   # top of arm, its underside at this x

    # fixed at x = 980 (over the open crotch): at light weights it crosses the arm, at heavy weights the arm
    # fills the cap height there, so the stroke shows as a spur hanging into the crotch (still unmistakable)
    def room(x):                                        # white space under the arm, above the leg
        _, bot = arm(x)
        y = bot - 5
        while y > 0 and I(k_path, box(x - 1, y - 6, x + 1, y - 4)).area == 0:
            y -= 5
        return bot - y

    x = 980
    xr = I(k_path, box(0, T - 2, 4000, T)).bounds[2] - sv
    while room(x) < ext + 60 and x < xr:
        x += 10
    top, bot = arm(x)
    return U(k_path, box(x - sv / 2, max(bot - ext, 80), x + sv / 2, min(top + ext, T)))


@glyph("uni04A0", lsb=40, rsb=18)
def _CyrBashKa(p):
    # Ҡ: К whose stem carries a bar to the left at the top
    return U(C.G["K"][0](p), box(-240, T - p.H, p.V, T))


@glyph("uni04B0", lsb=38, rsb=29)
def _CyrStraightUStroke(p):
    # Ұ: Y + a bar across the stem
    sh = max(p.hm, 40)
    cx = 1495 / 2
    return U(C.G["Y"][0](p), box(cx - 360, 290 - sh / 2, cx + 360, 290 + sh / 2))


@glyph("uni04BA", lsb=64, rsb=55)
def _CyrShha(p):
    # Һ: Ч turned half a turn (stem on the left, arch on the lower right)
    return rot180(C.G["uni0427"][0](p), 1260, T)


@glyph("uni04D8", lsb=50, rsb=64)
def _CyrSchwa(p):
    # Ә: turned e. Closed lower bowl, full-width bar on the centre line, aperture on the upper left between
    # the bar and the top-left terminal (aperture rule: terminal ends at 680 like S, its corner whole)
    W = 1263
    yb0, yb1 = 500 - p.hm / 2, 500 + p.hm / 2
    from construct import to_cut
    yt = max(680, yb1 + 130)                           # aperture at least 130 high: never reads as Ө
    outer = rrect(0, 0, W, T, p.ro, tl=to_cut(p.ro, T - yt))
    inner = p.ctr(p.V, p.H, W - p.V, T - p.H, p.ri, tl=to_cut(p.ri, T - p.H - yt))
    ring = D(outer, inner, box(-1, yb1, p.V + 1, yt))
    return U(ring, box(p.V - 1, yb0, W - p.V + 1, yb1))


# ======================================================================================
# GREEK POLYTONIC: breathings and mark clusters
#   left clusters (capitals, like the tonos): breathing, then accent; perispomeni above the breathing
#   top clusters (dialytika forms): dots with the accent centred over the gap
#   adscript: prosgegrammeni (small iota) after the capital
# ======================================================================================

def _breath(p, rough=False):
    """Breathing mark in the tonos zone (top at cap height): square dot + slanted tail (comma rule)."""
    sw = _accent_stroke(p)
    td = 0.55 * sw + 40
    y0 = T - sw
    tail = poly([(0.44 * sw, y0 + 2), (sw, y0 + 2), (0.44 * sw, y0 - td), (-0.12 * sw, y0 - td)])
    g = U(box(0, y0, sw, T), tail)
    return flip_x(g, sw) if rough else g


def _oxia(p):
    sw = _accent_stroke(p)
    h, dx = 265, 48
    return poly([(0, T - h), (dx, T), (dx + sw, T), (sw, T - h)])


def _varia(p):
    sw = _accent_stroke(p)
    h, dx = 265, 48
    return poly([(0, T), (sw, T), (dx + sw, T - h), (dx, T - h)])


def _peri(p, w):
    sh = max(min(p.H * 0.56, 130), 38)
    return _wave(p, 0, 0, w, 40, sh)


def _left_cluster(p, breath=None, accent=None):
    sw = _accent_stroke(p)
    gap = max(0.55 * sw, 70)
    parts, x = [], 0
    bw = 0
    if breath:
        b = _breath(p, breath == "dasia")
        bb = b.bounds
        b = shift(b, -bb[0], 0)
        bw = bb[2] - bb[0]
        parts.append(b)
        x = bw + gap
    if accent in ("oxia", "varia"):
        a = _oxia(p) if accent == "oxia" else _varia(p)
        ab = a.bounds
        parts.append(shift(a, x - ab[0], 0))
    elif accent == "peri":
        w = max(bw * 2.2, 330)
        wv = _peri(p, w)
        wb = wv.bounds
        cx = bw / 2 if breath else w / 2
        parts.append(shift(wv, cx - (wb[0] + wb[2]) / 2, T + 70 - wb[1]))
    return U(*parts)


for _b in (None, "psili", "dasia"):
    for _a in (None, "oxia", "varia", "peri"):
        if _b is None and _a in (None, "oxia"):
            continue                                   # plain tonos is uni0384
        _n = "grk_" + (_b or "") + (_a or "")

        def _mk(b=_b, a=_a):
            return lambda p: _left_cluster(p, b, a)
        glyph(_n, lsb=35, rsb=35)(_mk())


def _top_cluster(p, accent):
    """Dialytika + accent, in the combining-mark zone (same coordinates as uni0308)."""
    dots = C.G["uni0308"][0](p)
    if accent != "peri":
        # spread the dots so the accent's foot fits between them with clearance (else it towers on top)
        sw = _accent_stroke(p)
        ds = sorted(_contours(dots), key=lambda c: c.bounds[0])
        gap = ds[1].bounds[0] - ds[0].bounds[2]
        need = sw * 1.05 + 2 * max(0.40 * sw, 45)
        if gap < need:
            d = (need - gap) / 2
            dots = U(shift(ds[0], -d, 0), shift(ds[1], d, 0))
    db = dots.bounds
    if accent == "peri":
        w = (db[2] - db[0]) * 0.9
        wv = _peri(p, w)
        wb = wv.bounds
        return U(dots, shift(wv, (db[0] + db[2]) / 2 - (wb[0] + wb[2]) / 2, db[3] + 60 - wb[1]))
    a = _oxia(p) if accent == "oxia" else _varia(p)
    ab = a.bounds
    # foot of the accent over the middle of the gap between the dots, lowered until it clears them by 30
    foot_x = [ab[0], ab[0] + _accent_stroke(p)] if accent == "oxia" else [ab[2] - _accent_stroke(p), ab[2]]
    fx = (foot_x[0] + foot_x[1]) / 2
    a = shift(a, (db[0] + db[2]) / 2 - fx, 0)
    dy = db[1] + (db[3] - db[1]) * 0.35 - ab[1]
    grown = lambda d: U(*[shift(a, sx, d + sy) for sx, sy in ((30, 0), (-30, 0), (0, -30), (0, 0))])
    while I(dots, grown(dy)).area > 0:
        dy += 5
    return U(dots, shift(a, 0, dy))


for _a in ("oxia", "varia", "peri"):
    def _mkt(a=_a):
        return lambda p: _top_cluster(p, a)
    glyph("grk_dialytika" + _a, lsb=0, rsb=0)(_mkt())


@glyph("grk_adscript", lsb=20, rsb=60)
def _adscript(p):
    # prosgegrammeni: small capital iota after the letter (stem weight, 0.62 cap)
    sv = max(p.V * 0.62, 50)
    return box(0, 0, sv, 620)


@glyph("psilicomb", lsb=0, rsb=0)
def _psilicomb(p):
    b = _breath(p)
    bb = b.bounds
    return shift(b, 0, 820 - bb[1])


@glyph("dasiacomb", lsb=0, rsb=0)
def _dasiacomb(p):
    b = _breath(p, True)
    bb = b.bounds
    return shift(b, 0, 820 - bb[1])


@glyph("ypogegrammenicomb", lsb=0, rsb=0)
def _ypogegrammenicomb(p):
    sv = max(p.V * 0.5, 44)
    return box(0, -260, sv, -60)


# ======================================================================================
# COMBINING MARKS for the mark feature (any base + any mark), and the dotted circle
# ======================================================================================

HORN_REACH = 135          # horn's far edge beyond the base's right edge (the Ohorn rule)


@glyph("horncomb", lsb=0, rsb=0)
def _horncomb(p):
    # U+031B: the Ohorn horn on its own. Base's right edge = x 0 (it joins inside the right stroke)
    from construct_extra import _vn_horn
    xj = -18 - p.V * 0.48
    return _vn_horn(p, xj, 745, w=HORN_REACH - xj)


@glyph("uni030D", lsb=0, rsb=0)
def _vlineabovecomb(p):
    # U+030D: short vertical stroke in the top mark zone (accent stroke, acute height)
    sw = _accent_stroke(p)
    return box(0, 820, sw, 820 + 232)


@glyph("uni0329", lsb=0, rsb=0)
def _vlinebelowcomb(p):
    # U+0329: the same stroke below the baseline (dot-below line)
    sw = _accent_stroke(p)
    return box(0, -85 - 232, sw, -85)


@glyph("uni0358", lsb=0, rsb=0)
def _dotaboverightcomb(p):
    # U+0358: the dot-accent dot, top at cap height, set right of the base (anchor: base's right edge)
    dw = max(min(p.V * 0.64, 198), 64)
    dh = max(min(p.V * 0.59, 184), 60)
    return box(0, T - dh, dw, T)


@glyph("uni0344", lsb=0, rsb=0)
def _dialytikatonoscomb(p):
    # U+0344: dialytika + tonos as one combining mark (same cluster as the spacing ΅ forms)
    return _top_cluster(p, "oxia")


@glyph("uni0375", lsb=64, rsb=64)
def _lowernumeralsign(p):
    # U+0375 ͵: the prime stroke dropped below the baseline (Greek thousands sign)
    pr = _prime(p, 0)
    return shift(pr, 0, -T + 380 - 380)


@glyph("uni03CF", lsb=64, rsb=18)
def _Kai(p):
    # Ϗ Greek capital kai: K whose lower leg ends in a descender with a foot turning left
    k_path = C.G["K"][0](p)
    f_sv = _foot_sv(p)
    b = I(k_path, box(-500, 0, 4000, 2)).bounds
    xr = b[2]
    ft = max(p.H * 0.8, 40)
    return U(k_path, box(xr - f_sv, -FOOT_H, xr, 2), box(xr - f_sv - 190, -FOOT_H, xr, -FOOT_H + ft))


@glyph("uni25CC", lsb=64, rsb=64)
def _dottedcircle(p):
    # ◌: twelve square dots on a circle the size of a capital O (the base shown for lone marks)
    _, _, Vf, _, _, _ = stroke_levels(p)
    d = min(max(Vf, 56), 125)                          # dots stay apart: gap >= 0.6 x dot at Black
    R = 450 - d / 2
    cx, cy = 450, 500
    return U(*[box(cx + R * math.cos(a) - d / 2, cy + R * math.sin(a) - d / 2,
                   cx + R * math.cos(a) + d / 2, cy + R * math.sin(a) + d / 2)
               for a in [math.radians(15 + 30 * i) for i in range(12)]])


# contour counts (for tools/qa_paths.py EXPECT; identical at every weight)
EXPECT_MORE = {'uni20BD': 2, 'uni20B1': 2, 'uni20BF': 3, 'uni20B8': 2, 'uni2300': 3, 'second': 2, 'uni25A1': 2, 'uni25CB': 2, 'uni04D8': 2, 'grk_psilioxia': 2, 'grk_psilivaria': 2, 'grk_psiliperi': 2, 'grk_dasiaoxia': 2, 'grk_dasiavaria': 2, 'grk_dasiaperi': 2, 'grk_dialytikaoxia': 3, 'grk_dialytikavaria': 3, 'grk_dialytikaperi': 3, 'uni0344': 3, 'uni25CC': 12, 'uni0E3F': 3, 'uni20A8': 3, 'uni20AA': 2, 'uni212E': 2, 'uni24B9': 4, 'uni2016': 2, 'uni25B3': 2, 'uni25B5': 2, 'uni25B7': 2, 'uni25B9': 2, 'uni25BD': 2, 'uni25BF': 2, 'uni25C1': 2, 'uni25C3': 2, 'uni25AB': 2, 'uni25C7': 2, 'uni25E6': 2, 'uni0181': 3, 'uni018A': 2, 'onethird': 3, 'twothirds': 3, 'oneeighth': 5, 'threeeighths': 5, 'fiveeighths': 5, 'seveneighths': 5}


@glyph("N.sups", lsb=42, rsb=42)
def _Nsups(p):
    # ⁿ / ᴺ: the same optically compensated miniature as the superior figures
    from construct_extra import _scaled_mini_digit
    return _scaled_mini_digit(p, "N", 510)


# ======================================================================================
# PHASE 4: GF Latin Plus symbols, African letters, Cyrillic Plus letters
# ======================================================================================

def _ticks(p, x, top=True, bottom=True, slope=0.0, sv=None, ext=150):
    """Vertical (or slanted) stroke pieces above the cap line and below the baseline (₿ rule)."""
    _, _, Vf, _, _, _ = stroke_levels(p)
    sv = max(Vf, 44) if sv is None else sv
    out = []
    if top:
        out.append(poly([(x - sv / 2 + slope * (T - 10), T - 10), (x + sv / 2 + slope * (T - 10), T - 10),
                         (x + sv / 2 + slope * (T + ext), T + ext), (x - sv / 2 + slope * (T + ext), T + ext)]))
    if bottom:
        out.append(poly([(x - sv / 2 - slope * ext, -ext), (x + sv / 2 - slope * ext, -ext),
                         (x + sv / 2 + slope * 10, 10), (x - sv / 2 + slope * 10, 10)]))
    return out


@glyph("uni20B5", lsb=64, rsb=64)
def _cedi(p):
    # ₵: C with a vertical stroke through its centre (shown above and below the letter)
    return U(C.G["C"][0](p), *_ticks(p, 1263 * 0.48))


@glyph("uni20A1", lsb=64, rsb=64)
def _colon_sign(p):
    # ₡: C with two slanted strokes (shown above and below the letter)
    return U(C.G["C"][0](p), *_ticks(p, 1263 * 0.40, slope=0.22), *_ticks(p, 1263 * 0.62, slope=0.22))


@glyph("uni20B2", lsb=64, rsb=64)
def _guarani(p):
    # ₲: G with a vertical stroke through its centre
    return U(C.G["G"][0](p), *_ticks(p, 1289 * 0.48))


@glyph("uni0E3F", lsb=64, rsb=59)
def _baht(p):
    # ฿: B with one vertical stroke (₿ has two)
    return U(C.G["B"][0](p), *_ticks(p, 470))


@glyph("uni20AD", lsb=40, rsb=18)
def _kip(p):
    # ₭: K with a bar through the stem below the arms' junction, so it shows on both sides of the stem
    return _stubs(p, C.G["K"][0](p), [330], -210, p.V + 150)


@glyph("uni20AE", lsb=37, rsb=31)
def _tugrik(p):
    # ₮: T with two strokes crossing the stem, falling to the left
    W = 1181
    _, _, _, Hf, _, _ = stroke_levels(p)
    t = max(Hf, 40)
    cx = W / 2
    s = []
    for y in (250, 470):                                 # both below the bar at every weight
        s.append(_seg((cx - 330, y - 110), (cx + 330, y + 110), t))
    return U(C.G["T"][0](p), *s)


@glyph("uni20A8", lsb=64, rsb=50)
def _rupee_rs(p):
    # ₨: R followed by a superior-figure-sized S on the baseline
    from construct_extra import _scaled_mini_digit
    r = C.G["R"][0](p)
    s = _scaled_mini_digit(p, "S", 0)
    return U(r, shift(s, r.bounds[2] + 90 - s.bounds[0], 0))


@glyph("uni20AA", lsb=64, rsb=64)
def _sheqel(p):
    # ₪: an arch (∩) whose right leg stops short and a cup (∪) whose left leg stops short, interlocked
    W = 1500
    _, _, Vf, Hf, _, _ = stroke_levels(p)
    sv, sh = max(Vf, 44), max(Hf, 40)
    r = (min(p.rf[0], 260), min(p.rf[1], 260))
    xa = W * 0.67 + sv / 2                               # arch's right edge
    arch = clipT(sring(p, 0, -800, xa, T, r, sv, sh), 0, T)
    arch = D(arch, box(xa - sv - 1, -1, xa + 1, 330))
    cup = rot180(arch, W, T)
    return U(arch, cup)


@glyph("uni20BE", lsb=64, rsb=64)
def _lari(p):
    # ₾: an arch whose left leg runs into the base line, right leg open, a stem through the top
    W = 1300
    Vm, Hm, _, _, _, _ = stroke_levels(p)
    sv, sh = max(Vm, 46), max(Hm, 44)
    r = (min(p.rf[0], 330), min(p.rf[1], 330))
    top = 820
    arch = clipT(sring(p, 0, -800, W, top, r, sv, sh), sh, top)
    arch = D(arch, box(W - sv - 1, sh - 1, W + 1, 400))   # right leg ends near mid-height
    base = box(0, 0, W, sh)
    stem = box(W / 2 - sv / 2, 330, W / 2 + sv / 2, T)
    return U(arch, base, stem, box(0, sh - 1, sv, sh + 2))


@glyph("uni2113", lsb=64, rsb=50)
def _litre(p):
    # ℓ: a slanted stem whose foot bends right and turns up (script-l gesture in squircle form; never an L)
    Vm, Hm, _, _, _, _ = stroke_levels(p)
    sv, sh = max(Vm, 46), max(Hm, 44)
    W, yt = 330 + 1.5 * sv, max(250, sh + 150)            # the foot's counter stays open at every weight
    r = (min(W / 2, 215), min(yt, 250))
    ri, ki = p.inner(r, sv * 0.9, sh), p.ki_for(r, sv * 0.9, sh)
    foot = D(rrect(0, 0, W, yt, r, tl=0, tr=0),
             p.ctr(sv, sh, W - sv * 0.9, yt + 10, ri, k=ki, tl=0, tr=0))
    shape = U(box(0, yt - 5, sv, T), foot)
    return xform(shape, (1, 0, 0.2, 1, 0, 0))


def _compensated(p, name, sc, y0=0, weight=0.9):
    """A glyph scaled by sc with its stems compensated: its strokes are weight x the font's stems."""
    from construct import P
    raw = C.G[name][0](P(max(p.V * weight, 40) / sc, max(p.H * weight, 36) / sc))
    return xform(raw, (sc, 0, 0, sc, 0, y0))


@glyph("uni212E", lsb=64, rsb=64)
def _estimated(p):
    # ℮: the e-form (Ә turned half a turn), at 0.72 cap
    e = _compensated(p, "uni04D8", 0.72, weight=min(0.8, 170 / p.V))
    b = e.bounds
    return rot180(e, b[0] + b[2], b[1] + b[3])


@glyph("uni24B9", lsb=50, rsb=50)
def _circledD(p):
    # Ⓓ: a ring on the math axis, a lighter D (0.45 cap, 0.6 of the stem) centred inside
    _, _, Vf, _, _, _ = stroke_levels(p)
    S = 1060
    t = max(Vf * 0.8, 40)
    ring = D(rrect(0, AXIS - S / 2, S, AXIS + S / 2, (S / 2, S / 2), k=0.56),
             rrect(t, AXIS - S / 2 + t, S - t, AXIS + S / 2 - t, (S / 2 - t, S / 2 - t), k=0.56))
    d = _compensated(p, "D", 0.45, weight=min(0.6, 140 / p.V))
    b = d.bounds
    return U(ring, shift(d, S / 2 - (b[0] + b[2]) / 2, AXIS - (b[1] + b[3]) / 2))


@glyph("uni2016", lsb=80, rsb=80)
def _dblverticalbar(p):
    # ‖: two bars (the | stroke and extent)
    b = C.G["bar"][0](p)
    bb = b.bounds
    w = bb[2] - bb[0]
    return U(b, shift(b, w + max(w * 0.9, 120), 0))


def _mitred_polyline(pts, t):
    """Stroke of thickness t along a 3-point polyline, square ends, mitred corner."""
    h = t / 2

    def off(a, b, s):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = (-(b[1] - a[1]) / L * s, (b[0] - a[0]) / L * s)
        return (a[0] + n[0], a[1] + n[1]), (b[0] + n[0], b[1] + n[1])

    def meet(l1, l2):
        (x1, y1), (x2, y2) = l1; (x3, y3), (x4, y4) = l2
        d = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        u = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / d
        return (x1 + u * (x2 - x1), y1 + u * (y2 - y1))

    A, V, B = pts
    a_up, a_dn = off(A, V, h), off(A, V, -h)
    b_up, b_dn = off(V, B, h), off(V, B, -h)
    return poly([a_dn[0], meet(a_dn, b_dn), b_dn[1], b_up[1], meet(a_up, b_up), a_up[0]])


def _angle(p, left=True):
    # ⟨ ⟩: a mitred chevron as tall as the parentheses, ends cut flat at their height
    Vm, _, _, _, _, _ = stroke_levels(p)
    t = max(Vm * 0.9, 44)
    W, y0, y1 = 430, -100, 1100
    shape = clipT(_mitred_polyline([(W + 200, y1 + 380), (0, (y0 + y1) / 2), (W + 200, y0 - 380)], t), y0, y1, -500, 3000)
    shape = I(shape, box(-500, y0, W + t, y1))
    return shape if left else flip_x(shape, W + t)


@glyph("uni27E8", lsb=64, rsb=40)
def _langle(p):
    return _angle(p, True)


@glyph("uni27E9", lsb=40, rsb=64)
def _rangle(p):
    return _angle(p, False)


def _white(path_outer, inset_scale_center, t):
    """Outline version of a convex shape: the inner contour is the outer scaled about its incentre."""
    (cx, cy), r_in = inset_scale_center
    k = (r_in - t) / r_in
    return D(path_outer, xform(path_outer, (k, 0, 0, k, cx - k * cx, cy - k * cy)))


def _tri(S, H, yc=AXIS, x0=0):
    return [(x0, yc - H / 2), (x0 + S / 2, yc + H / 2), (x0 + S, yc - H / 2)]


def _incentre(pts):
    (ax, ay), (bx, by), (cx, cy) = pts
    a = math.dist((bx, by), (cx, cy)); b = math.dist((ax, ay), (cx, cy)); c = math.dist((ax, ay), (bx, by))
    s = a + b + c
    ix, iy = (a * ax + b * bx + c * cx) / s, (a * ay + b * by + c * cy) / s
    area = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2
    return (ix, iy), 2 * area / s


def _tri_glyph(p, small=False, white=False, turn=0):
    S, H = (920, 860) if not small else (560, 520)
    pts = _tri(S, H)
    if turn:
        pts = [((x - S / 2) * math.cos(math.radians(turn)) - (y - AXIS) * math.sin(math.radians(turn)) + S / 2,
                (x - S / 2) * math.sin(math.radians(turn)) + (y - AXIS) * math.cos(math.radians(turn)) + AXIS)
               for x, y in pts]
    shape = poly(pts)
    if white:
        Vm, _, _, _, _, _ = stroke_levels(p)
        _, _, Vf, _, _, _ = stroke_levels(p)
        ic = _incentre(pts)
        shape = _white(shape, ic, min(max(Vf * (0.8 if small else 1.0), 40), 0.38 * ic[1]))
    return shape


for _nm, _sm, _wh, _tn in [("uni25B3", False, True, 0), ("uni25B4", True, False, 0), ("uni25B5", True, True, 0),
                           ("uni25B7", False, True, -90), ("uni25B8", True, False, -90), ("uni25B9", True, True, -90),
                           ("uni25BD", False, True, 180), ("uni25BE", True, False, 180), ("uni25BF", True, True, 180),
                           ("uni25C1", False, True, 90), ("uni25C2", True, False, 90), ("uni25C3", True, True, 90)]:
    def _mk_tri(sm=_sm, wh=_wh, tn=_tn):
        return lambda p: _tri_glyph(p, sm, wh, tn)
    glyph(_nm, lsb=50, rsb=50)(_mk_tri())


@glyph("uni25AA", lsb=60, rsb=60)
def _smallsquare_black(p):
    s = SQ * 0.55
    return rrect(0, AXIS - s / 2, s, AXIS + s / 2, (90, 90))


@glyph("uni25AB", lsb=60, rsb=60)
def _smallsquare_white(p):
    Vm, Hm, _, _, _, _ = stroke_levels(p)
    s = SQ * 0.55
    _, _, Vf, Hf, _, _ = stroke_levels(p)
    return sring(p, 0, AXIS - s / 2, s, AXIS + s / 2, (90, 90), min(max(Vf * 0.8, 40), 0.19 * s),
                 min(max(Hf * 0.8, 38), 0.19 * s))


def _diamond(S=1000):
    return poly([(S / 2, AXIS - S / 2), (S, AXIS), (S / 2, AXIS + S / 2), (0, AXIS)])


@glyph("uni25C6", lsb=50, rsb=50)
def _diamond_black(p):
    return _diamond()


@glyph("uni25C7", lsb=50, rsb=50)
def _diamond_white(p):
    Vm, _, _, _, _, _ = stroke_levels(p)
    _, _, Vf, _, _, _ = stroke_levels(p)
    r_in = 500 / math.sqrt(2)
    return _white(_diamond(), ((500, AXIS), r_in), min(max(Vf, 40), 0.38 * r_in))


@glyph("uni25E6", lsb=70, rsb=70)
def _whitebullet(p):
    # ◦: ring the size of the bullet
    _, _, Vf, _, _, _ = stroke_levels(p)
    S, yc = 520, 480
    t = min(max(Vf * 0.9, 40), 0.19 * S)
    return D(rrect(0, yc - S / 2, S, yc + S / 2, (S / 2, S / 2), k=0.56),
             rrect(t, yc - S / 2 + t, S - t, yc + S / 2 - t, (S / 2 - t, S / 2 - t), k=0.56))


# ---- letters -------------------------------------------------------------------------

def _top_hook_left(p, x_stem):
    """African hook: the stem's top turns left in a squircle bend and drops a short terminal (Ɓ Ɗ)."""
    sv, sh = p.V, p.H
    reach = 240 + 0.3 * sv
    drop = 300
    r = (min(p.rf[0], 200), min(p.rf[1], 200))
    ri, ki = p.inner(r, sv * 0.8, sh), p.ki_for(r, sv * 0.8, sh)
    x0 = x_stem - reach
    return D(rrect(x0, T - drop - sh, x_stem + sv, T, r, tr=0, br=0, bl=0),
             p.ctr(x0 + sv * 0.8, T - drop - sh - 10, x_stem + sv + 10, T - sh, ri, k=ki, tr=0, br=0, bl=0))


@glyph("uni0181", lsb=40, rsb=59)
def _Bhook(p):
    return U(C.G["B"][0](p), _top_hook_left(p, 0))


@glyph("uni018A", lsb=40, rsb=64)
def _Dhook(p):
    return U(C.G["D"][0](p), _top_hook_left(p, 0))


def _flag_right(p, path):
    """Hook on the top end of a right arm (Ƙ Ƴ): the arm's top runs on to the right in a flag as thick as
    the letter's bars, its underside bending down in a squircle quarter, its end cut square."""
    b = I(path, box(-500, T - 2, 4000, T)).bounds
    xr = b[2]
    L = 330 + 0.4 * p.V
    th = p.H * 0.95
    ve = max(p.V * 0.75, 44)
    drop = 300 + 0.3 * p.H                               # the hook turns down well below the cap bar
    r = (min(p.rf[0], 220), min(p.rf[1], 220))
    flag = D(rrect(xr - 60, T - th - drop, xr + L, T, r, tl=0, bl=0, br=0),
             box(xr - 200, T - th - drop - 50, xr + L - ve, T - th))
    return U(path, flag)


@glyph("uni0198", lsb=64, rsb=18)
def _Khook(p):
    return _flag_right(p, C.G["K"][0](p))


@glyph("uni01B3", lsb=38, rsb=29)
def _Yhook(p):
    return _flag_right(p, C.G["Y"][0](p))


@glyph("uni0190", lsb=64, rsb=64)
def _OpenE(p):
    # Ɛ: open E, the figure 3 mirrored
    return flip_x(C.G["three"][0](p), 1168)


@glyph("uni0186", lsb=64, rsb=64)
def _OpenO(p):
    # Ɔ: open O, C mirrored
    return flip_x(C.G["C"][0](p), 1263)


@glyph("uni019D", lsb=40, rsb=64)
def _Nlefthook(p):
    # Ɲ: N whose left stem drops below the baseline and turns left
    ft = max(p.H * 0.8, 40)
    return U(C.G["N"][0](p), box(0, -FOOT_H, p.V, 2), box(-190, -FOOT_H, p.V, -FOOT_H + ft))


@glyph("uni0494", lsb=64, rsb=55)
def _CyrGheHook(p):
    # Ҕ: Г with the Ђ hook hanging from its stem
    dje = C.G["uni0402"][0](p)
    hook = I(shift(dje, -220, 0), box(p.V - 2, -500, 4000, 586))
    return U(C.G["Gamma"][0](p), hook)


@glyph("uni04A4", lsb=64, rsb=32)
def _CyrEnGhe(p):
    # Ҥ: Н whose right stem carries a bar running right at the top (ligature En-Ghe)
    return U(C.G["H"][0](p), box(1314 - p.V, T - p.H, 1314 + 380, T))


from construct_extra import _fraction  # noqa: E402

for _n, _a, _b in [("onethird", 1, 3), ("twothirds", 2, 3), ("oneeighth", 1, 8), ("threeeighths", 3, 8),
                   ("fiveeighths", 5, 8), ("seveneighths", 7, 8)]:
    def _mkf(a=_a, b=_b):
        return lambda p: _fraction(p, a, b)
    glyph(_n, lsb=50, rsb=50)(_mkf())
