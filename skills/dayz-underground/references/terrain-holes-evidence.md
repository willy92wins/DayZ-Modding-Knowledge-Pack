# Terrain holes: evidencia (DayZ 1.30)

Everything on this page was measured 2026-09-24 comparing installation 1.30.164.014 Exp
with 1.29 stable, except the ChernarusPlus section at the end (in game, 2026-12-31).
Nothing else here has been tested in game.

## How to reproduce it

1. Extract `dta\scripts.pbo`, `Addons\worlds_enoch.pbo`, and `Addons\worlds_chernarusplus.pbo`
   from both versions (any PBO extractor; entries are uncompressed).
2. Convert each `config.bin` to text with `CfgConvert.exe -txt` (DayZ Tools) and compare them.
3. Search for strings in `DayZDiag_x64.exe` in both versions (ASCII and UTF-16) and diff them.
4. To see which code uses each string, search for `lea`/`mov r64, [rip+disp32]` instructions
   in `.text` that point to its RVA and list other strings referenced in a window
   of ±0x600 bytes. The RVAs are specific to this build and change with each one.

## New engine strings

In `DayZDiag_x64.exe` 1.30.164.014 four related strings appear that are not in the
1.29 executable (remaining occurrences of "hole" are from Recast, the navmesh generator,
and already existed):

| String | Where used (reference RVA) | Nearby strings in that function |
|---|---|---|
| `\holes.cfg` | 0x792cb4 | `CfgWorlds` (+1429), `DefaultWorld` (+1474): world loading |
| `tiles` | 0x6655e3 | `Holes` (+1308) |
| `Holes` | 0x665aff | `tiles` (−1308), `y (%d) out of range <0, %d)` (+1349), `x (%d) out of range <0, %d)` (+1374) |
| `Holes` | 0x71b1f2 | `minTreesInForestSquare` (−1358), `minRocksInRockSquare` (−1203): `CfgWorlds` parameters |
| `SurfaceIsHole` | 0xc20528 | native table of `CGame` (`SurfaceY`, `SurfaceRoadY`, `GetSurfaceInfoOn`…) |

In `.rdata`, `\holes.cfg` sits right before loading screen messages ("Preparing
surface materials", "Extruding hills and valleys"…) and right after Buldozer actions
`UABuldMarkUnderground` and `UABuldRemoveUnderground`.

Interpretation, marked as inference: code iterates through `Holes`, reads `tiles`, and validates each
`x`/`z` against the grid size; `Holes` is also read as a world parameter in
`CfgWorlds`; and a path exists that loads a `holes.cfg` file when loading the world. It has not
been disassembled to see how that path is constructed.

## Config de Livonia: 1.29 frente a 1.30

`Addons\worlds_enoch.pbo > config.bin`, pasado a texto. Diferencias entre versiones:

- New `class Holes` inside `CfgWorlds > Enoch`, between `OutsideTerrain` and `Grid`, with
  a single `Dambog` group of seven cells (the block is in `SKILL.md`).
- New `hasOcean=0` in the same world class.

`Addons\worlds_chernarusplus.pbo > config.bin` 1.30 contains neither `Holes` nor `tiles`.
The Sakhal world is in `sakhal\Addons\worlds_sakhal.ebo`, encrypted, and could not be read.
`worlds_enoch_ce.pbo > cfgundergroundtriggers.json` is byte-for-byte identical in 1.29 and 1.30:
holes did not arrive with new triggers.

## Cell size in Livonia: 6.25 m

Livonia measures 12,800 m. With 2048 cells, each measures 6.25 m. Position of `Dambog`
cells according to assumed size, versus vanilla Dambog underground triggers
(`cfgundergroundtriggers.json` in `worlds_enoch_ce.pbo`, 8 triggers at X 584.6–749.7 and
Z 1131.0–1229.1):

| Cell group | With 5 m | With 6.25 m | With 10 m |
|---|---|---|---|
| `{118, 195–197}` | X 590–595, Z 975–990 | X 737.5–743.75, Z 1218.75–1237.5 | X 1180–1190, Z 1950–1980 |
| `{94–95, 180–181}` | X 470–480, Z 900–910 | X 587.5–600, Z 1125–1137.5 | X 940–960, Z 1800–1820 |

Triggers matched by the 6.25 m column:

- Main entrance: triggers at (749.7; 533.5; 1228.5) and (735.0; 533.7; 1229.1), measuring
  15 × 5.6 × 10.8 m.
- Second entrance: trigger at (593.7; 588.75; 1131.8), measuring 11 × 22.3 × 11.6 m.

With 5 m and with 10 m neither group falls within the range of the triggers. The fit of two
independent groups is what supports the `cross_checked` level. The header of `.wrp`
(OPRW v32) was not parsed, and cell size of other maps is not measured.

## The `.wrp` changes identically with and without holes

| Map | 1.29 | 1.30 | Difference | Has `Holes`? |
|---|---|---|---|---|
| ChernarusPlus | OPRW v29, 223,653,986 B | OPRW v32, 235,121,528 B | +5.1% | no |
| Enoch (Livonia) | OPRW v29, 226,053,187 B | OPRW v32, 237,263,513 B | +5.0% | yes |

Both advance to v32 and grow by the same amount even though only one has holes: the `.wrp` change
is format-related. This supports holes living in the config; it does not rule out `.wrp`
also storing something related (for example, the "underground" flag per object).

## Fuentes externas

- **Official changelog 1.30.164014.** The forum post is at
  `forums.dayz.com/topic/266385`, behind Cloudflare; copy from mydayz.eu was read.
  - MODDING section adds "Terrain holes", without further detail.
  - TERRAIN BUILDER section adds Buldozer camera untethered from terrain to
    edit below surface (key 8), an input to tether and untether it, having that
    toggle affect objects as well, and "underground" flag per object against
    occlusion.
- **Dev Blog Recap 2 (Steam announcement, 2026-09-22).** Among what arrives with Badlands:
  underground facilities and infrastructure with new terrain holes system,
  also available for other maps and modding community, and radio signals
  in Morse leading to underground shelters.
- **Flynn's Terrain Tools (third-party, `github.com/Naviata/FTT-Releases`, 2026-09-19/20).**
  Only publishes binaries, without source code. According to its guide `guide/holes.md`:
  - its "Hole Generator" marks heightfield grid cells;
  - writes `holes.cfg` next to `layers.cfg`, with one class per group;
  - adds `#include` to terrain `config.cpp`;
  - Buldozer rereads file on each alt-tab;
  - its general guide warns that a newer Terrain Builder requires an "underground"
    flag column in object imports.

  None of this was verified here. Its binary was not run.

## ChernarusPlus: grid 7.5 m and a config-only hole (in game, 2026-12-31)

One own mod, ChernarusPlus, packed PBO adding a `Holes` group under
`CfgWorlds >> ChernarusPlus`. The server-side check at mission start (DayZDiag; the
DayZ build was not recorded) returned `SurfaceIsHole` true at the centre of the two
declared cells, 5 cells apart, and false at a point between them and at a control cell
beside the first. A ring test around each cell returned true at ±3.70 m and false at
±3.80 m in X and Z. The two centres are 37.5 m apart: 37.5 / 5 = 7.5 m per cell; each
declared index lies at .5 of 7.5 m (`floor(coordinate / 7.5)`), the grid size the
official table gives for ChernarusPlus
(https://community.bistudio.com/wiki/DayZ:Terrain_holes: ChernarusPlus 7.5 m, Enoch
6.25 m, Sakhal 3.75 m). The same PBO carries logs with the same result dated 2026-12-22.
A tile count of 2048 x 2048 for Chernarus comes only from a third-party tool README
(attributed there to the BI wiki, which gives the grid size alone); 15,360 m = 2048 x
7.5 is derived, not measured.

Packed PBO: on 1.30.164014 Exp an unpacked `-mod` folder left `SurfaceIsHole` false and
logged `No entry 'config.bin/CfgWorlds/<world>.Holes'`; the same config in a packed PBO
returned true (`skills/dayz-test-ingame/references/dayz-1-30-test-ingame.md`).

Community: DZEXP-185 (Feedback Tracker, 2026-09-24, 1.30.164014 Exp, Chernarus,
config-only, 20 groups and 28 cells; the report says the client renders them and that a
hole is one 7.5 m cell); https://github.com/joearcher/dayz-terrain-hole-tiles (a mod
group added to a vanilla world, tested on a 1.30 Nasdara server).

## Edges, AI and vehicles: what one own mod does, what is unmeasured

- Edge: each of the two openings is covered by a ground model slightly larger than the
  7.5 m cell, with a `Multi` RVMAT over the map's own ground textures. A bare cell's
  border was not photographed here.
- AI: a world's navmesh is a prebuilt `.nm` named in `CfgWorlds >> <world> >> Navmesh`
  (`knowledge/dayz-cfgworlds-reference.md`); the 1.30 notes change its version with no
  backwards compatibility. All vanilla callers of the pathgraph update pass an object
  box (`3_game/global/game.c:1293-1303`, which calls `UpdatePathgraphRegion`, and
  `:1206` takes any region); `3_game/global/world.c:132-135`;
  `3_game/entities/object.c:344`. Not measured: navmesh over an opened cell, AI under it.
- Vehicles: `TERRAIN` is one layer of `PhxInteractionLayers`
  (`3_game/global/dayzphysics.c:23`) and `VEHICLE_NOTERRAIN` (`:12`) another, unused by
  vanilla scripts. Which layer a wheel collides with and what happens in the cell were
  not measured; the wiki says a hole can be traversed physically. Not measured: a
  vehicle at a rim or on a floor under it.
