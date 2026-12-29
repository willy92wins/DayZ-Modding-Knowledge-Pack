# DayZ Model Tools 1.37.2 harvest for dayz-texture-pipeline

> **Third-party source.** "DayZ Model Tools" is a Blender add-on (version 1.37.2, MIT licence, archive sha256
> `ddbf6e2f7a558fceb6ce6638dd10e4220741f989f655e458afaebb67061c84db`). Citations are `path:line` relative to
> the add-on root `dayz_model_tools/`.
>
> **Evidence level.** Every item below was read from the add-on's source. This pack has not verified any of it
> against the vanilla game data or in game. Upstream's own "verified in game (DayZ 1.30)" statements are tagged
> `[UPSTREAM-CLAIM]`. Treat each item as a lead: verify it before relying on it. Harvested 2026-11-29.
>
> Tags: `[UPSTREAM-CODE]` a constant or template literally present in the add-on's code; `[UPSTREAM-CLAIM]`
> something its changelog, comments or docs state; `[INFERRED]` deduced by the reader. Code blocks are `[DESIGN]`.

## What is worth taking

- The `_smdi` recipe is the most portable piece: a literal metallic/roughness→specular/gloss formula with
  `METAL_PEAK = 0.32`, plus deterministic sibling-map discovery that turns loose ORM/ARM/roughness/
  metallic/AO files into channels.
- The resolution precedence — linked nodes first, sibling files second, `_gloss` inverted — is a reusable
  normalization step for imported glTF/FBX material graphs.
- A complete headless PBR→rvmat sequence exists end to end (`build_material`): a skeleton worth reading,
  not gospel — its per-surface constants contradict the skill's rule against invented stage constants.
- Literal rvmat templates for Super, glass and procedural colour, with every stage in order.
- Concrete emissive, vehicle light, damage and destruct recipes, including `_on.rvmat` with
  `emmisive[]={6,6,5.5,1}` and health levels `{1.0, 0.7, 0.5, 0.3, 0.0}`.
- The reticle composer is a `bpy` + `numpy` algorithm (it loads and saves through `bpy.data.images`) that turns a
  flat PNG into a masked, alpha-bearing overlay ready for PAA conversion.
- Blender-side conventions (material custom properties, proxy triangles, LOD validation, batch-export guards) are
  cheap to reuse if you build a Blender pipeline, though most of it is model work rather than texture work.

## Surface classification and per-surface rvmat constants

`surface_of()` resolves a surface type in a fixed order `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rvmat_builder.py:205-229`, `dayz_model_tools/modules/rvmat_builder.py:41-51`):

1. Manual property `material.dayz_surface`, if it is one of `SURFACES`.
2. The `WORDS` regex applied to "material name + image name".
3. `Transmission > 0.5` → `GLASS`.
4. The `KIND_DEFAULT` value for the model type is computed, then `metal_hint` can override it before it is
   returned: `metal_hint > 0.5` → `METAL`; `metal_hint < 0.3` with a default of `METAL`/`PAINT` → `PLASTIC`;
   otherwise the default is returned.

Inside the `WORDS` loop only, a `GLASS` name match is skipped (`continue`) when the same text matches
`opaque|mirror|frame|_ram\b|rameno`, and the loop moves on to the next pattern
(`dayz_model_tools/modules/rvmat_builder.py:207-221`). That skip bars only classification by that name match: the
manual property has already returned before the loop, and `Transmission > 0.5` is tested after it, so the same
material can still end up `GLASS` by either of those routes.

Default surface by model type `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:53`):

```
KIND_DEFAULT = {weapon: METAL, clothing: CLOTH, item: PLASTIC, vehicle: PAINT, building: STONE}
```

The UI vocabulary of the surface picker `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:36-38`) is a
tuple `(key, Czech label, description)` with: AUTO, METAL (Kov), PAINT (Lak), PLASTIC (Plast), RUBBER (Guma),
WOOD (Dřevo), LEATHER (Kůže), CLOTH (Látka), STONE (Kámen a beton), GLASS (Sklo). This is internal tool vocabulary,
not a DayZ rule.

The changelog describes the user-facing side of the same feature `[UPSTREAM-CLAIM]`
(`dayz_model_tools/CHANGELOG.md:23`): the Material Manager's active material has a **"Surface (rvmat)"** option;
the plugin guesses the surface from name, maps and model type, and the user can force it manually (e.g. Wood for a
wooden stock). The panel shows which surface the last build used.

### `SURFACES` constants per surface

Table T01. Source: `dayz_model_tools/modules/rvmat_builder.py:25-35` `[UPSTREAM-CODE]`. `fresnel` includes its
`#(ai,...)` prefix. The `base`, `gloss` and `metal` columns are the numeric constants passed to the builder.

| Surface | power | fresnel | base | gloss | metal | damage macro | destruct macro |
|---|---|---|---|---|---|---|---|
| METAL | 100 | `#(ai,64,64,1)fresnel(1.82,0.71)` | 0.10 | 0.50 | 1.0 | generic_damage_mc | generic_destruct_mc |
| PAINT | 150 | `#(ai,64,64,1)fresnel(1,0.8)` | 0.22 | 0.65 | 0.0 | generic_damage_mc | generic_destruct_mc |
| PLASTIC | 80 | `#(ai,64,64,1)fresnel(1,0.8)` | 0.10 | 0.45 | 0.0 | generic_plastic_damage_mc | generic_destruct_mc |
| RUBBER | 30 | `#(ai,32,128,1)fresnel(0.6,0.6)` | 0.05 | 0.25 | 0.0 | generic_damage_mc | generic_destruct_mc |
| WOOD | 50 | `#(ai,32,128,1)fresnel(0.6,0.6)` | 0.06 | 0.35 | 0.0 | generic_wood_damage_mc | generic_wood_destruct_mc |
| LEATHER | 70 | `#(ai,64,64,1)fresnel(0.85,0.36)` | 0.09 | 0.40 | 0.0 | generic_damage_mc | generic_destruct_mc |
| CLOTH | 60 | `#(ai,64,64,1)fresnel(0.85,0.36)` | 0.05 | 0.25 | 0.0 | generic_damage_mc | generic_destruct_mc |
| STONE | 20 | `#(ai,32,128,1)fresnel(0.6,0.6)` | 0.03 | 0.15 | 0.0 | generic_damage_mc | generic_destruct_mc |
| GLASS | 2500 | `#(ai,32,128,1)fresnel(2.86,0.1)` | 0.17 | 1.0 | 0.0 | — | — |

The author says these were derived from vanilla (`m4_body`, `mosin_9130`, `300roundbox`, `bdu_jacket`, `niva_glass`)
`[UPSTREAM-CLAIM]` (`dayz_model_tools/modules/rvmat_builder.py:4-5`), but no specific `.rvmat` is cited. Treat the
table as a starting point to recalibrate against a vanilla asset of the same family, not as measured constants.

Damage/destruct macro names `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:25-35` fields `dmg`/`des`,
`dayz_model_tools/modules/rvmat_builder.py:20`, `dayz_model_tools/modules/rvmat_builder.py:368`):
METAL/PAINT/RUBBER/LEATHER/CLOTH/STONE → `generic_damage_mc` + `generic_destruct_mc`; PLASTIC →
`generic_plastic_damage_mc` + `generic_destruct_mc`; WOOD → `generic_wood_damage_mc` + `generic_wood_destruct_mc`;
GLASS → empty strings (glass uses the vehicle damage path). The macros are written as `.paa` under
`CH = dz\characters\data\`.

### `WORDS` surface keywords

Table T02. Regex applied to material name + image name. Source: `dayz_model_tools/modules/rvmat_builder.py:41-51`
`[UPSTREAM-CODE]`.

| Surface | Regex |
|---|---|
| GLASS | `glass\|lens\|window\|windw\|windshield\|windscreen\|sklo\|okno\|glas\|vitre\|vetro\|стекл` |
| RUBBER | `rubber\|tire\|tyre\|guma\|pneu\|резин` |
| WOOD | `wood\|oak\|walnut\|birch\|plank\|timber\|dreve\|dřev\|drev\|дерев` |
| LEATHER | `leather\|kuze\|kůže\|кож` |
| CLOTH | `cloth\|fabric\|strap\|sling\|cordura\|nylon\|canvas\|textile\|latka\|látk\|ткан` |
| PAINT | `paint\|carpaint\|lak\|body_paint` |
| STONE | `concrete\|brick\|stone\|plaster\|beton\|cihl\|kamen\|kámen\|бетон` |
| METAL | `metal\|steel\|iron\|chrome\|alu\|brass\|copper\|barrel\|bolt\|ocel\|kov\|желез\|метал` |
| PLASTIC | `plastic\|polymer\|plast\|пласт` |

A `GLASS` name match is skipped, within the `WORDS` loop only, when the text matches
`opaque|mirror|frame|_ram\b|rameno`; that does not exclude `GLASS` by the manual property or by transmission
`[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:207-221`).

## PBR map resolution: sibling discovery and graph walking

Given a base colour texture, `siblings()` strips the colour portion of the name and looks for same-prefix image
files `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:135-144`,
`dayz_model_tools/modules/rvmat_builder.py:147-168`):

- Colour-name strip regex `COLOR_WORDS = (base_?colou?r|albedo|diffuse|colou?r|_col|_bc|_co|_d|_basecolor)$`.
- Candidate extensions: `.png, .jpg, .jpeg, .tga, .tif, .tiff, .bmp`.
- Remaining suffix (`rest`) must be ≤ 32 characters.
- If stripping the colour words leaves the stem unchanged (no colour suffix found), no siblings are returned.
- Channel rules per matched suffix are in table T03 below.

The changelog states the same convention from the user's point of view `[UPSTREAM-CLAIM]`
(`dayz_model_tools/CHANGELOG.md:19`): maps the FBX does not plug in are found next to the colour texture by suffix —
`Gun_BaseColor → Gun_Roughness, Gun_Metallic, Gun_AO, Gun_ORM`.

### `SIBLINGS` channel map

Table T03. Source: `dayz_model_tools/modules/rvmat_builder.py:136-143` `[UPSTREAM-CODE]`.

| Name pattern | Channels |
|---|---|
| `occlusion_?roughness_?metal(lic\|ness)?` / `_orm` / `_arm` | ao=R(0), rough=G(1), metal=B(2) |
| `metal(lic\|ness)?_?roughness` / `_mr` | rough=G(1), metal=B(2) |
| `roughness` / `_rough` / `_r` | rough=gray (mean RGB, -1) |
| `glossiness` / `_gloss` / `_g` | gloss=gray, inverted when used |
| `metal(lic\|ness)?` / `_metal` / `_m` | metal=gray (-1) |
| `ambient_?occlusion` / `occlusion` / `mixed_?ao` / `_ao` | ao=gray (-1) |

### Walking upstream through the node tree

`_walk(inp)` follows the BSDF input socket upward for up to 10 hops `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rvmat_builder.py:79`, `dayz_model_tools/modules/rvmat_builder.py:88-112`):

- Traverses `TEX_IMAGE` nodes.
- Traverses `Separate RGB/Color/XYZ` nodes, which fix the channel by `sock.name` via `_CHANNEL`
  (`R/Red/X=0, G/Green/Y=1, B/Blue/Z=2` for those outputs).
- Toggles the inverted flag at an `Invert` node.
- Passes through `Normal Map`/`Bump` nodes without fixing a channel from them, following their linked inputs.
- Returns `(image, channel, invert)` or `None`.
- At a `TEX_IMAGE` node, and only while the channel is still unresolved (`ch is None`), an `Alpha` output socket
  fixes the channel to 3; any other texture output gives -1 (mean RGB).

For glTF imports, `_occlusion_input` looks for a `GROUP` node with an input named `Occlusion` that is linked — the
point where Blender's glTF importer exposes the AO `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rvmat_builder.py:125-132`).

### Resolution precedence

For `metal`/`rough`, the builder first tries `_walk` on the BSDF socket, then fills gaps from `siblings(...)`
`[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:260-277`). A `_gloss` map is used only when there is
no `rough`, and is converted to roughness **inverted** (`(img, ch, True)`); direct `metal`/`rough`/`ao` siblings are
used without inversion. Node occlusion (`_occlusion_input`) also enters before the siblings.

### Whole-word texture assignment (from the changelog)

`[UPSTREAM-CLAIM]` (`dayz_model_tools/CHANGELOG.md:145`): a texture is assigned only to a material that shares a
**whole word** of the name; **generic words such as `car`/`diffuse`/`material` do not count**, so a foreign texture no
longer lands on paint or glass. A material with no texture receives its own colour converted to sRGB. Textures are
also searched in **subfolders up to depth 3** and **above the `source/` folder**. Upstream reports validating this on
a Dodge (28 materials), a house, an AK, a knife and a Russian soldier.

`[UPSTREAM-CLAIM]` (`dayz_model_tools/CHANGELOG.md:141`): with generic material names (`Material.001`, `lambert2`)
the **object name** is used instead; a file that contains the word of **another part** (`Glock_Slide` inside
`Glock_Frame`) is **not** assigned.

## `_smdi` packing and the metal→specular formula

`_smdi` is generated as a 4-channel texture with `R=1`, `G=specular strength`, `B=gloss` (`gloss = 1 - rough`)
`[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:317-333`,
`dayz_model_tools/modules/rvmat_builder.py:328`, `dayz_model_tools/modules/rvmat_builder.py:331`). If metal and
gloss are scalars, it is emitted as a procedural texture `#(argb,8,8,3)color(1,spec,gloss,1,SMDI)`; if they come
from a map, a `_smdi` PNG is baked.

The concrete formula `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:39-40`,
`dayz_model_tools/modules/rvmat_builder.py:318-326`):

```
spec = (base + (METAL_PEAK - base) * clip(metal, 0, 1)) * (0.35 + 0.65 * clip(gloss, 0, 1))
METAL_PEAK = 0.32
```

`gloss = 1 - rough` when a roughness map exists; with no map, `gloss = S['gloss']` (the surface constant) when
`rough_val` counts as default — `not isinstance(rough_val, float) or abs(rough_val - 0.5) < 1e-4` — or
`1 - rough_val` otherwise. The code comment states that the SMDI G of a
matte vanilla weapon measures 0.10–0.18 and polished steel 0.3–0.5 `[UPSTREAM-CLAIM]`.

Map vs scalar `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:327-333`): if `metal` or `gloss` are
per-pixel arrays, `_smdi.paa` is baked; if PAA conversion fails it falls back to a constant built from the mean
(`np.mean`). Channel `R` stays at 1 in every case.

The changelog confirms the input side `[UPSTREAM-CLAIM]` (`dayz_model_tools/CHANGELOG.md:17`): the `_smdi` map is
generated from the source PBR **Metallic and Roughness** maps (metal shines, matte plastic does not), and it also
works with packed **ORM and metallicRoughness** maps (several channels in one file).

## Normals

The add-on always flips the green channel before saving `_nohq`, without checking the source convention
`[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:298` calls `_save_png(normal, png, True, calm=calm)`,
whose third argument is `flip_green` at `dayz_model_tools/modules/clothing_package.py:296`; the inversion itself is
at `dayz_model_tools/modules/clothing_package.py:306`). The inversion is unconditional. This is not a contradiction
of the skill's colour-space rule, but it does not perform the source measurement the skill requires either.

Before saving a normal PNG, the clothing pipeline applies `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/clothing_package.py:287-308`, `dayz_model_tools/modules/clothing_package.py:259-260`),
in this order:

- Resize to a power of two, each dimension capped at 2048.
- Force alpha to 1.0 unless `keep_alpha` (the code comment reserves transparency for `_ca`: glass, netting,
  foliage).
- If `calm`, `_calm_normals` smooths and limits XY tilt (`limit=0.35`, `strength=0.7`).
- If `flip_green`, invert the green channel: `px[1::4] = 1.0 - px[1::4]`.

## Texture suffix set and the `build_material` pipeline

Full PBR→rvmat pipeline `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:253-356`). For one material
it returns `(texture_path, params, surface)`. Sequence:

1. `_bsdf` → colour/normal from the Principled BSDF.
2. `siblings(color)` finds maps on disk.
3. Resolve `metal`/`rough` from linked nodes or siblings, and `ao` from the glTF group or a sibling.
4. Compute `metal`/`rough`/`ao` as arrays.
5. `surface_of`.
6. Alpha cut.
7. Write `_ca`/`_co` and `_nohq` (only when `tools` is set and the PAA conversion succeeds).
8. Glass → special branch, which returns at once with procedural DT/MC/AS/SMDI stages; steps 9–11 do not run
   for glass.
9. SMDI (map or scalar).
10. AS (map or `1,1,1,1,AS`).
11. Emissive.
12. Build the params dict with stages in order `[_nohq, DT, MC, as, smdi, fresnel, ENV]`.

It is headless except for `bpy` (to read/bake images) and `numpy` (for the array algebra).

Texture suffix set emitted per material `[UPSTREAM-CODE]` (`dayz_model_tools/modules/clothing_package.py:317-332`,
`dayz_model_tools/modules/clothing_package.py:322`): `_co`/`_ca`, `_nohq`, `_smdi`, `_as`, plus a `.rvmat` per
surface, plus `_damage` and `_destruct` rvmats. A material reused several times shares a single texture. `calm=True`
is set when a finger group exists (`lefthandindex1`/`righthandindex1`).

### Suffix origin in the code

Table T06. Source: `dayz_model_tools/modules/rvmat_builder.py` `[UPSTREAM-CODE]`.

| Suffix | Contents | Condition / citation |
|---|---|---|
| `_co` | opaque colour | no alpha cut, `dayz_model_tools/modules/rvmat_builder.py:292` |
| `_ca` | colour with alpha | `blend_method!=OPAQUE` + alpha linked + a colour image present (`color is not None`), `dayz_model_tools/modules/rvmat_builder.py:286-295` |
| `_nohq` | normal | if `Normal` exists, `dayz_model_tools/modules/rvmat_builder.py:296-300` |
| `_smdi` | R=1, G=spec, B=gloss | if metal/gloss per pixel, `dayz_model_tools/modules/rvmat_builder.py:327-333` |
| `_as` | AO in G, R/B/A=1 | if AO exists, `dayz_model_tools/modules/rvmat_builder.py:334-340` |
| `_damage` | non-glass: base rvmat with UV4x macro in Stage3, spec×0.7; glass: Stage1/Stage5 replaced (see below) | `dayz_model_tools/modules/rvmat_builder.py:359-372` |
| `_destruct` | non-glass: base rvmat with UV4x macro in Stage3, spec×0.35; glass: Stage1/Stage5 replaced (see below) | `dayz_model_tools/modules/rvmat_builder.py:359-372` |

For `GLASS`, `damage_params` returns before the Stage3 macro/specular branch: it replaces Stage1 with
`glass_ruined_nohq.paa` and Stage5 with `glass_damaged_smdi.paa` (`_damage`) or `glass_ruined_smdi.paa`
(`_destruct`), both under `dz\vehicles\data\` `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rvmat_builder.py:362-366`).

### Colour fallback for the returned texture

`[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:200-201`,
`dayz_model_tools/modules/rvmat_builder.py:301-303`, `dayz_model_tools/modules/rvmat_builder.py:315-316`,
`dayz_model_tools/modules/rvmat_builder.py:352-356`): on the non-glass path (glass has already returned), if
`texture` is still unset after the colour write, it is
set to `#(argb,8,8,3)color(base_rgb,1,CO)` and returned as the first element of
`return texture, params, surface`. No entry of `params['stages']` uses that `CO` value; the stages stay the
separate list in `params`. `base_rgb` is the BSDF `Base Color` converted to sRGB (`_srgb`), or
`(0.45,0.45,0.42)` by default. `_srgb` uses the IEC curve: `12.92*c` if `c<=0.0031308`, otherwise
`1.055*c^(1/2.4)-0.055`.

### Emissive formula

`[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:341-351`):
`emissive = min(color * strength * 2.0, 6.0)` per channel, alpha 1. Applied only if `max(color) > 0.01` and
`strength > 0`. The comment says the lit lamp of a vanilla car has `emmisive` ≈ 6. Compatible with Blender 4.0: it
looks for `Emission Color` or `Emission`.

### Reading pixels as arrays

`[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:178-197`): `_pixels(image,w,h)` validates with
`_usable_image`, copies the image, rescales to `(w,h)` if different, reads `pixels.foreach_get` into an
`np.float32`, and returns `(h,w,4)`. `_channel(image,ch,inv,w,h)`: if `ch==-1` average RGB, otherwise take channel
`ch`; apply `1.0 - a` if `inv`. Depends on `numpy` and `bpy` (not the UI).

## Glass, emissive, vehicle lights and damage/destruct materials

### Glass preset

The literal glass template `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:305-314`):
`ambient=(0.75,0.75,0.75,0.125)`, `diffuse=(0.3,0.3,0.3,0.5)`, `forcedDiffuse=(1.4,1.4,1.4,0.24)`,
`emmisive=(0,0,0,1)`, `specular=(0.172,0.172,0.172,1)`, `power=2500`, `renderFlags=['noZwrite']`, stages
`[_nohq, DT, MC, AS, SMDI, fresnel(2.86,0.1), ENV]` — the first five stages with `uv=1`, the fresnel and ENV
stages with `uv=None` (emitted as `uvSource="none"`). If there is no texture with a cut alpha, it
generates a procedural `color(tint,alpha,CA)` with `alpha` clamped between 0.15 and 0.7; `tint` is
`0.12 * base_rgb` when there is no colour image, otherwise `(0.06, 0.07, 0.08)`. The exact stage list is
reproduced in P04.

### Vehicle damage/destruct/light extras

`extra_rvmats` copies the base rvmat and generates `_damage` (diffuse and ambient `0.75,0.72,0.7,1`) and
`_destruct` (`0.25,0.23,0.22,1`) by regex substitution, skipping a suffix whose `.rvmat` file already exists
on disk; for the light slot it generates `_on` with `emmisive[]={6,6,5.5,1}`
`[UPSTREAM-CODE]` (`dayz_model_tools/modules/vehicle_fit.py:1614-1628`,
`dayz_model_tools/modules/vehicle_fit.py:1065-1066`). Vehicle health uses 5 levels `{1.0, 0.7, 0.5, 0.3, 0.0}`
mapping to normal/damage/destruct.

The light slot is the mode of the `material_index` of the `light_left`/`light_right` faces; only that rvmat becomes
`_on`. If there are no lights, slot 0 is used `[UPSTREAM-CODE]` (`dayz_model_tools/modules/vehicle_fit.py:777-778`,
`dayz_model_tools/modules/vehicle_fit.py:1626-1628`).

Glass in vehicles is detected in `rvmat_builder` by a "transparent colour `_CA` and rvmat per vanilla `niva_glass`,
including damage"; `write_materials` receives the `'vehicle'` context to apply that route `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/vehicle_ui.py:52-53`).

### ImageToPAA invocation

`[UPSTREAM-CODE]` (`dayz_model_tools/modules/clothing_package.py:311-314`,
`dayz_model_tools/modules/clothing_package.py:326-327`):
`tools\Bin\ImageToPAA\ImageToPAA.exe <png> <paa>`, timeout 300 s; success = the `.paa` exists. The texture path in
the rvmat is `{game_prefix}\data\{stem}` with `stem=<meshname>_<i>`. Positional arguments, no flags.

### Reticles and optics

Collimator materials `[UPSTREAM-CODE]` (`dayz_model_tools/modules/optic_sight.py:39-42`,
`dayz_model_tools/modules/optic_sight.py:154-164`, `dayz_model_tools/modules/optic_sight.py:245-251`): the comment
at line 39 says `collimdot.rvmat` belongs only on the model's glass — "in the ocular it colours the whole screen"
(Czech: *patří jen na sklo modelu, v okuláru obarví celou obrazovku*). That is a different material from the one
the dot presets give their own reticle: `REDDOT`, `CHEVRON` and `HOLO` assign `nodiffuse_glowing.rvmat` as the
material of the reticle quad itself (`_quad(..., ('reticle',))` receives the preset's `material`), while the
eyepiece presets, `DONUT` and a custom image use `nodiffuse.rvmat`. A separate glowing quad is only the optional `glow`
argument of `opticview_p3d` (default `''`): when `glow` is non-empty, a second quad is placed at `zr - 0.001`
with that texture, `tritium_medium.rvmat` and the `reddot` selection. `make_sight` calls
`opticview_p3d(..., tex, kind, half, mat)` without `glow`, so the normal generated path creates no such quad.

`compose_reticle` `[UPSTREAM-CODE]` (`dayz_model_tools/modules/optic_sight.py:185-225`): if the image is opaque
(`alpha.min>0.98`), measure the mean luminance of the four corners — light background means dark lines are the
reticle (`alpha=(1-lum)/0.92-0.08`), dark background means light pixels are the reticle; saturated colours (red dot)
are preserved. It fits the source, aspect ratio preserved and centred, onto a square canvas of `size` (default
1024): the fitted side is 92 % of the canvas for an eyepiece or 100 % for a dot
(`fit = size * (0.92 if eyepiece else 1.0)`, `sc = fit / max(w, h)`), and for the eyepiece it applies a
circular mask (soft edge 0.94→0.99, black outside).

The changelog adds the user-facing path `[UPSTREAM-CLAIM]` (`dayz_model_tools/CHANGELOG.md:10`): a PNG with
transparency (black lines on white, or a light dot on black) is accepted; the plugin inserts the reticle into the
ocular circle with a black surround **when magnification is >1×** and converts it to PAA.

## Damage system and config generation

`damage_system(slots, hitpoints)` emits the block only when `health_levels(slots)` returns a value — that is,
when at least one slot carries a valid `.rvmat` path; with no valid rvmat path it returns `''` and emits
nothing `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:381-390`,
`dayz_model_tools/modules/rvmat_builder.py:412-419`):

```
class DamageSystem{ class GlobalHealth{ class Health{ hitpoints = N; healthLevels[] = {...}; }; }; };
```

with tab indentation (default 2 tabs). The docstring warns `[UPSTREAM-CLAIM]` that defining your own
`healthLevels` is necessary because inheriting the vanilla levels would only change the vanilla materials. The
literal block is P07; the `healthLevels[]` line is P06.

`vanilla_hitpoints` `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rvmat_builder.py:393-409`) loads
`resources/weapon_hitpoints.json` (resolved relative to the add-on root), caches it in `_HP`, and walks the class
chain (`chain`), returning the first class present in the table or `default=100`. Its declared purpose is that a
weapon keeps the same durability after `DamageSystem` is rewritten. **Schema** `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rvmat_builder.py:396-409`): a JSON object `{ "<className>": <number> }`; one example
value from the bundled table is `"AKM": 300`.

## Blender authoring conventions (model/P3D side)

These are tool conventions, not engine rules. They matter mainly if you build or replay the add-on's Blender
workflow; they are included here for completeness.

### Material and asset custom properties

Each material stores `dayz_rvmat` (path), `dayz_texture`, `dayz_surface`, `dayz_surface_used`, and a composite key
`dayz_key = (texture + '|' + rvmat).lower()` `[UPSTREAM-CODE]` (`dayz_model_tools/modules/materials.py:20`,
`dayz_model_tools/modules/materials.py:31-33`, `dayz_model_tools/modules/materials_blender.py:85-89`,
`dayz_model_tools/modules/materials_blender.py:98`). RVMat favourites are stored **inside the `.blend`** (the panel
says so explicitly).

Asset settings are persisted on the collection `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rv_assets_blender.py:60-69`, `dayz_model_tools/modules/rv_assets_blender.py:148`):
`sa_dayz_asset_name`, `sa_dayz_asset_type`, `sa_dayz_asset_export_subdir`, `sa_dayz_asset_export_filename`, plus
`sa_dayz_lod_collection`, which marks which collections the batch exports.

### Weapon LODs

`WEAPON_REQUIRED_LOD_TYPES = ('GEOMETRY', 'MEMORY', 'VIEW_GEOMETRY', 'FIRE_GEOMETRY')`; `missing_weapon_lod_types`
returns the missing ones in that stable order `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rv_assets.py:8`,
`dayz_model_tools/modules/rv_assets.py:73-80`). A weapon also gets the `[weapon]` workflow when any object name
contains `[weapon]` (case-insensitive) `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rv_assets.py:68-70`); this is an
object-name convention, not a selection.

### Proxy selections and geometry

`normalize_proxy_selection_name` turns `/`→`\`, strips any existing `proxy:` prefix, requires a `.p3d` ending
(otherwise `ValueError('Proxy cesta musí končit příponou .p3d')`) and returns `'proxy:' + value`;
`proxy_selection_names` recognises only selections whose name starts with `proxy:` (compared lowercased) `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rv_assets.py:12-35`).

`proxy_add` adds to the Memory LOD mesh 3 vertices, 3 loops and 1 polygon at the cursor position (size
`rv_proxy_size*0.5`), assigns a vertex group named `proxy:<path>`, sets `selection_face_attr`, and sets
`memory['sa_dayz_has_rv_proxy']=True` — a proxy oriented by a single triangular face `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rv_assets_blender.py:71-89`).

The proxy triangle is copied to other LODs in the collection (same 3 points in world space) when
`rv_proxy_copy_resolution` and lod==RESOLUTION, or `rv_proxy_copy_shadow` and `'SHADOW' in lod_name`; LODs that
already have the group are skipped `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rv_assets_blender.py:101-120`).

### Collection and file naming

The LOD collection prefix is `SA DayZ LODs - ` + `safe_asset_name`; the sanitiser replaces `[<>:"/\\|?*\x00-\x1f]+`
with `_`, trims leading/trailing `.`, spaces and `_`, and falls back to `dayz_asset`. The batch export name is `<safe>.p3d` `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rv_assets.py:9`, `dayz_model_tools/modules/rv_assets.py:38-50`).

### RV flags

Presets `NONE=0`, `SHARP=1`, `HIDDEN=2`, `LOCKED=4` (table T05, `dayz_model_tools/modules/rv_assets_blender.py:188`)
`[UPSTREAM-CODE]`. Flags are written to int attributes `p3d_point_flags` (POINT domain) or `p3d_face_flags` (FACE
domain) (`dayz_model_tools/modules/rv_assets_blender.py:193`). `parse_flag_value` accepts decimal or hex (`0x20`)
and requires the range `0..0xFFFFFFFF` `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rv_assets.py:53-61`,
`dayz_model_tools/modules/rv_assets_blender.py:182-196`).

Table T05 — presets (`dayz_model_tools/modules/rv_assets_blender.py:188`):

| Preset | Value |
|---|---|
| NONE | 0 |
| SHARP | 1 |
| HIDDEN | 2 |
| LOCKED | 4 |

### Batch export guards

Per collection `[UPSTREAM-CODE]` (`dayz_model_tools/modules/rv_assets_blender.py:143-180`,
`dayz_model_tools/modules/rv_assets_blender.py:28-32`): reject a subfolder containing `..`
(`Nepovolená podsložka ..`); verify `os.path.commonpath((directory,target_dir))==directory`
(`Cílová cesta je mimo batch složku`); create dirs; if the `.p3d` exists and `rv_batch_overwrite` is off, mark it
`PŘESKOČENO`. It writes a UTF-8 `.log` with lines `STAV | ASSET | LODŮ | SOUBOR | DETAIL`.

### Named properties per LOD

`rv_set_property` requires an object with `dayz.is_lod` and writes a `key=value` pair into `obj.dayz.properties`
(a per-LOD property list), reusing an existing entry when the key matches case-insensitively. This is the mechanism
for `class=house`/`class=man` and other named properties `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/rv_assets_blender.py:213-221`).

### Doors

Door wizard `[UPSTREAM-CODE]` (`dayz_model_tools/modules/asset_workflow_blender.py:31-41`): create an animation with
`selection=door_name`, `source=source`, `axis=door_name+'_axis'`, `angle1` from its angle property, whose default
is `1.57079632679` (π/2 rad, 90°). It calls
`dayz.add_axis(axis_name=a.axis)` and avoids duplicates by selection or by `name`.

Building doors `[UPSTREAM-CODE]` (`dayz_model_tools/modules/asset_workflow_blender.py:61-76`), with
`asset_type=='BUILDING_DOORS'`:

1. Add property `class=house` to GEOMETRY.
2. Create vertex group `a.selection` (the door) in all visual LODs + geometry/view/fire.
3. `source` must exist in VIEW_GEOMETRY and FIRE_GEOMETRY (a double door may share source between leaves).
4. Create an empty `a.axis` in MEMORY ("the axis needs two real points; we do not invent its position").
5. Create `<selection>_action` in MEMORY.

### Ladders

For `LADDER_BUILDING`, the `dayz.prepare_asset` operator (`DAYZ_OT_prepare_asset`)
`[UPSTREAM-CODE]` (`dayz_model_tools/modules/asset_workflow_blender.py:46-48`,
`dayz_model_tools/modules/asset_workflow_blender.py:77-86`) prepares the groups: with `base = 'ladder{n}'`, when
that LOD object exists it calls `ensure_named_group(view, base)` for VIEW_GEOMETRY and
`ensure_named_group(mem, name)` for each MEMORY name —
`ladder{n}_bottom_front`, `_middle_left`, `_middle_right`, `_top_front`, `_top_left`, `_top_right`, `ladder{n}`,
`_dir`, `_con`, `_con_dir` — skipping a group that already exists, and adds `class=house` to GEOMETRY when missing.
The limit is in the branch's own comment: the DayZ ladder workflow is Memory-point driven, so the operator only
prepares the names; the user places the points. The validator's list is at
`dayz_model_tools/modules/asset_workflow_blender.py:154-159`.

### Clothing config preset

`apply_clothing_config_preset` sets `asset_type='CLOTHING'`, `parent_class='Clothing'`, the `inventory_slot` per
garment, and `required_addons = 'DZ_Data,DZ_Characters,<addon>'`; with no hidden selections it sets `camo,zbytek`
`[UPSTREAM-CODE]` (`dayz_model_tools/modules/asset_workflow_blender.py:98-108`). The concrete add-on is chosen by
`clothing_preset(clothing_type)` in `dayz_model_tools/modules/config_generator.py:42-47`, which returns a
`(inventory_slot, addon)` pair per garment type and falls back to `('Body', 'DZ_Characters_Tops')` for an
unknown type `[UPSTREAM-CODE]`.

### Required memory points and selections

Table T04. All values `[UPSTREAM-CODE]`.

| Asset | List | Citation |
|---|---|---|
| WEAPON (memory) | usti hlavne, konec hlavne, bolt_axis, trigger_axis, eye, boundingbox_min, boundingbox_max, invview, magazine | `dayz_model_tools/modules/asset_workflow_blender.py:185` |
| INFECTED (memory) | aimpoint, aiming_axis, head_axis, camera, pilot, pelvis, head, neck, leftfoot, rightfoot | `dayz_model_tools/modules/asset_workflow_blender.py:168` |
| ANIMAL (memory) | aimpoint, camera, head, pilot, spine2 | `dayz_model_tools/modules/asset_workflow_blender.py:179` |
| INFECTED (geometry) | class=man, humanoid selection `1a` | `dayz_model_tools/modules/asset_workflow_blender.py:164-166` |
| ANIMAL (geometry) | `component01` (lowercase, as looked up), selections `1a`–`34a` | `dayz_model_tools/modules/asset_workflow_blender.py:176-177` |
| LADDER (memory) | ladder{n}_bottom_front, _middle_left, _middle_right, _top_front, _top_left, _top_right, ladder{n}, _dir, _con, _con_dir | `dayz_model_tools/modules/asset_workflow_blender.py:81`, `dayz_model_tools/modules/asset_workflow_blender.py:158` |
| BUILDING_DOORS | class=house (geo), selection door (geo/view/fire), source (view/fire), axis 2 points, `<sel>_action` (memory) | `dayz_model_tools/modules/asset_workflow_blender.py:61-76` |
| WEAPON LODs | GEOMETRY, MEMORY, VIEW_GEOMETRY, FIRE_GEOMETRY | `dayz_model_tools/modules/rv_assets.py:8` |

Additional weapon validation `[UPSTREAM-CODE]` (`dayz_model_tools/modules/asset_workflow_blender.py:181-192`):
Component01 (case-insensitive) in Geometry and ComponentXX in View/Fire Geometry. Weapon memory points warn if
missing (`usti hlavne` = muzzle, `konec hlavne` = end of barrel).

### Hidden selections become vertex groups

`csv_values(hidden_selections)` is added as a vertex group (named selection) in every RESOLUTION LOD
`[UPSTREAM-CODE]` (`dayz_model_tools/modules/asset_workflow_blender.py:57-60`). A declared hidden selection must
therefore exist as a same-named group on the visual mesh.

### Model validation rules

`dayz.validate` `[UPSTREAM-CODE]` (`dayz_model_tools/modules/asset_workflow_blender.py:119-195`,
`dayz_model_tools/modules/asset_workflow_blender.py:193-194`) checks:

- A Resolution LOD exists (`err` if not) and recommends ≥2 (`warn`).
- Geometry exists, has the `p3d_mass` attribute, at least one `component\d+` group, and is **closed** (`err` on any
  edge with `len(e.link_faces)!=2`).
- Memory LOD exists (`warn`); View/Fire Geometry exist (`warn`).
- An animation axis `rotation/translation` has **exactly 2** vertices.
- **Duplicate LOD** = same `(lod_type, round(resolution,6))` → `err`.
- Buildings: `class=house` in Geometry → `err` if missing.
- An **n-gon with >4 vertices** → `err` per LOD.

The closed-geometry and n-gon>4 rules are this tool's decisions, not necessarily engine rules; treat them as export
pre-checks, not as DayZ requirements.

## Templates

[DESIGN] Skeleton of the Super `.rvmat` emitted by `rvmat_text`. Citation:
`dayz_model_tools/modules/rvmat_builder.py:65-75`. Order and spelling are literal from the code.

```
ambient[]={...};
diffuse[]={...};
forcedDiffuse[]={...};
emmisive[]={...};
specular[]={...};
specularPower=%g;
renderFlags[]={"..."};              // only if p['flags']
PixelShaderID="Super";
VertexShaderID="Super";
class Stage1{texture="...";uvSource="tex";class uvTransform{aside[]={1,0,0};up[]={0,1,0};dir[]={0,0,0};pos[]={0,0,0};};};
class Stage2{texture="...";uvSource="tex";class uvTransform{aside[]={%g,0,0};up[]={0,%g,0};dir[]={0,0,0};pos[]={0,0,0};};};
```

In both builders Stage1 is `(nohq, 1)`, so the emitter writes `uvSource="tex"` with the identity transform above;
it writes `uvSource="none"` only for a stage whose `uv` is `None` — the fresnel and ENV stages in those lists
(`dayz_model_tools/modules/rvmat_builder.py:70-74`, `dayz_model_tools/modules/rvmat_builder.py:310-313`,
`dayz_model_tools/modules/rvmat_builder.py:352-355`).

[DESIGN] Procedural texture form. Citation: `dayz_model_tools/modules/rvmat_builder.py:59`. Tags used by the module:
`NOHQ`, `CA`, `CO`, `DT`, `MC`, `AS`, `SMDI` (`dayz_model_tools/modules/rvmat_builder.py:290`,
`dayz_model_tools/modules/rvmat_builder.py:309`,
`dayz_model_tools/modules/rvmat_builder.py:312`, `dayz_model_tools/modules/rvmat_builder.py:316`,
`dayz_model_tools/modules/rvmat_builder.py:328`, `dayz_model_tools/modules/rvmat_builder.py:335`,
`dayz_model_tools/modules/rvmat_builder.py:354`).

```
#(argb,8,8,3)color(<r>,<g>,<b>,<a>,<TAG>)
```

[DESIGN] `uvTransform` block. Citation: `dayz_model_tools/modules/rvmat_builder.py:55`.

```
class uvTransform{aside[]={%g,0,0};up[]={0,%g,0};dir[]={0,0,0};pos[]={0,0,0};};
```

[DESIGN] Glass `.rvmat` stages, literal values. Citation:
`dayz_model_tools/modules/rvmat_builder.py:310-313`. `ENV = dz\data\data\env_land_co.paa`
(`dayz_model_tools/modules/rvmat_builder.py:19`).

```
ambient=(0.75, 0.75, 0.75, 0.125), diffuse=(0.3, 0.3, 0.3, 0.5), forced=(1.4, 1.4, 1.4, 0.24),
emissive=(0, 0, 0, 1), specular=(0.172, 0.172, 0.172, 1), power=2500, flags=['noZwrite'],
stages=[(nohq,1), (color(0.5,0.5,0.5,1,DT),1), (color(0,0,0,0,MC),1),
        (color(1,1,1,1,AS),1), (color(1,1,1,1,SMDI),1), (fresnel(2.86,0.1),None), (ENV,None)]
```

[DESIGN] Normal Super stages, literal order. Citation: `dayz_model_tools/modules/rvmat_builder.py:354-355`.

```
stages=[(nohq,1), (color(0.5,0.5,0.5,1,DT),1), (color(0,0,0,0,MC),1),
        (as_tex,1), (smdi,1), (S['fresnel'],None), (ENV,None)]
```

[DESIGN] `healthLevels[]` line. Citation: `dayz_model_tools/modules/rvmat_builder.py:390`.

```
{1.0,{<base>}},{0.7,{<base>}},{0.5,{<base>_damage}},{0.3,{<base>_damage}},{0.0,{<base>_destruct}}
```

[DESIGN] `DamageSystem` / `GlobalHealth` / `Health` block, with `\t` per level of `tabs` (default 2). Citation:
`dayz_model_tools/modules/rvmat_builder.py:417-419`.

```
class DamageSystem
{
    class GlobalHealth
    {
        class Health
        {
            hitpoints = <N>;
            healthLevels[] = {<P06>};
        };
    };
};
```

[DESIGN] PNG→PAA command line, positional arguments, no flags. Citation:
`dayz_model_tools/modules/clothing_package.py:311-314`.

```
tools\Bin\ImageToPAA\ImageToPAA.exe <png> <paa>
```

## Porting candidates

Algorithms worth lifting into a headless script. "Deps" names only what the core maths needs.

| What it solves | Inputs | Outputs | Deps |
|---|---|---|---|
| **`_smdi` from metal/roughness**: packs specular and gloss into the DayZ SMDI layout. | Surface `base`, metal map/scalar, gloss or roughness map/scalar; `METAL_PEAK = 0.32` | per-pixel `(R=1, G=spec, B=gloss)` array or a scalar `color(1,spec,gloss,1,SMDI)`; mean fallback if no map | `numpy`; `bpy` only to read/bake images |
| **Sibling-map discovery**: resolves loose ORM/ARM/MR/roughness/metallic/AO/gloss files next to a base colour. | base colour filename, containing directory, extension priority | `(ao, rough, metal)` channel references plus an inversion flag for `_gloss` | none (string/regex + filesystem); no `bpy`, no `numpy` |
| **Node-graph walk**: normalises imported glTF/FBX material graphs before baking. | BSDF input socket | `(image, channel, invert)` or `None`; Separate outputs give `R/Red/X=0, G/Green/Y=1, B/Blue/Z=2`, and `Alpha=3` only at a texture node while the channel is unresolved | `bpy` node tree |
| **Pixel reader**: yields `(h,w,4)` float arrays with per-channel selection and optional inversion. | image, target `w`/`h`, channel `ch` (-1 = mean RGB), invert flag | `(h,w,4)` float32 array | `numpy`; `bpy` for `pixels.foreach_get` |
| **Reticle composer**: turns a flat PNG into a masked, alpha-bearing overlay. | source PNG (transparent or opaque) | square PNG (default 1024) with circular mask for eyepieces; alpha derived from luminance when opaque | `bpy` (image load/save) + `numpy` |
| **Full `build_material`**: end-to-end PBR→rvmat param builder. | a Blender material | `(texture_path, params, surface)` with ordered stages | `bpy` + `numpy` |
| **`vanilla_hitpoints`**: keeps durability when rewriting `DamageSystem`. | class chain, `resources/weapon_hitpoints.json` | hitpoint number (default 100) | stdlib `json`; schema `{className: number}` |
| **Surface classifier**: guesses a surface from names, transmission and metal hint. | material name, image name, `Transmission`, `metal_hint`, model type | surface key (`METAL`, `PAINT`, …) | regex only |
| **Batch-export guard**: path-traversal refusal, no-overwrite, UTF-8 log. | collection, base dir, overwrite flag | `.p3d` per asset plus `.log` | stdlib `os`; `bpy` for export |

## Conflicts with this skill

- **`SURFACES` constants vs "do not invent absolute stage constants"**. The SKILL's rule 4
  (`skills/dayz-texture-pipeline/SKILL.md:24`) says to copy the closest vanilla `.rvmat` and not to invent absolute
  stage constants when vanilla diverges by asset class. The add-on ships a fixed table for nine surfaces (T01) that
  the author says was derived from vanilla but without citing a specific file. Do not adopt T01 as measured values:
  use it as a starting point and recalibrate against a vanilla asset of the same family, which is what rule 4 asks.
- **Damage macro path by asset family**. The add-on writes every non-glass damage/destruct macro under
  `dz\characters\data\` (`CH`, `dayz_model_tools/modules/rvmat_builder.py:20`,
  `dayz_model_tools/modules/rvmat_builder.py:368`), including for weapon metal. The Pack's damage guide uses a
  different family path for a weapon (`dz\weapons\data\weapons_damage_generic_mc.paa` for the Saiga,
  `skills/dayz-texture-pipeline/references/config-and-damage.md`). Keep each path with its own asset family, except on
  the `_damage` of a weapon: in first person two maps of `characters` showed their wear and the weapons one rarely
  did (`weapon-texturing.md`, "Wear that does not show in first person").
- **Vehicle light emissive by family**. The add-on caps its computed emissive at `6.0` per channel
  (`dayz_model_tools/modules/rvmat_builder.py:341-351`) and writes `emmisive[]={6,6,5.5,1}` for a vehicle's
  `_on.rvmat` (`dayz_model_tools/modules/vehicle_fit.py:1626-1628`). The Pack's cookbook measures
  `emmisive[]={1,1,1,120}` on the vanilla sedan lamp
  (`skills/dayz-texture-pipeline/references/rvmat-cookbook.md:112`). Keep each ramp as its source's value and
  measure the vanilla asset of the family you are building before choosing.
- **Normal green channel**. The add-on inverts green **unconditionally** when it writes `_nohq`
  (`dayz_model_tools/modules/rvmat_builder.py:298`, `dayz_model_tools/modules/clothing_package.py:296`,
  `dayz_model_tools/modules/clothing_package.py:306`). That agrees with the skill on the target convention, but it
  skips the skill's requirement to **measure the source convention** before inverting
  (`skills/dayz-texture-pipeline/SKILL.md:20`). Do not copy the unconditional flip; measure first.
- **Validation rules are tool policy, not engine law**. The closed-Geometry check and the n-gon>4 rejection
  are the add-on's own export gates. They are not stated here as DayZ requirements; treat them as pre-export checks
  only.

## Not verified

None of the following was checked against vanilla data or in game by this pack. Before adopting anything above,
confirm the important ones:

- **`_smdi` formula and `METAL_PEAK = 0.32`**. The stated vanilla ranges (weapon G 0.10–0.18, polished
  steel 0.3–0.5) are the add-on author's comment, not measurements. Measure the SMDI G of a vanilla asset in the
  same family before trusting the blend.
- **`SURFACES` constants** (T01). Compare each row against the actual `.rvmat` of the cited vanilla families
  (`m4_body`, `mosin_9130`, `300roundbox`, `bdu_jacket`, `niva_glass`); the add-on cites the families, not the files.
- **Glass preset and `renderFlags=['noZwrite']`**. Confirm stage order (`uv=1` on the first five stages,
  `uvSource="none"` on fresnel/ENV), and alpha clamp in game.
  The `nozwrite` pattern is documented for decals in the skill, not here.
- **Emissive formula** and **`_on.rvmat` `emmisive[]={6,6,5.5,1}`**. Verify the numeric ceiling
  against a lit vanilla vehicle lamp.
- **Damage/destruct macros** `generic_*_damage_mc` / `generic_*_destruct_mc` and the vehicle 5-level health
  ramp `{1.0,0.7,0.5,0.3,0.0}`. Confirm the macro `.paa` exist and that the levels map as claimed.
- **`weapon_hitpoints.json` values**. The schema (`{className: number}`) and the chain-first-match lookup are
  read from the code and the bundled table; the correspondence of its values with the vanilla files they were
  derived from was not checked.
- **glTF occlusion via a `GROUP` node named `Occlusion`**. Confirm the exact node/input naming across the
  Blender versions you target.
- **Unconditional green flip**. The add-on never checks the source convention; the skill requires measuring
  it. Establish the correct convention for each source before exporting.
- **Whole-word texture assignment** and **generic-name → object-name fallback**. Upstream says it
  validated these on specific assets; that is a changelog claim, not a reproducible test here.
- **`DamageSystem` docstring claim** that inheriting vanilla `healthLevels` only changes vanilla materials.
  Plausible and consistent with the skill's own notes, but not re-measured here.
- **Proxy triangles and LOD validation**. These are Blender-side constructions; confirm the
  resulting `.p3d` in game before relying on them.
