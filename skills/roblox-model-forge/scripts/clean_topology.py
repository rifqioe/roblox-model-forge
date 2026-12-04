# Runs INSIDE Blender. Rebuilds the topology of every mesh in COL_<NAME> for a game-ready model.
#   NAME = "Bear"         (required)
#   MODE = "planar"       "planar"   merge near-flat faces into big ones (blocky / voxel / low-poly styles)
#                         "decimate" collapse to a triangle budget (any style, keeps the silhouette)
#                         "quad"     QuadriFlow remesh to clean quads (smooth characters you will rig)
#   ANGLE = 5.0           planar: faces within this many degrees of each other are merged
#   TRIS = 5000           decimate: budget for the whole model, shared by part size;  quad: target faces per mesh
#   ONLY = None           list of object names to process; None = all meshes in the collection
#   TRIANGULATE = True    planar: triangulate the merged faces afterwards so Roblox imports exactly what you see
# Part borders are kept: every part is its own object, and open borders are never dissolved.
# QuadriFlow needs a closed (manifold) mesh; split parts are open, so a part QuadriFlow refuses falls back to decimate.
import bpy, bmesh, math

g = globals()
NAME = g["NAME"]; MODE = g.get("MODE", "planar"); ANGLE = float(g.get("ANGLE", 5.0))
TRIS = int(g.get("TRIS", 5000)); ONLY = g.get("ONLY"); TRIANGULATE = bool(g.get("TRIANGULATE", True))
if MODE not in ("planar", "decimate", "quad"): raise ValueError("MODE must be planar, decimate or quad")
col = bpy.data.collections.get("COL_" + NAME)
if col is None: raise RuntimeError(f"collection COL_{NAME} not found")
objs = [o for o in col.objects if o.type == "MESH" and (not ONLY or o.name in ONLY)]
if not objs: raise RuntimeError("no meshes to process")
if bpy.context.object and bpy.context.object.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")

tri_count = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)


def activate(o):
    for x in bpy.context.view_layer.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o


def decimate(o, target):
    t = tri_count(o)
    if t > target:
        activate(o); d = o.modifiers.new("RMF_Decimate", "DECIMATE"); d.ratio = max(target / t, 0.001)
        bpy.ops.object.modifier_apply(modifier=d.name)


before = {o.name: tri_count(o) for o in objs}
total_before = sum(before.values()) or 1
notes = []
quad_started = []
for o in objs:
    if MODE == "planar":
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(ANGLE), use_dissolve_boundaries=False,
                                 verts=bm.verts, edges=bm.edges, delimit={"NORMAL", "MATERIAL"})
        if TRIANGULATE:
            bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data); bm.free()
    elif MODE == "decimate":
        decimate(o, max(12, int(TRIS * before[o.name] / total_before)))
    else:  # quad
        bm = bmesh.new(); bm.from_mesh(o.data)
        manifold = all(e.is_manifold for e in bm.edges); bm.free()
        if not manifold:
            notes.append(f"{o.name}: open/non-manifold mesh, QuadriFlow can't remesh it, decimated instead")
            decimate(o, max(12, int(TRIS * before[o.name] / total_before)))
        else:
            activate(o)
            try:
                bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=TRIS, use_mesh_symmetry=False,
                                                 use_preserve_sharp=True, use_preserve_boundary=True)
                quad_started.append(o.name)
            except RuntimeError as e:
                notes.append(f"{o.name}: QuadriFlow error ({str(e).strip()[:100]}), decimated instead")
                decimate(o, max(12, int(TRIS * before[o.name] / total_before)))
    activate(o); bpy.ops.object.shade_smooth()
    try: bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30 if MODE != "planar" else 1))
    except Exception: pass

print(f"topology ({MODE}):")
for o in objs:
    t = tri_count(o)
    flag = "  <-- over Roblox's 20k per-mesh limit" if t > 20000 else ""
    print(f"  {o.name}: {before[o.name]} -> {t} tris, {len(o.data.polygons)} faces{flag}")
print(f"  total: {total_before} -> {sum(tri_count(o) for o in objs)} tris")
for n in notes: print("  note:", n)
if quad_started and not bpy.app.background:
    print("  note: QuadriFlow runs as a background job in the Blender UI. Wait for the progress bar to finish,")
    print("        then rerun this script with MODE='decimate', TRIS=10**9 (a no-op) to print the final counts:",
          ", ".join(quad_started))
