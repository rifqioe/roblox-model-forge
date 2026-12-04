"""Pull the main colours out of a reference image, as hex codes for Roblox Studio. Any Python 3 with Pillow:

  python palette.py <image> [--colors 8] [--box x0,y0,x1,y1] [--out palette.png]

Best input: the *_nobg.png that hy3d_shape.py writes (background already transparent). On an image without
transparency, the colour of the image border is treated as background and skipped.
--box limits the sample to one area in pixels (e.g. just the palette strip of a reference sheet, or just the body),
so rim light and highlights elsewhere can't sneak in as colours.
Prints the colours (most common first) and writes a swatch image with the hex codes on it."""
import argparse, json, os
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("image")
ap.add_argument("--colors", type=int, default=8)
ap.add_argument("--box", default="")
ap.add_argument("--out", default="")
ap.add_argument("--bg-tol", type=float, default=45, help="how close (RGB distance) to the border colours counts as background")
ap.add_argument("--min-share", type=float, default=0.01, help="drop colours covering less than this share")
a = ap.parse_args()

img = Image.open(a.image).convert("RGBA")
if a.box:
    img = img.crop(tuple(int(v) for v in a.box.split(",")))
img.thumbnail((256, 256))
px = list(img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata())
opaque = [p[:3] for p in px if p[3] > 200]
if len(opaque) < 0.95 * len(px):
    sample = opaque  # transparency present: it is the background
else:
    w, h = img.size
    border = [img.getpixel((x, y))[:3] for x in range(w) for y in (0, h - 1)] + \
             [img.getpixel((x, y))[:3] for y in range(h) for x in (0, w - 1)]
    # backgrounds are often gradients or vignettes: take the border's main colours and drop pixels near any of them
    bstrip = Image.new("RGB", (len(border), 1)); bstrip.putdata(border)
    bq = bstrip.quantize(colors=6, method=Image.Quantize.MEDIANCUT); bpal = bq.getpalette()
    bgs = [tuple(bpal[3 * i:3 * i + 3]) for n, i in bq.getcolors() if n > 0.05 * len(border)]
    sample = [p for p in opaque if all(sum((p[i] - c[i]) ** 2 for i in range(3)) > a.bg_tol ** 2 for c in bgs)]
if not sample:
    raise SystemExit("no foreground pixels found; try --box")

strip = Image.new("RGB", (len(sample), 1)); strip.putdata(sample)
q = strip.quantize(colors=max(2, a.colors), method=Image.Quantize.MEDIANCUT)
pal = q.getpalette()
counts = sorted(q.getcolors(), reverse=True)
colors = []
for n, i in counts:
    share = n / len(sample)
    if share < a.min_share: continue
    r, g, b = pal[3 * i:3 * i + 3]
    colors.append({"hex": f"#{r:02x}{g:02x}{b:02x}", "share": round(share, 3)})

for c in colors: print(f"{c['hex']}  {c['share'] * 100:5.1f}%")
out = a.out or os.path.splitext(a.image)[0] + "_palette.png"
sw = Image.new("RGB", (120 * len(colors), 140), "white"); d = ImageDraw.Draw(sw)
try: font = ImageFont.truetype("arial.ttf", 16)
except OSError: font = ImageFont.load_default()
for k, c in enumerate(colors):
    d.rectangle([120 * k, 0, 120 * k + 119, 100], fill=c["hex"])
    d.text((120 * k + 8, 110), c["hex"], fill="black", font=font)
sw.save(out)
with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f: json.dump(colors, f, indent=1)
print("wrote", out)
