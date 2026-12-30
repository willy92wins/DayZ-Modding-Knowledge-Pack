# Alpha and mips on static objects

Use this check when the holes in a grille fill in, leaves disappear at a
distance, a sign gains a fringe, or glass looks solid. Start with the **face
and material on the affected visual LOD**, not a search for `_ca` files.
Record the bound colour texture (or procedural colour), selection override
and intended result. A normal map's alpha is not an opacity mask.

## [DESIGN] Compare the shipped levels

1. **Identify the test pair.** Use your own known-good and candidate exports
   of the same object. Hold the model, UVs and material fixed for a texture
   comparison. Check the packed paths and record each PAA's hash, format and
   actual mip dimensions. Compare like sizes; do not assume the smallest
   level is square. A missing decoder or an unreadable level means
   *unmeasured*, not zero coverage.
2. **Inspect the same region.** Decode the stored levels on your own asset,
   not resizes of the largest preview. Start with the largest, an intermediate
   and the smallest level where the feature should still read. For an atlas,
   follow one island in normalized UVs, not the whole sheet. Check against
   both dark and light backgrounds. If the edge picks up a neighbouring
   colour, try more gutter or extend edge RGB into transparent padding while
   keeping the mask fixed; re-export and compare again.
3. **Choose the right measurement.**
   - **Cutout (leaves, lettering, mesh):** for each sampled level, report the
     fraction of texels in the region whose 8-bit alpha is at least 64, 128
     and 192, separately. These are sensitivity probes; the cutoff that the
     game applies is in the rvmat (next section).
     Compare with the control and inspect the silhouette: equal area can
     still hide a closed hole. If only small levels diverge, compare the
     mip-generation settings before changing the material.
   - **Translucent (glass):** compare the gradients and overlapping panes
     against the control, not a binary coverage score. If the colour is
     procedural, skip the PAA test for that colour. See the
     [glass recipes](rvmat-cookbook.md).
4. **Separate mip and model changes.** Compare near and far views under the
   same lighting. If a change coincides with a visual LOD switch, check that
   LOD's geometry and binding before blaming filtering. Record what you
   actually saw; a header inventory is not a render test.

### [DESIGN] Sanity check for the coverage probe

An 8x8 checkerboard of 0 and 255 has 50% coverage at all three probes.
Average each 2x2 block and round halves up: the 4x4 level is uniformly 128.
Coverage is now **100%, 100%, 0%**, despite almost the same mean alpha.
A control split into four black columns and four white ones stays at 50%
for all three. This is synthetic arithmetic, not a converter prediction.

## The cutoff is in the rvmat (measured in game, added 2026-12-27)

(claim: CLAIM-TEX-ALPHATEST-RUNTIME) On a `Super` material, `renderFlags[]={"AlphaTest32"};` hides
the texels whose alpha is under 32 of 255 and draws the rest solid. `AlphaTest64` cuts at 64 and
`AlphaTest128` at 128. Photographed with one flat alpha on each side of the cut: 0.09 and 0.17, 0.20 and
0.30, 0.45 and 0.55; the ones that passed looked the same whatever their alpha.

With the flag known, count the texels at or over that value and leave the other probes. A lower cut
keeps thin things (leaves, wires) at a distance and lets their edges grow; a higher one thins them out.

Vanilla (claim: CLAIM-TEX-ALPHATEST-CENSUS): all 122 `Grass` materials use 32; of 122 `SuperHair`, 33 use 128 and 32 use 32;
of 5,607 `Super`, 16 use 32, two 128, one 64 and one 256.

## `Super` blends by the alpha without any flag (measured in game, added 2026-12-27)

(claim: CLAIM-TEX-ALPHA-NO-FLAG) With a DXT5 colour and no `renderFlags[]`, alphas of 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9 and 1 gave
opacities of 0.05, 0.09, 0.20, 0.29, 0.50, 0.73, 0.95 and 1 (photographed, set by `hiddenSelectionsTextures[]` on a model binarized with an
opaque colour). Vanilla does it on cars too: `truck_02_windows`, `van_01_glass` and the glass of `transitbus` have no flags. If a decal or
a pane comes out solid, look first at the file: only `_ca` keeps eight bits of alpha.

What vanilla uses each flag for (claim: CLAIM-TEX-RENDERFLAGS-CENSUS); 454 of 9,617 materials have one:

| Flag | Materials | Use |
|---|---|---|
| `NoZWrite` | 196, 178 of them `Super` | Glass and decals. The same pane with and without it looked alike in game |
| `AlphaTest32`, `AlphaTest128` | 172 and 35 | Grass, leaves, hair |
| `AddBlend` | 60 | Flames, muzzle flashes, lit lamps; with `NoZWrite`, the inner face of car windows (`glass_i.rvmat` of five cars) |
| `NoReceiveShadow` | 22 | Flames, lights that are on, reticles |
| `NoAlphaWrite` | 18 | Office windows and wall damage, with `NoZWrite` |
| `AlwaysInShadow` | 7 | The MRDS sight and the TLS3 light |

Only `NoZWrite` and the alpha tests have been tried in game here.

## Which pane is drawn first (measured in game, added 2026-12-30)

(claim: CLAIM-TEX-GLASS-ORDER) Blended panes of `Super` glass, one behind another, photographed from both sides:

- **Inside one model they are drawn in the order of the file**, wherever the camera is, and each one also writes its depth. Written from front to back, the first hides the ones behind it; from back to front they look right,
  but only from that side. With `renderFlags[]={"NoZWrite"};` none disappears, and the colours still mix in the order of the file. So write first the pane that is farther from where people look, and give `NoZWrite` to
  every pane that something has to be seen through.
- **Different objects are sorted by the position of the object.** With 26 cm or more between them they looked right from both sides, in whatever order they were created. With the objects 2 cm apart, and the panes 14 cm apart because they
  were moved inside their models, one hid the other. So put the origin of a loose pane in the pane.

## What the quality of textures of the player does (measured in game, added 2026-12-30)

(claim: CLAIM-TEX-QUALITY-OPTION) A board of flat pictures from 256 to 4096 px, whose every smaller copy has its own colour, and an M4A1, on one laptop with 8 GB of video memory, with the five steps of the texture option:

- At 1.2 m the five steps show the full copy of every size, 4096 included, and the gun keeps the same detail.
- At 6 m, zoomed, only the picture of 256 changes: the three lower steps show its copy of 128.

So on that computer the option took nothing away from a large texture. Whether it does with less video memory was not measured.

## A `_co` can carry holes (added 2026-12-27)

(claim: CLAIM-TEX-CO-HOLES) ImageToPAA reads the alpha of the PNG whatever the suffix. One texel under 255 is enough for a `FLAG` tag. A `_co`
stays DXT1, and its transparent texels become black holes of one-bit alpha.

- **On purpose** it is the cheap cut-out: 170 KB against 341 KB for a `_ca` of 512 px, with no `renderFlags[]`. Vanilla does it on barbed wire, the
  fishing net, vineyard wires and carousel chains, all plain `Super`; 80 of the 167 `Super` materials without flags whose `_co` has the tag are more
  than 10 % holes. On a wire mesh the colour stayed clean at every mip, and the cover grew with distance instead of vanishing: 0.21, 0.25, 0.28 and 0.34 at
  mips 0 to 3.
- **Give it an alpha of 0 and 255 only.** Up to 32 always made a hole and from 159 never; between them the converter jumped from one value to the next.
- **By accident** it ruins an atlas exported with a transparent background: the padding turns black, and so do the texels that islands share with
  it in the small mips. Save `_co`, `_nohq`, `_smdi` and `_as` without alpha. `scripts/pbr_to_dayz.py` does.

## Why names and tags are not a test

Offline Workshop snapshot (2026-12-12). Count entries, not unique images:

| Item / Steam manifest | Sample | PAA header observations |
| --- | --- | --- |
| 3303988563 / 1508192509100941600 | `plants_clutter.pbo`, all 29 ending in `_ca.paa` | All DXT5; 28 had a `FLAG` tag and one did not. The 7-9 stored levels ended at 4x4 (26), 8x4 (2) or 16x4 (1). |
| 2973953648 / 1313812437441537518 | `CustomRoadsigns.pbo`, all 41 PAAs | None ended in `_ca.paa` or `_co.paa`. All 41 were DXT5 with a `FLAG` tag and ten levels from 2048x2048 to 4x4. |

Checked the directory and in-bounds mip headers against nonzero offset
entries. Format and dimension interpretation follows the pack reader
(`tools/dayz-3d-viewer/dayz_3d_viewer/paa_to_png.py`, lines 29-33 and
301-329, commit `2987735b72b0a79e7a9c06cfd3b11542cd738a0b`).
The guide's entry in `sources/source-map.json` pins the full archives and
their directory prefixes by SHA-256. No Workshop pixels were decoded,
bindings inferred or game run. These counts identify files a suffix-only
audit would miss; they do **not** tell you which surfaces use opacity or
how the authors exported them.
