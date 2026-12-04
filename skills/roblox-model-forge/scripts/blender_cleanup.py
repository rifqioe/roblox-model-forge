# Runs INSIDE Blender (MCP execute tool, or exec from another script). Set these globals before exec:
#   GLB = r"...glb"      (required) the Hunyuan3D output
#   NAME = "Bear"        object + collection name (COL_<NAME>)
#   HEIGHT = 6.0         final height in studs (1 Blender unit = 1 stud)
#   TRIS = 15000         triangle budget (Roblox max is 20k per mesh)
#   FLIP = False         True if the head ends up facing +Y
#   MIN_ISLAND = 0.02    drop loose pieces smaller than this share of the biggest piece's vertices (0 = keep all)
#   OFFSET_X = 0.0       place the result sideways, e.g. to compare seeds next to each other
# Imports the mesh into its own collection, faces it to -Y, sits it on the floor, scales it, removes floating chips,
# fixes normals, decimates to budget, smooth shades it and gives it a clay material. Touches nothing outside COL_<NAME>.
import bpy, bmesh, math, os, mathutils

g = globals()
GLB = g.get("GLB")
NAME = g.get("NAME", "Model"); HEIGHT = float(g.get("HEIGHT", 6.0)); TRIS = int(g.get("TRIS", 15000))
FLIP = bool(g.get("FLIP", False)); OFFSET_X = float(g.get("OFFSET_X", 0.0)); MIN_ISLAND = float(g.get("MIN_ISLAND", 0.02))
if not GLB or not os.path.isfile(GLB):
    raise FileNotFoundError(f"GLB not found: {GLB!r}. Set GLB = r'<path>.glb' before running.")
if HEIGHT <= 0 or TRIS < 100:
    raise ValueError("HEIGHT must be > 0 and TRIS >= 100")

if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

# --- own collection, emptied from any earlier run (mesh data too, so reruns don't pile up orphans)
col = bpy.data.collections.get("COL_" + NAME) or bpy.data.collections.new("COL_" + NAME)
if col.name not in bpy.context.scene.collection.children:
    bpy.context.scene.collection.children.link(col)
for o in list(col.objects):
    data = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    if data is not None and data.users == 0 and isinstance(data, bpy.types.Mesh):
        bpy.data.meshes.remove(data)

# --- import
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=GLB)
new = [o for o in bpy.data.objects if o not in before]
meshes = [o for o in new if o.type == "MESH"]
if not meshes:
    for o in new: bpy.data.objects.remove(o, do_unlink=True)
    raise RuntimeError(f"{GLB} contains no mesh")
for o in new:
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o)
# un-parent while keeping the world transform (glTF roots can carry rotation/scale)
for o in meshes:
    mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
for o in bpy.context.view_layer.objects: o.select_set(False)
for o in meshes: o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1: bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
for o in new:
    if o is not ob and o.name in bpy.data.objects: bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
ob.name = NAME; ob.data.name = NAME
me = ob.data

# --- remove floating chips: keep islands with at least MIN_ISLAND of the biggest island's vertices
bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
removed_islands = 0
if MIN_ISLAND > 0:
    bm.verts.index_update(); bm.verts.ensure_lookup_table()
    seen, islands = set(), []
    for v in bm.verts:
        if v.index in seen: continue
        stack, island = [v], []
        seen.add(v.index)
        while stack:
            cur = stack.pop(); island.append(cur)
            for e in cur.link_edges:
                w = e.other_vert(cur)
                if w.index not in seen: seen.add(w.index); stack.append(w)
        islands.append(island)
    biggest = max(len(i) for i in islands)
    drop = [v for i in islands if len(i) < MIN_ISLAND * biggest for v in i]
    removed_islands = sum(1 for i in islands if len(i) < MIN_ISLAND * biggest)
    if drop: bmesh.ops.delete(bm, geom=drop, context="VERTS")
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me); bm.free()
if not me.vertices:
    raise RuntimeError("mesh is empty after cleanup; lower MIN_ISLAND")

# --- orient: long horizontal axis -> Y, head (the end with the most high geometry) -> -Y
v = [p.co.copy() for p in me.vertices]
xs = [p.x for p in v]; ys = [p.y for p in v]
if (max(xs) - min(xs)) > (max(ys) - min(ys)):
    me.transform(mathutils.Matrix.Rotation(math.radians(90), 4, "Z")); v = [p.co.copy() for p in me.vertices]
zs = [p.z for p in v]; ztop = min(zs) + 0.7 * (max(zs) - min(zs)); ymid = sum(p.y for p in v) / len(v)
neg = sum(1 for p in v if p.z > ztop and p.y < ymid); pos = sum(1 for p in v if p.z > ztop and p.y > ymid)
if (pos > neg) != FLIP: me.transform(mathutils.Matrix.Rotation(math.pi, 4, "Z"))

# --- scale + floor + centre (origin = floor centre)
v = [p.co for p in me.vertices]
mn = mathutils.Vector((min(p.x for p in v), min(p.y for p in v), min(p.z for p in v)))
mx = mathutils.Vector((max(p.x for p in v), max(p.y for p in v), max(p.z for p in v)))
if mx.z - mn.z < 1e-9: raise RuntimeError("mesh has no height")
me.transform(mathutils.Matrix.Translation((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z)))
me.transform(mathutils.Matrix.Scale(HEIGHT / (mx.z - mn.z), 4))
ob.location = (OFFSET_X, 0, 0)

# --- decimate to the Roblox budget
for o in bpy.context.view_layer.objects: o.select_set(False)
ob.select_set(True); bpy.context.view_layer.objects.active = ob
tris = sum(len(p.vertices) - 2 for p in me.polygons)
if tris > TRIS:
    d = ob.modifiers.new("Decimate", "DECIMATE"); d.ratio = TRIS / tris
    bpy.ops.object.modifier_apply(modifier=d.name)

# --- smooth shading with sharp edges baked into the mesh (no modifier left behind for export)
bpy.ops.object.shade_smooth()
try:
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))  # Blender 4.1+
except (AttributeError, RuntimeError, TypeError):
    try: bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
    except Exception: pass

mat = bpy.data.materials.get("Clay") or bpy.data.materials.new("Clay")
mat.diffuse_color = (0.8, 0.8, 0.8, 1)
me.materials.clear(); me.materials.append(mat)
tris = sum(len(p.vertices) - 2 for p in me.polygons)
print(f"{NAME}: {tris} tris, dims {tuple(round(d, 2) for d in ob.dimensions)} studs, "
      f"removed {removed_islands} floating piece(s)")
