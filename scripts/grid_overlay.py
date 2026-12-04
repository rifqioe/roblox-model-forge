"""Draw a labelled stud grid on the renders from render_check.py, so positions can be read off the image.
Runs with any Python 3 that has Pillow (not inside Blender):

  python grid_overlay.py <checks>/views.json [--views front,head] [--step 0.25] [--major 4]

Writes <view>_grid.png next to each render. Lines every --step studs, labels every --major lines.
Labels give the world coordinate on that axis, e.g. "x=0.75" or "z=4.5", in studs, with the origin at the
floor centre of the model. Read a feature's position from the grid, then use it in split_parts.py."""
import argparse, json, os
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("views_json")
ap.add_argument("--views", default="", help="comma list of view names; default all")
ap.add_argument("--step", type=float, default=0.0, help="grid spacing in studs; default picks a round number")
ap.add_argument("--major", type=int, default=4, help="label every Nth line")
ap.add_argument("--wire", action="store_true", help="draw on the *_wire.png renders instead")
a = ap.parse_args()

data = json.load(open(a.views_json, encoding="utf-8"))
wanted = [v for v in a.views.split(",") if v] or list(data["views"])
try:
    font = ImageFont.truetype("arial.ttf", 14)
except OSError:
    font = ImageFont.load_default()


def axis_name(vec):
    i = max(range(3), key=lambda k: abs(vec[k]))
    return ("x", "y", "z")[i] if abs(vec[i]) > 0.999 else None


def nice_step(span):
    raw = span / 24
    for s in (0.05, 0.1, 0.125, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20, 25, 50):
        if s >= raw: return s
    return 100.0


for key in wanted:
    if key not in data["views"]:
        print("skip unknown view", key); continue
    v = data["views"][key]
    src = v.get("wire_file") if a.wire and v.get("wire_file") else v["file"]
    img = Image.open(src).convert("RGB"); W, H = img.size
    d = ImageDraw.Draw(img, "RGBA")
    scale, cu, cv = v["scale"], v["center_u"], v["center_v"]
    px_per = W / scale
    step = a.step or nice_step(scale)
    an_u, an_v = axis_name(v["right"]), axis_name(v["up"])
    sign_u = 1 if an_u and v["right"]["xyz".index(an_u)] > 0 else -1
    sign_v = 1 if an_v and v["up"]["xyz".index(an_v)] > 0 else -1
    # vertical lines: constant u. u (along camera right) = cu + (px - W/2) / px_per
    u0, u1 = cu - scale / 2, cu + scale / 2
    k = int(u0 // step)
    while k * step <= u1:
        u = k * step; px = W / 2 + (u - cu) * px_per
        major = k % a.major == 0
        d.line([(px, 0), (px, H)], fill=(255, 210, 0, 170 if major else 60), width=2 if major else 1)
        if major and an_u:
            d.text((px + 3, H - 20), f"{an_u}={u * sign_u:g}", fill=(255, 230, 90), font=font)
        k += 1
    v0, v1 = cv - scale / 2, cv + scale / 2
    k = int(v0 // step)
    while k * step <= v1:
        vv = k * step; py = H / 2 - (vv - cv) * px_per
        major = k % a.major == 0
        d.line([(0, py), (W, py)], fill=(0, 220, 255, 170 if major else 60), width=2 if major else 1)
        if major and an_v:
            d.text((4, py - 17), f"{an_v}={vv * sign_v:g}", fill=(120, 235, 255), font=font)
        k += 1
    note = f"{key}  grid {step:g} studs" + ("" if an_u and an_v else "  (angled view: grid is in camera units)")
    d.rectangle([0, 0, W, 22], fill=(0, 0, 0, 160)); d.text((6, 3), note, fill=(255, 255, 255), font=font)
    out = os.path.splitext(src)[0] + "_grid.png"
    img.save(out); print("wrote", out)
