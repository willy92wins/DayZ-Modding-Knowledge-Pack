# Multi RVMAT Section Texturing

This reference is based on the DayZ model pipeline note `references/multi-rvmat-section-texturing.md` and expanded with official BI documentation, local research, and validation gates.

Use Multi only when it is better than assigning one material per selection. For most DayZ items, one `.rvmat` per selection is simpler, easier to debug, and closer to vanilla authoring. Multi is most useful for large statics, terrain-like buildings, or assets that need several tiled material sets blended through a mask while keeping section count low.

## Technique choices

| Technique | Best use | Tradeoff |
| --- | --- | --- |
| One `.rvmat` per selection | Items, weapons, small props, clean material islands | More sections/draw calls, but simple and vanilla-like. |
| Multi shader | Large statics with tiled material families and RGB mask control | Requires specific stage layout, mask, and two UV sets. |
| UV atlas bake | Simple props with one baked material | Loses per-material tiling and SMDI control. |
| One `.rvmat` per face material slot (added 2026-11-30) | A handful of distinct surfaces on one mesh (weapons, clothing, a building with body/doors/glass) | Draw-call count not measured in the cited sources; no UVSet1 and no mask to author. |

(added 2026-11-30) Vanilla splits a vehicle into one material per part, but that split does not replace Multi: the sedan body, hood, trunk and doors are each their own `Multi` rvmat (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:7`, `sedan_02_hood.rvmat:7`, `sedan_02_trunk.rvmat:7`, `sedan_02_door_fore.rvmat:7`), while its interior glass is `Super` (`glass_i.rvmat:7`). For a handful of surfaces, give each material slot its own `_co`/`_nohq`/`_smdi`/`_as` and `.rvmat` and skip Multi; the vanilla split shows per-part materials, not that every part avoids Multi. Check the inherited hidden selections before relying on per-face materials (see `config-and-damage.md` §Multi-material models): the vanilla M4A1 base declares `hiddenSelections[]={"camo"}` (`P:\DZ\weapons\firearms\m4\config.cpp:84-87`) while its subclass does not redeclare `hiddenSelections[]` and sets the texture and material arrays (`:220-227`), so the donor selection is still inherited.

The addon implements this route by creating one material per `(texture, rvmat)` and assigning it through `polygon.material_index`. Whether a given P3D really carries several slots, and which slot each face uses, is engine/model data that these text files do not show. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## What Multi does

Multi uses a mask to select four material families:

| Mask color | Material family |
| --- | --- |
| Black | Base family |
| Red | Red family |
| Green | Green family |
| Blue | Blue family |

Each family can have separate color, SMDI, and NOHQ data. This is the main advantage over a simple atlas: roughness/specular/normal response can differ per masked material.

## Stage mapping

| Family | Color | SMDI | NOHQ |
| --- | --- | --- | --- |
| Black | Stage0 | Stage5 | Stage11 |
| Red | Stage1 | Stage6 | Stage12 |
| Green | Stage2 | Stage7 | Stage13 |
| Blue | Stage3 | Stage8 | Stage14 |

Shared stages:

| Stage | Purpose |
| --- | --- |
| Stage4 | RGB+black mask on UVSet1 / `tex1`. |
| Stage9 | Macro/MC. |
| Stage10 | AS/ADS. |

## UV requirements

Multi is a two-UV workflow:

- UVSet0 / `tex`: tiling coordinates for material textures.
- UVSet1 / `tex1`: non-overlapping mask placement coordinates.

If UVSet1 is missing, mirrored, overlapping, or scaled like the tiling UV, the mask will not land correctly.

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

class Stage5 { texture="myaddon\data\black_smdi.paa"; texGen="0"; };
class Stage6 { texture="myaddon\data\red_smdi.paa"; texGen="1"; };
class Stage7 { texture="myaddon\data\green_smdi.paa"; texGen="2"; };
class Stage8 { texture="myaddon\data\blue_smdi.paa"; texGen="3"; };

class Stage9 { texture="#(argb,8,8,3)color(0,0,0,0,MC)"; texGen="0"; };
class Stage10 { texture="#(argb,8,8,3)color(1,1,1,1,AS)"; texGen="4"; };

class Stage11 { texture="myaddon\data\black_nohq.paa"; texGen="0"; };
class Stage12 { texture="myaddon\data\red_nohq.paa"; texGen="1"; };
class Stage13 { texture="myaddon\data\green_nohq.paa"; texGen="2"; };
class Stage14 { texture="myaddon\data\blue_nohq.paa"; texGen="3"; };
```

## Mask authoring

- Paint pure black, red, green, and blue when you need hard assignment.
- Use blends only if the visual result has been checked in engine.
- Keep mask UVs on UVSet1.
- Store the mask as `.paa` in the game path. The source working file can be `.png` or layered source, but the `.rvmat` should reference `.paa`.

## Pitfalls

- Using Multi for a small item that would be simpler with selections.
- Forgetting UVSet1 or assigning the mask to `tex` instead of `tex1`.
- (added 2026-11-30) For the two vanilla donors below, this replaces the mask-on-`tex1` rule and the Stage9-only-as-MC description above: the mask samples `tex`, not `tex1` — Stage4 uses `TexGen4`, which declares `uvSource="tex"` (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:53-55`, `:117-120`). Their `tex1` stages are Stage1/2 (colour), Stage6/7 (DTSMDI) and Stage12/13 (NOHQ). Stage9 samples `tex` through `TexGen4` in both samples, but its resource differs by donor: the Sedan declares `texture="dz\vehicles\wheeled\sedan_02\data\sedan_02_body_ca.paa";` with `texGen="4";` in Stage9 (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:142-145`), so its Stage9 resource is CA, while the Niva declares `texture="dz\vehicles\wheeled\offroadhatchback\data\niva_body_mc.paa";` with `texGen="4";` in Stage9 (`P:\DZ\vehicles\wheeled\offroadhatchback\data\niva.rvmat:142-145`), so its Stage9 resource is MC. Stage10 (AS) also uses `TexGen4`/`tex` in both (`sedan_02_body.rvmat:147-150`, `niva.rvmat:147-150`), and the remaining stages use `TexGen0`, `TexGen3` or `TexGen5`, all on `tex`. Read the mask's UV set and the Stage9 resource from the target asset instead of enforcing one.
- Supplying only color maps and losing per-family SMDI/NOHQ, which removes most of the benefit of Multi.
- Treating the BI/Mondkalb tutorial as DayZ-vanilla proof. It is valid shader documentation, but local research did not find vanilla DayZ `.rvmat` examples using `PixelShaderID="Multi"`.
- (added 2026-11-30) A newer read of `P:\DZ` does find vanilla Multi materials: `sedan_02_body.rvmat` and `niva.rvmat`, and their damage/destruct variants, declare `PixelShaderID="Multi"` / `VertexShaderID="Multi"` (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:7-8`, `sedan_02_body_damage.rvmat:7-8`, `sedan_02_body_destruct.rvmat:7-8`; `P:\DZ\vehicles\wheeled\offroadhatchback\data\niva.rvmat:7-8`, `niva_damage.rvmat:7-8`, `niva_destruct.rvmat:7-8`). Treat those assets as local references; the tutorial is still documentation, not proof of a particular asset.
- Exporting source `.png`/`.tga` paths into the `.rvmat` instead of final `.paa`.

## Validation gate

Before accepting a Multi material:

1. Confirm `PixelShaderID` and `VertexShaderID` are both `Multi`.
2. Confirm Stage4 points to the mask and uses UVSet1 / `tex1`.

(added 2026-11-30) Item 2's `tex1` requirement does not apply to these two donors: the vanilla `sedan_02_body.rvmat` and `niva.rvmat` mask lands on `tex`, not `tex1` (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:53-55`, `:117-120`; `P:\DZ\vehicles\wheeled\offroadhatchback\data\niva.rvmat:53-55`, `:117-120`). Confirm whichever UV set the donor uses — and the donor's Stage9 resource type (CA in the Sedan at `sedan_02_body.rvmat:142-145`, MC in the Niva at `niva.rvmat:142-145`) — and keep the mask non-overlapping on that set.

3. Confirm Stage0-3, Stage5-8, and Stage11-14 are present or intentionally omitted with a documented reason.
4. Confirm mask colors line up with the intended material families in engine.
5. Confirm the asset actually benefits from fewer sections or from per-family tiled material response.

