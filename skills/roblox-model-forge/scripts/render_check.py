# Runs INSIDE Blender. Renders check images of everything in COL_<NAME> with Workbench (fast, works headless).
#   NAME = "Bear"           (required)
#   OUT = r"...\checks"     (required) output folder
#   RES = 1024              image size in pixels (square)
#   WIRE = True             also render a copy with the wireframe drawn on top (<view>_wire.png)
#   VIEWS = None            subset, e.g. ["front", "left"]; None = all of: front back left right three_q top
#   CLOSEUPS = {"head": ("front", 0.55, 1.0), "feet": ("front", 0.0, 0.3)}
#                           name -> (view, low, high): frames only the vertices between those height fractions
# All cameras are orthographic and axis-true, so the images double as measuring views: views.json records how pixels
# map to studs, and grid_overlay.py draws a labelled coordinate grid on them.
# Works in a temporary scene that is deleted afterwards: the user's scene, cameras and render settings are untouched.
import bpy, json, math, os, mathutils

g = globals()
NAME = g["NAME"]; OUT = g["OUT"]; RES = int(g.get("RES", 1024)); WIRE = bool(g.get("WIRE", True))
VIEWS = g.get("VIEWS"); CLOSEUPS = g.get("CLOSEUPS", {"head": ("front", 0.55, 1.0), "feet": ("front", 0.0, 0.3)})
col = bpy.data.collections.get("COL_" + NAME)
if col is None: raise RuntimeError(f"collection COL_{NAME} not found; run blender_cleanup.py first")
objs = [o for o in col.all_objects if o.type == "MESH" and not o.hide_render]
if not objs: raise RuntimeError(f"COL_{NAME} has no visible meshes")
os.makedirs(OUT, exist_ok=True)

V = mathutils.Vector
# view name -> (direction from the model towards the camera, camera up)
ALL = {
    "front":   (V((0, -1, 0)), V((0, 0, 1))),
    "back":    (V((0, 1, 0)), V((0, 0, 1))),
    "left":    (V((1, 0, 0)), V((0, 0, 1))),    # camera at +X: the model's own left side (it faces -Y)
    "right":   (V((-1, 0, 0)), V((0, 0, 1))),   # camera at -X: the model's own right side
    "three_q": (V((0.7, -1, 0.45)).normalized(), V((0, 0, 1))),
    "top":     (V((0, 0, 1)), V((0, 1, 0))),
}
views = {k: ALL[k] for k in (VIEWS or ALL)}

deps = bpy.context.evaluated_depsgraph_get()
pts = []
for o in objs:
    ev = o.evaluated_get(deps)
    m = ev.to_mesh()
    pts += [o.matrix_world @ v.co for v in m.vertices]
    ev.to_mesh_clear()
zmin = min(p.z for p in pts); zmax = max(p.z for p in pts); height = zmax - zmin
if len(pts) > 60000: pts_s = pts[::len(pts) // 60000 + 1]
else: pts_s = pts

scene = bpy.data.scenes.new("RMF_Check")
created = []
try:
    scene.collection.children.link(col)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = RES
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    sh = scene.display.shading
    sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True; sh.show_object_outline = True
    world = bpy.data.worlds.new("RMF_CheckWorld"); world.color = (0.16, 0.17, 0.19); scene.world = world
    created.append(world)
    cam_data = bpy.data.cameras.new("RMF_Cam"); cam_data.type = "ORTHO"
    cam = bpy.data.objects.new("RMF_Cam", cam_data); scene.collection.objects.link(cam); scene.camera = cam
    created += [cam, cam_data]

    wire_objs = []
    if WIRE:
        wmat = bpy.data.materials.new("RMF_Wire"); wmat.diffuse_color = (0.02, 0.02, 0.02, 1); created.append(wmat)
        for o in objs:
            w = bpy.data.objects.new(o.name + "_rmfwire", o.data); w.matrix_world = o.matrix_world
            mod = w.modifiers.new("W", "WIREFRAME"); mod.thickness = max(height, 1e-3) * 0.0025
            mod.use_replace = True; mod.use_even_offset = True; mod.offset = 1.0  # sit on top of the surface
            for slot in w.material_slots:  # object-level override: the shared mesh keeps its own materials
                slot.link = "OBJECT"; slot.material = wmat
            scene.collection.objects.link(w); w.hide_render = True
            wire_objs.append(w)

    def frame(direction, up, sample):
        right = up.cross(direction).normalized(); up2 = direction.cross(right).normalized()
        us = [p.dot(right) for p in sample]; vs = [p.dot(up2) for p in sample]; ds = [p.dot(direction) for p in sample]
        cu, cv = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
        scale = max(max(us) - min(us), max(vs) - min(vs)) * 1.12 + 1e-3
        center = right * cu + up2 * cv + direction * (sum(ds) / len(ds))
        cam.location = center + direction * (max(ds) - min(ds) + scale + 10)
        cam.rotation_euler = mathutils.Matrix((right, up2, direction)).transposed().to_euler()
        cam_data.ortho_scale = scale; cam_data.clip_end = (max(ds) - min(ds) + scale + 10) * 2 + 100
        return {"right": list(right), "up": list(up2), "center_u": cu, "center_v": cv, "scale": scale, "res": RES}

    def render(path):
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=scene.name)

    shots = {}
    jobs = [(k, d, u, pts_s) for k, (d, u) in views.items()]
    for cname, (view, lo, hi) in (CLOSEUPS or {}).items():
        sub = [p for p in pts_s if zmin + lo * height <= p.z <= zmin + hi * height]
        if sub: jobs.append((cname, ALL[view][0], ALL[view][1], sub))
    for key, direction, up, sample in jobs:
        info = frame(direction, up, sample)
        path = os.path.join(OUT, key + ".png"); render(path); info["file"] = path
        if WIRE:
            for w in wire_objs: w.hide_render = False
            render(os.path.join(OUT, key + "_wire.png")); info["wire_file"] = os.path.join(OUT, key + "_wire.png")
            for w in wire_objs: w.hide_render = True
        shots[key] = info
    with open(os.path.join(OUT, "views.json"), "w", encoding="utf-8") as f:
        json.dump({"name": NAME, "units": "studs", "views": shots}, f, indent=1)
    print(f"rendered {len(shots)} view(s) to {OUT}: {', '.join(shots)}")
finally:
    for w in [o for o in scene.collection.objects if o.name.endswith("_rmfwire")]:
        bpy.data.objects.remove(w, do_unlink=True)
    bpy.data.scenes.remove(scene)
    for d in created:
        try:
            if isinstance(d, bpy.types.Object): bpy.data.objects.remove(d, do_unlink=True)
            elif isinstance(d, bpy.types.Camera): bpy.data.cameras.remove(d)
            elif isinstance(d, bpy.types.World): bpy.data.worlds.remove(d)
            elif isinstance(d, bpy.types.Material): bpy.data.materials.remove(d)
        except ReferenceError:
            pass
