# DayZ Texture Map Conventions

Use this reference when creating or auditing texture maps for DayZ `.rvmat` materials.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Statements cited that way are `source_verified` — read in the mod's files, not run in game.

## Core suffixes

| Suffix | Role | Typical stage | Notes |
| --- | --- | --- | --- |
| `_co.paa` | Color/albedo | face texture or Stage0 in Multi | Use `.paa` in game-facing paths. |
| `_ca.paa` | Color with alpha | face texture or Stage0 | Use when alpha is required by the material. Verify shader/render flags. |
| `_nohq.paa` | Normal map | Stage1 | DayZ operational convention is DirectX/Y-. Invert G when source is OpenGL/Y+. |
| `_dt.paa` | Detail texture | Stage2 | Often procedural in vanilla. Copy category-near vanilla values. |
| `_mc.paa` | Macro texture/tint/damage overlay | Stage3 | Damage/destruct overlays commonly live here. |
| `_as.paa` | Ambient shadow | Stage4 | Can be a map or procedural color depending on asset. |
| `_smdi.paa` | Specular/gloss data | Stage5 | R usually white, G specular, B gloss/specular power. |

**`_nopx` is the normal map of a ground material with a height field inside (corrected 2026-12-27).**
(claim: CLAIM-TEX-NOPX-HEIGHT) `TexConvert.cfg` of DayZ Tools calls it `normalmap_parallax` and takes the height from the **alpha** of the source image. A
fixture converted with ImageToPAA stores the height in R, the green of the normal in G and 255 − X in A. A source without alpha gives a flat height
of 255. Of the 36 vanilla `_nopx` in `P:\DZ\surfaces*\data\terrain`, 34 have relief in that channel and in 31 of those it agrees with the normal: white is
high, and the green is DirectX. Two have it upside down, `cp_grass_tall` and `sakhal_grass_green`. What the engine does with the height was not tested in game.

It ships as a pair. [EXACT] A ground
material is two `.paa`: `<name>_nopx.paa` on the normal slot and `<name>_ca.paa` on the colour slot, referenced
from the layer rvmat rather than from a Super material — `Stage3` `moon_dirt_nopx.paa`, `Stage4`
`moon_dirt_ca.paa` in a cell file (Moon: data/layers/P_000-000_L02.rvmat:81). The standalone surface material
repeats the pair on Stage1/Stage2, both tiled 10× (`aside[] = {10,0,0}`), under `PixelShaderID =
"NormalMapDiffuse"` / `VertexShaderID = "VSTerrain"`, with `specular[]={0.5,0.5,0.5,1}` and `specularPower=1`
(Moon: data/surfaces/data/moon_dirt.rvmat:11). Export one pair per ground material: normal with the height in its
alpha → `_nopx`, colour with alpha → `_ca`, both as `.paa`.

### Choosing `_ca` and forcing opaque alpha (added 2026-11-30)

The add-on chooses `_ca` only inside the branch that requires a colour image and the converter tools, when all three hold: `material.blend_method != 'OPAQUE'`, the Principled `Alpha` input is linked, and a colour image exists. Otherwise, in that same branch, it writes `_co`; with no colour image or no converter tools it writes neither `_co` nor `_ca` and falls back to a procedural face texture — `CO` for a non-glass material, `CA` for glass without a cut-alpha texture (a fallback not to copy silently; see §`_smdi`/`_as` are data maps below). Its PNG writer forces the alpha channel to 1 unless alpha is explicitly kept for a `_ca`, and the same writer is used for `_nohq`. A stray alpha left in a `_co` or `_nohq` (from a bake, an image editor or a packer) can render the whole part see-through in game, while only the `_ca` variant is meant to keep it. Flatten alpha to 255 before PAA export and confirm there are no transparent pixels in TexView.

- That `_ca` gate depends on a Blender-only property: the add-on reads it with `getattr(material, 'blend_method', 'OPAQUE')`, so if the attribute is absent on the target Blender version the material defaults to opaque even when `Alpha` is linked. Check the attribute on the target version before relying on the gate; do not assume a replacement property from this reference.
- Separately, the add-on's XNALara importer infers alpha from the filename: a stem containing `alpha` gets its `Alpha` output linked (and `HASHED` where the property exists), without inspecting the image. Do not copy that guess: inspect the image (an alpha channel whose minimum is below 1) and link `Alpha` only when the material uses it. A name-based guess can mark an opaque strap as blended and turn a real alpha decal into an opaque one.
- (Corrected 2026-12-27) `Super` does use the alpha of a `_ca` without any flag (`alpha-and-mips.md`). Vanilla still gives most glass and decals `nozwrite`, so copy the closest target. It uses both spellings: `"noZwrite"` in `P:\DZ\vehicles\wheeled\offroadhatchback\data\niva_glass.rvmat:11` and `"nozwrite"` in `P:\DZ\weapons\attachments\optics\data\lensglass_sepia.rvmat:11`.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Normal maps

Canon for this skill:

- DayZ `_nohq` is DirectX/Y-.
- Blender/Cycles and many baking workflows output OpenGL/Y+ by default.
- If source is OpenGL/Y+, invert the green channel before final DayZ export.
- A source of unknown convention is not guessed from where it came from: `scripts/normal_convention.py` (below) proposes a candidate, and the candidate is confirmed another way.
- Shipped `_nohq` is **DXT5nm**, not an RGB normal sitting in a DXT5 container. Do not audit the raw DXT block as `(X,Y,Z)` in RGB.
- **Blue has to hold Z before the conversion** (claim: CLAIM-TEX-NORMAL-BLUE). The game ignores it: one slope of 20° with blue right, at 255 and at 0
  leaned the surface by the same 19.5° (photographed). ImageToPAA does not: it divides the vector by its length before it stores X and Y. A two-channel
  map, as many engines export, loses its relief there: with blue at 128 every slope came out as 90°, and with blue at 255 or 0 slopes of 30, 45 and 60°
  came out as 26, 35 and 41°. Rebuild `Z = sqrt(1 − X² − Y²)` first; `scripts/pbr_to_dayz.py` does it and says so.
- **A map taken from another game may keep X in its alpha**, with red full (DXT5nm). Converted as it is, the whole `_nohq` comes out salmon instead of
  blue: every normal lies on its side. Move the alpha to red first; `scripts/pbr_to_dayz.py` does it and says so. Decode the `_nohq.paa` and look at it.
- The game adds two channels to get X, `R + 1 − A`, so a swizzled `_nohq` and a plain RGB normal with full alpha read the same. In a procedural
  `color(r,g,b,a,NOHQ)` keep the alpha at 1: 0.7 turned a slope of 20° into 71°, and 0 into 90° (photographed; the sum gives 70 and 90).
- **The suffix has to be `_nohq` when it is converted, not after.** A relief map converted under another name and then renamed is DXT1. The game reads it right, but
  the mean error on 12 real maps was 1.85° against 0.61°, and 9.3° against 2.3° in the worst 5 %; `_no`, the DXT1 rule of the converter, gave 1.50°.
  A good file starts with the bytes `05 FF`; `01 FF` is DXT1. In a folder of downloaded and own mods, 941 of 7,273 `_nohq` were DXT1.
- `_novhq` drops blue and is read correctly, but it is not worth a change: 0.58° of mean error on 12 real maps against 0.61° for `_nohq`, at the same size.

### The frame that the relief is read in (added 2026-12-27)

(claim: CLAIM-TEX-TANGENT-FRAME) The slopes of a `_nohq` are relative to a frame on the surface: the directions of U and V, and the normal. The baking
program has its own, usually MikkTSpace (Blender bakes with it). The game has one per vertex, written in the `.p3d` by the binarizer. Where the two differ, the
relief leans the wrong way. This rule of the binarizer reproduces the frames stored in 139 vanilla models (59 tools, 40 weapons, 40 garments;
451,000 vertices) with a median error of 0.03 to 0.13°:

```text
e1, e2 = edges of the face from the vertex to its next and its previous corner;   (u1,v1), (u2,v2) = the same in UV;   det = u1·v2 − u2·v1
s = norm((e1·v2 − e2·v1)/det),  t = norm((e2·u1 − e1·u2)/det),  then both without their part along the normal n
H = norm(s + t),  Q = (n × H)·sign((s × t)·n),  S = (H − Q)/√2,  T = (H + Q)/√2          S follows U, T follows V
```

- **One face decides**: the last one of the file that uses the vertex. MikkTSpace averages all of them by angle. And where U and V do not cross at right angles,
  the game shares the difference between both, while MikkTSpace follows U.
- So the skew of the UV decides how far the two frames are from each other, in the same 139 models:

| U and V off a right angle by | vertices | median | worst 10 % |
|---|---:|---:|---:|
| less than 1° | 56 % | 0.2° | 2.2° |
| 1 to 3° | 14 % | 1.2° | 6.4° |
| 3 to 10° | 18 % | 3.2° | 10.6° |
| 10 to 30° | 9 % | 7.7° | 18.6° |
| more than 30° | 2 % | 20° | 38° |

- What that does to the lit surface depends on the relief, because a flat texel does not notice. With the `_nohq` of each model (medians of the models):

| Models | mean error | area off by more than 2° | by more than 5° |
|---|---:|---:|---:|
| 13 weapons | 0.3° | 2.5 % | 0.7 % |
| 11 vehicle parts | 0.9° (worst 2.9°) | 5.5 % | 1.8 % |
| 10 garments | 1.5° (worst 2.4°) | 18 % | 6.8 % |

  The compression of a `_nohq` costs 0.6°. So a MikkTSpace bake is good enough for a weapon, and on clothes it costs more than the compression.
- Unwrap with a method that keeps the angles (conformal, angle based) and do not shear an island to pack it.
- Two halves of a symmetric model on the same UV: where they touch, the binarizer keeps one vertex if position, normal and UV are equal, and that vertex holds
  the frame of one half (2,289 of them in the 139 models). Moving one half by a whole unit of UV keeps the texture and
  **keeps the vertices apart**: a dome of two mirrored halves came out of the binarizer with 325 vertices when they shared the UV and with 338 when one half was a unit away (2026-12-30).
- The file keeps the normals pointing into the surface (104 of 105 closed models), 0.9° off the true one: 0.5/127.5 against S and 2/127.5 against T, which is
  what DXT5 adds to a neutral texel. A model taken back from ODOL carries that lean.
- **The game lights with the stored frame** (photographed 2026-12-27). A vanilla beanie got a `_nohq` that turns every texel towards one direction, so that
  under the right frame its folds disappear. The light left on it varied by 7 % on steel and 6 % on matt grey with the map made for the stored frame, by
  26 % and 11 % with the map made for MikkTSpace, and by 85 % and 65 % without relief.
- (claim: CLAIM-TEX-TANGENT-TURNED) **Mirror or turn the UV of the model, never the `uvTransform` of the material** (photographed 2026-12-28 with the sun high and low). A dome in relief on a flat plate was
  lit like the plain one with its UV mirrored in U or in V, turned 90, 180 or 270°, or both. With the same turns made by the `uvTransform` of every stage it was lit from the wrong side: the opposite
  one when mirrored or turned 180°, a quarter turn away with 90°. The transform moves the texels and leaves the frame where it was. So a material that turns a tiled texture needs a `_nohq` drawn already
  turned.
- A half cylinder with its UV mirrored down the middle came out the same with the points of the seam shared by both halves and with a set for each.

### Fixed green flip and "calming" a normal (added 2026-11-30)

A Blender exporter may flip the green channel of every normal it writes as a fixed `flip_green=True` step. That is correct only when every source map is OpenGL/Y+ by construction (for example, all normals baked in the same scene). If the pipeline can ingest a DirectX/Y- normal (a downloaded FBX, a Substance bake set to DirectX), the fixed flip inverts only the green channel: it turns into a ridge a groove whose relief varies along V, while a groove that runs along V, whose gradient is in the red channel, is not turned by that flip. Keep the measure-and-confirm gate above before the flip, and state the source assumption next to the exporter option.

The add-on may also "calm" a normal in its clothing path: the flag is set for the whole target when the object has a `lefthandindex1` or `righthandindex1` vertex group, and then applies to every material built for that target. It decodes XY, smooths with a 3x3 kernel (centre 4/8, each of the four orthogonal neighbours 1/8, applied with a wrapping `np.roll`), clamps the vector length to 0.35, then scales by 0.7 (so the final length is at most 0.245) and rebuilds `Z = sqrt(1 - x^2 - y^2)`. Treat that as a loss of detail, not a correctness fix: it reduces relief everywhere on the map, not only on spikes. Restricting it to a hand/glove material, and verifying folds and seams still read under a raking light, is a narrower use than the add-on's; do not apply it to hard-surface normals. `scripts/calm_normals.py` is not the same filter: it uses reflect padding instead of the wrap, all eight neighbours at weight 1 with centre 4 (sum 12), and leaves the X/Y of texels at or below its threshold untouched while rebuilding Z from the resulting X/Y for every texel, quiet ones included (`scripts/calm_normals.py:27` to `:30` for the kernel, `:49` for the padding, `:93` to `:98` for the quiet texels and Z).

- Do not use a wrapping convolution (`np.roll`) on a texture atlas: the opposite edge is not a spatial neighbour, and mixing it creates a seam at the atlas border. Use reflect/edge padding, or mask the border texels and leave them untouched.
- If the goal is to remove only spikes, do not scale the whole normal by a constant: a global x0.7 flattens legitimate folds and seams too. Clamp the deviation from the local mean, or attenuate only vectors above a threshold, and record the threshold.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Measuring a source map's convention (`scripts/normal_convention.py`, added 2026-10-03)

```
python scripts/normal_convention.py --normal <normal.png> --albedo <albedo.png> [--json]
```

It needs the normal map and the albedo of the same UV layout, same size, as PNG (decode a
`.paa` with ImageToPAA first). It takes two independent readings and proposes a convention only
when they agree:

- **Albedo reading.** The albedo's high-pass marks the hollows (a pixel darker than its blurred
  surroundings). Across a hollow d(nx)/dx and d(ny)/dy have the same sign in DirectX and
  opposite signs in OpenGL; the red channel calibrates the sign, so an albedo darker on the
  ridges than in the hollows gives the same answer. No answer when a correlation is under 0.02
  or undefined (a flat or clean albedo).
- **Curl reading.** With p = −nx/nz and q = ny/nz, the slopes of a height field satisfy
  d(p)/d(row) = d(q)/d(col) under OpenGL and d(p)/d(row) = −d(q)/d(col) under DirectX. The
  convention whose median residual is under 0.8 of the other's wins, provided the two medians
  differ by more than one 8-bit step of the normal (2/255); otherwise no answer. The floor is a
  heuristic, not a bound on rounding noise. Where the normals are nearly flat (nz close to 1),
  rounding to 8 bits moves p and q by up to about half a step, and the residual, which adds two
  central differences, by up to about one step; where they tilt, dividing by a smaller nz
  amplifies the error (one unit normal with nz = 0.4 already moves p by about 4 half-steps). The floor
  was added after a vanilla map whose residuals sat one half-step apart read OpenGL (product
  test, 2026-10-04).
- **Block stability.** When the two readings agree, the map is cut into a 6×6 grid of blocks
  and each block gets each reading from its own pixels, with the derivatives, masks and
  thresholds of the whole map. Among the blocks that name a convention, at most 1 in 10 may name
  the other one for the curl reading and 1 in 3 for the albedo reading, and at least one must
  name the candidate; otherwise no answer. A convention that is really inverted inverts a reading
  wherever there is relief. The albedo reading gets more room because it can flip legitimately
  where the surface curves opposite ways along x and y. Added after the second product test
  (2026-10-04): a flat brick decal (`decal_bricks_01_nohq`) and a cloth bag (`bagpack_nohq`),
  both DirectX by their own features, read OpenGL with readings that agreed on the whole map;
  block by block the decal's curl reading and the bag's albedo reading split.

Exit 0 = a candidate, `DirectX` or `OpenGL` (both readings agree, stable across the blocks),
2 = `INCONCLUSIVE`, 1 = bad input. With `--json` the block counts are
`curl_blocks_agree`/`curl_blocks_opposed`, `albedo_blocks_agree`/`albedo_blocks_opposed` and
`blocks_stable` (null when the readings do not agree). **A candidate is not proof.** The
cross-family review (2026-10-03) built known-DirectX maps that both readings call OpenGL: a
valid tangent-space bake on a sphere patch (the curved frame turns the slopes the readings
assume into something else) and undersampled tileable detail. The block check cannot see an
error that is the same in every block: the tileable detail still reads OpenGL in all 36
blocks. Neither can it see a map that mixes the two conventions inside every block (known
limit below). Confirm a candidate before inverting a channel: the baker's export setting, or a
render under a raking light in which a known groove reads as a groove.

**What a raking-light render does not confirm** (known limit, cross-family review round 3,
2026-10-03). Inverting the green channel changes the shading only through the light's V
component (n·L moves by 2·ny·Ly), so the render confirms a convention only when:

- the light crosses V: it comes from the top or the bottom of the texture, or diagonally, not
  only from a side. A light parallel to U renders the map and its inverted-green copy
  identically: maximum difference 0.0 on the reviewer's tileable fixture against 0.51 with the
  light along V (reproduced 2026-10-04; 0.0 against 0.92 on vanilla `bull_brown_nohq`);
- the known groove has relief along V: it runs along U, so its walls face the top and the bottom
  of the image. A groove that runs along V renders the same with either green under any light;
- the same render with the green inverted reads that groove as a ridge.

When the two renders look the same, the check is inconclusive, not a confirmation. On a mesh, U
and V are the texture's axes as the UV island lies on the surface, so a rotated island changes
which light in the scene crosses V.

- Measured: LFPowerGrid's heater (Sketchfab) gave the candidate **DirectX** both ways: red
  −0.130 and green −0.085 over 491,775 of 1,048,576 pixels (2026-09-21), and curl residuals
  0.013 under DirectX against 0.024 under OpenGL (2026-10-03). Not confirmed another way and not
  checked in game. With the block check it stays **DirectX**: curl 19 blocks for, 0 against;
  albedo 29 for, 2 against.
- Measured on vanilla `_nohq`/`_co` pairs decoded with ImageToPAA (product test v3, 2026-10-04).
  - On 284 pairs never used to design the block check (every tenth pair of `P:\DZ`, offset 2),
    the script gave 157 `DirectX`, 119 `INCONCLUSIVE` (41.9 %) and 8 `OpenGL`.
  - Each of the 8 `OpenGL` is consistent with OpenGL by its own features: ring targets, knobs,
    perforation holes, pores. None of them was a wrong candidate (0 of 165).
  - The `DirectX` answers are presumed right, not checked one by one.
  - On the two samples used to design it, 1 of the 18 `OpenGL` answers is wrong: `kancel_008_nohq`
    (known limit below).
  - Over the three samples (848 valid pairs, 502 candidates): 1 wrong candidate, no N1 error,
    and `INCONCLUSIVE` on about 41 % of the pairs.
  - At least 25 of these 848 vanilla `_nohq` files (about 3 %) are consistent with OpenGL by
    their own features. Do not take a vanilla file as a sign reference without checking it.
- **Maps that mix the two conventions inside every block** (known limit; the Pack owner accepted
  the measured rate on 2026-10-04). The block check only sees a convention that changes from one
  region to another. A map whose features disagree a few pixels apart, the same way in every
  block, passes it and can get a wrong candidate. Vanilla `kancel_008_nohq` is a door whose glass
  panes read DirectX by their own edges, located in the albedo (7 of 7 that count), while its
  hinge bolts and the outer step of its windows read OpenGL. The script calls it OpenGL with stable
  blocks (curl 28 for, 0 against; albedo 27 for, 4 against). Measured rate: 1 wrong candidate in
  502 over three vanilla samples, 0 in the 165 of the sample not used to design the check. Before
  inverting a channel, check features of known relief of more than one kind (a recessed panel and
  a raised bolt, for example).
- Limits of each reading, with a fixture in `tests/test_normal_convention.py`: the albedo
  reading is wrong, with strong correlations, on a surface that curves one way along x and the other
  along y (ribs whose amplitude grows down the image; found by the cross-family review,
  2026-10-03), and the two readings then disagree; the curl reading has no signal on a surface
  that is a sum of one function of x and one of y. Painted dark marks with no relief dilute the
  albedo reading, like the 1D sweep below. An inverted-green rerun is no control (it flips both
  readings).
- Which channel is off: both readings compare the sign of the green channel with the red one,
  so they cannot tell which of the two disagrees with the real relief. A map whose red is
  inverted against the relief (X−, Y−) reads `OpenGL` like a map whose green is inverted, and
  inverting its green gives a consistent DirectX map with the relief upside down. Measured
  2026-10-04 on two vanilla maps the script calls OpenGL, `generalstore_int_003_nohq` and
  `busstop_pavements_nohq`: their red reads the grout and curb joints, which are recessed, as
  ridges. Before inverting a channel, check red on a feature of known relief: across a recessed
  joint that runs along V, red goes bright then dark from left to right.
- Source: the albedo reading is contributed from LFPowerGrid_dev
  `assets/heater/normal_convencion.py` (commit `a4c6e29`, the Pack owner's) through pipeline
  ticket `fb-20260921-164248-a140`; on the heater maps it returns the same two correlations and
  pixel count as the original. The curl reading and the agreement rule were added after the
  review.

### DXT5nm packing `[MECHANISM VERIFIED]`

Vanilla vehicle `_nohq` (`hatchback_02_rust_body_nohq.paa`, `sedan_02_rust_body_nohq.paa`) and two regenerated LFQuad2 maps (body + detail, 2026-08-30) all store:

| Where | What |
| --- | --- |
| Type | `0xFF05` DXT5 |
| `TAGG SWIZ` | `05 04 02 03` |
| Raw mip (decoder does **not** apply SWIZ) | `(R,G,B,A)=(0,Y,Z,255−X)` — R is 0 on 100 % of pixels; **alpha holds X inverted** |
| After `ImageToPAA.exe` with a `_nohq` filename | RGB `(X,Y,Z)` (deswizzled) |

(claim: CLAIM-TEX-NOHQ-ALPHA-INVERTED) The inversion was missing here until 2026-12-27: 1,470 vanilla `_nohq` share that type and that tag, and in twelve
of them, decoded both ways, the alpha is 255 − X within 0.03 levels. A reader that takes the alpha as X mirrors the relief from left to right.

**A normal map taken from another game can come in either layout** (added 2026-12-27): X in alpha, or plain RGB with X in red and an alpha of 255. Look at the
alpha before you choose the channel. A converter that always read alpha tilted the whole relief of a grenade to one side: its X was 1 everywhere. The
other 1,963 normal maps of that pack were right, so one good result does not prove the next.

Measure amplitude `mean(sqrt((R-128)^2+(G-128)^2))` and relief (percent of pixels with amplitude >25) on the **ImageToPAA-decoded PNG**. Derive packing from the current file and a vanilla `_nohq`, not from the suffix.

### Height-from-luminance (only if you have no baked normal)

If height is albedo luma (`0.2126 R + 0.7152 G + 0.0722 B`), dark is low. Build the DayZ normal as `normalize((-s·dx, -s·dy, 1))` after a Sobel/8 so Y is already DirectX/Y−. Then:

- Confirm the **sign** on a known dark seam with a 1D sweep. Horizontal groove: R>128 entering, R<128 leaving. Vertical groove: use G. Two opposing slopes into a height minimum = valley. The opposite is an inverted mold.
- **Recalibrate `s` per atlas.** A gain that landed inside vanilla on a 1024 body map overshot on a 512 high-contrast detail map. Prefer the lower-middle of a vanilla envelope; an exaggerated normal looks worse than a weak one.
- This method cannot tell painted dirt from a real groove. Do not treat it as a bake.

Evidence:

- Local lesson LL-123: `AI/20_Knowledge/lessons-learned.md:2111` to `:2123`.
- BI RVMAT basics documents X+ Y- normal convention: https://community.bistudio.com/wiki/RVMAT_basics
- Packing and sign: LFQuad2 body + detail regen 2026-08-30, raw mip 128 vs vanilla hatchback_02 / sedan_02 (`CODEX-SOL-NORMAL-20260830.md`, `GROK-DETAIL-20260830.md`).

## SMDI packing

| Channel | Meaning in a `Super` material, measured in game (`pbr-to-super.md`) | Value |
| --- | --- | --- |
| R | Nothing | 255; ImageToPAA forces it for `*_smdi.*` anyway |
| G | How much the texel reflects. Head-on that is `specular[]` × G × F0, with F0 from the Stage6 curve | 0 is no reflection; more is shinier |
| B | Narrows the highlight: its exponent is B × `specularPower`. It does not make it weaker | 255 when `specularPower` already fits the material |
| A | Not used by the material | preserve/export safely |

**No level of G or B means "steel" or "rubber" by itself.** The rvmat multiplies both, so a number copied from another material is only right together
with its `specular[]`, `specularPower` and Stage6. On the vanilla `motorbike_02` body the red paint has a median G of 5. Take the levels, constants included, from one
of these:

- **the look of the PBR source**: `pbr_to_dayz.py --profile physical`, or for an even material the table in `pbr-to-super.md`, "A flat material, with
  constants instead of maps";
- **the look of vanilla**: the medians by material in `pbr-to-super.md`, "What vanilla ships";
- **the object next to it**: §Calibrating against a vanilla asset of the same family, below.

Evidence:

- BI Super shader channel description: https://community.bistudio.com/wiki/Super_shader
- Community DayZ Modders SMDI discussion: https://www.answeroverflow.com/m/1512098192869818471
- Measured DayZ `_smdi` PAAs (ticket fb-20260921-164235-718f, 2026-09-21): four assets (searchlight, battery_adapter, housing, battery_charger) decode with R min/mean **255**; G/B carry specular/gloss. `dayz-model-pipeline/references/procedural-textures.md` §7 generator/presets were wrong (old R=specular / B=Detail Index) and are now aligned to this packing.

### From a metallic/roughness set to the G channel (added 2026-10-07)

Community rule (Strykar, DayZ Modders Discord, 2026-10-07, `unverified` in game): do not copy a metallic map
straight into specular. Metallic is a blend factor between dielectric and metal, not a reflectance: copied as
specular, its black (insulators: wood, cloth, plastic) becomes zero specular, while real insulators reflect about
4 % at normal incidence (2-16 %) and metals 70-100 %. Replace the black with **#383838** and keep the bright metal.

- Arithmetic, checked offline: 4 % linear encoded to sRGB = 0.2209 → **56 = 0x38**; read back as sRGB it is 3.95 %.
- **The assumption is wrong: Super reads `_smdi` as plain numbers** (measured in game 2026-12-26, `pbr-to-super.md`). 0x38 is 0.22 of
  full scale. What a texel reflects head-on is `specular[] × G × F0`, with F0 from the Stage6 curve, so there is no level of G that means
  4 % by itself: with `specular[]` 1.2 and `fresnel(0.9,1.8)` it is 18 of 255, and 56 would be 12.5 %. It fits the
  comments of DayZ Tools `Bin/ImageToPAA/TexConvert.cfg`, which call the colour classes "sRGB color space" and `*_smdi.*` nothing.
- Strykar's right-click tool (`DayZ_Specular_Converter.zip`, ImageMagick) composites solid #383838 over the
  metallic map using the inverted metallic map as mask. Derived from ImageMagick's masked-composite rule for opaque
  inputs without an alpha channel (with alpha, ImageMagick masks by the mask's alpha instead of its intensity), not
  run here (no ImageMagick on this machine): `out = m·m + 0.2196·(1 − m)`, so 0 → 56, 64 → 58, 128 → 92, 255 → 255.
  Correct for a binary metallic map; it **darkens antialiased or grey transitions** (m² instead of m).
  [DESIGN] The textbook form is the linear blend `out = 0.2196 + (1 − 0.2196)·m` (128 → 156); pick one on purpose.
- Metal comes out at the metallic value (white = 255), not at the albedo's F0 colour. DayZ's G is a scalar, so that
  loss is inherent to the packing, not a tool bug.
- The tool writes a greyscale `<name>_Specular.<ext>` beside the source. It is the **G source of `_smdi`**, not a
  `_smdi`: pack R = 255, G = this map, B = the sharpness of the highlight. Plain inverted roughness is not that value: B multiplies
  `specularPower`, and with 300 a roughness of 0.4 needs a B of 42, not 153 (`pbr-to-super.md`).
- Third-party payload with unknown licence: cite it, do not vendor it into the pack.

### Combining metallic and roughness into one G (added 2026-11-30)

With a metallic map and a roughness map, one working conversion is:

[DESIGN]

```python
gloss = 1.0 - roughness
spec  = (base + (0.32 - base) * clip(metal, 0, 1)) * (0.35 + 0.65 * clip(gloss, 0, 1))
```

where `base` is the surface's dielectric specular level (about 0.03-0.22) and `0.32` is the tool's "metal peak". In the add-on, `gloss = 1.0 - roughness` only when a roughness map is present; with no map it uses the surface gloss when the roughness value counts as default (below), otherwise `1.0 - rough_val`, and a missing metallic map falls back to the socket value if positive, else the surface `metal` constant. Treat it as a starting model, not a calibrated reflectance: it caps metal at 82/255 and multiplies by gloss, so a metal with gloss 0.5 reaches about 55/255, and it cannot represent the 70-100 % reflectance the metallic-to-G rule above assumes. The author's code comment reports matte vanilla weapons at G 0.10-0.18 and polished steel at 0.30-0.50 but cites no measured `_smdi` asset; use the formula only when the closest vanilla asset of the same family measures near it, and remember the sRGB/linear question for G is still open.

- Do not treat a Principled roughness of exactly 0.5 as "unset" unless the importer is known to leave that default on untouched materials. The add-on applies that sentinel only when there is no roughness map, with a tolerance of 1e-4, and also treats a linked-but-unresolved roughness (no float value) as default. A deliberate 0.5 is a valid roughness and silently replacing it with a per-surface gloss makes the output depend on an invisible default; record whether a constant roughness was authored or defaulted, and prefer an explicit marker over 0.5 as the sentinel.

The vanilla levels measured on 2026-12-26 confirm that the cap is too low for exposed metal, and that the base colour has to be
darkened as well: see `pbr-to-super.md` before converting a PBR set.

### Resolving PBR siblings next to the albedo (added 2026-11-30)

When the importer does not link the metallic/roughness/AO maps, the add-on derives them from the albedo name: it lower-cases the stem and strips a trailing colour word matching `(base_?colou?r|albedo|diffuse|colou?r|_col|_bc|_co|_d|_basecolor)$`, then looks in the same folder for files that start with the remaining prefix. If no colour word is stripped (the prefix is empty or equals the stem), or the folder does not exist, it finds no siblings.

| Sibling suffix (regex tail) | Channel map |
| --- | --- |
| `occlusion_?roughness_?metal(lic\|ness)?`, `_orm`, `_arm` | R = AO, G = roughness, B = metallic |
| `metal(lic\|ness)?_?roughness`, `_mr` | G = roughness, B = metallic (no AO) |
| `roughness`, `_rough`, `_r` | grey = roughness |
| `glossiness`, `_gloss`, `_g` | grey = gloss; **invert** to roughness |
| `metal(lic\|ness)?`, `_metal`, `_m` | grey = metallic |
| `ambient_?occlusion`, `occlusion`, `mixed_?ao`, `_ao` | grey = AO |

Grey means the mean of RGB. The add-on accepts a sibling only when the remainder after the prefix is non-empty and at most 32 characters and the extension is an image type (`.png`, `.jpg`, `.jpeg`, `.tga`, `.tif`, `.tiff`, `.bmp`); the first matching file in sorted order wins per channel kind. As an added guard the add-on does not have: a single-letter suffix (`_r`, `_g`, `_m`) is ambiguous, because a red or green mask can look like roughness, gloss or metal, so require a whole-word match on the stem and list the chosen file in the build log. Prefer a linked node in the material graph over any filename guess. `scripts/pbr_siblings.py` is an adaptation with its own colour-word and suffix rules, not this resolver verbatim; check its header before treating its output as the add-on's.

### Resolving maps from a material graph (added 2026-11-30)

Before the folder, read the material graph. For the `Metallic` and `Roughness` Principled inputs (and for the glTF occlusion input below), the add-on walks upstream for at most 10 hops to the first `TEX_IMAGE`. A `Separate Color`/`Separate RGB`/`Separate XYZ` node selects a channel by its output name (`R`/`Red`/`X` = 0, `G`/`Green`/`Y` = 1, `B`/`Blue`/`Z` = 2, `Alpha` = 3); an `Invert` node toggles inversion; `Normal Map` and `Bump` are pass-through for the colour path. At each intermediate node it follows the first linked input named `Color`, `Image`, `Vector` or `Fac` when one exists, otherwise the first linked input, except at an `Invert` node, where it follows the linked input named `Color` in preference to any `Fac` input even when `Fac` appears first. A direct image connection uses the mean of RGB for a scalar map, except an `Alpha` output, which selects alpha.

- glTF imports expose ambient occlusion on a `GROUP` node with an input named `Occlusion`; the add-on reads it there, through the same walk, before falling back to a sibling `_ao`.
- A linked node wins over a file next to the albedo for metal, roughness and AO. A `_gloss` sibling is gloss, not roughness: invert it, and use it only when no roughness map is present.
- Base colour and normal do not use that walk in the add-on: a second resolver follows "the last linked input" at each intermediate node until a `TEX_IMAGE`, with no `Separate`/`Invert` handling, so it can pick the wrong branch of a mix or bump chain. Use one resolver for every Principled input instead, refuse to guess when more than one candidate branch is linked, and give base colour and normal the same `Separate`/`Invert` handling as metal, roughness and AO. That single-resolver rule is a correction to the add-on, not its behaviour.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Packing the `_smdi` from `_Specular` + roughness/gloss (added 2026-10-07)

Strykar's second tool ("DayZ SMDI Channel Packer", DayZ Modders Discord, 2026-10-07; `DayZ_SMDI_Packer.zip`,
`Pack_SMDI.bat` read 2026-10-07, not run: no ImageMagick on this machine). Right-click any image; the batch strips
`_Specular` from the name to get `<base>`, looks for `<base>_gloss`, `_glossy`, `_glossiness`, `_rough`,
`_roughness` or `_r` **with the same extension**, and runs one ImageMagick `-combine`: R = the specular filled
white, G = the specular as grey, B = the gloss as grey (`-negate` when it is roughness). Output `<base>_SMDI<ext>`.
That is the channel order of the packing table above; inverted roughness as B comes out too sharp (`pbr-to-super.md`). What reading the
script shows:

- **Roughness beats gloss.** The roughness loop runs after the gloss loop and overwrites the match, so with both
  `<base>_gloss` and `<base>_rough` present the B channel is the inverted roughness, whatever the user meant.
- **Only exact siblings match**: same `<base>`, same extension. A `.png` specular next to a `.tga` roughness gives
  "Could not find a matching gloss or roughness map". The `_r` suffix is narrower than the post suggests
  (`<base>_r<ext>` only), but a red mask named that way would still be read as roughness.
- `cmd` substitution is case-insensitive, so `_Specular`, `_specular` and `_SPECULAR` all strip, wherever they sit
  in the name. Under `EnableDelayedExpansion`, a path containing `!` breaks the lookup.
- The output keeps the input's extension: a `.jpg` specular gives a lossy `_SMDI.jpg`. Whether ImageMagick writes
  the `.tga` RLE-compressed is not verified here; if it does, ImageToPAA rejects it (see `SKILL.md`).
- The inputs must share dimensions; how `-combine` handles a size mismatch is not verified here, so resize first.

- [EXACT][CLAIM-TEX-SMDI-SUFFIX-R255] **Painting R white is redundant when the file goes through ImageToPAA.** `TexConvert.cfg` class
  `specular_diffuseinverse_map` (`*_smdi.*`): DXT1, `channelSwizzleR="1"`, G and B kept, `channelSwizzleA="1"`.
  Round trip 2026-10-07 on a 64² flat fixture with R = 0, G = 56, B = 200, one file per folder (NTFS folds case, so
  `x_smdi.png` and `x_SMDI.png` in one folder are the same file): `x_SMDI` and `x_smdi` both decode back as
  (255, 56, 200, 255); the control `x_plain` keeps (0, 56, 200, 255). So the match is case-insensitive, and the
  suffix, not the content, forces R to 255. That is also why the measured `_smdi` PAAs above read R = 255.
- [EXACT][CLAIM-TEX-SMDI-PROCEDURAL-CENSUS] **The procedural `#(argb,...)color(r,g,b,a,SMDI)` has no single "default".**
  Census of every vanilla `.rvmat` under `P:\DZ` (2026-10-07): 993 procedural SMDI textures: R = 1 in 372, R = 0 in
  564, 0 < R < 1 in 55, and 2 out of range (`color(100,100,100,1,SMDI)` in two `ww2monument` rvmats). 914 of them sit in
  `PixelShaderID="Super"` materials: R = 0 in 543, R = 1 in 325, 0 < R < 1 in 44, 2 out of range. The most common is
  `color(0,0,1,1,SMDI)` (297; e.g. `DZ/characters/bodies/data/jeans_f_grd.rvmat`, a Super material): G = 0, no
  specular at all. Super materials ship R = 0 that often because R does nothing: in game it changed no sphere
  (`pbr-to-super.md`). The census says nothing about which G is neutral for a
  given material. For a neutral dielectric without a metallic map, Strykar suggests a flat G of #383838 (same sRGB
  caveat as above).
- **Bit depth: write 8 bits per channel.** A 16-bit greyscale PNG fails ImageToPAA (tested, see `SKILL.md`,
  ImageToPAA section), and so do 16-bit grey with alpha, RGB and RGBA (tested 2026-12-30). Strykar advises the 64-bit Q8 ImageMagick build; what matters is the depth of the file actually written,
  so on a Q16 build force `-depth 8`. [DESIGN] Not run here (no ImageMagick on this machine). `Pack_SMDI.bat` passes
  no `-depth`, so a 16-bit source run through a Q16 build can give a 16-bit `_SMDI`, depending on the output format.
- Same licence rule: cite, do not vendor.

### `_smdi`/`_as` are data maps: write them as data, fail loudly (added 2026-11-30)

A `_smdi` or `_as` PNG is data, not colour. Set the image's colour space to `Non-Color` before writing the pixels, or write the bytes with a plain encoder that does not apply a transfer curve. The add-on's writer for these two maps creates a new Blender image and saves it without setting that colour space, so this is a correction to it, not a description of it. Decode the resulting PNG and compare G/B against the intended values; a file that looks plausible can still be gamma-shifted.

Never replace a failed conversion of a present `_smdi` or `_as` map with the map average or a flat white stage. That is what the add-on does: a failed `_smdi` conversion falls back to a procedural stage built from the mean specular and gloss, and a failed `_as` conversion (with AO present) leaves the flat white procedural stage. A mean SMDI keeps the material valid but destroys every per-texel specular/gloss difference, and the build looks successful. Fail the conversion, or keep the previous verified `.paa` explicitly, and report the missing map. (No AO at all is a different case: the add-on's flat white `_as` stage there is its no-AO default, not a failed conversion.) The same do-not-copy rule applies to a missing `_co`, where the add-on substitutes a procedural colour stage: fail rather than substitute it silently.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Calibrating against a vanilla asset of the same family (added 2026-11-02)

[DESIGN] Compare `_smdi` levels only between materials whose rvmat constants match: the map works together with the
rvmat's `specular[]`, `specularPower`, fresnel and env, so the same G can read differently under other constants.

[EXACT][CLAIM-TEX-MOTORBIKE02-BODY-RVMAT] The vanilla body material
(`DZ\vehicles\singletrack\Motorbike_02\data\motorbike_02_body.rvmat`, DayZ 1.30.164014) has
`specular[]={1.1,1.1,1.1,1}` and `specularPower=160` (`:14-15`), Stage6 `#(ai,128,1,1)fresnel(0.53,0.22)` (`:80`) and
Stage7 `dz\data\data\env_land_optic_co.paa` (`:92`). The mod body measured below already used those four values. [INFERRED] The maps are then the likely
cause of its difference from the vanilla; other material inputs, normals and viewing conditions were not compared.

[EXACT][CLAIM-TEX-VANILLA-MOTORBIKE02-CALIBRATION] Measured on 2026-11-02: the vanilla `motorbike_02_body_red_co.paa`,
`_smdi.paa` and `_as.paa` (DayZ 1.30.164014, `vehicles_singletrack.pbo`) against the body atlas of a mod motorbike before
its calibration, which its owner had judged worse than the vanilla in gloss and colour, seen side by side in game
(2026-10-26). Mip 0 decoded with ImageToPAA, `_smdi` and `_as` resampled to the `_co` size. Domain in both columns: the
texels whose `_co` is not black (largest channel > 6). Luminance 0.299 R + 0.587 G + 0.114 B.

| | Vanilla `motorbike_02_body` | Mod atlas before calibration |
| --- | --- | --- |
| `_co` luminance p10 / p50 / p90 | 24 / 56 / 99 | 30 / 41 / 112 |
| `_smdi` G (specular) p50 / p90 | 4 / 101 | 30 / 125 |
| `_smdi` B (gloss) p50 / p90 | 49 / 156 | 107 / 154 |
| `_as` G mean / median | 121 / 120 | 171 / 175 |

| Vanilla class (by `_co`, same domain) | Luminance p50 | `_smdi` G p50 / p90 | `_smdi` B p50 / p90 | `_as` G mean / median |
| --- | ---: | --- | --- | --- |
| red paint (saturation ≥ 0.35, red channel 20 over green and blue) | 92 | 5 / 52 | 55 / 82 | 137 / 146 |
| light metal (luminance > 110, saturation < 0.15) | 138 | 28 / 243 | 50 / 148 | 207 / 215 |
| mid grey (luminance 60-110, saturation < 0.15) | 73 | 49 / 174 | 47 / 159 | 183 / 201 |
| dark (luminance < 35) | 25 | 0 / 12 | 41 / 206 | 56 / 8 |

- Half of this body's texels have G ≤ 4 and its red paint sits at G median 5; the high values are in the p90 of the
  light-metal and mid-grey classes. The generic "worn painted metal" row above (G 70-130) is 14 to 26 times that paint
  median. These are the figures of one vanilla body: measure the vanilla asset closest to yours.
- The mod's darkest tenth was lighter (luminance p10 30 against 24), and its ambient shadow weaker (`_as` G median 175
  against 120).
- Name the statistic and the domain. On the vanilla dark class the `_as` G mean is 56 and the median 8. On the mod atlas the `_as` G median is 154 over all texels and 175 without the black ones.

Historical, the project's own account, not part of the measurement above: a factor computed over faces plus padding left
one class of the mod at luminance 48 against a target of 28.

[DESIGN] Procedure: decode the shipped PAAs of the closest vanilla asset of the same family and of the mod, not the PNG
sources; check that the rvmat constants match; set G and B per surface class with the vanilla figure beside each, stating
domain and statistic; then look in game next to the vanilla asset under the same light.

[INFERRED] The `#383838` (56) floor of §From a metallic/roughness set reads G as an sRGB-encoded reflectance; this vanilla
paint sits at 5. That is one more hint against reading G as an F0: for a vehicle, calibrate on a vanilla asset rather than
on the floor.

### A per-material change on a baked atlas leaves a DXT block staircase next to a material it skips (added 2026-11-02, LL-570)

(claim: CLAIM-TEX-DXT-STAIRCASE-SAME-ISLAND) Historical, the project's own account with no versioned evidence: a per-material `_smdi` recalibration raised a fuel tank's mirror paint from
about G/B 100/190 to 205/237 and gave no class to the logo panel that shares its UV island. The mod's step that keeps the
old value in every 4×4 DXT block holding texels of another material (so that DXT1 does not mix two islands) then left at
G≈100 74 % of the mirror texels within 2 px of the logo, and 33 % of those 2-4 px away. With the logo given the class of
the paint around it, that stale rim measured 0 %.

(claim: CLAIM-TEX-DXT-STAIRCASE-INGAME) Historical, the project's own account with no versioned evidence: in game (2026-10-28), before the fix: a sawtooth line under the logo seen up close,
and a two-tone tank, matte bands around the logo and a mirror centre. After it, the tank read one tone from the top view;
the close-up of the sawtooth was not looked at again in game (that run's frame was degraded).

[DESIGN] What follows from that one case:
- Give a decal or logo under clear coat the class of the paint around it, not "no class".
- Before accepting a per-material change, measure by distance to the border with each neighbour in the same island: the
  share of border texels that did not change while the interior did. A rim of 2-4 texels that kept the old value is the
  staircase.
- Keeping whole DXT blocks next to a foreign island is this pipeline's tradeoff, not a general rule: it also restores the recalibrated island's texels in shared blocks, and DXT1 shares one palette per 4x4 block anyway. Check the border
  of both islands and tell restored values apart from compression artifacts. The measured step was inside one island, between the mirror paint and the logo left without a class.

## Export and path rules

- Final config/rvmat references should point to `.paa`, not `.png`, `.tga`, `.jpg`, or `.dds`.
- Use packed game paths such as `dz\...` or `myaddon\...`, not local absolute filesystem paths.
- Keep source files (`.png`, `.xcf`, `.psd`, `.blend`, `.sbsar`) outside final game paths or under a clear source/art folder excluded from PBO if needed.
- When a tool auto-converts by suffix, still verify the resulting `.paa` visually and in-game. Treat community claims about automatic TexView suffix behavior as helpful but not canonical until tested locally.

**A `.png` path inside a shipped `.rvmat` is not proof of a broken reference.** [EXACT] All 1,468 texture references
in this mod that name a `.png` — for example `texture="moon\data\layers\s_000_000_lco.png"` (Moon:
data/layers/P_000-000_L02.rvmat:9) — point at a name the add-on does not ship: there are 0 `.png` files in its
tree. Each of the 968 distinct names has a `.paa` with the same stem beside it, upper case in the file
(`S_000_000_lco.paa`) against the lower case of the rvmat. The rule above governs what you author; the audit
consequence is the other half: in a downloaded add-on, a `.png` reference whose `.paa` twin exists is not a missing
asset, and one without a twin is.

### Resolution: power of two, the 2048 cap, and derived-map size (added 2026-11-30)

Do not round width and height to powers of two independently. Each axis rounded on its own changes the aspect ratio (1000x700 becomes 1024x512), which squashes every UV, and the rounding can upscale a map that was already below the cap (1500 becomes 2048, not 1024). Resize preserving aspect into the largest power-of-two rectangle that fits, then pad (edge padding; transparent only where the map's alpha is meant to be used, and outside the used UV island) or crop. If a non-square atlas is unavoidable, accept the padding, not a non-uniform scale. `ImageToPAA` rejects non-power-of-two input; treat that as a converter limit, not an engine rule (see `SKILL.md`).

A 2048 cap is a pipeline policy, not an engine or `ImageToPAA` limit: 4K is used for large vehicles and buildings. Choose the cap per asset and per texel budget, record the chosen size, and never downscale a 4K source to 2048 silently.

When baking `_smdi` and `_as`, take the output resolution from the largest contributing map (metal, roughness, AO), not from the colour map alone. The add-on does the opposite: it sizes both maps from the colour map alone (power-of-two, capped at 2048), or at 512 squared when there is no colour map. A model with a 2048 roughness map and no `_co` otherwise bakes the SMDI at 512 squared, and a 2048 roughness under a 1024 `_co` is resampled to 1024. If the maps differ in size, record the resampling and check UV alignment after scaling.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Format, size and memory of each suffix (census, added 2026-12-27)

(claim: CLAIM-TEX-FORMAT-CENSUS) The headers of the 28,026 `.paa` under `P:\DZ`. ImageToPAA picks the format and the channel order from the file name, so a
file with the right suffix comes out like these.

| Suffix | Files | Format | `SWIZ` tag | Longest side, most used first |
| --- | ---: | --- | --- | --- |
| `_co` | 5,998 | DXT1 | none | 1024 (36 %), 2048 (34 %), 512 (25 %) |
| `_ca` | 1,529 | DXT5 | none | 512, 1024, 2048 |
| `_nohq` | 3,767 | DXT5 | `05 04 02 03` | 1024, 2048, 512 |
| `_smdi` | 2,602 | DXT1 | `08 08 02 03` | 1024, 2048, 512 |
| `_as` | 1,052 | DXT1 | `08 08 02 08` | 2048, 1024, 512 |
| `_mc` | 1,173 | DXT5 | none | 1024, 2048, 512 |
| `_dt` | 135 | DXT1 | `08 00 00 00` | 512, 1024 |
| `_mask` | 922 | DXT1 | none | 2048, 1024, 512 |
| `_dtsmdi` | 472 | DXT1 | `08 01 02 03` | 1024, 2048, 512 |
| `_ads` | 431 | DXT1 | `08 08 02 03` | 2048, 1024 |
| `_no` (old normal map) | 104 | DXT1 | `08 01 02 03` | 2048, 512 |
| `_nopx` | 36 | DXT5 | `05 00 02 03` | 2048 |

- The blue of `_ads` is a shadow coefficient in `Multi`, by the description of the engine; in `Super` it does nothing (`engine-visual-levers.md`).
- **All 28,026 are powers of two, and they need not be square.** 17 % of the `_co` are not: 906 are 2:1, 80 are 4:1, and two reach 64:1.
- **4096 is rare**: 12 of the 5,998 `_co`, six of them characters. The game does draw that size (claim: CLAIM-TEX-4096-DRAWN): with a different colour in each copy of the texture, the 4096 one showed in `_co`,
  `_mc`, `_nohq` and `_smdi` where the face had room for it on the screen, and from there on the copy that matched the pixels. So it is only seen when the whole UV square would fill more than 2048 pixels.
- **The companion maps have the size of the colour**: 93 % of the `_nohq` and 91 % of the `_smdi`. `_as` is smaller in 30 %.
- The smaller copies stop at 4 pixels on the short side.
- Memory is arithmetic: DXT1 takes half a byte per pixel and DXT5 a whole one, plus a third for the smaller copies. A set of `_co`, `_nohq`, `_smdi` and
  `_as` weighs 3.3 MB at 1024, 13.3 MB at 2048 and 53 MB at 4096, and 40 % of that is the normal map. The median vanilla set weighs 2.7 MB, and one in
  ten passes 10.7 MB.

### Pixels per centimetre in vanilla (census, added 2026-12-27)

(claim: CLAIM-TEX-TEXEL-DENSITY-CENSUS) Pixels of the `_co` per centimetre of surface, in the most detailed visual LOD of 797 vanilla models. A model counts
with the median of its sections, weighted by area; sections whose UVs repeat are left out, and 628 models had something left.

| Objects (models) | Pixels per cm: median (10th to 90th percentile) | Usual `_co` | m² that 1024² / 2048² cover at the median |
| --- | --- | --- | --- |
| Long guns (34) | 41 (25–62) | 2048 | 0.05 / 0.19 |
| Pistols (15) | 48 (27–81) | 1024 or 2048 | 0.03 / 0.12 |
| Magazines (28) and attachments (22) | 37 (23–66) and 39 (25–54) | 1024 | 0.05 / 0.18 |
| Melee weapons (24) | 41 (22–84) | 2048 | 0.04 / 0.17 |
| Tools (35) and food (36) | 33 (14–54) and 30 (15–62) | 1024 | 0.08 / 0.3 |
| Loose vehicle parts (24) | 26 (14–56) | 2048 | 0.12 / 0.48 |
| Medical items and radios (34) | 24 (16–36) | 512 | 0.15 / 0.6 |
| Headgear, masks and glasses (36) | 22 (12–48) | 1024 or 512 | 0.16 / 0.64 |
| Backpacks (28) | 15 (12–23) | 1024 | 0.35 / 1.4 |
| Shoes and gloves (33) | 15 (12–36) | 512 | 0.33 / 1.3 |
| Tops and vests (29) | 12 (10–18) | 2048 × 1024 | 0.5 / 2.1 |
| Pants (38) | 9 (8–16) | 1024 | 0.95 / 3.8 |
| Animals and infected (35) | 11 (8–18) | 2048 | 0.7 / 2.9 |
| Vehicle bodies, doors and wheels (30) | 6 (3–9) | 1024 | 1.6 / 6.5 |
| Furniture (35) | 3 (1.5–20) | 2048 | 7.5 / 30 |
| Buildings (25) | 2.6 (1.5–7.6) | 1024 | 11 / 46 |

So vanilla spends 25 to 50 pixels per centimetre on what is held in the hands, 9 to 22 on what is worn, and 3 to 6 on what stands around. To size
an atlas: side = 100 × (pixels per cm) × √(surface in m² / share of the atlas that the islands fill); that share is 0.6 to 0.8 in vanilla. A rifle
of 0.15 m² at 41 pixels per cm that fills 77 % of its atlas needs 1,800, so 2048. [DESIGN] Under the 10th percentile an object looks blurred next to its
vanilla neighbours; over the 90th, memory goes into pixels that nobody sees.

### How ImageToPAA makes the smaller copies (added 2026-12-26)

(claim: CLAIM-TEX-IMAGETOPAA-LEVELS) Every PAA carries copies of 1/2, 1/4, 1/8 and so on, and the game shows them as soon as the
object is a little away. The suffix decides how ImageToPAA makes them. Measured with 256² test patterns under each suffix, decoding
every level:

| Suffix | How the copies are averaged | Consequence |
| --- | --- | --- |
| `_co`, `_ca` | as light: a one-pixel black and white pattern becomes 188 | correct for colour |
| `_smdi`, `_as`, `_mc`, `_sm`, `_mco`, `_lco`, `_mask`, `_dxt1`, `_dxt5` | as stored numbers: the same pattern becomes 127 or 128 | correct for data. A colour map exported as `_dxt1` gets darker with distance |
| `_ca`, `_cat`, `_can` | colour weighted by alpha: transparent texels do not leak in | the colour under alpha 0 does not matter in the copies |
| `_mc`, `_dxt5` | colour and alpha apart | the colour under alpha 0 does leak in: paint it like its neighbours |
| `_dt`, `_cdt`, `_nof`, `_nofhq` | average, then a fade to neutral | contrast left at levels 0 to 6 of a `_dt`: 100, 100, 81, 74, 66, 50 and 25 % |
| `_nohq`, `_no`, `_ns`, `_nopx`, `_novhq` | average, then normalised again | relief finer than the copy disappears without a trace: slopes of 35° to both sides became a flat normal |

- A `_dt` takes its three channels from the **alpha** of the source. An opaque PNG gives a white detail map, not the drawing.
- The last row is why a surface with fine relief looks more polished from a distance: the relief goes and the gloss stays. See
  `pbr-to-super.md`, "Fine relief at a distance".
- The `AVGC` tag of a `_co` is averaged as light too: bands of 64 and 192 give 146, against 128 in a `_smdi`.

### What the compression costs each map (added 2026-12-27)

(claim: CLAIM-TEX-DXT-LOSS) 147 conversions with ImageToPAA, decoded and compared with their source, in levels of 255:

| Map | Mean error |
| --- | --- |
| `_co` | R 1.3, G 0.9, B 1.4 (95th percentile 3 to 4) |
| `_smdi` | G 0.9, B 1.4; single texels can be far off (up to 212) |
| `_as` | 0.4 |
| `_nohq` | 0.2 to 0.3° on smooth relief, 2.9° on fine noise |

- **Resolution matters more than the format.** Half the size multiplies the error by 2.3 in `_co` and by 3.1 in `_smdi`.
- **Nothing done to the source beforehand helped**: dithering or blurring it first gained nothing in any of 190 comparisons.
- **A `_smdi` saved as `_dxt5` or `_ca` is not better**, and it weighs 9 to 70 % more.
- **Do not put unrelated fine noise in G and B of a `_smdi`.** They share a palette of four colours per 4 × 4 block, and the error of B grows 1.9 to
  4.3 times. Let the same scratch or grain drive both.
- A smooth ramp of 256 levels keeps 214 in G and 125 in B: a wide gradient belongs in G.

### Padding between UV islands (added 2026-12-27)

(claim: CLAIM-TEX-ATLAS-MARGIN-CENSUS) Of 576 vanilla `_co` atlases, 404 (70 %) fill the whole background with extended colour. In the other
172 the colour goes on for 8 px around each island at 1024 (2 to 22 between the 10th and 90th percentiles) and 14 px at 2048 (4 to 42), which
survives three halvings. The islands cover 70 % of the atlas (34 to 84). [DESIGN] Fill the whole background when the baker can; if not, leave at
least 8 px at 1024 and 14 px at 2048. The same goes for `_nohq`, `_smdi` and `_as`.

### Vanilla ground (census, added 2026-12-27)

(claim: CLAIM-TEX-TERRAIN-CENSUS) The 21,363 cell materials of Chernarus, Livonia and Sakhal (`P:\DZ\worlds\*\data\layers\p_*.rvmat`) follow one recipe:
`PixelShaderID="TerrainX"`, `VertexShaderID="Terrain"`, no `renderFlags[]`, `specular[]` 0.

| Stage | Texture | What it holds |
|---|---|---|
| 0 | `s_*_lco` | Satellite, 512² DXT1 over 512 m (427 m in Livonia): 1 to 1.2 pixels per metre |
| 1 | `m_*_lca` | Which surface goes where, 512² DXT5 over the same area |
| 2 | `#(rgb,1,1,1)color(0.5,0.5,0.5,1,cdt)` | Neutral |
| 3, 5 … 13 | `_nopx` | Relief and height of up to six surfaces; four is the commonest number |
| 4, 6 … 14 | `_ca` | Their colour |

- **Mask**: black, red, green and blue with alpha 255 are the first four surfaces. Alpha 128 is the fifth and alpha 0 the sixth, whatever the colour.
- **Surfaces**: 37 pairs, 2048² DXT5 both files (one pair is 4096²), repeated 10 times over `tex`. The `.wrp` gives texture cells of 60 m in Chernarus and
  50 m in Livonia. If `tex` runs once over a cell, a repeat takes 6 or 5 m, which is 3.4 or 4.1 pixels per centimetre. Four
  photographs from 22 m above the ground showed no repeat that could be measured, so this stays computed.
- **The constants belong to the world**: `ambient[]`, `diffuse[]` and `forcedDiffuse[]` are 0.9, 0.9 and 0.02 in Chernarus, 1, 0.7 and 0 in Livonia, and 1, 1
  and 0.02 in Sakhal. Judge a ground texture with those of its own map.
- **Colour**: mean of the `_ca` from 0 to 255, dirt 50,41,30; gravel 63,54,36; dry grass 73,58,28; forest floor 45 to 84, 34 to 59, 20 to 40; rock 36,41,33;
  concrete 96,91,82; snow 225. Livonia's five grass and flower colours share one mean, 26,31,11.
- **Height** (red of `_nopx`): mean 60 to 169, standard deviation 10 to 58. One relief can serve several colours: `en_grass1_nopx` goes under four.
- **The alpha of the `_ca` is not coverage.** It averages 0 to 16 in 28 of the 37 and 255 in nine from Livonia, with the same shader. What it does was not
  measured.

### Nasdara ground: `TerrainSNX` (census, added 2027-01-01)

(claim: CLAIM-TEX-TERRAINSNX-NASDARA-164484) Nasdara's 7,930 cell materials (`worlds_nasdara_data.pbo`, 1.30.164484) use two shaders. 2,295 follow the
`TerrainX` recipe above. The other 5,635 say `PixelShaderID="TerrainSNX"`, with the same `VertexShaderID="Terrain"`, and add one texture:

| Stage | Texture | UV |
|---|---|---|
| 14 | `n_<col>_<row>_no.paa`, a normal map of the tile, 512² DXT1 (1,849, one per tile) | `TexGen3`, the one of the satellite |

- All 5,635 have it and no `TerrainX` material does. Sakhal's 4,740 materials are all `TerrainX`.
- **Five surfaces at most.** In `TerrainX`, stage 14 is the colour of the sixth surface. The 470 materials with six slots stay in `TerrainX`; so do 1,825 with fewer.
- [DESIGN] For a custom terrain: keep a cell at five surfaces or fewer if it needs the tile normal map. What the shader looks like in game, and whether
  Terrain Builder can write it, were not checked.

### Sourcing image files and PBR map pairing (added 2026-11-30)

Before declaring a texture missing, retry the same stem with the other source extensions. The add-on's image check tries `.png`, `.jpg`, `.jpeg`, `.tga`, `.tif`, `.bmp` next to the stored path (same folder, same stem); wider extension sets (`.dds`, `.exr`, `.hdr`, `.webp`, `.tiff`) belong to other parts of the add-on, such as its texture-file search, not to this retry. An FBX often stores a `.tga` name for a folder that ships `.png`. An image that already has data (non-zero size, for example a packed image) is usable with no file on disk. If no data is found, the add-on logs the path and skips that map; never bake it as black. For a missing `_co` it instead falls back to a flat procedural colour: do not copy that fallback silently (see §`_smdi`/`_as` are data maps above).

Do not assume every PBR map is attached by filename. In a weapon import, filename matching may identify only the base colour and the normal; metallic, roughness and AO arrive through linked nodes or through a sibling resolver keyed on the albedo name (see §Resolving PBR siblings next to the albedo). If the albedo is missing or does not carry a recognised colour word, there is no prefix to derive the siblings from. List the maps actually found and the ones still missing before building the SMDI.

Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Opaque storage props: audit the surface, not the colour name

**Before baking a full map set per paint, compare what each material actually
references.** A suffix census can both invent missing maps and hide real ones.

### Four Workshop inventory checks (2026-12-12)

Only file names in the specified PBO directories were checked (case-insensitive,
direct children). These are not observations of bindings, pixels or runtime
behaviour. Steam item IDs identify the mods; the source map pins the directory
headers. A colour word is a candidate for inspection, not proof of albedo.

| Item and PBO directory | File names observed | Mistake to avoid |
| --- | --- | --- |
| RaG_BaseItems 2878980498, `rag_baseitems_chests.pbo`, `big_chest/data` vs `small_chest/data` | Both have `metal.rvmat` and metal colour, normal and SMDI names. Only the small chest folder has `metal_as.paa`. | A global basename search falsely supplies an AS sibling for the big chest. |
| MMG Base Storage 3210162677, `MMG_storage.pbo`, `data/fridges/old_fridge` | Body and door each have a base, damaged and destruct RVMAT name, but only one `_nohq`, one `_as` and one `_smdi` name per part. | Do not multiply the bake count by the number of state files. |
| Paragon Storage 3010267444, `ParagonStorage.pbo`, `fridge/data` | Black and white PAA names lack `_co`; the folder also has deployable, undeployable and glass material names. | A `*_co.paa` filter misses both colour candidates. Keep glass and placement previews separate from opaque paint. |
| DayZ-Expansion-Personal-Storage 2946236937, `personalstorage_objects.pbo`, `protectorcase/data` | Six `_co.paa` names and no local RVMAT. | Record the binding as unknown until the base object and dependencies have been checked. |

### A control with readable bindings

[EXACT][CLAIM-TEX-PROP-STAGE-DELTA] In the vanilla files under
`DZ/gear/containers/data/`, `barrel_blue.rvmat` and `barrel_red.rvmat` both name
`barrel_red_nohq.paa` at Stage1 and use a procedural AS at Stage4. Stage5 names
a different SMDI per colour. In `barrel_blue_damage.rvmat`, Stage1, 4 and 5
keep the blue material's inputs; Stage3 changes from a procedural input to
`generic_damage_mc.paa` (all three files: lines 7, 9-11, 33-35, 45-47, 57-59).
These are `Super` materials. The vanilla kitchen fridge is a counterexample to
assuming Stage5: `DZ/structures/furniture/kitchen/fridge/data/fridge.rvmat:7-23`
uses `NormalMapSpecularDIMap`, a procedural normal and a Stage2 SMDI.

### Apply this to your own prop [DESIGN]

1. Make one row per **part / selection, paint and state** that the model and
   config actually bind. Record the face colour separately from the full
   RVMAT path. Keep unresolved rows; do not generate every combination.
2. Compare the shader and each stage's resolved path or procedural input,
   UV source and transform. Check material constants too. Reuse an existing
   map only when the surface, UVs and intended response match. A shared
   normal does not imply a shared specular map or an interchangeable RVMAT.
3. **Negative check:** if the body explicitly references a missing AS file,
   a same-named door file elsewhere must not make the check pass. Resolve the
   declared path across known dependencies. If the stage is procedural,
   expect no file; if only the directory is known, report *unverified*.
4. Preview the two paints under the same grazing light, then change state
   on one. Check that relief stays aligned, highlights change only as
   intended, and the wear overlay reaches the intended part. Record this
   separately from the path audit.

### Comparing a Super material with its preview in game

[DESIGN] When paint looks washed out, try a controlled material swap before rebaking the atlas.

1. Match the deployed PBO hashes to the build. Fix the class, damage state, mesh, atlas, camera, field of view, weather and light. Compare game captures to each other. Use the preview as a visual reference.
2. Repeat the original through the same override to measure variation. In a separate pass apply an unmistakable colour to the target selection. If it colours other parts or misses the intended faces, fix the binding first.
3. Swap only the Stage7 environment. Hold Stage6 and the other maps fixed. Try specular strength separately, then compare the Stage1 normal with a flat control. For a colour cast, vary diffuse, ambient and specular RGB one at a time with the same atlas.
4. Wait for complete parts, sharp textures and stable shadows across successive frames. Measure colour, brightness and highlight spread inside each surface away from edges. Track a background patch too. A change within repeat variation or a shifting background is inconclusive.
5. If geometry also changed, put the previous mesh under the current materials. Repeat exterior and pilot views separately. A restored outline alone does not identify which LOD was drawn.
6. Retest the finalists under a second light and at a grazing angle. Restart with the intended class and packaged candidate alone. Repeat the matched views and retain the images, camera settings and hashes. <!-- claim: CLAIM-QUEUE-566-DAYZ-TEXTURE-PIPELINE -->

### Triangular patches after simplifying an atlas mesh

[DESIGN] For an unexpected triangle on a reduced visual LOD, check the UV footprint before changing the material or flipping normals.

1. **Isolate the mesh.** Match deployed PBO hashes to the build. Repeat the same camera, lighting, weather, damage state and LOD. Try the earlier mesh with the current materials. Verify the surface, selection and UV set of each suspect face. Compare shared edges, winding and corner normals with the original component.
2. **Trace the atlas.** Match points in 3D to the same component before reduction. Interpolate the UVs from each triangle's corners and compare coverage on the original island. A coordinate inside the unit square can still land on the wrong island. Check intentional overlap, reprojection and lettering before treating a difference as a defect.
3. **Include the edges.** Sample the interior, vertices and edges at several mip levels in the actual decoded colour, normal, gloss and occlusion maps. Compare with the intended surface. A brightness threshold tuned for one paint cannot judge another finish or a logo.
4. **Preserve the artwork.** If one triangle crosses an intended seam, consider splitting it along that seam. Check the selections of any new point, both neighbouring triangles, UV continuity on each side and the enlarged logo against its source. A correction that removes a letter detail fails even if the dark count reaches zero.
5. **Wait for two loaded references.** Require a recognisable detail on the part and an independently recognisable background patch in repeated frames. Until both are textured and stable, withhold the visual verdict. A ready bridge, a fresh screenshot or two identical flat frames leave loading unresolved.

In one stationary, undamaged motorcycle comparison in daylight (SP-567), 178 of 408 initial paint samples fell below the chosen green-channel threshold. All 178 lay outside that component's original UV coverage. After an intermediate change, the interior grid on one face found zero dark samples out of 136. A denser grid including edges found 83 of 8,385 on that face at mip zero. Density and edge inclusion both changed. Repeat both controls and inspect the image before accepting a repair. <!-- claim: CLAIM-QUEUE-567-DAYZ-TEXTURE-PIPELINE -->
