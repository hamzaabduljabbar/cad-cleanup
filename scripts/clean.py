"""Step 3. Apply the decisions.   py scripts/clean.py job [--delete] [--dwg]

Reads job/groups.csv (what / action / why filled in) and writes job/clean.dxf: kept objects on plain BASE-... layers, objects nobody is sure
about on the magenta BASE-CHECK layer, removed objects on REMOVED-... layers that are frozen and don't plot, so a wrong removal is undone by
thawing its layer. (Off isn't enough: parts of a block or dimension that sit on other layers would still show.) With --delete they are left out of the file instead. Also before/after pictures, removed.png and report.csv. Every object is counted.
--dwg also writes clean.dwg.
"""
import csv
import json
import pickle
import re
import sys
from collections import Counter

import cad
import gaps
import ezdxf

COLOUR = {"GRID": 1, "WALL": 7, "FOUNDATION": 3, "SLAB": 4, "COLUMN": 2, "PILE": 30, "TEXT": 8, "DIMENSION": 8}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    job, delete = sys.argv[1], "--delete" in sys.argv
    with open(f"{job}/groups.csv", encoding="utf-8-sig", newline="") as fh:
        rows = {r["group"]: r for r in csv.DictReader(fh)}
    bad = [f"{r['n']} {g}: action '{r['action']}'" for g, r in rows.items() if r["action"] not in ("keep", "remove", "ask")]
    bad += [f"{r['n']} {g}: no reason given" for g, r in rows.items() if r["action"] in ("remove", "ask") and not r["why"].strip()]
    bad += [f"{r['n']} {g}: kept, but 'what' is empty" for g, r in rows.items() if r["action"] == "keep" and not r["what"].strip()]
    if bad:
        raise SystemExit("Every group needs a decision:\n  " + "\n  ".join(bad))
    j = json.load(open(f"{job}/job.json"))
    want = j["handles"]  # handle -> group
    doc = ezdxf.readfile(f"{job}/working.dxf")
    msp = doc.modelspace()
    with open(f"{job}/index.pkl", "rb") as fh:
        S, items = pickle.load(fh)
    opening = gaps.of_job(S, items, want, rows)
    n, pics, other = Counter(), {"keep": [], "remove": [], "ask": []}, 0
    for e in list(msp):
        h = e.dxf.handle
        if h not in want:  # another drawing in the same file
            msp.delete_entity(e)
            other += 1
            continue
        r = rows.get(want[h])
        if r is None:
            raise SystemExit(f"object {h} has no group in groups.csv. Run look.py again.")
        if h in opening:
            r = {**r, "action": "ask"}
        n[r["action"]] += 1
        pics[r["action"]] += S[h]
        what = re.sub(r"[^A-Z0-9]+", "-", r["what"].upper()).strip("-")
        if r["action"] == "remove":
            if delete:
                msp.delete_entity(e)
                continue
            name = f"REMOVED-{what or 'OTHER'}"
            if name not in doc.layers:
                lay = doc.layers.add(name, color=9)
                lay.freeze()
                lay.dxf.plot = 0
        else:
            name = "BASE-CHECK" if r["action"] == "ask" else f"BASE-{what}"
            if name not in doc.layers:
                doc.layers.add(name, color=6 if r["action"] == "ask" else COLOUR.get(name[5:], 7))
        e.dxf.layer = name
        e.dxf.color = 256
    if sum(n.values()) != len(want):
        raise SystemExit(f"{len(want)} objects went in but {sum(n.values())} were accounted for. Nothing was written.")
    for lay in [x for x in doc.layouts.names() if x != "Model"][1:]:
        doc.layouts.delete(lay)
    for _ in range(12):  # blocks inside blocks come free one level at a time
        used = {i.dxf.name for lay in list(doc.layouts) + list(doc.blocks) for i in lay if i.dxftype() == "INSERT"} | {
            i.dxf.get("geometry") for i in msp.query("DIMENSION")}
        spare = [b.name for b in doc.blocks if not b.is_any_layout and b.name not in used and not b.name.startswith("_")]
        for b in spare:
            doc.blocks.delete_block(b, safe=False)
        if not spare:
            break
    doc.saveas(f"{job}/clean.dxf")
    back = ezdxf.readfile(f"{job}/clean.dxf")  # read the written file, not the one in memory
    left = Counter(e.dxf.layer for e in back.modelspace())
    shown = sum(v for k, v in left.items() if not back.layers.get(k).is_frozen())
    if shown != n["keep"] + n["ask"] or sum(left.values()) != shown + (0 if delete else n["remove"]) or back.audit().has_errors:
        raise SystemExit("The written file doesn't hold what it should.")
    b = [x for x in map(cad.box, (S[h] for h in want)) if x]
    area = (min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b))
    cad.picture(f"{job}/after.png", [(pics["keep"], "#222", 1), (pics["ask"], "#d0c", 2)], area)
    cad.picture(f"{job}/removed.png", [(pics["keep"] + pics["ask"], "#ddd", 1), (pics["remove"], "#d00", 1)], area)
    with open(f"{job}/report.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["action", "what it is", "objects", "layer in the original", "why"])
        for r in sorted(rows.values(), key=lambda r: (["ask", "keep", "remove"].index(r["action"]), -int(r["count"]))):
            w.writerow([r["action"], r["what"], r["count"], r["group"], r["why"]])
        if opening:
            w.writerow(["ask", "possible window or door", len(opening), "part of the removed groups above", "sits in a wall opening"])
    print(f"{len(want)} objects: {n['keep']} kept, {n['remove']} {'deleted' if delete else 'hidden'}, {n['ask']} to check | {other} from other drawings in the file left out")
    if opening:
        print(f"{len(opening)} of those to check were going to be removed, but sit in a wall opening: possible windows or doors")
    print("layers:", dict(left))
    if "--dwg" in sys.argv:
        cad.convert(f"{job}/clean.dxf", "DWG", f"{job}/clean.dwg")
        print("clean.dwg written")


if __name__ == "__main__":
    main()
