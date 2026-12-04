# Runs INSIDE Blender. Checks, then exports every mesh in COL_<NAME> into one Roblox-ready FBX.
#   NAME = "Bear"         (required)
#   OUT = r"...\export"   (required) output folder
#   FORCE = False         export even if a check fails
# One mesh per part, all sharing the body's origin (floor centre), 1 Blender unit = 1 stud.
# Writes <NAME>_Parts.fbx (or <NAME>.fbx for a single mesh) and <NAME>_report.json.
import bpy, bmesh, json, os

g = globals(); NAME = g["NAME"]; OUT = g["OUT"]; FORCE = bool(g.get("FORCE", False))
col = bpy.data.collections.get("COL_" + NAME)
if col is None: raise RuntimeError(f"collection COL_{NAME} not found")
objs = [o for o in col.objects if o.type == "MESH" and not o.hide_get() and not o.hide_viewport]
if not objs: raise RuntimeError(f"COL_{NAME} has no visible meshes")
objs.sort(key=lambda o: (o.name != NAME, o.name))  # body first
if bpy.context.object and bpy.context.object.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
os.makedirs(OUT, exist_ok=True)

deps = bpy.context.evaluated_depsgraph_get()
errors, warnings, parts = [], [], []
for o in objs:
    ev = o.evaluated_get(deps); m = ev.to_mesh()
    tris = sum(len(p.vertices) - 2 for p in m.polygons)
    bm = bmesh.new(); bm.from_mesh(m)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free(); ev.to_mesh_clear()
    parts.append({"name": o.name, "tris": tris, "faces": len(o.data.polygons), "non_manifold_edges": non_manifold,
                  "dims_studs": [round(d, 3) for d in o.dimensions]})
    if tris == 0: errors.append(f"{o.name} is empty")
    if tris > 20000: errors.append(f"{o.name} has {tris} tris; Roblox allows 20,000 per mesh (run clean_topology.py)")
    if any(abs(s - 1) > 1e-4 for s in o.scale) or any(abs(r) > 1e-4 for r in o.rotation_euler):
        warnings.append(f"{o.name} has unapplied rotation/scale; parts may not line up in Studio")
    if (o.location - objs[0].location).length > 1e-4:
        warnings.append(f"{o.name} origin differs from {objs[0].name}; parts won't share one pivot")
    if max(o.dimensions) > 2048:
        errors.append(f"{o.name} is bigger than Roblox's 2048-stud MeshPart limit")
total = sum(p["tris"] for p in parts)
if total > 50000: warnings.append(f"{total} tris in total is heavy for one model; aim for under 10k for pets/props")

for p in parts: print(f"  {p['name']}: {p['tris']} tris, {p['non_manifold_edges']} open edges, {p['dims_studs']} studs")
for w in warnings: print("  warning:", w)
for e in errors: print("  ERROR:", e)
if errors and not FORCE:
    raise RuntimeError("export stopped by the checks above (set FORCE = True to export anyway)")

for o in bpy.context.view_layer.objects: o.select_set(False)
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
path = os.path.join(OUT, (NAME + "_Parts.fbx") if len(objs) > 1 else (NAME + ".fbx"))
bpy.ops.export_scene.fbx(filepath=path, use_selection=True,
                         global_scale=0.01, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",  # 1 BU = 1 stud
                         object_types={"MESH"}, mesh_smooth_type="FACE", use_mesh_modifiers=True,
                         add_leaf_bones=False, path_mode="COPY", embed_textures=True)
with open(os.path.join(OUT, NAME + "_report.json"), "w", encoding="utf-8") as f:
    json.dump({"file": path, "total_tris": total, "parts": parts, "warnings": warnings, "errors": errors}, f, indent=1)
print(f"exported {len(objs)} mesh(es), {total} tris -> {path}")
