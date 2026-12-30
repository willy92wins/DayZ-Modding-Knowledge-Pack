# RVMAT Cookbook

Use this reference for `.rvmat` authoring patterns. Always clone the nearest working vanilla `.rvmat` first when possible.

## Decision table

| Goal | Prefer | Avoid |
| --- | --- | --- |
| Recolor or skin only | `_co.paa` plus `hiddenSelectionsTextures[]` | New `.rvmat` unless material response changes. |
| Change normal/specular/gloss | Super `.rvmat` with `_nohq` and `_smdi` | Baking specular into `_co`. |
| Health visual states | Normal, damage, destruct `.rvmat` through `healthLevels[]` | Procedural Stage3 tint-only damage unless deliberate. |
| Light on/off | Config material swap to emissive/non-emissive `.rvmat` | Runtime texture swaps for material properties only. |
| Light only in some parts | `Stage8` emissive map with `texGen="0"`, in a material that has a `TexGen` class | The same map in a material without any `TexGen` class: the game ignores it. |
| Glass/chrome | Clone vanilla glass/chrome `.rvmat` | Generic opaque Super material. |
| Bullet/surface response | Penetration `.rvmat` assigned to collision faces | Visual-only `.rvmat` on collision LOD. |
| One mesh with many tiled materials | Multi shader after UV/mask verification | Multi for small items where selections are simpler. |

## Super shader stage map

| Stage | Typical map | Purpose |
| --- | --- | --- |
| Stage1 | `_nohq.paa` | Normal map. |
| Stage2 | `_dt.paa` or procedural `DT` | Detail texture. |
| Stage3 | `_mc.paa` or procedural `MC` | Macro texture, damage/destruct overlay, or tint. |
| Stage4 | `_as.paa` or procedural `AS` | Ambient shadow. |
| Stage5 | `_smdi.paa` | Specular/gloss response. |
| Stage6 | procedural `fresnel(n,k)`, or `fresnelGlass(n)` on glass | Fresnel response. Any other function, or a `.paa`, leaves about half of the reflection (photographed). |
| Stage7 | environment texture | Reflection/environment contribution. |
| Stage8 | `_e_co.paa`, only if the material has a `TexGen` class | Emissive map (`engine-visual-levers.md`). |

Evidence:

- BI Super shader reference: https://community.bistudio.com/wiki/Super_shader
- Vanilla vehicle example: `P:\DZ\vehicles\wheeled\van_01\data\van_01_body.rvmat:7` to `:83`.
- Vanilla weapon example: `P:\DZ\weapons\shotguns\saiga\data\saiga.rvmat:7` to `:77`.

### How often vanilla uses a detail or a macro map (added 2026-12-27)

(claim: CLAIM-TEX-DETAIL-MACRO-CENSUS) 3,640 vanilla `Super` materials that are not damage states. The rest of them carry the neutral constants
`color(0.5,0.5,0.5,1,dt)` and `color(0,0,0,0,mc)`:

| Materials | Detail map in Stage2 | Macro map in Stage3 |
| --- | ---: | ---: |
| All (3,640) | 5.5 % | 12.0 % |
| Weapons (391) | 1.0 % | 9.0 % |
| Gear (688) | 0.1 % | 7.6 % |
| Characters (431) | 0 | 3.9 % |
| Vehicles (235) | 5.1 % | 22.6 % |
| Structures (1,231) | 10.2 % | 9.7 % |
| Structures of Livonia (355) | 13.0 % | 31.0 % |
| Structures of Sakhal (195) | 0.5 % | 25.6 % |

- A vanilla detail map is grey around the middle (mean level 122 of 255, standard deviation 22) and repeats about 7 times per axis (1 to 20 between
  the 10th and the 90th percentile). A macro map is nearly always used once.
- **Stage2 also takes a map with colour.** Bloody trousers put `dz\characters\data\blood_co.paa` there (21 materials), and five quarry, sawmill and mound materials a `_cdt`.
  It tints without touching the `_co`: in game a grey `_co` of 0.30 with `color(0.8,0.5,0.2,1,DT)` came out 0.37, 0.31, 0.19, that is, every channel times twice the map in linear
  light. The suffix `CDT` gave the same.
- So vanilla keeps tiled detail for walls and rocks, and a weapon takes its fine relief from its own `_co`, `_nohq` and `_smdi`. A detail map only
  multiplies the colour; it changes neither the gloss nor the relief (`pbr-to-super.md`).

### [DESIGN] Surface presets (starting points, not measured vanilla) (added 2026-11-30)

A per-class table is useful to pick a first `specularPower`, Stage6 fresnel and `_smdi` dielectric level, but it is
not a substitute for measuring the nearest vanilla material. The tool that produced these numbers names
`m4_body`, `mosin_9130`, `300roundbox`, `bdu_jacket` and `niva_glass` as its sources without citing files or lines,
and several rows do not match those files exactly (see below). Recalibrate `specular[]`, `specularPower`, Stage6
fresnel and Stage7 env against the same-family vanilla material before shipping, and never copy a row across
families. `specularPower` sets how strong the sun highlight is, not only how narrow (measured in game, `pbr-to-super.md`): of the rows below,
RUBBER and STONE are low enough for a matt surface.

| Surface | `specularPower` | Stage6 fresnel | `_smdi` base factor | `_smdi` gloss factor | Reflects head-on, % of `specular[]` | Equivalent roughness |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| METAL | 100 | `#(ai,64,64,1)fresnel(1.82,0.71)` | 0.10 | 0.50 | 1.4 | 0.44 |
| PAINT | 150 | `#(ai,64,64,1)fresnel(1,0.8)` | 0.22 | 0.65 | 3.0 | 0.38 |
| PLASTIC | 80 | `#(ai,64,64,1)fresnel(1,0.8)` | 0.10 | 0.45 | 1.4 | 0.48 |
| RUBBER | 30 | `#(ai,32,128,1)fresnel(0.6,0.6)` | 0.05 | 0.25 | 0.9 | 0.68 |
| WOOD | 50 | `#(ai,32,128,1)fresnel(0.6,0.6)` | 0.06 | 0.35 | 1.1 | 0.57 |
| LEATHER | 70 | `#(ai,64,64,1)fresnel(0.85,0.36)` | 0.09 | 0.40 | 0.4 | 0.51 |
| CLOTH | 60 | `#(ai,64,64,1)fresnel(0.85,0.36)` | 0.05 | 0.25 | 0.2 | 0.59 |
| STONE | 20 | `#(ai,32,128,1)fresnel(0.6,0.6)` | 0.03 | 0.15 | 0.5 | 0.80 |
| GLASS | 2500 | `#(ai,32,128,1)fresnel(2.86,0.1)` | 0.17 | 1.00 | 4.0 | 0.17 |

The last two columns are computed with the formula measured in game. With the `specular[]` of 0.4 of the template below, every row reflects between 0.1 and
1.6 %: near what vanilla ships and under the 4 % of a real non-metal. The METAL row is the part of the atlas that is not metal. To show what a PBR source shows, use
`pbr-to-super.md` instead of these rows.

Where the rows came from, checked against the vanilla copies:

- WOOD matches `P:\DZ\weapons\firearms\mosin9130\data\mosin_9130.rvmat:6` (`specularPower=50`) and `:71`
  (`fresnel(0.6,0.6)`).
- CLOTH matches `P:\DZ\characters\tops\data\bdu_jacket.rvmat:6` (`specularPower=60`) and `:71`
  (`fresnel(0.85,0.36)`).
- GLASS matches `P:\DZ\vehicles\wheeled\offroadhatchback\data\niva_glass.rvmat:6` (`specularPower=2500`) and `:75`
  (`fresnel(2.86,0.1)`).
- PAINT's Stage6 fresnel matches `P:\DZ\gear\containers\data\300roundbox.rvmat:71` (`fresnel(1,0.8)`), but that
  file's `specularPower` is `90` (`:6`), not `150`.
- METAL's `specularPower=100` matches `P:\DZ\weapons\firearms\m4\data\m4_body.rvmat:6`, but its Stage6 fresnel is
  `fresnel(3.31,4.4)` (`:71`); the table's `fresnel(1.82,0.71)` appears instead on the damage variant,
  `P:\DZ\weapons\firearms\m4\data\m4_body_damage.rvmat:71`.

Classifying a material as metal, paint, plastic, rubber, wood, leather, cloth, stone or glass is a heuristic, not a
measurement. The tool's order is: an explicit per-material override (`dayz_surface`) when it names a known class;
then keyword matches on the material and albedo name in the order glass, rubber, wood, leather, cloth, paint,
stone, metal, plastic (so `paint` and `glass` are both tried before `metal`; a glass match is skipped, not
decided, when `opaque`, `mirror`, `frame`, `_ram` or `rameno` also matches); then transmission (or transmission
weight when there is no transmission input) above 0.5 for glass; then the mean metallic value, which returns
metal above 0.5 and plastic below 0.3 when the per-asset-kind default was metal or paint; and only then the
per-asset-kind default (weapon metal, clothing cloth, item plastic, vehicle paint, building stone). Log the
chosen class and let the artist override it. Do not promote the classifier to a rule: the
skill still requires the closest vanilla `.rvmat` of the same family, measured, before a material is calibrated.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## [DESIGN] Super material template

Replace paths and stage values with verified addon paths and a category-near vanilla reference.

```cpp
ambient[]={1,1,1,1};
diffuse[]={1,1,1,1};
forcedDiffuse[]={0,0,0,0};
emmisive[]={0,0,0,1};
specular[]={0.4,0.4,0.4,1};
specularPower=80;
PixelShaderID="Super";
VertexShaderID="Super";
class Stage1
{
	texture="myaddon\data\asset_nohq.paa";
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
class Stage2
{
	texture="#(argb,8,8,3)color(0.5,0.5,0.5,0.5,DT)";
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
class Stage3
{
	texture="#(argb,8,8,3)color(0,0,0,0,MC)";
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
class Stage4
{
	texture="#(argb,8,8,3)color(1,1,1,1,AS)";
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
class Stage5
{
	texture="myaddon\data\asset_smdi.paa";
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
class Stage6
{
	texture="#(ai,32,1,1)fresnel(1.12,0.78)";
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
class Stage7
{
	texture="dz\data\data\env_land_co.paa";
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
```

Notes:

- Vanilla sometimes uses `dir[]={0,0,1}` and sometimes `dir[]={0,0,0}` in uvTransform. Copy the nearest vanilla family instead of normalizing blindly.
- Vanilla Stage2 `DT` alpha varies by asset class. Do not hard-fail alpha differences without an in-engine reason.
- The spelling `emmisive` is the engine-facing field used by vanilla `.rvmat` files.

### `uvSource="none"` on procedural and environment stages (added 2026-11-30)

Vanilla uses `uvSource="none"` on some fresnel (Stage6) and environment (Stage7) stages, so it is a valid
choice for them; do not make a template or linter require `uvSource="tex"` on every stage. Vanilla is not
uniform, though: `P:\DZ\weapons\firearms\m4\data\m4_body.rvmat` uses `none` on its fresnel Stage6 (`:72`) while its
Stage7 env map uses `tex`; `P:\DZ\weapons\shotguns\saiga\data\saiga.rvmat` uses `none` on both (`:72`, `:77`); and
`P:\DZ\vehicles\wheeled\offroadhatchback\data\niva_glass.rvmat:76` uses `tex` with an identity `uvTransform` on the
same fresnel stage. Emit `none` for a procedural stage unless the vanilla family you are cloning uses `tex`; either
way, keep the vanilla spelling (`none`, not `None`). For textured stages, `dir[]` is not canonical — check `aside`,
`up` and `pos`, not `dir`.

## Damage/destruct Stage3

For damage/destruct materials, Stage3 should normally be a macro overlay texture, not only a procedural tint.

Vanilla evidence:

- Damage overlay: `P:\DZ\weapons\shotguns\saiga\data\saiga_damage.rvmat:35`.
- Destruct overlay: `P:\DZ\weapons\shotguns\saiga\data\saiga_destruct.rvmat:35`.
- Tiling 4x in both: `saiga_damage.rvmat:39` to `:40`, `saiga_destruct.rvmat:39` to `:40`.

### Damage/destruct: macro family and specular (added 2026-11-30)

On a damage/destruct material with the `Super` layout of the Saiga and M4 donors cited below, Stage3 is a macro overlay (`P:\DZ\weapons\shotguns\saiga\data\saiga_damage.rvmat:7` to `:8`, `:35`; `P:\DZ\weapons\firearms\m4\data\m4_body_damage.rvmat:7` to `:8`, `:35`). That rule does not extend to other layouts in the same paragraph's scope: glass keeps a procedural Stage3 (see §Glass/chrome materials below; `P:\DZ\vehicles\wheeled\offroadhatchback\data\niva_glass_damage.rvmat:37` to `:39`), and a `Multi` damage material keeps its family stages — `P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body_damage.rvmat:7` is `PixelShaderID="Multi"` and its Stage3 is a procedural colour with `texGen="3"` (`:112` to `:115`), not a macro overlay. Its tiling is per-asset: 4x (`aside[]={4,0,0}`,
`up[]={0,4,0}`) in the two pairs cited below, 1x in others such as
`P:\DZ\weapons\firearms\mosin9130\data\mosin_sawn_damage.rvmat:39` to `:40`, so do not treat 4x as a rule. In the
two pairs cited below the Stage1 normal and Stage5 `_smdi` also stay as in the base material. Which macro folder is used is per-asset, not per
category: two shipped weapons already disagree, so copy the nearest material instead of choosing a folder by kind. The exception is the `_damage` of a weapon of your own: use `dz\characters\data\generic_worn_mc.paa` at 4x, because the wear of the weapons macro is rarely drawn in first person (`weapon-texturing.md`, "Wear that does not show in first person").

- Weapon using the weapons family: `P:\DZ\weapons\shotguns\saiga\data\saiga_damage.rvmat:35`
  (`dz\weapons\data\weapons_damage_generic_mc.paa`) and `saiga_destruct.rvmat:35`
  (`dz\weapons\data\weapons_destruct_generic_mc.paa`), both tiled at `:39` to `:40`.
- Weapon using the characters family: `P:\DZ\weapons\firearms\m4\data\m4_body_damage.rvmat:35`
  (`dz\characters\data\generic_damage_mc.paa`) and `m4_body_destruct.rvmat:35`
  (`dz\characters\data\generic_destruct_mc.paa`), both tiled at `:39` to `:40`.

The general-purpose set under `characters\data` also has `generic_plastic_damage_mc.paa`,
`generic_wood_damage_mc.paa` and `generic_wood_destruct_mc.paa`. Both folders ship `.paa` files, so file
existence alone does not tell you which folder a given asset uses; copy the nearest material.

Do not scale `specular[]` by a fixed factor for a damage/destruct material: neither shipped pair does that. Saiga
keeps `specular[]={0.4,...}` in base, damage and destruct (`P:\DZ\weapons\shotguns\saiga\data\saiga.rvmat:5`,
`saiga_damage.rvmat:5`, `saiga_destruct.rvmat:5`), and the M4 files raise it from `0.72` to `1`
(`P:\DZ\weapons\firearms\m4\data\m4_body.rvmat:5`, `m4_body_damage.rvmat:5`). Measure the vanilla pair; if it does
not change `specular[]`, leave yours unchanged. (A pipeline that multiplies `specular` by 0.7 for `_damage` and 0.35
for `_destruct` is doing something these vanilla files do not.)

Glass does not use this Stage3-macro pattern at all; see §Glass/chrome materials below.

## Emissive materials

Use an on/off material pair when a config or script swaps material state. Vanilla sedan lights show the pattern:

- on: `P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_lights_e.rvmat:4` has `emmisive[]={1,1,1,120}`.
- off: `P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_lights.rvmat:4` has `emmisive[]={1,1,1,0}`.

**To light only part of a surface** (cracks, dials, windows), give `Super` an emissive map in `Stage8`, as those headlights and 81 more vanilla
materials do. The template of this file, with `uvSource` in every stage, ignores the map until the material has a `TexGen` class, and the whole `_co` shines: add one
`class TexGen0` and write `Stage8` with `texGen="0"`; the other stages stay as they are (photographed). How to write it: `engine-visual-levers.md`, "Emissive map".

### What the four numbers of `emmisive[]` do (measured in game, added 2026-12-27)

(claim: CLAIM-TEX-EMISSIVE-RUNTIME) Spheres with a `Super` material each and no `Stage8`, photographed at midday, with a low sun, overcast and at night:

- **The light is `_co` × RGB.** It is white on a white `_co`, red on a red one and next to nothing on a nearly black one. To keep part of an
  object dark, darken its `_co` or use an emissive map; a level strong enough to light a dark `_co` burns the pale parts to white.
- **From 1 up, the fourth number multiplies RGB, at any hour.** `{0.03,0.03,0.03,10}` and `{0.3,0.3,0.3,1}` gave the same picture, and with the exposure fixed the light added was the same from 3:00 to 7:00.
- **Under 1 the number stops counting, and the light comes on by itself at night.** 0, 0.1, 0.25, 0.5, 0.75, 0.9 and 0.99 gave the same picture, while 1 and 1.01 gave the other: nothing at midday, clear or
  overcast; in the dark, between 1 and 2.3 times the light of a 1. On a 22 September in Chernarus it was 2.2 times that light at 5:15, a tenth of it at 5:30, a twentieth at 5:45 and none at 6:00, with the sunrise.
  So it makes a lit window, a dial or a mark that needs no script. Vanilla writes `{r,g,b,0}` on lit windows
  (`P:\DZ\structures\residential\houseblocks\data\a1_windows_lights.rvmat`) and on the phosphor of the compass (`P:\DZ\data\data\kompas_fosfor.rvmat`). It is also in the switched-off lamps
  above, and **on vanilla cars it shows** (photographed 2026-12-30 on cars just made by a script, with no battery): the tail lights of `CivilianSedan`, `OffroadHatchback` and `Sedan_02`, `{1,1,1,0}`, glow at night; those of
  `Hatchback_02`, 0.05, hardly; `Offroad_02` and `Truck_01` do not. Both headlights of the sedan glow orange as well, because its `hiddenSelectionsMaterials[]` gives them `offroadhatchback_lights.rvmat`, `{1,1,1,0}`
  (`P:\DZ\vehicles\wheeled\config.cpp:5165`). With `SetObjectMaterial` putting on `civiliansedan.rvmat`, the one of `frontReflectorMatOff`, `{0,0,0,1}`, the glow went. So on a vehicle write the material of the lamp switched off in
  `hiddenSelectionsMaterials[]` too, and **to switch a light off for good, write 0 in RGB.**
- **Under 1, the automatic exposure sets how bright it looks; from 1 up it does not** (photographed on 2026-12-29). At 4:00, a slab of `{0.3,0.3,0.3,0}` went from level 93 to 162 of 255 in a few seconds when the camera turned to
  a darker half of the same board, and to 187 with the board small in the picture; the slab of `{0.3,0.3,0.3,1}` beside it stayed between 141 and 144. Distance alone does nothing: with the same framing, the same level from 1
  to 50 m. `World.SetEyeAccom` with 0.5, 1 and 2 halves and doubles the first and leaves the second alone. So write 1 or more when you want to choose the level (a screen, a LED, a mark) and less than 1 for a light that
  belongs to the scene (a window, a phosphor).
- **When it comes on.** Filling the picture, in light of a 1 with the same RGB, by the height of the sun: nothing from 4° up, 0.08 at 0.8°, about 1 from the horizon to −0.6°, 0.35 at −3°, 0.2 at −8°, 0.35 at −10°, 0.57 at −16°
  and 0.3 at midnight. The same in June, September and December and at both ends of the day, so the season only moves the hour.
- **Strength.** `{0.3,0.3,0.3,1}` on a `_co` of 0.8 adds 16 % of the light that a white surface gets from the midday sun, 36 % with a low sun, and 1.4
  to 2 times the light of a white surface when overcast. It grows in proportion.

The fourth number of the other constants of `Super` does nothing between those tried: 0.5 and 2 in `diffuse[]` and in `ambient[]`, 0, 0.3, 1 and 3 in `specular[]`. Keep them at 1.

### Emissive strength is family-specific (added 2026-11-30)

In the two light pairs below the on/off pair keeps RGB at `{1,1,1,...}` and changes only the fourth component.
That value is not a constant: among shipped vehicles it spans more than an order of magnitude. The dashboard
pair below is different: it changes the RGB components as well as the fourth.

- Sedan lights: on `emmisive[]={1,1,1,120}`, off `{1,1,1,0}`
  (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_lights_e.rvmat:4` and `sedan_02_lights.rvmat:4`).
- Offroad hatchback lights: on `{1,1,1,50}`, off `{1,1,1,0}`
  (`P:\DZ\vehicles\wheeled\offroadhatchback\data\offroadhatchback_lights_e.rvmat:4` and
  `offroadhatchback_lights.rvmat:4`).
- Dashboard light: on `{0.8,0.8,0.8,8}`, off `{0,0,2.1457673e-08,1}`
  (`P:\DZ\vehicles\wheeled\offroadhatchback\data\niva_dashboard_light.rvmat:4` and
  `niva_dashboard.rvmat:4`).

Copy the exact on/off pair of the nearest vanilla light of the same kind and change one field at a time. What counts is
RGB times the fourth component, so `{6,6,5.5,1}` is `{1,1,0.92,6}`, far below the on values cited above. Do not reuse
`120` across families: it is one light's value.

In Blender the tool reads the Principled `Emission Color` socket first and falls back to `Emission` (4.0 renamed
the socket); when the largest emission component is above 0.01 and `Emission Strength` is above 0 it writes
`emmisive` as each component times strength times 2, capped at 6, with the fourth component set to 1. That puts
the energy in RGB, which is not the vanilla on/off pattern above; do not copy it as a vanilla light pair.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Glass/chrome materials

Start from a vanilla glass/chrome material near the target asset. Common traits include high specular power, fresnel, environment texture, and sometimes render flags. Verify in the exact vanilla reference before copying.

Example vanilla glass:

- `P:\DZ\vehicles\wheeled\van_01\data\van_01_glass.rvmat:6` uses `specularPower=500`.
- `P:\DZ\vehicles\wheeled\van_01\data\van_01_glass.rvmat:71` uses fresnel.
- `P:\DZ\vehicles\wheeled\van_01\data\van_01_glass.rvmat:83` uses `dz\data\data\env_land_co.paa`.

### [DESIGN] Glass preset (verified against `niva_glass`) (added 2026-11-30)

The Niva interior glass is a complete, shipped glass preset; every field below is copied from it:

```cpp
ambient[]={0.75,0.75,0.75,0.125};
diffuse[]={0.3,0.3,0.3,0.5};
forcedDiffuse[]={1.4,1.4,1.4,0.24};
emmisive[]={0,0,0,1};
specular[]={0.172,0.172,0.172,1};
specularPower=2500;
renderFlags[]={"noZwrite"};
PixelShaderID="Super";
VertexShaderID="Super";
// Stage1 color(0.5,0.5,1,1,NOHQ), Stage2 color(0.5,0.5,0.5,1,DT), Stage3 color(0,0,0,0,MC),
// Stage4 color(1,1,1,1,AS), Stage5 dz\vehicles\wheeled\offroadhatchback\data\niva_glass_smdi.paa,
// Stage6 #(ai,32,128,1)fresnel(2.86,0.1), Stage7 dz\data\data\env_land_co.paa
```

Fields: `P:\DZ\vehicles\wheeled\offroadhatchback\data\niva_glass.rvmat:1` to `:6` for the constants, `:7` to `:8`
for the shaders, `:9` to `:12` for `renderFlags[]` (`noZwrite`, mixed case), `:15`, `:27`, `:39`, `:51` and `:63`
for the Stage1 to Stage5 textures, `:75` for the fresnel and `:87` for `env_land_co.paa`. Treat it as one
family's preset: another vanilla glass may use a different `specularPower`, fresnel or env map — clone the nearest
one.

The damaged states of glass come in two kinds (49 vanilla materials, 2026-12-27). Visors, goggles, bottles and syringes only swap Stage3 for a damage macro
(`generic_damage_mc`, `generic_destruct_mc`). Car windows and the lenses of optics do not add that macro, except those of `offroad_02`: they change Stage1 and
Stage5 and re-tune the constants. The Niva:

- `_damage`: Stage1 `dz\vehicles\data\glass_ruined_nohq.paa`, Stage5 `dz\vehicles\data\glass_damaged_smdi.paa`,
  `specular[]={4,4,4,1}`, `specularPower=1500`, `fresnel(2.86,0.53)`, `env_land_chrome_co`
  (`P:\DZ\vehicles\wheeled\offroadhatchback\data\niva_glass_damage.rvmat:5`, `:6`, `:15`, `:63`, `:75`, `:87`).
- `_destruct`: same Stage1 and env, Stage5 `dz\vehicles\data\glass_ruined_smdi.paa`, `specular[]={4,4,4,1}`,
  `specularPower=1500`, `fresnel(1.47,0.01)`
  (`P:\DZ\vehicles\wheeled\offroadhatchback\data\niva_glass_destruct.rvmat:5`, `:6`, `:15`, `:63`, `:75`, `:87`).

Both keep Stage3 as the base procedural MC and keep `renderFlags[]`. In `_damage` only the Stage3 tiling
changes (`:43` to `:44`, 1x to 3x); in `_destruct` the Stage3 `uvSource` also changes from `tex` to `tex1`
(`:40`) alongside the same tiling lines.
Copy the constants from the exact glass family; do not reuse the base glass `specularPower` for the damaged states.

### A clean pane (added 2026-12-27)

(claim: CLAIM-TEX-GLASS-RECIPE) Window glass has an index of 1.5 and two faces. It reflects 7.7 % of what it faces head-on, 16 % at 60° and 40 % at 75°,
and `fresnelGlass(1.5)` is that curve. So `specular[]` and `_smdi` stay at 1:

```cpp
ambient[]={1,1,1,1};
diffuse[]={1,1,1,1};
forcedDiffuse[]={0,0,0,0};
emmisive[]={0,0,0,1};
specular[]={1,1,1,1};
specularPower=1000;
renderFlags[]={"NoZWrite"};
PixelShaderID="Super";
VertexShaderID="Super";
// Stage1 color(0.5,0.5,1,1,NOHQ), Stage2 color(0.5,0.5,0.5,1,DT), Stage3 color(0,0,0,0,MC), Stage4 color(1,1,1,1,AS)
// Stage5 color(1,1,1,1,SMDI), Stage6 #(ai,64,64,1)fresnelGlass(1.5), Stage7 dz\data\data\env_land_co.paa
```

- The face texture is a `_ca`, or `#(argb,8,8,3)color(0.02,0.02,0.02,0.05,CA)`: its colour is that of the dirt and its alpha, how much the pane hides.
- **Keep the alpha at 0.05 or more.** The reflection does not depend on it, but at 0 the pane disappears, reflection included (photographed).
- Tinted glass: colour near black, and alpha 1 minus the light that it lets through.
- Dust: pale colour, alpha its cover, and `_smdi` G times 1 minus its cover, or the dust shines like the glass.
- Car windows are two materials in vanilla: the outer face with `NoZWrite`, the inner one (`glass_i.rvmat`) with `AddBlend` and `NoZWrite`.
- Photographed with `fresnelGlass(1.7)`, power 800 and alpha 0.1, it came out 1.0, 1.6 and 1.4 levels of 255 from the formula (overcast, midday, low sun).

**Next to vanilla windows, reflect a third of that** (claim: CLAIM-TEX-GLASS-CENSUS). What 52 vanilla materials reflect, `specular[]` × G × the exact curve;
medians, with the quartiles in brackets:

| Glass | n | Head-on, % | At 75°, % | Exponent | Mean alpha of the `_ca` |
|---|---|---|---|---|---|
| The recipe above, a real pane | | 7.7 | 40 | 1000 | 0.05 |
| Car window, outer face | 8 | 2.7 (2.3–4.5) | 14 (8–19) | 850 (400–1270) | 0.40 |
| Car window, inner face | 8 | 0 | 0 | 150 | |
| Building window | 14 | 2.6 (1.5–6.2) | 8 (3–15) | 460 (220–600) | 0.43 |
| Lens of an optic | 4 | 1.8 (1.6–2.4) | 30 (15–62) | 2100 (1100–3700) | |
| Visor, goggles, gas mask | 7 | 1.5 (1.0–3.2) | 13 (7–16) | 200 (60–270) | 0.72 |
| Torch, headlamp and headlight glass | 5 | 3.1 (1.7–17) | 37 (36–52) | 800 (480–800) | |
| Bottle, syringe, vial | 6 | 7.4 (7.2–24) | 25 (21–39) | 120 (100–180) | 0.64 |

`specular[]={0.35,0.35,0.35,1}` in the recipe gives the level of a vanilla window at both angles.

### Procedural `_ca` glass without an alpha texture (added 2026-11-30)

When a glass material has no cut-alpha `_ca` texture (no texture whose alpha is linked in a non-opaque blend
mode), the tool returns a procedural `color(r,g,b,a,CA)` face texture, assigned as the material's face
texture rather than as one of its numbered stages. It takes the Blender alpha when that is a
number below 0.99 and 0.4 otherwise, clamps the result to 0.15–0.7, and tints it `(0.06,0.07,0.08)` when a color
image exists or `0.12` times the base color when none does. That range and those tints come from the tool, not
from vanilla — a shipped light `CA` stage uses alpha `0.1`
(`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_lights.rvmat:99`) — so
verify the value against the target family in game.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Stage7: choose the env map by the specular of the parts that use it (added 2026-11-02, LL-571)

[EXACT][CLAIM-TEX-ENV-GROUND-TINT] Mean RGB of the lower (ground) and upper (sky) halves of vanilla env maps, mip 0 of the
256² files in `P:\DZ\data\data`, decoded with ImageToPAA (2026-11-02):

| Env map | Ground half | Sky half |
| --- | --- | --- |
| `env_land_optic_co` | 80 / 79 / 54 (blue 25 under) | 169 / 182 / 200 |
| `env_land_co` | 39 / 40 / 33 | 160 / 173 / 187 |
| `env_land_chrome_co` | 62 / 64 / 59 | 206 / 210 / 213 |
| `env_chrome_co` | 132 / 131 / 129 | 194 / 198 / 204 |
| `env_mirror_co` | 123 / 127 / 114 | 171 / 180 / 193 |
| `env_land_plastic_co` | 127 / 127 / 127 | 192 / 194 / 198 |

(claim: CLAIM-TEX-ENV-SILVER-OLIVE-INGAME) Historical, the project's own account with no versioned evidence: the vanilla Motorbike_02 body uses `env_land_optic_co`, with its red paint at
`_smdi` G median 5 (`map-conventions.md` §Calibrating against a vanilla asset of the same family). A mod body kept that env
with a silver paint raised to G/B 205/237: in game (2026-10-28) its side panels and tank read olive. With
`env_land_chrome_co` in the body rvmat the silver read neutral in game; the damage and light materials built from the base
rvmat inherited it.

[DESIGN]
- If your G stays near the vanilla asset's, keep its env. If you raise G toward mirror, measure the ground half of the env
  first instead of inheriting `env_land_optic_co` because the vanilla asset uses it.
- For mirror, chrome or silver with a high G, a neutral env such as `env_land_chrome_co`.
- The image is a flat picture of a sphere fixed to the world, not to the camera, and the images are not equally bright: see "Which environment
  image" in `pbr-to-super.md` (measured in game 2026-12-26).

## Plants, skin and hair (vanilla census, added 2026-12-27)

(claim: CLAIM-TEX-PLANT-SKIN-CENSUS) What vanilla writes. The constants of each shader work as a set, so copy the nearest vanilla material whole and change only the
maps; what each number does is after the table. Constants are medians.

| Shader (materials) | Maps | `ambient[]` / `diffuse[]` | `forcedDiffuse[]` / `emmisive[]` | `specular[]`, power |
| --- | --- | --- | --- | --- |
| `TreeAdv` (821), crowns and bushes | 1 `_no` or `_nohq`; 2 `_mca`, mostly on `tex1`; 3 `_dxt5` on `WorldPos` (419); 4 `_co` with data in red only (502), the wind mask | 0.1, 0.55, 0.39, 0.2 / 0.7, 0.7, 0.5, 1 | 0.565, 0.556, 0.47, 0.55 / 1, 1, 0.95, 0.25 | 0.034, 300 |
| `TreeAdvTrunk` (318), trunks | 1 `_no` or `_nohq`; 2 `_mc` on `tex1`; 3 `_dxt5` on `WorldPos` (111) | 0.02, 0.56, 0.15, 0.15 / 0.55, 0.5, 0.42, 1 | 0.129, 0.129, 0.13, 0 / 0, 0, 0, 1 | 0, 1 |
| `Grass` (122) | 2 `_nohq`; 3 `_co` on `tex1`; 256² | 0.45, 0.45, 0.325, 2 / 0.4, 0.4, 0.25, 1 | 0, 0, 0, 0 / 0, 0, 0, 1 | 0, 1 |
| `Skin` (244), survivor heads only | 1 `_nohq`; 2 `_mc`; 3 `_co`; 4 neutral `AS`; 5 `_smdi` (G 12, B 74 of 255); 6 `fresnel(0.5,0.3)`; 2048 × 1024 | 2, 2, 2, 1 / 0.29, 0.27, 0.25, 1 | 0.2, 0.4, 0.4, 0.1 / 0.8, 0.3, 0.65, 0.7 | 0.8, 30 |
| `SuperHair` (122) | the seven of `Super`; 5 `_smdi` (G 4.5, B 106 of 255) | 2, 2, 2, 1 / 1, 1, 1, 1 | 0, 0, 0, 0 / 0, 0, 0, 1 | 0.2, 80 |

- `TreeAdv` and `Tree` also move flags, nets and tarps with the wind: `engine-visual-levers.md`, "Cloth moved by the wind".
- Animals are plain `Super`; infected use `SuperHair` and `Super`. `Skin` appears only under `dz\characters\heads`.
- Photographed on a sphere, `SuperHair` answers like `Super`. `Skin` puts 3 to 5 times more light on its shaded side than a matt surface: that is
  what its `ambient[]`, `forcedDiffuse[]` and `emmisive[]` are for.

### What each number does in a plant (measured in game, added 2026-12-28)

(claim: CLAIM-TEX-PLANT-RUNTIME) Spheres with the constants of the table and one of them changed, photographed at midday, overcast and with a low sun. The light of the lit part against the
unchanged sphere, in that order:

| In `TreeAdv` (crowns) | Lit part | Note |
| --- | --- | --- |
| `diffuse[]` × 0.5 | 0.50, 0.57, 0.67 | the brightness of the leaf |
| `diffuse[]`, fourth number 0 | 0.15, 0.12, 0.25 | keep it at 1: a flat leaf was not drawn at all |
| `forcedDiffuse[]` 0 | 0.30, 0.47, 0.32 | most of the light of a leaf comes from here |
| `forcedDiffuse[]` 1.5 instead of 0.55 | 1.07, 1.01, 1.16 | it is already near its ceiling |
| `forcedDiffuse[]`, fourth number 0 | 0.06, 0.29, 0.12 | keep it over 0; 1 looks like 0.55 |
| `emmisive[]` 0 | 0.91, 0.64, 1.12 | the light that goes through the leaf: its shaded side falls to a quarter when overcast |
| `emmisive[]` 3 instead of 1 | 1.16, 1.61, 1.59 | the shaded side gets 2.2 to 2.5 times more |
| `ambient[]`, `specular[]` | 1 at midday and overcast | not worth touching |
| a dark `Stage2` (0.3) | 0.08, 0.07, 0.08 | it multiplies the colour, and more than its number says |

- **A crown glows in the shade on purpose.** Its shaded side is 5.6 to 8 times brighter than that of a white matt ball. On anything that is not a leaf it looks lit from inside.
- **`TreeAdvTrunk` answers to three things.** The first two numbers of `ambient[]` (0.3 in the first, or 1 in the second, give 1.35, 1.15 and 1.43), `diffuse[]` in proportion (half gives half) and
  `Stage2`. The other two numbers of `ambient[]`, `forcedDiffuse[]`, `emmisive[]` and `specular[]` change nothing that can be seen. It takes the layer projected from above
  (`engine-visual-levers.md`).
- **The cut of the leaf.** On a flat face with a soft alpha, `TreeAdv` and `Tree` cut with a hard edge where the alpha is about 0.24, so paint the leaf a little fuller than it has to look.
  `TreeAdvTrunk` ignores the alpha. `Super` blends it, and with `renderFlags[]={"AlphaTest128"}` cuts at about 0.5. `Grass` did not draw the face at all.
- **Every one of them draws one side only.** A leaf made of one plane needs its second face, turned round.

### What each number does in `Skin` (measured in game, added 2026-12-28)

(claim: CLAIM-TEX-SKIN-RUNTIME) The same test on the constants of a vanilla head. Lit part and shaded part at midday, against the unchanged sphere:

| Change | Lit, shaded | Note |
| --- | --- | --- |
| `ambient[]` 1 instead of 2 | 0.68, 0.78 | with a fourth number of 0, a third of the light |
| `diffuse[]` × 2 | 1.85, 1.41 | the tone of the skin |
| `forcedDiffuse[]` 0 | 0.97, 0.93 | almost nothing; its fourth number at 0.6 lights the shade 1.7 times |
| `emmisive[]` 0 | 0.79, 1.64 | the redness: without it the head is greyer. Overcast and with a low sun, 0.88 and 0.80 |
| `specular[]` 0 | 0.94, 1.06 | a thin shine, on the edge |
| `Stage5` G 0.5 instead of 0.05 | 1.56, 3.64 | a wet, waxy face: keep the vanilla `_smdi` |
| `Stage3` white | 2.55, 5.51 | it paints the face over with its colour: it is a second `_co`, not a mask |
| `Stage2` dark, opaque | 0.10, 0.28 | dirt and beard, as in any `_mc` |
| the four constants of `Super` | 1.34, 1.26 | harder, like plastic |

A second series, on a head with a reddish `Stage3`, gives the light of the whole face and of its lower part: `Stage3` black 0.73 and 0.65, and with its alpha at 0, 0.40 and 0.33, so its alpha counts;
`Stage5` with B at 0 instead of 0.3, 1.25 and 1.68; at 1, 0.93 and 0.98; with R at 0 instead of 1, 0.96 and 0.97. So a blue of 0 lights the shaded side, and from 0.3 up it hardly matters.

## Penetration materials

Collision LOD faces need a penetration `.rvmat` when bullet/surface behavior matters. The `.rvmat` references a `.bisurf`.

[EXACT] Vanilla pattern:

```cpp
surfaceInfo="dz\data\data\penetration\wood_desk.bisurf";
ambient[]={0.78799999,0.55000001,0,1};
diffuse[]={0.78799999,0.55000001,0,1};
forcedDiffuse[]={0,0,0,0};
emmisive[]={0,0,0,1};
specular[]={0,0,0,1};
specularPower=1;
PixelShaderID="Normal";
VertexShaderID="Basic";
```

Source: `P:\DZ\data\data\penetration\wood_desk.rvmat:1` to `:9`.

### Vanilla penetration materials to reuse (added 2026-11-30)

Vanilla already ships penetration materials for common surfaces under `P:\DZ\data\data\penetration\`, each with
`surfaceInfo` pointing at its `.bisurf`. Assign the matching one to the `FIRE_GEOMETRY` faces instead of authoring a
new `.bisurf` for a common material:

| Surface | Material | `surfaceInfo` line |
| --- | --- | --- |
| plastic | `dz\data\data\penetration\plastic.rvmat` | `:1` |
| wood (crates, doors, planks) | `dz\data\data\penetration\wood.rvmat` | `:1` |
| cloth | `dz\data\data\penetration\cloth.rvmat` | `:1` |
| concrete | `dz\data\data\penetration\concrete.rvmat` | `:1` |
| metal | `dz\data\data\penetration\metalplate.rvmat` | `:1` |
| building glass | `dz\data\data\penetration\glass_house.rvmat` | `:1` |

Verified: `plastic.rvmat:1`, `wood.rvmat:1`, `cloth.rvmat:1`, `concrete.rvmat:1`, `metalplate.rvmat:1` and
`glass_house.rvmat:1` all carry `surfaceInfo="dz\data\data\penetration\<name>.bisurf"` (the `.bisurf` name keeps its
original case inside the file, e.g. `metalPlate.bisurf` and `glass_House.bisurf`). Assign them to the collision/FIRE faces, not to the visual LOD.

Do not put a visual surface `.rvmat` into the fire slot on the assumption that any material works there. Fire
Geometry needs `surfaceInfo` → `.bisurf` (the six files above carry it at `:1`); a material without it leaves
bullets with the wrong impact response. What gets through 2 and 10 cm of each one: `dayz-model-pipeline`,
`references/lods-and-geometry.md`, "Fire Geometry LOD". Keep
the visual and penetration materials separate even when they share a base name.


## A root-level `uvTransform` does not reach a texture set by `SetObjectTexture` (SP-385)

Measured in-game 2026-09-10 (DayZ 1.29, SUB_BRZ s90). Single-variable A/B on one selection.

Two materials identical in every photometric field -- `ambient`, `diffuse`,
`emmisive[]={0.10,0.10,0.11,16}`, Stage1 NOHQ, Stage2 SMDI -- differing ONLY by a root-level
`uvSource="tex"` plus `class uvTransform` with `pos[]={0.5,0.5,0}`. Same selection, same code
path, same hardcoded terrain-layer texture applied with `SetObjectTexture`. The texture
rendered in exactly the same place under both. Half a tile of displacement would have
rearranged the image; nothing moved.

Cause: the material declares no `Stage0`. Its diffuse is not owned by the material at all --
it is the FACE texture, supplied by the `hiddenSelectionsTextures[]` slot or by
`SetObjectTexture`. The root `uvSource`/`uvTransform` governs the stages the material itself
declares, and the face-texture path does not pass through them.

Consequence: a material cannot pan, crop or window a texture that a script assigns. Any design
that plans to show a moving window over one large texture by swapping rvmats that carry
different transforms is dead in this form.

### A material with its own `Stage0` (photographed 2026-12-28)

(claim: CLAIM-TEX-STAGE0-RUNTIME) **On a face without a texture, the game takes the colour from `Stage0`, and there its `uvTransform` does count.** Photographed on flat faces with an image of four bands: repeated
three times and moved an eighth of the image, in `Super`, in `Super` written with `TexGen` classes and in `NormalMapSpecularMap`. So a set of light `.rvmat` files can show different windows of one
large image, and script changes the window with `SetObjectMaterial`.

- **The texture of the face wins.** If the face or its selection has one, `Stage0` is ignored. Leave the texture of the face empty in the model.
- A face with neither texture nor `Stage0` is drawn in a pale grey.
- **An empty texture uncovers it.** On a selection whose material has a `Stage0`, `""` in `hiddenSelectionsTextures[]`, no entry at all, or `SetObjectTexture(i, "")` showed the picture of `Stage0`, and a
  texture put from script covered it again.
- **A selection listed in `hiddenSelections[]` that gets neither texture nor material is not drawn**, even if the material of the model has a `Stage0`. It appeared as soon as script gave it a material with
  one (`SetObjectMaterial`). The same face with its selection out of the list was drawn from the start.
