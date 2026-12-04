# Roblox Model Forge: script reference and troubleshooting

All Blender scripts run inside the user's Blender: set the globals, then
`exec(open(r"<skill>\scripts\<script>.py", encoding="utf-8").read())`. They only touch `COL_<NAME>`.

| Script | Runs in | Settings (defaults) | Writes |
|---|---|---|---|
| `hy3d_shape.py` | Hunyuan3D python | `--seed 1234` (or `1234,7,42`), `--steps 30`, `--octree 380`, `--guidance 5.0`, `--faces 40000`, `--keep-bg` | `<out>.glb` (or `_s<seed>.glb`), `<out>_nobg.png` |
| `blender_cleanup.py` | Blender | `GLB`, `NAME`, `HEIGHT=6.0`, `TRIS=15000`, `FLIP=False`, `MIN_ISLAND=0.02`, `OFFSET_X=0` | object `NAME` in `COL_<NAME>` |
| `render_check.py` | Blender | `NAME`, `OUT`, `RES=1024`, `WIRE=True`, `VIEWS=None`, `CLOSEUPS={head, feet}` | `<view>.png`, `<view>_wire.png`, `views.json` |
| `grid_overlay.py` | Python + Pillow | `views.json`, `--views`, `--step`, `--major 4`, `--wire` | `<view>_grid.png` |
| `split_parts.py` | Blender | `NAME`, `PARTS`, `RESET=True` | objects `NAME_<part>`, materials `RMF_<part>` |
| `clean_topology.py` | Blender | `NAME`, `MODE=planar`, `ANGLE=5`, `TRIS=5000`, `ONLY=None`, `TRIANGULATE=True` | edits meshes in place |
| `export_parts_fbx.py` | Blender | `NAME`, `OUT`, `FORCE=False` | `<NAME>_Parts.fbx` (or `<NAME>.fbx`), `<NAME>_report.json` |
| `palette.py` | Python + Pillow | image, `--colors 8`, `--box x0,y0,x1,y1`, `--bg-tol 45`, `--min-share 0.01` | `<image>_palette.png` + `.json` |
| `apply_palette.luau` | Studio Command Bar | `PALETTE`, `MATERIAL` | part colours (undoable) |
| `roblox_studs.luau` | Studio Command Bar | `STUDS_ID`, `STUD_SIZE=1.2`, `SKIP` | `Studs` textures (undoable) |
| `selftest_blender.py` | `blender -b` | output folder | PASS / FAIL |

## Coordinates

- 1 Blender unit = 1 stud. The model faces **−Y**, up is **+Z**, origin at the floor centre (x = 0, y = 0, z = 0).
- The model's own left side is **+X** (it faces you in the front view, so its left is on your right).
- Grid labels from `grid_overlay.py` are these world coordinates. `front`/`back` give x and z, `left`/`right` give y
  and z, `top` gives x and y. The `three_q` view is angled, so its grid is in camera units: don't measure on it.

## PARTS cookbook

```python
PARTS = [
  {"name": "Eye",    "sphere": (0.45, -2.6, 4.9), "radius": 0.3, "mirror_x": True, "color": "#7CFC00"},
  {"name": "Teeth",  "box": ((-0.6, -3.2, 3.6), (0.6, -2.8, 4.0)), "facing": (0, -1, 0), "min_dot": 0.2},
  {"name": "Tongue", "box": ((-0.4, -3.0, 3.5), (0.4, -2.5, 3.8))},
  {"name": "Belly",  "box": ((-1.2, -2.5, 1.0), (1.2, 1.5, 3.0)), "facing": (0, -1, 0), "min_dot": 0.5},
]
```
- Order matters: a face belongs to the first part that claims it. Put small parts before big ones.
- `facing` + `min_dot` keep only faces pointing that way (e.g. the front of a belly, not its sides).
- `mirror_x` mirrors the region across the model's centre line, so one entry gives both eyes.
- `color` only sets the preview colour in Blender. Roblox colours come from `apply_palette.luau`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `hy3d_shape.py` exit 3 (no CUDA) | NVIDIA driver missing, or the WinPortable python isn't the one being run. |
| `hy3d_shape.py` exit 4 | Set `HY3D_ROOT` to the folder that contains `Hunyuan3D-2` and `python_standalone`. |
| Out of VRAM | `--octree 256`, close other GPU apps, or one seed at a time. |
| Shape is broken | Other seeds (`--seed 7,42,99`), a cleaner crop, a front-3/4 view. Don't sculpt. |
| Head faces +Y after cleanup | Rerun cleanup with `FLIP = True` (the head detector looks for the higher end). |
| A real limb vanished in cleanup | It was a separate island smaller than `MIN_ISLAND`: lower it (e.g. `0.005`) or `0`. |
| Part reports 0 faces | The region missed the surface: re-measure on the grid, enlarge `radius`/box. |
| Part grabbed too much | Shrink the region, add `facing`, or list a smaller part before it. |
| `quad` mode decimated a part instead | QuadriFlow needs closed meshes; split parts are open. Use `quad` only on the body (`ONLY = ["<Name>"]`) before splitting, or use `decimate`. |
| Quad mode: counts didn't change | In the Blender UI QuadriFlow runs as a background job. Wait for it, then check again. |
| Export stopped by checks | Read the printed errors; usually a mesh is over 20k tris → `clean_topology.py`. |
| Model is tiny/huge in Studio | The FBX is exported at 1 BU = 1 stud. If your Studio import uses another unit, scale the model once in Studio, or set "Scale unit" in the import dialog. |
| Studs look stretched | Smaller `STUD_SIZE`; Hunyuan meshes have no UVs, so studs are projected per face direction. |
