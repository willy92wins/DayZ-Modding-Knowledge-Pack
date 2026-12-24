---
name: dayz-object-placement
description: "Use when: find an object, building, prop, wall, rock or tree to place; how big or how high is this model; what does this class look like; put objects on a map, in init.c, an object spawner JSON, a DayZ Editor .dze or a world file; an object floats, sinks into the ground, stands beside its position or faces the wrong way; which height, yaw, degrees or radians. Finds, looks at and measures game and mod models with dayzmake (model_find, model_render, model_info) and computes the position. Not player-built structures and holograms: dayz-basebuilding; not loot and event spawns: dayz-persistence; not editing a .p3d: dayz-p3d-inspector."
---

# DayZ object placement: find it, look at it, measure it, place it

Choosing a class by its name and guessing its height costs an in-game test per guess. dayzmake (>= `v3.3.0`) answers
all of it offline from the installed game and mods: which objects exist, what they look like, how big they are, and
which height to write. Get the terrain height from the game; nothing here knows it.

The tools are `model_find`, `model_render` and `model_info` of the MCP server `dayzmake mcp`
([`_shared/dayzmake-mcp.md`](../_shared/dayzmake-mcp.md): registering, versions, arguments). Without the server use
`dayzmake model find|render|info`. If a server lists `api_*` but no `model_*` tools, it is older than `v3.3.0`: say so
and ask for an upgrade or a restart; do not fall back to guessing sizes.

## 1. Find candidates

```text
model_find {"words": "military tent", "max": 20}
model_find {"words": "fence", "min_size": "2xx", "max_size": "x1.5x"}     # at least 2 m wide, at most 1.5 m high
model_find {"regex": "^Land_.*Barrack"}
```

- Give words, a `regex` or a size; each word must match somewhere (class, file or folder name, in-game name,
  description). Many words find little: `fence wood` found one object on 1.30, `fence` dozens. Start with one word and
  narrow by size.
- Sizes are `WxHxL` in metres, an empty part is no limit, and width and length also match turned by 90 degrees.
- Vanilla only by default. Add `mods` (`expansion`, a workshop id, a name from `api_mods`) for the mods the server
  really runs, and `source` to list one of them. An object of a mod makes that mod a dependency.
- A result with class `-` has no placeable class. It can only be placed by its model path (section 4).

## 2. Look before you choose

```text
model_render {"name": "Land_Mil_Tent_Big1_1"}                               # four views in one picture
model_render {"name": "Land_Mil_Tent_Big1_1", "view": "angled", "size": 512}  # cheap, to compare several
```

The picture comes back as an image you can see. Render the two or three best candidates before you decide: names do not
tell a ruin from an intact house, or which end has the door. Give `target` only when the user wants the file.

Read the sheet like this:

- Top left `front`, top right `side`, bottom left `top` (+x right, +z up), bottom right `angled`. Grid in metres; the
  brown line is the ground when the author's zero stands on it, so what is below it is meant to be buried.
- **`front` means "looking along +z", not "the front of the object".** You see the side that faces -z. A vehicle
  drives towards +z, so its `front` view shows the **rear**. Take the facing from the `top` view.
- Not in the picture: attachments (`Not drawn: 14 attachments` on a car: wheels, doors, hood), animations and the light
  of the game. White vehicle parts are a limit of the renderer, not a broken texture. Do not report either as a defect.
- A class shows its own retexture and start state; a model path shows the bare model with every part.

## 3. Measure it

`model_info {"name": "<class>"}` gives, among others:

| Line | Use |
|---|---|
| `Size:` / `With parts:` | The room it needs. `With parts:` wins when both appear: it includes the fixed parts. |
| `Ground:` | How deep the model reaches below its author's zero, and whether it follows the slope. |
| `To place:` | The number to add to the terrain height, per way of placing. |
| `Turned:` | The class is turned by 180 degrees in the game; x and z are already the game's. |
| Memory points, animations | Names for actions, doors and lights, without opening the model. |

Ask with **the name you will place**: the class name for a class, the model path for a model path. Their numbers can
differ, and mixing them is the usual cause of an object that floats or faces backwards.

Choose the height: *author's zero on the ground* for buildings, walls, rocks and trees (the buried part hides the
slope); *lowest point on the ground* for a loose prop on a floor or a flat pad.

## 4. Place it

[EXACT][CLAIM-PLACE-RULES-MEASURED] The call decides what the position and the angles mean, not the tool that wrote them:

| | Class name (`CreateObjectEx` + `SetPosition`, spawner, `.dze`) | Model path (`CreateStaticObjectUsingP3D`, spawner, `.dze`) |
|---|---|---|
| Position | the origin of the model (its centre, when it is centred) | the author's zero, but only without a turn and at scale 1 |
| Yaw | **degrees** | **radians** (90 there gave a yaw of 116.6 degrees) |
| `reversed = 1` | turned by 180 degrees | never turned |

Without a turn, `terrain height + To place:` is all you need. With a yaw or a scale, or when the object must stand
with its middle on a point, the centre moves x and z too. Do not do that by hand; the script does it, for both ways:

```sh
python3 skills/dayz-object-placement/scripts/place_object.py Land_Wall_Gate_Wood1 --at 1000 50 2000 --yaw 90
#   --at X GROUND_Y Z     --over middle          the middle of the object over X, Z, not the author's zero
#   --scale 1.5           --on-ground lowest-point
#   --mods expansion      --spawner              print an object spawner entry
```

It runs `dayzmake model info --json`, or takes that JSON with `--json <file>`, and prints the position, the angles in
the unit of the call, and `world_box`, the space the object takes. Use `world_box` to line objects up or to see an
overlap. It handles yaw only.

**The terrain height** comes from the running game: `g_Game.SurfaceY(x, z)` on the server, the map in an editor, or the
position of a player who stands there. If you do not have it, ask for it or let the script place the object at run time; a height from
memory puts it in the air. Vanilla has no `GetSurfaceY`.

Object spawner file, `CreateObjectEx` code, scale, slopes and world files:
[`references/placement-rules.md`](references/placement-rules.md). Read it before you write any of these.

## 5. Check

1. Recompute from the output: is `world_box` where the user wants it, and does its lowest y make sense for the ground?
2. An object spawner file: valid JSON, and the server's RPT without `Object spawner`.
3. In game, one look from the low side on the finished set, not one test per object (`dayz-test-ingame`,
   `dayz-mcp-verify`).

Say which of these you ran. Offline numbers are not an in-game check.

## Related

- A container or wreck that is half buried although its y is right: the measured six classes and the runtime probe,
  `dayz-enforce-script-reference/references/pitfalls-advanced.md`, "Grounding six vanilla Land classes".
- Objects placed in a terrain mod need a new navmesh: `dayz-ai-patterns/references/navmesh-generate.md`.
- Interactive viewer or `.glb` of your own MLOD: `dayz-3d-viewer`. Memory points to edit: `dayz-p3d-inspector`.
