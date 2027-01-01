# What the Sakhal and Nasdara map files tell a modder

The terrain of each paid map is in an encrypted `.ebo`. Almost everything else about the map is in normal `.pbo` files or in
the mission folder. This note says what is where, and how to read two parts this pack did not cover: `areaflags.map` and the
ground surface under a point. Read from an installed DayZ 1.30.164484 on 2027-01-01, offline; nothing here was tested in game.

Ask the files directly with [`tools/dayz-map-query`](../tools/dayz-map-query/README.md): usages, tier and surface at a position.

## The `.ebo` boundary

`sakhal\Addons\worlds_sakhal.ebo` and `nasdara\addons\worlds_nasdara.ebo` are the only two `.ebo` files of the game's own folders. Their
header is that of a normal PBO and is readable (`product`, `prefix` = `DZ\worlds\<map>\world`, `version`); what follows is not.
No `.pbo` of either map lists a `.wrp`, so the height map and the placed objects that carry no loot are not in any file that can be read.

The `.ebo` protects paid content. Do not try to decrypt it. Heights, surfaces and objects can be asked of the running game
instead (`SurfaceY`, `SurfaceGetType`, the in-game bridge); that route was not exercised for this note.

## What is in the open

(claim: CLAIM-DLC-MAPS-OPEN-PBO-INVENTORY) All 34,122 entries of the 33 `.pbo` files of the two maps are stored uncompressed.

| PBO | Prefix | Holds |
|---|---|---|
| `worlds_<map>_ce` | `DZ\worlds\<map>\ce` | The economy: `db\`, `env\`, `mapgroup*.xml`, `cfg*.xml`, `cfg*.json`, `areaflags.map` |
| `worlds_<map>_data` | `DZ\worlds\<map>\data` | `layers\`: ground masks (`m_*_lca`), satellite (`s_*_lco`) and cell materials (`p_*.rvmat`); `lighting\lighting_<map>.txt`; sky |
| `worlds_<map>_nav` | `DZ\worlds\<map>\navmesh` | `navmesh.nm`: [format](dayz-navmesh-format.md) |
| `surfaces_<map>` | see below | `CfgSurfaces`: 14 classes in Sakhal, 25 in Nasdara |
| `structures_*`, `plants_*`, `rocks_*`, `water_sakhal` | see below | Models, textures and materials of the map |
| `characters_`, `gear_`, `weapons_`, `animals_`, `ai_`, `sounds_nasdara` | see below | Nasdara only: items, infected, animals, AI and sounds |

- **Nasdara has two names.** The file and the `CfgPatches` class say Nasdara; the path says Takistan. `structures_walls_nasdara.pbo`
  has the prefix `DZ\structures_takistan\Walls` and the class `DZ_Structures_Nasdara_Walls`. A model path is
  `DZ\structures_takistan\...`, and `requiredAddons[]` takes the `Nasdara` name. Only the three `worlds_nasdara_*` keep `nasdara` in the path.
  Sakhal is regular: `DZ\structures_sakhal`, `DZ_Structures_Sakhal`.
- **The economy in the PBO is the one of the stock mission.** Every economy file of `worlds_sakhal_ce` and `worlds_nasdara_ce`
  is also in `mpmissions\dayzOffline.sakhal` and `dayzOffline.nasdara` with the same content (line endings aside). The missions have more
  files. Read the mission: it needs no unpacking, and it is the folder a server loads.
- **DLC ids** in `CfgMods`: `sakhal` 2968040, `nasdara` 3816030.
- **Underground triggers**: `cfgundergroundtriggers.json` has 1,076 in Nasdara, 202 of them with breadcrumbs, and 30 in Sakhal, 8 with
  breadcrumbs. The fields are in the `dayz-underground` skill.

What a server or client without the DLC does with a mod that depends on these addons was not tested.

## `areaflags.map`: which loot an area gets

(claim: CLAIM-AREAFLAGS-LAYOUT-164484) Little-endian, two grids one after the other:

| Offset | Type | Value |
|---|---|---|
| 0 | 4 × `u32` | cells along x, cells along z, world size x, world size z (m) |
| 16 | `u32` | U, the bits of a usage cell |
| 20 | U bits per cell | usage bits |
| 20 + cells × U / 8 | `u32` | V, the bits of a value cell |
| 24 + cells × U / 8 | V bits per cell | value (tier) bits |

| Map | Cells | Cell | U | V | Bytes |
|---|---|---|---|---|---|
| Chernarus, Sakhal (15,360 m) | 4096 × 4096 | 3.75 m | 32 | 8 | 83,886,104 |
| Nasdara (16,384 m) | 4096 × 4096 | 4 m | 32 | 8 | 83,886,104 |
| Livonia (12,800 m) | 4096 × 4096 | 3.125 m | 32 | **4** | 75,497,496 |
| One Namalsk mission (third party, 12,800 m) | 2048 × 2048 | 6.25 m | **0** | **4** | 2,097,176 |

So read U and V; do not assume 32 and 8. With V = 4 two cells share a byte and **the first cell is the low half**: read that way, Livonia has 2,843 single cells that
differ from both neighbours in their row, and 12,354 the other way round (Namalsk 1,384 and 5,905). U = 0 means the map has no usage grid.

The index is `row * cells_x + column`, with `column = x / cell` and `row = z / cell`: **row 0 is the south edge**.
Of the buildings whose `mapgroupproto.xml` entry says `Military`, 337 of 588 in Sakhal, 533 of 822 in Nasdara and 283 of 389 in Livonia stand on a cell
with the Military bit; with the rows upside down, 35, 29 and 9.

(claim: CLAIM-AREAFLAGS-BIT-ORDER-164484) **A bit is a position in a list, not a fixed meaning.** Bit i is the i-th name of `<usageflags>` (or of
`<valueflags>`) in the `cfglimitsdefinition.xml` of the same mission. The lists differ between maps, and so do the bits:

| Bit | Chernarus | Sakhal, Livonia | Nasdara |
|---|---|---|---|
| 0 to 12 | Military, Police, Medic, Firefighter, Industrial, Farm, Coast, Town, Village, Hunting, Office, School, Prison | the same | the same |
| 13 | Lunapark | SeasonalEvent | Lunapark |
| 14 | SeasonalEvent | ContaminatedArea | SeasonalEvent |
| 15 | ContaminatedArea | Special | ContaminatedArea |
| 16 | Historical | Lunapark | Historical |
| 17 | | Underground | MilitaryEast |
| 18 | | | MilitaryWest |

The tiers are `Tier1` to `Tier4` and `Unique`, bits 0 to 4, except in Livonia: `Tier1` to `Tier3` and `Unique`, so its bit 3 is `Unique` and not `Tier4`.

What stands inside the painted cells agrees: on Chernarus bit 13 holds 7 of the 7 shooting galleries and bit 16 all 7 castle gates; on Nasdara
bit 1 holds 7 of the 17 small police stations, bit 2 18 of the 27 clinics, bit 5 all 519 `Land_Shed_W1`, and bit 17 all 8 rocket-base barracks. Every
fresh-spawn position of Sakhal (39) and Nasdara (20) is on a Tier1 cell. Bits that few or no buildings touch, such as Village, have no such check, and
Sakhal's Lunapark and Underground bits are not painted at all.

A name in the list is not a painted zone: Chernarus has no cell with Town, Office, School, Prison or SeasonalEvent. `map_query.py --summary` counts them.

Two consequences, deduced from the files and not tried in game:

- [DESIGN] Add a new usage at the **end** of `<usageflags>`. Inserting, removing or reordering names shifts the meaning of every later bit of the map,
  while `types.xml`, which uses names, still looks right. A new tier does not fit in Livonia's map: its four bits are taken.
- [DESIGN] Do not copy the `areaflags.map` or the `cfglimitsdefinition.xml` of one map to another on its own. They go together.

To refute it: swap two names in a test mission and see whether the loot of the two zones swaps.

How the game combines the usage of the cell with the one a building declares in `mapgroupproto.xml` was not measured.

## The ground surface under a point, without the `.wrp`

(claim: CLAIM-TERRAIN-SURFACE-WITHOUT-WRP-164484) The cell materials and the masks are enough to name the surface at any position:

1. Every `p_<col>-<row>_<slots>.rvmat` names its surfaces in order, `L<nn>` or `N` for a slot that variant leaves empty. The `.wrp` picks
   the variant of each cell, but in the 12,670 materials of the two maps **a slot never means two surfaces within a tile**, so the variants can be merged.
2. `TexGen3` and `TexGen4` are in world metres: `u = x / 512 + pos[0]`, `v = pos[1] - z / 512`. Tiles are 512 m and 512 pixels wide, one pixel per metre, and overlap:

   | Map | Tiles | Step | `pos` of tile 000-000 |
   |---|---|---|---|
   | Sakhal | 32 × 32 | 480 m | 0.03125, 30.03125 |
   | Nasdara | 43 × 43 | 384 m | 0.125, 32.125 |
   | Chernarus, Livonia | 32 × 32 | 480 m | read it from the file |

   Columns grow with x. **Row 000 is the north edge**, the opposite of `areaflags.map`.
3. The colour of the mask pixel gives the slot: the rule is in the vanilla ground census of
   [`map-conventions.md`](../skills/dayz-texture-pipeline/references/map-conventions.md).

Checked on the 22,269 placed loot buildings of both maps: all of them resolve to a surface, and the paved ones (asphalt, concrete) hold 1,061 buildings in Sakhal
and 834 in Nasdara. Mirrored or transposed, no orientation gives more than 114 and 106. The same method works on the free maps: of 2,500 buildings each, 406 in
Chernarus and 377 in Livonia stand on paved ground, 28 and 18 at most in the wrong orientations.

This is the surface the ground is painted with. Roads, floors and rocks are objects on top of it, and the running game was not asked whether it
returns the same name.
