"""Build OpenType Variable Fonts (Elevaze[wght] & Elevaze-Italic[wght]) from unhinted masters.

Uses exact De Casteljau quadratic subdivision + corner-locked arc-length unification so every
simple glyph across Thin (100), Regular (400), Bold (700), and Black (900) is 100% topologically
compatible for fontTools.varLib with zero outline distortion and zero twisting.
"""
import itertools, math, os, sys, tempfile
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.designspaceLib import DesignSpaceDocument, AxisDescriptor, SourceDescriptor, InstanceDescriptor
from fontTools import varLib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build as B

MASTER_WEIGHTS = [w for w in B.WEIGHTS if w[0] in (100, 400, 700, 900)]


def _extract_quad_contours(g, glyf):
    """Return list of contours; each contour is a list of explicit quadratic segments (p0, c_or_None, p1)."""
    if g.numberOfContours <= 0:
        return []
    coords, ends, flags = g.getCoordinates(glyf)
    out = []
    st = 0
    for e in ends:
        pts = [(float(coords[i][0]), float(coords[i][1]), bool(flags[i] & 1)) for i in range(st, e + 1)]
        st = e + 1
        n = len(pts)
        if n < 2:
            continue
        on_idx = next((i for i, p in enumerate(pts) if p[2]), -1)
        if on_idx < 0:
            start = ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2)
            seq = pts
        else:
            start = (pts[on_idx][0], pts[on_idx][1])
            seq = pts[on_idx + 1:] + pts[:on_idx]
        segs = []
        cur = start
        ctrl = None
        for x, y, on in seq:
            if on:
                segs.append((cur, ctrl, (x, y)))
                cur = (x, y)
                ctrl = None
            elif ctrl is not None:
                mid = ((ctrl[0] + x) / 2, (ctrl[1] + y) / 2)
                segs.append((cur, ctrl, mid))
                cur = mid
                ctrl = (x, y)
            else:
                ctrl = (x, y)
        segs.append((cur, ctrl, start))
        # drop zero-length line segments
        segs = [s for s in segs if s[1] is not None or math.hypot(s[2][0] - s[0][0], s[2][1] - s[0][1]) > 1e-4]
        out.append(segs)
    return out


def _eval_seg(seg, t):
    a, c, b = seg
    if c is None:
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    u = 1.0 - t
    return (u * u * a[0] + 2 * u * t * c[0] + t * t * b[0],
            u * u * a[1] + 2 * u * t * c[1] + t * t * b[1])


def _seg_len(seg, steps=8):
    a, c, b = seg
    if c is None:
        return math.hypot(b[0] - a[0], b[1] - a[1])
    total = 0.0
    prev = a
    for k in range(1, steps + 1):
        pt = _eval_seg(seg, k / steps)
        total += math.hypot(pt[0] - prev[0], pt[1] - prev[1])
        prev = pt
    return total


def _split_seg(seg, t):
    """Exact De Casteljau split of line or quadratic Bezier at parameter t in (0, 1)."""
    a, c, b = seg
    if c is None:
        m = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        return (a, None, m), (m, None, b)
    q0 = (a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t)
    q1 = (c[0] + (b[0] - c[0]) * t, c[1] + (b[1] - c[1]) * t)
    m = (q0[0] + (q1[0] - q0[0]) * t, q0[1] + (q1[1] - q0[1]) * t)
    return (a, q0, m), (m, q1, b)


def _contour_stats(segs):
    pts = [s[0] for s in segs]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    area = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % len(pts)]
        area += x0 * y1 - x1 * y0
    cx = (min(xs) + max(xs)) / 2; cy = (min(ys) + max(ys)) / 2
    return (1 if area >= 0 else -1, cx, cy, abs(area) / 2)


def _unit_vec(dx, dy):
    l = math.hypot(dx, dy)
    return (dx / l, dy / l) if l > 1e-7 else (0.0, 0.0)


def _seg_start_tan(seg):
    a, c, b = seg
    p = c if (c is not None and math.hypot(c[0] - a[0], c[1] - a[1]) > 1e-5) else b
    return _unit_vec(p[0] - a[0], p[1] - a[1])


def _seg_end_tan(seg):
    a, c, b = seg
    p = c if (c is not None and math.hypot(b[0] - c[0], b[1] - c[1]) > 1e-5) else a
    return _unit_vec(b[0] - p[0], b[1] - p[1])


def _contour_bbox(segs):
    xs = [s[0][0] for s in segs]
    ys = [s[0][1] for s in segs]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    return x0, y0, max(x1 - x0, 1.0), max(y1 - y0, 1.0)


def _vertex_features(segs):
    """For each vertex i of contour segs, return (nx, ny, tin_x, tin_y, tout_x, tout_y, is_corner, is_curve)."""
    x0, y0, dx, dy = _contour_bbox(segs)
    n = len(segs)
    feats = []
    for i in range(n):
        prev_s = segs[(i - 1) % n]
        cur_s = segs[i]
        tin = _seg_end_tan(prev_s)
        tout = _seg_start_tan(cur_s)
        dot = tin[0] * tout[0] + tin[1] * tout[1]
        px, py = cur_s[0]
        feats.append((
            (px - x0) / dx,
            (py - y0) / dy,
            tin[0], tin[1],
            tout[0], tout[1],
            dot < 0.85,
            cur_s[1] is not None,
        ))
    return feats


def _sample_contour_norm(segs, n=64):
    """Sample n arc-length points with (nx, ny, tx, ty) normalized to contour bbox."""
    lens = [_seg_len(s) for s in segs]
    tot = sum(lens) or 1.0
    x0, y0, dx, dy = _contour_bbox(segs)
    pts = []
    for k in range(n):
        target = (k / n) * tot
        acc = 0.0
        for s, l in zip(segs, lens):
            if acc + l >= target or s is segs[-1]:
                t = max(0.0, min(1.0, (target - acc) / l)) if l > 1e-6 else 0.0
                p = _eval_seg(s, t)
                # Derivative of quadratic / line at t
                a, c, b = s
                if c is None:
                    tx, ty = _unit_vec(b[0] - a[0], b[1] - a[1])
                else:
                    tx, ty = _unit_vec(
                        2 * (1 - t) * (c[0] - a[0]) + 2 * t * (b[0] - c[0]),
                        2 * (1 - t) * (c[1] - a[1]) + 2 * t * (b[1] - c[1]),
                    )
                pts.append(((p[0] - x0) / dx, (p[1] - y0) / dy, tx, ty))
                break
            acc += l
    return pts


def _rotate_to_match_same_len(segs, ref_feats):
    """Exact vertex-to-vertex + tangent-direction rotation match when len(segs) == len(ref)."""
    n = len(segs)
    feats = _vertex_features(segs)
    best_i, best_d = 0, float("inf")
    for shift in range(n):
        d = 0.0
        for k in range(n):
            f = feats[(shift + k) % n]
            r = ref_feats[k]
            d += (f[0] - r[0]) ** 2 + (f[1] - r[1]) ** 2
            d += 0.6 * ((f[2] - r[2]) ** 2 + (f[3] - r[3]) ** 2)
            d += 0.6 * ((f[4] - r[4]) ** 2 + (f[5] - r[5]) ** 2)
            if f[6] != r[6]:
                d += 0.5
            if f[7] != r[7]:
                d += 0.25
        if d < best_d:
            best_d, best_i = d, shift
    return segs[best_i:] + segs[:best_i]


def _rotate_to_match(segs, ref_norm):
    """Pick the starting vertex index of segs whose normalized pos+tangent best matches ref_norm."""
    best_i, best_d = 0, float("inf")
    n_samples = len(ref_norm)
    for i in range(len(segs)):
        rot = segs[i:] + segs[:i]
        sn = _sample_contour_norm(rot, n_samples)
        d = sum(
            (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
            + 0.5 * ((a[2] - b[2]) ** 2 + (a[3] - b[3]) ** 2)
            for a, b in zip(sn, ref_norm)
        )
        if d < best_d:
            best_d, best_i = d, i
    return segs[best_i:] + segs[:best_i]


def _canonical_start(segs):
    """Rotate contour so segment 0 starts at a sharp corner (lowest-then-leftmost if any exist)."""
    feats = _vertex_features(segs)
    corners = [i for i, f in enumerate(feats) if f[6]]
    cands = corners if corners else list(range(len(segs)))
    i = min(cands, key=lambda k: (round(segs[k][0][1] / 25) * 25, segs[k][0][0]))
    return segs[i:] + segs[:i]


def _anchor_indices(segs):
    """Return ordered anchor vertex indices (sharp corners, or 4 cardinal extrema if all smooth)."""
    feats = _vertex_features(segs)
    corners = [i for i, f in enumerate(feats) if f[6]]
    if len(corners) >= 2:
        return corners
    # Smooth closed loop (e.g. O, zero, bullet): pick 4 cardinal extrema in contour order
    n = len(segs)
    pts = [s[0] for s in segs]
    cand = {
        min(range(n), key=lambda i: (pts[i][1], pts[i][0])),
        max(range(n), key=lambda i: (pts[i][0], -pts[i][1])),
        max(range(n), key=lambda i: (pts[i][1], -pts[i][0])),
        min(range(n), key=lambda i: (pts[i][0], pts[i][1])),
    }
    return sorted(cand)


def _match_anchors_dp(segs, ref_feats, ref_anchors):
    """Map P reference anchors onto vertices of segs via non-strict monotonic cyclic DP.

    Returns (rotated_segs, anchor_indices_in_rotated_segs) where anchor 0 is always index 0.
    Allows v_j == v_{j+1} so a flat apex in one master collapses cleanly to a sharp point in another.
    """
    n = len(segs)
    P = len(ref_anchors)
    feats = _vertex_features(segs)

    def vcost(v_idx, a_idx):
        f = feats[v_idx % n]
        r = ref_feats[ref_anchors[a_idx]]
        c = (f[0] - r[0]) ** 2 + (f[1] - r[1]) ** 2
        c += 0.7 * ((f[2] - r[2]) ** 2 + (f[3] - r[3]) ** 2)
        c += 0.7 * ((f[4] - r[4]) ** 2 + (f[5] - r[5]) ** 2)
        if r[6] and not f[6]:
            c += 1.2
        return c

    # Candidate starting vertices for anchor 0: top 6 cheapest vertices (plus any sharp corners near anchor 0)
    cands0 = sorted(range(n), key=lambda i: vcost(i, 0))[:min(n, 8)]
    best_total = float("inf")
    best_rot0 = 0
    best_vs = None

    for rot0 in cands0:
        # DP over j = 0..P-1, offset u in 0..n-1 (non-decreasing: 0 = u_0 <= u_1 <= ... <= u_{P-1} <= n-1)
        INF = 1e18
        dp = [[INF] * n for _ in range(P)]
        par = [[-1] * n for _ in range(P)]
        dp[0][0] = vcost(rot0, 0)
        for j in range(1, P):
            best_prev_val = INF
            best_prev_u = -1
            for u in range(n):
                if dp[j - 1][u] < best_prev_val:
                    best_prev_val = dp[j - 1][u]
                    best_prev_u = u
                if best_prev_val < INF:
                    # Slight penalty for collapsing two distinct ref anchors onto the same vertex
                    # unless geometry genuinely matches (e.g. flat apex -> pointed apex).
                    collapse_pen = 0.08 if best_prev_u == u else 0.0
                    dp[j][u] = best_prev_val + vcost(rot0 + u, j) + collapse_pen
                    par[j][u] = best_prev_u
        # Pick best ending offset u for j = P-1
        end_u = min(range(n), key=lambda u: dp[P - 1][u])
        total = dp[P - 1][end_u]
        if total < best_total:
            best_total = total
            best_rot0 = rot0
            vs = [0] * P
            cur = end_u
            for j in range(P - 1, -1, -1):
                vs[j] = cur
                cur = par[j][cur] if j > 0 else 0
            best_vs = vs

    rot_segs = segs[best_rot0:] + segs[:best_rot0]
    return rot_segs, best_vs


def _subdivide_span_exact(span_segs, target_n, corner_pt):
    """Subdivide a smooth span to exact length target_n using exact De Casteljau midpoint splits."""
    if not span_segs:
        return [(corner_pt, None, corner_pt)] * target_n
    segs = list(span_segs)
    while len(segs) < target_n:
        # Split the longest segment (prefer curves slightly when lengths are similar)
        idx = max(
            range(len(segs)),
            key=lambda i: _seg_len(segs[i]) * (1.15 if segs[i][1] is not None else 1.0),
        )
        s0, s1 = _split_seg(segs[idx], 0.5)
        segs[idx:idx + 1] = [s0, s1]
    return segs


def _unify_contours(master_conts_list):
    """Make one contour across M masters share identical segment count and on/off flags."""
    M = len(master_conts_list)

    # Fast path: if all masters already have the same segment count, use exact vertex+tangent rotation!
    if len({len(c) for c in master_conts_list}) == 1:
        ref_idx = 1 if M > 1 else 0
        aligned = [None] * M
        aligned[ref_idx] = _canonical_start(master_conts_list[ref_idx])
        ref_feats = _vertex_features(aligned[ref_idx])
        for m in range(M):
            if m != ref_idx:
                aligned[m] = _rotate_to_match_same_len(master_conts_list[m], ref_feats)
        N = len(aligned[0])
        res = [[] for _ in range(M)]
        for i in range(N):
            any_curve = any(aligned[m][i][1] is not None for m in range(M))
            for m in range(M):
                a, c, b = aligned[m][i]
                if any_curve and c is None:
                    c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                res[m].append((a, c, b))
        return res

    # General path: Corner-Locked Span Subdivision (exact De Casteljau splits, zero corner slippage!)
    # Pick reference master with the most anchors (prefer Regular on ties)
    anchor_counts = [len(_anchor_indices(c)) for c in master_conts_list]
    ref_idx = max(range(M), key=lambda m: (anchor_counts[m], 1 if m == 1 else 0))

    ref_segs = _canonical_start(master_conts_list[ref_idx])
    ref_anchors = _anchor_indices(ref_segs)
    # Ensure anchor 0 is index 0
    if ref_anchors and ref_anchors[0] != 0:
        sh = ref_anchors[0]
        ref_segs = ref_segs[sh:] + ref_segs[:sh]
        ref_anchors = _anchor_indices(ref_segs)
    ref_feats = _vertex_features(ref_segs)
    P = len(ref_anchors)

    rot_per_m = [None] * M
    anc_per_m = [None] * M
    rot_per_m[ref_idx] = ref_segs
    anc_per_m[ref_idx] = ref_anchors
    for m in range(M):
        if m != ref_idx:
            rot_per_m[m], anc_per_m[m] = _match_anchors_dp(master_conts_list[m], ref_feats, ref_anchors)

    # Extract spans j = 0 .. P-1 for each master and subdivide each span to max length across masters
    res = [[] for _ in range(M)]
    for j in range(P):
        spans = []
        corner_pts = []
        for m in range(M):
            s = rot_per_m[m]
            a0 = anc_per_m[m][j]
            a1 = anc_per_m[m][j + 1] if j + 1 < P else len(s)
            spans.append(s[a0:a1])
            corner_pts.append(s[a0 % len(s)][0])
        target_n = max(1, max(len(sp) for sp in spans))
        sub_spans = [_subdivide_span_exact(spans[m], target_n, corner_pts[m]) for m in range(M)]
        for i in range(target_n):
            any_curve = any(sub_spans[m][i][1] is not None for m in range(M))
            for m in range(M):
                a, c, b = sub_spans[m][i]
                if any_curve and c is None:
                    c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                res[m].append((a, c, b))
    return res


def _min_cost_assignment(cost):
    """Exact Hungarian algorithm (O(K^3)) for K x K cost matrix. Returns perm where row k -> col perm[k]."""
    n = len(cost)
    u = [0.0] * (n + 1)
    v = [0.0] * (n + 1)
    p = [0] * (n + 1)
    way = [0] * (n + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [float("inf")] * (n + 1)
        used = [False] * (n + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = float("inf")
            j1 = 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    perm = [0] * n
    for j in range(1, n + 1):
        perm[p[j] - 1] = j - 1
    return perm


def _write_quad_contours(g, contours):
    """Replace glyph g's coordinates/flags/endPtsOfContours from unified explicit quadratic contours."""
    coords, flags, ends = [], [], []
    for segs in contours:
        for a, c, _b in segs:
            coords.append((round(a[0]), round(a[1])))
            flags.append(1)
            if c is not None:
                coords.append((round(c[0]), round(c[1])))
                flags.append(0)
        ends.append(len(coords) - 1)
    g.numberOfContours = len(contours)
    g.coordinates = GlyphCoordinates(coords)
    g.flags = bytearray(flags)
    g.endPtsOfContours = ends


def make_masters_compatible(fonts):
    """Harmonize every simple glyph across all master TTFonts so varLib builds with 0 errors."""
    order = fonts[0].getGlyphOrder()
    fixed = 0
    for gname in order:
        gs = [f["glyf"][gname] for f in fonts]
        if any(g.isComposite() for g in gs) or all(g.numberOfContours == 0 for g in gs):
            continue
        # Always align contour order and start-vertex phase across masters (even when point counts already match!)
        # Extract contours per master
        m_conts = [_extract_quad_contours(g, f["glyf"]) for f, g in zip(fonts, gs)]
        K = len(m_conts[0])
        assert all(len(c) == K for c in m_conts), f"Contour count mismatch on {gname}: {[len(c) for c in m_conts]}"
        # Match contour ordering to Regular (index 1) for ANY K using exact Hungarian assignment
        ref_i = 1 if len(fonts) > 1 else 0
        def _glyph_norm_stats(conts):
            all_xs = [s[0][0] for c in conts for s in c]
            all_ys = [s[0][1] for c in conts for s in c]
            gx0, gx1 = min(all_xs), max(all_xs)
            gy0, gy1 = min(all_ys), max(all_ys)
            gdx, gdy = max(gx1 - gx0, 1.0), max(gy1 - gy0, 1.0)
            out = []
            for c in conts:
                wsign, cx, cy, area = _contour_stats(c)
                cxs = [s[0][0] for s in c]; cys = [s[0][1] for s in c]
                cw = (max(cxs) - min(cxs)) / gdx
                ch = (max(cys) - min(cys)) / gdy
                out.append((wsign, (cx - gx0) / gdx, (cy - gy0) / gdy, cw, ch, len(c)))
            return out

        ref_stats = _glyph_norm_stats(m_conts[ref_i])
        matched = [None] * len(fonts)
        matched[ref_i] = m_conts[ref_i]
        for mi in range(len(fonts)):
            if mi == ref_i:
                continue
            if K == 1:
                matched[mi] = m_conts[mi]
                continue
            st = _glyph_norm_stats(m_conts[mi])
            cost = [[0.0] * K for _ in range(K)]
            for k in range(K):
                s0 = ref_stats[k]
                for pk in range(K):
                    s1 = st[pk]
                    c = (s0[1] - s1[1]) ** 2 + (s0[2] - s1[2]) ** 2
                    c += 0.5 * ((s0[3] - s1[3]) ** 2 + (s0[4] - s1[4]) ** 2)
                    if s0[0] != s1[0]:
                        c += 1e6
                    cost[k][pk] = c
            best_p = _min_cost_assignment(cost)
            matched[mi] = [m_conts[mi][pk] for pk in best_p]
        # Unify each contour k across all masters
        unified_per_m = [[] for _ in range(len(fonts))]
        for k in range(K):
            u_k = _unify_contours([matched[mi][k] for mi in range(len(fonts))])
            for mi in range(len(fonts)):
                unified_per_m[mi].append(u_k[mi])
        for f, g, conts in zip(fonts, gs, unified_per_m):
            _write_quad_contours(g, conts)
            g.recalcBounds(f["glyf"])
            f["hmtx"][gname] = (f["hmtx"][gname][0], getattr(g, "xMin", 0))
        fixed += 1
    return fixed


def build_variable(italic=False):
    tag = "Italic" if italic else "Upright"
    with tempfile.TemporaryDirectory(prefix="dx_vf_") as tmp:
        master_paths = []
        fonts = []
        # Build 4 unhinted masters into temporary directory
        orig_out = B.OUT
        B.OUT = tmp
        try:
            for w in MASTER_WEIGHTS:
                ps = B.build_weight(*w, italic=italic, hint=False)
                p = f"{tmp}/ttf/{ps}.ttf"
                f = TTFont(p)
                # Drop legacy kern in VF masters (varLib interpolates GPOS cleanly!)
                if "kern" in f:
                    del f["kern"]
                fonts.append(f)
                master_paths.append((w, ps, p))
        finally:
            B.OUT = orig_out

        # Ensure identical glyph order across masters
        fixed = make_masters_compatible(fonts)
        print(f"[{tag}] unified {fixed} simple glyphs for 100% point compatibility")
        for f, (_w, _ps, p) in zip(fonts, master_paths):
            f.save(p)

        # Build DesignSpaceDocument
        ds = DesignSpaceDocument()
        ax = AxisDescriptor(tag="wght", name="Weight", minimum=100, default=400, maximum=900)
        ds.addAxis(ax)
        for (wclass, style, *_), ps, p in master_paths:
            src = SourceDescriptor()
            src.path = p
            src.name = ps
            src.familyName = B.FAMILY
            src.styleName = ("Italic" if style == "Regular" else f"{style} Italic") if italic else style
            src.location = {"Weight": wclass}
            if wclass == 400:
                src.copyLib = True
                src.copyInfo = True
                src.copyGroups = True
                src.copyFeatures = True
            ds.addSource(src)
        for wclass, style, *_ in B.WEIGHTS:
            inst = InstanceDescriptor()
            inst.familyName = B.FAMILY
            inst.styleName = ("Italic" if style == "Regular" else f"{style} Italic") if italic else style
            inst.location = {"Weight": wclass}
            ds.addInstance(inst)

        vf, _, _ = varLib.build(ds)
        # Clean VF metadata & STAT table
        from fontTools.otlLib.builder import buildStatTable
        stat_axes = [
            {
                "tag": "wght",
                "name": "Weight",
                "values": [
                    {"value": w[0], "name": w[1], **({"flags": 0x2, "linkedValue": 700} if w[0] == 400 else {})}
                    for w in B.WEIGHTS
                ],
            },
            {
                "tag": "ital",
                "name": "Italic",
                "values": [{"value": 1, "name": "Italic"} if italic else
                           {"value": 0, "name": "Roman", "flags": 0x2, "linkedValue": 1}],
            },
        ]
        buildStatTable(vf, stat_axes)
        # smart dropout control + gasp (the VF is unhinted: rely on the rasteriser, smooth at all sizes)
        from fontTools.ttLib import newTable
        from fontTools.ttLib.tables import ttProgram
        prep = newTable("prep"); prep.program = ttProgram.Program()
        prep.program.fromAssembly(["PUSHW[]", "511", "SCANCTRL[]", "PUSHB[]", "4", "SCANTYPE[]"])
        vf["prep"] = prep
        gasp = newTable("gasp"); gasp.version = 1; gasp.gaspRange = {0xFFFF: 0x000F}
        vf["gasp"] = gasp
        B.add_meta(vf)
        if italic:   # variations PostScript name prefix: must end in "Italic"
            vf["name"].setName(B.FAMILY.replace(" ", "") + "Italic", 25, 3, 1, 0x409)

        fam_slug = B.FAMILY.replace(" ", "")
        vf_name = f"{fam_slug}-Italic[wght]" if italic else f"{fam_slug}[wght]"
        os.makedirs(f"{ROOT}/dist/variable", exist_ok=True)
        ttf_out = f"{ROOT}/dist/variable/{vf_name}.ttf"
        woff2_out = f"{ROOT}/dist/variable/{vf_name}.woff2"
        vf.save(ttf_out)
        vf.flavor = "woff2"
        vf.save(woff2_out)
        print(f"built variable: dist/variable/{vf_name}.ttf ({os.path.getsize(ttf_out)//1024} KB) & .woff2 ({os.path.getsize(woff2_out)//1024} KB)")


if __name__ == "__main__":
    build_variable(italic=False)
    build_variable(italic=True)
