---
name: roblox-model-forge
description: Turn a reference image or reference sheet of a character, creature, pet or prop into a clean, low-poly Roblox model split into colourable parts (body, eyes, teeth, claws...). A free local image-to-3D model (Hunyuan3D-2) makes the base shape; Claude then cleans, orients, scales, splits, retopologises and checks it in the user's live Blender, and exports one FBX for Roblox Studio with a colour palette. Use when the user asks to make a 3D model, Roblox model, MeshPart, pet or creature from an image or reference sheet, or names this skill.
---

# Roblox Model Forge: reference image → Roblox-ready parts

Hand-placing primitives with bpy makes lumpy "AI blob" models. This skill does it differently:
a **local image-to-3D model** (Hunyuan3D-2 mini-turbo) makes the sculpted shape, and **Claude in Blender** turns it into
a game asset: oriented, scaled in studs, split into parts, low-poly, checked, exported.

`<skill>` below means the folder this SKILL.md is in. Every script lists its settings at the top; details and
troubleshooting are in [reference.md](reference.md). Read it when a step fails or you need a setting not shown here.

## Requirements (check first, tell the user what's missing)

- **Blender 4.2+** with a Blender connector for Claude (Blender MCP, or any add-on that runs Python sent from Claude).
- **Hunyuan3D-2 WinPortable** (YanWenKun build) with `tencent/Hunyuan3D-2mini` weights, at `E:\AI\Hunyuan3D2_WinPortable`
  or wherever `HY3D_ROOT` points. NVIDIA GPU with 8 GB+ VRAM.
- **Python 3 with Pillow** for `grid_overlay.py` and `palette.py`.
- Hunyuan3D is under the Tencent Hunyuan Community License: remind the user to check it before commercial use.
- First time on a machine? `blender -b --factory-startup --python <skill>/scripts/selftest_blender.py -- <tmp folder>`
  checks the Blender half without a GPU and ends with PASS or FAIL.

## Workflow

### 1. Pick the input image
- Choose the **single clearest full-body view** (front-3/4 best, then front or side). Crop it to the subject with a
  small margin, ≥ 512 px on the long side. Never feed a whole multi-view sheet to the AI.
- Keep the rest of the sheet for checking (step 4) and colours (step 8).

### 2. Generate the shape (1–2 min per seed)
PowerShell:
```powershell
& "$env:HY3D_ROOT\python_standalone\python.exe" -s "<skill>\scripts\hy3d_shape.py" <input.png> <out>\<Name>_raw.glb --seed 1234,7,42
```
(If `HY3D_ROOT` is unset, use `E:\AI\Hunyuan3D2_WinPortable`.) Several seeds load the model once and write
`<Name>_raw_s<seed>.glb` each. Run it in the background and relay the `[1/4]..[4/4]` lines. Exit code 3 = no CUDA GPU,
4 = Hunyuan3D not found.

### 3. Clean up in Blender
Run in Blender through the connector:
```python
GLB = r"<out>\<Name>_raw.glb"; NAME = "<Name>"; HEIGHT = 6.0; TRIS = 15000; FLIP = False
exec(open(r"<skill>\scripts\blender_cleanup.py", encoding="utf-8").read())
```
Imports into `COL_<Name>`, removes floating chips, faces the head to −Y, puts it on the floor, scales it to `HEIGHT`
studs, decimates to `TRIS`. With several seeds, import each with its own `NAME` and `OFFSET_X = 0, 8, 16` to compare.

### 4. Check against the reference
```python
NAME = "<Name>"; OUT = r"<out>\checks"
exec(open(r"<skill>\scripts\render_check.py", encoding="utf-8").read())
```
Look at the PNGs (front, back, left, right, three_q, top, head, feet; each also as `_wire`). Compare with the sheet.
- Facing backwards → rerun step 3 with `FLIP = True`.
- Missing limbs, fused horns, blob face, wrong proportions → **another seed or a cleaner crop**, not hand sculpting.

### 5. Measure where the small parts are
```
python "<skill>\scripts\grid_overlay.py" <out>\checks\views.json --views front,left,head,feet
```
Read the `*_grid.png` files: the labels are world studs. Note eye, teeth, nose, claw positions.

### 6. Split into parts
```python
NAME = "<Name>"
PARTS = [
  {"name": "Eye",   "sphere": (0.45, -2.6, 4.9), "radius": 0.3, "mirror_x": True},
  {"name": "Nose",  "sphere": (0, -3.1, 4.5), "radius": 0.25},
  {"name": "Claws", "box": ((0.2, -3.0, 0.0), (1.4, -2.2, 0.4)), "mirror_x": True},
]
exec(open(r"<skill>\scripts\split_parts.py", encoding="utf-8").read())
```
Small parts by position, always inside a sphere or box. Regions are claimed in order. A part that reports 0 faces missed
the mesh: re-measure. Rerunning merges the old parts back first, so just fix `PARTS` and rerun. Render again (step 4):
each part shows in its own colour.

### 7. Clean topology
```python
NAME = "<Name>"; MODE = "planar"   # blocky/voxel/low-poly style; "decimate" for any style; "quad" for rigging
exec(open(r"<skill>\scripts\clean_topology.py", encoding="utf-8").read())
```
Targets: under 5k tris for a pet or prop, 10k for a hero character, never over 20k per mesh. Render once more with
the wireframe and show the user the check renders **before** exporting.

### 8. Export and colour
```python
NAME = "<Name>"; OUT = r"<out>\export"
exec(open(r"<skill>\scripts\export_parts_fbx.py", encoding="utf-8").read())
```
It checks every mesh (tri limit, size, shared origin) and refuses to export on an error. Then get the palette:
```
python "<skill>\scripts\palette.py" <out>\<Name>_raw_nobg.png --colors 8
```
Give the user the hex codes per part. In Roblox Studio: File → Import 3D, then fill `PALETTE` in
`scripts/apply_palette.luau` and run it in the Command Bar with the model selected. Optional studs:
upload `assets/studs_overlay.png`, paste its id in `scripts/roblox_studs.luau`, run it the same way.

## Rules

- Be honest about who made what: Hunyuan3D made the base shape, Claude did the rest. Never present a downloaded or
  pre-made model as generated.
- Work only inside `COL_<Name>`; leave the rest of the user's scene alone.
- Front = −Y, origin at the floor centre, 1 Blender unit = 1 stud, ≤ 20k tris per mesh.
- Bad shape? Change the seed, not the sculpt. Every part is a measured sphere or box. Show check renders before export.
