"""All group pictures on one or more contact sheets, so they can be judged together.   py scripts/sheet.py job"""
import csv
import glob
import os
import sys

from PIL import Image, ImageDraw, ImageFont

job, W, C, R = sys.argv[1], 480, 4, 3
for f in glob.glob(f"{job}/sheet-*.png"):
    os.remove(f)
rows = list(csv.DictReader(open(f"{job}/groups.csv", encoding="utf-8-sig")))
ims = []
for r in rows:
    i = Image.open(f"{job}/g{int(r['n']):03d}.png")
    i.thumbnail((W, W))
    ims.append(i)
font = ImageFont.load_default(15)
for a in range(0, len(ims), C * R):
    part = ims[a:a + C * R]
    H = max(i.height for i in part) + 24
    s = Image.new("RGB", (C * W, H * ((len(part) + C - 1) // C)), "white")
    d = ImageDraw.Draw(s)
    for k, i in enumerate(part):
        r = rows[a + k]
        x, y = k % C * W, k // C * H
        s.paste(i, (x, y + 22))
        name = r["group"].encode("latin-1", "replace").decode("latin-1")
        d.text((x + 4, y + 2), f"{r['n']}  {name[:50]} ({r['count']})", fill="black", font=font)
    s.save(f"{job}/sheet-{a // (C * R) + 1}.png")
print((len(ims) + C * R - 1) // (C * R), "contact sheets")
