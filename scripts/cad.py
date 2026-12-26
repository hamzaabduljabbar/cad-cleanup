"""Shared: open a DWG/DXF, split the model into separate drawings, group objects, draw pictures."""
import glob
import logging
import math
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter, namedtuple

import ezdxf
from ezdxf import disassemble

logging.getLogger("ezdxf").setLevel(logging.ERROR)

Item = namedtuple("Item", "handle kind group text height")
KIND = {"LINE": "line", "LWPOLYLINE": "line", "POLYLINE": "line", "SPLINE": "line", "ARC": "arc", "CIRCLE": "circle", "ELLIPSE": "arc",
        "TEXT": "text", "MTEXT": "text", "ATTDEF": "text", "MULTILEADER": "leader", "LEADER": "leader", "DIMENSION": "dimension",
        "HATCH": "hatch", "SOLID": "solid", "INSERT": "block"}


def convert(path, to, dst):
    """DWG <-> DXF with the free ODA File Converter."""
    exe = shutil.which("ODAFileConverter") or next(iter(sorted(glob.glob(r"C:\Program Files\ODA\*\ODAFileConverter.exe"), reverse=True)), None)
    if not exe:
        raise SystemExit("DWG files need the free ODA File Converter (opendesign.com). Or use DXF, which AutoCAD opens and saves.")
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, "in"), os.path.join(t, "out")
        os.makedirs(a)
        os.makedirs(b)
        shutil.copy(path, os.path.join(a, "d" + os.path.splitext(path)[1].lower()))
        subprocess.run([exe, a, b, "ACAD2018", to, "0", "1"], check=False, timeout=300)
        made = os.path.join(b, "d." + to.lower())
        if not os.path.exists(made):
            raise SystemExit(f"The converter could not turn {os.path.basename(path)} into {to}.")
        shutil.copy(made, dst)


def load(path):
    if path.lower().endswith(".dxf"):
        return ezdxf.readfile(path)
    with tempfile.TemporaryDirectory() as t:
        convert(path, "DXF", os.path.join(t, "d.dxf"))
        return ezdxf.readfile(os.path.join(t, "d.dxf"))


def textbox(e):
    """A text's rough outline. Its exact letters don't matter here and measuring fonts is slow."""
    h = height(e) or 1
    t = text(e)
    lines = max(1, t.count("\n") + 1)
    w = max(1, len(t)) * h * .7
    if e.dxftype() == "MTEXT" and e.dxf.get("width", 0):
        lines, w = max(1, int(w / e.dxf.width + .99)), min(w, e.dxf.width)
    p, r = e.dxf.insert, math.radians(e.dxf.get("rotation", 0) or 0)
    top = 0 if e.dxftype() == "MTEXT" else h
    pts = [(0, top - (h * 1.5 * lines if e.dxftype() == "MTEXT" else h)), (w, top - (h * 1.5 * lines if e.dxftype() == "MTEXT" else h)), (w, top), (0, top)]
    return [[(p.x + x * math.cos(r) - y * math.sin(r), p.y + x * math.sin(r) + y * math.cos(r)) for x, y in pts + pts[:1]]]


_BLOCKS = {}


def block_shapes(doc, name, depth=0):
    """A block's shapes in its own coordinates, worked out once however often it is placed."""
    if name not in _BLOCKS:
        _BLOCKS[name] = []  # a block that contains itself must not loop
        blk = doc.blocks.get(name)
        got = [s for x in (blk or []) if x.dxftype() != "ATTDEF" for s in shapes(x, depth + 1)]
        _BLOCKS[name] = got
    return _BLOCKS[name]


def shapes(e, depth=0):
    """The object as lists of points, blocks and dimensions opened up."""
    k = e.dxftype()
    try:
        if k in ("TEXT", "MTEXT"):
            return textbox(e)
        if k == "INSERT":
            if depth > 12:
                return []
            m = e.matrix44()
            out = [[(q.x, q.y) for q in m.transform_vertices([(x, y, 0) for x, y in s])] for s in block_shapes(e.doc, e.dxf.name, depth)]
            return out + [s for t in e.attribs if not t.dxf.get("invisible", 0) for s in textbox(t)]
        if k == "DIMENSION" and e.dxf.get("geometry") and e.dxf.geometry in e.doc.blocks:
            return block_shapes(e.doc, e.dxf.geometry, depth)
        out = []
        for p in disassemble.to_primitives(disassemble.recursive_decompose([e])):
            v = [(q.x, q.y) for q in p.vertices()]
            if v:
                out.append(v)
        return out
    except Exception:  # a broken object is reported as having no shape, never dropped
        return []


def open_containers(doc):
    """A whole plan pasted in as one block can't be cleaned until it's opened: many objects on several layers. Returns what was opened."""
    opened, msp = [], doc.modelspace()
    for _ in range(4):
        big = [i for i in msp.query("INSERT") if (b := doc.blocks.get(i.dxf.name)) is not None and len(b) >= 200 and len({x.dxf.layer for x in b}) >= 3]
        if not big:
            break
        for i in big:
            name, layer = i.dxf.name, i.dxf.layer
            new = i.explode()
            for x in new:
                if x.dxf.layer == "0":
                    x.dxf.layer = layer
            opened.append((name, len(new)))
    return opened


def box(shp):
    xs, ys = [p[0] for s in shp for p in s], [p[1] for s in shp for p in s]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def text(e):
    t = e.dxftype()
    try:
        return " ".join((e.plain_text() if t in ("TEXT", "MTEXT") else e.dxf.get("text", "")).split()) if t in ("TEXT", "MTEXT", "ATTDEF", "ATTRIB") else ""
    except Exception:
        return ""


def height(e):
    return e.dxf.get("char_height", 0) if e.dxftype() == "MTEXT" else e.dxf.get("height", 0) if e.dxftype() in ("TEXT", "ATTDEF", "ATTRIB") else 0


def group(e):
    """Objects a drafter would treat the same: layer + kind + own colour/linetype, or layer + block name."""
    k = KIND.get(e.dxftype(), e.dxftype().lower())
    if k == "line" and getattr(e, "closed", getattr(e, "is_closed", False)):
        k = "closed outline"  # room areas and furniture are often drawn this way, walls much less
    if k == "block":
        # Revit exports write a new block name for every copy: "12 x 18-V3-FLOOR PLAN - 1ST FLOOR"
        return f"{e.dxf.layer} | block {re.sub(r'-(?:V?[0-9]+)-.*$', '', e.dxf.name)}"
    c, lt = e.dxf.get("color", 256), e.dxf.get("linetype", "BYLAYER")
    return f"{e.dxf.layer} | {k}" + (f" | colour {c}" if c not in (256, 0) else "") + (f" | {lt}" if lt.upper() not in ("BYLAYER", "BYBLOCK", "CONTINUOUS") else "")


def _adopt(B, of):
    """Things that stand alone inside a drawing belong to it: a table in the middle of a big room, a grid line across the whole plan."""
    count, ext = Counter(of.values()), {}
    for h, k in of.items():
        b, o = B[h], ext.get(k, B[h])
        ext[k] = (min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3]))
    order = [k for k, _ in count.most_common()]
    host = {}
    for i, k in enumerate(order):
        b = ext[k]
        for big in order[:i]:
            o = ext[big]
            if big not in host and count[k] <= .1 * count[big] and o[0] <= b[0] and o[1] <= b[1] and o[2] >= b[2] and o[3] >= b[3]:
                host[k] = big
                break
    for h, k in of.items():
        of[h] = host.get(k, k)
    main = [k for k in order if k not in host and count[k] >= max(12, len(B) * .004)] or order[:1]
    for h, b in B.items():
        if h not in of:  # too long to join drawings with. It belongs to one only if it touches no other
            hit = [k for k in main if ext[k][0] <= b[2] and ext[k][2] >= b[0] and ext[k][1] <= b[3] and ext[k][3] >= b[1]]
            if len(hit) == 1:
                of[h] = hit[0]


def islands(boxes, cells=260):
    """Separate drawings laid out in one model: areas with empty space between them. -> {handle: island number}, [(box, count)] biggest first."""
    B = {h: b for h, b in boxes.items() if b}
    xs, ys = sorted((b[0] + b[2]) / 2 for b in B.values()), sorted((b[1] + b[3]) / 2 for b in B.values())
    lo, hi = int(len(xs) * .005), int(len(xs) * .995) - 1
    span = max(xs[hi] - xs[lo], ys[hi] - ys[lo]) or 1
    s = span / cells
    grid = {}
    for h, b in B.items():
        if max(b[2] - b[0], b[3] - b[1]) > span * .6:
            continue  # a sheet frame or stray line must not join everything together
        for i in range(int(b[0] // s), int(b[2] // s) + 1):
            for j in range(int(b[1] // s), int(b[3] // s) + 1):
                grid.setdefault((i, j), []).append(h)
    comp, n = {}, 0
    for c in grid:
        if c in comp:
            continue
        stack = [c]
        comp[c] = n
        while stack:
            i, j = stack.pop()
            for d in ((a, b) for a in range(-2, 3) for b in range(-2, 3)):
                q = (i + d[0], j + d[1])
                if q in grid and q not in comp:
                    comp[q] = n
                    stack.append(q)
        n += 1
    of = {h: comp[c] for c, hs in grid.items() for h in hs}
    _adopt(B, of)
    out = []
    for k in range(n):
        bs = [B[h] for h, v in of.items() if v == k]
        if not bs:
            continue
        out.append((k, (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)), len(bs)))
    out.sort(key=lambda t: -t[2])
    rank = {k: i + 1 for i, (k, _, _) in enumerate(out)}
    return {h: rank[v] for h, v in of.items()}, [(b, c) for _, b, c in out]


def picture(path, layers, area, width=1500, labels=(), base=None):
    """layers = [(shapes list, colour, line width)], later ones on top. base = a picture of the same area to draw on."""
    from PIL import Image, ImageDraw, ImageFont
    w, h = area[2] - area[0] or 1, area[3] - area[1] or 1
    k = min(width / w, 1500 / h)
    im = base.copy() if base else Image.new("RGB", (int(w * k) + 20, int(h * k) + 20), "white")
    d = ImageDraw.Draw(im)
    f = lambda p: (10 + (p[0] - area[0]) * k, 10 + (area[3] - p[1]) * k)  # noqa: E731
    for shps, col, lw in layers:
        for s in shps:
            if len(s) > 1:
                d.line([f(p) for p in s], fill=col, width=lw)
            else:
                x, y = f(s[0])
                d.point((x, y), fill=col)
    for (x, y), t, col in labels:
        d.text(f((x, y)), t, fill=col, font=ImageFont.load_default(28))
    if path:
        im.save(path)
    return im
