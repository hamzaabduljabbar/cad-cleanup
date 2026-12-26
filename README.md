# cad-cleanup

A Claude skill that turns a consultant's messy CAD plan into a clean base drawing. It keeps what your trade needs, hides the rest, and
asks about anything unclear.

![The example plan before and after](example/before-after.png)

Text shows as boxes in these pictures. In the drawing it stays as normal text.

## Install

1. `git clone https://github.com/hamzaabduljabbar/cad-cleanup` into `~/.claude/skills/` (Windows: `C:\Users\<you>\.claude\skills\`), or download the ZIP and put the folder there as `cad-cleanup`.
2. `py -m pip install -r requirements.txt`
3. For DWG files, install the free [ODA File Converter](https://www.opendesign.com/guestfiles/oda_file_converter). DXF files don't need it. You don't need AutoCAD to run the skill.
4. Check it: `py tests/example.py` ends in PASS.
5. In Claude Code: "clean this DWG into a base plan for fire alarm" and give it the file.

## How it works

```
DWG or DXF -> separate drawings found -> objects grouped by layer, type and how they look
   -> a picture of every group -> Claude decides: keep, remove or ask
   -> clean drawing + report. Every object in the chosen drawing is counted.
```

Claude judges the pictures, not the layer names. In the example, the tiles are on a layer called WALLS and the windows on one called TILES.

## What you get

- `BASE-...` layers: what was kept, on plain names.
- `BASE-CHECK` (pink): what a person needs to decide.
- `REMOVED-...`: frozen, so hidden and not printing. Thaw a layer to undo a removal.
- `report.csv`: every group, the decision and the reason.

## Results

Six real building plans, with the layer names hidden from Claude. The right answers were written down first, from the original layer names.

- Of the objects it decided, 90% were right (5,238 of 5,818). By drawing: 74% to 99%.
- 417 objects were wrongly removed and 163 wrongly kept. Removed objects stay in the file on frozen layers.
- It asked about 3,497 more. 3,172 of those were in one office plan with everything on one layer.

The drawings aren't included because they aren't ours to share.

## Limits

- A drafter has to check the result. It's a first pass.
- Tested on building plans only, not civil, stormwater or utility drawings.
- A check asks about anything being removed from a wall opening, in case it's a window. When we wrongly marked every line on the window layers
  for removal, it caught 156 of 373. It misses curved walls, high windows inside an unbroken wall, and glass outside walls.
- The clean files were checked by reading them back and in a web DWG viewer, not yet in desktop AutoCAD.

MIT License.
