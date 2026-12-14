# Count curves that are not a clean corner (a cubic whose two ends are axis-aligned and perpendicular),
# and fail on slivers: arc remnants turning < SLIVER_SWEEP deg over < SLIVER_CHORD units (construct.tidy removes them).
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
import construct as C
if "--italic" in sys.argv:          # italic build mode: slant stem compensation active (as build.py does)
    import math as _m
    _t = _m.tan(_m.radians(10)); C.SLANT_T = _t
    _b = C.build
    C.build = lambda n, v, h: _b(n, v * _m.hypot(1, _t), h)
from fontTools.pens.recordingPen import RecordingPen
W = [("Thin",72,64),("Regular",192,161),("Bold",490,376),("Black",600,410)]
ax = lambda a, b: abs(a[0] - b[0]) < 0.5 or abs(a[1] - b[1]) < 0.5
vert = lambda a, b: abs(a[0] - b[0]) < 0.5
tot = 0
slivers = []
for st, v, h in W:
    out = []
    for n in C.G:
        p, _, _ = C.build(n, v, h); r = RecordingPen(); p.draw(r)
        cur = None; bad = []
        for op, a in r.value:
            if op == "moveTo": cur = a[0]
            elif op == "curveTo":
                c1, c2, e = a
                if C._sliver(cur, a): slivers.append(f"{st} {n}")
                if not (ax(cur, c1) and ax(c2, e) and vert(cur, c1) != vert(c2, e)):
                    bad.append(f"{abs(e[0]-cur[0])*1000/1536:.0f}x{abs(e[1]-cur[1])*1000/1536:.0f}")
                cur = e
            elif op == "lineTo": cur = a[0]
        if bad: out.append(f"{n}:{len(bad)}({','.join(bad[:4])})"); tot += len(bad)
    print(st, " ".join(out))
print("total", tot, "(non-corner curves: joins and free curves)")
print("slivers:", len(slivers), " ".join(slivers))
sys.exit(1 if slivers else 0)
