# A terrain's `data/` folder — satellite, `_nohq`, `_emat`, `layers/`

What a world's `data` PBO is expected to contain and how the files are named, which is also how
you can tell which terrain a map was cloned from: the file names are inherited along with the
files. Measured on a 1.30 map mod offline (2026-12-08).

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## What is in it

`data` is assets only: a `CfgPatches` (`Moon_data`, `units[] = {}`, `requiredAddons[] = {"DZ_Data"}`)
and no `CfgWorlds` (Moon: data/config.cpp:10-17). The payload:

- Six root `.paa`: `utes_global_nohq` (the terrain normal map), `utes_middlesat_mco`
  (mid-detail / distant satellite), `utes_outsidesat_co` (outside satellite), plus
  `utes_tiled_mask_lca`, `utes_tiled_normal_nohq` and `utes_tiled_sat_lco` for the tiled
  satellite pass. The world class points at the first three as `terrainNormalTexture`,
  `midDetailTexture` and `OutsideTerrain.satellite` (Moon: world/config.cpp:192-197).
- One `utes_deepmap_co.edds` — 1024², 11 mips — the height/deep map used for water and shadows.
- Three `.emat`: `utes_sea`, `utes_sea_nice`, `utes_sea_storm` — one per sea state by the names,
  but nothing else in the mod points at them and the world class still uses the vanilla ocean
  material for all three slots (Moon: world/config.cpp:207-209).
- `layers/` with 484 `M_*_lco.paa`, 484 `S_*_lco.paa` and 734 `P_*.rvmat` (56 MB): `M_` and
  `S_` are the two satellite masks of each tile, `P_` the per-tile terrain materials — more of
  them than tiles, because a tile can carry more than one. The
  22×22 grid (20 tiles of 512 m plus one border tile per side) is the 10,240 m map.

## What the names tell you

Every file is prefixed with `utes_`, the terrain the map was built from — the six root textures
and the deep map were never renamed, only replaced. Expect the same in any derivative map: if
you see a base terrain's prefix in a published map's `data/`, the author started from that
terrain's folder, and its material and layer counts are the ones you inherit.

Two rules when replacing files in place: keep the names the world class already points at (a
rename means editing `midDetailTexture`, `terrainNormalTexture` and `OutsideTerrain.satellite`
too), and keep the `_nohq` / `_co` / `_lco` / `_mco` suffixes, since they are what tells the
engine which colour space and detail level each texture is.
