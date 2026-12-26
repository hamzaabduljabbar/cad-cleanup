"""What a line looks like, whatever layer it is on. Used to split a layer that holds different things.

pattern      one of 5 or more parallel lines at equal spacing: mesh, tiles, hatching, stair treads
small shape  part of a little connected drawing: furniture, fixtures, symbols
long line    crosses a large part of the plan: grid lines, section lines, frames
double line  has a parallel partner close by: walls, beams
single line  none of these
"""
import math
from bisect import bisect_right
from collections import defaultdict


def straight(shps):
    """(x1, y1, x2, y2) if the object is one straight piece."""
    if len(shps) != 1 or len(shps[0]) < 2:
        return None
    s = shps[0]
    (x1, y1), (x2, y2) = s[0], s[-1]
    n = math.hypot(x2 - x1, y2 - y1)
    if n == 0 or any(abs((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) / n > n * .002 for x, y in s[1:-1]):
        return None
    return x1, y1, x2, y2


def connect(S, near):
    """Joins objects whose ends meet. -> root(handle), the same for every object of one piece."""
    up = {h: h for h in S}

    def root(h):
        while up[h] != h:
            up[h] = up[up[h]]
            h = up[h]
        return h
    ends = defaultdict(list)
    for h, shp in S.items():
        for s in shp:
            for x, y in ((s[0], s[-1]) if len(s) > 1 else ()):
                ends[(round(x / near), round(y / near))].append(h)
    for hs in ends.values():
        for h in hs[1:]:
            up[root(h)] = root(hs[0])
    return root


def classify(S, size):
    """S = {handle: shapes}. size = the plan's longer side. -> {handle: description}"""
    tol = size * 2e-4
    segs, out = {}, {}
    fam = defaultdict(list)
    for h, shp in S.items():
        g = straight(shp)
        if g:
            x1, y1, x2, y2 = g
            a = math.degrees(math.atan2(y2 - y1, x2 - x1)) % 180
            segs[h] = (a, math.hypot(x2 - x1, y2 - y1), g)
    for h, (a, n, g) in segs.items():
        k = round(a * 2) % 360
        t = math.radians(k / 2)  # everything in a family is measured along the same direction
        ux, uy = math.cos(t), math.sin(t)
        r = ((g[1] + g[3]) * ux - (g[0] + g[2]) * uy) / 2
        p, q = sorted((g[0] * ux + g[1] * uy, g[2] * ux + g[3] * uy))
        fam[k].append((r, p, q, h, n))
    pattern, double = set(), set()
    for rows in fam.values():
        rows.sort()
        near = {}  # line -> (nearest line of similar length running alongside it on the higher side, distance)
        R = [r[0] for r in rows]
        for i, (r, p, q, h, n) in enumerate(rows):
            seen = 0
            for x in rows[bisect_right(R, r + tol):]:
                gap = x[0] - r
                if gap > size / 25 or seen > 200:
                    break
                seen += 1
                along = min(q, x[2]) - max(p, x[1])
                if along <= .5 * min(n, x[4]):
                    continue
                if gap < size / 45 and along > 2.5 * gap:
                    double |= {h, x[3]}
                if h not in near and along > .6 * max(n, x[4]):
                    near[h] = (x[3], gap)
                if h in near and gap >= size / 45:
                    break
        for h in near:
            chain, (nxt, gap) = [h], near[h]
            while abs(near.get(nxt, (0, 0))[1] - gap) < max(gap * .08, tol):
                chain.append(nxt)
                nxt = near[nxt][0]
            chain.append(nxt)
            if len(chain) >= 5:
                pattern |= set(chain)
    root = connect({h: s for h, s in S.items() if h not in pattern}, 4 * tol)
    ext = {}
    for h, shp in S.items():
        xs, ys = [p[0] for s in shp for p in s], [p[1] for s in shp for p in s]
        if xs:
            r, b = root(h) if h not in pattern else h, (min(xs), min(ys), max(xs), max(ys))
            o = ext.get(r, b)
            ext[r] = (min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3]))
    for h in S:
        e = ext.get(root(h) if h not in pattern else h)
        side = max(e[2] - e[0], e[3] - e[1]) if e else 0
        if h in pattern:
            out[h] = "pattern"
        elif h in segs and segs[h][1] > size * .3:
            out[h] = "long line"
        elif h in double and segs[h][1] > size * .02:
            out[h] = "double line"
        elif side < size * .05:
            out[h] = "small shape"
        elif h in double:
            out[h] = "double line"
        else:
            out[h] = "single line"
    return out
