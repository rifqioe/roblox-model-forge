"""Self-test of the Blender half of the pipeline, no GPU or Hunyuan3D needed. Run it headless in a throwaway session:

  blender -b --factory-startup --python selftest_blender.py -- <empty output folder>

It builds a fake creature (body, head, ears, a floating chip), saves it as GLB, then runs blender_cleanup, render_check,
split_parts, clean_topology and export_parts_fbx on it, and checks each step's result. Ends with PASS or FAIL."""
import bpy, os, sys, json, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(args[0] if args else os.path.join(os.getcwd(), "rmf_selftest"))
os.makedirs(OUT, exist_ok=True)


def run(script, **params):
    print(f"\n== {script}  {params}")
    ns = dict(params, __name__="__main__", __file__=os.path.join(HERE, script))
    exec(compile(open(os.path.join(HERE, script), encoding="utf-8").read(), script, "exec"), ns)


def check(cond, msg):
    if not cond: raise AssertionError(msg)
    print("   ok:", msg)


try:
    # --- fake Hunyuan output, deliberately sideways (long axis X) with the head at +X, plus a floating chip
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0, 0, 1)); body = bpy.context.object
    body.scale = (1.6, 1.0, 0.9)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.7, location=(1.7, 0, 1.9))
    for x in (-0.3, 0.3):
        bpy.ops.mesh.primitive_cone_add(radius1=0.2, depth=0.5, location=(1.7, x, 2.7))
    for x, y in ((-1, -0.6), (-1, 0.6), (1, -0.6), (1, 0.6)):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=0.8, location=(x, y, 0.3))
    bpy.ops.mesh.primitive_cube_add(size=0.05, location=(-3, 0, 3))  # floating chip, must be removed
    bpy.ops.object.select_all(action="SELECT"); bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    glb = os.path.join(OUT, "Test_raw.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    check(os.path.isfile(glb), "fake GLB written")

    run("blender_cleanup.py", GLB=glb, NAME="Test", HEIGHT=6.0, TRIS=3000)
    ob = bpy.data.objects["Test"]
    check(abs(ob.dimensions.z - 6.0) < 0.01, f"height is 6 studs ({ob.dimensions.z:.3f})")
    check(ob.dimensions.y > ob.dimensions.x, "long axis turned to Y")
    zs = [v.co.z for v in ob.data.vertices]
    check(abs(min(zs)) < 1e-4, "sits on the floor")
    top = [v.co for v in ob.data.vertices if v.co.z > 4.0]
    check(sum(p.y for p in top) / len(top) < 0, "head faces -Y")
    check(ob.dimensions.y < 9.0, f"floating chip removed (length {ob.dimensions.y:.2f} studs, ~10.7 if kept)")
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    check(tris <= 3300, f"decimated to budget ({tris} tris)")

    run("render_check.py", NAME="Test", OUT=os.path.join(OUT, "checks"), RES=256, VIEWS=["front", "left", "three_q"])
    vj = json.load(open(os.path.join(OUT, "checks", "views.json")))
    for k in ("front", "left", "three_q", "head", "feet"):
        check(os.path.isfile(vj["views"][k]["file"]), f"render {k}.png")
    check(bpy.data.scenes.get("RMF_Check") is None, "temporary render scene removed")

    run("split_parts.py", NAME="Test", PARTS=[
        {"name": "Ears", "box": ((-1, -6, 5.0), (1, 0, 6.1))},
        {"name": "Feet", "box": ((-3, -6, -0.1), (3, 6, 0.6)), "color": "#333333"},
        {"name": "Nothing", "sphere": (50, 50, 50), "radius": 1},
    ])
    names = sorted(o.name for o in bpy.data.collections["COL_Test"].objects)
    check(names == ["Test", "Test_Ears", "Test_Feet"], f"parts made {names}")
    run("split_parts.py", NAME="Test", PARTS=[{"name": "Feet", "box": ((-3, -6, -0.1), (3, 6, 0.6))}])
    names = sorted(o.name for o in bpy.data.collections["COL_Test"].objects)
    check(names == ["Test", "Test_Feet"], f"RESET merges old parts before splitting again {names}")

    run("clean_topology.py", NAME="Test", MODE="decimate", TRIS=1500)
    total = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.collections["COL_Test"].objects)
    check(total <= 1700, f"decimate mode total {total} tris")
    run("clean_topology.py", NAME="Test", MODE="planar", ANGLE=5)

    run("export_parts_fbx.py", NAME="Test", OUT=os.path.join(OUT, "export"))
    check(os.path.isfile(os.path.join(OUT, "export", "Test_Parts.fbx")), "Test_Parts.fbx exported")
    rep = json.load(open(os.path.join(OUT, "export", "Test_report.json")))
    check(len(rep["parts"]) == 2 and not rep["errors"], "export report: 2 parts, no errors")
    print(f"\nPASS  (Blender {bpy.app.version_string}, output in {OUT})")
except Exception:
    traceback.print_exc()
    print(f"\nFAIL  (Blender {bpy.app.version_string})")
    sys.exit(1)
