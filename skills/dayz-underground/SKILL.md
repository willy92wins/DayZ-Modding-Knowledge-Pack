---
name: dayz-underground
description: >
  Use when: terrain holes, terrain hole, SurfaceIsHole, CfgWorlds Holes, tiles[],
  holes.cfg, hole in the terrain, agujero o hueco en el terreno, underground area,
  zona subterránea, bunker, búnker, tunnel, túnel, trench, trinchera, cave,
  irrigation tunnel, cfgundergroundtriggers.json, UndergroundTrigger, breadcrumbs,
  EyeAccommodation, EUndergroundPresence, INPUT_UDT_UNDERGROUND_SYNC, underground
  trigger editor, disallowedTypesInUnderground, bunker broadcast,
  cfgbunkerbroadcast.json, Buldozer MarkUnderground or CopyTileCoord. DayZ 1.30
  (stable 1.30.164200). Not construction parts, rebuilding or code locks: dayz-basebuilding.
  Not the bunker-broadcast storage file: dayz-persistence. Not sandstorm or heat:
  dayz-environment-hazards.
---

# DayZ Underground (1.30)

Underground areas in DayZ 1.30 (written on Experimental build 1.30.164014, re-checked on
stable 1.30.164200): the hole in the
terrain (*terrain holes*, new in 1.30), the underground triggers that darken and
change the environment, the player's "underground" state, and what Badlands builds on top
(radio-announced bunkers, irrigation tunnel entrance).

Citations `exp\scripts\scripts\…` were first read in `dta\scripts.pbo` of 1.30.164014 and compared
with 1.29. Since 2026-12-05 the line numbers are those of stable 1.30.164423; the `exp\` paths stay (`_shared/dayz-conventions.md` §Vanilla line numbers: which build). Everything marked `source_verified` was opened in those files. **A config-only
hole on ChernarusPlus has been measured in game (2026-12-31); the rest of the in-game
behaviour has not**: §Verification Status states the level of each claim and §Before
designing with holes, how to raise it.

## The model: three pieces

| Piece | What it is | Where defined | Who uses it |
|---|---|---|---|
| Hole | heightmap cells without terrain | `CfgWorlds >> <world> >> Holes` (map config) | the engine, upon loading the world |
| Geometry | tunnel or bunker placed below the surface | `.wrp` (Terrain Builder), Object Spawner or script | the engine |
| Triggers | boxes that darken, alter sound, and flag "underground" | `cfgundergroundtriggers.json` | the server creates them, the client applies the effects |

The hole only removes terrain: it does not create any space. What happens if something falls through a
hole without geometry underneath is not measured; design as if there were no ground. Without
triggers, it does not darken inside.

## Terrain holes

### Formato

Among readable vanilla maps in 1.30.164014, only Livonia has holes (Chernarus does not;
Sakhal is encrypted): seven cells in two groups, next to the two entrances of the Dambog
bunker. The 1.29 config of the same map does not have them.

```cpp
// [EXACT][CLAIM-UG-HOLES-SCHEMA-130] Addons\worlds_enoch.pbo > config.bin > CfgWorlds > Enoch (1.30.164014, pasado a texto con CfgConvert)
class Holes
{
	class Dambog            // one group = one subclass; the name is arbitrary
	{
		tiles[]=
		{
			{118,195},{118,196},{118,197},
			{94,180},{95,180},{94,181},{95,181}
		};
	};
};
```

- Each entry in `tiles[]` is `{x, z}`: heightmap cell indices, not meters.
- The engine validates the range: code reading `tiles` uses the messages
  `x (%d) out of range <0, %d)` and `y (%d) …` (strings from `DayZDiag_x64.exe` 1.30;
  details in `references/terrain-holes-evidence.md`).
- Each group is a subclass, so a mod can add its own without overriding Bohemia's.
  [EXACT][CLAIM-UG-HOLES-CONFIG-MOD-130] A packed PBO whose `config.cpp` adds a group under
  `CfgWorlds >> ChernarusPlus >> Holes` opens those cells on ChernarusPlus. In game (one
  own mod, DayZDiag, 2026-12-31; the DayZ build is not recorded) `SurfaceIsHole` returned
  true at the centre of two declared cells five cells apart and false at a point between
  them and at the adjacent cell beside the first. An unpacked `-mod` folder does not merge
  `config.cpp` and leaves `SurfaceIsHole` false, with `No entry
  'config.bin/CfgWorlds/<world>.Holes'` in the RPT; the same config in a packed PBO
  returned true (1.30.164014 Exp, measured 2026-09-27: `dayz-test-ingame`,
  `references/dayz-1-30-test-ingame.md`).

### Unit: heightmap cell

In Livonia the grid is 2048 cells of 6.25 m (12,800 m). With that size, both
groups fall over the vanilla underground triggers of Dambog; with 5 m or 10 m neither
falls within range (calculations in the reference):

- `{118, 195–197}` → X 737.5–743.75, Z 1218.75–1237.5: main entrance.
- `{94–95, 180–181}` → 12.5 m square at X 587.5–600, Z 1125–1137.5: second entrance.

It is `cross_checked` for Livonia by that fit: the cell size was not read in the header
of the `.wrp` (OPRW v32). [EXACT][CLAIM-UG-HOLES-GRID-CHERNARUS-130] ChernarusPlus has
7.5 m cells: the official grid-size table
(https://community.bistudio.com/wiki/DayZ:Terrain_holes) gives ChernarusPlus 7.5 m,
Enoch 6.25 m and Sakhal 3.75 m, and in game the two cells opened five cells apart
measured 37.5 m between centres, 7.5 m per cell (one own mod, DayZDiag, 2026-12-31; the
DayZ build is not recorded). A third-party tool README gives 2048 x 2048 tiles for
Chernarus, attributed there to the BI wiki, which gives the grid size alone; 15,360 m
is the product 2048 x 7.5, derived and not measured.
Always calculate `celda = floor(coordenada / tamaño_de_celda)` with the size of your
terrain.

### Script API

```c
// [EXACT][CLAIM-UG-SURFACEISHOLE-130] exp\scripts\scripts\3_Game\Global\Game.c:1203-1204
//! Returns whether tile at provided world coordinates is a hole.
proto native bool		SurfaceIsHole(float x, float z);
```

- It is the only new holes API and is read-only: there is no way to open or close
  holes from script at runtime.
- No vanilla 1.30 script calls it.
- Useful to avoid placing anything where there is no terrain: custom loot, spawn points,
  custom holograms.

### Where data lives

- `enoch.wrp` and `chernarusplus.wrp` go from OPRW v29 to v32 in 1.30 and both grow by 5%;
  Chernarus has no `Holes`. That change is format-related, not hole-related: holes
  reside in the world config (`cross_checked`).
- `exp\scripts\scripts\4_World\Classes\Hologram.c` is identical in 1.29 and 1.30: no
  kit placement check is aware of holes.

### Hole edges, AI and vehicles

- **Edges.** `Holes` holds only `tiles[]`; no config key describes a rim or a wall. One
  own mod (2026-12-31) hides each cut with a ground model slightly larger than the cell,
  painted with a `Multi` RVMAT over the map's own ground textures. What a bare cell shows
  at its border was not measured here.
- **AI needs the navmesh.** The official wiki on generating the navigation mesh says
  that without it AI entities "will stand frozen on their spawn point"
  (https://community.bistudio.com/wiki/DayZ:Generating_navigation_mesh). A world names a
  prebuilt `navmesh.nm` in `CfgWorlds >> <world> >> Navmesh >> navmeshName`
  (`knowledge/dayz-cfgworlds-reference.md`), and 1.30 changed that file format with no
  backwards compatibility (official 1.30 notes: re-generate the navmesh after a terrain
  change). All vanilla callers of the pathgraph update pass an object box:
  `UpdatePathgraphRegionByObject` (`3_game/global/game.c:1293-1303`) takes min/max from
  `ClippingInfo` and calls `CGame.UpdatePathgraphRegion(min, max)` (`game.c:1206`), which
  itself accepts any region; `World.UpdatePathgraphEntityState`,
  `MarkObjectForPathgraphUpdate` and `ProcessMarkedObjectsForPathgraphUpdate`
  (`3_game/global/world.c:132-135`), `Object.SetAffectPathgraph`
  (`3_game/entities/object.c:344`). No vanilla script touches holes. The wiki states that
  AI pathfinding reacts to terrain holes (same URL as above); whether the engine drops
  navmesh polygons over a cell opened by config, or whether an infected finds a path
  under the hole, was not measured.
- **Vehicles.** `TERRAIN` is a layer of `PhxInteractionLayers`
  (`3_game/global/dayzphysics.c:23`), and `VEHICLE_NOTERRAIN` (`:12`) is another; no
  vanilla script uses `VEHICLE_NOTERRAIN`. Which layer a wheel collides with, and what
  happens in the cell of an opened hole, was not measured: the wiki says a hole "can be
  traversed physically". Whether a vehicle falls, stops or catches at the rim, and
  whether it can drive on the collision LODs of a floor under the hole, is unknown.

## Authoring workflow

- Buldozer 1.30 brings four new inputs: `UABuldLinkCamToTerrain`,
  `UABuldCopyTileCoord`, `UABuldMarkUnderground`, and `UABuldRemoveUnderground`
  (`exp\bin\bin\constants.xml:282-285`, cited in `dayz-enforce-script-reference`; the last
  two also appear in `DayZDiag_x64.exe` 1.30).
- Changelog 1.30, Terrain Builder section: the Buldozer camera can be unlinked from
  terrain height to edit below the surface (key 8 by default), and each object
  has an "underground" flag preventing a static object below terrain from being hidden
  by occlusion when it should be visible.
- That flag belongs to Terrain Builder. There is no script equivalent for objects created by
  Object Spawner or `CreateObject`, and whether those objects are occluded under terrain
  is unmeasured.
- A stable DayZ Tools from April 2026 contains no hole strings or flag strings
  (measured 2026-09-24): a later Terrain Builder is required.
- Third-party tool: Flynn's Terrain Tools (FTT, released 2026-09-19).
  - Marks cells and writes `holes.cfg` next to `layers.cfg`, where according to its guide
    Terrain Builder and Buldozer read it.
  - Adds the `#include` to the terrain's `config.cpp`.
  - Buldozer re-reads it on each alt-tab.
  - Matches the `\holes.cfg` string that the engine uses in its world-loading function,
    but the exact path and reload behavior are not verified here.

## Underground triggers

- File: `$mission:cfgundergroundtriggers.json`; if not present,
  `dz/worlds/<mundo>/ce/cfgundergroundtriggers.json`
  (`exp\scripts\scripts\3_Game\UndergroundAreaLoader.c:105-125`).
- Server creates boxes (`UndergroundTriggerCarrier`) on mission startup
  (`5_Mission\mission\missionServer.c:91`) and sends the entire JSON to each client upon
  connecting (`UndergroundAreaLoader.c:174-177`; `missionServer.c:362,383`). A custom mission
  JSON works without the client having the file.
- Trigger type (`4_World\Entities\ScriptedEntities\Triggers\UndergroundTrigger.c:97-116`):
  - with `Breadcrumbs` it is `TRANSITIONING` (maximum 32);
  - without them, `EyeAccommodation == 1.0` yields `OUTER`;
  - any other value yields `INNER`.
- [EXACT][CLAIM-UG-TRIGGER-LIMIT-130] Cap of 4096 triggers per JSON: `m_TriggerIndex` is
  synchronized in `-1..4095` (`UndergroundTrigger.c:10`); in 1.29 it was `-1..255`.
- Triggers bound to an object (`CustomSpawn`): via `ParentNetworkId` for map
  objects, or via `Tag`.
  - Vanilla pattern for a structure placed by Object Spawner: its spawner entry
    contains `"customString": "undergroundTriggerTag=TAG"`.
  - The class, in `OnSpawnByObjectSpawner`, creates triggers whose `Tag` matches
    (`4_World\Entities\Building\Underground\Land_WarheadStorage_Bunker_Facility.c:62-94`;
    `3_Game\ObjectSpawner.c:63,107`).
  - That logic lives in Sakhal classes, not in a common base: a mod class
    must implement it.
- In-game editor, new in 1.30: `LCTRL+/`, only in DayZDiag and in local game.
  - Double-click creates a trigger; edits boxes and breadcrumbs.
  - Exports to `$mission:cfgundergroundtriggers.json` and leaves a backup copy
    `…json.backup-<date>`.
  - Citations: `4_World\Plugins\PluginBase\PluginUndergroundTriggerManager.c:1,360,821,922`;
    `PluginKeyBinding.c:55`. More details in `dayz-mod-workflow`.
- Full JSON schema and trigger recipe with `Tag`: `references/underground-triggers.md`.

## Presencia bajo tierra

- `EUndergroundPresence`: `NONE`, `OUTER`, `TRANSITIONING`, `FULL`
  (`4_World\Classes\UndergroundHandlerClient.c:1-7`). Calculated by the client based on the
  trigger it is in (`:470-475`).
- [EXACT][CLAIM-UG-PRESENCE-SYNC-130] In 1.30 the client sends it to the server.
  - `SetUnderground` sends `INPUT_UDT_UNDERGROUND_SYNC`
    (`4_World\Entities\ManBase\PlayerBase.c:2858-2870`).
  - The server accepts it in `OnInputUserDataProcess` with only a range check
    (`:6536`, `:6562-6568`).
  - In 1.29 the value only existed on the client.
- Consequence: the server now knows presence. Previously, any server-side
  check reading it saw `NONE`.
- One such check is `CanPlaceItem` (`PlayerBase.c:2839-2851`, called from
  `Hologram.c:438`): inside a trigger it blocks types from
  `disallowedTypesInUnderground`.
  - By default: `FenceKit`, `TerritoryFlagKit`, and `WatchtowerKit`
    (`3_Game\CfgGameplayDataJson.c:229-232`).
  - Configured in `cfggameplay.json` > `BaseBuildingData` > `HologramData`.
- The value is decided by the client: the server does not recalculate it.
- **Without a trigger: depth plus a horizontal radius.** A position test needs no
  trigger, no JSON and no client state, so it works on the server and survives a relog:
  inside `ARRIVAL_RADIUS = 400` of a known destination, the player counts as underground
  when `g_Game.SurfaceY(pos[0], pos[2]) - pos[1] >= 2.0`
  (Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:55-71), with both constants
  declared side by side (Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:32-33).
  Trade-off against `EUndergroundPresence`: that one is trigger-based and computed by the
  client, this one is stateless but only knows "below the surface near a place I listed",
  and a respawn somewhere else makes it false again with no event in between.

## Simulated underground: darkness by zone, no geometry (source_verified)

In 1.30 both the darkening and the `EUndergroundPresence` state come from an underground trigger
(see "Presencia bajo tierra" above, `4_world/classes/undergroundhandlerclient.c:464-475`). A map mod fakes
the darkness in open field with its own config and three per-player setters, no
underground trigger anywhere. Every value below is a code read; none was tested in game.

- **Config.** `CfgMoonDarkZones > zone_NN` holds `positionX`, `positionZ`, `radius`,
  `inner`, `exposure`, `level`, `acco`, `fadeIn`, `fadeOut`. Real values: `exposure = -3.3`,
  `level = 0`, `acco = 0.7`, `fadeIn = 6`, `fadeOut = 3`, radii 312/425/330 with `inner`
  203/345/250 (Moon: moonlight/config.cpp:118-155).
- **Read at runtime.** `ConfigGetChildrenCount("CfgMoonDarkZones")`, then
  `ConfigGetChildName` and `ConfigGetFloat("CfgMoonDarkZones <child> <key>")` per child;
  `radius <= 0` is skipped as a disabled zone and the load ends with
  "N active zone(s) of M defined" (Moon: moonlight/scripts/4_World/MoonDarkness.c:81-130).
- **Fraction per player.** A ring, not a bool: 1 inside `inner`, 0 outside `radius`,
  smoothstepped between (`t*t*(3-2*t)`) (Moon: moonlight/scripts/4_World/MoonDarkness.c:13-36);
  sampled every 0.2 s (`SAMPLE_PERIOD`) and approached by a ramp whose duration is
  `fadeIn` or `fadeOut`, floored at 0.05 s
  (Moon: moonlight/scripts/4_World/MoonDarkness.c:196-211).
- **Apply, only on a change above `EPSILON = 0.002`.** Three setters, one per channel:
  `GetWorld().SetUserLightingLerp(level)`, `g_Game.SetEVValue(exposure)`, and
  `SetEyeAccommodation(1 - frac*(1-acco))` on the `PPERUndergroundAcco` requester taken
  from `PPERequesterBank.REQ_UNDERGROUND`, which is started once and reused
  (Moon: moonlight/scripts/4_World/MoonDarkness.c:213-244).
- **Before any of it,** load vanilla's interior lighting table so the engine has one:
  `GetWorld().LoadUserLightingCfg("dz\data\lighting\lighting_underground.txt", "Underground")`
  (Moon: moonlight/scripts/4_World/MoonDarkness.c:95).

### Turning the vanilla underground detection off

```c
modded class PlayerBase
{
    override UndergroundHandlerClient GetUndergroundHandler() { return null; }
}
```

(Moon: moonlight/scripts/4_World/MoonDarkness.c:255-259)

- With the handler null the trigger path never runs: `UndergroundTrigger` asks the player for the
  handler and skips when it is null (`4_World\Entities\ScriptedEntities\Triggers\UndergroundTrigger.c:169-173`),
  so `EUndergroundPresence` stays `NONE` and the trigger-driven interior treatment never starts. That is
  how a zone can fake depth with lighting alone.
- It does **not** remove the sandstorm's depth fade. `ApplyUndergroundModifier` calls
  `ApplySurfaceDistanceModifier` on every player regardless of presence, and that one compares the
  player's position with `g_Game.SurfaceY(...)` and scales the intensity by the depth below it
  (`4_World\Systems\SandStorm\ScriptedSandstormController.c:180-211`). A null handler costs the
  presence/shelter half, not the depth half.
- Any code that calls `GetUndergroundHandler()` gets null (guard with `if (!handler) return;`); code that
  reads `GetUndergroundPresence()` gets `NONE`, not null.
- It is a client-wide switch over every `PlayerBase`, not a per-zone one: real caves stop
  being detected too.
- The reusable API underneath (runtime LightingNew reload included): `knowledge/dayz-world-lighting.md`.

## Badlands in 1.30 scripts

- **Radio-announced bunkers.**
  - Classes `Land_Bunker_Basement_*` and `Land_Bunker_Shelter_*`
    (`4_World\Entities\Building\Bunker.c:331-336`), with code lock.
  - The radio broadcasts coordinates and code in Morse.
  - Configured in `cfgbunkerbroadcast.json`, in `$mission:` or in
    `dz/worlds/<mundo>/ce/` (`3_Game\CfgBunkerBroadcastHandler.c:5,23-27`), plus
    `bunkerBroadcastEnabled` in `cfggameplay.json` (`CfgGameplayDataJson.c:193`).
  - State file is covered by `dayz-persistence`.
- **Irrigation tunnel.** `Land_IrrigationTunnel_Entrance_01` is in
  `4_World\Entities\Building\Rebuildable\` (`IrrigationTunnel_Entrance.c:1-11`): the
  entrance is rebuildable, and its debug spawn populates it with sticks and rope.
  Rebuilding is covered by `dayz-basebuilding`.
- Nasdara configs and models are not included in 1.30 Exp: only its scripts (measured
  2026-09-24 on unencrypted PBOs). Stable 1.30.164200 installs them: `nasdara\addons\` holds
  24 PBOs (structures, CE, navmesh, world data) and the world in the encrypted
  `worlds_nasdara.ebo`; what they hold underground was not read for this skill.
- Bohemia (Dev Blog Recap 2, Steam, 2026-09-22): Badlands underground facilities
  use the terrain holes system, which will be available for other maps and
  for the modding community.

## Verification status

| Claim | Level |
|---|---|
| Format `Holes`/`tiles[]`, `SurfaceIsHole`, presence synchronization, trigger cap, JSON schema | `source_verified` |
| One entry in `tiles[]` is a heightmap cell; 6.25 m in Livonia | `cross_checked` (fit with triggers) |
| ChernarusPlus grid: cells of 7.5 m, centres at .5 of the cell | `runtime_verified` (own mod in game, DayZDiag, 2026-12-22 and 2026-12-31, DayZ build not recorded: two cells five apart, 37.5 m between centres, inside the cell at ±3.70 m and outside at ±3.80 m; agrees with the official grid table) |
| ChernarusPlus tile count 2048 x 2048 (15,360 m) | `unverified` (derived: a third-party tile-tool README gives 2048 x 2048 and attributes it to the BI wiki, which gives the grid size alone; not measured here) |
| Holes reside in config, not in `.wrp` | `cross_checked` (`.wrp` grows identically with and without holes) |
| A config-only mod opens holes in a vanilla map (packed PBO) | `runtime_verified` (ChernarusPlus server check, DayZDiag, 2026-12-31, DayZ build not recorded; 1.30.164014 Exp packed vs unpacked, 2026-09-27) |
| The client view of those cells: rendering, collision | `unverified` (community reports them rendered; not measured here) |
| Falling through an uncovered hole | `unverified` (community report: falls to sea level) |
| AI pathfinding and navmesh over or under a config-opened cell | `unverified` |
| Vehicles over a hole or on geometry under it | `unverified` |
| `holes.cfg` next to `layers.cfg` and reload on alt-tab | `unverified` (third parties: FTT; the wiki describes the same file) |
| Effect of `ECE_OBJECT_SPAWNER` | `unverified` |
| Zone darkness (`CfgMoonDarkZones`, `LoadUserLightingCfg`, `SetUserLightingLerp`, `SetEVValue`, `SetEyeAccommodation`) and `GetUndergroundHandler()` to null | `source_verified` (third-party code read; not run) |
| Position-based underground (`SurfaceY` depth inside a radius, no trigger) | `source_verified` (third-party code read; not run) |

## Before designing with holes

Each test advances one row of §Verification status. Together they fit in a single session of
DayZDiag 1.30 (`dayz-test-ingame`, `dayz-mcp-verify`):

1. **Livonia vanilla.** `g_Game.SurfaceIsHole(740, 1225)` must return `true` (cell
   `{118,196}`) and `g_Game.SurfaceIsHole(1000, 1000)` `false`. One screenshot from outside and
   another from inside the hole.
2. **Config-only mod (measured).** A packed PBO adding a group under
   `CfgWorlds >> ChernarusPlus >> Holes` returned `SurfaceIsHole` true on its cells (one own
   mod, 2026-12-31). Still open: the client view, a vertical `RayCastBullet` on the `TERRAIN`
   layer inside the cell, and what `SurfaceY` returns there.
3. **Mod geometry.** Place an object with Object Spawner under that hole and
   verify that it is visible from inside and outside, and that it collides.
4. **Falling.** Drop an object and enter with a character into a hole without geometry.
5. **AI.** Spawn an infected a few metres from an opened cell on intact ground and log its
   position and `SurfaceY` once a second for a minute. Record which of four outcomes
   occurs: it walks across the cell at ground height; it walks across and drops; it stops
   at the rim; or it walks round. Crossing at ground height means the navmesh still has
   polygons over the cell; stopping or going round is consistent with a navmesh trimmed
   at the cell but also with having no route, so check with `FindPath` or
   `SampleNavmeshPosition` before concluding. A second infected on a floor under the
   hole: one that stands still has no navmesh there.
6. **Vehicle.** Spawn a vanilla car on intact ground with a clear run into an opened cell
   and drive it in: whether the front wheels lose support at the cell border, whether it
   stops at the rim, and whether it drives on the floor object under the hole.
7. **Rim.** Screenshot a bare opened cell from 5 m outside at ground level; repeat with a
   ground model that overlaps the cell.

## Delegaciones

| Topic | Skill |
|---|---|
| Base building parts, reconstruction, locks | `dayz-basebuilding` |
| Bunker broadcast state file | `dayz-persistence` |
| Trigger editor within general mod workflow | `dayz-mod-workflow` |
| Buldozer inputs and Enforce 1.30 API | `dayz-enforce-script-reference` |
| Launch game and verify with screenshots | `dayz-test-ingame` + `dayz-mcp-verify` |
| Sandstorm and heat of Nasdara | `dayz-environment-hazards` |

## Referencias

- `references/terrain-holes-evidence.md`: new engine strings and their references in
  code, Livonia config diff, cell size calculations, the ChernarusPlus measurement,
  `.wrp` v29→v32, and official and third-party sources.
- `references/underground-triggers.md`: full schema of `cfgundergroundtriggers.json`,
  trigger recipe with `Tag` and underground presence.

## WHAT THIS SKILL COULD NOT VERIFY

- Any in-game behavior except the ChernarusPlus `SurfaceIsHole` results of 2026-12-31:
  rendering, collision, occlusion, falling, AI, and navmesh.
- Cell size of maps other than Livonia and ChernarusPlus, and Livonia's read from the
  header of `.wrp`.
- Sakhal: its world is stored in an encrypted `.ebo` and could not be read.
- Exactly where the engine looks for `holes.cfg`.
- What the engine does with `ECE_OBJECT_SPAWNER`.

## On Linux

Everything above is the Windows workflow and stays valid there. On Linux, the Proton setup, the measured tool matrix and the pitfalls are in [`_shared/linux-proton.md`](../_shared/linux-proton.md); this section only says what changes for this skill.

- Terrain Builder was **not** started under Proton; treat any `.wrp` step as Windows-only until it is measured. String searches in `DayZDiag_x64.exe` work natively with `strings` and `strings -el` (UTF-16).
- In-game checks: native server and Proton client (`dayz-test-ingame`, Linux notes).

## Building, testing and publishing the mod

When this work has to end in a mod that builds, loads and ships (`config.cpp`/`CfgMods`, `requiredAddons`, the PBO and its signature, a boot on a local server, the Workshop), follow the loop and the rules every mod task needs in [`dayz-mod-dev`](../dayz-mod-dev/SKILL.md), the Pack's entry point for mod development.
