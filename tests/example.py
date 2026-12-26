"""The whole workflow on example/, run through the command line as SKILL.md says.   py tests/example.py [outdir]"""
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter

import ezdxf

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
E = os.path.join(ROOT, "example")
out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else tempfile.mkdtemp()
job, plan = os.path.join(out, "job"), os.path.join(E, "messy-plan.dxf")


def py(script, *args, ok=True):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", script), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r.stdout + r.stderr


truth = {r["handle"]: r["what"] for r in csv.DictReader(open(os.path.join(E, "truth.csv"), encoding="utf-8"))}
plan_objects = {h for h, w in truth.items() if w != "other drawing"}
parts = py("look.py", plan, "--out", job)
assert "part 1: 164" in parts and "part 2:" in parts, parts
print(py("look.py", plan, "--out", job, "--part", "1").splitlines()[0])
assert set(json.load(open(os.path.join(job, "job.json")))["handles"]) == plan_objects, "an object of the plan was dropped, or the detail got in"
print(py("sheet.py", job).strip())
blank = os.path.join(out, "wrong")
shutil.copytree(job, blank)

py("clean.py", job, ok=False)  # nothing is written while a group has no decision
assert not os.path.exists(os.path.join(job, "clean.dxf"))
print(py("decide.py", job, os.path.join(E, "decisions.csv")).strip())
print(py("clean.py", job).splitlines()[0])


def result(d):
    doc = ezdxf.readfile(os.path.join(d, "clean.dxf"))
    return doc, {e.dxf.handle: e.dxf.layer for e in doc.modelspace()}


KEEP = {"wall", "window", "door", "grid", "room name"}
doc, got = result(job)
assert set(got) == plan_objects
for h, lay in got.items():
    want = "BASE-CHECK" if truth[h] == "unclear" else ("BASE-" if truth[h] in KEEP else "REMOVED-") + truth[h].upper().replace(" ", "-")
    assert lay == want, (h, truth[h], lay)
    assert doc.layers.get(lay).is_frozen() == lay.startswith("REMOVED-")



def drawn(doc):
    """What a CAD program would really draw: entities whose own layer, and that of every block or dimension around them, isn't frozen or off."""
    seen, layer = Counter(), doc.layers.get

    def go(entities, top, host):
        for e in entities:
            on = host if e.dxf.layer == "0" and host else e.dxf.layer
            if layer(e.dxf.layer).is_frozen():
                continue
            name = e.dxf.name if e.dxftype() == "INSERT" else e.dxf.get("geometry") if e.dxftype() == "DIMENSION" else None
            if name:
                go(doc.blocks.get(name), top or e.dxf.handle, on)
            elif on not in doc.layers or layer(on).is_on():
                seen[top or e.dxf.handle] += 1
    go(doc.modelspace(), None, None)
    return seen


shown = {truth[h] for h in drawn(doc)}
assert shown == KEEP | {"unclear"}, f"still visible: {shown - KEEP - {'unclear'}}"

# the windows wrongly taken for tiles: every one must be asked about, not removed
bad = os.path.join(out, "wrong.csv")
text = open(os.path.join(E, "decisions.csv"), encoding="utf-8").read().replace("4,window,keep,", "4,floor tiles,remove,")
open(bad, "w", encoding="utf-8").write(text)
py("decide.py", blank, bad)
print("windows wrongly marked for removal:", py("clean.py", blank).splitlines()[1])
_, got2 = result(blank)
assert all(got2[h] == "BASE-CHECK" for h, w in truth.items() if w == "window"), Counter(got2[h] for h, w in truth.items() if w == "window")

open(bad, "w", encoding="utf-8").write("groups,what,action,why\n1 99,wall,keep,\n1,wall,keep,\n2,tiles,remove,\n")
r = py("decide.py", blank, bad, ok=False)
assert "no group '99'" in r and "decided twice" in r and "needs a reason" in r, r
assert "already holds decisions" in py("look.py", plan, "--out", job, "--part", "1", ok=False)
other = os.path.join(out, "other.dxf")
shutil.copy(plan, other)
assert "another drawing" in py("look.py", other, "--out", job, ok=False)
py("clean.py", job, "--delete")
_, got3 = result(job)
assert set(got3) == {h for h in plan_objects if truth[h] in KEEP | {"unclear"}}
print("PASS: every object accounted for and on the right layer; wrongly removed windows were caught; bad input was refused")
