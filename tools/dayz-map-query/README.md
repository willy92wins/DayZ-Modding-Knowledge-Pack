# dayz-map-query

Read-only query of a DayZ map position: which usage flags and loot tier the
`areaflags.map` cell has, and which terrain surface (layer token, colour
texture, slot) sits under the point in the world data PBO. Standard library
only; the PBO reader is imported from `tools/dayz-vehicle-proxy-contract`.

## Usage

    python tools/dayz-map-query/map_query.py --mission <dir> [--world-data <worlds_X_data.pbo>] --at X Z [--at X Z ...] [--out r.json]
    python tools/dayz-map-query/map_query.py --mission <dir> --summary [--out r.json]

* `--mission` reads `areaflags.map` and `cfglimitsdefinition.xml` from that
  directory. `--world-data` works without `--mission`; at least one of the two
  is required.
* `--at X Z` (repeatable) or `--summary`, not both; `--summary` needs
  `--mission`. Coordinates must be finite.
* JSON goes to stdout; `--out` also writes it to a file that must not exist.
* Exit 0: report produced. Exit 1: input/output error (`error: ...` on
  stderr). Exit 2: usage error.
* A `--world-data` ending in `.ebo` is refused (`encrypted PBO (.ebo), not read`).
* A point outside the map is `"inside": false` with `cell`, `usages`,
  `usage_mask`, `tiers`, `value_mask` and `surface` null.

## Report

    {"schema_version": 1, "mission": ..., "world_data": ..., "world_size": [wx, wz],
     "points": [{"x", "z", "inside", "cell": [col, row], "usages", "usage_mask",
                 "tiers", "value_mask",
                 "surface": {"tile": [ccc, rrr], "pixel": [px, py], "mask_rgba",
                             "slot", "pure", "layer", "texture", "reason"}}]}

Without `--world-data` `surface` is null; without `--mission` `cell`, the masks,
the flag names and `world_size` are null and the tile grid decides `inside`.
`reason` is `"slot not used in this tile"` when the mask slot is `N` (or past
the slot list) in the tile; otherwise null. `--summary` returns
`{schema_version, mission, world_size, cells: [cx, cz], cell_m: [mx, mz], usages: {name: cells}, tiers: {...}}`
with every declared name (0 included) plus any `unnamed_bit_<i>` that occurs.

## Formats

* `areaflags.map`: u32 cells_x, cells_z, world_x, world_z, usage_bits; usage[cells];
  u32 value_bits; value[cells]. Read with 32 or 0 usage bits (0: no usage grid, and
  `usages` is null) and 8 or 4 value bits (4: two cells per byte, low half first).
  Size exactly `24 + cells*(usage_bits + value_bits)/8`. Index `row*cells_x + col`,
  `row = floor(z*cells_z/world_z)`, row 0 at z = 0 (south). `--at` seeks; `--summary`
  streams with `array('I')`/`Counter`.
* Flag names: children of `<usageflags>` / `<valueflags>` in
  `cfglimitsdefinition.xml`, document order, bit i = i-th child; a set bit
  without a name is `unnamed_bit_<i>`; more than 32 / 8 children is an error.
* World data PBO entries (case-insensitive): `layers\P_<ccc>-<rrr>_<slots>.rvmat`
  (binary raP) and `layers\M_<ccc>_<rrr>_lca.paa`. `<slots>` is `_`-separated
  `L<nn>` or `N`, position = slot 0..5. Variants of a tile are united; two
  variants that define different surfaces for one slot are an error.
* raP: header `\0raP`, 0, 8, enum offset; class body = base name, entry count
  (7 bits/byte compressed integer), entries (0 class, 1 value with subtype
  0/1/2, 2 array, 3 external class, 4 deleted class). Fail closed: offsets,
  strings, unknown types and nesting deeper than 32 levels raise `RapError`.
* uv transform: `Stage1.texGen` (string or integer) selects class `TexGen<n>`;
  its `uvTransform` holds `aside`, `dir`, `pos`. `u = aside[0]*x + dir[0]*z + pos[0]`,
  `v = aside[1]*x + dir[1]*z + pos[1]`. Tile positions are linear in the tile
  indices; step and overlap come from the `pos` of tiles 000-000, 001-000 and
  000-001. Among the tiles with `0 <= u < 1` and `0 <= v < 1` the nearest
  centre wins (`min max(|u-0.5|, |v-0.5|)`). Only the rvmats a query needs are read.
* Surface texture of slot i is `Stage<4+2i>.texture`. Pixel is
  `(floor(u*width), floor(v*height))` of the first mipmap (PAA row 0 is v = 0).
* PAA: u16 type (only 0xFF05 DXT5), `GGAT` tags, u16 palette count (3 bytes per
  colour), then mipmaps: u16 width (bit 15 = LZO1X), u16 height, u24 size, data.
  Only the 4x4 DXT5 block of the wanted pixel is decoded.
  A block is its 8 alpha bytes and then its 8 colour bytes, always with four
  interpolated colours.
* Mask pixel -> slot: alpha >= 192 is 255, 64..191 is 128, < 64 is 0; alpha 128
  is slot 4 and alpha 0 slot 5 whatever the colour; alpha 255 picks the nearest
  of black/red/green/blue (slots 0..3, Euclidean distance, ties to the lower
  slot). `pure` = alpha within 16 of the slot ideal and, for slots 0..3, every
  channel within 16 too.
* `lzo1x.decompress(data, expected_size)`: complete LZO1X (initial literal run,
  M1/M2/M3/M4, the 3-byte M2 after a literal run, end marker), byte-wise
  overlapping copies, input/output/offset bounds checked, end marker must end
  the input and the output size must match exactly; errors are `LzoError`.

## Tests

    python -m pytest -q tools/dayz-map-query/tests

All fixtures are synthetic (built in `tmp_path`); no game data is read.

## Checked on real files, and not

On 2027-01-01, with the Sakhal and Nasdara files of DayZ 1.30.164484: 150 random
points per map give the same usages, tier, tile, pixel, mask colour and surface as
an independent decoder that uses python-lzo, and the 12,670 cell materials parse.
On Chernarus and Livonia the surface was checked only through 2,500 loot buildings
each: asphalt, concrete and tarmac hold 406 and 377 of them, against 28 at most when
the map is mirrored or transposed. One point takes 0.4 s, 150 points under 4 s.

The surface is the one the ground is painted with. Roads, floors and rocks are
objects, and the running game was not asked. What the layers mean and the evidence:
[`knowledge/dlc-map-open-data.md`](../../knowledge/dlc-map-open-data.md).
