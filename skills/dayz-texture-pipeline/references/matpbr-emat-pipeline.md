# MatPBR / .emat Pipeline (native PBR route)

Status: **community-verified, not Bohemia-documented**. Everything below comes from a
practitioner tutorial plus two real `.emat`/`.rvmat` example files, cross-checked against
one confirmed local fact (`PixelShaderID="CalmWater"` is a real vanilla shader ID, see
`P:\DZ\water\ponds\data\water_lake.rvmat`). **The section "Measured in game" is the exception:
it was photographed in DayZ on 2026-12-26 and 2026-12-27.** Nothing here has been run through Workbench, so
treat the rest as `[DESIGN]` until your own import confirms it. **For a metallic/roughness set,
start with the Super conversion of `pbr-to-super.md`:** photographed under the same light it
came out closer to the source than MatPBR did.

This is a second, parallel material route, not a replacement for the Super shader route
in `rvmat-cookbook.md`. It exists specifically for assets authored with a standard
metallic-roughness PBR texture set (Substance Painter/Designer, Quixel, purchased PBR
asset packs) where you want to plug the maps in with minimal channel-repacking, instead of
converting into SMDI (see `pbr-to-super.md` for that other path).

## When to use this instead of Super/.rvmat

| Use MatPBR when | Use Super (`rvmat-cookbook.md`) when |
| --- | --- |
| Source is an authored metallic/roughness PBR set (Substance, Quixel, AI-generated) | Source is already DayZ-suffix textures or you're cloning a vanilla material |
| Asset is a weapon, clothing item, vehicle, or building | Asset is terrain (MatPBR has no known terrain path — see Limitations) |
| You don't need damage/destruct overlay variation on this material | You need `healthLevels[]`-driven damage/destruct visuals (see config-and-damage.md) |
| You're fine with a larger packaged texture footprint | Mod size / texel budget is tight |

Confirmed working (per tutorial, unverified by this skill): weapons, clothing, vehicles,
buildings. Explicitly **not** solved: terrain.

## Required textures

Unreal Engine-style suffixes, distinct from the DayZ legacy vocabulary in
`map-conventions.md`:

| Suffix | Role | Notes |
| --- | --- | --- |
| `_albedo` | Base color | Equivalent role to `_co`, different pipeline |
| `_ao` | Ambient occlusion | One AO per model is usually enough — see sharing tip below |
| `_metallic` | Metalness | "Works but in limited capacity" per source tutorial — verify per-asset |
| `_normal` | Normal map, **DirectX** convention | Same Y- convention as `_nohq`; do not compress this map |
| `_roughness` | Roughness | Do not confuse with SMDI gloss — opposite convention, see below |

## Required companion files

Three files work together per material — this is the core structural difference from the
Super pipeline, which only needs one `.rvmat`:

1. **`.emat`** — contains the actual `MatPBR { ... }` shader definition and every texture
   map reference (as Resource IDs, not plain paths).
2. **`.rvmat`** — a stub containing only `PixelShaderID`/`VertexShaderID`. The example
   files use `CalmWater` (confirmed real vanilla shader ID, normally used for water). Why
   `CalmWater` specifically works as a passthrough is not explained by the source tutorial
   and has not been independently verified here — treat it as an empirically-observed
   recipe, not an understood mechanism.
3. **Environment cube map** — a 256×128 EDDS, imported with `GenerateCubemap` ticked and
   `TiledTexture` unticked in the Import Settings tab. A fully bright env map is reported
   to work better than a traditional dark-bottom one for most surfaces; a **darker** env
   map is reported to work better specifically on glass.
   Without it a metal comes out nearly white. A cube written by hand works too, also as a plain
   `.dds`: see "Measured in game".

**Critical naming rule**: the `.emat` and `.rvmat` must share the exact same file name
(differing only in extension). This is a hard requirement per the source tutorial, not a
convention — the engine pairs them by name.

## AO texture preparation

Default AO bakes render too dark in-game. Brightening recipe (Paint.NET, but portable to
any editor with a Screen blend mode):

1. Duplicate the AO layer.
2. Invert colors on the duplicate.
3. Set the duplicate's blend mode to `Screen`.
4. Flatten to a single layer.

## Importing into Workbench

1. Set up the file structure at the final destination — `.emat` and `.rvmat` must already
   have the matching name (see naming rule above).
2. Register and import both via DayZ Workbench.
3. Click each `.edds` in Workbench and confirm it imported correctly. If any failed:
   re-save the source as a 32-bit PNG (Paint.NET or equivalent) and re-import. Source
   tutorial does this preemptively for every texture to skip the failure-check step.
4. Select all `.edds` files **except the normal map** and re-import with `DXTCompression`
   (Import Settings tab, bottom right). Multi-select with Ctrl; a misclick means
   re-selecting the whole batch from scratch.
5. Open the `.emat` and copy each texture's Resource ID (the `{HEX16}` GUID Workbench
   generated on import) into the matching slot in the `.emat` file.

**GUID gotcha**: a texture's Resource ID is derived from its registered file path/name.
Renaming or moving a registered `.edds` breaks the GUID. To relocate a texture, move the
source PNG and re-import at the new destination instead of moving the registered file.

## Applying to an object

- Assign the `.rvmat` (the stub, not the `.emat`) as the Material — in Object Builder, in
  `config.cpp`, or via `SetObjectMaterial`.
- The `texture` field is ignored under MatPBR; leave it at its default value.

## Glass / transparency

Two methods from the source tutorial, reproduced as starting-point examples. The Resource
IDs below are the tutorial author's real GUIDs from their own project — regenerate your
own via the Workbench import steps above, do not reuse these verbatim.

Known caveats: doesn't handle overlapping transparent surfaces well (e.g. foliage), and
does not apply vertex animation the way the vanilla tree shader does.

### Method 1 — full-surface transparency (e.g. glass panes)

`Sort translucent` + `AlphaBlend`. Darker env map reported to work better here.

```
MatPBR {
 AlbedoMap "{107E0EF11826BF98}...glass_ca.edds"
 Sort translucent
 CastShadow 0
 ReceiveShadow 1
 Specular 0.1 0.1 0.1 0.5
 SpecularMul 0.05
 Diffuse 0.95 0.95 0.95 0.5
 BlendMode AlphaBlend
 NormalMap "{7E0685D245F77EF8}...glass_normal.edds"
 RoughnessMap "{9A31F3AB2ED461C8}...glass_roughness.edds"
 MetalnessMap "{E43FB2221EF03FF2}...glass_glass_metallic.edds"
 AOMap "{4EA7E41FBEECE7C7}...glass_ao.edds"
 EnvReflMap "{C67F75AABD568129}...env_landdark_co.edds" cube
}
```

### Method 2 — punch-through transparency (e.g. mesh, foliage with holes)

`AlphaTest` makes pixels below a threshold fully transparent. Uses the brighter env map.

```
MatPBR {
 AlbedoMap "{CD0D20E47EAAF7B4}...texture_albedo.edds"
 CastShadow 1
 ReceiveShadow 1
 SpecularMul 0.05
 AlphaTest 0.05
 NormalMap "{8C28C3AFF87D1AF7}...texture_normal.edds"
 RoughnessMap "{58B6DAB5DC14D87F}...texture_roughness.edds"
 MetalnessMap "{AE30B70648A7C2DE}...texture_metallic.edds"
 AOMap "{E66D5BFBF10675E1}...texture_ao.edds"
 EnvReflMap "{066623E928F029E6}...env_land_co.edds" cube
}
```

## Measured in game (added 2026-12-26)

(claim: CLAIM-TEX-MATPBR-RUNTIME) DayZDiag 1.30.164.484. Spheres with one `.emat` each, photographed under three lights next to a
GGX reference lit by the same sun and the same environment image. Errors are screen levels, 0 to 255.

**The pair works without Workbench.** Put `x.emat` next to `x.rvmat` (the `CalmWater` stub) in the same PBO and assign the `.rvmat` to
the selection. No import and no Resource ID: a plain path to a `.paa` is enough, with `/` or with `\`. At the root of the mod or in a folder of it, set by `hiddenSelectionsMaterials[]`, by `SetObjectMaterial` with the
path of the `.rvmat` or on the face of the model: every way showed the picture (2026-12-29). Without the `.emat` the face is water: with something close behind it, it looks as if it were not there. A loose `x.emat` in
`Graphics\Materials\water\` of the client's profile folder is found too when the mod has none, which saves a repack while trying numbers.

```
MatPBR {
 AlbedoMap "MyAddon/data/x_dxt1.paa"
 NormalMap "MyAddon/data/x_no.paa"
 RoughnessMap "MyAddon/data/x_r_dxt1.paa"
 MetalnessMap "MyAddon/data/x_m_dxt1.paa"
 AOMap "MyAddon/data/x_ao_dxt1.paa"
 EnvReflMap "MyAddon/data/env_cube.dds" cube
}
```

**Without `EnvReflMap` a metal is a pale, flat object** whose roughness changes almost nothing: steel of roughness 0.05 to 0.95 shows at
232 to 242 at midday, where the reference goes from 66 to 144. Error against the source, midday / overcast / low sun:

| Maps as they come from a PBR tool | `MatPBR`, no cube | `MatPBR` with a cube |
| --- | ---: | ---: |
| steel, roughness 0.05 to 0.25 | 160 / 45 / 147 | 63 / 16 / 48 |
| steel, roughness 0.35 to 0.95 | 110 / 29 / 122 | 47 / 10 / 37 |
| grey non-metal | 38 / 13 / 37 | 21 / 6 / 10 |

Why it is off, fitted on steel spheres:

- **The roughness map is used unsquared.** The highlight is as wide as GGX with alpha equal to the value of the map (0.35 gives 0.35,
  0.5 gives 0.5), where PBR tools square it. Everything looks rougher in the sun than the source.
- **The sun is about twice as strong** as the reference, and the cube 1.6 to 1.85 times as bright by day and 0.3 to 0.4 under clouds.
- **Rougher surfaces read smaller levels of the cube**: with a 64² cube, level 1.25 up to a roughness of 0.35, 2 at 0.5, 3 at 0.65 and
  about 3.4 from 0.8. The levels have to be blurred beforehand; the plain halves that a tool makes stay too sharp.

**Maps corrected for it help a lot and still lose to Super.** Square the roughness map before converting it, and blur level L of the cube
for a roughness of √(L / 4). Photographed, next to the Super conversion of the same sources:

| Corrected maps | `MatPBR` | Super, `--profile physical` |
| --- | ---: | ---: |
| steel, roughness 0.2 to 1, `SpecularMul 1` | 27 / 12 / 25 | 10 / 5 / 9 |
| the same with `SpecularMul 0.5` | 17 / 19 / 19 | |
| **the same with `SpecularMul 0.7`** (added 2026-12-28) | 12 / 16 / 12 | |
| five textures that are metal all over, `SpecularMul 0.7` | 15 / 18 / 14 | 14 / 7 / 12 |
| the same with `SpecularMul 0.5` | 19 / 21 / 20 | |
| five textured non-metals, `SpecularMul 0.5` | 12 / 8 / 14 | 7 / 3 / 7 |
| the same with `SpecularMul 0.7` | 14 / 8 / 12 | |

**Write `SpecularMul 0.7` for metal.** With 1, steel is 25 levels too bright in the sun and 9 too dark under clouds; with 0.5 it is 13 to 18 too dark in all three lights; with 0.7 it is 4 to 5
too bright in the sun and 15 too dark under clouds, which no single number cures. In non-metals it makes little difference. A metallic map that comes from a greyscale PNG breaks in ImageToPAA without an
error (see SKILL.md): where the whole part is metal, use a plain white one saved as RGB.

**A cube without Workbench.** Uncompressed 32-bit BGRA, six square faces in the order +X −X +Y −Y +Z −Z, with all levels down to 1×1:

- `.dds`: the standard cube map file (`DDSCAPS2_CUBEMAP` and the six faces, `0xFE00`), each face followed by its own levels. It loads with
  and without the word `cube`.
- `.edds`: one block per level, smallest first, with the six faces together in that block. One block per face did not load, in either order.
- A flat `.paa` as `EnvReflMap` shows the image on one patch and black on the rest.

What the other properties do, as the mean level of a steel sphere of roughness 0.35 without a cube:

| Change | Midday | Overcast | Low sun |
| --- | ---: | ---: | ---: |
| none | 239 | 91 | 225 |
| `Color 0.38 0.38 0.38 1` (multiplies the albedo) | 188 | 58 | 167 |
| `SpecularMul 0` | 96 | 73 | 98 |
| no maps at all: `Color`, `RoughnessDebMul 0.35`, `MetalnessDebMul 1` | 151 | 43 | 132 |

At night a sphere with a cube does not glow, and it answers to a spotlight.

**Added on 2026-12-27**, photographed in the same way:

- **`EnvReflMap "$nearestCube"` and `"$currentCube"` gave no reflection** out in the open. Ship a cube.
- `Emissive 0.3 0.05 0.05 1` added the same light to the three channels, not red.
- **A number does not replace a map** (2026-12-30): `RoughnessValue` and `MetalnessValue` are not words of `MatPBR` ("Unknown keyword/data" in the log), and a ball that had them in place of its two maps came out as a flat
  disc of one colour.
- **Binarize has to find the stub too** (2026-12-30): a ball whose `.rvmat` it did not find showed the plain texture, matt, with the `.emat` in the PBO. Faces compiled with a plain `Super` take a MatPBR from the config, relief
  included (`dayz-pbo-build/SKILL.md`, "What an empty material does in game").
- `SpecularPower` is not a word of `MatPBR`: the log answers "Unknown keyword/data". `MatMulti` warns that it takes no texture with alpha test.
- **Other classes, with the same stub**: `MatSuper`, `MatSuperExt`, `MatSkin`, `MatTreeCrown` and `MatBasic` draw. `MatSimplePBR` is dark or black without a
  cube. `MatGeneric` comes out broken.
- **`MatSuper` is the `Super` shader with names instead of stages**: `AlbedoMap`, `DetailMap`, `MacroMap`, `ASMap`, `SMDIMap`, `EnvReflMap "dz/data/data/env_land_co.paa"`,
  `EmissiveMap`, `Color`, `Specular`, `SpecularPower` and `Emissive`. The reason to write one instead of an `.rvmat` is that a script can change its values while the
  game runs (`engine-visual-levers.md`, "Material values from script").
- **Write `Specular` in every `MatSuper`: its default is a wide white glare of the sun.** With only an `AlbedoMap`, or with `Color` or nothing, a flat face in the midday sun comes out pure white with a halo, whatever the
  picture: 21 slabs of 21, and the centre of the sphere with the same file is at 243 of 255. `Specular 0 0 0 1` brings the picture back. `SpecularPower 100` alone does not, and with `Specular 0.1 0.1 0.1 1` it is still washed
  out (197 against 57 to 90 of the same picture in a `Super` `.rvmat`). With an `SMDIMap` of 1, 0.04, 0.3 the colours are pale, and right with `Specular 0.1 0.1 0.1 1` as well.
- **Any `.emat` is dearer to draw than an `.rvmat`.** 30 copies of a model with 20 materials took 24 to 30 ms a frame against 8 to 13 (same file, "What a
  material costs to draw").

No published mod seems to use `MatPBR`: a text search of 4,136 PBOs of the
Workshop installed on one machine found none (2026-12-26).

## Known limitations (from source tutorial — treat as hard constraints, not tips)

- **No `_mc`/DamageSystem overlay support.** The Super-shader damage/destruct pattern in
  `config-and-damage.md` (Stage3 macro overlay inside one material) does not apply to
  MatPBR — there is no Stage system at all. **`healthLevels[]` does swap whole materials**: an item that went
  from one MatPBR to another, to a Super and back, and another from Super to MatPBR, changed at every level
  and recovered with its health (photographed 2026-12-30). So a damaged look is a second `.emat` with its own
  maps. Name the `.rvmat` stub of the pair in the levels, never the `.emat`.
- Metallic response is limited/inconsistent — verify visually per asset, don't assume it
  matches the source PBR tool's preview. Measured above: the metal is far too bright, and nearly white without a cube.
- Total texture size is typically larger than the equivalent Super/SMDI material.
- Surfaces meant to show a clear env-map reflection need to be darker, or should use the
  traditional Super/`.rvmat` route instead — MatPBR's reflection response doesn't handle
  bright reflective surfaces as well.
- No terrain path found by the source author.

## Tips

- **Share maps across model parts** when the underlying surface is identical: `_roughness`/
  `_metallic`/`_normal` change the reflection response, so keep those per-material, but
  `_ao` is usually the same across a whole model — one AO map per model, not per part,
  cuts mod size.
- **Resolution budget**: 2K standard, 1K for small objects. 4K is supported and looks
  better but is 16× the pixel count of 1K and 4× that of 2K — costs real players load
  time/VRAM on lower-end hardware and slower storage.
- **Do not compress the normal map.** Compression loses significant detail, and metallic
  response is reported to look better when the normal isn't perfectly flat.
- **License check before using AI-assisted or purchased PBR sets.** Some purchased models
  explicitly forbid AI-assisted texture generation/editing in their license — check before
  feeding vendor textures to an AI tool.

## Evidence

- Two real example files supplied by the user (`.emat` + `.rvmat` pair), read directly —
  confirmed the `MatPBR { AlbedoMap / NormalMap / RoughnessMap / MetalnessMap / AOMap /
  EnvReflMap }` block shape and the `{HEX16}` Resource ID format.
- `PixelShaderID="CalmWater"` confirmed as a real, currently-used vanilla shader ID via
  local grep: `P:\DZ\water\ponds\data\water_lake.rvmat:1-2` (and 12 other vanilla water
  `.rvmat` files in the same tree).
- [EXACT][CLAIM-TEX-EMAT-VANILLA-CENSUS] `.emat` is a vanilla format, but no vanilla file uses `MatPBR` (corrected 2026-12-26 and 2026-12-27; an
  earlier version said that `.emat` does not appear under `P:\DZ`). The extracted vanilla tree has 207: 191 under `P:\graphics`, 5 under
  `P:\system` and 11 under `P:\DZ` (`data\data\antiwater.emat`, 4 in `water_bliss`, 3 in `water_sakhal` and 3 `MatOceanOld`
  `sakhal_sea*.emat` in `worlds\sakhal`). The classes under `P:\graphics` are `Particle`, `ParticleSprite`, `material`, `MatWaterPool`,
  `MatOceanOld` and post-process effects.
- The same-name pairing has a vanilla precedent: `P:\DZ\data\data\antiwater.emat` (`MatWaterPool { Color 1 1 1 1 / AntiWater 1 }`) sits
  next to `antiwater.rvmat`, whose only content is `PixelShaderID="CalmWater"` and `VertexShaderID="CalmWater"`, the same stub as here.
- This skill's own multi-agent web research (2026-07-13) found zero independent
  confirmation of a native PBR shader path in DayZ's public documentation — the entire
  `.emat`/MatPBR mechanism is sourced from a single practitioner tutorial. Corroborate
  further (official patch notes, other modders' write-ups) before treating any specific
  claim in this file as settled.
