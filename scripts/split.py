"""A group that holds two different things: decide it piece by piece.   py scripts/split.py job 11 [2]

A piece is a run of objects whose ends touch. Replaces group 11 in groups.csv with one row per piece (11.1, 11.2, ...) and writes
g011-pieces.png with the numbers on it.
With a last number, only pieces longer than that % of the plan get their own row; the small rest stays together as the last row.
Decisions already made for other groups stay.
"""
import csv
import json
import pickle
import sys

import cad
import geometry

job, n = sys.argv[1], sys.argv[2]
over = float(sys.argv[3]) / 100 if len(sys.argv) > 3 else 0
with open(f"{job}/groups.csv", encoding="utf-8-sig", newline="") as fh:
    rows = list(csv.DictReader(fh))
at = next((i for i, r in enumerate(rows) if r["n"] == n), None)
if at is None:
    raise SystemExit(f"There is no group {n}.")
j = json.load(open(f"{job}/job.json"))
S, items = pickle.load(open(f"{job}/index.pkl", "rb"))
text = {e.handle: e.text for e in items}
g = rows[at]["group"]
hs = [h for h, x in j["handles"].items() if x == g]
box = [cad.box(S[h]) for h in j["handles"] if S[h]]
area = (min(x[0] for x in box), min(x[1] for x in box), max(x[2] for x in box), max(x[3] for x in box))
root = geometry.connect({h: S[h] for h in hs}, max(area[2] - area[0], area[3] - area[1]) * 8e-4)
pieces = {}
for h in hs:
    pieces.setdefault(root(h), []).append(h)
pieces = sorted(pieces.values(), key=len, reverse=True)
if over:  # the big pieces one by one, the rest together
    def size(p):
        b = cad.box([s for h in p for s in S[h]])
        return max(b[2] - b[0], b[3] - b[1]) if b else 0
    limit = over * max(area[2] - area[0], area[3] - area[1])
    big = [p for p in pieces if size(p) >= limit]
    rest = [h for p in pieces if size(p) < limit for h in p]
    pieces = big + ([rest] if rest else [])
    print(f"{len(big)} pieces over the limit, then {len(rest)} smaller objects as the last row")
if len(pieces) > 200:
    raise SystemExit(f"Group {n} has {len(pieces)} pieces. That's too many to decide one by one.")
new = []
for k, p in enumerate(pieces, 1):
    for h in p:
        j["handles"][h] = f"{g} | piece {n}.{k}"
    new.append({**rows[at], "n": f"{n}.{k}", "group": f"{g} | piece {n}.{k}", "count": len(p), "texts": " / ".join(text[h] for h in p if text[h])[:200], "what": "", "action": "", "why": ""})
rows[at:at + 1] = new
lab = []
for k, p in enumerate(pieces, 1):
    s = max((s for h in p for s in S[h]), key=len, default=None)
    if s:
        f = .25 + .5 * (k % 3) / 2  # spread the numbers along the lines so close neighbours stay readable
        lab.append(((s[0][0] + (s[-1][0] - s[0][0]) * f, s[0][1] + (s[-1][1] - s[0][1]) * f), str(k), "#00c"))
cad.picture(f"{job}/g{int(n):03d}-pieces.png", [([s for h in j["handles"] for s in S[h]], "#ddd", 1), ([s for h in hs for s in S[h]], "#d00", 2)], area, 1900, lab)
with open(f"{job}/groups.csv", "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, rows[0].keys())
    w.writeheader()
    w.writerows(rows)
json.dump(j, open(f"{job}/job.json", "w"))
print(f"group {n} is now {len(pieces)} rows")
