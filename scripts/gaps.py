"""Lines about to be removed that sit in an opening of a kept wall. That's how windows, doors and thresholds are drawn, so these are asked
about, whatever they were taken for. A line is in an opening when no wall runs beside it, both its ends meet a wall, and either
  - at least one of those walls carries on in the line's own direction, or
  - it is one of 3 to 8 parallel lines within a wall's thickness (glass drawn between two side walls)."""
import math

import geometry

NEVER = ("dimension", "text", "leader")


def _seg(shps):
    g = geometry.straight(shps)
    if g:
        return g
    if len(shps) == 1 and len(shps[0]) in (4, 5):  # a thin box drawn as one outline: use its long middle line
        p = shps[0][:4]
        a, b = math.dist(p[0], p[1]), math.dist(p[1], p[2])
        if a and b and max(a, b) > 3 * min(a, b):
            i = 0 if b < a else 1
            m = lambda u, v: ((u[0] + v[0]) / 2, (u[1] + v[1]) / 2)  # noqa: E731
            q, r = m(p[i], p[(i + 3) % 4]), m(p[i + 1], p[(i + 2) % 4])
            return q[0], q[1], r[0], r[1]
    return None


def find(S, action, kind, walls, size, pattern=()):
    """S = shapes, action[h], kind[h] = the object's drawing type, walls = kept wall objects. -> set of objects to ask about
    pattern = objects drawn as an even pattern (mesh, tiles): they count only if the wall carries on at both ends."""
    thick = size * .015
    W = []
    for h in walls:
        shp = S[h]
        for s in shp:
            for p, q in zip(s, s[1:]):
                n = math.dist(p, q)
                if n > size * .002:
                    W.append((p[0], p[1], q[0], q[1], math.atan2(q[1] - p[1], q[0] - p[0]) % math.pi, n))
    def meets(x, y):
        for x1, y1, x2, y2, _, n in W:
            t = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / n / n))
            if math.hypot(x1 + t * (x2 - x1) - x, y1 + t * (y2 - y1) - y) <= thick / 2:
                return True
        return False

    out, held = set(), []
    for h, a in action.items():
        if a != "remove" or kind[h] in NEVER:
            continue
        g = _seg(S[h])
        if not g:
            continue
        n = math.dist(g[:2], g[2:])
        if not size * .008 < n < size * .3:
            continue
        ux, uy = (g[2] - g[0]) / n, (g[3] - g[1]) / n
        t = math.atan2(uy, ux) % math.pi
        near = [False, False]
        for x1, y1, x2, y2, b, _ in W:
            d = abs(t - b)
            if min(d, math.pi - d) > .035:
                continue
            v = [((x - g[0]) * ux + (y - g[1]) * uy, (y - g[1]) * ux - (x - g[0]) * uy) for x, y in ((x1, y1), (x2, y2))]
            if max(abs(v[0][1]), abs(v[1][1])) > thick:
                continue
            lo, hi = sorted((v[0][0], v[1][0]))
            if hi > thick and lo < n - thick:  # the wall runs alongside, so there's no opening here
                break
            near[0] |= abs(hi) <= thick and lo < -thick / 2
            near[1] |= abs(lo - n) <= thick and hi > n + thick / 2
        else:
            if (near[0] or meets(g[0], g[1])) and (near[1] or meets(g[2], g[3])):
                if all(near) or any(near) and h not in pattern:
                    out.add(h)
                elif h not in pattern:
                    held.append((h, t, n, (g[0] + g[2]) / 2, (g[1] + g[3]) / 2))
    for h, t, n, x, y in held:
        beside = 0
        for k, t2, n2, x2, y2 in held:
            d = abs(t - t2)
            if k != h and min(d, math.pi - d) < .035 and abs(n - n2) < n * .15 and math.hypot(x - x2, y - y2) < thick:
                beside += 1
        if 2 <= beside <= 7:
            out.add(h)
    return out


def of_job(S, items, handles, rows):
    """The same, from a job's files."""
    import cad
    b = [x for x in (cad.box(S[h]) for h in handles) if x]
    size = max(max(x[2] for x in b) - min(x[0] for x in b), max(x[3] for x in b) - min(x[1] for x in b))
    kind = {e.handle: e.kind for e in items}
    action = {h: rows[g]["action"] for h, g in handles.items()}
    walls = [h for h, g in handles.items() if rows[g]["action"] == "keep" and "wall" in rows[g]["what"].lower()]
    return find(S, action, kind, walls, size, {h for h, g in handles.items() if "| pattern" in g})
