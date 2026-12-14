"""Generate preview/index.html from template + the built fonts. Run after build.py."""
import hashlib, json, os, shutil, unicodedata
from fontTools.ttLib import TTFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
W = ["Thin","ExtraLight","Light","Regular","Medium","SemiBold","Bold","ExtraBold","Black"]
os.makedirs(f"{HERE}/fonts", exist_ok=True)
fam = TTFont(f"{ROOT}/dist/ttf/" + sorted(f for f in os.listdir(f"{ROOT}/dist/ttf") if f.endswith("-Regular.ttf"))[0])
famname = fam["name"].getDebugName(1); ps = fam["name"].getDebugName(6).split("-")[0]
faces = []
for i, w in enumerate(W):
    wt = (i + 1) * 100
    shutil.copy(f"{ROOT}/dist/woff2/{ps}-{w}.woff2", f"{HERE}/fonts/{ps}-{w}.woff2")
    ver = hashlib.sha1(open(f"{HERE}/fonts/{ps}-{w}.woff2", "rb").read()).hexdigest()[:10]
    faces.append(f'@font-face{{font-family:"DX";src:url("fonts/{ps}-{w}.woff2?v={ver}") format("woff2");font-weight:{wt};font-style:normal;font-display:block}}')
    wit = "Italic" if w == "Regular" else f"{w}Italic"
    it_src = f"{ROOT}/dist/woff2/{ps}-{wit}.woff2"
    if os.path.exists(it_src):
        shutil.copy(it_src, f"{HERE}/fonts/{ps}-{wit}.woff2")
        iver = hashlib.sha1(open(f"{HERE}/fonts/{ps}-{wit}.woff2", "rb").read()).hexdigest()[:10]
        faces.append(f'@font-face{{font-family:"DX";src:url("fonts/{ps}-{wit}.woff2?v={iver}") format("woff2");font-weight:{wt};font-style:italic;font-display:block}}')
for vf_style, vf_fname in [("normal", f"{ps}[wght].woff2"), ("italic", f"{ps}-Italic[wght].woff2")]:
    vf_src = f"{ROOT}/dist/variable/{vf_fname}"
    if os.path.exists(vf_src):
        shutil.copy(vf_src, f"{HERE}/fonts/{vf_fname}")
        vver = hashlib.sha1(open(f"{HERE}/fonts/{vf_fname}", "rb").read()).hexdigest()[:10]
        faces.append(f'@font-face{{font-family:"DXVF";src:url("fonts/{vf_fname}?v={vver}") format("woff2");font-weight:100 900;font-style:{vf_style};font-display:block}}')
cps = sorted(c for c in fam.getBestCmap() if c > 0x20 and unicodedata.category(chr(c))[0] not in "CZ" and unicodedata.category(chr(c)) != "Mn")
if os.path.isdir(f"{HERE}/ref-local"):                 # leftover from the old local comparison view
    shutil.rmtree(f"{HERE}/ref-local")
S = set(cps); used = set()
def take(pred):
    out = [c for c in cps if pred(c) and c not in used]; used.update(out); return out
secs = [
 ("Capitals", take(lambda c: 0x41 <= c <= 0x5A)),
 ("Lowercase (shown as capitals)", take(lambda c: 0x61 <= c <= 0x7A)),
 ("Figures", take(lambda c: 0x30 <= c <= 0x39)),
 ("Fractions, superiors, inferiors & ordinals", take(lambda c: c in (0xAA, 0xBA, 0xB2, 0xB3, 0xB9, 0xBC, 0xBD, 0xBE, 0x2044, 0x2070) or (0x2074 <= c <= 0x2079) or (0x2080 <= c <= 0x2089))),
 ("Accented capitals (Latin-1)", take(lambda c: 0xC0 <= c <= 0xDE and c != 0xD7)),
 ("Accented lowercase (shown as capitals)", take(lambda c: 0xDF <= c <= 0xFF and c != 0xF7)),
 ("Central & Eastern Europe, Turkish, Romanian", take(lambda c: (0x100 <= c <= 0x17F) or (0x218 <= c <= 0x21B) or c == 0x1E9E or (0xFB00 <= c <= 0xFB06))),
 ("Vietnamese", take(lambda c: c in (0x1A0, 0x1A1, 0x1AF, 0x1B0) or (0x1EA0 <= c <= 0x1EF9))),
 ("Greek", take(lambda c: 0x0370 <= c <= 0x03FF)),
 ("Cyrillic", take(lambda c: 0x0400 <= c <= 0x04FF)),
]
secs.insert(4, ("Punctuation & symbols", take(lambda c: True)))
names = {c: unicodedata.name(chr(c), "") for c in cps}
html = open(f"{HERE}/template.html").read()
html = html.replace("__FONTFACES__", "\n".join(faces)).replace("__SECTIONS__", json.dumps(secs, ensure_ascii=False)).replace("__NAMES__", json.dumps(names))
html = html.replace("__COUNT__", str(len(fam.getBestCmap())))
# the version comes from the built fonts, so the download link follows every release (v1.000 -> Elevaze-1.000.zip)
html = html.replace("__VERSION__", f"{fam['head'].fontRevision:.3f}")

# ---- measurement data for the "Ukur" view: outlines of the shipped TTFs + the construction rules ----
import re, sys
sys.path.insert(0, ROOT)
import construct
src = open(f"{ROOT}/build.py").read()
stems = {m[1]: (int(m[2]), int(m[3])) for m in re.finditer(r'\(\d+, "(\w+)",\s+(\d+),\s+(\d+),', src)}
meas = {"cap": construct.CAP_UNITS, "weights": {}, "cmap": {}, "rules": {}}
for i, w in enumerate(W):
    f = TTFont(f"{ROOT}/dist/ttf/{ps}-{w}.ttf")
    cm = f.getBestCmap(); gs = f.getGlyphSet(); glyf = f["glyf"]
    if i == 0:
        meas["cmap"] = {c: cm[c] for c in cps}
        os2 = f["OS/2"]; meas["asc"], meas["desc"], meas["upm"] = os2.sTypoAscender, os2.sTypoDescender, f["head"].unitsPerEm
    gl = {}
    for name in sorted(set(cm[c] for c in cps)):
        g = glyf[name]
        if g.isComposite():
            from fontTools.pens.recordingPen import DecomposingRecordingPen
            from fontTools.pens.ttGlyphPen import TTGlyphPen
            rec = DecomposingRecordingPen(gs); gs[name].draw(rec)
            tp = TTGlyphPen(None); rec.replay(tp); g = tp.glyph()
        conts = []
        if g.numberOfContours > 0:
            coords, ends, flags = g.getCoordinates(glyf)
            st = 0
            for e in ends:
                conts.append([v for j in range(st, e + 1) for v in (coords[j][0], coords[j][1], flags[j] & 1)])
                st = e + 1
        gl[name] = [f["hmtx"][name][0], conts]
    meas["weights"][w] = gl
    v, h = stems[w]
    pr = construct.P(v * construct.T / construct.CAP_UNITS, h * construct.T / construct.CAP_UNITS)
    meas["rules"][w] = {k: (list(map(lambda q: round(q, 1), val)) if isinstance(val, tuple) else round(val, 3 if val < 2 else 1)) for k, val in vars(pr).items()}
meas["consts"] = {k: getattr(construct, k) for k in ("RO", "RB", "RF", "K_OUT", "K_IN", "RI_K", "SMALL", "RI_MIN", "MIDBAR", "BOWLBAR", "VB", "HB")}
constructed = set(construct.G)
def _is_constructed(name):
    if name in constructed: return True
    g = glyf[name]
    if g.isComposite() and all(_is_constructed(c.glyphName) for c in g.components):
        constructed.add(name)
        return True
    return False
for name in set(meas["cmap"].values()):
    _is_constructed(name)
meas["constructed"] = sorted(constructed)
open(f"{HERE}/measure.js", "w").write("window.MEASURE=" + json.dumps(meas, separators=(",", ":")) + ";")
mver = hashlib.sha1(open(f"{HERE}/measure.js", "rb").read()).hexdigest()[:10]
html = html.replace("__MEASURE_VER__", mver)
open(f"{HERE}/index.html", "w").write(html)
print(famname, [(t, len(c)) for t, c in secs])
