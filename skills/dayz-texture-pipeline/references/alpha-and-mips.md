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
of 5,607 `Super`, 16 use 32, two 128, one 64 and one 256. 178 `Super` materials carry `NoZWrite`, the flag
that blends by the alpha (decals, glass).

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
