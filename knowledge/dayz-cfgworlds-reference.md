# `CfgWorlds` reference — what a terrain class declares

The map side of a custom terrain lives in one `CfgWorlds` class in the world PBO: the navmesh
the AI walks, the literal that tells the engine where the map is centred, the eight sky stages
the engine blends through, and the objects that stand in for stars, moon and clouds. This note
is the config-side contract of those four blocks, read from a 1.30 map mod offline
(2026-12-08); engine behaviour is stated only where the config or the mod's own scripts show
it, and nothing here is a measured in-game result. Mission-side pieces that travel with the
same terrain (`ceFiles`, the intro cutscene) are in `knowledge/mission-lifecycle.md`.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## Navmesh: `GenParams`, `Agent`, and the `Links` that let infected vault

A terrain declares its mesh inside `CfgWorlds > <world> > class Navmesh`: `navmeshName` (path to
the `.nm`), `filterIsolatedIslandsOnLoad`, `visualiseOffset`, and a `class GenParams` with
`tileWidth`, `cellSize1/2/3`, `filterIsolatedIslands` and `seedPosition[]`, containing a
`class Agent` — `diameter`, `standHeight`, `crouchHeight`, `proneHeight`, `maxStepHeight`,
`maxSlope`. The mod's agent is 0.6 / 1.5 / 1 / 0.5 / 0.45 / 60: the values the `.nm` was built
with, so change them only together with the mesh (Moon: world/config.cpp:48-68).

`class Links`, also inside `GenParams`, is the part that is easy to leave out: it names the link
types the AI is allowed to use, so a mesh built without it gives the AI no declared way to vault
a fence or climb a rock. `ZedJump*` entries
carry `jumpLength`, `jumpHeight`, `minCenterHeight`, `jumpDropdownMin`/`jumpDropdownMax`,
`areaType = "jump0"` and `flags[] = {"jumpOver"}` or `{"climb"}`; the `Fence*` entries repeat
`typeId` 100/101/110/111 with `areaType` jump2/jump3/jump4 (Moon: world/config.cpp:70-177).
Copy the vanilla blocks and change only the numbers — the shape of the link list is engine
input, not authoring taste.

## `centerPosition[]` is a literal — copied from another map, it decentres the map view

`centerPosition[]` in the world class is not derived from the `.wrp`. The mod's map is 10,240 m
across, its navmesh covers 204 tiles of 50 m, and it has a settlement at
`position[] = {1726,8972}` — yet `centerPosition[] = {2560,2560,300}`, the centre of the
5,120 m Utes it was built from, and the author left the correct call commented out right above
it (`GetCEApi().ExportProxyData("5120 0 5120", 10240)`) (Moon: world/config.cpp:180,215,
ce/init.c:10-13). Whatever reads the key then works a quarter of the map away, silently — the map
UI is one: `5_mission/gui/mapmenu.c:92` reads `CfgWorlds <world> centerPosition` as the position
to open on. The CE export is a separate path — `ExportProxyData(vector vCenter, float fRadius)`
takes centre and radius as arguments (`3_game/ce/centraleconomy.c:244-251`), and the commented-out
line above passes `"5120 0 5120"` and `10240` explicitly, so it inherits nothing from this value.
When cloning a terrain: `centerPosition = {side/2, side/2, z}`, and grep the old side length out of
the whole config.

## `Weather.Overcast`: eight stages, procedural sky, `through`

The look of the sky is `CfgWorlds > <world> > class Weather > class Overcast` (inherited from
`CAWorld`), with eight stages `Weather1..Weather8` the engine blends through as overcast rises.
Each stage carries `overcast` + `lightingOvercast` (0/0, 0.3/0.15, 0.42/0.35, 0.54/0.58,
0.67/0.67, 0.78/0.78, 0.86/0.86, 1.01/1.01 in this map), `sky` / `skyR`, `farCloud` / `cloud` /
`horizon` with `cloudClip` and `horizonClip`, and `through` — the permeability of the dome,
1 at stage 1, 0.65, 0.45, 0.3, then 0 from stage 5 on (Moon: world/config.cpp:462-631).

`sky` accepts a procedural colour instead of a texture,
`sky = "#(argb,8,8,3)color(0.560784,0.572549,0.623529,1.0,CO)"`, while `skyR`, `cloud`,
`farCloud` and `horizon` must be real `.paa` paths. Values just above 1 are accepted — the mod
writes 1.01 on stage 8 — and several stages here point at textures inside another addon (SkyZ)
while other slots still point at the vanilla Chernarus data; a stage that names a foreign PBO
needs that addon installed, and the failure when it is absent is a black or default dome, not a
log line (`skills/dayz-pbo-build/SKILL.md`, the `CfgWorlds` weather check). This is a different
system from the mission's `cfgweather.xml`, which only drives how fast the engine moves between
levels; see `knowledge/vault-notes/dayz-wiki-systems-reference.md`.

## Sky objects and the three rotating domes

The night sky is assembled from engine objects, all replaceable from `CfgWorlds`: `spaceObject`
(the star field, vanilla `DZ\Data\data\milkyway.p3d`), `moonObject` (the body that shows as the
moon — the mod points it at its own `earth_moon.p3d`, because on a lunar map the "moon" is the
Earth), `atmosphereObject`, and three rotating domes `farCloudObject`, `cloudObject`,
`horizonObject`, each with `<name>RotationAxis[]` and `<name>RotationSpeed` in degrees per
second — farCloud 3, cloud 9, horizon 0 (static), all around `{0,1,0}`
(Moon: world/config.cpp:634-652). `spaceObjectRotationPreOffset[]` and
`spaceObjectRotationOffset[]` shift the star field; `windClutter = 0` with
`windClutterDist = 0` kills wind motion on a map with no atmosphere; `spaceTexture0/1` and
`atmosphereTexture` are ordinary `.paa` paths.

## Where to look next

- Paper map textures on the same world class: `knowledge/DAYZ_TECHNICAL_NOTES.md`.
- Lighting table per phase, and reloading it at runtime: `knowledge/dayz-world-lighting.md`.
- The `.nm` binary itself: `knowledge/dayz-navmesh-format.md`.
- Terrain `data/` folder convention: `knowledge/dayz-terrain-data-folder.md`.
