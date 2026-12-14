"""Build a weight family from Michroma-Regular (OFL) by offsetting outlines.

Weights and spacing are tuned against target measurements
(only stem thicknesses and sidebearing sizes were measured; no outlines are used).

Usage: .venv/bin/python -I build.py ["Family Name"] [Style ...]
Output: dist/ttf/*.ttf and dist/woff2/*.woff2
"""
import sys, os, math, unicodedata
import pathops
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import ttProgram
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autokern  # noqa: E402
import construct  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "source", "Michroma-Regular.ttf")
OUT = os.path.join(HERE, "dist")
FAMILY = sys.argv[1] if len(sys.argv) > 1 else "Elevaze"
# Google Fonts form; Michroma's line kept, as the OFL requires.
COPYRIGHT = ("Copyright 2026 The Elevaze Project Authors (https://github.com/ethze/elevaze). "
             "Copyright 2011 The Michroma Project Authors (https://github.com/googlefonts/Michroma-font)")

XH, CAP = 1152, 1536
V0, H0 = 192, 161          # Michroma Regular: vertical stem, horizontal stroke (font units)
DV_LOWER_MAX = 95          # lowercase horizontals stop growing here so e/a/s/g stay open
LOWER_DV_RATIO = 0.62      # lowercase horizontals grow slower than capitals
GLYPH_WEIGHT_SCALE = {"asterisk": 0.6, "asciicircum": 0.7, "at": 0.5, "currency": 0.35, "yen": 0.4, "notequal": 0.45, "Euro": 0.6}   # crowded glyphs get only part of the extra weight
KIND_WEIGHT_SCALE = {"mark": 0.55, "lower": 0.88, "upper": 1.0}  # accents and lowercase stay a bit lighter
MIN_GAP = 70              # apertures (S, e, a, 5, ...) and gaps (i dot) keep at least ~2x this open
SPACE_GROW = 0.17         # word space widens toward the target's (444 per 1000 cap height)

# Spacing: new sidebearing = SB_C*u + (1 - SB_M*u) * original.
# u = 1 reproduces the design target's spacing (straight ~64, round ~50, diagonal ~35 per 1000 cap height).
SB_C, SB_M = 37, 0.69
# Horizontal condensing per unit of u: heavier weights get narrower so Bold matches the target's widths.
COND = 0.123

# (weight class, style, vertical stem, cap horizontal stroke, spacing u)
# Bold = the measured design target: stem 319 / horizontal 245 per 1000 cap height.
WEIGHTS = [
    (100, "Thin",        96,  84, 0.0),
    (200, "ExtraLight", 135, 118, 0.05),
    (300, "Light",      181, 155, 0.12),
    (400, "Regular",    234, 196, 0.22),
    (500, "Medium",     304, 249, 0.45),
    (600, "SemiBold",   390, 310, 0.72),
    (700, "Bold",       490, 376, 1.0),
    (800, "ExtraBold",  545, 395, 1.05),
    (900, "Black",      600, 410, 1.1),
]


def glyph_path(glyphset, name):
    rec = DecomposingRecordingPen(glyphset)
    glyphset[name].draw(rec)
    p = pathops.Path()
    rec.replay(p.getPen())
    return p


def scaled(path, sx, sy):
    out = pathops.Path()
    path.draw(TransformPen(out.getPen(), (sx, 0, 0, sy, 0, 0)))
    return out


def _unit(v):
    l = math.hypot(*v)
    return (v[0] / l, v[1] / l) if l > 1e-9 else None


def corner_patches(path, d):
    """Miter wedges for the corners a round-join offset would round off.

    Outer contours are counter-clockwise (solid on the left). For growing (d>0) the
    convex corners get a wedge; for shrinking (d<0) the concave ones do. This keeps
    every corner sharp without the long miter spikes a plain miter stroke makes at
    acute concave corners (the apex of A's counter poked through the top).
    """
    rec = RecordingPen()
    path.draw(rec)
    contours, cur, start = [], [], None
    for op, pts in rec.value:
        if op == "moveTo":
            start = pts[0]; last = start; cur = []
        elif op in ("lineTo", "qCurveTo", "curveTo"):
            seq = [last] + list(pts)
            t0 = next((_unit((q[0] - seq[0][0], q[1] - seq[0][1])) for q in seq[1:] if _unit((q[0] - seq[0][0], q[1] - seq[0][1]))), None)
            t1 = next((_unit((seq[-1][0] - q[0], seq[-1][1] - q[1])) for q in reversed(seq[:-1]) if _unit((seq[-1][0] - q[0], seq[-1][1] - q[1]))), None)
            if t0 and t1:
                cur.append((seq[0], seq[-1], t0, t1))
            last = pts[-1]
        elif op in ("closePath", "endPath"):
            if start is not None and _unit((start[0] - last[0], start[1] - last[1])):
                t = _unit((start[0] - last[0], start[1] - last[1]))
                cur.append((last, start, t, t))
            contours.append(cur); cur = []
    out = pathops.Path()
    pen = out.getPen()
    a = abs(d)
    for segs in contours:
        n = len(segs)
        for i in range(n):
            V = segs[i][1]
            tin, tout = segs[i][3], segs[(i + 1) % n][2]
            cross = tin[0] * tout[1] - tin[1] * tout[0]
            convex = cross > 0.17
            concave = cross < -0.17
            if not ((d > 0 and convex) or (d < 0 and concave)):
                continue
            # outward normal (solid on the left) for growing, inward for shrinking
            sgn = 1 if d > 0 else -1
            nin = (sgn * tin[1], -sgn * tin[0])
            nout = (sgn * tout[1], -sgn * tout[0])
            dot = nin[0] * nout[0] + nin[1] * nout[1]
            if 1 + dot < 1e-6:
                continue
            k = a / (1 + dot)
            M = (V[0] + k * (nin[0] + nout[0]), V[1] + k * (nin[1] + nout[1]))
            if math.hypot(M[0] - V[0], M[1] - V[1]) > 6 * a:
                continue
            pen.moveTo(V)
            pen.lineTo((V[0] + a * nin[0], V[1] + a * nin[1]))
            pen.lineTo(M)
            pen.lineTo((V[0] + a * nout[0], V[1] + a * nout[1]))
            pen.closePath()
    if not len(out):
        return out
    try:
        return pathops.simplify(out, fix_winding=True)
    except pathops.PathOpsError:
        return out


def offset_path(path, dh, dv, sx=1.0):
    """Condense by sx, then grow (d>0) or shrink (d<0) by dh horizontally and dv vertically, corners kept sharp."""
    if dh == 0:
        return pathops.simplify(scaled(path, sx, 1), clockwise=True)
    if abs(dv) < 1:
        dv = math.copysign(1, dh)
    r = dh / dv
    p = pathops.simplify(scaled(path, sx, r), clockwise=False)  # elliptical offset via y-stretched space
    s = pathops.Path(p)
    s.stroke(2 * abs(dh), pathops.LineCap.BUTT_CAP, pathops.LineJoin.ROUND_JOIN, 4)
    s.convertConicsToQuads()
    patches = corner_patches(p, dh)
    if dh > 0:
        res = pathops.op(p, s, pathops.PathOp.UNION, fix_winding=True)
        if len(patches):
            res = pathops.op(res, patches, pathops.PathOp.UNION, fix_winding=True)
    else:
        if len(patches):
            s = pathops.op(s, patches, pathops.PathOp.UNION, fix_winding=True)
        res = pathops.op(p, s, pathops.PathOp.DIFFERENCE, fix_winding=True)
    res = pathops.simplify(res, clockwise=True)
    return scaled(res, 1, 1 / r)


def ncontours(path):
    """(outer contours, holes): merging parts and closing apertures both change it."""
    rec = RecordingPen()
    pathops.simplify(path, clockwise=True).draw(rec)
    outers = holes = 0
    pts = []
    def flush():
        nonlocal outers, holes
        if len(pts) > 2:
            area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
            if area < 0: outers += 1
            else: holes += 1
    for op, args in rec.value:
        if op == "moveTo":
            pts = [args[0]]
        elif op in ("lineTo", "qCurveTo", "curveTo"):
            pts.extend(args)
        else:
            flush(); pts = []
    return outers, holes


def keep_open(src, dh, dv, sx):
    """Lower the weight gain of a glyph until no aperture closes and no separate parts merge.

    The test grows the outline by an extra MIN_GAP: if that changes the number of
    contours, a gap would end up narrower than 2*MIN_GAP. Horizontal strokes give way
    first (most apertures are vertical slits), then the whole glyph.
    """
    n0 = ncontours(pathops.simplify(scaled(src, sx, 1)))
    test = lambda h, v, m: ncontours(offset_path(src, h + m, max(v, 0) + m, sx)) == n0
    gap = MIN_GAP
    if not test(0, 0, gap):
        # the glyph's own gaps are narrower than 2*MIN_GAP: keep ~75% of what Michroma has
        lo, hi = 0.0, gap
        for _ in range(8):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if test(0, 0, mid) else (lo, mid)
        gap = lo * 0.75
    ok = lambda h, v: test(h, v, gap)
    if ok(dh, dv):
        return dh, dv
    lo, hi = 0.0, 1.0
    if ok(dh, 0):
        for _ in range(7):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if ok(dh, dv * mid) else (lo, mid)
        return dh, dv * lo
    for _ in range(7):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ok(dh * mid, 0) else (lo, mid)
    return dh * lo, 0.0


def dv_for(h_target):
    """Vertical offset that gives h_target horizontal strokes after squeezing back to cap height."""
    return CAP * (h_target - H0) / (2 * (CAP - h_target))


def make_ymap(kind, dv):
    """Map offset-space y back so baseline / x-height / cap height stay put."""
    if kind == "mark" or dv == 0:
        return lambda y: y
    if kind == "upper":
        s = CAP / (CAP + 2 * dv)
        return lambda y: (y + dv) * s
    s = XH / (XH + 2 * dv)
    def f(y):
        if y <= XH + dv:
            return (y + dv) * s
        return y - dv  # ascenders: keep reaching cap height
    return f


FORCE_UPPER = {"asciicircum", "asciitilde"}   # moved up to cap height, but still weighted like capitals


def classify(name, uni, bounds):
    if name in FORCE_UPPER:
        return "upper"
    base = name.split(".")[0]
    if uni is not None:
        cat = unicodedata.category(chr(uni))
        if cat == "Ll":
            return "lower"
        if cat in ("Mn", "Sk"):
            return "mark"
    elif base and len(base) == 1 and base.islower():
        return "lower"
    if "comb" in name or name.startswith("uni03"):
        return "mark"
    if bounds and bounds[1] >= 900:
        return "mark"
    return "upper"


# Character set: Western + Central/Eastern European (full Latin-1 & Latin Extended-A), Turkish, Romanian,
# Vietnamese, plus modern currency, math & typographic symbols.
CHARSET_RANGES = [
    (0x0020, 0x007E), (0x00A0, 0x00AC), (0x00AE, 0x00FF),
    (0x0100, 0x017F), (0x01A0, 0x01A1), (0x01AF, 0x01B0), 0x0192,
    (0x0218, 0x021B), (0x02C6, 0x02C7), (0x02D8, 0x02D9), (0x02DB, 0x02DD), (0x1EA0, 0x1EF9),
    # Pan-European Phase 2A: Modern Greek Monotonic (Upper + Lower mapped to Upper)
    (0x0384, 0x0386), (0x0388, 0x038A), 0x038C, (0x038E, 0x03A1), (0x03A3, 0x03CE),
    # Pan-European Phase 2B: Cyrillic (Russian, Ukrainian, Belarusian, Serbian, Bulgarian, Macedonian)
    (0x0400, 0x045F), (0x0490, 0x0491),
    0x1E9E,
    (0x2010, 0x2011), (0x2013, 0x2015), (0x2018, 0x201A), (0x201C, 0x201E), (0x2020, 0x2022), 0x2026,
    0x2030, (0x2039, 0x203A), 0x2044, 0x2070, (0x2074, 0x2079), (0x2080, 0x2089),
    (0x20AB, 0x20AC), 0x2116, 0x2122, 0x2202, 0x2206, 0x220F, 0x2211,
    0x2212, (0x2219, 0x221A), 0x221E, 0x222B, 0x2248, 0x2260, (0x2264, 0x2265), 0x25CA,
    # Phase 3: arrows, currencies, technical symbols
    (0x2190, 0x2199), 0x20A6, 0x20A9, 0x20B1, 0x20B4, (0x20B8, 0x20BA), 0x20BC, 0x20BD, 0x20BF,
    (0x2032, 0x2033), 0x2103, 0x2109, 0x2205, 0x2300, 0x2713, 0x2717,
    (0x25A0, 0x25A1), 0x25B2, 0x25B6, 0x25BC, 0x25C0, 0x25CB, 0x25CF,
    # Phase 3: Asian Cyrillic (Kazakh, Uzbek, Tatar, Bashkir, Kyrgyz, Tajik, Azerbaijani, Chuvash, Altai, ...)
    (0x0492, 0x0493), (0x0496, 0x049D), (0x04A0, 0x04A3), (0x04AA, 0x04AB), (0x04AE, 0x04B3),
    (0x04B6, 0x04BB), (0x04C0, 0x04C2), 0x04CF, (0x04D0, 0x04D3), (0x04D6, 0x04DF), (0x04E2, 0x04F5),
    (0x04F8, 0x04F9),
    # Phase 3: Greek polytonic (Greek Extended) + polytonic combining marks
    0x0313, 0x0314, 0x0342, 0x0343, 0x0345,
    # Phase 4 (GF Core/Plus): combining marks + mark feature, missing letters, Greek punctuation
    (0x0300, 0x0304), (0x0306, 0x030D), 0x031B, 0x0323, (0x0326, 0x0329), 0x0344, 0x0358,
    0x0237, 0x02BC, 0x02DA, 0x0374, 0x0375, 0x037A, 0x037E, 0x0387, 0x03CF, 0x03D7,
    (0x01CD, 0x01DC), (0x01F8, 0x01F9), (0x1E3E, 0x1E3F), (0x1E44, 0x1E45), (0x1E62, 0x1E63),
    (0x1E80, 0x1E85), 0x1D3A, 0x207F, 0x2126, 0x25CC,
    # Phase 4 (GF Plus): symbols, African and Cyrillic letters
    0x0E3F, 0x2016, 0x20A1, 0x20A8, 0x20AA, 0x20AD, 0x20AE, 0x20B2, 0x20B5, 0x20BE, 0x2113, 0x212E,
    (0x2153, 0x2154), (0x215B, 0x215E), 0x24B9, (0x25AA, 0x25AB), (0x25B3, 0x25B5), (0x25B7, 0x25B9),
    (0x25BD, 0x25BF), (0x25C1, 0x25C3), (0x25C6, 0x25C7), 0x25E6, (0x27E8, 0x27E9),
    (0x0181, 0x0181), 0x0186, 0x018A, 0x0190, (0x0198, 0x0199), 0x019D, (0x01B3, 0x01B4),
    0x0253, 0x0254, 0x0257, 0x025B, 0x0272, (0x0494, 0x0495), (0x04A4, 0x04A5), (0x04D4, 0x04D5),
] + [c for c in range(0x1F00, 0x1FFF) if __import__("unicodedata").name(chr(c), None)]
CHARSET = sorted(c for r in CHARSET_RANGES for c in (range(r[0], r[1] + 1) if isinstance(r, tuple) else [r]))
# code points drawn with another glyph of the font
ALIASES = {
    0x00DF: 0x1E9E,   # ß -> capital sharp S
    0x0110: 0x00D0,   # Đ -> Eth (identical crossbarred D in caps-only display)
    0x0111: 0x00D0,   # đ -> Eth
    0x0131: 0x0049,   # ı (Turkish dotless i) -> I (while İ U+0130 keeps its dot!)
    0x0138: 0x004B,   # ĸ -> K
    0x0149: 0x004E,   # ŉ -> N
    0x017F: 0x0053,   # ſ -> S
    0x2015: 0x2014,   # ― Horizontal Bar -> — emdash
    0x2219: 0x00B7,   # ∙ -> ·
    0x2205: 0x2300,   # ∅ empty set -> ⌀ diameter (same ring + slash)
    0x2126: 0x03A9,   # Ω ohm -> Ω omega
    0x2010: 0x002D, 0x2011: 0x002D,   # Unicode hyphen, non-breaking hyphen
    0x02BC: 0x2019,   # ʼ modifier apostrophe -> ’
    0x037E: 0x003B,   # ; Greek question mark -> ;
    0x0387: 0x00B7,   # · ano teleia -> ·
    0x0374: 0x2032,   # ʹ Greek numeral sign -> ′
    0x0237: 0x004A,   # ȷ dotless j -> J (caps-only)
    0x1D3A: 0x207F,   # ᴺ modifier capital N -> ⁿ (both show the superior N)
    0x04AF: 0x04AE,   # ү -> Ү (straight U = Y)
    0x04CF: 0x04C0,   # ӏ -> Ӏ (palochka = I)
    0x1FEE: 0x0385,   # ΅ (Greek Extended dialytika oxia) -> ΅
    # dialytika + accent exist only as lowercase; Greek capitals drop accents but keep the dialytika
    0x0390: 0x03AA, 0x1FD2: 0x03AA, 0x1FD3: 0x03AA, 0x1FD7: 0x03AA,   # ΐ ῒ ΐ ῗ -> Ϊ
    0x03B0: 0x03AB, 0x1FE2: 0x03AB, 0x1FE3: 0x03AB, 0x1FE7: 0x03AB,   # ΰ ῢ ΰ ῧ -> Ϋ
    0x1FEF: 0x0060,   # ` varia -> grave
    0x1FFD: 0x00B4,   # ´ oxia -> acute
}
# Greek Extended lowercase with iota subscript: their single-character titlecase (capital + prosgegrammeni)
for _c in range(0x1F80, 0x1FFF):
    _ch = chr(_c)
    if __import__("unicodedata").name(_ch, None) and _ch.islower() and len(_ch.upper()) != 1 and len(_ch.title()) == 1:
        ALIASES[_c] = ord(_ch.title())

# Direct Unicode mappings for newly constructed base glyphs & exact Pan-European homoglyphs
EXTRA_BASE_CMAP = {
    0x0126: "Hbar",
    0x014A: "Eng",
    0x0166: "Tbar",
    0x01A0: "Ohorn",
    0x01AF: "Uhorn",
    # Greek uppercase (exact homoglyphs + unique constructed letters)
    0x0384: "uni0384",
    0x0391: "A", 0x0392: "B", 0x0393: "Gamma", 0x0394: "Delta", 0x0395: "E",
    0x0396: "Z", 0x0397: "H", 0x0398: "Theta", 0x0399: "I", 0x039A: "K",
    0x039B: "Lambda", 0x039C: "M", 0x039D: "N", 0x039E: "Xi", 0x039F: "O",
    0x03A0: "Pi", 0x03A1: "P", 0x03A3: "Sigma", 0x03A4: "T", 0x03A5: "Y",
    0x03A6: "Phi", 0x03A7: "X", 0x03A8: "Psi", 0x03A9: "uni03A9", 0x03C0: "pi",
    # Cyrillic uppercase (exact homoglyphs + unique constructed letters)
    0x0402: "uni0402", 0x0404: "uni0404", 0x0405: "S", 0x0406: "I", 0x0408: "J",
    0x0409: "uni0409", 0x040A: "uni040A", 0x040B: "uni040B", 0x040F: "uni040F",
    0x0410: "A", 0x0411: "uni0411", 0x0412: "B", 0x0413: "Gamma", 0x0414: "uni0414",
    0x0415: "E", 0x0416: "uni0416", 0x0417: "uni0417", 0x0418: "uni0418",
    0x041A: "K", 0x041B: "uni041B", 0x041C: "M", 0x041D: "H", 0x041E: "O",
    0x041F: "Pi", 0x0420: "P", 0x0421: "C", 0x0422: "T", 0x0423: "uni0423",
    0x0424: "uni0424", 0x0425: "X", 0x0426: "uni0426", 0x0427: "uni0427",
    0x0428: "uni0428", 0x0429: "uni0429", 0x042A: "uni042A", 0x042B: "uni042B",
    0x042C: "uni042C", 0x042D: "uni042D", 0x042E: "uni042E", 0x042F: "uni042F",
    0x0490: "uni0490",
    # OpenType Phase 1 Unicode mappings
    0x2044: "fraction",
    0x20AB: "uni20AB",
    0x2070: "zero.numr",
    0x2074: "four.numr",
    0x2075: "five.numr",
    0x2076: "six.numr",
    0x2077: "seven.numr",
    0x2078: "eight.numr",
    0x2079: "nine.numr",
    0x2080: "zero.subs",
    0x2081: "one.subs",
    0x2082: "two.subs",
    0x2083: "three.subs",
    0x2084: "four.subs",
    0x2085: "five.subs",
    0x2086: "six.subs",
    0x2087: "seven.subs",
    0x2088: "eight.subs",
    0x2089: "nine.subs",
    # Phase 3: arrows, currencies, technical symbols (construct_more.py)
    0x2190: "arrowleft", 0x2191: "arrowup", 0x2192: "arrowright", 0x2193: "arrowdown",
    0x2194: "arrowboth", 0x2195: "arrowupdn", 0x2196: "uni2196", 0x2197: "uni2197",
    0x2198: "uni2198", 0x2199: "uni2199",
    0x20A6: "uni20A6", 0x20A9: "uni20A9", 0x20B1: "uni20B1", 0x20B4: "uni20B4", 0x20B8: "uni20B8",
    0x20B9: "uni20B9", 0x20BA: "uni20BA", 0x20BC: "uni20BC", 0x20BD: "uni20BD", 0x20BF: "uni20BF",
    0x2032: "minute", 0x2033: "second", 0x2300: "uni2300", 0x2713: "uni2713", 0x2717: "uni2717",
    0x25A0: "uni25A0", 0x25A1: "uni25A1", 0x25B2: "uni25B2", 0x25B6: "uni25B6", 0x25BC: "uni25BC",
    0x25C0: "uni25C0", 0x25CB: "uni25CB", 0x25CF: "uni25CF",
    # Phase 3: Asian Cyrillic capitals (constructed + homoglyphs)
    0x0492: "uni0492", 0x0496: "uni0496", 0x0498: "uni0498", 0x049A: "uni049A", 0x049C: "uni049C",
    0x04A0: "uni04A0", 0x04A2: "uni04A2", 0x04AA: "uni04AA", 0x04AE: "Y", 0x04B0: "uni04B0",
    0x04B2: "uni04B2", 0x04B6: "uni04B6", 0x04B8: "uni04B8", 0x04BA: "uni04BA", 0x04C0: "I",
    0x04D8: "uni04D8", 0x04E8: "Theta",
    # Phase 3: Greek polytonic spacing marks and combining marks
    0x1FBD: "grk_psili", 0x1FBE: "grk_adscript", 0x1FBF: "grk_psili", 0x1FC0: "grk_peri",
    0x1FC1: "grk_dialytikaperi", 0x1FCD: "grk_psilivaria", 0x1FCE: "grk_psilioxia",
    0x1FCF: "grk_psiliperi", 0x1FDD: "grk_dasiavaria", 0x1FDE: "grk_dasiaoxia", 0x1FDF: "grk_dasiaperi",
    0x1FED: "grk_dialytikavaria", 0x1FFE: "grk_dasia",
    0x0313: "psilicomb", 0x0343: "psilicomb", 0x0314: "dasiacomb", 0x0342: "tildecomb",
    0x0345: "ypogegrammenicomb",
    # Phase 4: combining marks (positioned by mark/mkmk), new letters and symbols
    0x0300: "gravecomb", 0x0301: "acutecomb", 0x0302: "uni0302", 0x0303: "tildecomb", 0x0304: "uni0304",
    0x0306: "uni0306", 0x0307: "uni0307", 0x0308: "uni0308", 0x0309: "uni0309",
    0x030A: "uni030A", 0x030B: "uni030B", 0x030C: "uni030C", 0x030D: "uni030D", 0x031B: "horncomb",
    0x0323: "uni0323", 0x0326: "uni0326", 0x0327: "uni0327", 0x0328: "uni0328", 0x0329: "uni0329",
    0x0344: "uni0344", 0x0358: "uni0358",
    0x0375: "uni0375", 0x03CF: "uni03CF", 0x207F: "N.sups", 0x25CC: "uni25CC",
    0x0E3F: "uni0E3F", 0x2016: "uni2016", 0x20A1: "uni20A1", 0x20A8: "uni20A8", 0x20AA: "uni20AA",
    0x20AD: "uni20AD", 0x20AE: "uni20AE", 0x20B2: "uni20B2", 0x20B5: "uni20B5", 0x20BE: "uni20BE",
    0x2113: "uni2113", 0x212E: "uni212E", 0x2153: "onethird", 0x2154: "twothirds", 0x215B: "oneeighth",
    0x215C: "threeeighths", 0x215D: "fiveeighths", 0x215E: "seveneighths", 0x24B9: "uni24B9",
    0x25AA: "uni25AA", 0x25AB: "uni25AB", 0x25B3: "uni25B3", 0x25B4: "uni25B4", 0x25B5: "uni25B5",
    0x25B7: "uni25B7", 0x25B8: "uni25B8", 0x25B9: "uni25B9", 0x25BD: "uni25BD", 0x25BE: "uni25BE",
    0x25BF: "uni25BF", 0x25C1: "uni25C1", 0x25C2: "uni25C2", 0x25C3: "uni25C3", 0x25C6: "uni25C6",
    0x25C7: "uni25C7", 0x25E6: "uni25E6", 0x27E8: "uni27E8", 0x27E9: "uni27E9",
    0x0181: "uni0181", 0x0186: "uni0186", 0x018A: "uni018A", 0x0190: "uni0190", 0x0198: "uni0198",
    0x019D: "uni019D", 0x01B3: "uni01B3", 0x0494: "uni0494", 0x04A4: "uni04A4", 0x04D4: "AE",
}

# Unencoded OpenType alternate glyphs preserved across subsetting for GSUB features
KEEP_UNENCODED_GLYPHS = [
    "zero.zero", "zero.dot",
    "one.numr", "two.numr", "three.numr",
    "zero.dnom", "one.dnom", "two.dnom", "three.dnom", "four.dnom",
    "five.dnom", "six.dnom", "seven.dnom", "eight.dnom", "nine.dnom",
]

# Declarative uppercase composites for Latin Extended-A, Turkish, Romanian & Vietnamese:
#   (cp, glyph_name, base_glyph, [(mark, mode, dx_font, dy_font), ...])
#   mode: "top" (center over base, y=+384 or +444 for gravecomb), "bot" (center, y=0),
#         "ogonek" (bottom-right of base, y=0), "lcaron" (L upper-right pocket, y=0), "side" (side-by-side)
def _vn_combo(cp, name, base, m1, m2):
    """Build clean Vietnamese double-diacritic placement (nested on slopes or compactly stacked)."""
    if m2 == "uni0323":  # dot below + upper accent -> zero collision!
        return (cp, name, base, [(m1, "top", 0, 0), ("uni0323", "bot", 0, 0)])
    if m1 == "uni0302":  # circumflex + tone (clean white separation across all 9 weights)
        if m2 == "acutecomb":  return (cp, name, base, [(m1, "top", 0, 0), (m2, "top", 565, 275)])
        if m2 == "gravecomb":  return (cp, name, base, [(m1, "top", 0, 0), (m2, "top", -565, 275)])
        if m2 == "uni0309":    return (cp, name, base, [(m1, "top", 0, 0), (m2, "top", 470, 220)])
        if m2 == "tildecomb":  return (cp, name, base, [(m1, "top", 0, 0), (m2, "top", 0, 410)])
    if m1 == "uni0306":  # breve + tone
        if m2 == "acutecomb":  return (cp, name, base, [(m1, "top", 0, 0), (m2, "top", 230, 385)])
        if m2 == "gravecomb":  return (cp, name, base, [(m1, "top", 0, 0), (m2, "top", -230, 385)])
        if m2 == "uni0309":    return (cp, name, base, [(m1, "top", 0, 0), (m2, "top", 0, 395)])
        if m2 == "tildecomb":  return (cp, name, base, [(m1, "top", 0, 0), (m2, "top", 0, 395)])
    raise ValueError((m1, m2))

EXTENDED_COMPOSITES = [
    # Latin Extended-A uppercase composites (Polish, Czech, Slovak, Hungarian, Turkish, Baltic, Maltese, Welsh, Esperanto)
    (0x0100, "Amacron", "A", [("uni0304", "top", 0, 0)]),
    (0x0102, "Abreve", "A", [("uni0306", "top", 0, 0)]),
    (0x0104, "Aogonek", "A", [("uni0328", "ogonek", 0, 0)]),
    (0x0106, "Cacute", "C", [("acutecomb", "top", 0, 0)]),
    (0x0108, "Ccircumflex", "C", [("uni0302", "top", 0, 0)]),
    (0x010A, "Cdotaccent", "C", [("uni0307", "top", 0, 0)]),
    (0x010C, "Ccaron", "C", [("uni030C", "top", 0, 0)]),
    (0x010E, "Dcaron", "D", [("uni030C", "top", 0, 0)]),
    (0x0112, "Emacron", "E", [("uni0304", "top", 0, 0)]),
    (0x0114, "Ebreve", "E", [("uni0306", "top", 0, 0)]),
    (0x0116, "Edotaccent", "E", [("uni0307", "top", 0, 0)]),
    (0x0118, "Eogonek", "E", [("uni0328", "ogonek", 0, 0)]),
    (0x011A, "Ecaron", "E", [("uni030C", "top", 0, 0)]),
    (0x011C, "Gcircumflex", "G", [("uni0302", "top", 0, 0)]),
    (0x011E, "Gbreve", "G", [("uni0306", "top", 0, 0)]),
    (0x0120, "Gdotaccent", "G", [("uni0307", "top", 0, 0)]),
    (0x0122, "Gcommaaccent", "G", [("uni0326", "bot", 0, 0)]),
    (0x0124, "Hcircumflex", "H", [("uni0302", "top", 0, 0)]),
    (0x0128, "Itilde", "I", [("tildecomb", "top", 0, 0)]),
    (0x012A, "Imacron", "I", [("uni0304", "top", 0, 0)]),
    (0x012C, "Ibreve", "I", [("uni0306", "top", 0, 0)]),
    (0x012E, "Iogonek", "I", [("uni0328", "ogonek", 0, 0)]),
    (0x0130, "Idotaccent", "I", [("uni0307", "top", 0, 0)]),
    (0x0132, "IJ", "I", [("J", "side", 0, 0)]),
    (0x0134, "Jcircumflex", "J", [("uni0302", "top", 0, 0)]),
    (0x0136, "Kcommaaccent", "K", [("uni0326", "bot", 0, 0)]),
    (0x0139, "Lacute", "L", [("acutecomb", "top", 0, 0)]),
    (0x013B, "Lcommaaccent", "L", [("uni0326", "bot", 0, 0)]),
    (0x013D, "Lcaron", "L", [("uni030C.alt", "lcaron", 0, 0)]),
    (0x013F, "Ldot", "L", [("periodcentered", "lcaron", -130, 120)]),
    (0x0143, "Nacute", "N", [("acutecomb", "top", 0, 0)]),
    (0x0145, "Ncommaaccent", "N", [("uni0326", "bot", 0, 0)]),
    (0x0147, "Ncaron", "N", [("uni030C", "top", 0, 0)]),
    (0x014C, "Omacron", "O", [("uni0304", "top", 0, 0)]),
    (0x014E, "Obreve", "O", [("uni0306", "top", 0, 0)]),
    (0x0150, "Ohungarumlaut", "O", [("uni030B", "top", 0, 0)]),
    (0x0154, "Racute", "R", [("acutecomb", "top", 0, 0)]),
    (0x0156, "Rcommaaccent", "R", [("uni0326", "bot", 0, 0)]),
    (0x0158, "Rcaron", "R", [("uni030C", "top", 0, 0)]),
    (0x015A, "Sacute", "S", [("acutecomb", "top", 0, 0)]),
    (0x015C, "Scircumflex", "S", [("uni0302", "top", 0, 0)]),
    (0x015E, "Scedilla", "S", [("uni0327", "bot", 0, 0)]),
    (0x0160, "Scaron", "S", [("uni030C", "top", 0, 0)]),
    (0x0164, "Tcaron", "T", [("uni030C", "top", 0, 0)]),
    (0x0168, "Utilde", "U", [("tildecomb", "top", 0, 0)]),
    (0x016A, "Umacron", "U", [("uni0304", "top", 0, 0)]),
    (0x016C, "Ubreve", "U", [("uni0306", "top", 0, 0)]),
    (0x016E, "Uring", "U", [("uni030A", "top", 0, 0)]),
    (0x0170, "Uhungarumlaut", "U", [("uni030B", "top", 0, 0)]),
    (0x0172, "Uogonek", "U", [("uni0328", "ogonek", 0, 0)]),
    (0x0174, "Wcircumflex", "W", [("uni0302", "top", 0, 0)]),
    (0x0176, "Ycircumflex", "Y", [("uni0302", "top", 0, 0)]),
    (0x0179, "Zacute", "Z", [("acutecomb", "top", 0, 0)]),
    (0x017B, "Zdotaccent", "Z", [("uni0307", "top", 0, 0)]),
    (0x017D, "Zcaron", "Z", [("uni030C", "top", 0, 0)]),
    # Romanian S/T comma below
    (0x0162, "Tcedilla", "T", [("uni0327", "bot", 0, 0)]),
    (0x0218, "Scommaaccent", "S", [("uni0326", "bot", 0, 0)]),
    (0x021A, "Tcommaaccent", "T", [("uni0326", "bot", 0, 0)]),
    # Vietnamese single-diacritic uppercase vowels
    (0x1EA0, "Adotbelow", "A", [("uni0323", "bot", 0, 0)]),
    (0x1EA2, "Ahookabove", "A", [("uni0309", "top", 0, 0)]),
    (0x1EB8, "Edotbelow", "E", [("uni0323", "bot", 0, 0)]),
    (0x1EBA, "Ehookabove", "E", [("uni0309", "top", 0, 0)]),
    (0x1EBC, "Etilde", "E", [("tildecomb", "top", 0, 0)]),
    (0x1EC8, "Ihookabove", "I", [("uni0309", "top", 0, 0)]),
    (0x1ECA, "Idotbelow", "I", [("uni0323", "bot", 0, 0)]),
    (0x1ECC, "Odotbelow", "O", [("uni0323", "bot", 0, 0)]),
    (0x1ECE, "Ohookabove", "O", [("uni0309", "top", 0, 0)]),
    (0x1EDA, "Ohornacute", "Ohorn", [("acutecomb", "top", -90, 0)]),
    (0x1EDC, "Ohorngrave", "Ohorn", [("gravecomb", "top", -90, 0)]),
    (0x1EDE, "Ohornhookabove", "Ohorn", [("uni0309", "top", -90, 0)]),
    (0x1EE0, "Ohorntilde", "Ohorn", [("tildecomb", "top", -90, 0)]),
    (0x1EE2, "Ohorndotbelow", "Ohorn", [("uni0323", "bot", -90, 0)]),
    (0x1EE4, "Udotbelow", "U", [("uni0323", "bot", 0, 0)]),
    (0x1EE6, "Uhookabove", "U", [("uni0309", "top", 0, 0)]),
    (0x1EE8, "Uhornacute", "Uhorn", [("acutecomb", "top", -90, 0)]),
    (0x1EEA, "Uhorngrave", "Uhorn", [("gravecomb", "top", -90, 0)]),
    (0x1EEC, "Uhornhookabove", "Uhorn", [("uni0309", "top", -90, 0)]),
    (0x1EEE, "Uhorntilde", "Uhorn", [("tildecomb", "top", -90, 0)]),
    (0x1EF0, "Uhorndotbelow", "Uhorn", [("uni0323", "bot", -90, 0)]),
    (0x1EF2, "Ygrave", "Y", [("gravecomb", "top", 0, 0)]),
    (0x1EF4, "Ydotbelow", "Y", [("uni0323", "bot", 0, 0)]),
    (0x1EF6, "Yhookabove", "Y", [("uni0309", "top", 0, 0)]),
    (0x1EF8, "Ytilde", "Y", [("tildecomb", "top", 0, 0)]),
    # Vietnamese double-diacritic uppercase vowels (Â, Ă, Ê, Ô × 5 tones)
    _vn_combo(0x1EA4, "Acircumflexacute", "A", "uni0302", "acutecomb"),
    _vn_combo(0x1EA6, "Acircumflexgrave", "A", "uni0302", "gravecomb"),
    _vn_combo(0x1EA8, "Acircumflexhookabove", "A", "uni0302", "uni0309"),
    _vn_combo(0x1EAA, "Acircumflextilde", "A", "uni0302", "tildecomb"),
    _vn_combo(0x1EAC, "Acircumflexdotbelow", "A", "uni0302", "uni0323"),
    _vn_combo(0x1EAE, "Abreveacute", "A", "uni0306", "acutecomb"),
    _vn_combo(0x1EB0, "Abrevegrave", "A", "uni0306", "gravecomb"),
    _vn_combo(0x1EB2, "Abrevehookabove", "A", "uni0306", "uni0309"),
    _vn_combo(0x1EB4, "Abrevetilde", "A", "uni0306", "tildecomb"),
    _vn_combo(0x1EB6, "Abrevedotbelow", "A", "uni0306", "uni0323"),
    _vn_combo(0x1EBE, "Ecircumflexacute", "E", "uni0302", "acutecomb"),
    _vn_combo(0x1EC0, "Ecircumflexgrave", "E", "uni0302", "gravecomb"),
    _vn_combo(0x1EC2, "Ecircumflexhookabove", "E", "uni0302", "uni0309"),
    _vn_combo(0x1EC4, "Ecircumflextilde", "E", "uni0302", "tildecomb"),
    _vn_combo(0x1EC6, "Ecircumflexdotbelow", "E", "uni0302", "uni0323"),
    _vn_combo(0x1ED0, "Ocircumflexacute", "O", "uni0302", "acutecomb"),
    _vn_combo(0x1ED2, "Ocircumflexgrave", "O", "uni0302", "gravecomb"),
    _vn_combo(0x1ED4, "Ocircumflexhookabove", "O", "uni0302", "uni0309"),
    _vn_combo(0x1ED6, "Ocircumflextilde", "O", "uni0302", "tildecomb"),
    _vn_combo(0x1ED8, "Ocircumflexdotbelow", "O", "uni0302", "uni0323"),
    # Phase 2A: Greek Monotonic uppercase composites (upper-left tonos + top dialytika)
    (0x0386, "Alphatonos", "A", [("uni0384", "tonos", -220, 0)]),
    (0x0388, "Epsilontonos", "E", [("uni0384", "tonos", 0, 0)]),
    (0x0389, "Etatonos", "H", [("uni0384", "tonos", 0, 0)]),
    (0x038A, "Iotatonos", "I", [("uni0384", "tonos", 0, 0)]),
    (0x038C, "Omicrontonos", "O", [("uni0384", "tonos", -60, 0)]),
    (0x038E, "Upsilontonos", "Y", [("uni0384", "tonos", -40, 0)]),
    (0x038F, "Omegatonos", "uni03A9", [("uni0384", "tonos", -60, 0)]),
    (0x03AA, "Iotadieresis", "I", [("uni0308", "top", 0, 0)]),
    (0x03AB, "Upsilondieresis", "Y", [("uni0308", "top", 0, 0)]),
    # Phase 2B: Cyrillic accented uppercase composites
    (0x0400, "uni0400", "E", [("gravecomb", "top", 0, 0)]),
    (0x0401, "uni0401", "E", [("uni0308", "top", 0, 0)]),
    (0x0403, "uni0403", "Gamma", [("acutecomb", "top", -90, 0)]),
    (0x0407, "uni0407", "I", [("uni0308", "top", 0, 0)]),
    (0x040C, "uni040C", "K", [("acutecomb", "top", -60, 0)]),
    (0x040D, "uni040D", "uni0418", [("gravecomb", "top", 0, 0)]),
    (0x040E, "uni040E", "uni0423", [("uni0306", "top", 0, 0)]),
    (0x0419, "uni0419", "uni0418", [("uni0306", "top", 0, 0)]),
    # Full Win-1251 Numero Sign (№)
    (0x2116, "uni2116", "N", [("ordmasculine", "side", 50, 0)]),
    # Phase 4: Welsh, African, Pinyin, transliteration
    (0x1E80, "uni1E80", "W", [("gravecomb", "top", 0, 0)]),
    (0x1E82, "uni1E82", "W", [("acutecomb", "top", 0, 0)]),
    (0x1E84, "uni1E84", "W", [("uni0308", "top", 0, 0)]),
    (0x01F8, "uni01F8", "N", [("gravecomb", "top", 0, 0)]),
    (0x1E3E, "uni1E3E", "M", [("acutecomb", "top", 0, 0)]),
    (0x1E44, "uni1E44", "N", [("uni0307", "top", 0, 0)]),
    (0x1E62, "uni1E62", "S", [("uni0323", "bot", 0, 0)]),
    (0x01CD, "uni01CD", "A", [("uni030C", "top", 0, 0)]),
    (0x01CF, "uni01CF", "I", [("uni030C", "top", 0, 0)]),
    (0x01D1, "uni01D1", "O", [("uni030C", "top", 0, 0)]),
    (0x01D3, "uni01D3", "U", [("uni030C", "top", 0, 0)]),
    (0x01D5, "uni01D5", "U", [("uni0308", "top", 0, 0), ("uni0304", "stack", 0, 0)]),
    (0x01D7, "uni01D7", "U", [("uni0308", "top", 0, 0), ("acutecomb", "stack", 0, 0)]),
    (0x01D9, "uni01D9", "U", [("uni0308", "top", 0, 0), ("uni030C", "stack", 0, 0)]),
    (0x01DB, "uni01DB", "U", [("uni0308", "top", 0, 0), ("gravecomb", "stack", 0, 0)]),
    # Phase 3: degree signs
    (0x2103, "uni2103", "degree", [("C", "side", 40, 0)]),
    (0x2109, "uni2109", "degree", [("F", "side", 40, 0)]),
    # Phase 3: Asian / minority Cyrillic accented capitals
    (0x04C1, "uni04C1", "uni0416", [("uni0306", "top", 0, 0)]),
    (0x04D0, "uni04D0", "A", [("uni0306", "top", 0, 0)]),
    (0x04D2, "uni04D2", "A", [("uni0308", "top", 0, 0)]),
    (0x04D6, "uni04D6", "E", [("uni0306", "top", 0, 0)]),
    (0x04DA, "uni04DA", "uni04D8", [("uni0308", "top", 0, 0)]),
    (0x04DC, "uni04DC", "uni0416", [("uni0308", "top", 0, 0)]),
    (0x04DE, "uni04DE", "uni0417", [("uni0308", "top", 0, 0)]),
    (0x04E2, "uni04E2", "uni0418", [("uni0304", "top", 0, 0)]),
    (0x04E4, "uni04E4", "uni0418", [("uni0308", "top", 0, 0)]),
    (0x04E6, "uni04E6", "O", [("uni0308", "top", 0, 0)]),
    (0x04EA, "uni04EA", "Theta", [("uni0308", "top", 0, 0)]),
    (0x04EC, "uni04EC", "uni042D", [("uni0308", "top", 0, 0)]),
    (0x04EE, "uni04EE", "uni0423", [("uni0304", "top", 0, 0)]),
    (0x04F0, "uni04F0", "uni0423", [("uni0308", "top", 0, 0)]),
    (0x04F2, "uni04F2", "uni0423", [("uni030B", "top", 0, 0)]),
    (0x04F4, "uni04F4", "uni0427", [("uni0308", "top", 0, 0)]),
    (0x04F8, "uni04F8", "uni042B", [("uni0308", "top", 0, 0)]),
]


def _greek_polytonic():
    """Greek Extended (and ΐ ΰ) composites from Unicode decompositions. Capitals carry their breathing /
    accent cluster on the upper left (tonos rule); dialytika forms carry dots + accent on top; iota
    subscript is a prosgegrammeni (adscript) after the capital. Lowercase forms that have a single
    capital show it (caps-only rule); the rest get their own glyph built from the capital."""
    import unicodedata as ud
    base_of = {"Α": "A", "Ε": "E", "Η": "H", "Ι": "I", "Ο": "O", "Υ": "Y", "Ω": "uni03A9", "Ρ": "P"}
    tonos_dx = {"A": -220, "O": -60, "Y": -40, "uni03A9": -60}
    out = []
    for cp in list(range(0x1F00, 0x1FFF)) + [0x0390, 0x03B0]:
        ch = chr(cp)
        if not ud.name(ch, None) or cp in ALIASES or cp in EXTRA_BASE_CMAP:
            continue
        if ch.islower() and len(ch.upper()) == 1:
            continue                                    # shown with its capital by caps_only_subset
        nfd = ud.normalize("NFD", ch)
        base = base_of.get(nfd[0].upper())
        if base is None:
            continue
        m = set(nfd[1:])
        breath = "psili" if "\u0313" in m else "dasia" if "\u0314" in m else ""
        accent = "oxia" if "\u0301" in m else "varia" if "\u0300" in m else "peri" if "\u0342" in m else ""
        marks = []
        if "\u0308" in m:
            marks.append(("grk_dialytika" + accent if accent else "uni0308", "top", 0, 0))
        elif breath or accent:
            cl = "uni0384" if (not breath and accent == "oxia") else "grk_" + breath + accent
            marks.append((cl, "tonos", tonos_dx.get(base, 0), 0))
        if "\u0304" in m:
            marks.append(("uni0304", "top", 0, 0))
        if "\u0306" in m:
            marks.append(("uni0306", "top", 0, 0))
        if "\u0345" in m:
            marks.append(("grk_adscript", "side", 30, 0))
        out.append((cp, f"uni{cp:04X}", base, marks))
    return out


EXTENDED_COMPOSITES += _greek_polytonic()


STACK_GAP = 100   # font units between two stacked top marks


def add_extended_composites(f):
    """Add/rebuild all Latin Extended-A, Turkish, Romanian & Vietnamese composites from constructed bases+marks."""
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    glyf, hmtx = f["glyf"], f["hmtx"]
    order = list(f.getGlyphOrder())
    cmap_tables = [t for t in f["cmap"].tables if t.isUnicode()]
    for cp, gname in EXTRA_BASE_CMAP.items():
        for t in cmap_tables:
            t.cmap[cp] = gname
    for cp, gname, base, marks in EXTENDED_COMPOSITES:
        if gname not in glyf:
            order.append(gname)
        bg = glyf[base]
        bg.recalcBounds(glyf)
        bg_cx = (bg.xMin + bg.xMax) / 2
        g = Glyph(); g.numberOfContours = -1; g.components = []
        c0 = GlyphComponent(); c0.glyphName = base; c0.x, c0.y = 0, 0; c0.flags = 0x4
        g.components.append(c0)
        adv = hmtx[base][0]
        for mname, mode, dx, dy in marks:
            mg = glyf[mname]
            mg.recalcBounds(glyf)
            mg_cx = (mg.xMin + mg.xMax) / 2
            c = GlyphComponent(); c.glyphName = mname; c.flags = 0x4
            if mode == "top":
                base_y = 444 if mname == "gravecomb" else 384
                c.x = round(bg_cx - mg_cx + dx)
                c.y = round(base_y + dy)
                stack_top = c.y + mg.yMax
            elif mode == "stack":
                # on top of the previous top mark, the stacked-mark gap (Vietnamese rhythm)
                c.x = round(bg_cx - mg_cx + dx)
                base_y = 444 if mname == "gravecomb" else 384  # same rule as mkmk: previous top + gap
                c.y = round(stack_top + STACK_GAP - 108 - CAP + base_y + dy)
                stack_top = c.y + mg.yMax
            elif mode == "bot":
                c.x = round(bg_cx - mg_cx + dx)
                c.y = round(dy)
            elif mode == "ogonek":
                off = {"A": 90, "E": 20, "I": 60, "U": -140}.get(base, 0)
                c.x = round(bg.xMax - mg.xMax + off + dx)
                c.y = round(dy)
            elif mode == "lcaron":
                c.x = round(bg.xMax - mg.xMax - 40 + dx)
                c.y = round(dy)
            elif mode == "side":
                c.x = adv + round(dx)
                c.y = round(dy)
                adv += hmtx[mname][0]
            elif mode == "tonos":
                # Authentic Greek uppercase tonos on upper-left, shifting base cleanly to the right
                t_adv = max(120, hmtx[mname][0] + round(dx))
                c.x = 0
                c.y = round(dy)
                c0.x += t_adv
                adv += t_adv
            g.components.append(c)
        glyf[gname] = g
        g.recalcBounds(glyf)
        hmtx[gname] = (adv, getattr(g, "xMin", 0))
        for t in cmap_tables:
            t.cmap[cp] = gname
    # Build lowered subscript composites (*.subs = *.dnom shifted -215u) before oblique slant
    for d in DIGITS:
        sname = f"{d}.subs"
        dname = f"{d}.dnom"
        if sname not in glyf:
            order.append(sname)
        g = Glyph(); g.numberOfContours = -1; g.components = []
        c = GlyphComponent(); c.glyphName = dname; c.x, c.y = 0, -215; c.flags = 0x4
        g.components.append(c)
        glyf[sname] = g
        g.recalcBounds(glyf)
        hmtx[sname] = (hmtx[dname][0], getattr(g, "xMin", 0))
    # Build 9 spacing diacritics + Greek dialytika tonos (completing 100% Win-1250/1251/1252/1253/1254/1257/1258!)
    SPACING_MARKS = [
        (0x00AF, "macron", "uni0304"),
        (0x00B8, "cedilla", "uni0327"),
        (0x02C6, "circumflex", "uni0302"),
        (0x02C7, "caron", "uni030C"),
        (0x02D8, "breve", "uni0306"),
        (0x02D9, "dotaccent", "uni0307"),
        (0x02DB, "ogonek", "uni0328"),
        (0x02DC, "tilde", "tildecomb"),
        (0x02DD, "hungarumlaut", "uni030B"),
        (0x02DA, "ring", "uni030A"),
        (0x037A, "uni037A", "ypogegrammenicomb"),
    ]
    for cp, sname, mname in SPACING_MARKS:
        if sname not in glyf:
            order.append(sname)
        mg = glyf[mname]; mg.recalcBounds(glyf)
        mw = mg.xMax - mg.xMin
        pad = 100
        g = Glyph(); g.numberOfContours = -1; g.components = []
        c = GlyphComponent(); c.glyphName = mname; c.x = round(pad - mg.xMin); c.y = 0; c.flags = 0x4
        g.components.append(c)
        glyf[sname] = g
        g.recalcBounds(glyf)
        hmtx[sname] = (round(mw + 2 * pad), getattr(g, "xMin", 0))
        for t in cmap_tables:
            t.cmap[cp] = sname
    # U+0385 Greek Dialytika Tonos (΅): the tonos's foot sits in the middle of the gap between the two
    # dots, and it is lowered until it clears them by the dieresis gap rule (no overlap, no float).
    if "uni0385" not in glyf:
        order.append("uni0385")
    d_g = glyf["uni0308"]; d_g.recalcBounds(glyf)
    t_g = glyf["uni0384"]; t_g.recalcBounds(glyf)
    pad = 100
    dx0 = round(pad - d_g.xMin)
    import pathops as _po
    def _pp(name, dx, dy):
        pth = _po.Path(); from fontTools.pens.transformPen import TransformPen as _TP
        glyf[name].draw(_TP(pth.getPen(), (1, 0, 0, 1, dx, dy)), glyf); return pth
    dots = _pp("uni0308", dx0, 0)
    dcs, d_ends, _fl = glyf["uni0308"].getCoordinates(glyf)
    spans, st = [], 0
    for e in d_ends:                                       # x extent of each dot contour
        xs_c = [dcs[i][0] for i in range(st, e + 1)]; spans.append((min(xs_c), max(xs_c))); st = e + 1
    spans.sort()
    gap_c = (spans[0][1] + spans[-1][0]) / 2 + dx0         # centre of the space between the two dots
    tcs = glyf["uni0384"].getCoordinates(glyf)[0]
    tby = min(y for _x, y in tcs)
    foot = [x for x, y in tcs if y <= tby + 1]
    foot_c = (min(foot) + max(foot)) / 2
    tdx = round(gap_c - foot_c)
    clear = 30                                             # minimum white between tonos and dots
    tdy = round(d_g.yMin + (d_g.yMax - d_g.yMin) * 0.35 - t_g.yMin)
    def _hits(dy):
        grown = _pp("uni0384", tdx, dy)
        o = _po.op(dots, grown, _po.PathOp.INTERSECTION)
        if o.area > 0: return True
        for sx, sy in ((clear, 0), (-clear, 0), (0, -clear)):
            if _po.op(dots, _pp("uni0384", tdx + sx, dy + sy), _po.PathOp.INTERSECTION).area > 0: return True
        return False
    while _hits(tdy):
        tdy += 5
    g = Glyph(); g.numberOfContours = -1; g.components = []
    c1 = GlyphComponent(); c1.glyphName = "uni0308"; c1.x = dx0; c1.y = 0; c1.flags = 0x4
    c2 = GlyphComponent(); c2.glyphName = "uni0384"; c2.x = tdx; c2.y = tdy; c2.flags = 0x4
    g.components.extend([c1, c2])
    glyf["uni0385"] = g
    g.recalcBounds(glyf)
    hmtx["uni0385"] = (round((d_g.xMax - d_g.xMin) + 2 * pad), getattr(g, "xMin", 0))
    for t in cmap_tables:
        t.cmap[0x0385] = "uni0385"
    f.setGlyphOrder(order)
CAPS_ONLY = True
# Uniwidth anchoring: in lighter weights punctuation keeps Black's gap on the side that faces the text.
CLOSE_PUNCT = {"period", "comma", "colon", "semicolon", "exclam", "question", "ellipsis", "quoteright",
               "quotedblright", "parenright", "bracketright", "braceright"}
OPEN_PUNCT = {"quoteleft", "quotedblleft", "quotesinglbase", "quotedblbase", "parenleft", "bracketleft",
              "braceleft", "exclamdown", "questiondown"}
KERN_PUNCT = set(".,:;-–—'\"‘’“”‚„()[]{}/\\&?!¿¡«»‹›*")


# ---------------------------------------------------------------------------------------------
# mark / mkmk: any base + any combining mark, positioned by the SAME rules as the precomposed
# composites (top marks sit +384 above their own line, grave +444; bottom marks at their own line;
# ogonek at the right foot; horn at the right edge). Anchors come from the final outlines; in the
# italic they are measured on the un-sheared outline and then sheared like the glyph.
# ---------------------------------------------------------------------------------------------
MARK_TOP = ["gravecomb", "acutecomb", "uni0302", "tildecomb", "uni0304", "uni0306", "uni0307", "uni0308",
            "uni0309", "uni030A", "uni030B", "uni030C", "uni030D", "uni0344", "psilicomb", "dasiacomb"]
MARK_BOT = ["uni0323", "uni0326", "uni0327", "uni0329", "ypogegrammenicomb"]
MARK_OGONEK = ["uni0328"]
MARK_HORN = ["horncomb"]
MARK_TOPRIGHT = ["uni0358"]
OGONEK_OFF = {"A": 90, "E": 20, "I": 60, "U": -140}
TOP_CLASS = {"acutecomb": "M_acute", "gravecomb": "M_grave", "uni0309": "M_hook", "tildecomb": "M_tilde"}
TOP_CLASSES = ["M_top", "M_acute", "M_grave", "M_hook", "M_tilde"]
# (first mark, tone class) -> (dx, dy) of the tone, exactly as _vn_combo nests it
VN_NEST = {("uni0302", "M_acute"): (565, 275), ("uni0302", "M_grave"): (-565, 275),
           ("uni0302", "M_hook"): (470, 220), ("uni0302", "M_tilde"): (0, 410),
           ("uni0306", "M_acute"): (230, 385), ("uni0306", "M_grave"): (-230, 385),
           ("uni0306", "M_hook"): (0, 395), ("uni0306", "M_tilde"): (0, 395)}
TOPRIGHT_GAP = 80
HORN_BASE = {"U": (-20, 15)}      # Uhorn: horn joins 15 higher and reaches 20 less than Ohorn (design units)


def build_mark_fea(f, italic=False):
    """Feature code for GDEF classes + mark + mkmk from the font's final outlines."""
    glyf, hmtx = f["glyf"], f["hmtx"]
    t = math.tan(math.radians(ITALIC_SLANT_DEG)) if italic else 0.0
    yc = CAP / 2
    marks_all = MARK_TOP + MARK_BOT + MARK_OGONEK + MARK_HORN + MARK_TOPRIGHT
    order = f.getGlyphOrder()

    def bbox(name):
        g = glyf[name]
        if g.numberOfContours == 0:
            return None
        pts = g.getCoordinates(glyf)[0]
        if not len(pts):
            return None
        xs = [x - (y - yc) * t for x, y in pts]
        ys = [y for _, y in pts]
        return min(xs), min(ys), max(xs), max(ys)

    A = lambda x, y: f"<anchor {round(x + (y - yc) * t)} {round(y)}>"
    lines, cls = [], {}
    for m in marks_all:
        if m not in glyf:
            continue
        b = bbox(m)
        cx = (b[0] + b[2]) / 2
        if m in MARK_TOP:
            ay = CAP - (444 if m == "gravecomb" else 384)
            lines.append(f"markClass {m} {A(cx, ay)} @{TOP_CLASS.get(m, 'M_top')};")
        elif m in MARK_BOT:
            lines.append(f"markClass {m} {A(cx, 0)} @M_bot;")
        elif m in MARK_OGONEK:
            lines.append(f"markClass {m} {A(b[2], 0)} @M_ogonek;")
        elif m in MARK_HORN:
            from construct_more import HORN_REACH
            lines.append(f"markClass {m} {A(b[2] - HORN_REACH * 1.536, 0)} @M_horn;")
        else:
            lines.append(f"markClass {m} {A(b[0], 0)} @M_topright;")
    if "uni030C.alt" in glyf:                          # Ľ caron (ccmp after L): the lcaron rule
        b = bbox("uni030C.alt")
        lines.append(f"markClass uni030C.alt {A(b[2], 0)} @M_lcaron;")
    present = [m for m in marks_all + ["uni030C.alt"] if m in glyf]
    # per-letter offsets the composites use (У +70, Г -90, Ơ/Ư -90 ...): the anchor follows them
    over = {}
    for _cp, _gn, base, ms in EXTENDED_COMPOSITES:
        if len(ms) == 1 and ms[0][1] in ("top", "bot") and (ms[0][2] or ms[0][3]):
            over.setdefault((base, ms[0][1]), (ms[0][2], ms[0][3]))
    bases = []
    for name in order:
        if name in present or name == ".notdef" or hmtx[name][0] == 0:
            continue
        b = bbox(name)
        if b is None:
            continue
        bases.append((name, b))
    base_rules = {"top": [], "bot": [], "ogonek": [], "horn": [], "topright": []}
    for name, b in bases:
        cx = (b[0] + b[2]) / 2
        odx, ody = over.get((name, "top"), (0, 0))
        at = A(cx + odx, max(CAP, b[3]) + ody)
        base_rules["top"].append(f"  pos base {name} " + " ".join(f"{at} mark @{c}" for c in TOP_CLASSES) + ";")
        bdx, bdy = over.get((name, "bot"), (0, 0))
        base_rules["bot"].append(f"  pos base {name} {A(cx + bdx, min(0, b[1]) + bdy)} mark @M_bot;")
        if name == "L":
            base_rules.setdefault("lcaron", []).append(f"  pos base {name} {A(b[2] - 40, 0)} mark @M_lcaron;")
        base_rules["ogonek"].append(f"  pos base {name} {A(b[2] + OGONEK_OFF.get(name, 0), 0)} mark @M_ogonek;")
        hx, hy = HORN_BASE.get(name, (0, 0))
        if name == "O":                                # Ohorn measures from O's design width (1343), not its overshoot
            hx = (1343 - (b[2] - b[0]) / 1.536) / 2
        base_rules["horn"].append(f"  pos base {name} {A(b[2] + hx * 1.536, hy * 1.536)} mark @M_horn;")
        base_rules["topright"].append(f"  pos base {name} {A(b[2] + TOPRIGHT_GAP, 0)} mark @M_topright;")
    mk = []
    for m in present:
        b = bbox(m)
        cx = (b[0] + b[2]) / 2
        if m in MARK_TOP:
            st = A(cx, b[3] + STACK_GAP - 108)
            parts = []
            for c in TOP_CLASSES:
                nest = VN_NEST.get((m, c))                     # circumflex / breve + tone: composite offsets
                parts.append(f"{A(cx + nest[0], CAP - 384 + nest[1]) if nest else st} mark @{c}")
            mk.append(f"  pos mark {m} " + " ".join(parts) + ";")
        elif m in MARK_BOT:
            mk.append(f"  pos mark {m} {A(cx, b[1] + 48)} mark @M_bot;")
    fea = "\n".join(lines) + "\n"
    fea += "feature mark {\n" + "\n".join(
        f"  lookup mark_{k} {{\n" + "\n".join(v) + f"\n  }} mark_{k};" for k, v in base_rules.items()) + "\n} mark;\n"
    fea += "feature mkmk {\n" + "\n".join(mk) + "\n} mkmk;\n"
    fea += ("table GDEF {\n  GlyphClassDef [" + " ".join(n for n, _ in bases) + "], , [" + " ".join(present)
            + "], ;\n} GDEF;\n")
    return fea


def caps_only_subset(f):
    """Keep only CHARSET; lowercase letters (accented too) show the capitals."""
    from fontTools import subset
    cmap = f.getBestCmap()
    target = {}
    for cp in CHARSET:
        src = ALIASES.get(cp, cp)
        up = chr(src).upper()
        if CAPS_ONLY and cp not in (0x00B5, 0x03C0) and unicodedata.category(chr(src))[0] == "L" and src not in ALIASES.values() and len(up) == 1 and ord(up) in cmap and up != chr(src):
            src = ord(up)
        if src not in cmap:
            raise SystemExit(f"no glyph for U+{cp:04X}")
        target[cp] = cmap[src]
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.name_languages = ["*"]
    opts.notdef_outline = True
    opts.glyph_names = True
    opts.hinting = False
    opts.prune_unicode_ranges = True
    sub = subset.Subsetter(opts)
    sub.populate(glyphs=sorted(set(target.values()) | set(KEEP_UNENCODED_GLYPHS)) + [".notdef"])
    sub.subset(f)
    for t in f["cmap"].tables:
        if t.isUnicode():
            t.cmap = dict(target)
    f["cmap"].tables = [t for t in f["cmap"].tables if t.isUnicode() and t.format == 4]
    # Own glyphs (one component of the capital) for lowercase codepoints that must stay distinct:
    # i so Turkic locl can map it to İ leaving I alone; ď ť so they are not reported as the capital
    # caron composites (in this caps-only design they show the capital, whose caron is the full one).
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    for cp, own, cap in ((0x0069, "i", "I"), (0x010F, "dcaron", "Dcaron"), (0x0165, "tcaron", "Tcaron")):
        if cap not in f["glyf"]:
            continue
        gi = Glyph(); gi.numberOfContours = -1
        ci = GlyphComponent(); ci.glyphName = cap; ci.x, ci.y = 0, 0; ci.flags = 0x4
        gi.components = [ci]
        f["glyf"][own] = gi
        f["hmtx"][own] = f["hmtx"][cap]
        if own not in f.getGlyphOrder():
            f.setGlyphOrder(f.getGlyphOrder() + [own])
        for t in f["cmap"].tables:
            if t.isUnicode():
                t.cmap[cp] = own
    os2 = f["OS/2"]
    os2.usFirstCharIndex, os2.usLastCharIndex = min(target), min(max(target), 0xFFFF)
    os2.recalcUnicodeRanges(f)


def fix_source(f):
    """Repair Michroma glyphs that are broken in the source.

    Euro is only a ring (its bars are missing): rebuild it from C plus two bars.
    Capital sharp S (U+1E9E) is an empty placeholder: make it SS, the standard capital of ß.
    """
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    glyf, hmtx = f["glyf"], f["hmtx"]
    ss = Glyph(); ss.numberOfContours = -1; ss.components = []
    for x in (0, hmtx["S"][0]):
        c = GlyphComponent(); c.glyphName = "S"; c.x, c.y = x, 0; c.flags = 0x4 if x == 0 else 0
        ss.components.append(c)
    glyf["uni1E9E"] = ss
    hmtx["uni1E9E"] = (2 * hmtx["S"][0], hmtx["S"][1])
    restyle_source(f)


def _set_glyph(f, name, path, adv):
    glyf, hmtx = f["glyf"], f["hmtx"]
    p = pathops.simplify(path, clockwise=True)
    tt = TTGlyphPen(None)
    p.draw(Cu2QuPen(tt, 1.0))
    glyf[name] = tt.glyph()
    glyf[name].recalcBounds(glyf)
    hmtx[name] = (adv, glyf[name].xMin)


def _remap_y(f, name, knots, xmin=None):
    """Redraw a Michroma glyph with its y coordinates moved by a piecewise-linear map (only x >= xmin if given)."""
    import bisect
    ys_old = [k[0] for k in knots]
    def m(x, y):
        if xmin is not None and x < xmin:
            return y
        if y <= ys_old[0] or y >= ys_old[-1]:
            return y
        i = bisect.bisect_right(ys_old, y) - 1
        (y0, n0), (y1, n1) = knots[i], knots[i + 1]
        return n0 + (y - y0) * (n1 - n0) / (y1 - y0)
    gs = f.getGlyphSet()
    rec = RecordingPen()
    gs[name].draw(rec)
    p = pathops.Path()
    pen = p.getPen()
    for op, pts in rec.value:
        getattr(pen, op)(*[(x, m(x, y)) for x, y in pts])
    _set_glyph(f, name, p, f["hmtx"][name][0])


def _move_points(f, name, moves):
    """Redraw a glyph with some on-curve points moved (exact coordinates)."""
    gs = f.getGlyphSet()
    rec = RecordingPen()
    gs[name].draw(rec)
    p = pathops.Path(); pen = p.getPen()
    for op, pts in rec.value:
        getattr(pen, op)(*[moves.get((round(x), round(y)), (x, y)) for x, y in pts])
    _set_glyph(f, name, p, f["hmtx"][name][0])


def _rects(boxes):
    p = pathops.Path(); pen = p.getPen()
    for x0, y0, x1, y1 in boxes:
        _poly(pen, [(x0, y0), (x0, y1), (x1, y1), (x1, y0)])
    return p


def _poly(pen, pts):
    pen.moveTo(pts[0])
    for q in pts[1:]:
        pen.lineTo(q)
    pen.closePath()


R_LEG_TOP = 590
# G is built in every weight from that weight's O (proportions measured on the design target, in cap-height fractions)
G_BAR_CENTER = 0.477      # crossbar centre height
G_BAR_REL = 0.85          # crossbar thickness relative to the horizontal strokes
G_BAR_LEFT = 0.46         # crossbar starts at this fraction of the width
G_TERMINAL_DROP = 0.45    # top terminal hangs below the counter top by this x horizontal stroke
G_WIDTH = 0.955           # G is a little narrower than O
GLYPH_WIDTH = {"G": G_WIDTH, "S": 0.92, "dollar": 0.92}   # narrower than Michroma, as in the design target
COUNTER_ROUND = 0.11      # inner-corner radius of G's counter, fraction of cap height
P_BAR_BOTTOM = 482
ONE_FLAG_LEN = 811   # 1: flag reaches this far left of the stem
R_LEG_R = (192, 300)
R_BOWL_R = (520, 360)
ASTERISK_SCALE = 0.62  # asterisk is a small superior sign, as in the design target
CORNER_TIGHTEN = 0.7  # corner arcs shrink to this fraction of Michroma's radius (squarer)


def tighten_corners(rec_value, k):
    """Shrink line-arc-line corners toward their corner point.

    Only a quadratic arc whose both neighbours are straight edges running on in the
    arc's own end directions is touched (a real rounded corner). Arcs that end in a
    terminal cut (S, G, 3 ...) or chain into other curves are left alone, so cuts stay square.
    """
    out = []
    contour = []

    def par(u, v):
        lu, lv = math.hypot(*u), math.hypot(*v)
        if lu < 1e-6 or lv < 1e-6:
            return False
        return abs(u[0] * v[1] - u[1] * v[0]) / (lu * lv) < 0.01 and (u[0] * v[0] + u[1] * v[1]) > 0

    def flush():
        n = len(contour)
        pts = [list(map(list, seg[1])) for seg in contour]
        m0 = pts[0][0]
        orig = [[tuple(q) for q in p] for p in pts]
        for i in range(1, n):
            op = contour[i][0]
            if op != "qCurveTo":
                continue
            start = orig[i - 1][-1]
            ctrl = orig[i]
            a, b, end = ctrl[0], (ctrl[-2] if len(ctrl) > 1 else start), ctrl[-1]
            t0 = (a[0] - start[0], a[1] - start[1])
            t1 = (end[0] - b[0], end[1] - b[1])
            # incoming straight edge
            if i - 1 >= 1:
                if contour[i - 1][0] != "lineTo":
                    continue
                inc = (start[0] - orig[i - 2][-1][0], start[1] - orig[i - 2][-1][1])
            else:  # starts at the moveTo point: incoming edge is the closing edge
                last = orig[-1][-1]
                if last != start:
                    inc = (start[0] - last[0], start[1] - last[1])
                elif contour[-1][0] == "lineTo":
                    inc = (start[0] - orig[-2][-1][0], start[1] - orig[-2][-1][1])
                else:
                    continue
            # outgoing straight edge
            if i + 1 < n:
                if contour[i + 1][0] != "lineTo":
                    continue
                outg = (orig[i + 1][-1][0] - end[0], orig[i + 1][-1][1] - end[1])
            else:
                if end != tuple(m0):
                    outg = (m0[0] - end[0], m0[1] - end[1])
                elif n > 1 and contour[1][0] == "lineTo":
                    outg = (orig[1][-1][0] - end[0], orig[1][-1][1] - end[1])
                else:
                    continue
            if not (par(inc, t0) and par(t1, outg)):
                continue
            if abs(t0[1]) < 0.5 and abs(t1[0]) < 0.5:
                K = (end[0], start[1])
            elif abs(t0[0]) < 0.5 and abs(t1[1]) < 0.5:
                K = (start[0], end[1])
            else:
                continue
            mv = lambda p: [K[0] + (p[0] - K[0]) * k, K[1] + (p[1] - K[1]) * k]
            pts[i - 1][-1][:] = mv(start)
            for j, q in enumerate(ctrl):
                pts[i][j][:] = mv(q)
            if i == n - 1 and end == tuple(m0):
                pts[0][0][:] = mv(end)
        for (op, _), p in zip(contour, pts):
            out.append((op, [tuple(q) for q in p]))

    for op, args in rec_value:
        if op == "moveTo":
            contour = [(op, args)]
        elif op in ("closePath", "endPath"):
            flush(); out.append((op, ())); contour = []
        else:
            contour.append((op, args))
    return out


def _tighten_glyph(f, name, k):
    gs = f.getGlyphSet()
    rec = RecordingPen()
    gs[name].draw(rec)
    if not any(op == "qCurveTo" for op, _ in rec.value):
        return
    # make the contour start a real corner: close explicitly so the first point is an on-curve line end
    p = pathops.Path()
    pen = p.getPen()
    for op, pts in tighten_corners(rec.value, k):
        getattr(pen, op)(*pts)
    _set_glyph(f, name, p, f["hmtx"][name][0])


def restyle_source(f):
    """Reshape a few Michroma letters toward the target extended style.

    Everything here edits or reassembles Michroma's own outlines; nothing is traced.
      B  counters made equal (Michroma's upper one is smaller), middle bar a bit thinner
      G  the top terminal stops higher, so the aperture above the bar opens up
      R  straight vertical leg with a small notch under the bowl (built from Michroma's P)
      1  no foot, long diagonal flag, narrow proportional width
    """
    glyf, hmtx = f["glyf"], f["hmtx"]
    for name in f.getGlyphOrder():
        g = glyf[name]
        if not g.isComposite() and g.numberOfContours > 0:
            _tighten_glyph(f, name, CORNER_TIGHTEN)
    gs = f.getGlyphSet()
    # B: Michroma bars are 0-160, 736-896, 1376-1536 -> equal counters, middle bar 130
    inner = 1376 - 160
    mid = 105
    c = (inner - mid) / 2
    _remap_y(f, "B", [(0, 0), (160, 160), (736, 160 + c), (896, 160 + c + mid), (1376, 1376), (1536, 1536)])
    # P: bowl bar 592-758 -> lower (bigger counter)
    _remap_y(f, "P", [(0, 0), (592, P_BAR_BOTTOM), (758, P_BAR_BOTTOM + 166), (1370, 1370), (1536, 1536)])
    # F: middle arm lower
    _remap_y(f, "F", [(0, 0), (704, 622), (864, 782), (1376, 1376), (1536, 1536)])
    # M: the middle V reaches down to the baseline
    p = pathops.Path()
    _poly(p.getPen(), [(196, 0), (196, 1536), (482, 1536), (1416, 182), (2326, 1536), (2612, 1536), (2612, 0),
                       (2420, 0), (2420, 1362), (1503, 0), (1329, 0), (388, 1362), (388, 0)])
    _set_glyph(f, "M", p, hmtx["M"][0])
    # 7: a little narrower, diagonal steeper
    p = pathops.Path()
    _poly(p.getPen(), [(562, 0), (1513, 1376), (128, 1376), (128, 1536), (1718, 1536), (1718, 1344), (797, 0)])
    _set_glyph(f, "seven", p, hmtx["seven"][0] - 138)
    # Q: tail stays on the baseline and sticks out to the right instead of dropping below
    _move_points(f, "Q", {(2145, -93): (2150, 120), (2048, -212): (2060, -5), (1107, 525): (1225, 610), (1204, 644): (1322, 729)})
    gs = f.getGlyphSet()
    # R: Michroma P + vertical leg under the bowl's right side
    p = pathops.Path()
    gs["P"].draw(p.getPen())
    # bowl: round off its lower-right corner generously, then add a leg whose top-right corner
    # is rounded too; the two curves meet in the notch that makes it read as R
    bx, by = R_BOWL_R
    cut = pathops.Path(); pen = cut.getPen()
    pb = P_BAR_BOTTOM
    pen.moveTo((1916 - bx, pb - 12)); pen.lineTo((1930, pb - 12)); pen.lineTo((1930, pb + by))
    pen.lineTo((1916, pb + by)); pen.qCurveTo((1916, pb), (1916 - bx, pb)); pen.closePath()
    p = pathops.op(p, cut, pathops.PathOp.DIFFERENCE, fix_winding=True)
    T, (lx, ly) = R_LEG_TOP, R_LEG_R
    pen = p.getPen()
    pen.moveTo((1724, 0)); pen.lineTo((1724, T)); pen.lineTo((1916 - lx, T))
    pen.qCurveTo((1916, T), (1916, T - ly)); pen.lineTo((1916, 0)); pen.closePath()
    _set_glyph(f, "R", p, hmtx["P"][0] + 40)
    # 1: stem + long flag, no foot
    p = pathops.Path()
    pen = p.getPen()
    _poly(pen, [(1002, 0), (1002, 1536), (1194, 1536), (1194, 0)])
    # long, shallow flag (the target's 1 is much wider than Michroma's)
    tip, slope, T = 1002 - ONE_FLAG_LEN, 1 / 1.83, 170
    ytop = 1536 - ONE_FLAG_LEN * slope
    _poly(pen, [(1002, 1536), (1100, 1536), (1100, 1440), (1002, 1536 - T), (tip, ytop - T), (tip, ytop)])
    p = pathops.simplify(p, fix_winding=True)
    shifted = pathops.Path()
    p.draw(TransformPen(shifted.getPen(), (1, 0, 0, 1, 128 - tip, 0)))
    _set_glyph(f, "one", shifted, 1194 - tip + 128 + 140)
    gs = f.getGlyphSet()
    # cent: Michroma's C at cap height with a vertical bar running through it
    p = pathops.Path()
    gs["C"].draw(p.getPen())
    cx = (128 + 2014) / 2
    _poly(p.getPen(), [(cx - V0 / 2, -0.135 * CAP), (cx - V0 / 2, 1.122 * CAP), (cx + V0 / 2, 1.122 * CAP), (cx + V0 / 2, -0.135 * CAP)])
    _set_glyph(f, "cent", pathops.simplify(p, fix_winding=True), hmtx["C"][0])
    # dollar: Michroma's S with one vertical bar running through it (terminals then trim like S)
    p = pathops.Path()
    gs["S"].draw(p.getPen())
    cx = (133 + 2019) / 2
    _poly(p.getPen(), [(cx - 81, -228), (cx - 81, 1754), (cx + 81, 1754), (cx + 81, -228)])
    _set_glyph(f, "dollar", pathops.simplify(p, fix_winding=True), hmtx["S"][0])
    # asterisk: smaller, hanging from cap height
    k = ASTERISK_SCALE
    p = pathops.Path()
    cx = (128 + 1287) / 2
    thick = offset_path(glyph_path(gs, "asterisk"), 192 * (1 - k) / (2 * k), 192 * (1 - k) / (2 * k))  # arms keep full stem weight after scaling
    thick.draw(TransformPen(p.getPen(), (k, 0, 0, k, cx * (1 - k) - (1 - k) * 579, CAP * (1 - k))))
    _set_glyph(f, "asterisk", p, round(hmtx["asterisk"][0] * k + 2 * 128 * (1 - k)))
    # ^ flatter, ~ up at cap height
    cx = 544
    p = pathops.Path()
    cx = 64 + 280
    _poly(p.getPen(), [(cx - 280, 1290), (cx - 50, CAP), (cx + 50, CAP), (cx + 280, 1290), (cx + 90, 1290), (cx, 1365), (cx - 90, 1290)])
    _set_glyph(f, "asciicircum", p, cx + 280 + 64)
    p = pathops.Path()
    gs["asciitilde"].draw(TransformPen(p.getPen(), (1, 0, 0, 1, 0, CAP - 1088)))
    _set_glyph(f, "asciitilde", p, hmtx["asciitilde"][0])
    # --- punctuation proportions measured on the design target (shapes stay Michroma's or plain geometry) ---
    def xform(name, m, adv=None):
        p = pathops.Path()
        gs[name].draw(TransformPen(p.getPen(), m))
        _set_glyph(f, name, p, hmtx[name][0] if adv is None else round(adv))
    _set_glyph(f, "equal", _rects([(197, 138, 1203, 298), (197, 977, 1203, 1137)]), hmtx["equal"][0])
    xform("plus", (1, 0, 0, 1, 0, -169))                                   # sits on the baseline
    for n in ("less", "greater"):
        xform(n, (1, 0, 0, 0.8, 0, 160 - 0.8 * 192))                       # lower, on the baseline
    _remap_y(f, "bar", [(-129, -360), (1601, 1500)])                         # reaches further down
    xform("exclamdown", (1, 0, 0, 1, 0, -150))
    xform("bullet", (1.2, 0, 0, 1.2, 640 * -0.2, 512 * -0.2 + 154))        # bigger, higher
    for n, k in (("sterling", 1.14), ("yen", 1.14)):
        x0 = glyph_path(gs, n).bounds[0]
        xform(n, (k, 0, 0, 1, x0 * (1 - k), 0), hmtx[n][0] * k)
    xform("trademark", (0.6, 0, 0, 0.88, 128 * 0.4, 1536 * 0.12), 128 + (2624 - 128) * 0.6 + 128)
    xform("asciitilde", (0.72, 0, 0, 1, 252 * 0.28, 0), 252 + 896 * 0.72 + 252)
    _set_glyph(f, "ellipsis", _rects([(128, 0, 320, 192), (576, 0, 768, 192), (1024, 0, 1216, 192)]), 1344)
    gs = f.getGlyphSet()
    # brackets sit on the baseline and stop at cap height
    for n in ("parenleft", "parenright", "bracketleft", "bracketright", "braceleft", "braceright"):
        _remap_y(f, n, [(-240, -6), (1600, 1542)])
    # capital sharp S: stem and lower bowl of B, top bar running into a diagonal down to the middle bar
    gs = f.getGlyphSet()
    bp = pathops.Path()
    gs["B"].draw(bp.getPen())
    mid_top = 160 + (1216 - 105) / 2 + 105
    keep = pathops.Path(); pen = keep.getPen()
    _poly(pen, [(0, -50), (0, mid_top), (2200, mid_top), (2200, -50)])
    _poly(pen, [(0, -50), (0, 1600), (900, 1600), (900, -50)])
    p = pathops.op(bp, keep, pathops.PathOp.INTERSECTION, fix_winding=True)
    pen = p.getPen()
    _poly(pen, [(880, 1376), (880, 1536), (1520, 1536), (1760, 1300), (1200, mid_top - 2), (970, mid_top - 2), (1470, 1376)])
    _set_glyph(f, "uni1E9E", pathops.simplify(p, fix_winding=True), hmtx["B"][0])
    gs = f.getGlyphSet()
    shift, bar = 200, 150
    p = pathops.Path()
    gs["C"].draw(TransformPen(p.getPen(), (1, 0, 0, 1, shift, 0)))
    cb = p.bounds
    pen = p.getPen()
    for yc in (0.33 * CAP, 0.67 * CAP):
        y0, y1 = yc - bar / 2, yc + bar / 2
        x0, x1 = cb[0] - shift + 40, cb[0] + V0
        pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0)); pen.closePath()
    p = pathops.simplify(p, clockwise=True)
    tt = TTGlyphPen(None)
    p.draw(Cu2QuPen(tt, 1.0))
    glyf["Euro"] = tt.glyph()
    glyf["Euro"].recalcBounds(glyf)
    hmtx["Euro"] = (hmtx["C"][0] + shift - 40, glyf["Euro"].xMin)


def _contours(path):
    rec = RecordingPen()
    path.draw(rec)
    out, cur = [], []
    for op, args in rec.value:
        if op == "moveTo":
            cur = [(op, args)]
        elif op in ("closePath", "endPath"):
            cur.append((op, args)); out.append(cur); cur = []
        else:
            cur.append((op, args))
    return out


def _area(contour):
    pts = [q for op, args in contour for q in args]
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2


def round_holes(p, rho):
    """Round the corners of closed counters (holes) to at least radius rho."""
    p = pathops.simplify(p, clockwise=True)
    fill_all = pathops.Path()
    for c in _contours(p):
        if _area(c) <= 0:  # outer contour (clockwise)
            continue
        h = pathops.Path(); pen = h.getPen()
        for op, args in c:
            getattr(pen, op)(*args)
        h = pathops.simplify(h, fix_winding=True)
        st = pathops.Path(h); st.stroke(2 * rho, pathops.LineCap.BUTT_CAP, pathops.LineJoin.ROUND_JOIN, 4); st.convertConicsToQuads()
        er = pathops.op(h, st, pathops.PathOp.DIFFERENCE, fix_winding=True)
        if not len(er):
            continue
        st2 = pathops.Path(er); st2.stroke(2 * rho, pathops.LineCap.BUTT_CAP, pathops.LineJoin.ROUND_JOIN, 4); st2.convertConicsToQuads()
        opened = pathops.op(er, st2, pathops.PathOp.UNION, fix_winding=True)
        fill = pathops.op(h, opened, pathops.PathOp.DIFFERENCE, fix_winding=True)
        fill_all = pathops.op(fill_all, fill, pathops.PathOp.UNION, fix_winding=True)
    return pathops.op(p, fill_all, pathops.PathOp.UNION, fix_winding=True) if len(fill_all) else p


def make_G(o, dh, dv):
    """G for one weight from that weight's O: rounded counter, open right side, flat crossbar."""
    H = CAP + 2 * dv                       # cap height in offset space (baseline at -dv)
    Y = lambda fr: -dv + fr * H
    o = round_holes(o, COUNTER_ROUND * H)
    x0, y0, x1, y1 = o.bounds
    inner = [c for c in _contours(pathops.simplify(o, clockwise=True)) if _area(c) > 0]
    hb = pathops.Path(); pen = hb.getPen()
    for op, args in inner[0]:
        getattr(pen, op)(*args)
    ix0, iy0, ix1, iy1 = hb.bounds
    sh = H0 + 2 * dv                        # horizontal stroke thickness in offset space
    half = G_BAR_REL * sh / 2
    bar_bot, bar_top = Y(G_BAR_CENTER) - half, Y(G_BAR_CENTER) + half
    term = iy1 - G_TERMINAL_DROP * sh
    if term - bar_top < 0.06 * H:         # keep the aperture open in heavy weights
        term = bar_top + 0.06 * H
    cut = pathops.Path(); pen = cut.getPen()
    _poly(pen, [(ix1 - 40, bar_top), (ix1 - 40, term), (x1 + 20, term), (x1 + 20, bar_top)])
    g = pathops.op(o, cut, pathops.PathOp.DIFFERENCE, fix_winding=True)
    bar = pathops.Path(); pen = bar.getPen()
    xb = x0 + G_BAR_LEFT * (x1 - x0)
    _poly(pen, [(xb, bar_bot), (xb, bar_top), (ix1 + 20, bar_top), (ix1 + 20, bar_bot)])
    return pathops.op(g, bar, pathops.PathOp.UNION, fix_winding=True)


PUNCT = {"ellipsis", "underscore", "period", "comma", "colon", "semicolon", "quotesingle", "quotedbl", "quoteleft", "quoteright",
         "quotedblleft", "quotedblright", "quotesinglbase", "quotedblbase", "hyphen", "endash", "emdash", "degree"}


def _rrect(pen, x0, y0, x1, y1, r):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pen.moveTo((x0, y0 + r)); pen.lineTo((x0, y1 - r)); pen.qCurveTo((x0, y1), (x0 + r, y1))
    pen.lineTo((x1 - r, y1)); pen.qCurveTo((x1, y1), (x1, y1 - r)); pen.lineTo((x1, y0 + r))
    pen.qCurveTo((x1, y0), (x1 - r, y0)); pen.lineTo((x0 + r, y0)); pen.qCurveTo((x0, y0), (x0, y0 + r))
    pen.closePath()


def make_punct(name, W, H, u):
    """Dot-based punctuation drawn per weight in final coordinates: square dots as wide as the stems,
    commas and quotes are a dot with a slanted tail (the target's blocky proportions)."""
    T = 256 + 139 * u                      # comma tail depth
    ctop = max(960 + 174 * u, 2.35 * W)    # top of the colon's upper dot (dots never touch)
    gap = max(0.3 * W, 100)                # between the two marks of a double quote
    p = pathops.Path(); pen = p.getPen()

    def dot(x, y):
        _poly(pen, [(x, y), (x, y + W), (x + W, y + W), (x + W, y)])

    def comma(x, y, flip=False):          # (x, y) = bottom-left of its dot
        pts = [(0, 0), (0, W), (W, W), (W, 0)]
        tail = [(0.45 * W, 1), (W, 1), (0.45 * W, -T), (-0.1 * W, -T)]
        for poly in (pts, tail):
            if flip:  # rotate 180 degrees about the dot's centre
                poly = [(W - a, W - b) for a, b in poly]
            _poly(pen, [(x + a, y + b) for a, b in poly])

    def wedge(x):
        hgt = W + T
        _poly(pen, [(x, CAP), (x + W, CAP), (x + 0.775 * W, CAP - hgt), (x + 0.225 * W, CAP - hgt)])

    step = 1.1 * W + gap
    if name == "period":
        dot(0, 0)
    elif name == "ellipsis":
        g = max(0.9 * W, 150)
        for i in range(3):
            dot(i * (W + g), 0)
    elif name == "underscore":
        h = max(0.36 * H, 40)
        _poly(pen, [(0, -250), (0, -250 + h), (1088 + 270 * u, -250 + h), (1088 + 270 * u, -250)])
    elif name == "colon":
        dot(0, 0); dot(0, ctop - W)
    elif name in ("comma", "quotesinglbase"):
        comma(0, 0)
    elif name == "semicolon":
        comma(0, 0); dot(0, ctop - W)
    elif name == "quotedblbase":
        comma(0, 0); comma(step, 0)
    elif name == "quoteright":
        comma(0, CAP - W)
    elif name == "quotedblright":
        comma(0, CAP - W); comma(step, CAP - W)
    elif name == "quoteleft":
        comma(0, CAP - W - T, flip=True)
    elif name == "quotedblleft":
        comma(0, CAP - W - T, flip=True); comma(step, CAP - W - T, flip=True)
    elif name == "quotesingle":
        wedge(0)
    elif name == "quotedbl":
        wedge(0); wedge(W + gap)
    elif name in ("hyphen", "endash", "emdash"):
        h = H * (1 + 0.15 * u)
        yc = 592 + 87 * u
        w = {"hyphen": 768 - 43 * u, "endash": 832 + 134 * u, "emdash": 1088 + 843 * u}[name]
        _poly(pen, [(0, yc - h / 2), (0, yc + h / 2), (w, yc + h / 2), (w, yc - h / 2)])
    elif name == "degree":
        S = 620 + 146 * u
        tv, th = max(0.55 * W, 46), max(0.55 * W, 46) * 0.85
        _rrect(pen, 0, CAP - S, S, CAP, 0.3 * S)
        hole = pathops.Path()
        _rrect(hole.getPen(), tv, CAP - S + th, S - tv, CAP - th, max(0.3 * S - tv, 0.08 * S))
        return pathops.op(pathops.simplify(p, fix_winding=True), pathops.simplify(hole, fix_winding=True),
                          pathops.PathOp.DIFFERENCE, fix_winding=True)
    return pathops.simplify(p, fix_winding=True)


TRIM_GLYPHS = {"S", "two", "three", "five", "six", "nine", "dollar", "C", "J", "question", "questiondown", "ampersand"}
APERTURE_KEEP = 0.55   # after weighting, an aperture keeps at least this fraction of Michroma's opening


def trim_terminals(src, dv, name="", dh=0):
    """Shorten terminals (Michroma ends them with flat horizontal cuts) so that growing the
    horizontals by dv leaves the aperture in front of each terminal open, instead of thinning
    the whole glyph. Heavier weights get shorter terminals, as in the design target."""
    rec = RecordingPen()
    src.draw(rec)
    pts, caps = [], []
    for op, args in rec.value:
        if op == "moveTo":
            pts = [args[0]]
        elif op == "lineTo":
            a, b = pts[-1], args[0]
            if abs(a[1] - b[1]) < 1 and 0.75 * V0 < abs(a[0] - b[0]) < 1.4 * V0:
                caps.append((min(a[0], b[0]), max(a[0], b[0]), a[1]))
            pts.append(b)
        elif op in ("qCurveTo", "curveTo"):
            pts.append(args[-1])
        elif op == "closePath" and len(pts) > 1:
            a, b = pts[-1], pts[0]
            if abs(a[1] - b[1]) < 1 and 0.75 * V0 < abs(a[0] - b[0]) < 1.4 * V0:
                caps.append((min(a[0], b[0]), max(a[0], b[0]), a[1]))
    cut = pathops.Path(); pen = cut.getPen()
    for x0, x1, y in caps:
        xc = (x0 + x1) / 2
        if src.contains((xc, y + 4)) == src.contains((xc, y - 4)):
            continue  # not an end cap
        d = -1 if src.contains((xc, y + 4)) else 1   # direction the terminal points
        gaps = []
        for xs in (x0 + 4, x0 + 0.25 * (x1 - x0), xc, x0 + 0.75 * (x1 - x0), x1 - 4):
            for t in range(8, 1400, 4):
                if src.contains((xs, y + d * t)):
                    gaps.append(t)
                    break
        if not gaps:
            continue
        gap = min(gaps)
        need = max(APERTURE_KEEP * gap, 2 * MIN_GAP + 12) - (gap - 2 * dv)
        if need <= 0:
            continue
        need = min(need, 0.6 * gap + 2 * dv)
        ya, yb = sorted((y + d * 2, y - d * need))
        m = 0.3 * V0   # the terminal's sides curve away near the tip: cut a little wider
        box = [(x0 - m, ya), (x0 - m, yb), (x1 + m, yb), (x1 + m, ya)]
        one = pathops.Path()
        _poly(one.getPen(), box)
        if ncontours(pathops.op(src, one, pathops.PathOp.DIFFERENCE, fix_winding=True)) != ncontours(src):
            continue  # that edge is the end of a stem, not a terminal
        _poly(pen, box)
    if name == "three" and dh > 0:
        # the middle arm stops short of the two terminals (shorter as the weight grows)
        _poly(pen, [(700, 600), (700, 990), (815 + 1.2 * dh, 990), (815 + 1.2 * dh, 600)])
    if not len(cut):
        return src
    p = pathops.op(src, cut, pathops.PathOp.DIFFERENCE, fix_winding=True)
    # drop slivers the cut may have left behind
    keep = pathops.Path(); kpen = keep.getPen()
    for c in _contours(pathops.simplify(p, clockwise=True)):
        if abs(_area(c)) < 0.15 * V0 * V0:
            continue
        for op, args in c:
            getattr(kpen, op)(*args)
    p = keep
    # snap to integers so the offsetter does not trip over hairline slivers
    rec = RecordingPen(); p.draw(rec)
    q = pathops.Path(); pen = q.getPen()
    for op, args in rec.value:
        getattr(pen, op)(*[(round(x), round(y)) for x, y in args])
    return pathops.simplify(q, fix_winding=True)


MARKS = {"gravecomb", "acutecomb", "uni0302", "tildecomb", "uni0308", "uni030A"}


def make_mark(name, W, H, u, cx):
    """Accents drawn per weight: short, wide and sturdy (target proportions), sitting
    just above cap height when placed on a capital (composites add 384)."""
    s = 0.58 * W + 50                      # stroke
    y0 = XH + 125 - 20 * u                 # bottom of the accent (cap height + gap after +384)
    p = pathops.Path(); pen = p.getPen()

    def para(w, h, mirror=False):
        th = s
        for _ in range(6):                  # horizontal run that gives a perpendicular stroke of s
            th = min(0.8 * w, s / math.sin(math.atan2(h, max(w - th, 1))))
        pts = [(0, h), (th, h), (w, 0), (w - th, 0)]
        if mirror:
            pts = [(w - x, y) for x, y in pts]
        _poly(pen, [(cx - w / 2 + x, y0 + y) for x, y in pts])

    if name in ("gravecomb", "acutecomb"):
        para(660 - 24 * u, 420 - 60 * u, mirror=(name == "acutecomb"))
    elif name == "uni0302":
        w, h = 832 + 11 * u, 330 - 75 * u
        s = min(s, 0.75 * h)
        h = max(h, 1.15 * s)
        th = s
        for _ in range(6):
            th = min(0.45 * w, s / math.sin(math.atan2(h, max(w / 2 - th / 2, 1))))
        x0 = cx - w / 2
        _poly(pen, [(x0, y0), (x0 + th, y0), (x0 + w / 2 + th / 2, y0 + h), (x0 + w / 2 - th / 2, y0 + h)])
        _poly(pen, [(x0 + w, y0), (x0 + w - th, y0), (x0 + w / 2 - th / 2, y0 + h), (x0 + w / 2 + th / 2, y0 + h)])
    elif name == "tildecomb":
        w, h = 840 - 50 * u, 300 + 50 * u
        s = min(s, 0.55 * h)
        h = max(h, 1.6 * s)
        x0 = cx - w / 2
        c = [(x0 + s / 2, y0 + s / 2 + 0.1 * (h - s)), (x0 + 0.36 * w, y0 + h - s / 2),
             (x0 + 0.64 * w, y0 + s / 2), (x0 + w - s / 2, y0 + h - s / 2 - 0.1 * (h - s))]
        line = pathops.Path(); lp = line.getPen()
        lp.moveTo(c[0])
        for q in c[1:]:
            lp.lineTo(q)
        lp.endPath()
        line.stroke(s, pathops.LineCap.SQUARE_CAP, pathops.LineJoin.MITER_JOIN, 4)
        clip = pathops.Path()
        _poly(clip.getPen(), [(x0, y0), (x0, y0 + h), (x0 + w, y0 + h), (x0 + w, y0)])
        return pathops.op(line, clip, pathops.PathOp.INTERSECTION, fix_winding=True)
    elif name == "uni0308":
        d = max(W * (1 - 0.43 * min(u, 1)), 110)
        gap = max(516 - 338 * u, 0.5 * d)
        x0 = cx - (2 * d + gap) / 2
        for x in (x0, x0 + d + gap):
            _poly(pen, [(x, y0), (x, y0 + d), (x + d, y0 + d), (x + d, y0)])
    elif name == "uni030A":
        S = 520 - 90 * u
        tv = max(0.8 * s, 40)
        _rrect(pen, cx - S / 2, y0, cx + S / 2, y0 + S, 0.32 * S)
        hole = pathops.Path()
        _rrect(hole.getPen(), cx - S / 2 + tv, y0 + tv, cx + S / 2 - tv, y0 + S - tv, max(0.32 * S - tv, 0.1 * S))
        return pathops.op(pathops.simplify(p, fix_winding=True), pathops.simplify(hole, fix_winding=True),
                          pathops.PathOp.DIFFERENCE, fix_winding=True)
    return pathops.simplify(p, fix_winding=True)


CAP_PER_EM = 0.795        # capitals are this tall relative to the font size (design target)
ASC_EM, DESC_EM = 1.057, 0.261   # default line: ascender / descender in em (line-height: normal = 1.318)


def set_vertical_metrics(f):
    """Scale the em so capitals come out as large as the target's at the same font size,
    and set the default line spacing to the same proportions."""
    upm = round(CAP / CAP_PER_EM)
    f["head"].unitsPerEm = upm
    asc, desc = round(ASC_EM * upm), round(DESC_EM * upm)
    hh, os2 = f["hhea"], f["OS/2"]
    hh.ascent, hh.descent, hh.lineGap = asc, -desc, 0
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = asc, -desc, 0
    os2.fsSelection |= 1 << 7    # USE_TYPO_METRICS
    glyf = f["glyf"]
    ymax = max((getattr(glyf[g], "yMax", 0) for g in f.getGlyphOrder()), default=asc)
    ymin = min((getattr(glyf[g], "yMin", 0) for g in f.getGlyphOrder()), default=-desc)
    os2.usWinAscent, os2.usWinDescent = max(asc, ymax), max(desc, -ymin)   # Windows clips outside these
    f["head"].yMax, f["head"].yMin = ymax, ymin


def make_R(p, dh, dv, sx):
    """R for one weight, from that weight's P: carve the bowl's lower-right corner round and
    add a straight leg with a rounded top-right corner, so the curves meet in a notch."""
    xr = p.bounds[2]
    stem = V0 * sx + 2 * dh
    yb = P_BAR_BOTTOM - dv                      # bowl bottom in offset space
    bx, by = R_BOWL_R[0] * sx + dh, R_BOWL_R[1] + dv
    cut = pathops.Path(); pen = cut.getPen()
    pen.moveTo((xr - bx, yb - 20)); pen.lineTo((xr + 20, yb - 20)); pen.lineTo((xr + 20, yb + by))
    pen.lineTo((xr, yb + by)); pen.qCurveTo((xr, yb), (xr - bx, yb)); pen.closePath()
    p = pathops.op(p, cut, pathops.PathOp.DIFFERENCE, fix_winding=True)
    T = yb + R_LEG_TOP - P_BAR_BOTTOM + dv
    lx, ly = stem, R_LEG_R[1] + dv
    leg = pathops.Path(); pen = leg.getPen()
    pen.moveTo((xr - stem, -dv)); pen.lineTo((xr - stem, T)); pen.lineTo((xr - lx, T))
    pen.qCurveTo((xr, T), (xr, T - ly)); pen.lineTo((xr, -dv)); pen.closePath()
    return pathops.op(p, leg, pathops.PathOp.UNION, fix_winding=True)


ITALIC_SLANT_DEG = 10.0
DIGITS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
PANOSE_WEIGHT = {100: 2, 200: 3, 300: 4, 400: 5, 500: 6, 600: 7, 700: 8, 800: 9, 900: 10}


ITALIC_CORNER_K = 0.8      # corner compensation strength (handle scale per 90 deg of angle change)


def _optical_contour(pts, on, t, yc):
    """Shear one closed quadratic contour and correct it optically.
    1) corner compensation: a rounded right-angle corner that the shear makes acute gets rounder, one
       it makes obtuse gets squarer (its off-curve points are scaled about the corner vertex, so the
       tangents to the neighbouring edges are kept);
    2) extrema: every quadratic piece whose x or y extremum now lies inside it is split there.
    pts are float (x, y), on is the on-curve flag list. Returns (pts, on)."""
    n = len(pts)
    sh = [(x + (y - yc) * t, y) for x, y in pts]
    out = list(sh)
    if any(on):
        k0 = on.index(True)
        i = k0
        while True:
            j = (i + 1) % n
            run = []
            while not on[j]:
                run.append(j)
                j = (j + 1) % n
            if run:
                def corner(P, A, B, Q):
                    d0 = (A[0] - P[0], A[1] - P[1]); d1 = (Q[0] - B[0], Q[1] - B[1])
                    den = d0[0] * d1[1] - d0[1] * d1[0]
                    if abs(den) < 1e-9:
                        return None
                    s = ((B[0] - P[0]) * d1[1] - (B[1] - P[1]) * d1[0]) / den
                    V = (P[0] + s * d0[0], P[1] + s * d0[1])
                    u = (P[0] - V[0], P[1] - V[1]); w = (Q[0] - V[0], Q[1] - V[1])
                    lu, lw = math.hypot(*u), math.hypot(*w)
                    if lu < 1e-6 or lw < 1e-6:
                        return None
                    ang = math.degrees(math.acos(max(-1, min(1, (u[0] * w[0] + u[1] * w[1]) / (lu * lw)))))
                    return V, ang, lu, lw
                c0 = corner(pts[i], pts[run[0]], pts[run[-1]], pts[j])
                c1 = corner(sh[i], sh[run[0]], sh[run[-1]], sh[j])
                if c0 and c1 and abs(c0[1] - 90) < 3 and abs(c1[1] - 90) > 3:
                    V, ang, lu, lw = c1
                    lam = 1 + ITALIC_CORNER_K * (90 - ang) / 90
                    if lam > 1:                                       # never past the corner's ends
                        da = math.dist(sh[run[0]], V); db = math.dist(sh[run[-1]], V)
                        lam = min(lam, 0.97 * lu / max(da, 1e-6), 0.97 * lw / max(db, 1e-6))
                        lam = max(lam, 1.0)
                    for r in run:
                        out[r] = (V[0] + (sh[r][0] - V[0]) * lam, V[1] + (sh[r][1] - V[1]) * lam)
            i = j
            if i == k0:
                break
    # expand implied on-curve points, insert extrema, re-imply untouched midpoints
    ex_p, ex_on, keep = [], [], []
    for k in range(n):
        ex_p.append(out[k]); ex_on.append(on[k]); keep.append(on[k])
        nk = (k + 1) % n
        if not on[k] and not on[nk]:
            ex_p.append(((out[k][0] + out[nk][0]) / 2, (out[k][1] + out[nk][1]) / 2)); ex_on.append(True); keep.append(False)
    m = len(ex_p)
    res_p, res_on, res_keep = [], [], []
    for k in range(m):
        res_p.append(ex_p[k]); res_on.append(ex_on[k]); res_keep.append(keep[k])
        if ex_on[k]:
            continue
        P, C, Q = ex_p[k - 1], ex_p[k], ex_p[(k + 1) % m]
        ts = []
        for ax in (0, 1):
            den = P[ax] - 2 * C[ax] + Q[ax]
            if abs(den) > 1e-9:
                tt = (P[ax] - C[ax]) / den
                if 0 < tt < 1:
                    B = (1 - tt) ** 2 * P[ax] + 2 * (1 - tt) * tt * C[ax] + tt * tt * Q[ax]
                    bulge = min(abs(B - P[ax]), abs(B - Q[ax])) if (B - P[ax]) * (B - Q[ax]) > 0 else 0
                    L = math.dist(P, Q)
                    if bulge >= 1.0 and min(tt, 1 - tt) * L >= 4:
                        ts.append(tt)
        if ts:
            tt = ts[0]
            res_p[-1] = ((1 - tt) * P[0] + tt * C[0], (1 - tt) * P[1] + tt * C[1])
            Bp = ((1 - tt) ** 2 * P[0] + 2 * (1 - tt) * tt * C[0] + tt * tt * Q[0],
                  (1 - tt) ** 2 * P[1] + 2 * (1 - tt) * tt * C[1] + tt * tt * Q[1])
            res_p.append(Bp); res_on.append(True); res_keep.append(True)
            res_p.append(((1 - tt) * C[0] + tt * Q[0], (1 - tt) * C[1] + tt * Q[1])); res_on.append(False); res_keep.append(False)
    # drop implied on-curve points that are still exact midpoints of their off-curve neighbours
    fin_p, fin_on = [], []
    L = len(res_p)
    for k in range(L):
        if res_on[k] and not res_keep[k]:
            a, b = res_p[k - 1], res_p[(k + 1) % L]
            if not res_on[k - 1] and not res_on[(k + 1) % L] and \
                    math.dist(res_p[k], ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)) < 0.01:
                continue
        fin_p.append(res_p[k]); fin_on.append(res_on[k])
    return fin_p, fin_on


# geometric shapes read as icons: they stay upright in the italic (convention), only their advance is kept
UPRIGHT_IN_ITALIC = {"uni25A0", "uni25A1", "uni25B2", "uni25B6", "uni25BC", "uni25C0", "uni25CB", "uni25CF", "lozenge",
                     "uni25AA", "uni25AB", "uni25B3", "uni25B4", "uni25B5", "uni25B7", "uni25B8", "uni25B9",
                     "uni25BD", "uni25BE", "uni25BF", "uni25C1", "uni25C2", "uni25C3", "uni25C6", "uni25C7",
                     "uni25E6", "uni25CC", "uni24B9"}


def apply_oblique(f, deg=ITALIC_SLANT_DEG):
    """Optical oblique: 10 deg shear pivoted at y = CAP/2 (exact composite alignment), with corner
    compensation (rounded corners turned acute get rounder, obtuse ones squarer) and extrema points."""
    from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
    t = math.tan(math.radians(deg))
    yc = CAP / 2
    glyf, hmtx = f["glyf"], f["hmtx"]
    for name in f.getGlyphOrder():
        g = glyf[name]
        if g.isComposite():
            for c in g.components:
                c.x = round(c.x + c.y * t)
        elif g.numberOfContours > 0 and name not in UPRIGHT_IN_ITALIC:
            coords, ends, flags = g.getCoordinates(glyf)
            new_c, new_f, new_e, s = [], [], [], 0
            for e in ends:
                pts = [tuple(map(float, coords[k])) for k in range(s, e + 1)]
                on = [bool(flags[k] & 1) for k in range(s, e + 1)]
                pts, on = _optical_contour(pts, on, t, yc)
                new_c += [(round(x), round(y)) for x, y in pts]
                new_f += [1 if o else 0 for o in on]
                new_e.append(len(new_c) - 1)
                s = e + 1
            g.coordinates = GlyphCoordinates(new_c)
            g.flags = bytearray(new_f)
            g.endPtsOfContours = new_e
            g.program = __import__("fontTools.ttLib.tables.ttProgram", fromlist=["Program"]).Program()
            g.program.fromBytecode(b"")
    for name in f.getGlyphOrder():
        g = glyf[name]
        g.recalcBounds(glyf)
        hmtx[name] = (hmtx[name][0], getattr(g, "xMin", 0) if g.numberOfContours != 0 else 0)
    f["post"].italicAngle = -float(deg)
    f["hhea"].caretSlopeRise = 1000
    f["hhea"].caretSlopeRun = round(1000 * t)


def add_opentype_pro_features(f):
    """Add .tnum alternates (incl. zero.tnum.zero/dot) + complete Phase 1 OpenType GSUB pack:
    aalt, pnum, tnum, zero (Slashed Zero), ss01 (Dotted Zero), numr, dnom, frac, sups, subs, sinf, ordn.
    """
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    glyf, hmtx = f["glyf"], f["hmtx"]
    order = list(f.getGlyphOrder())
    tab_adv = max(hmtx[d][0] for d in DIGITS)

    def _make_tnum(base_name, tname):
        dx = round((tab_adv - hmtx[base_name][0]) / 2)
        g = Glyph(); g.numberOfContours = -1; g.components = []
        c = GlyphComponent(); c.glyphName = base_name; c.x, c.y = dx, 0; c.flags = 0x4
        g.components.append(c)
        glyf[tname] = g
        g.recalcBounds(glyf)
        hmtx[tname] = (tab_adv, getattr(g, "xMin", 0))
        if tname not in order:
            order.append(tname)

    for d in DIGITS:
        _make_tnum(d, f"{d}.tnum")
    _make_tnum("zero.zero", "zero.tnum.zero")
    _make_tnum("zero.dot", "zero.tnum.dot")
    f.setGlyphOrder(order)

    figs_base = " ".join(DIGITS)
    figs_tnum = " ".join(f"{d}.tnum" for d in DIGITS)
    figs_numr = " ".join(f"{d}.numr" for d in DIGITS)
    figs_dnom = " ".join(f"{d}.dnom" for d in DIGITS)
    figs_subs = " ".join(f"{d}.subs" for d in DIGITS)

    aalt_lines = [
        "  sub zero from [zero.zero zero.dot zero.tnum zero.tnum.zero zero.tnum.dot zero.numr zero.dnom zero.subs];",
    ] + [
        f"  sub {d} from [{d}.tnum {d}.numr {d}.dnom {d}.subs];" for d in DIGITS[1:]
    ] + [
        "  sub A by ordfeminine;",
        "  sub O by ordmasculine;",
        "  sub slash by fraction;",
    ]

    fea = f"""languagesystem DFLT dflt;
languagesystem latn dflt;
languagesystem latn TRK;
languagesystem latn AZE;
languagesystem latn CRT;
languagesystem latn GAG;
languagesystem latn KAZ;
languagesystem latn TAT;
languagesystem latn ROM;
languagesystem latn MOL;
languagesystem grek dflt;
languagesystem cyrl dflt;

feature ccmp {{
  # Latvian/Livonian: K L N R G take a comma below where Unicode decomposes to a cedilla
  sub [K L N R G] uni0327' by uni0326;
  # L + caron: the apostrophe caron in the upper-right pocket (as in the precomposed Ľ)
  sub L uni030C' by uni030C.alt;
}} ccmp;

feature locl {{
  script latn;
  language TRK exclude_dflt;   # Turkic: lowercase i capitalises to İ; capital I stays dotless
  lookup locl_dotted_i {{
    sub i by Idotaccent;
  }} locl_dotted_i;
  language AZE exclude_dflt; lookup locl_dotted_i;
  language CRT exclude_dflt; lookup locl_dotted_i;
  language GAG exclude_dflt; lookup locl_dotted_i;
  language KAZ exclude_dflt; lookup locl_dotted_i;
  language TAT exclude_dflt; lookup locl_dotted_i;
  language ROM exclude_dflt;   # Romanian/Moldovan: S and T take the comma below
  lookup locl_comma {{
    sub Scedilla by Scommaaccent;
    sub Tcedilla by Tcommaaccent;
  }} locl_comma;
  language MOL exclude_dflt; lookup locl_comma;
}} locl;

@figs_base = [{figs_base}];
@figs_tnum = [{figs_tnum}];
@figs_numr = [{figs_numr}];
@figs_dnom = [{figs_dnom}];
@figs_subs = [{figs_subs}];
@figs_in   = [{figs_base} {figs_tnum} zero.zero zero.dot zero.tnum.zero zero.tnum.dot];
@figs_to_numr = [{figs_numr} {figs_numr} zero.numr zero.numr zero.numr zero.numr];
@figs_to_dnom = [{figs_dnom} {figs_dnom} zero.dnom zero.dnom zero.dnom zero.dnom];
@figs_to_subs = [{figs_subs} {figs_subs} zero.subs zero.subs zero.subs zero.subs];

lookup frac_numr_sub {{
  sub @figs_in by @figs_to_numr;
}} frac_numr_sub;

lookup frac_dnom_sub {{
  sub @figs_in by @figs_to_dnom;
}} frac_dnom_sub;

feature aalt {{
{chr(10).join(aalt_lines)}
}} aalt;

feature pnum {{
  sub @figs_tnum by @figs_base;
  sub zero.tnum.zero by zero.zero;
  sub zero.tnum.dot by zero.dot;
}} pnum;

feature tnum {{
  sub @figs_base by @figs_tnum;
  sub zero.zero by zero.tnum.zero;
  sub zero.dot by zero.tnum.dot;
}} tnum;

feature zero {{
  sub zero by zero.zero;
  sub zero.tnum by zero.tnum.zero;
}} zero;

feature ss01 {{
  featureNames {{
    name "Dotted Zero";
  }};
  sub zero by zero.dot;
  sub zero.tnum by zero.tnum.dot;
}} ss01;

feature numr {{
  sub @figs_in by @figs_to_numr;
}} numr;

feature dnom {{
  sub @figs_in by @figs_to_dnom;
}} dnom;

feature frac {{
  lookup frac_slash {{
    sub @figs_in [slash fraction]' @figs_in by fraction;
  }} frac_slash;
  lookup frac_numr {{
    sub @figs_in' lookup frac_numr_sub @figs_in @figs_in @figs_in @figs_in fraction;
    sub @figs_in' lookup frac_numr_sub @figs_in @figs_in @figs_in fraction;
    sub @figs_in' lookup frac_numr_sub @figs_in @figs_in fraction;
    sub @figs_in' lookup frac_numr_sub @figs_in fraction;
    sub @figs_in' lookup frac_numr_sub fraction;
  }} frac_numr;
  lookup frac_dnom {{
    sub [fraction @figs_dnom] @figs_in' lookup frac_dnom_sub;
  }} frac_dnom;
}} frac;

feature sups {{
  sub @figs_in by @figs_to_numr;
}} sups;

feature subs {{
  sub @figs_in by @figs_to_subs;
}} subs;

feature sinf {{
  sub @figs_in by @figs_to_subs;
}} sinf;

feature ordn {{
  sub @figs_in A' by ordfeminine;
  sub @figs_in O' by ordmasculine;
}} ordn;
"""
    addOpenTypeFeaturesFromString(f, fea, tables=["GSUB", "name"])


def add_legacy_kern(f, max_pairs=10000):
    """Mirror GPOS kern pairs into a legacy TrueType Format-0 kern table for older desktop apps."""
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables._k_e_r_n import KernTable_format_0
    pairs = {}
    if "GPOS" in f:
        gpos = f["GPOS"].table
        for lk in (gpos.LookupList.Lookup if gpos.LookupList else []):
            if lk.LookupType != 2:
                continue
            for st in lk.SubTable:
                if st.Format == 1:
                    for g1, ps in zip(st.Coverage.glyphs, st.PairSet):
                        for rec in ps.PairValueRecord:
                            v = rec.Value1.XAdvance if rec.Value1 else 0
                            if v:
                                pairs[(g1, rec.SecondGlyph)] = int(v)
    if not pairs:
        return
    if len(pairs) > max_pairs:
        # Keep the strongest kerning pairs so Format-0 subtable stays safely within uint16 byte limit
        top = sorted(pairs.items(), key=lambda kv: abs(kv[1]), reverse=True)[:max_pairs]
        pairs = dict(top)
    kern = newTable("kern")
    kern.version = 0
    st0 = KernTable_format_0()
    st0.version = 0
    st0.coverage = 1
    st0.kernTable = pairs
    kern.kernTables = [st0]
    f["kern"] = kern


def hint_ttf_file(ttf_path):
    """Apply ttfautohint for crisp low-DPI rendering while preserving outlines & tables.
    Google Fonts preset: natural stem widths for grayscale and DirectWrite (keeps Bold/Black counters
    open at 10-14 px), strong for GDI ClearType; latn fallback script."""
    import ttfautohint
    from ttfautohint.options import StemWidthMode
    tmp = ttf_path + ".hint.tmp"
    ttfautohint.ttfautohint(
        in_file=ttf_path,
        out_file=tmp,
        hint_composites=False,
        no_info=True,
        symbol=False,
        fallback_script="latn",
        gray_stem_width_mode=StemWidthMode.NATURAL,
        gdi_cleartype_stem_width_mode=StemWidthMode.STRONG,
        dw_cleartype_stem_width_mode=StemWidthMode.NATURAL,
    )
    os.replace(tmp, ttf_path)


_UNI_CACHE = {}


def _enforce_uniwidth_composites(f, uni_spec):
    """Ensure every glyph (including extended/spacing/pro composites) matches exact uniwidth advance."""
    glyf, hmtx = f["glyf"], f["hmtx"]
    adv_map = uni_spec["adv"]
    for name in f.getGlyphOrder():
        target = adv_map.get(name)
        if target is None:
            continue
        cur_adv, _ = hmtx[name]
        if cur_adv == target:
            continue
        g = glyf[name]
        if g.isComposite() and target > 0:
            dx = round((target - cur_adv) * 0.5)
            if dx:
                for c in g.components:
                    c.x += dx
            g.recalcBounds(glyf)
            hmtx[name] = (target, getattr(g, "xMin", 0))
        else:
            hmtx[name] = (target, hmtx[name][1])


def _get_uniwidth_bundle(italic=False):
    """Build canonical uniwidth advance table + duplexed kerning once from Black (and BlackItalic)."""
    if "spec" not in _UNI_CACHE:
        w_blk = WEIGHTS[-1]  # (900, "Black", 600, 410, 1.10)
        f_blk, ratios, lsbs = _build_font_core(*w_blk, italic=False, uni_spec=None, return_meta=True)
        adv_map = {g: f_blk["hmtx"][g][0] for g in f_blk.getGlyphOrder()}
        _UNI_CACHE["spec"] = {"adv": adv_map, "ratio": ratios, "lsb": lsbs}
    spec = _UNI_CACHE["spec"]
    kkey = "kern_it" if italic else "kern_up"
    if kkey not in _UNI_CACHE:
        w_blk = WEIGHTS[-1]
        f_k = _build_font_core(*w_blk, italic=italic, uni_spec=spec)
        cmap = f_k.getBestCmap()
        kern_names = sorted({g for cp, g in cmap.items()
                             if (chr(cp).isupper() or (0x30 <= cp <= 0x39) or chr(cp) in KERN_PUNCT) and cp < 0x2200})
        pairs, _ = autokern.compute(f_k.getGlyphSet(), kern_names, CAP)
        _UNI_CACHE[kkey] = pairs
    return spec, _UNI_CACHE[kkey]


def _build_font_core(wclass, style, vstem, hstem, u, italic=False, uni_spec=None, return_meta=False):
    f = TTFont(SRC)
    fix_source(f)
    gs = f.getGlyphSet()
    glyf, hmtx = f["glyf"], f["hmtx"]
    from fontTools.ttLib.tables._g_l_y_f import Glyph
    order = list(f.getGlyphOrder())
    added_constructed = []
    for gname in construct.G:
        if gname not in glyf:
            glyf[gname] = Glyph()
            is_mk = "comb" in gname or gname.startswith("uni030") or gname.startswith("uni032")
            hmtx[gname] = (0 if is_mk else 1000, 0)
            order.append(gname)
            added_constructed.append(gname)
    if added_constructed:
        f.setGlyphOrder(order)
        gs = f.getGlyphSet()
    rev = {}
    for cp, g in f.getBestCmap().items():
        rev.setdefault(g, cp)

    # Uniwidth spacing reference: anchor clean sidebearings at u_sb = 1.0 (symmetric Bold-grade rhythm)
    u_sb = 1.0
    sx = 1 - COND * u_sb
    dh = (vstem - V0 * sx) / 2
    dv_cap = dv_for(hstem)
    dv_low = min(dv_cap * LOWER_DV_RATIO, DV_LOWER_MAX) if dv_cap > 0 else dv_cap
    sb_c, sb_m = SB_C * u_sb, 1 - SB_M * u_sb
    newsb = lambda sb: sb_c + sb_m * sb if sb > 0 else sb * sb_m

    kinds, dvs, obounds = {}, {}, {}
    for name in order:
        bp = BoundsPen(gs); gs[name].draw(bp)
        obounds[name] = bp.bounds
        kinds[name] = classify(name, rev.get(name), bp.bounds)
        dvs[name] = dv_cap if kinds[name] == "upper" else dv_low

    tx, newadv = {}, {}
    ratios_out, lsbs_out = {}, {}
    new_glyphs = {}
    for name in order:
        g = glyf[name]
        adv = hmtx[name][0]
        if g.isComposite() and name not in construct.G:
            continue
        if g.numberOfContours == 0 and name not in construct.G:
            if uni_spec is not None and name in uni_spec["adv"]:
                newadv[name] = uni_spec["adv"][name]
            else:
                newadv[name] = round(adv * (1 + SPACE_GROW * u_sb)) if rev.get(name) in (0x20, 0xA0) else adv
            tx[name] = 0
            continue
        k = GLYPH_WEIGHT_SCALE.get(name, 1) * KIND_WEIGHT_SCALE[kinds[name]] if dh > 0 else 1
        gdh, gdv = dh * k, dvs[name] * k
        if name in construct.G:
            # rule-based construction (construct.py): same corner rules at every weight, no offsetting
            if italic:
                # stem compensation: the shear thins every stroke by its new angle; build the outline so
                # that after the shear each stroke has its upright thickness (verticals x sqrt(1+t^2),
                # diagonals per angle inside construct.Diag / strip via SLANT_T)
                _t = math.tan(math.radians(ITALIC_SLANT_DEG))
                construct.SLANT_T = _t
                try:
                    p, clsb, crsb = construct.build(name, vstem * math.hypot(1, _t), hstem)
                finally:
                    construct.SLANT_T = 0.0
            else:
                p, clsb, crsb = construct.build(name, vstem, hstem)
            gdv = 0
            ym = lambda y: y
        elif name in PUNCT or name in MARKS:
            if name in PUNCT:
                p = make_punct(name, vstem, hstem, u)
            else:
                ob = obounds[name]
                p = make_mark(name, vstem, hstem, u, sx * (ob[0] + ob[2]) / 2)
            gdv = 0
            ym = lambda y: y
        else:
            src = glyph_path(gs, {"R": "P", "G": "O"}.get(name, name))
            gsx = sx * GLYPH_WIDTH.get(name, 1.0)
            if name in TRIM_GLYPHS and gdv > 0:
                src = trim_terminals(src, gdv, name, gdh)
            if gdh > 0:
                gdh, gdv = keep_open(src, gdh, gdv, gsx)
            p = offset_path(src, gdh, gdv, gsx)
            if name == "R":
                p = make_R(p, gdh, gdv, sx)
            elif name == "G":
                p = make_G(p, gdh, gdv)
            ym = make_ymap(kinds[name], gdv)
        dvs[name] = gdv  # what this glyph actually got; composites and anchors follow it
        b = p.bounds  # (xMin, yMin, xMax, yMax) after offset, before shifting
        ox0, _, ox1, _ = obounds[name] if obounds[name] else (0, 0, 0, 0)
        if adv == 0:  # zero-width marks: keep centred where they were
            if name in construct.G:
                t = sx * (ox0 + ox1) / 2 - (b[0] + b[2]) / 2
            else:
                t = 0.0
            newadv[name] = 0
        elif name in ("zero.zero", "zero.dot") and "zero" in newadv:
            # Lock Slashed/Dotted Zero to bit-exact same metrics as zero (zero layout shift on toggle!)
            t = tx["zero"]
            newadv[name] = newadv["zero"]
        elif uni_spec is not None and name in uni_spec["adv"] and uni_spec["adv"][name] > 0:
            # True Uniwidth: lock exact advance from canonical spec, optically centered
            target_adv = uni_spec["adv"][name]
            bw = b[2] - b[0]
            slack = target_adv - bw
            if name == "Q":
                lsb = uni_spec["lsb"].get("Q", 98)
            elif name in CLOSE_PUNCT and name in uni_spec["lsb"]:
                # closing punctuation hugs the text on its left with Black's gap; the slack goes to the space side
                lsb = uni_spec["lsb"][name]
            elif name in OPEN_PUNCT and name in uni_spec["lsb"]:
                # opening punctuation hugs the text on its right with Black's gap
                r_blk = uni_spec["ratio"].get(name, 0.5)
                rsb_blk = uni_spec["lsb"][name] * (1 - r_blk) / r_blk if r_blk > 1e-3 else 0
                lsb = round(slack - rsb_blk)
            else:
                ratio = uni_spec["ratio"].get(name, 0.5)
                lsb = round(slack * ratio)
            t = lsb - b[0]
            newadv[name] = target_adv
        else:
            if name == "fraction":
                lsb, rsb = clsb, crsb
            elif name == "I":
                # Keep I compact for uniwidth so Thin/Regular don't open an excessive gap around I
                lsb, rsb = 98, 98
            elif name in construct.G and name not in construct.MT_SB:
                lsb, rsb = clsb, crsb
            else:
                lsb, rsb = newsb(ox0), newsb(adv - ox1)
            if name in construct.MT_SB and name != "I":
                nb1 = lambda sb: SB_C + (1 - SB_M) * sb if sb > 0 else sb * (1 - SB_M)
                ml, mr = (v * construct.CAP_UNITS / construct.T for v in construct.MT_SB[name])
                lsb += u_sb * (ml - nb1(ox0))
                rsb += u_sb * (mr - nb1(adv - ox1))
            t = lsb - b[0]
            newadv[name] = max(0, round(lsb + (b[2] - b[0]) + rsb))
            tot_sb = lsb + rsb
            ratios_out[name] = (lsb / tot_sb) if tot_sb > 1e-3 else 0.5
            lsbs_out[name] = round(lsb)
        tx[name] = 0.0 if adv == 0 else t
        tt = TTGlyphPen(None)
        pen = Cu2QuPen(tt, 1.0, reverse_direction=False)

        class MapPen:
            def __init__(s, other): s.o = other
            def _m(s, pts): return [None if q is None else (q[0] + t, ym(q[1])) for q in pts]
            def moveTo(s, pt): s.o.moveTo(*s._m([pt]))
            def lineTo(s, pt): s.o.lineTo(*s._m([pt]))
            def qCurveTo(s, *pts): s.o.qCurveTo(*s._m(pts))
            def curveTo(s, *pts): s.o.curveTo(*s._m(pts))
            def closePath(s): s.o.closePath()
            def endPath(s): s.o.endPath()

        p.draw(MapPen(pen))
        new_glyphs[name] = tt.glyph(dropImpliedOnCurves=True)

    for name, ng in new_glyphs.items():
        glyf[name] = ng
        ng.recalcBounds(glyf)

    # composites (accented letters): bases move with their new spacing, marks follow their base
    def resolve(name):
        if name in newadv:
            return
        g = glyf[name]
        for c in g.components:
            resolve(c.glyphName)
        adv = hmtx[name][0]
        comps = list(g.components)
        is_base = [i == 0 or kinds.get(c.glyphName) != "mark" for i, c in enumerate(comps)]
        oldx = {i: c.x for i, c in enumerate(comps)}
        # bases (e.g. the three periods of an ellipsis) are laid out left to right with their new widths
        newx, old_end, new_end = {}, None, None
        for i in sorted((i for i in range(len(comps)) if is_base[i]), key=lambda i: oldx[i]):
            cg = comps[i].glyphName
            if old_end is None:
                newx[i] = oldx[i] * sx
            else:
                newx[i] = new_end + sx * (oldx[i] - old_end)
            old_end, new_end = oldx[i] + hmtx[cg][0], newx[i] + newadv[cg]
        base = None
        for i, c in enumerate(comps):
            cg = c.glyphName
            if is_base[i]:
                base = i
                c.x = round(newx[i])
            else:
                bg = comps[base].glyphName
                if bg in construct.G and cg in construct.G:
                    bg_g, cg_g = glyf[bg], glyf[cg]
                    bg_cx = (bg_g.xMin + bg_g.xMax) / 2
                    cg_cx = (cg_g.xMin + cg_g.xMax) / 2
                    c.x = round(newx[base] + bg_cx - cg_cx)
                else:
                    c.x = round(newx[base] + sx * (oldx[i] - oldx[base]) + tx[bg] - tx[cg])
                if dvs[cg] > 0 and obounds[cg] and obounds[cg][1] + c.y > XH / 2:
                    c.y = round(c.y + dvs[cg])  # mark grew downward: lift it to keep the gap
        tx[name] = tx.get(comps[0].glyphName, 0)
        if adv == 0:
            newadv[name] = 0
        else:
            newadv[name] = max(0, round(new_end + sx * (adv - old_end)))
    for name in order:
        if glyf[name].isComposite():
            resolve(name)

    for name in order:
        hmtx[name] = (newadv[name], 0)

    # GPOS: mark anchors follow the outlines, kerning tightens with the spacing
    gpos = f["GPOS"].table

    def fix_anchor(a, glyph, is_mark):
        if a is None:
            return
        a.Format = 1
        for attr in ("XDeviceTable", "YDeviceTable", "AnchorPoint"):
            if hasattr(a, attr):
                delattr(a, attr)
        a.XCoordinate = round(a.XCoordinate * sx + tx.get(glyph, 0))
        if is_mark:
            if a.YCoordinate > XH / 2 and dvs[glyph] > 0:
                a.YCoordinate = round(a.YCoordinate - dvs[glyph])
        elif kinds[glyph] != "mark":
            a.YCoordinate = round(make_ymap(kinds[glyph], dvs[glyph])(a.YCoordinate))

    def scale_vr(vr):
        if vr is None:
            return
        for attr in ("XAdvance", "XPlacement"):
            if hasattr(vr, attr) and getattr(vr, attr):
                setattr(vr, attr, round(getattr(vr, attr) * sb_m))

    for lk in gpos.LookupList.Lookup:
        for st in lk.SubTable:
            if lk.LookupType == 9:
                st = st.ExtSubTable
            lt = st.LookupType if hasattr(st, "LookupType") else lk.LookupType
            if lt == 2:
                if st.Format == 1:
                    for ps in st.PairSet:
                        for pv in ps.PairValueRecord:
                            scale_vr(pv.Value1); scale_vr(getattr(pv, "Value2", None))
                else:
                    for c1 in st.Class1Record:
                        for c2 in c1.Class2Record:
                            scale_vr(c2.Value1); scale_vr(getattr(c2, "Value2", None))
            elif lt == 4:
                for gname, rec in zip(st.MarkCoverage.glyphs, st.MarkArray.MarkRecord):
                    fix_anchor(rec.MarkAnchor, gname, True)
                for gname, rec in zip(st.BaseCoverage.glyphs, st.BaseArray.BaseRecord):
                    for a in rec.BaseAnchor: fix_anchor(a, gname, False)
            elif lt == 5:
                for gname, rec in zip(st.MarkCoverage.glyphs, st.MarkArray.MarkRecord):
                    fix_anchor(rec.MarkAnchor, gname, True)
                for gname, rec in zip(st.LigatureCoverage.glyphs, st.LigatureArray.LigatureAttach):
                    for comp in rec.ComponentRecord:
                        for a in comp.LigatureAnchor: fix_anchor(a, gname, False)
            elif lt == 6:
                for gname, rec in zip(st.Mark1Coverage.glyphs, st.Mark1Array.MarkRecord):
                    fix_anchor(rec.MarkAnchor, gname, True)
                for gname, rec in zip(st.Mark2Coverage.glyphs, st.Mark2Array.Mark2Record):
                    for a in rec.Mark2Anchor: fix_anchor(a, gname, True)

    # drop the original TrueType hinting (it no longer matches the outlines)
    for t in ("fpgm", "prep", "cvt "):
        if t in f:
            del f[t]
    for name in order:
        g = glyf[name]
        if hasattr(g, "program"):
            g.program = ttProgram.Program(); g.program.fromBytecode(b"")
    f["gasp"].gaspRange = {0xFFFF: 0x000F}

    for name in order:
        g = glyf[name]
        g.recalcBounds(glyf)
        hmtx[name] = (hmtx[name][0], getattr(g, "xMin", 0) if g.numberOfContours != 0 else 0)
    f["hhea"].advanceWidthMax = max(a for a, _ in hmtx.metrics.values())
    os2 = f["OS/2"]
    os2.xAvgCharWidth = round(sum(a for a, _ in hmtx.metrics.values() if a) / max(1, sum(1 for a, _ in hmtx.metrics.values() if a)))

    # names / style bits / OS/2 metadata
    head = f["head"]
    os2.usWeightClass = wclass
    os2.usWidthClass = 7                                # Expanded (Extended display typeface)
    os2.achVendID = "ETHZ"                              # OS/2 vendor code (register at Microsoft's vendor list)
    os2.sxHeight = CAP                                  # all-caps typeface: lowercase maps to capitals
    os2.panose.bFamilyType = 2                          # Latin Text / Display
    os2.panose.bSerifStyle = 11                         # Normal Sans
    os2.panose.bWeight = PANOSE_WEIGHT.get(wclass, 5)
    os2.panose.bProportion = 7                          # Extended
    os2.panose.bContrast = 3
    os2.panose.bStrokeVariation = 2
    os2.panose.bArmStyle = 2
    os2.panose.bLetterForm = 9 if italic else 2         # Oblique/Contact vs Normal/Contact
    os2.panose.bMidline = 2
    os2.panose.bXHeight = 4
    full_style = ("Italic" if style == "Regular" else f"{style} Italic") if italic else style
    ps_style = ("Italic" if style == "Regular" else f"{style}Italic") if italic else style
    ribbi = full_style in ("Regular", "Italic", "Bold", "Bold Italic")
    os2.fsSelection &= ~(1 | 32 | 64)
    head.macStyle = 0
    if style == "Bold":
        os2.fsSelection |= 32; head.macStyle |= 1
    if italic:
        os2.fsSelection |= 1; head.macStyle |= 2
    elif style != "Bold":
        os2.fsSelection |= 64
    ps = f"{FAMILY.replace(' ', '')}-{ps_style}"
    nm = f["name"]
    for nid in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 16, 17, 257):
        nm.removeNames(nameID=nid)
    nm.setName(COPYRIGHT, 0, 3, 1, 0x409)
    nm.setName("Ethze", 8, 3, 1, 0x409)                 # manufacturer (vendor ETHZ)
    nm.setName("Ethze", 9, 3, 1, 0x409)                 # designer
    nm.setName(FAMILY if ribbi else f"{FAMILY} {style}", 1, 3, 1, 0x409)
    nm.setName(full_style if ribbi else ("Italic" if italic else "Regular"), 2, 3, 1, 0x409)
    nm.setName(f"1.000;{ps}", 3, 3, 1, 0x409)
    nm.setName(f"{FAMILY} {full_style}", 4, 3, 1, 0x409)
    nm.setName("Version 1.000", 5, 3, 1, 0x409)
    nm.setName(ps, 6, 3, 1, 0x409)
    if not ribbi:
        nm.setName(FAMILY, 16, 3, 1, 0x409)
        nm.setName(full_style, 17, 3, 1, 0x409)
    nm.names = [n for n in nm.names if n.platformID == 3]
    head.fontRevision = 1.0

    # Drop Michroma's legacy GSUB (ss02/dnom/numr) so no dead leftover Michroma outlines survive subsetting
    if "GSUB" in f:
        del f["GSUB"]
    add_extended_composites(f)
    caps_only_subset(f)
    if italic:
        apply_oblique(f, ITALIC_SLANT_DEG)
    add_opentype_pro_features(f)
    if uni_spec is not None:
        _enforce_uniwidth_composites(f, uni_spec)
        f["hhea"].advanceWidthMax = max(a for a, _ in f["hmtx"].metrics.values())
        os2.xAvgCharWidth = round(sum(a for a, _ in f["hmtx"].metrics.values() if a) / max(1, sum(1 for a, _ in f["hmtx"].metrics.values() if a)))
    set_vertical_metrics(f)
    f.mark_fea = build_mark_fea(f, italic=italic)
    if return_meta:
        return f, ratios_out, lsbs_out
    return f


MATH_SIGNS = ("plus", "minus", "multiply", "divide", "equal", "less", "greater", "logicalnot",
              "plusminus", "approxequal", "notequal", "lessequal", "greaterequal")


def finish_metrics(f):
    """Combining marks (U+0300-036F) get zero advance (anchors place them); the math signs share
    one advance, the most common among them, with their outline re-centred."""
    from collections import Counter
    glyf, hmtx = f["glyf"], f["hmtx"]
    cmap = f.getBestCmap()
    for cp, gn in cmap.items():
        if 0x0300 <= cp <= 0x036F and hmtx[gn][0] > 0:
            hmtx[gn] = (0, hmtx[gn][1])
    # drop consecutive duplicate on-curve points (zero-length segments)
    from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
    for n in f.getGlyphOrder():
        g = glyf[n]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        co, fl, ends = list(g.coordinates), list(g.flags), list(g.endPtsOfContours)
        nc, nf, ne, s0 = [], [], [], 0
        for e in ends:
            pts = list(range(s0, e + 1))
            keep = [k for i, k in enumerate(pts)
                    if not (fl[k] & 1 and fl[pts[i - 1]] & 1 and tuple(co[k]) == tuple(co[pts[i - 1]]))]
            if len(keep) < 3:
                keep = pts
            nc += [co[k] for k in keep]; nf += [fl[k] for k in keep]; ne.append(len(nc) - 1)
            s0 = e + 1
        if len(nc) != len(co):
            g.coordinates = GlyphCoordinates(nc); g.flags = bytearray(nf); g.endPtsOfContours = ne
    # ď ť (own glyphs of the capitals) as outlines, not nested components
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    gs = f.getGlyphSet()
    for own in ("dcaron", "tcaron"):
        if own in glyf and glyf[own].isComposite():
            from fontTools.pens.recordingPen import DecomposingRecordingPen
            rec = DecomposingRecordingPen(gs)
            gs[glyf[own].components[0].glyphName].draw(rec)
            pen = TTGlyphPen(None)
            rec.replay(pen)
            glyf[own] = pen.glyph()
            glyf[own].recalcBounds(glyf)
    names = [n for n in MATH_SIGNS if n in glyf]
    target = Counter(hmtx[n][0] for n in names).most_common(1)[0][0]
    for n in names:
        adv, lsb = hmtx[n]
        if adv == target:
            continue
        g = glyf[n]
        dx = round((target - adv) / 2)
        if g.isComposite():
            for c in g.components:
                c.x += dx
        elif g.numberOfContours > 0:
            g.coordinates.translate((dx, 0))
        g.recalcBounds(glyf)
        hmtx[n] = (target, lsb + dx)


def add_stat(f, wclass, italic):
    """STAT for a static instance: the weight axis with all named weights, and the italic axis."""
    from fontTools.otlLib.builder import buildStatTable
    w = next(w for w in WEIGHTS if w[0] == wclass)   # a static carries only its own weight
    v = {"value": w[0], "name": w[1]}
    if w[0] == 400:
        v.update(flags=0x2, linkedValue=700)
    wvals = [v]
    ital = ({"value": 1, "name": "Italic"} if italic else
            {"value": 0, "name": "Roman", "flags": 0x2, "linkedValue": 1})
    buildStatTable(f, [{"tag": "wght", "name": "Weight", "values": wvals},
                       {"tag": "ital", "name": "Italic", "values": [ital]}])


def add_meta(f):
    """'meta' table: the scripts the font is designed for and supports."""
    from fontTools.ttLib import newTable
    m = newTable("meta")
    m.data = {"dlng": "Latn, Cyrl, Grek", "slng": "Latn, Cyrl, Grek"}
    f["meta"] = m


def build_weight(wclass, style, vstem, hstem, u, italic=False, hint=True):
    uni_spec, shared_kern = _get_uniwidth_bundle(italic=italic)
    f = _build_font_core(wclass, style, vstem, hstem, u, italic=italic, uni_spec=uni_spec)
    ps_style = ("Italic" if style == "Regular" else f"{style}Italic") if italic else style
    ps = f"{FAMILY.replace(' ', '')}-{ps_style}"

    finish_metrics(f)
    add_meta(f)
    if hint:   # static fonts only (VF masters get the VF's own STAT)
        add_stat(f, wclass, italic)
    # Duplexed uniwidth kerning: shared Black/BlackItalic pairs keep 0px shift across all 9 weights!
    autokern.apply_pairs(f, shared_kern, extra_fea=getattr(f, "mark_fea", ""))
    add_legacy_kern(f)

    os.makedirs(f"{OUT}/ttf", exist_ok=True)
    os.makedirs(f"{OUT}/woff2", exist_ok=True)
    ttf_path = f"{OUT}/ttf/{ps}.ttf"
    f.save(ttf_path)
    if hint and not os.environ.get("NO_HINT"):
        hint_ttf_file(ttf_path)
    f_out = TTFont(ttf_path)
    f_out.flavor = "woff2"
    f_out.save(f"{OUT}/woff2/{ps}.woff2")
    return ps


if __name__ == "__main__":
    only = sys.argv[2:] or None
    for w in WEIGHTS:
        if only and w[1] not in only and f"{w[1]}Italic" not in only:
            continue
        if not only or w[1] in only:
            print("built", build_weight(*w, italic=False))
        if not only or w[1] in only or f"{w[1]}Italic" in only:
            print("built", build_weight(*w, italic=True))
