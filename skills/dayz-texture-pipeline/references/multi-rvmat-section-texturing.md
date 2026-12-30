# Multi RVMAT Section Texturing

This reference is based on the DayZ model pipeline note `references/multi-rvmat-section-texturing.md` and expanded with official BI documentation, local research, and validation gates.

Choose the simplest way to separate the surfaces that need to vary. A named selection, a face material slot and a masked Multi shader solve different problems. A single part can use Multi; several parts can share one material.

## Technique choices

| Technique | Best use | Tradeoff |
| --- | --- | --- |
| One `.rvmat` per selection | Small props, clean material islands, independent swaps | Simple to debug. Measure exported sections and rendering cost rather than counting selections. |
| Multi shader | Large statics with tiled material families and RGB mask control | Requires a stage layout, mask and matching UV sets. |
| UV atlas bake | Fixed surfaces that fit one layout | Check texel density and independent tiling needs before baking. |
| One `.rvmat` per face material slot (added 2026-11-30) | A handful of distinct surfaces on one mesh (weapons, clothing, a building with body/doors/glass) | Each material is one more thing to draw: measured cost in `engine-visual-levers.md`, "What a material costs to draw". No UVSet1 and no mask to author. |

(added 2026-11-30) Vanilla splits a vehicle into one material per part, but that split does not replace Multi: the sedan body, hood, trunk and doors are each their own `Multi` rvmat (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:7`, `sedan_02_hood.rvmat:7`, `sedan_02_trunk.rvmat:7`, `sedan_02_door_fore.rvmat:7`), while its interior glass is `Super` (`glass_i.rvmat:7`). For a handful of surfaces, give each material slot its own `_co`/`_nohq`/`_smdi`/`_as` and `.rvmat` and skip Multi; the vanilla split shows per-part materials, not that every part avoids Multi. Check the inherited hidden selections before relying on per-face materials (see `config-and-damage.md` §Multi-material models): the vanilla M4A1 base declares `hiddenSelections[]={"camo"}` (`P:\DZ\weapons\firearms\m4\config.cpp:84-87`) while its subclass does not redeclare `hiddenSelections[]` and sets the texture and material arrays (`:220-227`), so the donor selection is still inherited.

The addon implements this route by creating one material per `(texture, rvmat)` and assigning it through `polygon.material_index`. Whether a given P3D really carries several slots, and which slot each face uses, is engine/model data that these text files do not show. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Prop variants: what actually needs a second material?

[DESIGN] For a row of painted lockers, write down **what must change independently**.
If only the doors change colour, start with a shared frame and a door colour swap.
Reuse the door's other maps only if UVs, relief and finish still match. If one
version has stamped ribs or bare metal instead of paint, give that surface its
own response; do not clone the frame. Use a Multi mask when the problem is
blending tiled surfaces *within* a part, not just because the prop has variants.

### Three offline checks from Workshop statics

These are **path observations**, not renders. For each pinned PBO, compare its
directory with NUL-terminated ASCII resource paths in the named entries. Compare
full paths ignoring case and slash direction, not basenames. Offsets below are
zero-based bytes **inside the entry**, not the archive. Pins are in
`sources/source-map.json`. No Workshop content is needed to use the workflow.

- [EXACT][CLAIM-TEX-PROP-EXTERNAL] [BuilderItems](https://steamcommunity.com/sharedfiles/filedetails/?id=1565871491),
  `furniture.pbo`: no P3D, PAA or RVMAT entries, yet `config.bin` contains
  `dz/structures/furniture/` model paths (e.g. the basin at byte 4859).
  Before diagnosing a missing skin, find the referenced model's provider.
- [EXACT][CLAIM-TEX-PROP-GATE] [Objects_Free_Mapping](https://steamcommunity.com/sharedfiles/filedetails/?id=2866394785),
  `CS_Walls.pbo`, `Wall_Gate/CS_Wall_Gate.p3d`: the local `cs_walls/wall_gate/data/`
  paths name `door2.rvmat`, `wall_gate.rvmat` and `door1.rvmat` (15663, 16626,
  17509). Both door RVMATs also contain their own `_co.paa` path at 1193.
  When a colour swap looks incomplete, check the material as well as the face.
- [EXACT][CLAIM-TEX-PROP-REUSE] Same item, `CS_MapObjects.pbo`:
  `Fence/Fence_1.p3d` and `Fence/Fence_2.p3d` both name the same
  `cs_mapobjects/fence/data/barbwire.rvmat` (13407 / 10147) and
  `barbwire_co.paa` (11544 / 8284), but name different `fence_1.rvmat` and
  `fence_2.rvmat` (11589 / 8329). Check the shared part before duplicating maps.

A path can be unused. None of these observations proves a face assignment,
an active stage, a shader choice, a section count or a draw-call saving.

### Test the boundary on your own source [DESIGN]

1. For each visual LOD, list part, face texture, RVMAT, referenced maps and
   [selection overrides](config-and-damage.md). Mark each as shared or unique.
   Two different paths with equal bytes today may still need independent edits.
2. On a disposable variant, change only the door colour to a conspicuous swatch.
   Compare it with the original side by side, near and far, in the same light.
   If a frame changes too, inspect shared paths and selection membership. If a
   door reverts at distance, compare that LOD's bindings before rebaking.
3. Restore the intended colour; check highlights and relief at a grazing angle.
   Compare section counts on the exported LODs and time a matched scene before
   claiming faster rendering. A smaller package is a different result.

## What Multi does

Multi uses a mask to select four material families:

| Mask color | Material family |
| --- | --- |
| Black | Base family |
| Red | Red family |
| Green | Green family |
| Blue | Blue family |

Each family can have separate color, gloss (`_dtsmdi`), and NOHQ data. This is the main advantage over a simple atlas: roughness/specular/normal response can differ per masked material.

## Measured in game (added 2026-12-27)

(claim: CLAIM-TEX-MULTI-RUNTIME) Spheres with a flat mask, one family each, photographed at midday, overcast and with a low sun:

- **It never reflects the environment.** There is no fresnel and no environment stage, only the highlight of the sun. Bare metal, chrome and
  glass need a `Super` section of their own.
- **R of the gloss map is a detail map**: it multiplies the colour by about twice its value, so 0.5 is neutral. Going from 0.35 to 0.7 made the
  colour 1.7 to 1.9 times brighter, and with R at 0, 0.5 and 1 a grey sphere gave 0.00, 0.34 and 0.66. That is why these stages take a
  `_dtsmdi`: a `_smdi`, with R at 1, doubles the colour. If you must use one, halve its `_co` (linear) or `diffuse[]`.
- **G takes colour away**, even with `specular[]` at 0: with G at 0.5, 55 to 70 % of the colour was left.
- **B × `specularPower` is the exponent of the highlight** in the red family (37 where 40 was expected). **The blue family ignores its B**: the
  exponent is about 0.15 × `specularPower` whatever its map says (11 to 12.5 at a power of 80, 46 at 320). Its highlight is always wide, so give
  blue a G of 0 or a surface that can take the glare.

## What vanilla writes (census, added 2026-12-27)

(claim: CLAIM-TEX-MULTI-CENSUS) 1,946 vanilla `Multi` materials:

| | Buildings (1,266) | Vehicles (530) |
| --- | --- | --- |
| Mask, Stage9 and Stage10 | `tex1` (98.5 %) | `tex` (99 %) |
| Black family (stages 0, 5, 11) | `tex` | `tex` |
| Red family (1, 6, 12) | `tex` | `tex1` (69 to 83 %) |
| Green family (2, 7, 13) | `tex` | `tex1` (64 to 79 %) |
| Blue family (3, 8, 14) | `tex` | `tex` |
| Repeats per axis | 1 in about 87 % | 1, or 0.75 on red (26 %) and 1.21 × 1.0 on green (31 %) |
| `specular[]`, power, `diffuse[]` (medians) | 1, 80, 1 | 0.675, 2,500, 2.5 (4 in 39 %) |

- **The gloss stages are `_dtsmdi`**: 2,691 stages with a `_dtsmdi` texture against 593 with a `_smdi`; the constant is
  `#(argb,8,8,3)color(0.5,0,1,1,dtsmdi)`. Medians of 397 textures: R 0.50 (three quarters between 0.45 and 0.55), G 0.07 (quartiles 0.03 and 0.14),
  B 0.58 (0.37 and 1).
- The blue family of 474 of the 530 vehicle materials is the constant `color(0.1,0,0,1,dtsmdi)`: G is 0, so no highlight.
- Stage9 is `_mc` in 86 %; 194 vehicle materials put a `_ca` there.
- Masks are 45 % black, 24 % red, 16 % green and 14 % blue, and 12 % of the texels blend families (25 % on vehicles). In the car paint masks
  that were read no channel reaches 1 (0.72 to 0.87 at most), so 21 to 29 % of the black family is always there, and it carries the gloss of the paint.

## Stage mapping

| Family | Color | Gloss (`_dtsmdi`) | NOHQ |
| --- | --- | --- | --- |
| Black | Stage0 | Stage5 | Stage11 |
| Red | Stage1 | Stage6 | Stage12 |
| Green | Stage2 | Stage7 | Stage13 |
| Blue | Stage3 | Stage8 | Stage14 |

Shared stages:

| Stage | Purpose |
| --- | --- |
| Stage4 | RGB+black mask. Follow its `texGen` to the actual `uvSource`. |
| Stage9 | Donor-specific resource (see the CA and MC examples below). |
| Stage10 | AS/ADS. |

## UV requirements

In the [DESIGN] skeleton below, the two sets have these roles, as in vanilla buildings (vehicles do it the other way round, see the census above):

- UVSet0 / `tex`: tiling coordinates for material textures.
- UVSet1 / `tex1`: non-overlapping mask placement coordinates.

For a donor, trace each stage to its TexGen and UV set first. Check for missing sets or unintended overlap on the set that actually carries the mask.

(added 2026-11-30) Vanilla does ship Multi materials, and `uvSource="tex1"` is used by some of their stages: `sedan_02_body.rvmat` is `PixelShaderID="Multi"` (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:7`) and drives `TexGen1`, `TexGen2`, `TexGen6` and `TexGen7` from `tex1` (`:22`, `:33`, `:77`, `:88`); `niva.rvmat` repeats the pattern (`P:\DZ\vehicles\wheeled\offroadhatchback\data\niva.rvmat:7`, `:22`, `:33`, `:77`, `:88`). The stage-to-UV assignment is asset-specific: in both samples the mask is Stage4 → `texGen="4"` (`sedan_02_body.rvmat:117-120`, `niva.rvmat:117-120`) and `TexGen4` samples `tex`, not `tex1` (`sedan_02_body.rvmat:53-55`, `niva.rvmat:53-55`), and Stage9 also samples `tex` through `TexGen4` with a donor-specific resource — CA (`sedan_02_body.rvmat:142-145`) in the Sedan, MC (`niva.rvmat:142-145`) in the Niva. Copy the assignment and the Stage9 resource from the target vanilla file instead of assuming every stage uses `tex1` or that Stage9 is always MC.

On export, the addon writes at most the first **8** Blender UV layers as indexed UV sets and silently drops the rest; it does not emit `uvSource="tex1"` at all — its generated `.rvmat` stages use `uvSource="tex"` or `"none"`, so a `tex1` stage must come from a copied or hand-written `.rvmat`. A `uvSource="tex1"` without a real second UV set samples undefined data; an offline render that reads only UV0 cannot see the defect. Confirm `len(mesh.uv_layers) >= 2` before promising a stage on `tex1`, and put the mask island on whichever UV set the donor's mask stage samples (in the two vanilla files above, `tex`). Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Required shader IDs

[DESIGN]

```cpp
PixelShaderID="Multi";
VertexShaderID="Multi";
```

Evidence:

- Mondkalb's MultiMaterial tutorial documents `PixelShaderID="Multi"` and `VertexShaderID="Multi"`: https://community.bistudio.com/wiki/Mondkalb%27s_MultiMaterial_Tutorial
- DayZ Modders community template thread: https://www.answeroverflow.com/m/1499902968651186378

## [DESIGN] Annotated stage skeleton

This is a skeleton, not a drop-in material. Replace every path and verify with a real mask and both UV sets.

```cpp
PixelShaderID="Multi";
VertexShaderID="Multi";

class TexGen0
{
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
class TexGen1: TexGen0 {};
class TexGen2: TexGen0 {};
class TexGen3: TexGen0 {};
class TexGen4
{
	uvSource="tex1";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};

class Stage0 { texture="myaddon\data\black_co.paa"; texGen="0"; };
class Stage1 { texture="myaddon\data\red_co.paa"; texGen="1"; };
class Stage2 { texture="myaddon\data\green_co.paa"; texGen="2"; };
class Stage3 { texture="myaddon\data\blue_co.paa"; texGen="3"; };
class Stage4 { texture="myaddon\data\asset_mask_co.paa"; texGen="4"; };

class Stage5 { texture="myaddon\data\black_dtsmdi.paa"; texGen="0"; };
class Stage6 { texture="myaddon\data\red_dtsmdi.paa"; texGen="1"; };
class Stage7 { texture="myaddon\data\green_dtsmdi.paa"; texGen="2"; };
class Stage8 { texture="#(argb,8,8,3)color(0.5,0,1,1,dtsmdi)"; texGen="3"; };

class Stage9 { texture="#(argb,8,8,3)color(0,0,0,0,MC)"; texGen="4"; };
class Stage10 { texture="#(argb,8,8,3)color(1,1,1,1,AS)"; texGen="4"; };

class Stage11 { texture="myaddon\data\black_nohq.paa"; texGen="0"; };
class Stage12 { texture="myaddon\data\red_nohq.paa"; texGen="1"; };
class Stage13 { texture="myaddon\data\green_nohq.paa"; texGen="2"; };
class Stage14 { texture="myaddon\data\blue_nohq.paa"; texGen="3"; };
```

## Mask authoring

- Paint pure black, red, green, and blue when you need hard assignment.
- Use blends only if the visual result has been checked in engine.
- Place mask islands on the UV set selected by the mask stage, without unintended overlap.
- Store the mask as `.paa` in the game path. The source working file can be `.png` or layered source, but the `.rvmat` should reference `.paa`.

## Pitfalls

- Using Multi for a small item that would be simpler with selections.
- Assuming the mask uses `tex1` because the model has two UV sets.
- Assuming Stage9 is always MC. In the two vanilla examples above it samples `tex` through `TexGen4` but the resources differ. The same donors use `tex1` for Stages 1/2, 6/7 and 12/13; Stage10 uses `TexGen4`/`tex` (`sedan_02_body.rvmat:147-150`, `niva.rvmat:147-150`). Check the target file, not just the shader name.
- Supplying only color maps and losing per-family gloss/NOHQ, which removes most of the benefit of Multi.
- Taking the linter warning `MULTI_MASK_NOT_TEX1` as an error on a vehicle: vanilla vehicles read the mask with `tex`.
- Treating a generic shader tutorial as evidence for a particular DayZ asset.
- (added 2026-11-30) A newer read of `P:\DZ` does find vanilla Multi materials: `sedan_02_body.rvmat` and `niva.rvmat`, and their damage/destruct variants, declare `PixelShaderID="Multi"` / `VertexShaderID="Multi"` (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:7-8`, `sedan_02_body_damage.rvmat:7-8`, `sedan_02_body_destruct.rvmat:7-8`; `P:\DZ\vehicles\wheeled\offroadhatchback\data\niva.rvmat:7-8`, `niva_damage.rvmat:7-8`, `niva_destruct.rvmat:7-8`). Treat those assets as local references; the tutorial is still documentation, not proof of a particular asset.
- Exporting source `.png`/`.tga` paths into the `.rvmat` instead of final `.paa`.

## Validation gate

Before accepting a Multi material:

1. Confirm `PixelShaderID` and `VertexShaderID` are both `Multi`.
2. Trace Stage4 to the mask and its UV set. In the skeleton this is `tex1`; in both vanilla examples above it is `tex`. Verify the Stage9 resource against the donor too.
3. Confirm Stage0-3, Stage5-8, and Stage11-14 are present or intentionally omitted with a documented reason.
4. Confirm mask colors line up with the intended material families in engine.
5. Confirm the asset actually benefits from fewer sections or from per-family tiled material response.

