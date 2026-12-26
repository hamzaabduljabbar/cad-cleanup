"""Makes example/messy-plan.dxf (an invented flat, drawn for this test) and example/truth.csv (what each object really is).
The layers are wrong on purpose: tiles on WALLS, windows on TILES, bathroom fittings on DOORS, walls on layer 0."""
import csv
import os

import ezdxf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "example")
doc = ezdxf.new("R2018", setup=True)
doc.header["$INSUNITS"] = 4
for n, c in (("WALLS", 8), ("TILES", 5), ("DOORS", 3), ("Layer1", 2), ("TEXT", 7)):
    doc.layers.add(n, color=c)
m, truth = doc.modelspace(), []


def add(kind, e):
    truth.append((e.dxf.handle, kind))
    return e


def line(kind, layer, a, b, **k):
    add(kind, m.add_line(a, b, dxfattribs={"layer": layer, **k}))


def rect(kind, layer, x, y, w, h):
    p = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    for i in range(4):
        line(kind, layer, p[i], p[(i + 1) % 4])


def wall(a, b, fixed, across, openings=(), t=200):
    """Two faces from a to b, with closed ends at each opening. across=True: a horizontal wall."""
    pt = (lambda u, v: (u, v)) if across else (lambda u, v: (v, u))
    stops = [a] + [x for o in sorted(openings) for x in o[:2]] + [b]
    for p, q in zip(stops[::2], stops[1::2]):
        for v in (fixed, fixed + t):
            line("wall", "0", pt(p, v), pt(q, v))
        for u in (p, q):
            line("wall", "0", pt(u, fixed), pt(u, fixed + t))
    for p, q, what in openings:
        if what == "window":
            for v in (fixed, fixed + t / 2, fixed + t):
                line("window", "TILES", pt(p, v), pt(q, v))


door = doc.blocks.new("D900")
door.add_line((0, 0), (0, 900))
door.add_arc((0, 0), 900, 0, 90)
bed = doc.blocks.new("BED")
bed.add_lwpolyline([(0, 0), (1600, 0), (1600, 2000), (0, 2000)], close=True, dxfattribs={"layer": "TEXT"})  # parts on another layer than the block
bed.add_lwpolyline([(150, 1500), (1450, 1500), (1450, 1900), (150, 1900)], close=True)

wall(0, 14000, 0, True, [(2000, 3800, "window"), (9500, 11300, "window")])
wall(0, 14000, 9000, True, [(1800, 3600, "window"), (10000, 11800, "window")])
wall(200, 9000, 0, False)
wall(200, 9000, 13800, False, [(6000, 7500, "window")])
wall(200, 9000, 6500, False, [(1500, 2400, "door"), (6300, 7200, "door")])
wall(200, 6500, 4800, True, [(4000, 4900, "door")])
wall(6700, 13800, 3600, True, [(8000, 8900, "door")])
for x, y, r in ((6700, 1500, 0), (6700, 6300, 0), (4000, 5000, 0), (8000, 3800, 0)):
    add("door", m.add_blockref("D900", (x, y), dxfattribs={"layer": "DOORS", "rotation": r}))

for k in range(1, 11):  # bathroom floor tiles
    line("floor tiles", "WALLS", (6700, 200 + k * 300), (13800, 200 + k * 300))
for k in range(1, 23):
    line("floor tiles", "WALLS", (6700 + k * 300, 200), (6700 + k * 300, 3600))
for x, y in ((900, 6200), (3900, 6700), (10200, 6000)):
    add("furniture", m.add_blockref("BED", (x, y), dxfattribs={"layer": "Layer1"}))
rect("furniture", "Layer1", 1200, 1200, 900, 700)
rect("furniture", "Layer1", 3600, 2200, 700, 700)
rect("bathroom fitting", "DOORS", 12900, 600, 700, 450)
rect("bathroom fitting", "DOORS", 12900, 1500, 600, 500)
add("bathroom fitting", m.add_circle((13200, 1750), 180, dxfattribs={"layer": "DOORS"}))
add("bathroom fitting", m.add_circle((13250, 825), 150, dxfattribs={"layer": "DOORS"}))

for i, x in enumerate((100, 6600, 13900)):
    line("grid", "0", (x, -2500), (x, 11000), linetype="CENTER")
    add("grid", m.add_circle((x, 11400), 400, dxfattribs={"layer": "0"}))
    add("grid", m.add_text("ABC"[i], height=400, dxfattribs={"layer": "0", "insert": (x - 130, 11200)}))
for i, y in enumerate((100, 4900, 9100)):
    line("grid", "0", (-2500, y), (15500, y), linetype="CENTER")
    add("grid", m.add_circle((-2900, y), 400, dxfattribs={"layer": "0"}))
    add("grid", m.add_text("123"[i], height=400, dxfattribs={"layer": "0", "insert": (-3030, y - 200)}))

for t, x, y in (("LIVING", 2600, 3600), ("BEDROOM 1", 2500, 5700), ("BATHROOM", 9300, 1900), ("BEDROOM 2", 8000, 5000)):
    add("room name", m.add_text(t, height=250, dxfattribs={"layer": "TEXT", "insert": (x, y)}))
for t, x, y in (("Paint finish to spec P-02", 400, 700), ("Curtain by others", 9200, 8500)):
    add("note", m.add_mtext(t, dxfattribs={"layer": "Layer1", "insert": (x, y), "char_height": 150}))
for a, b in ((100, 6600), (6600, 13900)):
    d = m.add_linear_dim(base=(0, -1600), p1=(a, 0), p2=(b, 0), dxfattribs={"layer": "TEXT"}, override={"dimtxt": 220, "dimasz": 150, "dimlfac": 1})
    d.render()
    add("dimension", d.dimension)
line("unclear", "Layer1", (7000, 7900), (13400, 7900), linetype="DASHED")
line("unclear", "Layer1", (7000, 8050), (13400, 8050), linetype="DASHED")

n0 = len(truth)  # a door detail sitting beside the plan in the same file
for k in range(8):
    rect("other drawing", "0", 30000 + k * 350, 1000, 250, 4000 - k * 200)
add("other drawing", m.add_text("DOOR DETAIL", height=300, dxfattribs={"layer": "TEXT", "insert": (30000, 300)}))

os.makedirs(OUT, exist_ok=True)
doc.saveas(os.path.join(OUT, "messy-plan.dxf"))
with open(os.path.join(OUT, "truth.csv"), "w", newline="", encoding="utf-8") as fh:
    csv.writer(fh).writerows([("handle", "what")] + truth)
print(n0, "objects in the plan,", len(truth) - n0, "in the detail")
