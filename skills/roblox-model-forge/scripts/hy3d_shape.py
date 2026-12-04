"""Image -> 3D shape with local Hunyuan3D-2 (mini-turbo). Run it with the WinPortable python:

  <HY3D_ROOT>\\python_standalone\\python.exe -s hy3d_shape.py input.png out.glb [options]

Options:
  --seed 1234        one seed, or several: --seed 1234,7,42 (the model loads once; each seed writes out_s<seed>.glb)
  --steps 30         diffusion steps
  --octree 380       mesh resolution (256 faster, 512 sharper)
  --guidance 5.0     guidance scale
  --faces 40000      face budget after cleanup
  --keep-bg          skip background removal (use when the input already has a transparent background)

Removes the background, generates the mesh, removes floaters and degenerate faces, then reduces faces.
Exit codes: 0 ok, 2 bad input, 3 no CUDA GPU, 4 Hunyuan3D not found."""
import argparse, os, sys, time

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("image"); ap.add_argument("out")
ap.add_argument("--steps", type=int, default=30)
ap.add_argument("--octree", type=int, default=380)
ap.add_argument("--guidance", type=float, default=5.0)
ap.add_argument("--seed", default="1234")
ap.add_argument("--faces", type=int, default=40000)
ap.add_argument("--keep-bg", action="store_true")
ap.add_argument("--subfolder", default="hunyuan3d-dit-v2-mini-turbo")
ap.add_argument("--model", default="tencent/Hunyuan3D-2mini")
a = ap.parse_args()


def fail(code, msg):
    print("ERROR:", msg, flush=True)
    sys.exit(code)


try:
    seeds = [int(s) for s in str(a.seed).split(",") if s.strip()]
except ValueError:
    fail(2, f"--seed must be a number or a comma list of numbers, got {a.seed!r}")
if not seeds:
    fail(2, "no seed given")
if not os.path.isfile(a.image):
    fail(2, f"input image not found: {a.image}")
if not a.out.lower().endswith(".glb"):
    fail(2, "output path must end in .glb")
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)

root = os.environ.get("HY3D_ROOT", r"E:\AI\Hunyuan3D2_WinPortable")
code_dir = os.path.join(root, "Hunyuan3D-2")
if not os.path.isdir(code_dir):
    fail(4, f"Hunyuan3D-2 not found at {code_dir}. Set HY3D_ROOT to your Hunyuan3D2_WinPortable folder.")
os.environ.setdefault("HF_HUB_CACHE", os.path.join(root, "HuggingFaceHub"))
os.environ.setdefault("HY3DGEN_MODELS", os.path.join(root, "HuggingFaceHub"))
sys.path.insert(0, code_dir)

import torch  # noqa: E402
from PIL import Image  # noqa: E402

if not torch.cuda.is_available():
    fail(3, "no CUDA GPU visible to PyTorch. Hunyuan3D-2 needs an NVIDIA GPU with 8 GB+ VRAM.")
print(f"GPU: {torch.cuda.get_device_name(0)}, "
      f"{torch.cuda.get_device_properties(0).total_memory / 2**30:.1f} GB", flush=True)

from hy3dgen.rembg import BackgroundRemover  # noqa: E402
from hy3dgen.shapegen import (Hunyuan3DDiTFlowMatchingPipeline, FloaterRemover,  # noqa: E402
                              DegenerateFaceRemover, FaceReducer)

t0 = time.time()
base = os.path.splitext(a.out)[0]
img = Image.open(a.image)
has_alpha = img.mode in ("RGBA", "LA") and img.getchannel("A").getextrema()[0] < 250
if a.keep_bg or has_alpha:
    print("[1/4] keeping the input background" + (" (image already has transparency)" if has_alpha else ""), flush=True)
    img = img.convert("RGBA")
else:
    print("[1/4] removing background", flush=True)
    img = BackgroundRemover()(img.convert("RGB"))
img.save(base + "_nobg.png")

print("[2/4] loading Hunyuan3D", a.model, a.subfolder, flush=True)
pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(a.model, subfolder=a.subfolder, use_safetensors=True, device="cuda")
try:
    pipe.enable_flashvdm(mc_algo="mc")
except Exception as e:  # older Hunyuan3D builds
    print("flashvdm off:", e, flush=True)

results = []
for i, seed in enumerate(seeds, 1):
    out = a.out if len(seeds) == 1 else f"{base}_s{seed}.glb"
    t = time.time()
    print(f"[3/4] generating shape (seed {seed}, {i}/{len(seeds)})", flush=True)
    mesh = pipe(image=img, num_inference_steps=a.steps, guidance_scale=a.guidance, octree_resolution=a.octree,
                num_chunks=20000, generator=torch.manual_seed(seed), output_type="trimesh")[0]
    print(f"[4/4] cleaning mesh (seed {seed})", flush=True)
    mesh = FloaterRemover()(mesh)
    mesh = DegenerateFaceRemover()(mesh)
    mesh = FaceReducer()(mesh, max_facenum=a.faces)
    mesh.export(out)
    results.append(out)
    print(f"done: {out}  faces={len(mesh.faces)}  watertight={mesh.is_watertight}  {time.time() - t:.0f}s", flush=True)
    torch.cuda.empty_cache()

print(f"all done in {time.time() - t0:.0f}s:", *results, sep="\n  ", flush=True)
