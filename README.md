# Roblox Model Forge (Claude skill)

A Claude skill for Roblox creators. Give Claude a reference image of a character, creature, pet or prop, and it makes
a clean, low-poly Roblox model split into colourable parts (body, eyes, teeth, nose, claws…) in your own Blender,
then hands you one FBX for Roblox Studio and the colour palette.

> Fork of [claude-roblox-blender-skill-uiverse](https://github.com/VynoxGames/claude-roblox-blender-skill-uiverse)
> by **UIverse** (MIT). See [What changed in this fork](#what-changed-in-this-fork).

![Real result from the original UIverse version: AI shape before, finished Roblox model after](docs/img/before_after.jpg)
<sub>Images in this README come from the original UIverse project.</sub>

| Skill | What it makes |
|---|---|
| [`roblox-model-forge`](SKILL.md) | Reference image → low-poly Roblox model, one mesh per colourable part, one FBX + hex palette. |

## Contents

- [What you need](#what-you-need)
- [Install](#install)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [The steps](#the-steps)
- [Rules for a clean model](#rules-for-a-clean-model)
- [What changed in this fork](#what-changed-in-this-fork)
- [Safety](#safety)
- [FAQ](#faq)
- [Credits](#credits)

## What you need

- **Claude Code** (desktop app or CLI).
- **Blender 4.2 or newer** (free, blender.org).
- **A Blender connector for Claude**: the Blender MCP connector, or any add-on that runs Python sent from Claude.
- **Hunyuan3D-2 WinPortable** (YanWenKun build) with the `tencent/Hunyuan3D-2mini` weights: the free, local image-to-3D model.
- **An NVIDIA GPU with 8 GB+ VRAM.** One shape takes about 1–2 minutes on a 12 GB card.
- **Python 3 with Pillow** (`pip install pillow`) for the measuring grids and the palette.
- **Roblox Studio** to import and colour the result.

## Install

From the [claude-skills](https://github.com/rifqioe/claude-skills) plugin marketplace, in a normal terminal:

```bash
claude plugin marketplace add rifqioe/claude-skills
claude plugin install roblox-model-forge@claude-skills
```

Inside a Claude Code session the same works as `/plugin marketplace add rifqioe/claude-skills` and
`/plugin install roblox-model-forge@claude-skills`. In the Claude apps: Customize > Plugins > Add marketplace.
The [claude-skills README](https://github.com/rifqioe/claude-skills#install) has help for Windows PATH problems and updates.

Or by hand, as a personal skill:

```powershell
git clone https://github.com/rifqioe/roblox-model-forge.git "$HOME\.claude\skills\roblox-model-forge"
```

Then tell the skill where Hunyuan3D is: install it at `E:\AI\Hunyuan3D2_WinPortable`, or set the `HY3D_ROOT`
environment variable to your install folder. Restart Claude Code.

Check the Blender side works (no GPU or Hunyuan3D needed), from a clone of this repo:

```powershell
blender -b --factory-startup --python roblox-model-forge\scripts\selftest_blender.py -- "$env:TEMP\rmf_selftest"
```

It ends with `PASS` or `FAIL`.

## Quick start

1. Make a reference sheet of your character: front, side, back and 3/4 views plus a colour palette work best.
2. Open Blender and connect Claude to it.
3. Open Claude Code in an empty folder, drop in the reference sheet and say:

   ```
   Use the roblox-model-forge skill to make this into a Roblox model with separate parts for body, eyes, teeth, tongue, nose and claws.
   Use clean low-poly topology. Show me check renders before you export.
   ```

4. Claude generates the shape, cleans it, splits the parts, shows you renders, and exports `<Name>_Parts.fbx` and a palette.
5. In Roblox Studio: **File → Import 3D**, then run `apply_palette.luau` (or colour the parts by hand).

## How it works

![Pipeline: reference, AI shape, parts, clean topology](docs/img/pipeline.jpg)

```
reference image --> Hunyuan3D-2 (local, your GPU) --> raw 3D shape
                                                         |
Claude in your Blender:  clean up -> check -> measure -> parts -> topology -> FBX (one mesh per part) --> Roblox Studio
```

The **base 3D shape is made by Hunyuan3D**, an image-to-3D AI on your PC. **Claude does the rest in Blender**: orients,
scales and repairs the mesh, removes floating chips, splits the parts, rebuilds the topology, checks and exports it.

## The steps

| # | Step | Script |
|---|---|---|
| 1 | Pick the clearest single view and crop it | – |
| 2 | Generate the shape; try several seeds in one run | `hy3d_shape.py` |
| 3 | Clean up: own `COL_<Name>` collection, faces −Y, on the floor, scaled in studs, floaters removed | `blender_cleanup.py` |
| 4 | Check renders: front, back, left, right, 3/4, top, head, feet, each with a wireframe version | `render_check.py` |
| 5 | Measure: labelled stud grid on the renders | `grid_overlay.py` |
| 6 | Split into parts by measured sphere/box regions (with mirroring for pairs) | `split_parts.py` |
| 7 | Clean topology: planar (blocky), decimate (any) or quad (QuadriFlow, for rigging) | `clean_topology.py` |
| 8 | Check and export one FBX, one mesh per part, shared origin, 1 BU = 1 stud | `export_parts_fbx.py` |
| 9 | Palette as hex codes, then colour (and optionally stud) in Studio | `palette.py`, `apply_palette.luau`, `roblox_studs.luau` |

Every setting and a troubleshooting table: [`reference.md`](reference.md).
A worked example from the original project (reference, input crop and FBX) is in [`examples/voxel-bear`](examples/voxel-bear).

## Rules for a clean model

- **One clean view in, the whole sheet for checking.** Never feed a multi-view sheet to the AI.
- **Bad shape? Change the seed, not the sculpt.**
- **Small parts by position**, measured on the grid, never guessed.
- **Low poly for games.** Under 5k triangles for a pet or prop; never over 20k per mesh (Roblox's limit).
- **Check renders before export,** in part colours and with the wireframe.

## What changed in this fork

- **README matches the code.** The original README described a `blender-3d-uiverse` skill and scripts that weren't
  in the repository; the skill that was there was `blender-creature`. This fork documents what's actually included.
- **New pipeline steps**: check renders, measuring grid, part splitting, topology modes, multi-part export with checks,
  palette extraction, a Studio palette script, and a headless self-test.
- **Hardened scripts**: clear errors for a missing GLB, an empty import, no CUDA GPU or a wrong `HY3D_ROOT`; glTF
  parent transforms are kept; floating chips are removed; reruns don't leave orphan meshes; several seeds in one run;
  the stud script checks the selection and supports undo.
- **Docs**: commands for PowerShell, and a reference with every setting and a troubleshooting table.

## Safety

- Everything here is plain Python and Luau. Read the scripts before you run them, or ask Claude to explain them.
- The Blender scripts only work inside their own `COL_<Name>` collection; check renders use a temporary scene that
  is deleted afterwards.
- Hunyuan3D runs locally. These scripts don't upload your images or models anywhere.

## FAQ

**Is the 3D shape made by AI?** Yes, Hunyuan3D-2 makes the base shape. Claude does cleanup, parts, topology and export.

**Do I need an NVIDIA GPU?** For Hunyuan3D, yes (8 GB+ VRAM). The Blender steps run on any PC.

**Can I rig the result?** Use `MODE = "quad"` on the body before splitting parts, and check small parts afterwards.
Planar mode is for static or simply animated blocky models.

**Mac or Linux?** The Blender and Pillow scripts work everywhere. The Hunyuan3D portable build is Windows-only;
elsewhere install Hunyuan3D-2 yourself and point `HY3D_ROOT` at it.

**Can I use this for my own games and videos?** Yes, MIT license. Check Hunyuan3D's own license for commercial use.

## Credits

- Original skill and example: **UIverse** — [repository](https://github.com/VynoxGames/claude-roblox-blender-skill-uiverse),
  [video walkthrough](https://youtu.be/eLCYdZWx4oY), [Discord](https://discord.com/invite/FtJFz6UGQX)
- Image-to-3D: [Hunyuan3D-2](https://github.com/Tencent/Hunyuan3D-2) by Tencent (Tencent Hunyuan Community License;
  check it before commercial use)
- [Blender](https://www.blender.org) and its built-in QuadriFlow remesher
- Portable Hunyuan3D build: YanWenKun

License: [MIT](LICENSE)
