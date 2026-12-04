# Runs INSIDE Blender. Splits the cleaned model NAME into separately colourable parts (eyes, teeth, claws...).
#   NAME = "Bear"      (required) the object made by blender_cleanup.py; the leftover faces stay in it as the body
#   PARTS = [ ... ]    (required) list of regions, claimed in order (a face goes to the first part that wants it):
#     {"name": "Eye",   "sphere": (x, y, z), "radius": 0.3, "mirror_x": True, "color": "#1b1b1b"}
#     {"name": "Claws", "box": ((x0, y0, z0), (x1, y1, z1)), "mirror_x": True}
#     {"name": "Belly", "box": (...), "facing": (0, -1, 0), "min_dot": 0.3}   # only faces pointing that way
#   Coordinates are world studs, as read from the grid_overlay.py images. mirror_x also takes the region mirrored
#   across x = model centre, so one entry covers both eyes.
#   RESET = True       first merge any earlier NAME_* parts back into NAME, so you can tweak PARTS and rerun
# Each part becomes its own object NAME_<part> with the same origin as the body and a material named after the part.
import bpy, bmesh, mathutils

g = globals()
NAME = g["NAME"]; PARTS = g["PARTS"]; RESET = bool(g.get("RESET", True))
ob = bpy.data.objects.get(NAME)
if ob is None or ob.type != "MESH": raise RuntimeError(f"mesh object {NAME!r} not found")
col = bpy.data.collections.get("COL_" + NAME) or ob.users_collection[0]
if bpy.context.object and bpy.context.object.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")

AUTO_COLORS = ["#e8e8e8", "#1b1b1b", "#d9534f", "#f0ad4e", "#5bc0de", "#5cb85c", "#9b59b6", "#8d6e63"]


def hex_rgba(h):
    h = h.lstrip("#"); r, g_, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4  # sRGB -> linear for Blender
    return (lin(r), lin(g_), lin(b), 1.0)


def select_only(objs, active):
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = active


# --- RESET: join earlier parts back into the body
if RESET:
    old = [o for o in col.objects if o.type == "MESH" and o.name.startswith(NAME + "_")]
    if old:
        select_only(old + [ob], ob); bpy.ops.object.join()
        bm = bmesh.new(); bm.from_mesh(ob.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bm.to_mesh(ob.data); bm.free()
        print(f"merged {len(old)} earlier part(s) back into {NAME}")

cx = ob.matrix_world.translation.x  # model centre line (blender_cleanup centres the mesh on its origin)
mw = ob.matrix_world


def inside(p, part):
    """p is a world-space point."""
    pts = [p]
    if part.get("mirror_x"): pts.append(mathutils.Vector((2 * cx - p.x, p.y, p.z)))
    for q in pts:
        if "sphere" in part:
            if (q - mathutils.Vector(part["sphere"])).length <= part["radius"]: return True
        elif "box" in part:
            lo, hi = part["box"]
            if all(min(lo[i], hi[i]) <= q[i] <= max(lo[i], hi[i]) for i in range(3)): return True
        else:
            raise ValueError(f"part {part.get('name')!r} needs 'sphere'+'radius' or 'box'")
    return False


bm = bmesh.new(); bm.from_mesh(ob.data); bm.faces.index_update(); bm.faces.ensure_lookup_table()
nmat = mw.to_3x3().inverted_safe().transposed()
claimed = {}
for idx, part in enumerate(PARTS):
    if "name" not in part: raise ValueError(f"PARTS[{idx}] has no name")
    facing = mathutils.Vector(part["facing"]).normalized() if part.get("facing") else None
    min_dot = float(part.get("min_dot", 0.3))
    faces = []
    for f in bm.faces:
        if f.index in claimed: continue
        if not inside(mw @ f.calc_center_median(), part): continue
        if facing is not None:
            n = (nmat @ f.normal).normalized()
            ok = n.dot(facing) >= min_dot
            if not ok and part.get("mirror_x"):  # the mirrored side may face the mirrored direction
                ok = mathutils.Vector((-n.x, n.y, n.z)).dot(facing) >= min_dot
            if not ok: continue
        faces.append(f.index)
    for i in faces: claimed[i] = part["name"]
    part["_faces"] = faces

total = len(bm.faces)
report = []
body_mat = ob.data.materials[0] if ob.data.materials else None
for idx, part in enumerate(PARTS):
    keep = set(part["_faces"])
    if not keep:
        report.append(f"  {part['name']}: 0 faces  <-- region missed the mesh, check the coordinates"); continue
    pbm = bm.copy(); pbm.faces.index_update()
    bmesh.ops.delete(pbm, geom=[f for f in pbm.faces if f.index not in keep], context="FACES")
    me = bpy.data.meshes.new(f"{NAME}_{part['name']}"); pbm.to_mesh(me); pbm.free()
    for p in me.polygons: p.material_index = 0
    po = bpy.data.objects.new(f"{NAME}_{part['name']}", me); po.matrix_world = mw.copy()
    col.objects.link(po)
    mat = bpy.data.materials.get("RMF_" + part["name"]) or bpy.data.materials.new("RMF_" + part["name"])
    mat.diffuse_color = hex_rgba(part.get("color") or AUTO_COLORS[(idx + 1) % len(AUTO_COLORS)])
    me.materials.clear(); me.materials.append(mat)
    report.append(f"  {part['name']}: {len(keep)} faces")

bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in claimed], context="FACES")
bm.to_mesh(ob.data); bm.free()
bmat = bpy.data.materials.get("RMF_Body") or bpy.data.materials.new("RMF_Body")
if body_mat is None or body_mat.name == "Clay": bmat.diffuse_color = hex_rgba(AUTO_COLORS[0])
else: bmat = body_mat
ob.data.materials.clear(); ob.data.materials.append(bmat)
for p in ob.data.polygons: p.material_index = 0
print(f"split {NAME}: {total} faces -> body {total - len(claimed)}\n" + "\n".join(report))
