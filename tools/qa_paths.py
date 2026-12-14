import sys, math
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
import construct as C
if "--italic" in sys.argv:          # italic build mode: slant stem compensation active (as build.py does)
    import math as _m
    _t = _m.tan(_m.radians(10)); C.SLANT_T = _t
    _b = C.build
    C.build = lambda n, v, h: _b(n, v * _m.hypot(1, _t), h)
from fontTools.pens.recordingPen import RecordingPen
import construct_more as _CM
W = [("Thin",96,84),("ExtraLight",135,118),("Light",181,155),("Regular",234,196),("Medium",304,249),("SemiBold",390,310),("Bold",490,376),("ExtraBold",545,395),("Black",600,410)]
EXPECT = {
    "A":2,"AE":2,"B":3,"D":2,"Eth":2,"Hbar":2,"O":2,"OE":2,"Ohorn":2,"Oslash":3,"P":2,"Q":2,"R":2,"Thorn":2,
    "zero":2,"zero.zero":3,"zero.dot":3,"four":2,"six":2,"eight":3,"nine":2,
    "zero.numr":2,"four.numr":2,"six.numr":2,"eight.numr":3,"nine.numr":2,
    "zero.dnom":2,"four.dnom":2,"six.dnom":2,"eight.dnom":3,"nine.dnom":2,
    "ampersand":2,"approxequal":2,"at":2,"brokenbar":2,"cent":2,"colon":2,"copyright":3,
    "currency":2,"degree":2,"divide":3,"dollar":3,"ellipsis":3,"equal":2,"exclam":2,"exclamdown":2,
    "greaterequal":2,"guillemotleft":2,"guillemotright":2,"infinity":3,"lessequal":2,
    "lozenge":2,"numbersign":2,"onehalf":3,"onequarter":4,"ordfeminine":3,"ordmasculine":3,
    "paragraph":2,"partialdiff":2,"percent":5,"perthousand":7,"plusminus":2,"question":2,
    "questiondown":2,"quotedbl":2,"quotedblbase":2,"quotedblleft":2,"quotedblright":2,
    "registered":4,"section":2,"semicolon":2,"threequarters":4,"trademark":2,
    "uni0308":2,"uni030A":2,"uni030B":2,"uni2206":2,"uni20AB":3,
    "Delta":2,"Theta":3,"Xi":3,"Phi":3,"uni0424":3,
    "uni0411":2,"uni0414":2,"uni042A":2,"uni042B":3,"uni042C":2,"uni042E":2,"uni042F":2,
    "uni0409":2,"uni040A":2,
}
STRAIGHT = {"A","E","F","H","I","K","L","M","N","T","V","W","X","Y","Z","one","four","seven"}
# Expected vertex counts for straight-only glyphs (catches crossings/micro-notches like M/Y/Z/7)
MAX_SEGS = {"E":12,"F":10,"H":12,"I":4,"L":6,"T":8,"V":8,"M":14,"N":10,"Y":9,"Z":10,"seven":7}
bad = 0
EXPECT.update(_CM.EXPECT_MORE)
for st, v, h in W:
    pr = C.P(v * C.T / C.CAP_UNITS, h * C.T / C.CAP_UNITS)
    # Corner rule sanity: inner aspect ratio must stay balanced relative to its outer corner,
    # and 45-deg corner thickness must stay balanced (never pinched) for local-stroke frames too
    co = (4 - 3 * C.K_OUT) / 8
    for label, ro, ri in (("ri", pr.ro, pr.ri), ("ri_b", pr.rb, pr.ri_b), ("ri_f", pr.rf, pr.ri_f)):
        rel = (ri[0] / ri[1]) / (ro[0] / ro[1])
        if not (0.80 <= rel <= 1.25):
            bad += 1; print(st, "RULE", label, f"imbalanced aspect {ri} vs {ro} (rel={rel:.2f})")
    for label, ro, sv, sh in (
        ("O", pr.ro, pr.V, pr.H),
        ("frame", (340, 340), min(pr.V * 0.42, 128), min(pr.H * 0.46, 112)),
        ("at", (340, 340), min(pr.V * 0.48, 160), min(pr.H * 0.52, 130)),
        ("pct", (210, 190), min(pr.V * 0.60, 200), min(pr.H * 0.64, 160)),
    ):
        ri = pr.inner(ro, sv, sh)
        ci = (4 - 3 * pr.ki_for(ro, sv, sh)) / 8
        diag = math.hypot(sv + ci * ri[0] - co * ro[0], sh + ci * ri[1] - co * ro[1])
        sloc = (sv + sh) / 2
        if not (1.02 * sloc <= diag <= 1.28 * sloc):
            bad += 1; print(st, "CORNER45", label, f"diag={diag:.1f} vs S={sloc:.1f} ({(diag/sloc-1)*100:+.0f}%)")
    for name in C.G:
        p, l, r = C.build(name, v, h)
        rec = RecordingPen(); p.draw(rec)
        issues = []; ncont = 0; nsegs = 0
        cur = None; start = None
        for op, args in rec.value:
            if op == "moveTo": cur = args[0]; start = cur; ncont += 1; continue
            if op in ("lineTo", "curveTo", "qCurveTo"):
                end = args[-1]; nsegs += 1
                d = math.dist(cur, end)
                if d < 6: issues.append(f"short {op} {d:.1f} at {tuple(round(c) for c in end)}")
                if op == "curveTo":
                    h1, h2 = args[0], args[1]
                    if math.dist(cur, h1) < 0.5 and math.dist(h2, end) < 0.5 and d > 6: issues.append("degenerate curve")
                cur = end
            if op == "closePath" and cur is not None and math.dist(cur, start) > 0:
                nsegs += 1
                if math.dist(cur, start) < 6: issues.append(f"short closing {math.dist(cur,start):.1f}")
        if ncont != EXPECT.get(name, 1): issues.append(f"contours {ncont}")
        if name in MAX_SEGS and nsegs > MAX_SEGS[name]:
            issues.append(f"extra segs {nsegs} > {MAX_SEGS[name]}")
        if name in C.MT_SB:
            _, y0, _, y1 = p.bounds
            if y0 < -5 or y1 > C.CAP_UNITS + 5:
                issues.append(f"bounds y={y0:.0f}..{y1:.0f}")
        if issues:
            bad += 1; print(st, name, issues[:4])
print("glyph-weights with issues:", bad)
