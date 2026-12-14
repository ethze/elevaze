"""Rule-based construction of Pan-European All-Caps Greek (Phase 2A) and Cyrillic (Phase 2B).

Every glyph uses the exact squircle geometry, corner rules, and stroke hierarchy from
construct.py / construct_extra.py so Greek and Cyrillic blend seamlessly with Latin A-Z
across all 9 weights (Thin 100 - Black 900), Italic 10 deg, and Variable Fonts.
"""
import math
import pathops
from fontTools.pens.transformPen import TransformPen

import construct as C
from construct import (
    T, VB, HB, K_OUT,
    P, rrect, box, poly, U, D, I, to_cut, waist, Diag, between, clipT, glyph, ring, sscale,
)


def _xform(path, m):
    out = pathops.Path()
    path.draw(TransformPen(out.getPen(), m))
    return out


def _mirror_x(path, W):
    return _xform(path, (-1, 0, 0, 1, W, 0))


def _shift(path, dx, dy):
    return _xform(path, (1, 0, 0, 1, dx, dy))


def _accent_stroke(p):
    return max(min(p.V * 0.60, 185), 42)


# ======================================================================================
# PHASE 2A — MODERN GREEK MONOTONIC UPPERCASE (unique non-Latin shapes + tonos)
# ======================================================================================

@glyph("uni0384", lsb=35, rsb=35)
def _tonos(p):
    """Greek uppercase tonos (short crisp slightly-angled bar placed upper-left of vowels)."""
    sw = _accent_stroke(p)
    h = 265
    y0 = T - h
    dx = 48
    return poly([(0, y0), (dx, T), (dx + sw, T), (sw, y0)])


@glyph("Gamma", lsb=64, rsb=32)
def _Gamma(p):
    """Greek Capital Gamma (Γ) / Cyrillic Ghe (Г)."""
    return U(box(0, 0, p.V, T), box(0, T - p.H, 1050, T))


@glyph("Delta", lsb=37, rsb=37)
def _Delta_Greek(p):
    """Greek Capital Delta (Δ): exact A-angle triangle with crisp full-cap baseline."""
    W = 1360
    k = p.V / VB
    l = Diag((0 + 168 * k, 0), (W / 2 - 48 * k, T), 336, 336, p.V)
    r = Diag((W - 168 * k, 0), (W / 2 + 48 * k, T), 336, 336, p.V)
    hull = between(l, r, 0, T)
    apex = I(hull, box(-200, T - 220 * p.hk, W + 200, T))
    base = I(hull, box(-200, 0, W + 200, p.H))
    return clipT(U(l.path(), r.path(), apex, base), 0, T, 0, W)


@glyph("Theta", lsb=64, rsb=64)
def _Theta(p):
    """Greek Capital Theta (Θ): exact O squircle + a centred crossbar joined to both inner walls, so it
    never reads as an O with a floating dash. Bar height follows the middle-bar rule (E/H/B)."""
    W = 1364
    o_path = C.G["O"][0](p)
    bh = min(p.hm * 0.96, 195)
    bar = box(p.V - 1, 500 - bh / 2, W - p.V + 1, 500 + bh / 2)
    return U(o_path, bar)


@glyph("Lambda", lsb=37, rsb=37)
def _Lambda(p):
    """Greek Capital Lambda (Λ): exact A legs & apex without crossbar."""
    k = p.V / VB
    l = Diag((0 + 170 * k, 0), (748.75 - 50.75 * k, T), 340, 340, p.V)
    r = Diag((1510 - 172.5 * k, 0), (748.75 + 50.75 * k, T), 345, 345, p.V)
    hull = between(l, r, 0, T)
    apex = I(hull, box(-500, T - 227 * p.hk, 3000, T))
    return clipT(U(l.path(), r.path(), apex))


@glyph("Xi", lsb=64, rsb=64)
def _Xi(p):
    """Greek Capital Xi (Ξ): 3 stacked crisp horizontal bars, center slightly inset."""
    W = 1140
    ins = 100
    return U(
        box(0, T - p.H, W, T),
        box(ins, 500 - p.hm / 2, W - ins, 500 + p.hm / 2),
        box(0, 0, W, p.H),
    )


@glyph("Pi", lsb=64, rsb=64)
def _Pi_Greek(p):
    """Greek Capital Pi (Π) / Cyrillic Pe (П): full cap-height matching H/N."""
    W = 1280
    return U(box(0, 0, p.V, T), box(W - p.V, 0, W, T), box(0, T - p.H, W, T))


@glyph("Sigma", lsb=55, rsb=55)
def _Sigma_Greek(p):
    """Greek Capital Sigma (Σ): full cap-height letterform matching E/Z stroke weight."""
    W = 1150
    sv = min(p.V * 0.88, 290)
    sh = p.H
    y_mid = T / 2
    cx = 605
    top = box(0, T - sh, W, T)
    bot = box(0, 0, W, sh)
    w_h = sv * 1.24
    y_hi, y_lo = T - sh, sh
    s = (cx - w_h) / (y_hi - y_mid)
    x_up = lambda y: (y_hi - y) * s
    x_lo = lambda y: (y - y_lo) * s
    d_up = poly([(x_up(T - sh / 2), T - sh / 2), (x_up(T - sh / 2) + w_h, T - sh / 2),
                 (cx, y_mid), (cx - w_h, y_mid)])
    d_lo = poly([(cx - w_h, y_mid), (cx, y_mid),
                 (x_lo(sh / 2) + w_h, sh / 2), (x_lo(sh / 2), sh / 2)])
    return U(top, bot, clipT(U(d_up, d_lo), sh / 2, T - sh / 2, 0, W))


@glyph("Phi", lsb=60, rsb=60)
def _Phi(p):
    """Greek Capital Phi (Φ) / Cyrillic Ef (Ф): vertical stem + wide Extended squircle bowl."""
    W = 1480
    sv = min(p.V * 0.86, 295)
    sh = min(p.H * 0.88, 215)
    y0, y1 = 140, 860
    r = (280, 250)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    oval = D(
        rrect(0, y0, W, y1, r),
        p.ctr(sv, y0 + sh, W - sv, y1 - sh, ri, k=ki),
    )
    stem = box(W / 2 - sv / 2, 0, W / 2 + sv / 2, T)
    return U(oval, stem)


@glyph("Psi", lsb=55, rsb=55)
def _Psi(p):
    """Greek Capital Psi (Ψ): vertical center stem + wide Extended squircle U-cup."""
    W = 1440
    sv = min(p.V * 0.86, 295)
    sh = min(p.H * 0.88, 220)
    y_cup = 225
    r = (300, 290)
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    cup = D(
        rrect(0, y_cup, W, T, r, tl=0, tr=0),
        p.ctr(sv, y_cup + sh, W - sv, T + 50, ri, k=ki, tl=0, tr=0),
    )
    stem = box(W / 2 - sv / 2, 0, W / 2 + sv / 2, T)
    return U(cup, stem)


# ======================================================================================
# PHASE 2B — PAN-EUROPEAN CYRILLIC UPPERCASE (Russian, Ukrainian, Serbian, Bulgarian, ...)
# ======================================================================================

def _cyr_bowl_lower(p, x0, x1, y_top, sv=None, sh=None):
    """Helper: clean lower-right squircle bowl attached to left stem at x0 (used by Б, Ъ, Ь, Ы, Љ, Њ)."""
    sv = p.V if sv is None else sv
    sh = p.H * 0.94 if sh is None else sh
    r = (min(p.rb[0], (x1 - x0) * 0.42), min(p.rb[1], y_top * 0.44))
    ri, ki = p.inner(r, sv, sh), p.ki_for(r, sv, sh)
    return D(
        rrect(x0, 0, x1, y_top, r, tl=0, bl=0),
        p.ctr(x0 + sv, sh, x1 - sv, y_top - sh, ri, k=ki, tl=0, bl=0),
    )


def _cyr_leg_L(p, W, x_foot=250, sv=None, sh=None):
    """Authentic sweeping squircle left leg for Cyrillic Л, Љ: tall graceful curve, zero stubby boot."""
    sv = p.V if sv is None else sv
    sh_foot = min((p.H if sh is None else sh) * 0.72, 178)
    x_leg_r = x_foot + sv
    # Tall vertical radius (640) keeps inner curve huge & smooth even at Bold/Black (zero stair-step!)
    r_out = (min(255, x_foot * 0.98), 640)
    ri, ki = p.inner(r_out, sv, sh_foot), p.ki_for(r_out, sv, sh_foot)
    outer = rrect(0, 0, x_leg_r, T + 40, r_out, tl=0, tr=0, bl=0)
    inner_cut = p.ctr(-60, sh_foot, x_foot, T + 60, ri, k=ki, tl=0, tr=0, bl=0)
    return clipT(D(outer, inner_cut), 0, T, 0, W)


@glyph("uni0411", lsb=64, rsb=58)
def _CyrBe(p):
    """Cyrillic Capital Be (Б): left stem + crisp top bar + lower squircle bowl."""
    W_top = 1130
    W_bowl = 1180
    y_bowl = 636                                       # target Б: bowl to 0.636 cap
    stem_top = U(box(0, 0, p.V, T), box(0, T - p.H, W_top, T))
    bowl = _cyr_bowl_lower(p, 0, W_bowl, y_bowl)
    return U(stem_top, bowl)


def _lambda_legs(p, W, x0=0):
    """The Λ of A without its bar: outer feet at x0 and x0 + W, flat apex (target Л / Д structure)."""
    k = p.V / VB
    cx = x0 + W / 2 - 6.25
    l = Diag((x0 + 170 * k, 0), (cx - 50.75 * k, T), 340, 340, p.V)
    r = Diag((x0 + W - 172.5 * k, 0), (cx + 50.75 * k, T), 345, 345, p.V)
    apex = I(between(l, r, 0, T), box(-500, T - 227 * p.hk, 4000, T))
    return clipT(U(l.path(), r.path(), apex), 0, T)


CYR_FOOT_H = 185                                       # descender of Ц Щ Д feet (one rule)
CYR_SOFT_BOWL = 735                                    # target Ь Ъ Ы: the bowl reaches 0.735 cap


@glyph("uni0414", lsb=45, rsb=45)
def _CyrDe(p):
    """Cyrillic Capital De (Д), target structure: a Λ standing on the base bar, the bar's ends
    dropping into feet (same bar, foot depth and foot stroke as Ц)."""
    W = 1600
    inset = 140                                        # Λ feet sit inside the bar ends (target: 1597 bar, Λ ~1320)
    lam = _lambda_legs(p, W - 2 * inset, inset)
    base = box(0, 0, W, p.H)
    return U(lam, base, box(0, -CYR_FOOT_H, p.V, p.H), box(W - p.V, -CYR_FOOT_H, W, p.H))


@glyph("uni0416", lsb=35, rsb=35)
def _CyrZhe(p):
    """Cyrillic Capital Zhe (Ж): constant-silhouette W=2390 two-sided K sharing one centred stem.
    Keeps the Bold silhouette while keeping bw=3671 across all 9 weights."""
    k = p.V / VB
    W = 2390.0                                         # exact Bold width = 2 * 1354.5 - VB (319)
    cx = W / 2                                         # 1195.0 — centre of shared vertical stem
    sx0, sx1 = cx - p.V / 2, cx + p.V / 2              # shared stem [sx0, sx1]
    yu, yl = 500 - 140 * k, 500 + 140 * k              # arm-to-stem junction heights (matches K)
    x_up_r, x_lo_r = cx + 1149.5, W                    # outer right tips anchored at Bold silhouette
    # Reference slopes at Bold (k=1, sx1 = 1354.5) — identical to K's slopes
    m_up_b = ((x_up_r - 231.75) - (cx + VB / 2 + 46)) / (T - 360)
    m_lo_b = ((x_lo_r - 228.65) - (cx + VB / 2 + 27.6)) / 640
    su = sscale((sx1 + 46 * k, yu), (x_up_r - 231.75 * k, T), m_up_b, k)
    sl = sscale((x_lo_r - 228.65 * k, 0), (sx1 + 27.6 * k, yl), m_lo_b, k)
    wu0, wu1 = 415.5 * su, 463.5 * su
    wl0, wl1 = 457.3 * sl, 447.7 * sl
    up = Diag((sx1 + 46 * k, yu), (x_up_r - wu1 / 2 * k, T), wu0, wu1, p.V)
    lo = Diag((x_lo_r - wl0 / 2 * k, 0), (sx1 + 27.6 * k, yl), wl0, wl1, p.V)
    join = poly([(cx, yu), (cx, yl), (min(up.L(yl), lo.R(yl)), yl), (min(lo.L(yu), up.R(yu)), yu)])
    right = U(box(sx0, 0, sx1, T), clipT(up.path(), yu, T, cx), clipT(lo.path(), 0, yl, cx), join)
    return U(right, _mirror_x(right, W))


@glyph("uni0417", lsb=45, rsb=55)
def _CyrZe(p):
    """Cyrillic Capital Ze (З): crisp double-bowl squircle with waist matching B/3 DNA."""
    k, c = p.V / VB, 505
    m0, m1 = c - 102 * p.hk, c + 102 * p.hk
    Wu, Wl = 1170, 1200
    sh = p.H * 0.94
    up = D(
        rrect(0, c, Wu, T, p.rf, bl=0, br=waist(Wu - 1015, 165, k)),
        p.ctr(p.V, m1, Wu - p.V, T - sh, p.ri_f, bl=0),
        box(-1, c, p.V + 1, 655),
    )
    lo = D(
        rrect(0, 0, Wl, c, p.rf, tl=0, tr=waist(Wl - 1015, 210, k)),
        p.ctr(p.V, sh, Wl - p.V, m0, p.ri_f, tl=0),
        box(-1, 360, p.V + 1, c),
    )
    return D(U(up, lo), box(-1, m0, 455, m1))


@glyph("uni0418", lsb=64, rsb=64)
def _CyrI(p):
    """Cyrillic Capital I (И): exact mirrored N (diagonal bottom-left to top-right)."""
    return _mirror_x(C.G["N"][0](p), 1353)


@glyph("uni041B", lsb=37, rsb=37)
def _CyrEl(p):
    """Cyrillic Capital El (Л), target structure: Λ with A's legs and flat apex, 1383 wide."""
    return _lambda_legs(p, 1383)


@glyph("uni0423", lsb=55, rsb=64)
def _CyrU(p):
    """Cyrillic Capital U (У), target structure: the cup of Ч on top, its right stem running
    down into a squircle hook that turns left along the baseline and rises in a short terminal."""
    W = 1263
    gap = 43                                           # target У: terminal top 43 under the cup bottom
    y_cup = max(330, p.H + 87)                         # target У: cup bottom at 0.33 cap, the channel under it 87
    cup = D(rrect(0, y_cup, W, T, p.rb, tl=0, tr=0, br=0),
            p.ctr(p.V, y_cup + p.H, W - p.V, T + 50, p.ri_s, tl=0, tr=0, br=0))
    yt = y_cup - gap
    hook = D(rrect(0, 0, W, yt, (p.rb[0], min(p.rb[1], yt - 1)), tl=0, tr=0),
             p.ctr(p.V, p.H, W - p.V, yt + 50, (p.ri_s[0], min(p.ri_s[1], max(yt - p.H - 1, 5))), tl=0, tr=0))
    stem = box(W - p.V, yt - 1, W, T)                  # the hook carries the rounded bottom-right corner
    return U(cup, hook, stem)


@glyph("uni0426", lsb=64, rsb=40)
def _CyrTse(p):
    """Cyrillic Capital Tse (Ц): crisp square-bottomed П inverted + descending right foot."""
    W_body = 1297                                      # target Ц body; tail runs 182 past the right stem
    W = W_body + 182
    return U(
        box(0, 0, p.V, T),
        box(W_body - p.V, 0, W_body, T),
        box(0, 0, W, p.H),
        box(W - p.V, -CYR_FOOT_H, W, p.H),
    )


@glyph("uni0427", lsb=55, rsb=64)
def _CyrChe(p):
    """Cyrillic Capital Che (Ч): right vertical stem + upper-left squircle cup."""
    W = 1260
    y_cup = 305                                        # target Ч: cup bottom at 0.305 cap
    cup = D(
        rrect(0, y_cup, W, T, p.rb, tl=0, tr=0, br=0),
        p.ctr(p.V, y_cup + p.H, W - p.V, T + 50, p.ri_s, tl=0, tr=0, br=0),
    )
    stem = box(W - p.V, 0, W, T)
    return U(cup, stem)


@glyph("uni0428", lsb=64, rsb=64)
def _CyrSha(p):
    """Cyrillic Capital Sha (Ш): 3 crisp vertical stems on solid baseline bar."""
    W = 1666                                           # target Ш: three full stems
    sv = p.V
    return U(
        box(0, 0, sv, T),
        box(W / 2 - sv / 2, 0, W / 2 + sv / 2, T),
        box(W - sv, 0, W, T),
        box(0, 0, W, p.H),
    )


@glyph("uni0429", lsb=64, rsb=40)
def _CyrShcha(p):
    """Cyrillic Capital Shcha (Щ): Ш + crisp descending right tail matching Ц/Д."""
    W_body = 1666                                      # Ш + the Ц tail (182 past the last stem)
    W = W_body + 182
    sv = p.V
    return U(
        box(0, 0, sv, T),
        box(W_body / 2 - sv / 2, 0, W_body / 2 + sv / 2, T),
        box(W_body - sv, 0, W_body, T),
        box(0, 0, W, p.H),
        box(W - sv, -CYR_FOOT_H, W, p.H),
    )


@glyph("uni042A", lsb=35, rsb=58)
def _CyrHard(p):
    """Cyrillic Capital Hard Sign (Ъ): top-left horizontal flag + vertical stem + lower squircle bowl."""
    flag = 267
    W = flag + 1180
    y_bowl = CYR_SOFT_BOWL
    stem_flag = U(box(0, T - p.H, flag + p.V, T), box(flag, 0, flag + p.V, T))
    bowl = _cyr_bowl_lower(p, flag, W, y_bowl)
    return U(stem_flag, bowl)


@glyph("uni042B", lsb=64, rsb=64)
def _CyrYeru(p):
    """Cyrillic Capital Yeru (Ы): compact Ь + crisp separate right vertical stem."""
    W_soft = 1180                                      # target Ы: Ь body, a gap, a full right stem
    gap = max(96, 0.3 * p.V)
    soft = U(box(0, 0, p.V, T), _cyr_bowl_lower(p, 0, W_soft, CYR_SOFT_BOWL))
    r_stem = box(W_soft + gap, 0, W_soft + gap + p.V, T)
    return U(soft, r_stem)


@glyph("uni042C", lsb=64, rsb=58)
def _CyrSoft(p):
    """Cyrillic Capital Soft Sign (Ь): left vertical stem + lower squircle bowl."""
    W = 1180
    return U(box(0, 0, p.V, T), _cyr_bowl_lower(p, 0, W, CYR_SOFT_BOWL))


@glyph("uni042D", lsb=50, rsb=64)
def _CyrE(p):
    """Cyrillic Capital E (Э): mirrored C + crisp horizontal center bar (never pinches at Black)."""
    W = 1263
    c_mir = _mirror_x(C.G["C"][0](p), W)
    x_end = max(p.V + 85, 300)
    bar = box(x_end, 500 - p.hm / 2, W - p.V * 0.5, 500 + p.hm / 2)
    return U(c_mir, bar)


@glyph("uni042E", lsb=64, rsb=64)
def _CyrYu(p):
    """Cyrillic Capital Yu (Ю), target structure: stem + bar + the full O."""
    x_ring = 520
    bridge = box(p.V * 0.5, 500 - p.hm / 2, x_ring + p.V * 0.5, 500 + p.hm / 2)
    return U(box(0, 0, p.V, T), bridge, _shift(C.G["O"][0](p), x_ring, 0))


@glyph("uni0424", lsb=64, rsb=64)
def _CyrEf(p):
    """Cyrillic Capital Ef (Ф), target structure: a wide squircle bowl hanging from the cap
    line, split by the stem, which runs down to the baseline only (Greek Φ keeps its own form)."""
    W, y0 = 2050, 264                                  # target Ф: bowl bottom at 0.264 cap
    cx = W / 2
    c = max(110, p.rb[0] - p.V)                        # target Ф: tight counter corners at Bold; light weights keep
    ri = (min(p.ri_s[0], c), min(p.ri_s[1], c))        # an even stroke round the corner
    bowl = D(rrect(0, y0, W, T, p.rb),
             p.ctr(p.V, y0 + p.H, cx - p.V / 2, T - p.H, ri, tr=0, br=0),
             p.ctr(cx + p.V / 2, y0 + p.H, W - p.V, T - p.H, ri, tl=0, bl=0))
    return U(bowl, box(cx - p.V / 2, 0, cx + p.V / 2, y0 + p.H))


@glyph("uni042F", lsb=64, rsb=64)
def _CyrYa(p):
    """Cyrillic Capital Ya (Я): exact mirrored R (100% consistent curved-waist squircle DNA!)."""
    return _mirror_x(C.G["R"][0](p), 1210)


# ---- Ukrainian / Serbian / Macedonian Extensions -------------------------------------

@glyph("uni0404", lsb=64, rsb=50)
def _CyrUkYe(p):
    """Ukrainian Capital Ye (Є): exact C + crisp horizontal center bar (never pinches at Black)."""
    W = 1263
    c_path = C.G["C"][0](p)
    x_end = W - max(p.V + 85, 300)
    bar = box(p.V * 0.5, 500 - p.hm / 2, x_end, 500 + p.hm / 2)
    return U(c_path, bar)


@glyph("uni0490", lsb=64, rsb=40)
def _CyrGheUp(p):
    """Ukrainian Capital Ghe with Upturn (Ґ): Г + crisp upward tip on right end of top bar."""
    W = 1060
    sv_tip = min(p.V * 0.84, 290)
    return U(
        box(0, 0, p.V, T),
        box(0, T - p.H, W, T),
        box(W - sv_tip, T - p.H, W, T + 165),
    )


@glyph("uni040B", lsb=40, rsb=60)
def _CyrTshe(p):
    """Serbian Capital Tshe (Ћ): T top bar + left stem + lower-right squircle arch."""
    flag = 220
    W = flag + 1140
    y_arch = 585
    r = (p.rb[0], min(p.rb[1], 240))
    ri, ki = p.inner(r, p.V, p.H * 0.94), p.ki_for(r, p.V, p.H * 0.94)
    stem_top = U(box(0, T - p.H, flag + p.V + 310, T), box(flag, 0, flag + p.V, T))
    arch = D(
        rrect(flag, 0, W, y_arch, r, tl=0, bl=0, br=0),
        p.ctr(flag + p.V, -40, W - p.V, y_arch - p.H * 0.94, ri, k=ki, tl=0, bl=0, br=0),
    )
    return U(stem_top, arch)


@glyph("uni0402", lsb=40, rsb=55)
def _CyrDje(p):
    """Serbian Capital Dje (Ђ): T top bar + left stem + open descending squircle right hook."""
    flag = 220
    W = flag + 1140
    y_arch = 585
    y_bot = -185
    sh = p.H * 0.90
    sh_tail = min(p.H * 0.74, 180)
    r_top = (p.rb[0], min(p.rb[1], 235))
    r_bot = (230, 215)
    ri_t, ki_t = p.inner(r_top, p.V, sh), p.ki_for(r_top, p.V, sh)
    ri_b, ki_b = p.inner(r_bot, p.V, sh_tail), p.ki_for(r_bot, p.V, sh_tail)
    stem_top = U(box(0, T - p.H, flag + p.V + 310, T), box(flag, 0, flag + p.V, T))
    # Open right descending hook ending cleanly under the right half (wide clear gap from left stem!)
    x_tail = W - p.V - 205
    arch = D(
        rrect(flag, y_bot, W, y_arch, r_top, tl=0, bl=0, br=r_bot),
        p.ctr(flag + p.V, y_bot + sh_tail, W - p.V, y_arch - sh, ri_t, k=ki_t, tl=0, bl=0, br=ri_b),
        box(flag - 5, y_bot - 10, x_tail, 0),
        box(flag + p.V - 2, y_bot - 10, x_tail, y_bot + sh_tail + 10),
    )
    return U(stem_top, arch)


@glyph("uni0409", lsb=37, rsb=55)
def _CyrLje(p):
    """Serbian Capital Lje (Љ): the left leg and flat apex of the Л Λ running straight into the stem
    of a Ь (same leg slope as Л, same bowl rule as Ь)."""
    k = p.V / VB
    x_stem = 880
    l = Diag((170 * k, 0), (170 * k + 470, T), 340, 340, p.V)         # the Л leg slope
    apex_h = 227 * p.hk
    top = box(l.L(T) + 1, T - apex_h, x_stem + p.V, T)
    leg = clipT(l.path(), 0, T)
    soft = U(box(x_stem, 0, x_stem + p.V, T), _cyr_bowl_lower(p, x_stem, x_stem + 1180, CYR_SOFT_BOWL))
    return U(leg, I(top, box(l.L(T), 0, x_stem + p.V, T)), soft)


@glyph("uni040A", lsb=64, rsb=55)
def _CyrNje(p):
    """Serbian Capital Nje (Њ): ligature of Н + shared stem + Ь bowl."""
    W = 1680
    sv = min(p.V * 0.80, 280)
    sh = p.H * 0.92
    x_mid = 850
    left = U(
        box(0, 0, sv, T),
        box(0, 506 - 0.56 * sh, x_mid + sv, 506 + 0.56 * sh),
        box(x_mid, 0, x_mid + sv, T),
    )
    bowl = _cyr_bowl_lower(p, x_mid, W, CYR_SOFT_BOWL, sv=sv, sh=sh)
    return U(left, bowl)


@glyph("uni040F", lsb=64, rsb=64)
def _CyrDzhe(p):
    """Serbian Capital Dzhe (Џ): square-bottomed U + centered descending tick."""
    W = 1280
    foot_h = 185
    f_sv = min(p.V * 0.82, 265)
    return U(
        box(0, 0, p.V, T),
        box(W - p.V, 0, W, T),
        box(0, 0, W, p.H),
        box(W / 2 - f_sv / 2, -foot_h, W / 2 + f_sv / 2, p.H),
    )
