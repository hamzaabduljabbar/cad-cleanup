"""Step 1. What's in the drawing?   py scripts/look.py drawing.dwg --out job [--part 3] [--split] [--again]

Without --part: finds the separate drawings in the file and writes parts.png with their numbers.
With --part: groups that drawing's objects, writes groups.csv (for the decisions) and pictures of each group in red over the rest in grey.
"""
import argparse
import csv
import json
import os
import sys
import pickle
from collections import defaultdict

import cad
import geometry


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("drawing")
    ap.add_argument("--out", required=True)
    ap.add_argument("--part", help="3, or 3.1 for a drawing inside drawing 3")
    ap.add_argument("--split", action="store_true", help="show the separate drawings inside --part")
    ap.add_argument("--again", action="store_true", help="start the decisions in this job over")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    work, index = f"{a.out}/working.dxf", f"{a.out}/index.pkl"
    seen, now = f"{a.out}/source.json", {"path": os.path.abspath(a.drawing), "size": os.path.getsize(a.drawing), "changed": os.path.getmtime(a.drawing)}
    if os.path.exists(index) and (not os.path.exists(seen) or json.load(open(seen, encoding="utf-8")) != now):
        raise SystemExit(f"{a.out} was made from another drawing, or this one has changed since. Use a new --out folder.")
    if a.part and not a.split and not a.again and os.path.exists(f"{a.out}/groups.csv"):
        with open(f"{a.out}/groups.csv", encoding="utf-8-sig", newline="") as fh:
            if any(r["action"] for r in csv.DictReader(fh)):
                raise SystemExit(f"{a.out}/groups.csv already holds decisions. Use a new --out folder, or --again to start over.")
    if not os.path.exists(index):  # opening a big drawing is slow, so it's read once
        doc = cad.load(a.drawing)
        for name, n in cad.open_containers(doc):
            print(f"opened block {name}: {n} objects")
        doc.saveas(work)
        m = list(cad.ezdxf.readfile(work).modelspace())
        S = {e.dxf.handle: cad.shapes(e) for e in m}
        with open(index, "wb") as fh:
            pickle.dump((S, [cad.Item(e.dxf.handle, cad.KIND.get(e.dxftype(), ""), cad.group(e), cad.text(e), cad.height(e)) for e in m]), fh)
        with open(seen, "w", encoding="utf-8") as fh:
            json.dump(now, fh)
    with open(index, "rb") as fh:
        S, m = pickle.load(fh)
    B = {h: cad.box(s) for h, s in S.items()}
    keep = set(S)
    other = set()  # objects of the other drawings in the file
    if a.part:
        for n in a.part.split("."):  # 1.2 = drawing 2 inside drawing 1
            of, ps = cad.islands({h: B[h] for h in keep})
            real = {i for i, p in enumerate(ps, 1) if p[1] >= max(12, len(keep) * .004)} - {int(n)}
            other |= {h for h in keep if of.get(h) in real}
            keep = {h for h in keep if of.get(h) == int(n)}
        if not keep:
            raise SystemExit(f"There is no part {a.part}.")
        b = [B[h] for h in keep if B[h]]
        x1, y1, x2, y2 = min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)
        inside = {h for h, q in B.items() if q and h not in keep and x1 <= (q[0] + q[2]) / 2 <= x2 and y1 <= (q[1] + q[3]) / 2 <= y2}
        # whatever sits inside this drawing and belongs to no other one is part of it, unless it's a frame reaching far outside
        keep |= {h for h in inside - other if B[h][2] - B[h][0] <= 1.5 * (x2 - x1) and B[h][3] - B[h][1] <= 1.5 * (y2 - y1)}
        if inside - keep:
            print(f"CHECK: {len(inside - keep)} objects lie inside part {a.part} but belong to another drawing or a frame, so they're left out.")
    if a.split or not a.part:
        of, parts = cad.islands({h: B[h] for h in keep})
        big = [(i, p) for i, p in enumerate(parts, 1) if p[1] >= max(12, len(keep) * .004)]
        area = (min(p[0][0] for _, p in big), min(p[0][1] for _, p in big), max(p[0][2] for _, p in big), max(p[0][3] for _, p in big))
        rect = lambda q: [(q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3]), (q[0], q[1])]  # noqa: E731
        pre = a.part + "." if a.part else ""
        cad.picture(f"{a.out}/parts{'-' + a.part if a.part else ''}.png", [([s for h in of for s in S[h]], "#999", 1), ([rect(p[0]) for _, p in big], "#d00", 2)],
                    area, 1900, [((p[0][0], p[0][3]), pre + str(i), "#d00") for i, p in big])
        for i, p in big:
            t = sorted(((e.height, e.text) for e in m if of.get(e.handle) == i and e.text), reverse=True)
            print(f"part {pre}{i}: {p[1]} objects | {' / '.join(dict.fromkeys(x[1][:50] for x in t[:6]))}")
        loose = len(keep) - sum(p[1] for _, p in big)
        if loose:
            print(f"{loose} objects are in none of these parts (sheet frames, stray lines, small bits). Look for them in the picture.")
        return
    mine = [e for e in m if e.handle in keep]
    b = [B[e.handle] for e in mine]
    area = (min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b))
    lines = {e.handle: S[e.handle] for e in mine if e.kind in ("line", "arc", "circle")}
    looks = geometry.classify(lines, max(area[2] - area[0], area[3] - area[1]))
    G, of_group = defaultdict(list), {}
    for e in mine:
        g = e.group + (f" | {looks[e.handle]}" if e.handle in looks else "")
        G[g].append(e)
        of_group[e.handle] = g
    grey = [s for e in mine for s in S[e.handle]]
    faint = cad.picture(None, [(grey, "#ccc", 1)], area, 1100)
    rows = []
    for n, (g, es) in enumerate(sorted(G.items(), key=lambda kv: -len(kv[1])), 1):
        tx = list(dict.fromkeys(t for t in (e.text for e in es) if t))[:8]
        rows.append([n, g, len(es), " / ".join(tx)[:200], "", "", ""])
        cad.picture(f"{a.out}/g{n:03d}.png", [([s for e in es for s in S[e.handle]], "#d00", 2)], area, 1100, base=faint)
    with open(f"{a.out}/groups.csv", "w", encoding="utf-8-sig", newline="") as fh:
        csv.writer(fh).writerows([["n", "group", "count", "texts", "what", "action", "why"]] + rows)
    json.dump({"drawing": os.path.basename(a.drawing), "part": a.part, "handles": of_group}, open(f"{a.out}/job.json", "w"))
    cad.picture(f"{a.out}/before.png", [(grey, "#222", 1)], area)
    print(len(mine), "objects,", len(rows), "groups")
    for r in rows[:70]:
        print(r[0], "|", r[1], "|", r[2], "|", r[3][:90])


if __name__ == "__main__":
    main()
