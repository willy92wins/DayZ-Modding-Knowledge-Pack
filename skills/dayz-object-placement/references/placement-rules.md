# Placement rules in full

Sources: dayzmake v3.3.1, guide *Placing objects* and reference *model* (https://bzed.github.io/dayzmake/), and the
measurement at the end of this file. Script lines: `scripts.pbo` of DayZ 1.30 stable, read with `api_source` on
2026-12-24. Lengths in metres.

## Where a point of the model lands

`centre` is on the `Origin:` line of `model_info` (`center` in JSON; zero for a model that is not centred). `v` is a
point in model space, as `model_info` gives the box and the memory points. The author's zero is `v = -centre`.
`turn` is the rotation, `s` the scale.

| Way of placing | The point `v` is at |
|---|---|
| Class name; world file | `position + s * turn(v)` |
| Model path | `position + centre + s * turn(v)` |

- A positive yaw turns clockwise seen from above: at 90 degrees `turn(x, y, z)` is `(z, y, -x)`.
- By path the engine adds the centre **unturned and unscaled**. So a turned or scaled object by path does not stand
  on the position with its author's zero. `scripts/place_object.py` solves both rows for the position.
- Heights at scale `s`, with `A` (author's zero) and `B` (lowest point) from the class-name block of `To place:`:
  class name `ground + s*A` or `ground + s*B`; model path `ground + s*A - A` or `ground + s*B - A`.

## Turned classes (`reversed = 1`)

Vehicles, most items and the infected are turned by 180 degrees when created by class name; buildings, walls and
weapons are not. `model_info` prints `Turned:` and gives x and z in the axes of the game, so its numbers are right as
they are for the class. The same model by path is not turned: ask `model_info` with the path. To make it look the same,
add 180 degrees.

## Object spawner (JSON, no mod needed)

[EXACT][CLAIM-PLACE-SPAWNER-SCRIPT] `3_Game/ObjectSpawner.c:9-68`. In the mission folder, `cfggameplay.json` names the
files in `WorldsData.objectSpawnersArr`, relative to `$mission:`, and `serverDZ.cfg` needs
`enableCfgGameplayFile = 1;`:

```json
{ "Objects": [
  { "name": "Land_Wall_Gate_Wood1", "pos": [999.9881, 50.1779, 2000.0963], "ypr": [90.0, 0.0, 0.0],
    "scale": 1.0, "enableCEPersistency": false, "customString": "" }
] }
```

- Switching `enableCfgGameplayFile` on makes the **whole** `cfggameplay.json` count, not only the spawner list: warn the
  user, and see `dayz-test-ingame/references/server-and-mission-config.md`, section 3.
- A spawned building brings no loot; that is the Central Economy's (`dayz-persistence`).
- A name with `\` or `/` is a model path, everything else a class name. **`ypr` is then in radians for the path and in
  degrees for the class**, in the same file.
- A path must contain `DZ\plants` or `DZ\rocks` (either slash, case as written). Any other path is refused with
  `Object spawner: invalid path` in the RPT. So a building needs its class name.
- `"scale": 0` or no scale means 1.
- `enableCEPersistency: true` drops the flags that keep the object out of the persistence and without a lifetime
  (lines 50-54). Leave it false for scenery; the file is read at every start anyway.
- In JSON write `\\` for each backslash of a path.

## By script

[DESIGN] On the server, for objects whose terrain height is not known beforehand. `OFFSET_Y`, `DX` and `DZ` come from
`place_object.py ... --at 0 0 0 --yaw <yaw>` (its `position`):

```c
vector pos = Vector(x + DX, g_Game.SurfaceY(x, z) + OFFSET_Y, z + DZ);
Object obj = g_Game.CreateObjectEx("Land_Wall_Gate_Wood1", pos,
    ECE_SETUP | ECE_CREATEPHYSICS | ECE_UPDATEPATHGRAPH | ECE_KEEPHEIGHT | ECE_NOLIFETIME);
if (obj)
{
    obj.SetPosition(pos);                       // KEEPHEIGHT alone can move an item by some centimetres
    obj.SetOrientation(Vector(yawDegrees, 0, 0));
    // the navmesh was cut before the turn: cut it again
    g_Game.GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(g_Game.UpdatePathgraphRegionByObject, 100, false, obj);
}
```

- `ECE_TRACE`, and `ECE_PLACE_ON_SURFACE` which contains it, lets the engine choose the height: do not combine it with
  a computed one. Flags: `3_Game/CE/CentralEconomy.c:7-41`.
- By path: `g_Game.CreateStaticObjectUsingP3D(path, pos, Vector(yawDegrees * Math.DEG2RAD, 0, 0), scale)`
  (`3_Game/Global/Game.c:680`).
- When and where to spawn (CE ready, `super`): `dayz-enforce-script-reference/references/pitfalls-advanced.md`.

## World files (terrain mods)

A position in the `.wrp` is the origin of the model, as for a class name, and the model grows around it with the scale.
An object of the world is turned only when the engine gives it a class with `reversed` that is not 0. That takes two
things: the model has a `class` property (tested: `house`), and the config has `Land_<file name without .p3d>`.

| Object in the world file | Class it gets | Turned |
|---|---|---|
| model with `class = house`, `Land_<name>` with `reversed = 1` | `Land_<name>` | yes |
| the same with `reversed = 0` | `Land_<name>` | no |
| model without a `class` property, `Land_<name>` with `reversed = 1` exists | none | no |
| `55galdrum.p3d`, the model of the turned class `Barrel_Green` | none | no |

`CfgVehicles/All` sets `reversed = 1`, `Static` sets 0. The vanilla `Land_*` and `StaticObj_*` classes have 0, so the
usual objects are not turned. For your own building in a terrain mod, inherit from a class with 0, or the game
turns it by 180 degrees.

Measured by the author of dayzmake (server 1.30.164484, a `8WVR` test world converted by `binarize.exe`), not by this
Pack.

## Slopes and other limits

- `follows the slope`: the engine shears the model along the ground, so heights are good to some centimetres only.
  What makes a model do that: `dayz-model-pipeline/references/memory-and-selections.md`, "Ground-following models".
  Placed by path in mid-air, such a gate got a roll of 1.2 to 5.3 degrees, by class name none (below).
- `not complete` after `With parts:` means a part could not be measured: the object can be larger than the numbers.
- `the start state hides all parts` (a fence before it is built): the size is that of the finished object, and an
  object spawned by script is invisible until its parts are shown.
- Do not take sizes from `GetCollisionBox` of a class: for some (gate, fireplace, fence) the engine returns another box
  than the mesh. For objects by path it agreed. Rays against the Geometry LOD hit within 1 mm of what `model_info`
  reads (dayzmake's game check, 1.30.164484).
- An MLOD file has no stored centre: size and picture work, `To place:` does not. Binarize it first.
- A loose item with physics can tilt or settle; its box then differs by some centimetres.

## Measured

2026-12-24, native Linux DayZServer 1.30.164484 (Steam build 27258642), Chernarus, 500 m above sea level so the
ground could not interfere. Positions from `place_object.py`; `ModelToWorld` read right after each object was created.
The deviation is the largest of the three axes:

| Object | Yaw, scale | Author's zero | Corners of the box |
|---|---|---|---|
| `Land_Wall_Gate_Wood1` by class | 90, 1 and 200, 2 | 0.0 mm | 0.3 mm |
| `Land_Mil_Barracks1` by class, middle and lowest point | 30, 1 | 0.2 mm | 0.3 mm |
| `Land_Mil_Barracks1` by path | 137, 1 | 0.4 mm | 0.3 mm |
| `snow_stone1.p3d` by path | 45, 1.5 | 0.5 mm | 0.6 mm |
| `OffroadHatchback` by class (turned) | 90, 1 | 0.0 mm | 0.1 mm |
| `Wall_Gate_Wood1.p3d` by path (follows the slope) | 90, 1 | 2.3 mm | 17.5 mm |
| the same | 30, 2 | 3.2 mm | 133 mm |

The hood axis of `OffroadHatchback` read in game equals the one in `model_info`. A path created with orientation
`"90 0 0"` reported a yaw of 116.62 degrees, which is 90 radians. An object spawner file with the rock by path (45
degrees as 0.785398) and the gate by class (90) put both author's zeros on the requested points, and refused the gate
by path with `Object spawner: invalid path`.

Not measured: Windows, the client's view, `.dze` files, world files, pitch and roll, `enableCEPersistency`.
