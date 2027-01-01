# Changelog

All notable changes to the DayZ Modding Knowledge Pack are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- `dayz-map-query`, a new tool: the loot usages, the tier and the ground surface of a position, read from the mission and the map's data PBO.
- [Sakhal and Nasdara map files](knowledge/dlc-map-open-data.md): what is open and what is encrypted, the two names of Nasdara, the layout of `areaflags.map` and how to get
  the ground surface without the `.wrp`. The bits of `areaflags.map` follow the order of the names in `cfglimitsdefinition.xml`, so they differ between maps, and Livonia packs its tiers in 4 bits per cell.
- `dayz-texture-pipeline`: Nasdara's `TerrainSNX` ground shader and its tile normal map. The navmesh note gains the versions of the four vanilla maps.
- `dayz-odol-strict` reads ODOL v56 and has a new command, `lint`, that checks a binarized `.p3d`, a PBO or a folder: empty
  materials, paths with a drive letter, animations with no source, with a filler axis or that move nothing, impossible skin
  weights and, with `--root`, missing files. No error and no unreadable model in the 7,554 of DayZ 1.30. The pinned external
  backend changed, so a local copy of the old one is refused. `dayz-characters` and `dayz-clothing` no longer say that the
  ODOL conversion corrupts character bodies: the proxy faces stretched the box.
- The player animation guide covers missing parent keys, hand changes, action sampling and magazine setup for reload tests.
- [Assembly checks](skills/dayz-weapons/references/assembled-item-checks.md) cover missing optics in a preview, surface selection and dark areas in the sight picture.
- [Workbench checks](skills/dayz-ui-development/references/anchored-item-choices.md) cover short HUD labels, neighbouring controls and screenshot identifiers that survive log filtering.
- [Assembly checks](skills/dayz-weapons/references/assembled-item-checks.md) cover held items, transfers, coordinate frames, test scripts, saved attachments and power connections.
- [Workbench checks](skills/dayz-ui-development/references/anchored-item-choices.md) cover thumbnail visibility, camera changes and how to link screenshots to the action that produced them.
- [Assembly checks](skills/dayz-weapons/references/assembled-item-checks.md) explain how to isolate missing geometry in a preview and check that proxies follow their slots.
- [Workbench checks](skills/dayz-ui-development/references/anchored-item-choices.md) show how to measure dark objects against two backgrounds and test a predicted change in zoom.
- [Assembly checks](skills/dayz-weapons/references/assembled-item-checks.md) explain how to trace attachment depth and verify access to a nested consumable after reloading.
- [Workbench checks](skills/dayz-ui-development/references/anchored-item-choices.md) show how to verify that comparing parts cannot remove an installed item.
- [Assembly checks](skills/dayz-weapons/references/assembled-item-checks.md) cover the weight of ammunition in each location, slot ordering and a diagnostic compiler case.
- [Preview and attachment checks](skills/dayz-ui-development/references/anchored-item-choices.md) cover changing inputs, freshness of captured frames and a control for grey models.
- [Assembly checks](skills/dayz-weapons/references/assembled-item-checks.md) include mixed loads, nested factory parts, dry and loaded mass and controlled loot comparisons.
- [Preview and attachment checks](skills/dayz-ui-development/references/anchored-item-choices.md) include measured offsets, held-out scale checks and safe handling of items without a separate mesh.
- [Assembly checks](skills/dayz-weapons/references/assembled-item-checks.md) now cover ammunition, repeated slot queries, economy attachments, detail levels and saved-world tests.
- [Preview and attachment checks](skills/dayz-ui-development/references/anchored-item-choices.md) now cover camera framing, draw order, actual parent labels and independent image evidence.
- [Modular weapon checks](skills/dayz-weapons/references/assembled-item-checks.md) separates fitted geometry, inventory routing, real firing events and delayed particle errors.
- [Anchored item choices](skills/dayz-ui-development/references/anchored-item-choices.md) covers open-state measurements, inventory identity, preview stability and the final Back handler.
- `dayz-vehicles`: `references/fixed-turret.md`, a gun of the vehicle on a car that already exists, played on DayZDiag 1.30 (2026-12-24 to
  2026-12-29): the gun as a local object hung from the car, why the first round came late (`LocalHold` and the first period of `Timer`), whom the
  kill log names, flash and sound per round, a lowest pitch that depends on the yaw, and an `OnDebugSpawn` that fills the gun. The gunner guide and
  `SKILL.md` point to it instead of to a private note. The `LocalHold` trigger samples of `dayz-aviation` and
  `dayz-enforce-script-reference` now say that it starts late.
- `dayz-mcp-verify`: `references/dayz-1-30-mcp-verify.md` gains what an input override of DayZDiag reaches
  (DayZDiag 1.30.164484, 2026-12-27): the game's own view actions obey `UAInterface.SyncedOverride` on the
  client, on foot and seated, but a mod's own script reads 0, `UAMoveForward` and `UAGetOver` do not move the
  player, the server returns false, and `UAInput.ForceEnable` only feeds `Local*`. In dayz-mcp 2.1
  `input_trigger(kind="input")` drives actions, and `MCPHeldInput` is what a mod asks for its own key: with it
  a mod helicopter took off, hovered, turned and landed. `SKILL.md` says when `UAInput` keys stay manual, and
  without a clone of dayz-mcp `references/drive_ladder.py` uses the key file of a 2.0 install
  (`%LOCALAPPDATA%\DayZ_MCP\dayz_mcp.key`). `dayz-aviation` links the door for a test flight,
  `dayz-enforce-script-reference` adds that a `defines[]` entry is seen by a mod loaded before the one that
  declares it in `-mod=`, and `dayz-test-ingame` adds the refusal `0x00020017` to its troubleshooting table.
- `dayz-texture-pipeline`: `references/pbr-to-super.md` and `pbr_to_dayz.py --profile physical|weapon|tool`. The response of the
  Super shader to `_co`, `_smdi`, `_as`, Stage6, Stage7 and `specularPower` was measured in game (2026-12-26, DayZDiag 1.30.164.484).
  `physical` inverts it, so that the game shows the PBR source for any opaque material, with a `specularPower` taken from the roughness
  map; `weapon` and `tool` copy the levels of 27 vanilla metals. Also: vanilla levels of 13 other kinds of material, how ImageToPAA
  makes the smaller copies, and MatPBR measured in game. Without the option the output does not change. The rule of `physical` was
  photographed on 2026-12-27 in six kinds of light: 12.0, 5.9 and 10.5 levels of error on metal and 6.4, 3.0 and 7.9 on the rest.
- `dayz-texture-pipeline`, measured in game on 2026-12-27: what the four numbers of `emmisive[]` do by day and at night, the cutoff of
  `AlphaTest32/64/128`, how `Multi`, `Skin`, `NormalMapSpecularMap` and other shaders answer to light, and lacquered paint. New vanilla censuses:
  `Multi` materials, detail and macro maps, damage states, plants, skin and hair, worn edges, atlas padding, and pixels per centimetre. Also what each kind of
  fault in a PBR source costs, what DXT costs each map, why an AO of 0 is black in game, a table of constants for flat materials, and how to convert a model that
  has no metallic or roughness maps.
- `dayz-texture-pipeline`, corrected: `_nopx` carries a height field (the guide took it for a normal without parallax), and the table of `_smdi` G and B by material is
  gone, because those levels mean nothing without the constants of the rvmat. `Super` does blend by the alpha of the colour without any `renderFlags[]`
  (the guide said that it ignored it).
- `dayz-texture-pipeline`: a clean glass recipe with the exact curve of a pane, what each `renderFlags[]` is used for in vanilla, a colour map with holes at
  half the size of a `_ca`, formats, sizes and memory per suffix, what the distant LODs of vanilla keep, and what a wrong blue channel, a wrong suffix or X kept in the
  alpha does to a normal map.
- `dayz-texture-pipeline`, new vanilla data: 52 glass materials, the 21,363 ground cells of the three worlds, and the tangent frame that the binarizer writes for
  each vertex, with what a MikkTSpace bake loses under it (0.3° on weapons, 1.5° on clothes).
- `dayz-texture-pipeline`: `references/engine-visual-levers.md`, what the engine offers beyond the seven stages of `Super`, photographed in DayZDiag 1.30.164.484 on
  2026-12-27: an emissive map in `Stage8` (only in a material written with `TexGen` classes), cloth that the wind moves with `plantWind[]`, a layer of snow or dust from
  above, material values changed from script (`.emat` yes, `.rvmat` no), the light tables of Chernarus, Sakhal and Nasdara, the light indoors, underground and through night
  vision, `.edds` and `.dds` (they do not load on objects), procedural noise, flags and keys that do nothing, the cost of drawing each kind of material, and the entries of the
  DayZDiag menu that switch off one light at a time. Water materials were only read.
- `dayz-texture-pipeline`, measured in game on 2026-12-27: the game lights normal maps with the tangent frame stored in the `.p3d`; polished metal goes black under the
  torches of the game (4 % of a white surface at roughness 0.1, 26 % at midday); each term of the `Super` formula on its own.
- `dayz-texture-pipeline`, second round in game (2026-12-27 and 2026-12-28, DayZDiag 1.30.164.484), which settles most of what the first left open:
  - water on a model of your own, with what each number of its `.emat` does, and depth drawn on a flat face with `parallaxScale` (not in `Super`, only between −1 and +1, with the height in the alpha);
  - a light that comes on by itself at night: `emmisive[]` with a fourth number under 1; and an emissive map in a material with `uvSource`, by adding one `class TexGen0`;
  - what each constant does in plants and in skin, a recipe for wool and felt, `SpecularMul 0.7` for `MatPBR` metal, the three vanilla lens materials, and a material with a colour of its own in `Stage0`;
  - relief: mirroring or turning the UV of the model is safe, turning the texture in the material lights it from the wrong side;
  - tools: two render modes of DayZDiag that show the bare colour and the direction of each point, and the inspection window of the inventory as a studio whose light never changes;
  - decals need a gap of 0.1 mm; the 4096 copy of a texture is really drawn; a syntax error in an `.rvmat` stops a dedicated server, and `CfgConvert.exe` finds it.
- `dayz-texture-pipeline`: `rvmat_lint.py` gives a warning, not an error, for a `Multi` mask that does not read `tex1`: 99 % of the vanilla vehicles read it with `tex`.
- `dayz-texture-pipeline`: `pbr_to_dayz.py` rebuilds the blue of a normal map that lacks it and reads X from the alpha when the red is empty, with a warning.
  `super_preview.py` draws Stage6 with the exact Fresnel equations and knows `fresnelGlass`.
- `dayz-texture-pipeline`: `paa_convert.py` refuses a greyscale PNG. ImageToPAA converts one with exit code 0 and writes a broken texture.
- `dayz-texture-pipeline`: `scripts/super_preview.py` draws how a `Super` `.rvmat` will look in DayZ under three measured lights, next to
  its PBR source, without opening the game. Checked against 108 photographed spheres per light (2.2 to 6.8 levels of 255 per pixel).
- `dayz-persistence`: `references/world-save-files.md`, the layout of the world's files in `storage_1/data`
  (`dynamic_NNN`, `vehicles`), what the start log says about `.bin`, `.001` and `.002`, how to count and compare worlds
  without the game, and how to convert an earlier save when a mod that wrote in a base class is gone. Read offline from
  3,666 files of 1.29 and 1.30 worlds; a live 1.30.164.484 server loaded a converted save on 2026-12-25.
  `references/vanilla-stream.md` gains how to remove such a mod and what its removal broke on that server: 20,936
  objects loaded wrong, and the next save kept the wrong values (SP-579). Items that garages and virtual storages keep in
  their own files are covered too: they keep the removed mod's data, and the format that every other mod had on the day
  they were put away. `references/cf-modstorage.md` says which headers CF 1.5.9 rejects and which pass with no message.
  `dayz-rigorous-data-audit` points to the layout.
- `dayz-object-placement`: new playbook to find, look at, measure and place game and mod objects with dayzmake's
  `model_find`, `model_render` and `model_info` (>= 3.3.0). `scripts/place_object.py` computes position and angles for a
  class name or a model path, with yaw and scale, and object spawner entries. The rules (centre offset, degrees by class
  class name and radians by model path) were measured on a native Linux DayZServer 1.30.164484 (2026-12-24).
  `place_object.py` reads UTF-8 (a BOM is accepted) on Windows, from files, standard input and `dayzmake`.
- `dayz-ai-patterns`: `references/navmesh-generate.md`, how to build a terrain's `.nm` with dayzmake's `navmesh_*` tools.
- `_shared/dayzmake-mcp.md`: the 32 tools of the dayzmake v3.3.1 server (new: `model_*`, `navmesh_*`). The dayzmake
  release to install is now `v3.3.1` everywhere; `v3.1.0` stays the minimum for packing and signing. `dayz-3d-viewer`,
  `dayz-p3d-inspector`, `dayz-mod-dev`, `AGENTS.md` and `TOOLS.md` route to the model tools.
- `dayz-animation-pipeline`: when a `hide` animation hides (`t >= hideValue`, never with swapped limits) and which
  `AnimationSources` class gives the start value. Settles three `[TBD-verify]` notes; `config-driven-animation.md` had the
  comparison the wrong way round, and the "inverse logic" example in `dayz-model-pipeline` did not invert. Measured by the
  author of dayzmake on 1.30.164484; the game's `EntityAI.HideSelection` and `ShowSelection` confirm the direction.
- From the dayzmake v3.3.1 documentation: models that follow the slope (`dayz-model-pipeline`), a mod that cuts a config
  class off from its base (`dayz-enforce-script-reference`), turned classes in world files and the limits of
  `GetCollisionBox` (`dayz-object-placement`), how far the generated navmesh matches the shipped one (`dayz-ai-patterns`),
  and the prefix that `dayzmake binarize` assumes (`dayz-pbo-build`).
- `dayz-pbo-build`, `dayz-model-pipeline`, `dayz-vehicles`, `dayz-enforce-script-reference`,
  `dayz-animation-pipeline`: six facts from rebuilding a helicopter (`CarScript`, 13 seats), read
  from the sources and the game's scripts and computed offline, none seen in the game (2026-12-24).
  The reader of the external ODOL converter, extended on 2026-12-10, reads the 29 ODOL v56 models
  of the package with no LOD error (168 LODs, 164 material
  entries, none empty), while the strict adapter and the ODOL->MLOD converter still stop before v56. A
  seat is chosen by the ViewGeometry component under the cursor (`CrewPositionIndex`), and one seat
  selection can hold two blocks, each in its own `componentNN` (seen in vanilla `Van_01`, `Truck_02`,
  `Truck_01_Chassis`, `Truck_01_Covered` and `TransitBus`). One cargo grid per entity, extra groups are
  attachments in fixed slots, and a `GUIInventoryAttachmentsProps` category without `selection` is
  reachable from outside and from a seat. A look clip is additive only if every track is (the
  author's word), and the look nodes read `LookDirX`/`LookDirY` from fixed tables whatever
  `SetLookLimits` says. Seats that face sideways or sit in a wide hull need get-out clips of their
  own (the author's report). And the travel of a mounted gun is cut
  to what a clear view around the sight allows: a window post blocked it beyond 27 degrees towards the
  tail; 33/27 and 12/30 degrees, with an 8-degree margin at 420 positions.
- `dayz-weapons`: W-SUPP1, a barrel, brake or adapter that inherits a suppressor counts as one: the gun loses the muzzle flash
  marked `ignoreIfSuppressed`, with how vanilla declares its compensators. W-OPT1, an optic that inherits a finished scope
  keeps its zoom, with the forward declaration `ItemOptics_Base` needs. Read in the 1.30.164484 scripts and config; both come
  from faults seen in LFV_Arsenal (2026-12-23). Two rows in the quick triage.
- `dayz-sound-system`: the vanilla shot bases belong to `DZ_Sounds_Effects`, not to `DZ_Sounds_Weapons`. A missing
  `requiredAddons[]` entry is not known to silence a shot: an addon without it still read the vanilla base in game.
- `dayz-proxy-align`: no hyphen in the file name of an attachment proxy's model, because no config class can take that name
  (CfgConvert, 2026-12-24).
- `dayz-animation-pipeline`: `references/weapon-in-hands.md`, the weapon jumps when it fires if the fire clip and the `ikpose`
  place the hands differently. On A6_SR2M, in game (2026-12-18), the jump measured the same as the difference between the two
  sets of hand anchors.
- `dayz-script-validator`: `ES-METHOD-CALL-BUILDS-CLASS` (FAIL or WARN), for a call `Name(args)` with no receiver when `Name`
  is a script method of the class and also a class: the compiler reads it as a constructor, builds an object of that class and
  the method never runs. Measured on a DayZDiag 1.30.164484 client (2026-12-23): a class declared `protected void Step(float dt)`
  and called `Step(dt);` compiled without a word, the method never ran, and the script log said `Leaked 'Step' script instance
  (6990x)!` when the client closed; `class Step` is a class of the game (`2_gamelib/tests/testingframework.c:125`). The shape
  that failed is FAIL; a call whose value is used, an inherited method, one without parameters and a class with no such
  constructor are WARN. `ES-METHOD-NAME-COLLIDES-VANILLA-CLASS` stays as it is. No finding on vanilla 1.30.164423.
  `dayz-enforce-script-reference`, `references/pitfalls-advanced.md`: the failure, its symptom and what is not measured, with
  a pointer from its `SKILL.md`.
- `dayz-vehicles`: `references/dayz-1-30-vehicles.md` section 12, the engine's contact damage is native and reads the script
  override of `GetContactDamageCoef()`. Measured on a DayZDiag 1.30.164484 dedicated server (2026-12-24): a 15,100 kg
  `CarScript` with its wheels as solid components had 207 of 1000 Engine health on a 0.3-degree slope with the 0.058
  coefficient of `CarScript` and kept 1000 with 0.0055, with the same contacts. `dayz-physics-engine` points to it.
- `dayz-animation-pipeline`: `references/vehicle-rider-ik-pose.md`, the end of a get-out clip of our own decides where the
  player stands: the player stays where the clip's `EntityPosition` ends, added to the seat. Measured on DayZDiag 1.30.164484,
  dedicated server and owning client (2026-12-24), four seats of a helicopter: change only x and z of `EntityPosition` and keep
  the height of the game's clip, or the player stays 25 to 32 cm above the height it had after walking off.
- `dayz-enforce-script-reference`: `references/pitfalls-advanced.md` gains the second melee hit that does nothing. Damage
  dealt right after `super.EvaluateHit_Common` has no effect; dealt right before it, it kills and the server log names the
  attacker, which a kill by `SetHealth` does not. Measured on DayZDiag 1.30.164484 (2026-12-24).
- `dayz-animation-pipeline`: `references/item-ik-and-hide.md` gains how to play a clip of your own right after an item's
  draw with no pause: a `Sound` event in the show clip starts the action from script. Measured on DayZDiag 1.30.164484
  (2026-12-24), on the server and the owning client.
- `dayz-basebuilding`: the placement ghost is its own `<Kit>Placing` class and model, as in vanilla. Covers what goes
  wrong when the placed object is reused (half height, never placeable, fixed colours), the model and config that fix
  it, and an in-game check. Seen and fixed on DayZDiag 1.30.164484 (2026-12-23).
- `dayz-script-validator`: `ES-CONCAT-RESULT-OVERWRITTEN` (FAIL or WARN), for `F(a) + G(b)` where `G` calls `F`
  again inside: the text of the first `F` is lost and another one comes out in its place, with nothing reported.
  Found in a mod's event log and measured on a DayZDiag 1.30.164484 server (2026-12-22), with static script functions
  that return a `string`: `One("a") + SameInside("b")` gave `[b][b][z]` where `[a][b][z]` was due. The shape that
  failed is FAIL. The same sum returned, in an argument list or followed by more text, an `F` that is not static or
  takes no parameters, and an `F` reached through a third function are WARN, because nobody measured them. Engine
  functions, other types and two calls in one argument list are not judged. No finding on vanilla 1.30.164423.
  `dayz-enforce-script-reference`, `references/pitfalls-advanced.md`: the failure, what was measured and the safe
  form, which keeps either text in a variable before the sum.
- `dayz-server-performance`: `references/engine-limits.md` gains the overflow of the engine's 32-bit frame
  counter, measured on 1.30.164.484 (2026-12-22). After 2^31 frames, about 20 h at 30,000 FPS, the server does
  not simulate the infected, animals or doors created from then on. Covers the symptom, the cause, a time table and
  the `-limitFPS` cap. `dayz-characters` routes the symptom from its triage table.
- `dayz-model-pipeline`, `dayz-p3d-audit`, `dayz-doors`: a building or other static object without inventory must not
  cite in Geometry, ViewGeometry or FireGeometry a proxy whose model has a `CfgNonAIVehicles` `Proxy<model name>`
  class with `inventorySlot`: the client closes when the player walks next to it (`Access violation. Illegal read ...
  at 0x0`, script stack `OnStepEvent`, `dayzplayerimplement.c:3396`, DayZDiag 1.30.164484, `DayZDiag_x64.exe+0xb459f6`).
  The rule, the two client crashes with the book proxy, the footstep vegetation query that reaches it, a census of the
  installed `structures*.pbo` (3,562 models read, 0 unreadable) and what to do instead. From the dumps and the files;
  walking next to the corrected building was not tried.
- `packctl validate` reports control bytes in tracked text files (`TEXT-CONTROL-BYTE`): what a double-quoted PowerShell
  string leaves where a code span lost its backtick and first letter, as when `` `for` `` is written as a form feed and
  `or`. It also reports a tab between words of a Markdown line outside fenced blocks (`TEXT-STRAY-TAB`, from `` `t ``).
  Commits of 2026-09-02 and 2026-09-07 left such text in two skills, and no check saw it before #10 repaired it. On the
  tree before #10 the check reports 10 lines; on this one, none. It cannot see a `` `n ``, which only splits the line:
  that tree has 4 more lines broken that way.

### Changed

- `dayz-proxy-align`: with `LOD.add_proxy(space="engine")`, the rows of the rotation are written along the axes of the file's points, like the
  origin, not along the game's axes; from the game's axes, multiply every row by `(-1, 1, -1)` (2026-12-30, DayZ 1.30.164484, six
  attachment proxies of one model; turns of 90 deg about x, crew and wheel proxies not tested).
- `dayz-model-pipeline`, `lods-and-geometry.md` (2026-12-30, DayZDiag 1.30.164484): a formula, with a table, for the distance at which the game changes level, by size, triangles and option of the player; and what gets
  through 2 and 10 cm of each penetration material. **Corrected in five guides: a face with no penetration material stops every bullet**; they said that bullets pass through. Shadow levels are not used by DayZ 1.30, so the
  guides of models and vehicles no longer ask for them.
- `dayz-pbo-build`: what a material that binarize did not find does in game (2026-12-30). It keeps only the `_co`, it spoils other models that share the path, vanilla ones too, and the face disappears if the config or a script
  gives it another `Super`. A PBO with a vanilla prefix takes over the whole folder, and with `fsShadowing=1` the game goes on using its own textures.
- `dayz-weapons`, W-CFG2, and `weapon-firemodes.md`, corrected (2026-12-30): a fire mode reopened without its parent is a new, empty mode. What an empty `soundSetShotExt[]` sounds like.
- `dayz-texture-pipeline`, open questions photographed (2026-12-30): how the lists of `healthLevels[]` are read, the shadow drawn from the visible level, pictures from the profile folder, water to swim in and drink from, dark
  liquids, brushed metal, rifles at night, the order of glass panes, the texture option of the player, the flash of an animated texture and how to stop it, a reticle of one's own on a vanilla sight, the glint of a lens, vanilla
  car lights that glow at night, and `healthLevels[]` between MatPBR materials.
- The weapon texturing guide explains how to dim the green channel of every DXT1 block without leaving bright squares or changing the palette mode.
- `dayz-weapons`, W-SUPP1, what the first measurement left open (2026-12-29, DayZDiag 1.30.164484): what another player sees and hears of a suppressor and of a
  compensator from 1.3 to 600 m and indoors, what `soundIndex=2` plays, which infected a shot wakes with each part, and how to see a survivor of the server shoot without a
  second player.
- `dayz-texture-pipeline`, open questions photographed (2026-12-29, DayZDiag 1.30.164484). `matpbr-emat-pipeline.md`: a `MatSuper` with no `Specular` comes out white in the sun, and what a missing
  `.emat` looks like. `rvmat-cookbook.md`: the automatic exposure sets how bright an `emmisive[]` with a fourth number under 1 looks. `config-and-damage.md`: hidden selections of a binarized model need
  `sections[]`. `engine-visual-levers.md`: a height in a `_nopx` and `VSTerrain` give no depth on an object, an `.edds` with the `ENF1` mark and alpha is drawn like a `_ca`, an `.emat` given to
  `SetObjectMaterial` stops the game, and no way was found to show an interface on an object. Corrected: `TCModRotate` with 45 turns an image by half a degree, not by 45.
- dayz-mcp 2.1 in the README and `.mcp.example.json`: the two README links to the dayz-mcp install guide and the
  development install from a clone now point to `main`, whose guide always installs the program of the current
  version; a tag of an older one installs a program that no longer matches the mod Steam updates. The README
  gains "Related: DayZ Sandbox" after "The in-game half: DayZ-MCP": a free cinema studio for DayZ of the same
  author, a separate program that the pack does not need. `.mcp.example.json` no longer names 2.0: the venv is
  `venv-<version>`, and the reader is told to put the version that was installed beside their user folder.
  Text only; nothing was run in the game.
- `dayz-weapons`, W-SUPP1 measured in game (2026-12-29, DayZDiag 1.30.164484): `soundIndex` decides whether a gun plays its silenced shot, which the guide gave as a
  reading of the config. A compensator left with the 1 of `ItemSuppressor` sounded like `PistolSuppressor`; with `soundIndex=0` and its own `MuzzleFlash`, like the bare
  gun. The same point now says that the model of the part needs no `usti hlavne` and that the noise for infected is another property. W-CFG2, corrected: the shooter
  hears the silenced row too.
- `dayz-animation-pipeline`: `references/item-ik-and-hide.md` gains how to make an ikpose for a small item that floats in the hand: copy a vanilla one and change only
  `RightHand_Dummy` (seen in game on 2026-12-28, DayZDiag 1.30.164484). The item's axes in those files are measured, file (x, y, z) = model (x, −z, y);
  `references/player-skeleton.md` said that their signs were not fixed.
- `dayz-texture-pipeline`, corrected by photographs (2026-12-28, DayZDiag 1.30.164484): with the damage macro that the guide advised for weapons,
  `weapons_damage_generic_mc`, a weapon at 40 % of health can look new in first person (its wear was drawn in 2 of 8 tries), and vanilla weapons that
  use it do the same. `references/weapon-texturing.md` says which maps do show (`generic_worn_mc` at 4 × 4, 8 of 8), what brings the wear up, how to
  check it and what is still not explained. `rvmat_template.py` and `pbr_to_dayz.py` now write `generic_worn_mc` in `_damage` by default; `--overlay` in
  the first and `damage_overlay` in the second still choose another one.
- `dayz-texture-pipeline`, corrected by photographs: the interface draws an image with the numbers of the file, so UI textures need no curve (the guide supposed that it took linear data), and an
  `.edds` written by hand is drawn if it carries the `ENF1` mark; `healthLevels[]` looks for the material written in the `.p3d`, not for the one that `hiddenSelectionsMaterials[]` puts over it; and the
  layer projected from above follows the world, not the object.
- `dayz-texture-pipeline`, corrections (2026-12-27): the alpha of a `_nohq` holds 255 − X, not X. The skeleton of a `Multi` material uses `_dtsmdi` in stages
  5 to 8, as vanilla does, instead of `_smdi`. The checklist no longer asks every `Multi` mask to read `tex1` (vanilla vehicles read `tex`), nor
  every map of an `.emat` to be a Resource ID. The `Multi` guide of `dayz-model-pipeline` says now what the shader cannot do.
- `dayz-texture-pipeline` and `dayz-vehicles`: `Stage8` of `Super` is the emissive map, in 85 vanilla materials. The vehicle guide gave it to `SuperExt` and
  advised to skip it, and the texture guide said that lighting only part of a surface needed a separate selection.
- `dayz-mod-workflow`: E04, E05 and E10 of the error catalog are withdrawn. They called errors the `AS` tag of a Stage4
  color, alpha 1 in the Stage2 `DT` color and alpha 0 in `forcedDiffuse[]`, which is what most vanilla `Super` materials
  have. Section 4.6 and the checklist in `knowledge/vault-notes` say so too. Counted over the extracted game data
  (2026-12-26), not compared in game.
- `dayz-texture-pipeline`: the findings of `rvmat_lint.py` about a texture point at its line when the opening brace is on a
  line of its own, as in vanilla materials. They pointed one line above.
- `dayz-mcp-verify`, `dayz-vehicles`, `dayz-motorbikes`, `dayz-clothing`, the README and `compatibility-matrix.md`: limits
  of the bridge that later dayz-mcp releases removed now say since which release and with which tool (2026-12-26).
  `dayz-ui-development` no longer says that a ScriptView cannot be clicked: that was a name collision.
  Continuous actions can be held since 1.4, a motorbike can be driven after 1.6, and a player who took the client seat
  can get out; dayz-mcp measured those three in its own runs. `object_delete` refuses a vehicle with the client seated
  since 1.5, so the teardown of the vehicle stand changes. Also `restore_gameplay`, `vehicle_door`, `inventory_move`,
  `loadout_apply`, `object_set_health`, `server_adminlog` and the vehicle gaps that 1.5 closed. The dated measurements
  stay. Nothing was run in the game for this change.
- `dayz-mcp-verify`, `dayz-vehicles`, `dayz-motorbikes`, `dayz-test-ingame`, the README and the bridge note: the instructions
  use the tool names of the dayz-mcp builds after release 1.6, which folded its duplicate tools into others (2026-12-25).
  Release 1.6 still has the old names, so `dayz-mcp-verify` has a table that maps one to the other. The names were read in
  the source of both builds and not exercised in the game. Also corrected: `vehicle_enter` needs a `uid` for the server
  seat, the get-in step of `dayz-motorbikes` runs the player's action and not the MCP seat, which skips it, and the
  CivilianSedan figures of `dayz-vehicles` say that they were almost certainly measured on 1.29.
- `dayz-motorbikes`: `references/config-contract.md` no longer copies the `config.cpp` of the vanilla motorbikes, and
  `references/vanilla-p3d-anatomy.md` no longer lists the whole contents of their models (2026-12-27). Both are now
  tables of names, values on the two bikes, lines and who reads each, with the way to read the source in your own copy
  of the game. They were read again on 1.30.164484, and that corrected the skill: `geotohide` holds the lower boxes of
  the body and not the kickstand; neither vanilla bike has the `ptcEnginePos` point; no animation of their models uses
  the sources `damper_1`, `damper_2`, `HideDestroyed_*` and `AnimHitWheel_*`; `crewDriver` and `crewCoDriver` are
  bones, not Memory points; and `GUIInventoryAttachmentsProps` goes next to `DamageSystem`. Nothing was run in the
  game for this change.
- `dayz-vehicles`, `references/binarize-vertex-budget.md`, and `dayz-pbo-build`: the binarize stall is not about the drive.
  Timed on 2026-12-24 with binarize.exe of DayZ Tools 1.30.164484, one 6.8 KB MLOD in a folder under `P:\temp`: without
  `-addon` it had written nothing after 100 s, and with `-addon=<source folder>` it ended in 5 s with exit code 0. The note
  that a source under `P:\` was not timed is gone.
- Two old statements of the pack were wrong, and four facts came with the correction (2026-12-25), in `dayz-vehicles`
  (`SKILL.md`, `references/gunner-shoot-from-vehicle.md`, `references/get-in-actions-and-proxy-pose.md`), `dayz-model-pipeline`,
  `dayz-pbo-build` and `tools/dayz-odol-strict`:
  - The section `special` field of an ODOL does not decide whether a section is drawn: in a census of 1,548 ODOL v56
    models (83 packages, 4,296 visual levels with a textured section) the `0x20000` bit goes with the levels that have an
    alpha section (`0x100`), no section carries `0x100` without it, and procedural face textures are common on visible
    faces (1,426 sections). The table that called `0x0000C000` never drawn, the rule that a new drawn face needs a real
    `.paa` file and the `0x20000` bit of the geometry gate are gone; what is left to prove that new geometry is drawn is
    to see it in the game.
  - An ODOL reader can open a model with no error and still give wrong skin weights: in its LZO1X long match the standard
    distance adds 16,384 bytes, and without them 1,860,304 of 6,709,721 v54 and 723,158 of 2,790,955 v56 skin-weight
    records are impossible (0 with the standard distance); what `tools/dayz-odol-strict inspect` prints does not depend
    on it.
  - What cuts the grass is a face in the Roadway level: in the seven clutter-cutters of the game, read from the installed
    files, the only level with faces is Roadway, one or two faces; `GardenPlot` spawns one.
  - A gunner in a real crew seat with a gun of the vehicle: the view goes to one end and stays there because
    `UpdateUDAngleUnlocked` resets the up-down angle to the aim on foot when `pAngleAdd` is non-zero (every frame
    once the aim lies outside the seat's look limits), the body looks with a look angle of its own that only
    `SetLookLimits` moves, the server must not animate the gun the gunner moves, the gun is drawn one frame late, and a
    seat deeper than 2 m is never offered until `m_ConditionTarget` is wrapped. Seen in the game on 2026-12-25: the gun
    followed the view from -30 to 12 degrees in both guns.
  - The two claims that stopped short, `CLAIM-VEH-SEAT-PICK-VIEWGEO-130` and `CLAIM-ODOL-V56-READER`, now cover their
    whole text.
- Vanilla line numbers moved to stable DayZ 1.30.164484 (2026-12-25). That build changed one of the
  3,079 script files of 1.30.164423, `3_game/http/restapi.c`, which gains two
  `[Obsolete("1.30: To be removed in 1.31")]` lines above `RestContext.FILE` and `RestContext.FILE_now`;
  no script file was added or removed and `scripts\config.cpp` stayed the same. Its data PBOs,
  models and terrain were not compared. The citations of `restapi.c` in `dayz-test-ingame`
  (`references/session-findings.md`) and `dayz-physics-engine` moved to their 1.30.164484 lines;
  the `dayz-physics-engine` header now names that build, as do
  `_shared/dayz-conventions.md` §Vanilla line numbers: which build, `compatibility-matrix.md`,
  `product-spec.md` and the validator README. `dayz-enforce-script-reference`
  (`references/networking.md`) notes that `RestContext.FILE` and `RestContext.FILE_now` are
  obsolete there and that `GET` and `POST` carry no such mark.
- DayZ-MCP 2.0 in the README, `.mcp.example.json` and `knowledge/dayz-mcp-bridge-protocol.md`: its mod comes from the Steam
  Workshop item and the Python half is a wheel of the v2.0 GitHub release, so a normal install needs no clone and no compiler;
  a clone stays for those who develop DayZ-MCP itself. `dayz-mcp setup` registers Claude Code and Codex, whichever it finds,
  and one of them has to be installed: without either, `setup --json` stops with `installer_cli_missing` and prints no
  `stdio_entry`. That entry is the wiring of `.mcp.example.json` for other MCP clients. `dayz-mcp-verify` now names the
  keyfile of both install shapes: `%LOCALAPPDATA%\DayZ_MCP\dayz_mcp.key` of the 2.0 setup and `tools\.dayz_mcp.key` of a
  clone.
- `packctl validate` finds fenced blocks by one rule in all its checks: a fence is closed only by a bare run of its own
  character, at least as long as the opening one. Before, any line that began with three backticks closed the block, so
  a block that shows another one was read inside out. `lfpg-recipes.md` of `dayz-model-pipeline` had one with equal
  marks, and GitHub showed the end of that file as code; its outer fence has four backticks now.

## [2.0.0] - 2026-12-23

The pack installs as one skill, `dayz`, from a ZIP or with `packctl install`; 13 skills gained the
`dayz-` prefix. Most of what is new for users comes from @bzed: the single skill (#228), Linux and
Proton support (#161), `dayz-mod-dev` and the Linux test harness (#183), `dayzmake` 3.1.0 (#195) and
`dayzmake mcp` (#196), and the reports behind the skill names (#214) and routing hints (#215). Also
new: the skills `dayz-server-performance` and `dayz-playersdb`, the tool `dayz-auto-remesh`, more
script validator rules, texture, animation and Workshop references, and the vanilla citations moved
to DayZ 1.30.164423 stable. Coming from v1.7.0 or older, remove the pack's old skill folders first.

### Skill maintenance

- Fixed `ES-MODDED-ENGINE-CLASS` for `EntityAI`, `DayZCreatureAI` and `DamageSystem`. The Enforce reference now explains the two compiler messages and lists tested alternatives for items, infected and animals.
- Verified ground placement for six vanilla containers and wrecks on a dedicated DayZDiag server. The guide separates the vertical model offset from the placement flags.
- Added diagnostic controls for scripted motion, inventory identity, save recovery, input bindings, server capacity and loading screens. Reconciled local observations about mission loading and preview widget bindings.
- Added comparisons for GLB import, material colour, seam overlap and camera handedness. Documented how to separate historical observations from tests on a new build.
- Corrected the installation route for the existing `dayz-playersdb` skill. All five shipped files now follow the same route as the other domain skills.

### Added

- `packctl install` (`packctl/install.py`, `packctl/router_template.md`) and `validate_router`
  in `packctl/validation.py`: the pack now installs as one routed skill instead of 47 top-level
  skills plus a `_shared` folder that sat among them like a skill. `python -m packctl install --target DIR
  [--root .] [--name dayz] [--force] [--dry-run]` builds `<DIR>/dayz/` with a generated
  `SKILL.md` (the only description Claude sees: front-matter `name: dayz`, a trigger
  description under 1024 characters, usage rules, the four rules, and the full description of
  every `skills/dayz-*` playbook, sorted) plus `_shared/` and every `dayz-*/` folder copied
  as-is, so `../_shared/` and `../dayz-mod-dev/` links keep resolving. Claude Code does not
  discover `SKILL.md` files nested in another skill folder, so the playbooks stay out of the
  listing until the router points at them. `__pycache__`, `*.pyc` and the maintainer-only
  `tests/` folders are not copied. A `.dayz-pack-bundle.json` marker (source commit, skill
  list) lets a reinstall replace a previous bundle (built in a sibling temp folder, then
  swapped); a `<name>` folder without the marker is refused unless `--force`. After the
  install the target is scanned for folders of the old shape (any `dayz-*` name, `_shared`,
  the pre-#214 unprefixed names) and they are listed in a warning, never deleted.
  `packctl bundle --output FILE.zip [--root .] [--name dayz]` writes the same tree as a
  reproducible ZIP (one top-level `dayz/` folder, sorted members, fixed 1980 timestamps, stored,
  mode 0644 or 0755 where git records the executable bit, LF as committed, forward slashes) with
  a timestamp-free marker (source commit, skill list), so an unzipped bundle is replaced by a
  later `packctl install` without `--force`; two runs from one commit are byte-identical (test),
  and a dirty tree is refused as in `packctl build`. Releases attach `dayz-skill-<version>.zip`
  from this command; `packctl build` is unchanged and does not emit it, so the release archive
  and the gate's reproducibility check are untouched. `packctl install --link` (developer mode)
  writes the router and marker as real files and `_shared`/`dayz-*` as absolute symlinks into
  `skills/`; replacing a linked bundle unlinks the symlinks and never descends into the repo
  (tested); a symlink failure (Windows without Developer Mode) stops with a message suggesting
  the copy install. A failed swap of the old/new bundle (open handles, antivirus, a running
  Claude Code on Windows) rolls back and the CLI prints "close Claude Code ... and retry" with
  exit 1 and no traceback. Docs (README section 2, AGENTS.md, GETTING-STARTED.md, CLAUDE.md)
  list unzip, checkout and `--link` installs; unzip, install, reinstall, a locked folder and a
  foreign folder were run on Windows 11 (2026-12-23); Codex CLI 0.170.0 lists the nested
  playbooks one by one, so the bundle saves it nothing, and other hosts were not checked. An existing folder counts as ours only when it is a real folder whose
  marker is a regular file that names this installer and this bundle, checked again on what the
  swap moved aside; a link or junction is replaced only with `--force`, and only the link is
  removed. The marker records the SHA-256 of every file, and a reinstall refuses, naming them, when
  files were added or changed inside the bundle; `--force` discards them. The ZIP packs the committed files, so ignored files and local CRLF stay out. The
  repository layout under `skills/` is unchanged. The new `router` check in `packctl
  validate` reports `SKILL-ROUTER-RENDER`, `SKILL-ROUTER-DESCRIPTION` (empty or over 1024
  characters), `SKILL-ROUTER-MISSING-SKILL` (every `skills/dayz-*` folder, with or without a
  `SKILL.md`) and `SKILL-ROUTER-DEAD-REFERENCE` (a playbook the template names that does not
  exist); front-matter values that go on over several lines are measured whole; tests in `tests/packctl/test_install.py`.
  Skill-mounted live evals (`packctl/live_evals.py`) now mount the same bundle
  (`.claude/skills/dayz/` via `build_bundle`, so `../_shared/` links resolve);
  `skill_under_test` must exist in it, and `.claude/skills/dayz/...` citations resolve against
  the mounted tree. The baseline arm still mounts nothing.
- `dayz-animation-pipeline`: `references/anm-direct-set6.md`, the first route in the skill that writes and
  reads a survivor `.anm` directly, through the third-party DayZ Animation Studio 0.9.5 kit (MIT, cited, not
  vendored): event-free clips only for writing, any survivor clip with its `EVNT` events for reading. Its
  example emote measured in game on DayZDiag 1.30.164484 (2026-12-16): head turn 36.9 deg at 1.04 s, done at
  2.08 s, against the kit's published 36.4 deg and 2.06 s; owner client only. Routing row and two pointers in
  `SKILL.md`.
- `dayz-server-performance`: dedicated server performance for many players: frame-time telemetry
  design (`GetTickTime` delta, fixed histogram, P50/P95/P99, frames over 50/100 ms), `EnProfiler`
  developer/diag-only limit, the 1.30 `maxPlayers` clamp to 127 and 128-entry engine arrays, vanilla
  script hot spots, a 155-measure optimization catalog with default-on and behavior-changing sets,
  `super` compatibility risk, discarded ideas, compile pitfalls measured on retail DayZServer
  1.30.164.446, and a fair A/B method.
- `dayz-enforce-script-reference`: `pitfalls-advanced.md` gains "Optional cross-mod integration: call
  the other mod, do not override it": an `#ifdef`-gated override of another mod's method broke the World
  compile when that method gained a parameter, and `dayz-script-validator` did not report it.

- `dayz-texture-pipeline`: a section on animating a texture by swapping `_co` frames from script, measured
  in game on an M4A1 reskin (2026-12-09): the swap, its cost, the motion amplitude that reads as motion, and
  `emmisive[]` washing the whole `_co` out by day. `dayz-enforce-script-reference`, `references/networking.md`:
  the shared clock that gives every client the same frame, one RPC request on the item itself, measured with
  one client; two clients were not measured.
- Lessons from the @Moon map mod (33 PBOs, no license or terms file, read offline on 2026-12-08), across 25
  skills, `_shared/` and `knowledge/` (78 files). The whole mod was reviewed file by file, every finding was
  checked against the Pack (grep counts re-run by a gate), and 346 proposals were integrated in place: new
  sections where a topic was missing, corrections to existing text where the mod showed it was incomplete,
  and five contradictions rewritten with what each side rests on (one that only rests on a mod comment stays
  a hypothesis to test in game). Seven new pages: four in `knowledge/` (CfgWorlds blocks, world lighting,
  navmesh format, road parts), `ppe-requester-lifecycle.md` in `dayz-environment-hazards`, and two sound
  references (CfgSound property table, vanilla bank replacement). Every added statement cites the mod
  as `(Moon: <pbo>/<path>:<line>)` in the Pack's own words, quoting at most three lines of it; no file of the
  mod is redistributed. After a cross-family review found wrong statements in a sample, every one of the 354
  added blocks was re-read against its cited line and, for engine claims, the vanilla scripts: 144 kept as
  written, 59 narrowed to what the mod shows, 149 corrected, 2 removed. A third review sample still found 7 of
  50 statements wrong, 6 of them in corrected blocks, so the 114 corrected blocks no review had looked at were
  taken out (seven pages with them); 238 blocks remain. All of it is `source_verified`; nothing was tested in
  game.
- `dayz-texture-pipeline`: `references/weapon-texturing.md`, a census of vanilla `DZ\weapons`, SNAFU Weapons
  (Workshop 2443122116, terms DPL-ND) and an A6 weapons pack, read offline on 2026-12-07. It covers map formats
  and `SWIZ` tags, `_co` size by category, header (AVGC) medians and what AVGC means for swizzled maps (checked
  on 18 decoded files), Stage4 to Stage7 practice (no vanilla firearm material uses a procedural Stage5),
  damage macros, selection and colour-variant patterns, lenses and script-driven reticles, model facts, and a
  `[DESIGN]` checklist for a new weapon pack. Both mods are cited by path and line; none of their files is
  redistributed. `optics-reticles.md` gains the vanilla script path of the 3D dot (`itemoptics.c:374-448`),
  which it had marked as unverified. `dayz-weapons` points to both pages. `dayz-pbo-reverse-engineering`
  records that `ExtractPbo -F` filters by file name only and exits 0 when a folder filter matches nothing.
  Thirteen claims, `offline_tested` or `source_verified`; nothing was tested in game.
- `dayz-texture-pipeline`: two new references (`texture-intake-and-export.md`, `optics-reticles.md`) and new
  sections in `config-and-damage.md`, `rvmat-cookbook.md`, `map-conventions.md`, `validation-checklist.md` and
  `multi-rvmat-section-texturing.md`, taken from a second pass over the DayZ Model Tools 1.37.2 add-on. Each
  added statement either cites the vanilla file that shows it (`P:\DZ\...:line`) or is marked as an unverified
  lead; where vanilla contradicts the add-on (damage macro tiling and family, fixed specular factors, emissive
  strength) the text says what vanilla shows. Eight new scripts with offline tests (`pbr_siblings.py`,
  `paa_convert.py`, `pbr_to_dayz.py`, `healthlevels.py`, `texture_relink.py`, `calm_normals.py`,
  `reticle_alpha.py`, `surface_preset.py`), three new `rvmat_lint.py` codes and `glass`/`glass_damage`/`--level`
  in `rvmat_template.py`. A fourth proposed lint code (damage Stage3 tiling) was dropped: it fired on 16 correct
  vanilla materials.

- `skills/<skill>/references/dayz-model-tools-harvest.md` for `dayz-animation-pipeline`, `dayz-clothing`, `dayz-doors`, `dayz-model-pipeline`, `dayz-p3d-inspector`, `dayz-pbo-build`, `dayz-texture-pipeline`, `dayz-vehicles`, `dayz-weapons` (with a
  `dayz-model-tools-harvest-2.md` continuation in `dayz-model-pipeline` and `dayz-clothing`): leads read
  from the third-party MIT Blender add-on "DayZ Model Tools" 1.37.2 (archive sha256 `ddbf6e2f7a55...`), each
  with an upstream `path:line` citation: templates, constants, thresholds and algorithms for textures and
  rvmats, P3D/LODs, weapons and optics, vehicles, clothing, items, buildings and packing. Marked
  `unverified`: nothing in them was checked by this pack against vanilla data or in game. Every item was
  audited against the cited add-on lines after two reviews found mismatches. The references quote short
  excerpts of the add-on (emitted text templates, config examples reconstructed from its emitters,
  constants and Python fragments of up to three lines), attributed in `THIRD_PARTY_NOTICES.md`; none of
  its modules is redistributed, and its bundled Bohemia-derived resources are described by schema with a
  few example values only. Each skill gets one pointer section.
- `skills/dayz-mod-workflow/SKILL.md`: a terrain-placed object hidden by script comes back on the
  client (project NexoTrain, DayZ 1.30, 2026-12-04). A hide done once at mission start does not
  last on the client: 115 listed wrecks had to be hidden again in one ride. Hide on the server and
  on every client, keep re-applying it near the camera, and test with a client that travels away
  and comes back. One `runtime_verified` claim (`CLAIM-WF-MAP-OBJECT-REHIDE-130`).
- `skills/dayz-ai-patterns/references/eai-freeze-bubble.md`: a measured prototype that freezes
  far Expansion eAI groups (2026-11-30, four DayZDiag runs): why `DisableSimulation` alone does
  not keep Expansion's scheduled update from calling a bot's targeting and FSM, route resume at
  the computed position, the fix for bots frozen while `Dormant`, and server frame time with 24
  far bots walking, frozen and removed.
  Three `runtime_verified` claims (`CLAIM-EAI-FREEZE-RESUME-ROUTE`,
  `CLAIM-EAI-FREEZE-DORMANT-WAKE`, `CLAIM-EAI-FREEZE-FRAMETIME`) and one `source_verified` claim
  (`CLAIM-EAI-FREEZE-SIMDISABLED-STILL-TICKS`) in `sources/claims.json`.
  `references/eai-server-cost.md` now points to it instead of the untested design idea, and
  the skill's References list it.

- `skills/dayz-ai-patterns/references/eai-server-cost.md`: DayZDiag server FPS windows and
  sampled eAI group states from one run (2026-11-27), read against the `Dormant` entry guard of
  Expansion revision `8f75d554`. Two `runtime_verified` claims
  (`CLAIM-EAI-SERVER-COST-ACTIVE-VS-DORMANT`, `CLAIM-EAI-DORMANT-STATE-OBSERVED`) and one
  `source_verified` claim (`CLAIM-EAI-DORMANT-GUARD-WAYPOINTS`) in `sources/claims.json`, the
  Expansion scripts registered as a reference-only source, and a link from the skill's
  References.

- `tools/dayz-auto-remesh` (new): MIT runner and in-Blender driver for the external Smart Remesh 3.0.7 add-on (AUTO organic remesh, optional bake from the original), with a hard timeout that kills only its own Blender tree, a `result.json` schema, a PASS/FAIL gate and the 2026-11-28 revolver measurement (AUTO 5k: 9,996 tris, 100 % quads, p95 0.33 % of the bbox diagonal vs 0.935 % for the previous retopo). The add-on (GPL-3.0-or-later) and Instant Meshes (BSD-3-Clause) are external and not redistributed; `THIRD_PARTY_NOTICES.md` lists them. `skills/dayz-ai-3d-to-dayz` step 3 points at the tool.
- `tools/dayz-auto-remesh --backend open` (new): clean-room backend for users without the Smart Remesh add-on. `fetch-engine` downloads upstream Instant Meshes (BSD-3-Clause) with pinned per-platform ZIP hashes, then the tool cleans the mesh (weld, holes, optional voxel solid), calibrates face count and crease angle with a per-attempt timeout, transfers or creates UVs and bakes with Cycles. Same CLI, same `dayz-auto-remesh-result-v1` schema (additive fields) and the same gate; `--backend AUTO|STABLE|CLOTH` stays as a deprecated alias of `--backend smartremesh --sr-mode ...`. Revolver 5k: 9,812 tris, p95 0.284 % of the bbox diagonal vs 0.332 % for Smart Remesh AUTO. No add-on code and no binary is shipped.
- `knowledge/dzworldeditor-v0.5.0.md`: an **unverified** tool note on the
  external GPL-3.0 DZWorldEditor v0.5.0 map editor, cited from its public release
  notes only; no upstream files or claims were added and it is not a
  pack-shipped tool.
- `skills/dayz-mcp-verify/SKILL.md` and `skills/dayz-test-ingame/SKILL.md`: runs started outside the MCP take a turn in the shared box FIFO with `python -m dayz_mcp.box_turn run --purpose ... -- <command>` (dayz-mcp `39244a9`), with `status --json`, the exit codes (`75` no turn, `70` unreadable queue, `2` bad arguments, otherwise the command's own) and the 2026-11-28 measurement on the test PC. Claim ranges below the insertions moved and the three hashes in `sources/source-map.json` resealed.
- `skills/` and `packctl` (`validate_skills`) (#214): prefixed the 13 non-`dayz-` skill folders
  and names with `dayz-`, rewrote live references across skills, documentation, evals, tools,
  tests, `promotions/promotion-map.json`, `sources/source-map.json`, `sources/claims.json` and
  `sources/link-allowlist.json` by a one-off migration script (not shipped) (leaving historical
  receipts, adjudications, upstream locators and prior changelog entries intact), and added the
  `SKILL-NAME-PREFIX` check in `packctl/validation.py` with tests in
  `tests/packctl/test_validation.py` so every folder directly under `skills/` except `_shared`
  must start with `dayz-`:

  | Old skill name | New skill name |
  | --- | --- |
  | `3d-generation-harness` | `dayz-3d-generation-harness` |
  | `ai-3d-to-dayz` | `dayz-ai-3d-to-dayz` |
  | `ardy-motion-generation` | `dayz-ardy-motion-generation` |
  | `blender-animation` | `dayz-blender-animation` |
  | `blender-assembly` | `dayz-blender-assembly` |
  | `blender-visual-review` | `dayz-blender-visual-review` |
  | `enforce-script-reference` | `dayz-enforce-script-reference` |
  | `mixamo-retarget` | `dayz-mixamo-retarget` |
  | `rigorous-data-audit` | `dayz-rigorous-data-audit` |
  | `rip-vehicle-import` | `dayz-rip-vehicle-import` |
  | `systematic-debugging` | `dayz-systematic-debugging` |
  | `task-observer` | `dayz-task-observer` |
  | `uv-clean-atlas` | `dayz-uv-clean-atlas` |

- `packctl` (`validate_skills`) and skill descriptions (#215): fixed dangling routing hints in
  `skills/rigorous-data-audit/SKILL.md` (dropped `not output-discipline: pre-output-discipline`)
  and `skills/rip-vehicle-import/SKILL.md` (replaced unshipped source-game/engine names and
  dangling target with the canonical `rip-import` description), and added the
  `SKILL-ROUTING-HINT-DANGLING` check in `packctl/validation.py` with tests in
  `tests/packctl/test_validation.py` so every `Not ...: <skill>` routing hint resolves to a
  directory under `skills/`.

- `dayz-animation-pipeline` and `blender-animation`, documentation gaps closed from the agent
  run of 2026-11-25: `references/weapon-anim-blender-complete.md` §1.6 names the measured
  DayZATool option `--extract-mdl` (XOB→SEModel), not `--extract-model`; §1.2 states that the
  Pack does not ship the DayZAnimationTools plugin nor a verified URL of the maintained fork,
  and gives the background install in an isolated profile (`BLENDER_USER_RESOURCES`,
  `--addons DayzAnimationTools` or `addon_utils.enable(..., default_set=False)`), measured
  with Blender 5.3.0 portable; `blender-animation/references/dayz-handoff.md` points to it.
  `references/rig-bind-check.md` records the Rigify arm control (`upper_arm_parent.R`
  `IK_FK` 0 as delivered, 1 to drive `_DayZ_Character` with the FK control) and that the
  saved file reopened at 0.141 deg at frame 20 against 59.993 deg in the authoring session,
  with no cause established. `blender-animation/SKILL.md` notes that `bind_pose_check.py`
  and this skill's flow were run on Blender 5.3.0 on 2026-11-25. `CLAIM-ANIM-TXA-ADDON-ISOLATED-PROFILE`,
  `CLAIM-ANIM-BIND-RIGIFY-CONTROLS`.

- `dayz-animation-pipeline` `scripts/bind_pose_check.py`, `tests/test_bind_pose_check.py` and
  `references/rig-bind-check.md`: a Blender bind-pose check of an armature's rest locals (and, on a
  `jd` rig, its `Pelvis`/`EntityPosition`/`Collision` roots) against a DayZATool-extracted SEModel,
  computed in double precision, refusing a `--report` path that is an input. Measured on
  2026-11-18/19 on a third-party Rigify template: 144 compared, 32 over tolerance (maximum
  36.6195 deg / 0.2996 mm), with `Pelvis` 179.9999 deg and `EntityPosition` and `Collision` 120 deg
  off the JD rig in the roots; on the fixed copy 144 compared at 0.0313 deg / 0.009 mm. `SKILL.md`
  and `references/player-skeleton.md` point to it. `CLAIM-ANIM-BIND-EXPORT-ABSOLUTE`,
  `CLAIM-ANIM-BIND-DOUBLE-PRECISION`, `CLAIM-ANIM-BIND-TEMPLATE-32`, `CLAIM-ANIM-BIND-ROOT-TURN`,
  `CLAIM-ANIM-BIND-FIX-RESULT`, `CLAIM-ANIM-BIND-VISUAL-KEYING`.

- `dayz-weapons` W-MAG1 and W-MAG2, and a `dayz-pbo-build` rule 5 note (SP-535, the Mag6L31 6L31 magazine,
  2026-11-23). W-MAG1: an attached magazine is drawn with its own model at the weapon's magazine proxy, so a new
  magazine `.p3d` must sit in the vanilla magazine's frame; measure it with the side-silhouette IoU over the top
  5 cm and check it at the proxy in the engine frame. W-MAG2: compatibility is config only (`magazines[] +=` on the
  base class; the engine decides with the native `CanAttachMagazine`), and a script-spawned magazine is empty, so a
  test quick reload is refused until it is filled. Rule 5: the external ODOL reader does not parse the v56 ODOL a
  1.30 binarize writes; the material strings embedded in the ODOL are a provisional stand-in (INCONCLUSIVE:
  they do not replace the after-build control, and the negative control was not run). Three claims: two
  offline_tested and one source_verified.

- `dayz-test-ingame`: a session finding for the client crash when a mission ends under DayZ-MCP. On DayZDiag
  `1.30.164289.70`, the stack-resolved heap-corruption (`0xc0000374`) crash—from a 29-session sample matching
  first-frame `...f5fc`/`...f710` or `[RtlIsZeroMemory]` + `0xc0000374` at a `+0` to `+2` s whole-second delta from
  the bridge's shutdown—locates in the engine's RestApi worker thread; attributing the `00:37:57` `[CDPInitServer]`
  `...f5fc` AV to candidate RVA `0xa6f5fc` in that function remains an inference while the read-vs-write discrepancy
  is open (the log records an illegal read whereas `0xa6f5fc` writes to memory, and the logged `...f5fc` illegal write
  belongs to a separate crash excluded from the offset search; the same function also holds a candidate instruction at
  RVA `0xa6f710`, without a resolved `...f710` crash frame). Classifying a new crash requires pinning the binary and
  resolving the RVA or confirming the RestApi worker stack for both AV and `0xc0000374` (16-bit suffixes collide
  across functions within the same binary, and `0xc0000374` alone is generic heap corruption). DayZ-MCP bridge
  teardown (`RestContext.reset()` on the context shared by poll `GET` and result `POST`, tracked in a DayZ-MCP inbox
  ticket) is a suspected cause, not yet verified, so check client-side `RestApi` usage before ruling out the mod under
  test. Also how to resolve the function behind the analyzed DayZDiag `[CDPInitServer]` crash frames. Three claims:
  one runtime_verified and two source_verified.

- `enforce-script-reference`, rules 37e and 37f, and a second in-game case in rule 6. 37e: in BattleRoyale PR #56
  (DayZDiag 1.30, 2026-11-17), an identity unpossessed via `SelectPlayer(identity, null)` + `SelectSpectator` still
  had its last body queued for logout when `GetHive() && !authFailed && player.IsAlive()`; deleting that body while
  queued left the UID "already in game" until server restart in BattleRoyale PR #56. In vanilla source, once
  `m_LogoutPlayers.GetKey(i)` returns null on a tick, stable 1.30.164289 skips `DisconnectPlayer` at timer expiry
  (`UpdateLogoutPlayers` -> `PlayerDisconnected`), and
  Experimental 1.30.164393 passes null into `SendExitEmoteRequest` with no null guard while the timer is still running
  (or skips `DisconnectPlayer` via `PlayerDisconnected` once the timer has expired). Check `IsPlayerDisconnecting(body)`
  before deleting a player body; skipping the wait with vanilla's instant-logout call (`SendLogoutTime(body, 0)` +
  `PlayerDisconnected`) still runs `PlayerDisconnected`'s Hive `Save()`/`CharacterExit` and `HandleBody`. 37f: blocking
  a family of actions on other players inside a zone (force-feeding, restraints, head sack, gag, blood, defibrillator)
  gates a modded `ActionBase` across `Can`, `CanContinue`, and `AnimatedActionBase.OnAnimationEvent`, decided on the
  server by position rather than per-object `GetAllowDamage()`, with the caveat that those three hooks do not block
  effects applied in `OnEndServer` (for example, `ActionCollectBloodTarget` / `ActionCollectSampleTarget` initiating
  their replacement lambda after partial progress); in DayZDiag 1.30 on 2026-11-17 only the `Can` start gate was
  measured in game (head sack and force-feeding), while `CanContinue`, `AnimatedActionBase.OnAnimationEvent`, and
  `OnEndServer` were checked by reading vanilla source only (mid-action zone crossing untested in game). Rule 6: a
  boolean `return` split across lines passed the offline gates and three reviews, and only booting the server caught it
  (2026-11-17).
- `dayz-ui-development`, "Measured in-game on 2026-11-18": one `Widget.TranslateString` per expression (two in one
  expression drew only the second text; the shared-buffer cause stays a hypothesis, with the test that would settle it),
  and a child wholly outside its parent's rectangle is not drawn (clipping or culling, not established), which
  `dayz-layout-viewer` and HTML mock-ups do not model. The delivery checklist, the troubleshooting table, the offline
  preview step, `widget-api.md` and `layout-format.md` point to it. `dayz-test-ingame`: DayZ-MCP cannot press a
  `UAInput`, and the test-only hook that opens a key-bound panel when a file in the client profile appears or goes.
  Five claims, from the BattleRoyale leaderboard runs of 2026-11-18.
- `dayz-motorbikes`, "One-seat motorbikes on 1.30.164393 or later" and a preflight line: on DayZ 1.30.164393
  Experimental a bike whose `class Crew` has only `Driver` kills the client on its first frame on the bike when the
  player gets on from direction 1, because `MotorbikeScript.CrewShouldExit`, new in that build, calls the native
  `CrewMember` with the seat animation type. Two overrides in the script class fix it (measured in game on LFH2R
  and LFDucati); only `HasDirectionalInOutAction()` compiles on stable 1.30.164289, which has no `CrewShouldExit`.
- `skills/_shared/dayzmake-mcp.md`: `dayzmake mcp`, dayzmake's MCP server, as the one way an agent talks to
  dayzmake (script-API look-ups and the PBO, config, key, PAA and binarize commands), on Linux and Windows: why the
  server instead of the shell, how to tell that it is registered (tool-name prefixes) and that a running server can
  be older than the binary on `PATH`, registration (Claude Code scopes, the generic `stdio` shape), absolute paths
  because the server resolves paths against its own working directory, the 26 tools with their CLI commands and
  arguments as the v3.1.0 server lists them (`api_grep`, `api_config` and `extract` new in 3.1.0), and what stays
  on the CLI. Registration names the absolute path of the verified binary after a `--version` check instead of
  `dayzmake` on `PATH`, which can find an older build (review of #196). Measured by hand over stdin (v3.0.2 and
  v3.1.0) and through a Claude Code client; six claims. `.mcp.example.json` gains a `dayzmake` entry with that
  path.
- The skills route to it: `dayz-mod-dev` looks the script API up through dayzmake's `api_*` tools first (the local
  extracted tree stays for bodies and configs), `dayz-pbo-build`, `dayzmake-linux.md`, `dayz-pbo-reverse-engineering`,
  `enforce-script-reference`, `_shared/linux-proton.md` and the Linux notes of 14 domain skills name the tools;
  `AGENTS.md`, `TOOLS.md` and `README.md` §4 list dayzmake and its server.
- `dayz-pbo-build/references/dayzmake-linux.md`, "Get the right dayzmake": how to download a dayzmake release and
  verify it before installing (the release's GPG-signed `SHA256SUMS`, the pinned key fingerprint
  `6624 41B3 6A57 85AD 18FB  8667 DF75 3D99 D064 EB7E`, a throwaway keyring, and a status-line check that stops the
  script unless gpg succeeds with exactly one signature, a `GOODSIG` and a `VALIDSIG` of the release key and no
  `EXPSIG`/`EXPKEYSIG`/`REVKEYSIG`/`BADSIG`/`ERRSIG`, since gpg exits 0 and prints `VALIDSIG` for an expired or
  revoked key; every step, `mktemp` included, aborts on failure; the Windows route via Gpg4win), run against the
  `v3.1.0` release with negative controls (changed file, other key, a second signature, expired and revoked keys);
  and the list of security and file-handling fixes since 2.0.0 and of the functions and fixes of 3.1.0 that make
  3.1.0 the minimum.
- `dayz-pbo-build`, "On Windows: dayzmake beside AddonBuilder (not tested)": where the Windows build of dayzmake is
  useful next to AddonBuilder (`verify` as a stricter signature gate, `inspect`/`cat`/`derapify`, `preprocess`,
  safe `unpack`, `img2paa`, `api`, a headless `build`).

- `dayz-mod-dev`, a new skill: the entry point for mod development on DayZ 1.30 or later. It routes a mod task to the
  domain skills, carries the rules every mod task needs (look up every API, the version define, forward slashes,
  PBOs in `addons/`, load order following `requiredAddons`, no writes into Steam's directories, publishing is the
  user's call), the look-up order with the local API index (`_shared/scripts/dayz-api.py`), the 1.30 porting walk,
  CF and Expansion essentials, and the build, boot, verify and publish loop on Windows and Linux. Built from bzed's
  own `dayz-dev` sections (contributed under MIT) and Pack material. 33 DayZ skills link to it for the mod loop;
  `dayz-test-ingame` and `enforce-script-reference` gain triggers for local servers, API lookups, CF and load order.
  `AGENTS.md` names it as the entry point; README and `AGENTS.md` count 45 skills.

- From bzed's `dayz-dev` plugin (https://github.com/bzed/dayz-dev-plugin at `6112ac5`), the parts its author wrote,
  contributed to the Pack under MIT by the author (the plugin itself is GPL-3.0; its upstream DayZGhost material is not
  taken). Measured on Linux; the author re-tested the plugin on DayZ 1.30 stable.
  - `skills/_shared/scripts/`: `find-dayzserver.sh`, `make-server-tree.sh`, `free-ports.sh` (a private server tree,
    random free ports), `dayz-client-headless.sh`, `dayz-client-test.sh` (the retail client headless under Proton, one
    command from start to report), `dayz-mod-pack.sh` (dayzmake keygen, build, check, Workshop upload hints),
    `extract-dayz-sources.sh`, `build-api-index.py`, `dayz-api.py` (a declarations index built locally; Bohemia's
    declarations are not shipped). Tests in `skills/_shared/tests/test_linux_helpers.py` on a fake Steam tree; the
    AutoTest build, sign and verify test runs where dayzmake is installed.
  - `dayz-test-ingame`: `references/linux-native-server.md` (server tree, ports, RCon seed, the CF storage wipe,
    listing servers by PID, the Game-module count and the deliberate-syntax-error probe, the space-padded
    `SCRIPT    (E)` tag), `references/linux-headless-client.md` (headless client, the "Client is missing a mod"
    kick, BattlEye, the Expansion spawn selector) and the self-reporting test mod `assets/autotest-mod/`. The
    "On Linux" section carries the one-line rules whose violation fails silently or misleadingly.
  - `dayz-pbo-build`: `references/dayzmake-linux.md` (dayzmake, `--proton-binarize`, v3 signatures byte-identical to
    DSSignFile, `meta.cpp`/`mod.cpp`/app id from 438 Workshop items, Workshop tags, the `workshop` uploader); a
    folder check that every PBO sits in `addons/`.
  - `dayz-mod-workflow`: `references/dayz-1-30-server-measured.md` (the `DAYZ_1_30` define, DZEXP-134 `FindFile`
    and removing its workarounds, `$storage:` timing, `GetMissionFolderPath()` returning `""`, backslash `files[]`
    loading no scripts, the compile-failure segfault, `OnCEUpdate` never called, the `ERPCs` shift, the 1.30.164200
    changes with `#ifdef WORKBENCH` breaking DabsFramework 1.51, mod load order following `requiredAddons`, CF 1.5.9
    and the Expansion mod set). `enforce-script-reference` and `dayz-mod-workflow` say not to build a fix on a
    position in the `modded class` chain.
  - From the plugin's skill observations 1-5: the `addons/` rule and probe, load order, the CF wipe at the point of
    decision, `pkill`/`pgrep` not matching `enfMain`, one server at a time.
  - Notes that called these helpers "author-local, not distributed" now point at them.
- Server config, Central Economy files and API facts, verified on DayZ 1.30.164289 (Steam build 26220720): the vanilla
  scripts and configs, the server's mission files, native Linux server boots with a probe `init.c`, and CF `0763e7e` /
  Expansion-Scripts `14fd692`. New: `dayz-test-ingame` `references/server-and-mission-config.md`, `dayz-persistence`
  `references/central-economy-files.md`; additions to `enforce-script-reference` (`verified-api-catalog.md`,
  `networking.md`, `memory-management.md`, `config-cpp.md`), `dayz-weapons`, `dayz-aviation`, `dayz-ui-development`,
  `dayz-animation-pipeline`. Written without access to third-party text; facts that could not be verified, or held only
  before 1.30, were left out.
- `enforce-script-reference`: skip the null entries of an `EnumerateInventory` result before using them, as vanilla's
  five `LEVELORDER` loops do, and never pass one to a `notnull` parameter (SP-525, from dayz-mcp #410, where a null
  entry raised a VM exception in `HasInventoryJunctureItem` and silently changed a result).
- `enforce-script-reference`: before calling `RespawnPlayer()` from script, refuse on the client when the local player
  is alive, conscious and not restrained, and kill a living player first to give it a new body (SP-527, from dayz-mcp
  #408 and #416, where a script-triggered respawn of a living, conscious player reported success and did nothing).
- `dayz-script-validator`: `VANILLA-INDEX-TREE-MISMATCH` (WARN), for a run whose local
  `scripts/shared/vanilla_index.json` was not built from the vanilla tree being read. Four rules read the index
  (`ES-MEMBER-REDECLARE-BASE`, `ES-OVERRIDE-PARAM-NAME-MISMATCH`, `ES-METHOD-NAME-COLLIDES-VANILLA-CLASS`,
  `ES-OVERRIDE-OF-PLATFORM-GATED-METHOD`) and nothing said when it was of another build: on 2026-11-18 an index of
  1.30.164289 read with the 1.30.164393 tree gave five false `ES-MEMBER-REDECLARE-BASE` findings, and a 1.29 index
  had turned the vanilla control red on 1.30. The index records the count and the total bytes of the `.c` files of
  its tree; the tree being read is counted with the generator's own walk, and when either number differs the warning
  names the index, the tree it was built from, the tree being read and the command that rebuilds it.
  `info.vanilla_index` holds both pairs of numbers with `matches`. Without an index nothing is compared; an index
  with no vanilla tree, without the two numbers or with files it did not parse, and a tree that cannot be read, are
  a SKIP line that leaves the verdict as it was. The digest the index also records is not compared: measured that
  day on the 3 059 files of the 164393 tree, the count took 0.28 to 0.49 s and reading and hashing every file 1.66
  to 2.44 s, and inside six validator runs over a 114-file addon the comparison took 1.5 to 9.0 % of the run. A tree
  with the same count and bytes but other contents is therefore not told apart. `tests/test_script_validator.py`
  now sets a local index aside, as it does the vanilla tree: with one in the checkout, 24 of its tests would fail on
  this rule. See the README's "Which tree the vanilla index is".
- `dayz-script-validator`: with more than one vanilla tree on a PC, the index of each is kept beside the default one
  as `scripts/shared/vanilla_index.json.<name>`, and a run reads the one built from the tree it reads. Each run reads
  the default index from disk. When it is not known to be of that tree (a number differs, or it cannot be compared),
  the files beside it are tried in name order and the first whole index of the tree is read instead: the four rules
  that read the index judge with it, `info.vanilla_index.index` names it, `info.vanilla_index.compared` adds
  `tree_digest`, and the run has no `VANILLA-INDEX-TREE-MISMATCH`. Whole is as the generator writes it: the four
  tables the rules read, each an object, a `parsed_file_count` equal to its `file_count`, and its digests as 64
  lower-case hex digits. Of the tree is when its count and its bytes are the tree's and one of its digests is one
  of the tree's: two trees can share the count and the bytes (one identifier renamed to another of the same length
  is enough), and a file beside the default index taken on those two numbers would silence
  `VANILLA-INDEX-TREE-MISMATCH` and report a match. The digest is compared up to the capitals of the paths, as the
  comparison with the PBO takes them: `collect_c_files` matches `.c` regardless of case on POSIX as well as Windows,
  each file is read once for the tree's digest as spelt (checked in both POSIX and Windows path-part order for
  indexes written before `tree_digest_casefold_v1` when they recorded the same `.c` files and no two paths share
  the same lower-case spelling; on lower-case ties Windows `Path` sorting preserves directory traversal order) and
  with the paths casefolded, in the order of their casefolded parts, and the generator now also writes the second,
  as `tree_digest_casefold_v1` (the format of `tree_digest` does not change; on POSIX, a tree with upper-case `.C`
  files now includes them in its counts and `tree_digest`, so an older index of such a tree no longer matches until
  rebuilt). For a tree whose paths are lower-case ASCII the two are one, so an index written before from such a tree
  is read for a copy in other ASCII capitals too; a tree with two paths that casefold alike is compared as spelt only.
  A path UTF-8 cannot write or a file that cannot be read while hashing leaves the tree's digest uncompared. The tree
  is hashed only when a file beside the default index has its two numbers; the default index is still compared by the
  two numbers alone. When no file is of the tree, the default index is read and the index check returns its warning or
  SKIP line, as before (if `--game-root` or `DAYZ_GAME_ROOT` is also active, `compare_vanilla_build` opens matching
  `.c` files without catching `OSError`, so an unreadable file can abort the run before any warning, SKIP line or
  result is produced); the warning now also offers `--out` with such a name. Only the default file was read until now,
  so on 2026-11-18 three addons tested on DayZ 1.30.164393 Experimental, validated against that tree while the default
  index was of 1.30.164289, warned on every run and were judged with the stable build's members and signatures. With
  `vanilla_index.json.164393` beside the default index they are PASS against the Experimental tree and against the
  default one, and 164393's `targetconditionscomponents` folder gives none of the five false
  `ES-MEMBER-REDECLARE-BASE` findings. A path set with `set_index_path_for_tests` is the only file read, and without
  a default index that loads nothing beside it is read. `reset_index_cache()` also forgets a file read beside it, and
  `vanilla_control.py` reads the default index from disk before deciding to SKIP and suppresses local index loading
  during its validation run, so the control behaves as in a new process after a validation earlier in the same one
  (also with the default index moved away under another name in its folder) and does not read an index that appears
  after its initial check. On the owner's PC, against the 164393 tree, the choice took 1.50 to 2.53 s, hashing the
  tree included, and each of those runs took 1.1 to 3.0 s more than before, with other work running on the PC; a copy
  of that tree whose paths keep the PBO's capitals goes from WARN to PASS on the same `vanilla_index.json.164393`.
  Two limits are left as they are: only the outer form of the tables is checked, so a file beside the default index
  with the tree's digest and a damaged table inside is read; and a file added after `collect_c_files` is not seen
  during validation, while a file edited after being parsed during generation leaves the index with earlier tables
  and later digests. `tools/dayz-script-validator/.gitignore` ignores those files, which are derived from Bohemia's
  scripts like the default index. See the README's "Which tree the vanilla index is".
- `dayz-script-validator`: `ES-SCRIPT-ARGUMENT-DOWNCAST` (FAIL or WARN), the sibling of
  `ES-PROTO-ARGUMENT-DOWNCAST` for script methods: a name, or a member through a name, passed to a parameter of a
  script method (not a `proto`) when the parameter's class derives from the argument's declared class. DayZDiag
  1.30.164289 refused a mod's `SubtreeBornInInventory(rec.m_RefEnt)` (no receiver; `Object m_RefEnt`;
  `protected bool SubtreeBornInInventory(EntityAI root)`) with "Unsafe down-casting, use 'EntityAI.Cast' for safe
  down-casting", "Types 'Object' and 'EntityAI' are unrelated" and "Cannot convert 'Object' to 'EntityAI' for
  argument '0' to method 'SubtreeBornInInventory'", and the Mission module did not compile (pipeline inbox
  fb-20261122-205419-250d); with `EntityAI.Cast(rec.m_RefEnt)` in both calls the mod compiled, and the proto rule
  had said nothing. The measured pair (an `Object` where an `EntityAI` is taken) is FAIL, any other pair WARN.
  Judged in the three call forms (`recv.Method(`, `this.Method(`, `Method(` inside a class body, a `modded class`
  included) with the proto rule's machinery. Out of scope: global functions, and calls on the Man family (`Man`,
  `DayZPlayer`, `PlayerBase`), whose chain does not resolve because vanilla declares `class Man` with two headers
  under `#ifdef`.

### Changed

- `README.md`, `knowledge/vault-notes/` and `skills/` references: local links that did not resolve
  inside the repository are plain text, with the wording they carried kept. That covers every private
  `skills-drafts/`, `30_Sessions/`, `10_Projects/`, runbook, transcript and Obsidian wikilink pointer;
  links between notes that ship here still use Obsidian `[[wikilink]]` syntax and resolve.
  `sources/link-allowlist.json` is empty: no exception is needed. The README also states a minimum
  requirements section (what works with nothing installed, what needs Python, DayZ Tools/AddonBuilder,
  Blender, DayZDiag or Windows/PowerShell, and what the `P:\` and `<Mod>_dev\tools\` assumptions change),
  and drops the name of a folder from one machine from the licence paragraph.
- `packctl validate`: two checks on the prose. `PLAYBOOK-COUNT-MISMATCH` compares the `skills/` table
  row and every explicit prose total ("the pack ships N playbooks", "...: N domain playbooks") outside
  `CHANGELOG.md` with the direct child folders of `skills/` that contain a `SKILL.md` (45 today,
  `_shared/` excluded); `WIKILINK-BROKEN` treats an Obsidian wikilink as a local link and requires
  its note to ship in the pack, with the existing allowlist still usable for a justified exception.
  A path-qualified wikilink must match that path; only a bare name resolves by name. Tests cover
  resolving, broken, aliased/heading, table-escaped, path, `./`, in-code, fenced and allowlisted cases.
  The new count check found `.github/copilot-instructions.md` still saying 42; it now says 45.
  `sources/source-map.json` reseals the changed files.

### Fixed

- `dayz-script-validator`: two tests of `TestVanillaIndexTree` failed on POSIX. Their helper counted the tree's
  files with `rglob("*.c")`, which there leaves out the fixture's `FX_UPPER.C`, while `collect_c_files` counts `.c`
  in any capitals on POSIX and Windows. The helper now counts as `collect_c_files` does; the validator is unchanged.
  CI leaves `tools/<tool>/tests` to the publish gate, so the failures showed only when the suite ran on POSIX.

- `dayz-script-validator`: a default `vanilla_index.json` whose four tables are not the objects the generator writes
  is no index, as one that is not JSON: the run uses the curated tables and compares nothing. Only a file beside it
  was checked so, and with `"base_members": null` (or a list) `base_member_set` raised `AttributeError` and stopped
  the run; a pinned index (`set_index_path_for_tests`) is read through the same check. A file named
  `vanilla_index.json.`, with nothing after the dot (in any capitals), is not read beside the default index: it
  came first in name order. The rest is what PR #212 left open from its reviews, in text, provenance and tests: the
  README says what `info.vanilla_index.compared` holds; that a default index taken on its two numbers keeps every
  file beside it from being tried; that an older index of a tree in capitals is read for that spelling only when the
  capitals are ASCII (a small Cherokee letter casefolds to its capital); that the comparison with the PBO does not
  see a `.C` file on POSIX, a limit left as it is; and where `os.scandir` is used now. `sources/claims.json`
  registers `CLAIM-DSV-VANILLA-INDEX-COMPARED` and `CLAIM-DSV-VANILLA-INDEX-CASEFOLD-DIGEST` and gives
  `CLAIM-DSV-VANILLA-INDEX-BESIDE-OUT` the file name, the command and today's evidence lines. The test of the name
  order lists the folder backwards, so it fails without `sorted`, and the control's test fails when the control
  opens an index that appears after its check; both passed with those mutations before. `sources/source-map.json`
  says two limits where the README and this file list two, no longer names the folder of the owner's copy of the
  1.30.164393 tree, which the README does not name, and records the ten rounds and the paired runs of 2026-11-19
  behind the README's timings and this file's "1.1 to 3.0 s more". Left as limits, as the README says: a default
  index of another tree with the tree's count and bytes is read even when a file beside it is of the tree, and only
  the outer form of the tables is checked.
- `dayz-script-validator`: `build_vanilla_index.py` takes `tree_digest` and `tree_digest_casefold_v1` from one read of
  each file, with one call of `shared/vanilla_index_tree.tree_digests`, as the choice of the index does. It read each
  file twice, once for each digest, so a file that changed between the two reads gave an index whose casefolded digest
  was of the changed tree and whose tables and `tree_digest` were of the tree it had parsed, and that index was read for
  the changed tree. `tree_digest()`, which the vanilla control also uses, does not change: on a tree that does not
  change while it runs, the generator writes the same document as before, byte for byte (the 1.30.164423 and
  1.30.164289 trees and three synthetic ones), and a path that UTF-8 cannot write stops it with the same
  `UnicodeEncodeError`. A new test, with `strasse.c` and `straße.c`, two files whose paths only casefold alike, fails
  when `casefold()` becomes `lower()` in `tree_digests`; every test passed with that change before. Both are findings
  of the third review of PR #204 that PR #212 left open.
- `skills/dayz-test-ingame/SKILL.md`: a Windows dedicated server opens its UDP port before its scripts finish loading, so
  "ready" is the `Module: Mission; loaded` line of that start's script log, with no `[Server] :: termination in:` in its RPT
  and the process alive later, and a client waits for `Player connect enabled`. The skill no longer says that the retail server
  hangs with `-filePatching` on Windows or never loads the mission there (1.30.164423 loads the mission with that flag, with
  and without mods; the native Linux server is the one that hangs), nor that it is always outside the managed lifecycle: dayz-mcp `5f68ae92` starts it with
  `server_executable="retail"`. It also names `no_bridge`, `storage_policy="keep"` and the audit row of a storage rotation.
  `skills/_shared/dayz-conventions.md` and `knowledge/DAYZ_INFRA.md` follow on the retail server and `-filePatching`.
  Four `runtime_verified` claims back it (`CLAIM-TEST-WIN-SERVER-READY-130`, `CLAIM-TEST-WIN-RETAIL-FILEPATCHING-130`,
  `CLAIM-TEST-RETAIL-SERVER-MANAGED-130` and `CLAIM-TEST-STORAGE-KEEP-130` in `sources/claims.json`).
- `skills/dayz-enforce-script-reference/references/verified-api-catalog.md`: `EnScript.GetClassVar` returns `0`
  whether it reads a member or the name misses (measured on DayZDiag 1.30.164423.89). Reading a member by name
  now goes through the index on `inst.Type()` and `typename.GetVariableValue`. SP-175 no longer says both calls
  return `1` and withdraws the `SetClassVar == 1` condition until that return is measured. Two `runtime_verified`
  claims back it (`CLAIM-ENF-GETCLASSVAR-RETURN-130` and `CLAIM-ENF-GETVARIABLEVALUE-RETURN-130` in
  `sources/claims.json`).
- `dayz-terrain-builder-runner`, tests: `test_save_loop_counts_a_changed_file_without_focus_or_dialog` no longer
  depends on the system clock. `save_loop` counts a save when the `st_mtime_ns` of the `.tv4p` changes; the test
  wrote the file and its fake `PostMessageW` wrote it again about 1.5 ms later, and two writes within one tick of
  the system clock leave the same `st_mtime_ns`, so the test failed whenever both fell in one tick: 9 of 30 runs in
  one process with the clock mostly at 4 ms (Windows 11, 2026-11-19, when it also failed a `packctl gate` run) and
  0 of 200 with it at 1 ms. The fake now sets the file's modification time two seconds later with `os.utime`
  instead of writing again. `tbrunner.py` does not change.
- PR #188 follow-ups: `extract-dayz-sources.sh` reads the PBO prefix from the PBO's header bytes, so a prefix holding
  an LF or CR is refused instead of truncated (`dayzmake inspect` prints header values unescaped), and installs its
  lock cleanup right after taking the lock; `dayz-mod-pack.sh` splits `WORKSHOP_TAGS` as data, never glob-expanded
  against the current directory; `build-api-index.py` refuses `--mod ""` instead of writing the vanilla index; the
  `dayzmake verify` note in `dayzmake-linux.md` says what it compares (the trailer checksum as stored, not recomputed);
  `memory-management.md`, `server-and-mission-config.md` and `central-economy-files.md` get claims, and the CE counts
  are corrected (721 live `cfgspawnabletypes.xml` entries, all the rarer `lifetime` values). A test for each script
  fix, and the no-execution test of `.dayzmod` now looks for an absolute marker.
- `server-and-mission-config.md`: the `serverDZ.cfg` table drops its line numbers. Steam does not update that file
  (the depot marks it `UserConfig`), so a 2024 install keeps a copy without the `description` and `shardId` lines of
  newer ones, with most keys 2 to 4 lines higher up; find keys by name. Section 3 states what was checked: the
  members of the four stock `cfggameplay.json` files name script fields, except `disableColdAreaBuildingCheck` in
  Chernarus and Livonia (the field is `disableColdAreaPlacementCheck`, as Sakhal and Nasdara spell it); what the
  loader does with such a member was not tested. Two claims.
- `dayz-mod-dev`: the local API-index commands resolve `_shared/scripts` from the skill's own folder, so they work
  from an installed copy as well as from the Pack root, and the Linux build paragraph points at the same folder.
- Linux helper, `dayzmake` unpack, Linux managed-cycle provenance and `AutoTest` fixes: `dayz-proton.sh` `run_tool` now validates every console-tool argument before any prefix or temporary-file side effect, emits `setlocal DisableDelayedExpansion` and double-quotes every value with `bat_quote` (with parameterised `bat_validate` messages); Pack guidance and `dayz-proton.sh doctor` now require `dayzmake` >= `v2.0.0` (commit `f31056ae`, `src/pbo.rs` `safe_relative_path`/`crosses_symlink`) before running `dayzmake unpack` on third-party PBOs while retaining the `dayzmake inspect` fallback for older builds; Linux dayz-mcp managed-cycle notes now point at merged PR #411 on `main` (2026-11-14, replacing closed PR #353) while keeping the `linux-port` measurement provenance explicit; `AutoTestCases.c` and DayZ 1.30 script examples replace invalid `DT_*` damage constants with `DamageType.*` (`3_game/damagesystem.c:10-17`); `dayz-client-headless.sh` cleans up detached `sway` launches on `INT`/`TERM`/`HUP` before identity publication; `dayz-client-test.sh` splits `EXIT` and `INT`/`TERM` traps so signals run cleanup once and exit `130`/`143`; and `AutoTestServerItemSynced` checks `CreateInInventory` and binds `ClientCheck` to the created item's network id so a pre-existing `Chemlight_Red` cannot pass the test.
- PR #183 integration review fixes: the Linux helper scripts no longer write outside their target trees (PBO prefix/entry/row-count validation, status-checked enumeration and `dayzmake cat`, and exclusive `mktemp` staging/promotion in `extract-dayz-sources.sh` with a new `--force` flag; pre-`mkdir` `..` rejection, private `profiles/` and existing-symlink sanitization across `mpmissions/`, `keys/` and `battleye/` in `make-server-tree.sh`; state-path whitelist, sentinel physical-path capture, pre-launch validation, cancel-marker cleanup, verified sway identity and path-free `sway.conf`/`game.sh` in `dayz-client-headless.sh`; `.dayzmod` parsed as data with `KEY_NAME` environment fallback, `WORKSHOP_APP_ID` validation and shell quoting, `pipefail`-safe `find` scans, symlink/atomic-write protection and stale-key cleanup before `static/` private-key scan in `dayz-mod-pack.sh`; `--mod` and default-output symlink/containment validation in `build-api-index.py`; and a feasibility bound in `free-ports.sh`); the AutoTest runner binds results to the test player and restores its initial damage state; and the 1.30 migration citations, local-`ref` guidance, scope, Workbench-guard, CF-storage, module-count, `CCTWaterSurface`, `EffectAreaLoader`, `dayzmake verify` vs `DSCheckSignatures` v3 hash coverage, and executable claim registrations were corrected to their cited sources.
- `ref` keeps a class without a `Managed` ancestor alive too; a member field without `ref` is weak for both kinds
  and reads `NULL`; assigning `new` to a non-`ref` field does not compile ("not strong ref"); a two-object `ref` cycle
  is never destroyed (measured on 1.30.164289; `enforce-script-reference` `references/memory-management.md`,
  `_shared/enscript-style.md`).
- `RegisterNetSyncVariableFloat`'s last argument is the number of decimal digits, not bits
  (`3_Game/Entities/EntityAI.c:2853-2861`).
- `scope = 1` classes can be created by script (vanilla spawns `LargeTentClutterCutter` that way); three notes said
  "editor only".
- Expansion: `ExpansionVehicleBase` is an obsolete stub on `Transport`; current Expansion vehicles derive from `CarScript`.

- Linux (2026-11-13): bzed's armake2 fork is now dayzmake (https://github.com/bzed/dayzmake). Every
  Linux note names `dayzmake` >= 1.0.0, pinned to the `v1.0.0` release binary or
  `cargo install --git ... --tag v1.0.0` (the tag contains the measured `7dcb3cf` and `0a0ce3b`), and
  says why the fork is required: upstream armake2 is built for Arma, its V3 file hash omits `*.c` files
  (dayzmake v1.0.0 includes them) and it lacks the DayZ-only functions dayzmake keeps adding (listed in `_shared/linux-proton.md`).
  `dayz-proton.sh doctor` checks for dayzmake, falls back to a pre-rename `armake2` fork build and
  flags upstream armake2 or a pre-1.0 build; it no longer stops at the first Steam app that is not
  installed (`manifest` failed under `set -e`). The native `DayZServer` ignores absolute `-mod=` /
  `-servermod=` paths, the reverse of the Windows rule; `dayz-test-ingame`'s Linux notes and the
  guide's pitfalls say so.
- CI: a `linux` job (validation, `packctl` and skill tests off Windows) and tests for
  `skills/_shared/scripts/dayz-proton.sh`, which had none.
- Linux findings (2026-11-06): the pack-only managed `dayz_test_run` cycle was measured on the
  unmerged dayz-mcp `linux-port` branch (PR #353), not upstream main. Managed binarization with
  assets was not verified. A diag client only joins a diag server (`0x00020017`); an absolute
  `-mission` leaves the native server without `init.c`'s `main`; Steam's PID is `~/.steam/steam.pid`.
  Windows guidance is preserved; see the additive Linux qualifications in `dayz-test-ingame`.
- Linux support notes (2026-11-03), append-only: Windows instructions are unchanged.
  `skills/_shared/linux-proton.md` maps each Windows step to its Linux route (native dayzmake and
  `workshop` first, BI's tools under Proton where there is no native equivalent) and records what was
  measured: ImageToPAA, CfgConvert, the DS tools, AddonBuilder, binarize, TexView, Object Builder,
  Workbench and DayZDiag (client and `-server`) under Proton Hotfix / GE-Proton11-1, plus the
  cross-app quirk (DayZ 221100 and DayZ Tools 830640 get separate Wine prefixes: no shared `P:`, an
  empty game key, no install-script registry or VC++ runtime in a private prefix) and the pitfalls
  (one display per prefix, WoW64 for the 32-bit tools, the first .NET start, AddonBuilder's exit code).
  `skills/_shared/scripts/dayz-proton.sh` sets up private prefixes and runs the tools
  (`doctor`, `init`, `tool`, `gui`, `binarize`, `headless`). An `## On Linux` section was appended to
  30 skills that depend on a Windows-only step; `AGENTS.md` gains a routing row.
  `knowledge/linux-proton-findings-2026-11.md` holds the raw findings and the dayz-mcp port status.
  Not verified: Terrain Builder, Publisher, Workbench's editors, `-filePatching` under Proton, an ODOL
  made under Proton loaded in game.
- `knowledge/script-network-limits.md`: local DayZDiag 1.30.164289.70 string probe, corrected after review: ScriptRPC and ScriptInputUserData sizes, four admitted queue messages, RPC burst order and the probe's ACK.
  `CLAIM-NET-RPC-ASCII`, `CLAIM-NET-RPC-UTF8`, `CLAIM-NET-INPUT-ASCII`, `CLAIM-NET-INPUT-UTF8`, `CLAIM-NET-QUEUE`, `CLAIM-NET-ORDER`, `CLAIM-NET-ACK`, `CLAIM-NET-SCOPE`.

- `knowledge/vanilla-native-surface.md`: the `proto native` surface of build 119356: 2,758 declarations, 1,956 in `3_game`, 52 `owned`, 25 `static`; the official `owned` return-value semantics (`proto.c:14-16`) and the `static` call shape, including the `static proto native owned` caveat, and the `GetBoneMatrix` four-vector array signature. `CLAIM-NATIVE-SURFACE-COUNTS`, `CLAIM-NATIVE-SURFACE-DISTRIBUTION`, `CLAIM-NATIVE-SURFACE-BONE-MATRIX`, `CLAIM-NATIVE-SURFACE-MODIFIERS`, `CLAIM-NATIVE-SURFACE-LIMITS`.
- `knowledge/mission-lifecycle.md`: the build 119356 mission bootstrap order and `super` chain (`MissionBase` constructor, `MissionServer.OnInit/OnUpdate`, `MissionGameplay.OnInit/OnMissionStart`), the `DayZGame.OnRPC` -> `target.OnRPC` routing, and the real persistence hooks (135 `OnStoreSave`, 148 `OnStoreLoad`, no `RegisterPersistent`; the only `RegisterPersistent*` symbol is the local helper `RegisterPersistentObject` in `powergeneratorstatic.c`). `CLAIM-MISSION-BASE-CONSTRUCTOR`, `CLAIM-MISSION-SERVER-ONINIT`, `CLAIM-MISSION-SERVER-UPDATE`, `CLAIM-MISSION-GAMEPLAY-ONINIT`, `CLAIM-MISSION-GAMEPLAY-ONMISSIONSTART`, `CLAIM-MISSION-RPC-ROUTING`, `CLAIM-MISSION-PERSISTENCE-HOOKS`.
- `knowledge/workbench-scripting-api.md`: the build 119356 Workbench Enforce API map: the `#ifdef WORKBENCH` guard boundary, the exact `Workbench` entry points (`RunCmd`/`RunProcess`/`GetAbsolutePath`/`SearchResources`), the `WBModuleDef` surface and the `ResourceManager`/`ScriptEditor` modules, the `WorkbenchPlugin`/`ResourceManagerPlugin` events and `WorkbenchPluginAttribute`, `BuildResourceContext`, `WBProgressDialog`, `MetaFile` and `GeneratedResources`. `CLAIM-WORKBENCH-GUARD`, `CLAIM-WORKBENCH-ENTRYPOINTS`, `CLAIM-WORKBENCH-MODULES`, `CLAIM-WORKBENCH-PLUGINS`, `CLAIM-WORKBENCH-PROGRESS`, `CLAIM-WORKBENCH-METAFILE`, `CLAIM-WORKBENCH-GENERATED-RESOURCES`, `CLAIM-WORKBENCH-SEARCHRESOURCES`.
- `knowledge/scripted-entity-triggers.md`: the build 119356 `ScriptedEntity`/`TriggerEvents` API map: the `TriggerShape` collision setters and which are `proto native`, the validated `SetCollisionCylinderTwoWay` wrapper, `IsInventoryVisible()` returning false, the `Object.OnEnterTrigger`/`OnLeaveTrigger` callbacks on the entering object (and their `DIAG_DEVELOPER`-only `PlayerBase` counter), and the `TriggerEvents` invokers plus Begin/server-or-client/End dispatch order. Cross-references `dayz-underground` and `dayz-environment-hazards` instead of repeating their placed-area and hazard designs. `CLAIM-SCRIPTED-ENTITY-CLASS`, `CLAIM-SCRIPTED-ENTITY-SHAPES`, `CLAIM-SCRIPTED-ENTITY-TWOWAY`, `CLAIM-SCRIPTED-ENTITY-INVENTORY`, `CLAIM-OBJECT-TRIGGER-CALLBACKS`, `CLAIM-PLAYERBASE-TRIGGER-DIAG`, `CLAIM-TRIGGEREVENTS-CLASS`, `CLAIM-TRIGGEREVENTS-INVOKERS`, `CLAIM-TRIGGEREVENTS-DISPATCH`, `CLAIM-SCRIPTED-ENTITY-USAGE`.
- `knowledge/script-input-user-data.md`: the build 119356 player input channel — `ScriptInputUserData` (`3_game/gameplay.c:120-132`), the `CanStoreInputUserData()` guard and its vanilla check sites, the write/send path (mute, weapon and inventory packets), the engine-driven receive chain (`OnInputUserDataReceived` -> `OnInputUserDataProcess` -> `StoreInputUserData` -> `OnHandleStoredInputUserData`, with its client `Error`), the sibling `ScriptRemoteInputUserData`/`ScriptJunctureData` contexts, and the labelled inference separating it from `ScriptRPC` (cross-referenced to `enforce-script-reference` `references/networking.md`, not duplicated). `CLAIM-INPUT-USERDATA-CLASS`, `CLAIM-INPUT-USERDATA-GUARD`, `CLAIM-INPUT-USERDATA-SEND`, `CLAIM-INPUT-USERDATA-RECEIVE`, `CLAIM-INPUT-USERDATA-RELATED-CONTEXTS`, `CLAIM-INPUT-USERDATA-VS-SCRIPTRPC`.
- `knowledge/entity-component-system.md`: the declared Enfusion entity component
  system of build 119356, source-verified. `GenericEntity`, `GenericComponent` and
  `ScriptComponent` under the `COMPONENT_SYSTEM` guard, the insert/remove/delete and
  `EOn*`/`OnComponent*` lifecycle, the event-mask constructor caveat, and
  `BaseSoundComponent` as the vanilla example; no runtime behaviour claimed
  (`CLAIM-COMPONENT-GUARD`, `CLAIM-COMPONENT-GENERIC`, `CLAIM-COMPONENT-SCRIPT`,
  `CLAIM-COMPONENT-EVENTS`, `CLAIM-COMPONENT-INSERT`, `CLAIM-COMPONENT-REMOVE`,
  `CLAIM-COMPONENT-FIND`, `CLAIM-COMPONENT-TOUCH`, `CLAIM-COMPONENT-BASESOUND`).
- `knowledge/animal-territories.md`: the vanilla ChernarusPlus `cfgenvironment.xml` and `env/*_territories.xml` contract (DayZServer buildid 26220720): `<env><territories>` file registrations, `<territory type/name/behavior>` with `<file usable="stem"/>`, the animal `Herd` block with no agents against the `Ambient` `<agent>`/`<spawn>`/`<item>` entries, the `ZombieTest` `Herd` exception with agent-level `countMin`/`countMax` and `herdsCount`, the duplicate `hare_territories.xml` registration, wolf `Water`/`Rest`/`HuntingGround` and bear `Graze` zone files, the exact behavior names (`BlissBearGroupBeh`, not `DZBearGroupBeh`), the CE `types.xml` reference for the spawned classnames and a custom-map recipe. `CLAIM-ANIMAL-TERR-ENV-ROOT`, `CLAIM-ANIMAL-TERR-FILE-REGISTRATION`, `CLAIM-ANIMAL-TERR-TERRITORY-BINDING`, `CLAIM-ANIMAL-TERR-DUPLICATE-HARE`, `CLAIM-ANIMAL-TERR-HERD-ANIMAL-BLOCK`, `CLAIM-ANIMAL-TERR-HERD-VS-AMBIENT`, `CLAIM-ANIMAL-TERR-ZOMBIE-EXCEPTION`, `CLAIM-ANIMAL-TERR-AGENT-SPAWN`, `CLAIM-ANIMAL-TERR-AMBIENT-ITEMS`, `CLAIM-ANIMAL-TERR-ZOMBIE-ITEMS`, `CLAIM-ANIMAL-TERR-ZONE-STRUCTURE`, `CLAIM-ANIMAL-TERR-ZONE-WOLF`, `CLAIM-ANIMAL-TERR-ZONE-BEAR`, `CLAIM-ANIMAL-TERR-BEHAVIORS`, `CLAIM-ANIMAL-TERR-CE-TYPES`.

- `dayz-ui-lab`: `widget_ids.py` gives the widget IDs of a DayZ 1.30 layout variant. `derive` lists
  each widget's stored ID, the ID derived from its name and its ancestors' names
  (`CLAIM-UI-VARIANT-IDS-NAME-HASH-CHECK`) and whether the two match; `scan` counts them over a
  folder of layouts, and `collide` lists the IDs that two widgets of one layout share. Stdlib only,
  through the tool's parser. 17 tests on six new fixtures, among them the 26 vanilla IDs and the
  7 negative controls the derivation was checked on. On the 1.30.164200 vanilla layouts `scan`
  counts 1,438 stored IDs, 1,395 of them derived, and `collide` finds the two `top` siblings of
  `xbox/day_z_ingamemenu_xbox.layout`.

- `dayz-script-validator`: `ES-FORMULA-TOO-COMPLEX` (WARN), a statement that holds a string literal and
  joins 18 or more terms with binary `+` (pipeline inbox 7b9e/7ce1). Measured on DayZDiag 1.30.164289.70
  (DayZ 1.30.164289 stable) on the owner's PC on 2026-11-09, with one statement on one line in a mod's
  `4_World` script that alternates string literals with an `int` and a float's `ToString()`
  (`string s = "a" + i0 + " b" + f0.ToString() + ...`, the pattern of 7b9e's `Log(...)` line). 14 terms
  (the control, run 06624c45) compiled; 17, 18 and 20 ran on the server alone, one probe mod per run: 17
  compiled, and 18 and 20 failed with `Formula too complex` on the statement's line, then
  `Incompatible parameter 'i0'` there, then `Can't compile "World" script module!`. Other operand types
  and a statement over several lines are not measured, so the rule warns and its message says so. `++`,
  `+=` and a unary `+` join nothing and a `+` in a string or a comment is none; every binary `+` of the
  statement counts, one in parentheses or in a call's arguments too; a chain with no string literal is
  not judged; what never compiles is not read, and two branches of one block are not counted together.
  Fixtures under `tests/fixtures/formula_too_complex`: 18 and 20 terms WARN at line 6, the line the
  compiler named; 14 and 17 terms, 20 numbers, and the 20 terms split across two statements give
  nothing. `enforce-script-reference` `references/pitfalls-advanced.md`: item 4 of the compile-fail
  families gives the measured limit (`CLAIM-ENFORCE-FORMULA-TERMS-130`) and the SP-080 cascade section
  points to it; `CLAIM-ENFORCE-FORMULA-TOO-COMPLEX` covers the rule's header. The vanilla control on the
  owner's PC on 2026-11-10 found none on DayZ 1.30.164289 stable (3057 files).
- `dayz-script-validator` and `enforce-script-reference`: the `%` failure measured again (pipeline inbox
  d35a), on DayZDiag 1.30.164289.70 (DayZ 1.30.164289 stable) on the owner's PC on 2026-11-09, server
  only, one probe mod per run. In a mod's `4_World` script, `float x = (cell % 103) * 150 + 150 * 0.5;`
  and the ticket's `float x = (cell % SIDE) * STEP + STEP * 0.5;` (`static const float STEP`,
  `static const int SIDE`) each stopped the World module with `Unknown operator '%'` at its own line
  (`mcpprobed35ab.c,6`, `mcpprobed35ac.c,10`);
  `int col = cell % SIDE; float x = col * STEP; x = x + STEP * 0.5;` compiled and ran (run 06624c45).
  Both failing statements hold the literal `0.5`, so whether a `static const float` with no literal
  beside it fails is not isolated, and the ticket saw `Unknown operator ''` in a mission's `init.c`,
  which was not measured again. `ES-MODULO-FLOAT-CONTEXT` does not change; it gains fixtures under
  `tests/fixtures/modulo_float_context` (FAIL at the two lines the compiler named, no finding on the
  three statements that compiled), and its header comment gives the error lines.
  `references/pitfalls-advanced.md` gains a short `Unknown operator '%'` entry
  (`CLAIM-ENFORCE-MODULO-FLOAT-LITERAL-130`), `SKILL.md` item 13 points to it, and
  `CLAIM-ENF-MODULO-INT-ONLY` and `CLAIM-ENFORCE-MODULO-FLOAT-CONTEXT` record the measurement.
- `dayz-pbo-build` `references/workshop-publish.md`: publishing a signed mod to the DayZ Workshop,
  measured on 2026-11-12. Signing with DsUtils leaves the PBO's sha256 unchanged; the Publisher of
  DayZ Tools has no command-line version and, from its files (not run), publishes with the running
  Steam client's session; SteamCMD creates a hidden item from a `.vdf` with a cached login; and a
  SteamCMD login with the account the Steam client has signed in on the same machine logs that
  client off (`Session Replaced`), and the joins that other test runs on that machine tried while it
  was offline ended with kick 49. `SKILL.md` points to it. `CLAIM-WORKSHOP-SIGN-DSUTILS`,
  `CLAIM-WORKSHOP-PUBLISHER-FILES`, `CLAIM-WORKSHOP-STEAMCMD-LOGIN`,
  `CLAIM-WORKSHOP-STEAMCMD-CREATE`, `CLAIM-WORKSHOP-STEAMCMD-SESSION-REPLACED`.
- `knowledge/script-network-arrays.md`: local DayZDiag 1.30.164289.70 loopback probe, corrected after review: `array<int>` counts over ScriptRPC and ScriptInputUserData, and the probe's unconditional ACK.
  `CLAIM-NET-ARRAY-RPC`, `CLAIM-NET-ARRAY-INPUT`, `CLAIM-NET-ARRAY-ACK`, `CLAIM-NET-ARRAY-SCOPE`.
- `knowledge/script-network-array-types.md`: local loopback runtime probe on DayZDiag 1.30.164289.70 (DayZ Server appmanifest buildid 26220720): `ScriptRPC` read `array<int>` counts 512, 1024 and 2048 with matching checksums and 4096 with `values.Count()=4096` (checksum not logged); `ScriptInputUserData` accepted `array<int>` counts 40, 48, 64, 96 and 128 and rejected 140, 143, 144, 192, 255 and 256 at `Write` despite `CanStoreInputUserData()` true; `ScriptRPC` read `array<string>` counts 1, 16 and 64 of 16 characters and `ScriptInputUserData` read 1, 8 and 16 of 8 characters while 32 of 8 characters (256 bytes) failed `Write`; a manually built `array<array<int>>` read back `outer=4`, `inner=0`, while `array<ref array<int>>` preserved a 4x4 matrix with checksum 120 over both channels; the ACK carried sequence and count, not a content hash. `CLAIM-NET-ARRAY-TYPES-RPC`, `CLAIM-NET-ARRAY-TYPES-INPUT`, `CLAIM-NET-STRING-ARRAY-RPC`, `CLAIM-NET-STRING-ARRAY-INPUT`, `CLAIM-NET-NESTED-ARRAY`, `CLAIM-NET-NESTED-DECL`, `CLAIM-NET-ARRAY-TYPES-ACK`, `CLAIM-NET-ARRAY-TYPES-SCOPE`.

### Fixed

- Linux/Proton review fixes (2026-11-14) for the Linux support above:
  `dayz-proton.sh binarize` no longer interpolates user arguments into a `cmd.exe /c` string; it
  writes them double-quoted into a sandbox `Z:\run.bat` (`%` and trailing backslashes doubled,
  delayed expansion off) and refuses a double quote, CR, LF or an empty argument before any side
  effect (`CLAIM-DAYZ-PROTON-BINARIZE-BAT-SERIALIZATION`, batch serialization only). `headless stop`
  signals only a sway whose recorded `/proc` start time and full argv still match, then only that
  session's wineserver by pid:starttime pair (comm and start time re-checked before the signal;
  an empty recorded display signals no wineserver); a headless state path may only contain
  `A-Z a-z 0-9 / . _ -` (`start`/`stop`/`shot` check it as given and once resolved, before any
  side effect), `headless start` requires `setsid` (one launcher form, no `nohup`), refuses
  while a launcher or sway of the same state may still be running and touches nothing then
  (stale `sway.pid`/`sway.identity`/`sway.cancel` are removed with one stderr line only after
  no such process is alive), and succeeds only when the recorded pid is `sway` with the exact
  three-entry sway argv
  (a script named `sway` does not pass; `DAYZ_PROTON_START_WAIT_TENTHS`, default 50 tenths, checked
  again after the last sleep). After `start` returns, success or failure, either the recorded sway
  is tracked with a verified identity or no sway of that state is running: a failed start writes
  `sway.cancel` first (the launcher child checks it before and just after writing `sway.pid`),
  signals only its own launcher or that exact sway, waits five tenths of a second re-checking for
  a pid published in that window, and only then deletes its tracking; the marker stays after a
  failure and is removed by the next start only after it proved no launcher is alive, or by a
  successful one, so a wait of 0 fails cleanly
  without leaving a sway. The sway config path is passed to awk through its environment, not
  `awk -v`. `init` and the .NET warm-up stop only
  wineservers that were not running when they began, matching `WINEPREFIX` literally
  (`CLAIM-DAYZ-PROTON-HEADLESS-STOP-IDENTITY`). These stops reduce but do not eliminate the
  check-then-signal race, and real Proton, sway and `cmd.exe` were not run by the offline tests.
  `dayz-pbo-reverse-engineering` no longer recommends `dayzmake unpack --force` for third-party PBOs:
  dayzmake v1.0.0 has no containment check on entry names (`CLAIM-DAYZMAKE-UNPACK-NO-CONTAINMENT`),
  so an unchecked PBO is copied to a private folder, its names are checked, and only that copy is
  unpacked into a fresh empty directory. `dayzmake inspect` on models shows LODs, textures,
  materials, properties and selections only for an editable MLOD (`CLAIM-DAYZMAKE-INSPECT-ODOL-SCOPE`),
  and upstream armake2's `*.c` exclusion is stated for the V3 filehash (`CLAIM-ARMAKE2-V3-SIGN-OMITS-C`).
  The stale `--proton-binarize` version text and the `dayz-mod-pack.sh publish-hint` line in
  `dayz-pbo-build` are corrected, and the unclaimed author measurements in the Linux guide are
  labelled as such. New offline tests cover the `binarize` .bat and the headless/init stops.

### Changed

- Vanilla line numbers moved to stable DayZ 1.30.164423 (2026-12-05). Against 1.30.164289 that build changed
  96 of the 3,076 script files, all `.c` (72 in `4_world`, 16 in `3_game`, 8 in `5_mission`), added three and
  left `scripts\config.cpp` the same; its scripts are byte for byte those of Experimental 1.30.164393. In the
  skills, the `knowledge/` notes, `product-spec.md` and `compatibility-matrix.md`, 682 citations in 100 files
  whose cited lines 1.30.164423 keeps with the same text were moved to their new lines: each line pair was found
  by two independent diffs that agree, and each moved line was read in the new tree. A review found seven more
  that the first pass had left on their 1.30.164289 lines (parts of composite and short citations); they moved
  the same way, each line pair compared in the two trees. The file headers,
  `_shared/dayz-conventions.md` §Vanilla line numbers: which build, `compatibility-matrix.md` and
  `product-spec.md` now name 1.30.164423. Citations labelled with a build (1.29, 1.30.164200, 1.30.164289,
  1.30.164393), measurements, claim records in `sources/claims.json`, pinned blocks, `history/` and this
  changelog keep their lines. The citations whose cited code 1.30.164423 changed are a separate change.
- Vanilla line numbers, second part of the move to stable DayZ 1.30.164423 (2026-12-05): the 90 citations
  whose cited code 1.30.164423 changed were read against the new code. Where the claim still holds they
  point at the 1.30.164423 lines; where 1.30.164423 changed what they describe, the text says what changed
  and gives the old lines labelled 1.30.164289. What changed: vehicle contact damage is processed by the
  engine (`Transport.OnContact` only logs, `CheckContactCache` and `DamageCrew` are obsolete and uncalled,
  the tiers are getters and hooks) in `dayz-motorbikes`, `dayz-vehicles` and `dayz-physics-engine`; passive
  decay moved from `BoatScript` to `Transport` and covers motorbikes by default, cars at 0 (`dayz-vehicles`,
  `dayz-mod-workflow`); `Motorbike_01` crew contact coefficient 0.01, was 0.018; a fallen motorbike needs
  more than 10 instead of 2 to register a transport hit; headgear sun protection is `SunProtectionCoef` over
  `m_SunProtectionSlots` and no longer drops to "exposed" when other clothing is worn
  (`dayz-environment-hazards`, `dayz-characters`); the bottle head wash reduces eye irritation by 16, was
  1.6; the action cursor ray starts at the player's head distance (`dayz-mcp-verify`); the well check moved
  to `CCTLiquidFrameProbe` and `allowSeaLevelCursorFallback` has no effect (`dayz-model-pipeline`,
  `dayz-enforce-script-reference`); `CanBuildPartEx` takes a `ConstructionPartBuildData` and a ruined tool
  fails it, `ConstructionPart` holds insider and excluder box arrays, and the Object Spawner passes
  `objSpawner = true` (`dayz-basebuilding`). Also corrected: `DUST_BEHIND` sits at `ptcDustPos`, not
  `engine` (wrong on 1.30.164289 too). Seven citations keep their lines: five labelled 1.29, 1.30.164014 Exp
  or 1.30.164289, and two that cite the class `Motorbike_01_ColorBase` (`Motorbike_01.c:1-163` in both builds).
  Two `sources/claims.json` claims move one line down with their markers in `dayz-1-30-construction-rebuilding.md`.
- `dayz-script-validator`: the vanilla control is measured on DayZ 1.30.164423 stable (`DayZDiag_x64.exe`
  1.30.164.423, product version 1.30.164423.89). Its script tree is that of 1.30.164393 Experimental byte for byte
  (3060 files, digest `e99f99a9`); from 1.30.164289, 96 files change and 3 are new. On that tree the control failed
  on the tree's digest and on `ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN 263 > 260`. Full dumps of both trees with the same
  validator give the same 8 errors (rule, file and line) and 431 against 434 warnings: the 349 warnings of the files
  that do not change are identical line by line, the 82 of the changed files only move, and the three more are three
  new `#else` lines, each in an `#ifdef` or `#ifndef` block with a statement in both branches, which that rule
  reports as a pattern it does not analyse: `4_world/classes/constructionbase.c:1034` (a new test against excluder
  boxes; the `#else` that was at `:1001` is now at `:1066`),
  `4_world/classes/useractionscomponent/actionmanagerclient.c:587` (the new `IsAnyMenuOpen`, under `NO_GUI`) and
  `4_world/classes/useractionscomponent/targetconditionscomponents/cctliquid.c:70` (`Can` now profiles `CanInternal`
  under `DIAG_DEVELOPER`). That rule warns on every `#else` outside a comment (259 in the 1.30.164289 tree, 262 in
  this one) and on one `#ifdef` with a tab inside its macro name, `5_mission/gui/ingamehudheatbuffer.c:166`, in both.
  The baseline names that build and the digest `e99f99a9` over 3060 files; its 8 entries and their notes are
  unchanged, and only that warning count moves. The `--update` run, the check after it and a `--json` run took 214,
  235 and 234 seconds by the wall clock on the owner's PC on 2026-12-05, the two checks side by side.
  `tools/dayz-script-validator/README.md`, "Vanilla control", says so, and where the 1.30.164289 tree is kept and how
  to run the control on it with the baseline of that build.
- `dayz-pbo-build` `references/workshop-publish.md`, measured on 2026-11-12 and 2026-11-19: on a retail DayZServer
  with `verifySignatures = 2`, a client loading the signed mod is kicked in `AuthPlayerLoginState` (kick 120, "the
  client has a PBO the server does not have") while the server's `keys` lacks the `.bikey`, and joins with it
  (BattlEye kicked it 23 s later, with `BattlEye = 0` in the server's config); updating an item with the Publisher
  takes the mod's root folder (the `addons` folder fails before uploading with `DirectoryNotFoundException`), took
  about 6 s for the small test item and left no log off in the client's `connection_log.txt` in three publications;
  the owner's Steam client removed its subscribed copy of the private item after `Access Denied`. Claims
  `CLAIM-WORKSHOP-SIGN-SERVER-CHECK`, `CLAIM-WORKSHOP-PUBLISHER-UPDATE` and `CLAIM-WORKSHOP-PRIVATE-SUBSCRIBED-COPY`.
  The untried SteamCMD update recipe is removed, and `CLAIM-WORKSHOP-STEAMCMD-SESSION-REPLACED` now says that the
  login measured was a manual one and that the client was restarted 44 minutes later. In `sources/claims.json` the
  ranges of `CLAIM-BINARIZE-DIRECT-ADDON-STALL` and `CLAIM-BINARIZE-DIRECT-MATERIALS-EMPTY` now start at their blocks
  in `dayz-pbo-build`'s SKILL.md; on main they began 10 lines before them.
- `dayz-vehicles/references/get-in-actions-and-proxy-pose.md`, the crew-anchor check: the healthy Memory-to-ViewGeometry
  offset is zero, not merely equal across seats. LFQuad's 0/100/200 mm, cited there as healthy, showed the one-frame
  camera jump on the rear seat in game; aligning the two copies removed it (A/B on 2026-11-03, and LFQuad v1.0.2 on
  2026-11-19). Arma2Quad, aligned, still reported a jump, so zero does not rule it out.
- `dayz-pbo-build`, rule 5: on a direct `binarize.exe` call the working directory decides where the files a p3d cites
  are found. With AddonBuilder's arguments, a run started outside the `-addon` folder read the mod's materials from the
  working directory and embedded a staged vanilla penetration material without its `.bisurf`; started from the
  `-addon` folder it resolved all 16 (LFQuad, 2026-11-03). Most likely the answer to the H2R open point.
- dayzmake >= 3.1.0, pinned to `v3.1.0`, everywhere the Pack names dayzmake (`_shared/linux-proton.md`, the Linux
  notes of 22 skills, `dayz-mod-pack.sh`, `dayz-proton.sh doctor`): dayzmake 3.x fixes a lot of security and
  file-handling issues of the earlier releases, and 3.1.0 adds `extract`, `api grep`, `api config` and more and
  fixes config-parsing bugs. `dayz-mod-pack.sh` warns and `doctor` reports "too old" below 3.1.0 (1.x was "ok for
  building" before); `cargo install` no longer needs `libssl-dev`.
- `dayz-mod-dev`, "Look it up before you use it", and `_shared/linux-proton.md`: the vanilla (and CF/Expansion)
  script lookups go through `dayzmake api` (`class`, `find`, `chain`, `sub`, `src --context`, `grep` for call
  sites, `config` for config classes), straight from the game's PBOs; a local tree of scripts and derapified configs
  comes from `dayzmake extract --derapify --only '*.c' --only 'config.*'`, a full `P:\dz` from `dayzmake extract`.
- `dayz-pbo-reverse-engineering`, `enforce-script-reference`, `_shared/linux-proton.md`: the manual entry-name check
  for unpacking third-party PBOs with dayzmake < 2.0.0 is gone; use 3.1.0 or upgrade.
- `tools/dayz-script-validator/README.md`, "Vanilla control": what to do when the default vanilla tree holds another
  build than the baseline's, and that a local `vanilla_index.json` is rebuilt when the tree changes build. The
  baseline stays on DayZ 1.30.164289 stable (digest `fd826b40`, unchanged): an Experimental build is not a reason to
  re-baseline, and the control is run with `--vanilla-root` naming a tree of the baseline's build. Measured on the
  owner's PC on 2026-11-18, after `P:\scripts` moved to DayZ 1.30.164393 Experimental with the 1.30.164289 tree kept
  beside it, with this validator and no index: the control passes on the 164289 tree (8 errors, 431 warnings) and,
  with no argument, fails on the Experimental one (3 060 files, digest `e99f99a9`; 96 files changed and 3 new) on
  the digest and on `ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN 263 > 260`. That tree gives the same 8 errors, at the same
  lines, and 434 warnings: the three more are one `#else` each, which the rule does not analyse, in
  `constructionbase.c`, `actionmanagerclient.c` and `cctliquid.c`. An index built from 1.30.164289 and read with the
  164393 tree gave five false `ES-MEMBER-REDECLARE-BASE` findings on `cctliquidsyntheticcursor.c`, a new subclass
  that takes those members from `CCTLiquid`; an index built from the 164393 tree gives none. The section's run time
  now reads about six minutes, not two to four: 340 s when the baseline was measured on 2026-11-10, and 367 to 379 s
  by the wall clock for each of the four runs of 2026-11-18, made two to four at a time.
- `tools/dayz-script-validator`: `VANILLA-ROOT-BUILD-MISMATCH` is FAIL (exit 1) with explicit `--game-root`, WARN (exit 2) with `DAYZ_GAME_ROOT`.
- `dayz-ui-development` `references/layout-variants-130.md`: two more measurements, in Workbench
  1.30.164289.70 on 2026-11-19 and on DayZDiag 1.30.164289 on 2026-11-25 (runs P0b and P3). That
  Workbench's context menu on `bleedingdrops.imageset` and on `dayzwidgets.styles` offered no
  variant; from the editor's "Resource Variants" picker it made a full copy of each file, with a
  `.meta`, rewriting the imageset texture GUID to the CRC-64/WE of the upper-case texture path.
  Packed as `gui` shadows (`@GP7WBImg`, `@GP7WBSty`), the copies loaded and applied their edits
  against the probe-alone control, with the readings of the full copies of 2026-11-12; only image
  sizes and text sizes were read, and only those two files. `CLAIM-UI-SHADOW-WORKBENCH-COPY-130`,
  `CLAIM-UI-SHADOW-WORKBENCH-LOADS-130`. The unknown for Workbench resource variants of other
  types leaves section 6; in its place, what a Workbench imageset variant draws, and the context
  menu for a layout on Workbench 1.30.164289.70. `SKILL.md` changes its index line for the page.
- `dayz-preflight` `SKILL.md`: Workbench 1.30.164289.70 (DayZ Tools build 26405911), started on
  2026-11-19 from its own folder with `-filePatching` and `-mod=` an authoring root holding a
  `mod.cpp`, rewrote the profile's `Documents\DayZ\<profile>.dayz_preset_User.xml` when it started,
  before any input (attempt r2): from 34563 to 29769 bytes and from 304 to 263 actions. The 41
  missing actions were the actions of mods that the session did not load; none was added, and none
  of the 263 kept actions changed its key. A later start the same day (attempt r7) left the file at
  29769 bytes again. `CLAIM-PREFLIGHT-WORKBENCH-PRESET-130`. Copy the file before starting
  Workbench; after closing it, with no Workbench or DayZ process running, put the copy back and
  check that the restored file matches the copy in size or sha256. Not measured: other Workbench
  builds, and whether the game puts the missing bindings back once those mods load again.

### Removed

- `_shared/scripts/extract-dayz-sources.sh`, `build-api-index.py` and `dayz-api.py` and their tests: dayzmake 3.1.0
  does all they did (`extract` with prefix tree, `--derapify`, `pbo-map.tsv` and staged swap; `api`), so the Pack no
  longer keeps its own copies.

### Fixed

- `dayz-pbo-build/references/dayzmake-linux.md`: `dayzmake verify` recomputes the PBO checksum since 3.0.0 (#46), so
  a same-size change inside an entry outside the v3 file hash no longer verifies; the claim that it still did
  (`CLAIM-DAYZMAKE-VERIFY-STORED-CHECKSUM`, true for 1.x/2.x) is replaced by `CLAIM-DAYZMAKE-VERIFY-RECOMPUTES-CHECKSUM`.

- `dayz-ui-development` `references/layout-variants-130.md`: layout variants written by hand, measured on
  DayZDiag 1.30.164289 (2026-11-10). A variant in the Workbench format, with the derived IDs and no `.meta`,
  hides, recolours and adds vanilla widgets like a generated one; an entry whose ID no widget has is dropped
  with a `GUI (W)` warning; two mods varying one layout both apply, and where both set one property the mod
  later in `-mod=` wins; MakePbo packs the PBO, and the variant's own `CfgPatches` class is not in the game
  config; a PBO without `config.cpp`, packed by FileBank, loads and applies too. Four unknowns leave the
  list: a `Prefab` that matches no widget, two mods varying one layout, two `gui` shadow PBOs in one load,
  a `gui`-prefix PBO without `config.cpp` (the community report on it moves to the packing section).
  `CLAIM-UI-VARIANT-HAND-WRITTEN-130`, `CLAIM-UI-VARIANT-STALE-PREFAB-130`, `CLAIM-UI-VARIANT-TWO-MODS-130`,
  `CLAIM-UI-VARIANT-MAKEPBO-PACKING-130`, `CLAIM-UI-VARIANT-NO-CONFIG-130`. `dayz-pbo-build`
  `references/dayz-1-30-pbo-build.md`: MakePbo writes `fsShadowing=1` from `$PBOPREFIX$.txt`, FileBank takes
  it as a `-property` and packs a folder without `config.cpp`, and AddonBuilder has no option for it
  (`CLAIM-PBO-FSSHADOWING-MAKEPBO-130`, `CLAIM-PBO-FSSHADOWING-FILEBANK-130`); the `.meta` and `config.cpp`
  are optional, and a shadow PBO does not hide the vanilla files it does not hold. `SKILL.md` says so where
  it requires `config.cpp`.
- `dayz-script-validator`: `ES-PROTO-ARGUMENT-DOWNCAST` reports an `Object` passed where a proto takes
  an `EntityAI` as FAIL, no longer WARN (pipeline inbox e074). Measured on DayZDiag 1.30.164289.70 (DayZ
  1.30.164289 stable) on the owner's PC on 2026-11-09, server only, one probe mod per run:
  `static void Show(ItemPreviewWidget preview, Object obj) { preview.SetItem(obj); }` in a mod's
  `4_World` script, the shape the rule had found in a mod, failed with
  `Unsafe down-casting, use 'EntityAI.Cast' for safe down-casting`,
  `Types 'Object' and 'EntityAI' are unrelated` and
  `Cannot convert 'Object' to 'EntityAI' for argument '0' to method 'SetItem'`, and the World module did
  not compile; the ticket's `RaycastRV` call, run as the control, failed as the ticket said. A retail
  build is not measured. The FAIL message of the new pair names its own evidence
  (`ItemPreviewWidget.SetItem`, argument '0'), the `IEntity`/`Object` pair keeps its text word for word,
  and the WARN for any other pair names both refusals. A fixture with the probe's shape
  (`bad/scripts/4_World/fx_preview.c`, FAIL at line 9) and a stand-in proto join the tests; the header
  comment, the README and `CLAIM-ENFORCE-PROTO-ARGUMENT-DOWNCAST` say the same. The vanilla control is
  not affected: its baseline holds no finding of this rule, and a first version that failed every pair
  found none on vanilla 1.30.164078 and 1.29.0.163451.
- `dayz-script-validator`: `ES-EMPTY-IFDEF` is WARN, no longer FAIL, and the pack no longer says
  that an empty `#ifdef` block segfaults (pipeline inbox dada). Measured on DayZDiag 1.30.164289.70
  (DayZ 1.30.164289 stable) on the owner's PC on 2026-11-09, dayz-mcp run 06624c45, server and
  client, with the probe mod `@MCPProbeOk` (`scripts/4_World/MCPProbeIfdef.c`, the pack's own
  code): six `#ifdef`/`#endif` blocks holding only a comment, at file scope, in a class body and in
  a method body, each with `DIAG_DEVELOPER` (defined by DayZDiag on both peers) and with a macro
  nobody defines, compiled and ran on both peers; the method's marker `MCP_PROBE_IFDEF_RAN` is in
  both script logs and neither process hung. Vanilla 1.30 ships such a block at
  `4_world/classes/environment/environment.c:1-3`. Not measured: a block with nothing at all inside,
  a retail build, DayZ 1.29, so the rule stays as a WARN whose message says so. Over that probe the
  validator gives six WARNs where it gave six FAILs. `enforce-script-reference`
  `references/pitfalls-advanced.md` section 5 and its style-guide bullet, three lines of its
  `SKILL.md` and `_shared/enscript-style.md` now say what was measured
  (`CLAIM-ENFORCE-EMPTY-IFDEF-COMMENT-130`), and `dayz-pbo-build` and `dayz-mod-workflow` no longer
  list an empty `#ifdef` among the errors that stop a build. The vanilla control is re-baselined on
  the owner's PC on 2026-11-10, on the same DayZ 1.30.164289 stable tree (digest `fd826b40`):
  `vanilla_control.py --update` moved the 7 `ES-EMPTY-IFDEF` hits from `errors` (15 to 8 entries) to
  `warning_counts` (`ES-EMPTY-IFDEF`: 7, 424 to 431 warnings) and no other finding moved; the check
  after it and a `--json` run pass with the same findings and digest.

- `dayz-ui-development` `references/layout-variants-130.md`: the last two unknowns of the page, measured on
  DayZDiag 1.30.164289 (2026-11-10). One screen only: a layout at the mod's own path whose root inherits the
  vanilla layout by its GUID (`FrameWidgetClass : "{GUID}path" {`) gives the vanilla tree with its edits,
  and the vanilla layout stays as it was; the same root without the GUID gives an empty tree, and
  `CreateWidgets` does not open the `{GUID}path` form; with a variant of that layout loaded, the inherited
  base is the varied one. A layout's GUID is the CRC-64/WE of its path in upper case, with or without a
  `.meta` (checked against four GUIDs of the client log). Shadows of `imagesets/BleedingDrops.imageset` and
  of `looknfeel/dayzwidgets.styles` replace the whole vanilla file: what they do not repeat is gone.
  `CLAIM-UI-VARIANT-INHERIT-GUID-130`, `CLAIM-UI-LAYOUT-GUID-CRC64-130`, `CLAIM-UI-VARIANT-INHERIT-STACKS-130`,
  `CLAIM-UI-SHADOW-IMAGESET-REPLACES-130`, `CLAIM-UI-SHADOW-STYLES-REPLACES-130`. Two unknowns stay:
  Workbench resource variants of other types, and a layout inherited by a widget inside another layout.
  `SKILL.md` names the new sections where it points to the page.

- `dayz-ui-development` `references/layout-variants-130.md`: two more measurements on DayZDiag
  1.30.164289 (2026-11-12). The Esc menu layout can be inherited in a child widget of another layout.
  A layout at the mod's own path can also inherit `day_z_chat_item.layout` or `notification_info.layout`;
  the same body with the last bit of the GUID changed gave the same trees, so those runs do not show that
  the GUID's value is what finds the base. A layout's GUID is checked on seven layouts in all. The styles
  delta replaces the whole file: the `MultilineTextWidget` styles it does not hold measure 0 x 0, and a
  full copy of `BleedingDrops.imageset` and of `dayzwidgets.styles`, each with its changes, works.
  `CLAIM-UI-VARIANT-INHERIT-OTHER-LAYOUTS-130`, `CLAIM-UI-VARIANT-INHERIT-CHILD-130`,
  `CLAIM-UI-SHADOW-IMAGESET-FULL-130`, `CLAIM-UI-SHADOW-STYLES-FULL-130`; extended
  `CLAIM-UI-LAYOUT-GUID-CRC64-130`, `CLAIM-UI-SHADOW-STYLES-REPLACES-130`. One unknown stays: Workbench
  resource variants of other types. `SKILL.md` changes its index line for the page.

### Fixed

- `dayz-clothing`: the chiral in-game check now covers a garment with left/right-weighted sleeves
  (GA109, 2026-11-12, DayZDiag 1.30.164289.70, dayz-mcp run 9f351408, mod `MCP_ChiralSleeves` in
  the `Armband` slot, binarized to ODOL v56 with `DayzTemporarySkeleton`). On a `spine3` torso tube
  with a left-chest relief "F", two shoulder-to-elbow sleeves (one weighted to `leftarm`, one to
  `rightarm`) and a protruding cuff ring on the left sleeve only (worn in turn by the player via
  `loadout_apply`, checked front and back standing still and during `greeting`; rendered grey,
  untextured, so the "F" and ring were read from the geometry): `R12` (Rule 12,
  `py3d.blender_to_dayz()`, no selection swap) puts the "F" readable on the left chest, the ring on
  the left arm, and each sleeve on and following its arm; `OLD` (`(-x, z, y)` with
  `leftarm`/`rightarm` swapped) mirrors the "F" onto the right chest and the ring onto the right
  arm while each sleeve still follows its arm; `NOSWAP` (`(-x, z, y)` without the swap) mirrors the
  "F" and ring side like `OLD`, leaves both sleeves floating at head height off the arms while
  standing still, and with the left arm raised keeps the left-side sleeve at head height while
  dropping the right-side sleeve to the lower back (`CLAIM-CLOTHING-CHIRAL-SLEEVES-INGAME`). "Not
  covered" narrows to ArmorHneck itself and a female body. `dayz-odol-strict` `README.md`: in one
  harness run on 2026-11-12, DayZ Tools 1.30 (`BINARIZE 1.30.164289.70`) wrote ODOL v56 into the
  three test `.p3d` files; no other DayZ Tools build was measured in that run.
- From checking bzed's `dayz-dev` skill (#161) against vanilla and against the game on
  Windows:
  - `dayz-test-ingame`: a `serverDZ.cfg` without `instanceId` is a second cause of the
    `termination in: N` countdown, even with `class Missions` declared (retail DayZServer
    1.30.164289, 2026-11-10; `CLAIM-TEST-SERVERCFG-INSTANCEID-130`). "MOD PATHS MUST BE ABSOLUTE" now
    says that it was measured on Windows, that a relative path climbing out of the server folder with
    `..\` stops the server at an error window instead of failing silently
    (`CLAIM-TEST-MODPATH-DOTDOT-130`), and that bzed reports the reverse rule on the native Linux
    server (not re-measured).
  - `enforce-script-reference`: point 21b of `references/timers-performance.md` (a `CallLater`
    re-queued from its own callback never fires again) is scoped to client diag 1.29, where it was
    measured: on the retail DayZServer 1.30.164289 a `CALL_CATEGORY_SYSTEM` and a
    `CALL_CATEGORY_GAMEPLAY` chain both ran all six steps (`CLAIM-ENF-CALLLATER-REQUEUE-130`). The
    `FindFile` directory listing of `references/verified-api-catalog.md` used `do { } while`, which
    Enforce does not have; it is a `while` loop now.
  - `dayz-mod-workflow` (LL-304): the cut of long log messages around 255 characters is the 1.29
    retail logger's; neither DayZDiag 1.30 nor the 1.30 retail server cuts
    (`CLAIM-WF-LOG-CUT-129-ONLY`).
  - `knowledge/DAYZ_INFRA.md`: `globals.xml` lives in the mission's `db/`; the script log is
    `script_<date>_<time>.log`, and the retail server's RPT repeats its `SCRIPT` lines; the June
    note that the retail DayZServer never finishes loading the mission on that machine was not
    reproduced on 1.30.164289.
  - `knowledge/vault-notes/dayz-wiki-systems-reference.md`: DayZ Tools is Steam app 830640, not
    1042420; `vonCodecQuality` goes up to 30, as the shipped `serverDZ.cfg` says; with `-profiles=`
    BattlEye works from `<profiles>/BattlEye/`, keeps no `beserver_x64_active_*.cfg` copy and takes
    `RConPort` from that cfg on every start (retail 1.30.164289).
  - `dayz-scripts.yadz.app`, cited as a script API mirror in `dayz-ui-development`,
    `knowledge/public-wiki-harvest-2026-09.md` and the wiki systems reference, now redirects to
    `diff.yadz.app`, and its Doxygen pages return 404.

## [1.7.0] - 2026-11-10

The pack consolidated for DayZ 1.30 stable: every vanilla script citation, and the data citations
the re-check could read, re-checked against 1.30.164200 on 2026-10-28 and moved to 1.30.164289 on
2026-11-09, with what each build changed written where each skill covers it; two contributions by
@kinkurono-dev, the 1.29 `$AnimGraph 7` to 1.30 port with the infected ragdoll note (#135) and the
1.30 layout variants (#157); how the widget IDs of a layout variant are derived; new skills
`task-observer` and `systematic-debugging`; new tools `dayz-pbo-diff`, `dayz-navmesh-compare` and
the experimental `dayz-terrain-builder-runner`; nine new `dayz-script-validator` rules and its
vanilla control on 1.30.164078, 1.30.164200 and 1.30.164289; what porting two 1.29 quads to
1.30.164200 and importing the H2R motorbike found; ODOL v56 from the DayZ Tools of 2026-10-15; and
fixes to `packctl` promotion, `dayz-preflight` and citations.

### Added

- `systematic-debugging`, a new skill ported from obra/superpowers
  (https://github.com/obra/superpowers, MIT, Copyright (c) 2025 Jesse Vincent): find the root cause
  of a bug, a failing test or unexpected behaviour before proposing a fix. Its `LICENSE` and
  `SOURCE.md` ship with it (#146).
- `task-observer`, a new skill ported from rebelytics' "One Skill to Rule Them All"
  (https://github.com/rebelytics/one-skill-to-rule-them-all, Eoghan Henn, CC BY 4.0) and modified:
  its session-start trigger is softened, so it observes only while work is in progress. It watches
  multi-step work for patterns, corrections and methods worth turning into skills, and keeps an
  observation log. Its `LICENSE` and `SOURCE.md` ship with it (#146).
- `dayz-mcp-verify` `references/dayz-1-30-mcp-verify.md`, new section "Deleting vehicles and checking
  what a run loaded" (DayZ 1.30.164200, 2026-11-01), four claims from the dayz-mcp fronts: eject
  every occupant before deleting a car or the server crashes (#298, fixed by #300); the server sees
  only its own crew, so a client-only occupant leaves the client's `HumanCommandVehicle` dangling
  (`ACCESS_VIOLATION`) and the delete must refuse with `vehicle_seat_unverified` when the client
  seat cannot be verified (#302, PR #309); the historical `clean=true` / `build=false` rebuild bug (#301, fixed by #314),
  with SHA-256 checks of the live PBO retained as provenance checks; and
  provenance without WMI (`Get-Process` plus the RPT command line).
- `dayz-ui-development` `references/layout-variants-130.md`: DayZ 1.30 layout variants, measured on DayZDiag
  1.30.164200 (2026-10-27 and 2026-11-05) against the Esc menu layout. A variant generated in Workbench (resource
  browser, create resource variant for an addon) writes `gui/layouts/<name>.layout` plus a `.meta`, mirrors the vanilla
  tree as `Class "{id}" { Prefab "{id}" }` with properties only on edited widgets, and in game hides, recolours and adds
  vanilla widgets in place, at the root and in nested containers, matched by `Prefab` ID; vanilla script finds an added
  widget with `FindAnyWidget`. Hand-written name-keyed files only add widgets, so the earlier "variants only add"
  conclusion holds for those files only. An ID is a CRC-32 of the widget's name followed by its ancestors' names, root
  excluded: it gives 1,395 of the 1,438 IDs vanilla layouts store, and no ID of a game screen changed from 1.29 to
  1.30.164289. Generate variants in Workbench; a hand-written one is untested in game.
  Unknowns recorded: a `Prefab` that matches no widget, two mods varying one layout, two `gui` shadow PBOs in one load, a `gui`-prefix PBO without `config.cpp` (a community author's report, unverified),
  per-screen toggling, variants of other resource types. `SKILL.md` gains a TASK ROUTER row and a Reference Files entry. `dayz-pbo-build`
  `references/dayz-1-30-pbo-build.md` gains the `fsShadowing` note: prefix `gui`, RaG `--fs-shadowing`, `.meta` packed.
  `CLAIM-UI-VARIANT-WORKBENCH-FORMAT-130`, `CLAIM-UI-VARIANT-IDS-NAME-HASH-CHECK`, `CLAIM-UI-VARIANT-PREFAB-MERGE-130`,
  `CLAIM-UI-VARIANT-NAME-KEYED-ADD-ONLY-130`, `CLAIM-UI-VARIANT-GUI-PREFIX-PACKING-130`,
  `CLAIM-UI-VARIANT-NO-CONFIG-REPORT` (unverified), `CLAIM-PBO-FSSHADOWING-GUI-PREFIX-130`.
- `dayz-script-validator`: `ES-UNDEFINED-BUILTIN-METHOD` (FAIL), a call to a method that the vanilla tree's class of a
  built-in type (`bool`, `int`, `float`, `vector`, `string`, `typename`, `array`, `set`, `map`) does not declare, made
  on a value of one, a template of one, a typedef of one or the type itself. From pipeline inbox
  fb-20261103-150432-9f93 (LFSkateboard): `gF.Cross(gR)` on vector locals stopped a DayZ 1.30.164200 server with
  `Undefined function 'vector.Cross'`, which the 1.30.164014 Exp and 1.30.164078 scripts declare and 1.30.164200
  dropped, and the validator had passed the call against either tree. `--game-root` (or `DAYZ_GAME_ROOT`) compares the vanilla tree with the game's
  `dta\scripts.pbo` by content, through the fail-closed reader of `dayz-vehicle-proxy-contract`, and warns with
  `VANILLA-ROOT-BUILD-MISMATCH` when they differ. `_argument_type` of `ES-CAST-UNRELATED-TYPES` takes the reader of a
  declared type as a parameter; its default, and so the three rules that already used it, are unchanged. Measured
  against 1.30.164200: the LFSkateboard tree before its fix fails at `lfsk_playerbase.c:1957` and `:1959` and the
  fixed tree passes; the vanilla tree gives no finding (8 870 calls judged) and the vanilla control matches its
  baseline; 236 addon roots under `P:\` (23 885 calls judged) give one finding, a `string.StartsWith` that no build
  declares. `CLAIM-ENFORCE-UNDEFINED-BUILTIN-METHOD`. 17 new tests (336 pass); 19 mutants of the two new modules, all
  killed. Cross-family review: Grok 4.7 by grok-cli, one round on a copy with a shell (UNSOUND, 7 findings, each
  reproduced): H1, a `(` that only one `#ifdef` branch opens hid the later members of a built-in class (a false FAIL;
  the members now also include every name written before a `(`), and H5, a variable that never compiles hid a static
  call, fixed with a test each; H2-H4, H6 and H7 are calls the lookup leaves unjudged (a later declarator, a loop
  variable, an inherited member, nested template parameters, `value`), kept and listed in the README. On follow-up the
  reviewer withdrew H5 as the weakest and confirmed that the H1 fix still fails `vector.Cross` on 1.30.164200.
- `dayz-texture-pipeline`: what the H2R texture pass measured against the vanilla Motorbike_02 (2026-10-26
  to 2026-11-02). `references/map-conventions.md` gains "Calibrating against a vanilla asset of the same family": compare
  `_smdi` levels only under matching rvmat constants; the vanilla `motorbike_02_body` rvmat; its maps by surface class
  against a mod atlas before calibration, with domain and statistic stated (red paint `_smdi` G median 5, where the
  generic table, which now points there, says 70-130 for painted metal). It also gains the DXT block staircase that a
  per-material change leaves inside one UV island (LL-570). `references/rvmat-cookbook.md` gains how to choose the Stage7
  env map by specular, with the ground and sky colours of six vanilla env maps (LL-571).
  `references/vehicle-materials-and-color-variants.md` gains procedural wear without sines (LL-572). `SKILL.md`: rule 4
  extends to map levels, and three promoted lessons. `CLAIM-TEX-MOTORBIKE02-BODY-RVMAT`,
  `CLAIM-TEX-VANILLA-MOTORBIKE02-CALIBRATION`, `CLAIM-TEX-DXT-STAIRCASE-SAME-ISLAND`, `CLAIM-TEX-DXT-STAIRCASE-INGAME`,
  `CLAIM-TEX-ENV-GROUND-TINT`, `CLAIM-TEX-ENV-SILVER-OLIVE-INGAME`. Cross-family review: Grok 4.7 (round 1, NEEDS-WORK,
  13 findings, applied).
- `dayz-mcp-verify` `references/acceptance-ladder.md`: rung R3b, the player's own get-in
  action, with `CLAIM-MCPV-REAL-GETIN-ACTION-130` (stable DayZDiag 1.30.164200, 2026-10-28, Arma2Quad).
  `query_get_in_condition` and the seating verbs do not go through the action under the cursor;
  `action_cursor` plus `action_use("ActionGetInTransport", component_index, cursor_pos)`, from both
  sides and for each seat, do. Also how to get the seat component and how far `player_look_at` turns,
  and the fingerprint of a build whose scripts did not load (`class_name="CarScript"`).
- `dayz-vehicles` `references/dayz-1-30-vehicles.md` section 5: `CLAIM-VEH-GETIN-ONE-SIDED-130`. The
  door condition point decides the side a rider can get on from; Arma2Quad v1.0.1, with both points on
  the left, could not be mounted from the right.
- `dayz-animation-pipeline` `references/anim-graph.md`, new section "Porting a 1.29 `$AnimGraph 7`
  graph to 1.30 — field-by-field mapping" (DayZ 1.30.164078 stable, 2026-10-15): the 1.30 file set
  (`.agr` as `AnimSrcGraph`, `.agf` as `AnimSrcGraphFile`, `.ast` as `AnimSetTemplateSource`,
  `.asi` as `AnimSetInstanceSource`), node by node (source, blend, timed blend, group select, state
  machine, state, transition, procedural rotation), the three-part template and instance keys, and
  the resource GUIDs: all 187 clips of the vanilla infected instance keep their 1.29 GUID (43 of
  them hit or death clips), and your own files take GUIDs derived from a stable seed so a
  regeneration is byte-identical. `SKILL.md` adds a checklist item to port a custom creature graph
  from it (whether 1.30 still loads the 1.29 format is untested). Contributed by @kinkurono-dev
  (#135). On review the mapping was re-read on the infected graph, one of the seven graphs vanilla
  1.29 ships in `$AnimGraph 7` (with `player_main`, `player_menu` and the Wolf, AmbientLife,
  Herbivores and bear graphs; the `cow_example` and `zombie_commonsamples` samples are
  `$AnimGraph 3` and `2`), which adds the `normtime` state mode, the transition start time (copied
  as is, also when it is an expression), the transition flags (`PostEval` and `MotionVecBlend`) and
  blend-function names, the node tag that 1.30 keeps as `Tags` (one string per tag, also on a
  procedural rotation), the `EditorPos` y flip, and `player_main`'s `Facial` group; the transitions
  and the Blend, BlendT and Rot nodes were checked on all seven graphs;
  `CLAIM-ANIM-AGR-PORT-129-130`.
- `dayz-physics-engine` `references/dayz-1-30-ragdoll-and-fall.md`, new section "Infected do not
  ragdoll" (in game 2026-10-16, 1.30.164078): the ragdoll API (`PhysicsSetRagdoll`,
  `PhysicsSetSimpleDeath`) is declared on `Human` only, and in the contributor's test neither
  `ragdoll =` in an infected's `enfanimsys` nor player death clips carrying the `Ragdoll` event made
  the infected ragdoll: the clip played out and the body froze. The note proposes a corpse swap
  instead, untested. `SKILL.md` lists the assumption with its pitfalls. Contributed by @kinkurono-dev (#135),
  with their in-game test (`CLAIM-PHYS-INFECTED-NO-RAGDOLL-130`); the declarations and the class
  chain were re-read in 1.30.164014, 1.30.164078 and 1.30.164200
  (`CLAIM-PHYS-RAGDOLL-API-HUMAN-ONLY-130`).
- `dayz-pbo-diff`, a new tool: compares the entries of two uncompressed PBOs by the SHA-256 of each
  payload, and their header properties, and writes one new JSON report (`differing`, `only_old`,
  `only_new`, `props_equal`, `differing_not_ignored`). It reads both through the fail-closed reader of
  `dayz-vehicle-proxy-contract` and refuses a compressed entry, an unsafe, duplicate or non-ASCII
  name, a truncated archive and an existing `--out` (exit 1). Adapted from `diff_pbo_entries.py` of
  the Baltic 12 km terrain project (commit 84e2bb8, pipeline inbox fb-20261003-203108-9821), which
  told the entry table from the properties by size and misread a PBO of 100 entries or fewer; its
  one `data/layers/` filter is the repeatable `--ignore-prefix`. 24 tests on synthetic PBOs.
  `dayz-pbo-build` gains a "Compare the entries of two builds" step that names it.
- `dayz-vehicle-proxy-contract` `scripts/vehicle_proxy/pbo.py`: `digest_pbo` and `PboDigest` return
  the header properties in file order and the SHA-256 of every entry's payload from one snapshot; a
  compressed entry fails closed as in `read_entry`. The reader's existing tests pass unchanged; 13 new
  tests. Its README says that `dayz-pbo-diff` reads through it.
- `dayz-navmesh-compare`, a new tool: compares two `.nm` navmeshes tile by tile by structure
  (polygon and vertex counts, vertical bounds) rather than bytes, and optionally locates the
  structural changes against the terrain vertices that changed (NPZ `heights`, `--cell-m`,
  `--local-m`) and lists those under routes (`--routes`). Statuses `PASS_NO_STRUCTURE_DELTA` and
  `PASS_LOCAL_STRUCTURE_DELTA` (exit 0), `REVIEW` with `review_reasons` (exit 1); usage 2, refused 3.
  The reason, as pipeline inbox fb-20261003-203108-9821 reports it (offline, not re-measured): over
  terrains that differ in 126 vertices, 966 286 of 966 289 tiles changed bytes and 138 changed
  structure, all within 14.1 m of a changed vertex, so hashing the files says that everything
  changed. Verified envelope: one 12 288 m world in 12.5, 25 or 50 m tiles, TESM 6 and DNAV 11; the
  report says whether a layout is inside it. Adapted from `inspect_navmesh_tiles.py` and
  `compare_navmesh_tiles_v30.py` of the same project: the layout comes from the file header with
  every check kept, non-finite bounds are refused, terrain and routes are optional and numpy is
  needed only for terrain, and no structural change passes unless the terrain changed (the source
  reviewed it always). 60 tests, 9 of them needing numpy.
- `dayz-terrain-builder-runner`, a new EXPERIMENTAL tool, Windows only: drives a Terrain Builder it
  launched by Win32 messages (`PostMessage(WM_COMMAND)`, `WM_SETTEXT`), with the subcommands of the
  source, `tbrunner.py` of the same project. Menu commands and the standard file dialogs were
  verified there on 2026-10-03 without Terrain Builder taking the focus; Generate Layers, a real
  import and a WRP export were not. Its README records the gotchas: dynamic menu ids, owner-draw
  entries without text, Terrain Builder's dialogs with Ok and Cancel ids swapped (press by label),
  settings files rewritten on exit, a log that records neither imports nor Generate Layers. Changed
  from the source: Win32 bound when a command runs, so it imports on any OS and refuses off Windows;
  the executable from `--tb-exe` or `TBRUNNER_TB_EXE`, no fixed path; explicit errors instead of
  asserts. 36 tests with a fake `user32`: none calls a real Windows function or starts Terrain
  Builder or another program; the three TestImport tests spawn `sys.executable -c` to import the
  module in a child Python.
- Round 2 of these tools: the `.nm` reader checks the size each tile prefix declares, `digest_pbo`
  refuses leftover bytes after the entries except a 21-byte SHA-1 trailer, `probe` requires the log
  only before its first post, `menu` prints an item it cannot read and `probe` skips it, and the new
  tests cover those cases.
- `dayz-vehicles` `references/dayz-1-30-vehicles.md`: what porting a second 1.29 quad (Arma2Quad)
  to DayZ 1.30.164200 added, read in the 1.30.164200 and 1.29 scripts and measured on the stable
  DayZDiag on 2026-10-26. The 1.30 front light profile switches the lens flare off for good once
  both bulbs have lit as one, also on the vanilla cars, and the fix Arma2Quad ships
  (`CLAIM-VEH-FRONT-FLARE-STICKY-130`); `m_DaylightVisible`, `m_CastShadow` and `m_FadeInTime` of a
  profile are never read, and the 1.29 brake and reverse fade-out was 0.1 s
  (`CLAIM-VEH-LIGHT-PROFILE-UNREAD-130`); 1.29 overrides that returned the `_Ruined` twins still
  compile and return what 1.30 derives, with that quad's in-game wheel and drive results
  (`CLAIM-VEH-RUINED-OVERRIDES-REDUNDANT-130`); a second mod measured with its lights still on after
  the driver gets out (`CLAIM-VEH-LIGHTS-EXIT-130`); and two checklist items, hashing the Workshop
  PBO before porting a published mod and the flare fix. `dayz-mcp-verify`
  `references/dayz-1-30-mcp-verify.md`: six more bridge behaviours of a car test, with their
  pipeline tickets (`CLAIM-MCPV-VEHICLE-GAPS-A2Q-130`).
- `dayz-test-ingame` TROUBLESHOOTING, a row for the `PluginConfigDebugProfile is not Registred`
  stack that every DayZDiag mission start logs (pipeline inbox fb-20261025-044934-fdf5, which took it
  for a DayZ_MCP error): it is vanilla. Under `DIAG_DEVELOPER` the manager registers
  `PluginItemDiagnostic`, whose `OnInit` asks for `PluginConfigDebugProfile`, which only an internal
  build (`IsDebug()`) registers, so `GetPlugin` prints the line and dumps the stack. 375 of 386
  DayZDiag 1.30 RPTs without DayZ_MCP carry it; with `@DayZ_MCP` the stack has one more frame, its
  modded `PluginsInit`, and the RPTs measured lack the `Module` line. A test that counts `SCRIPT (E)`
  lines as addon errors leaves out the whole block, 8 lines (9 with `@DayZ_MCP`), recognized by its
  frames (claim `CLAIM-TEST-DIAG-PLUGIN-PROFILE-NOISE`, `runtime_verified`).
- `dayz-vehicles` `references/proxies-and-get-in.md`, new section "Closing first-person gaps"
  (SP-469; the H2R import (2026-10), DayZDiag 1.30 Exp: 164014 through 2026-10-15, 164200 from
  2026-10-16): gaps a seated rider sees through a fairing are closed with single-sided black
  membranes that only the ViewPilot (res 1100) carries. On that motorbike, closures and 1PP inverted
  twins in LOD0 showed from outside as black slivers, and with both in res-1100 LODs alone the
  closures covered the large gaps in first person (claim `CLAIM-VEH-MOTO-1PP-VIEWPILOT-130`; the
  rules' offline counts and in-game observations: `CLAIM-VEH-MOTO-1PP-CLOSURE-OFFLINE-130`,
  `offline_tested`, and `CLAIM-VEH-MOTO-1PP-CLOSURE-INGAME-130`, `runtime_verified`). Four
  rules from defects found there: test with the steering turned (offline only: closures checked with
  the bars straight hid the fork once they turned, 247,420 px over 48 views at half resolution); put
  the membrane behind the steering sweep, ray by ray, because trimming it there either stacked strips
  (mottling in game) or left 55,884 px open, and pushing its vertices back hid the top clamp,
  controls and grips in game; tuck the rim 2 cm under fixed parts, not 6 mm; trace the contour with
  marching squares. Matte black is a [DESIGN] choice, not A/B-tested. The section also records what
  the offline check misses: 23 measured or offset eyes left 526 px open in qualifying gaps over 69
  views and nothing in front of fixed or turned parts at pitch -50, yet one eye moved 12 cm sideways
  put 10 px of closure in front of a fixed part (cross-family review, offline); the renderer skips
  glass, its gap detector misses slits up to about 2 px wide at half resolution, the in-game checks
  of the final closures were at pitch -50, and no in-game capture had the bars turned. `dayz-vehicles` `SKILL.md` notes in the seated-view
  invariant that seat-only geometry goes in res 1100 alone, keeps the first-person view of every
  family in that atlas and indexes the section; `visual-gates-and-winding.md` #10 (m),
  `dayz-model-pipeline` SP-166, `dayz-p3d-audit` ("Locating seat-visible see-through") and
  `dayz-motorbikes` (Family Selector and forward contract) point to it.
- `dayz-test-ingame` `references/session-findings.md`, "H2R import (2026-10)" (SP-470; DayZDiag 1.30.164.200):
  two ways a capture run misleads while its error counts look normal. Some runs never load their
  textures (2 of 7 on 2026-10-19, 5 of 12 on 2026-10-24; the next run with the same command line came
  back textured after 5 of the 7; cause unknown; window focus was not recorded, and one observation
  from another project, a flat client that loaded on a click into its window, points at it). When the view fills the
  window, the run's median JPEG size tells them apart (0.36-0.45 MB against 1.46-1.61 MB at 3841x2160).
  In the 24 captured runs of that probe, only textured runs had all three of a set of client RPT
  warnings. Such a run is `SETUP_FAIL` for its frames, not for its script logs. The vehicle 1PP camera
  rides the `Head` bone. With the bike stopped, the pelvis within 0.6 mm and the same rider clips, the
  head still moved: four runs pinned to SurvivorM_Lewis with one command line put the eye at
  1.479-1.493 m, SurvivorF_Keiko held 1.401 m for six looks and 1.474 m on the seventh, and
  SurvivorF_Judy read Lewis's eye to 0.2 mm on one day and 3.7 cm lower on another. Log the eye at
  every look; a `MissionServer.CreateCharacter` override pins the class, not the eye. `SKILL.md` gains
  the index line, a fourth check in "An in-game observation is worth whatever the `-mod=` line of ITS
  run is worth" and a class pin in the SP-279 cell contract; trap 6 of
  `references/dayz-1-30-test-ingame.md` points to the untextured case.
- `dayz-mcp-verify` `SKILL.md`, the static-object texture verdict and "Flaky capture" (SP-470): before
  failing a model on textures, look at the vanilla terrain and sky in the same frame; a frame flat
  everywhere withholds the verdict: check the window's focus and capture again after settling, and
  relaunch if the scene stays flat.
- `dayz-animation-pipeline` `references/vehicle-rider-ik-pose.md`, `dayz-motorbikes` `SKILL.md` and
  `references/rider-animation.md` (SP-470): the stopped rider's 0.1-0.5 mm (0.4 mm for the head) from
  the clip's FK is dated to the 2026-09-28 runs, with a pointer to the later first-person runs where
  the stopped head moved by several cm.
- `dayz-vehicles` `references/vehicle-config-and-modelcfg.md` (SP-483): §6 now says what
  `RefTexsMats[]` is and which vanilla zones declare it: every vanilla motorbike zone that hides glass
  does, and none of the 18 vanilla car `Window*` zones that hide glass does (claim
  `CLAIM-VEH-REFTEXSMATS-SLOTS-130`, `source_verified`). A subsection at the end of §6b: vanilla
  motorbikes declare body glass `"hidden"` in one slot of such a zone, while the Motorbike_02
  windscreen is a separate attachment (`CLAIM-VEH-GLASS-HIDDEN-SLOT-130`, `source_verified`). The H2R
  import (2026-10) wired its windscreen like that body glass, and it never hid: with the zones taken
  down by the vanilla contact-damage call, the body panels of `Front` swapped and came back on repair
  while the windscreen stayed drawn at level 4, in four runs, one on DayZDiag 1.30.164014 and three
  on 1.30.164200; cracks and a red marker never showed either, but there was no positive control
  (`CLAIM-VEH-GLASS-ZONE-NO-SWAP-130`, `runtime_verified`). The cause is unknown; the subsection lists untested hypotheses and a
  cheapest-first plan. The `"hidden"` sentence of §6 and the opening of §6b now say that the glass case
  has no in-game check.
- `dayz-vehicles` `references/process-gates.md`, "A config gate is not a visual gate" (SP-483): the
  H2R's feedback gates 12 (far-LOD silver rvmat) and 13 (crack rvmat and `"hidden"`; it never read
  `RefTexsMats[]`) passed while the screen did not change (`CLAIM-VEH-GATE-CONFIG-NOT-VISUAL-130`,
  `runtime_verified`). Rules: report such a PASS as "config"; take vehicle zones down with the vanilla
  contact-damage call, which swapped the H2R and a vanilla Motorbike_02 in one run, while `SetHealth01`
  runs on other days showed no swap without isolating the method (from LL-565, point 2;
  `CLAIM-VEH-CONTACT-DAMAGE-SWAP-130`, `runtime_verified`); give a diagnostic marker a positive control;
  use a control that can show the change; identify the drawn LOD before tuning a far-LOD material; and
  point config gates at the packed artifact, with a [DESIGN] check that a far-LOD stand-in rvmat is in
  its zone's `RefTexsMats[]` (the H2R's far silver was in none, effect untested:
  `CLAIM-VEH-FAR-LOD-MAT-OUTSIDE-REFS-130`, `offline_tested`) and a packer that refuses diagnostic
  builds. `SKILL.md`, LESSONS ARCHIVE, lists the section.
- `dayz-vehicles` `references/proxies-and-get-in.md`, "`binarize` is NOT deterministic": face and
  section order also change between builds (`dayz-pbo-build` SP-194), and the H2R import saw it with
  `binarize.exe` called directly (the `dashboard` section at index 175 in one build and 204 in another;
  `CLAIM-BINARIZE-SECTION-ORDER-130`, `offline_tested`). ODOL gates never key on section indices.
- `dayz-model-pipeline` `SKILL.md` ("Damage variant rvmat pattern") and
  `references/lods-and-geometry.md` ("Resolution LODs (Visual)"), and `dayz-motorbikes` `SKILL.md`
  (step 5): pointers to those passages.
- `dayz-script-validator` `ES-MODDED-ENGINE-CLASS` also fails `modded class DayZPlayerInventory`
  and `modded class Magazine`: on DayZDiag 1.30.164200 the server log read "Engine class
  'DayZPlayerInventory' cannot be modded." and "Engine class 'Magazine' cannot be modded.", the
  World module did not compile and the server died before it was ready. Two fixtures and two tests.
- `enforce-script-reference` `references/dayz-1-30-enforce-script.md` §3.2: how a mod can see
  inventory moves on 1.30.164200 without modding `DayZPlayerInventory`, measured in game with a
  server-side logger hooked on `ItemBase.EEItemLocationChanged`, which printed one line per tested
  transfer for cargo take/put, crate-to-crate, slot detach/attach on an item on the ground and on a
  `Land_House_1M1` slot, and picking up/dropping a crate, and two lines for a swap (the logger filters
  callbacks, so their total count was not measured); `g_Game.HasInventoryJuncture` named the player of
  a crate-to-crate move. Stacking is not a location change: hooks on `ItemBase.CombineItems` and on
  `Ammunition_Base.CombineItems` (which compiled modded) logged 10 rounds into a crate pile and 5 planks
  onto a house slot; the split paths are cited from the source, including `SplitItem`, whose copy into
  the player's cargo is not marked as a split result. "What breaks" item 2 points there for observing
  moves, not for intercepting commands.
- `dayz-basebuilding`: on 1.30.164200 the rebuildable houses have configs and attachment slots on
  the building (32 `House` classes with `attachments[]`, slot names listed); `Land_House_1M1` was
  spawned and a plank attached to `RB_LvL1_Plank`.
- `dayz-mcp-verify`: what the verbs reached in inventory in those runs (`hands_take` did not reach
  the cargo of a `WoodenCrate` or `Barrel_Blue` nor the `RB_LvL1_Plank` slot of a `Land_House_1M1` at
  6.5 and 12.7 m, `ActionAttach` failed on that house), a key-driven test addon that makes the client's
  own inventory calls, and no `.ADM` in managed runs (no `-adminlog`).
- `dayz-p3d-audit`: `audit_p3d.py` fails a needle triangle in a component of a Geometry, View or
  Fire LOD: a triangle (a quad is read as two) under 1e-6 m², or whose area is under 1e-4 of the
  square of its longest edge. A proxy triangle is left out by py3d's own rule (a selection named
  `proxy:<path>.<index>` that holds one triangle and, as its points, its three corners); a face
  under a proxy name of any other shape is read. The finding names the LOD, the component, the
  face, both numbers and the point to drop. In DayZ 1.29.163709 two components of a lid built with
  Qhull, each holding one needle (4.6e-7 and 1.6e-7), took no ray in `geom`, `view` or `fire`
  while binarize said nothing; built again without the point opposite each needle's longest edge,
  they took the rays (fb-20261002-175602-ddce). The skill's first tests, 21: 18 run on stand-in
  LODs with no py3d, and 3 write MLODs with the Pack's `tools/py3d` and read them back.
  `dayz-model-pipeline` `references/py3d-direct-generation.md` ("Needle triangles") holds the
  measurement and the fix, and `references/lods-and-geometry.md` points to it.
- `dayz-model-pipeline` `references/py3d-direct-generation.md`, UV Flip Detection: what pipeline
  inbox fb-20260921-164248-a140 (part 2) reports from a file, not in game. Sampling the texture on
  the faces of the `light_emit` bulb of a wall lamp, a selection with its own color, with both
  readings of V gave a difference of 177.6 against the rest of the model with V=0 at the top and
  10.6 with V=0 at the bottom, which agrees with the `(u, 1.0 - v)` of Fix 2. Not re-measured for
  this change.
- `dayz-sound-system` `SKILL.md`, recipe A2: a roll loop built by hand to reach
  `AbstractWave.SetFrequency` (`SoundParams`, `SoundObjectBuilder`, `BuildSoundObject`,
  `SetKind(WAVEEFFECTEX)`, `SetParent`, `Play3D`) was barely audible until `SoundObject.SetPosition`
  was set after `SetParent` and before `Play3D`: with a parent that position is in model space, and
  `EffectSound` sets it right before its own `Play3D` (`effectsound.c:172-173` and `:746-753` in
  1.30.164.200). `GetFrequency()` of a playing OGG wave returned 1.0, so `SetFrequency` takes a
  factor, not Hz (DayZ 1.30.164014 Exp, LFSkateboard, 2026-10-07, fb-20261007-010022-0cee).
- `enforce-script-reference` `SKILL.md`, "Custom player camera": `RegisterCameraCreator` with id
  1171 crashed the DayZDiag 1.30.164014 Exp server at startup, and id 17 works; vanilla takes 1-14
  and 30-32 (32, the motorbike's, is new in 1.30) and the ceiling is not measured, so take a free
  id in 15-29. Register it in a `RegisterCameras` override after `super`: vanilla resets the camera
  creators at the start of `RegisterCameras`, after `ModItemRegisterCallbacks.RegisterCustom` has
  run (LFSkateboard, 2026-10-07, fb-20261007-010028-8204).
- `dayz-animation-pipeline` `SKILL.md`: a ride `HumanCommandScript` sometimes started in the vanilla
  raised-fists idle, the `IdleRas` state that starts on `Raised && MovementSpeed == 0` in the
  1.30.164014 Experimental workspace. The cause LFSkateboard reads (the move command leaves `Raised`
  set) and its fix (bind `Raised` in `OnActivate`, write it false with `PreAnim_SetBool` on every
  `PreAnimUpdate`) are plausible, not verified in game (fb-20261007-010034-a46a, corrected by
  fb-20261007-010041-3fc6).
- `dayz-mod-workflow` `references/error-catalog.md`, E23: a `HumanCommandScript` subclass declared
  in `4_World` and started two or more times crashed every orderly exit of client and server; an
  empty one exited clean when declared in `3_Game`, and both exited clean after one start (DayZDiag
  1.30.164014 Exp, 2026-10-07, fb-20261007-010034-a46a and fb-20261008-165335-e018). The cause is
  not known, and the workaround LFSkateboard adopted, a `3_Game` shell forwarding to a `Managed`
  object in `4_World`, was still being verified when reported. Indexed in `SKILL.md`, and
  `dayz-animation-pipeline` points to it.
- `dayz-animation-pipeline` `SKILL.md`: a weapon raises and fires under a `HumanCommandScript` that
  reports `STANCEIDX_RAISEDERECT`, but vanilla's lift check then throws a NULL VM exception each
  time it runs, since `Weapon_Base.ApproximateWeaponLiftTransform` uses the move command without a
  null check (`weapon_base.c:1625` in 1.30.164.200); a test verdict that read only its own log lines
  missed 241 of them (DayZ 1.30 Experimental, LFSkateboard, fb-20261009-104228-854c).
- `dayz-script-validator`: three tests of how `ES-PROTO-ARGUMENT-DOWNCAST` reads a declaration
  on the line of a label: a label indented with tabs is read, a name that begins with `case` is no
  label, and a template with a comma after a label is read (review of #125,
  fb-20261006-030019-e074). 317 unit tests pass (314 before).
- `dayz-script-validator`: `ES-PROTO-ARGUMENT-DOWNCAST` reports a name passed to a parameter of a
  `proto` method whose class derives from the class the name is declared as. DayZ 1.30.164014
  server refused `DayZPhysics.RaycastRV(..., hitEntity, m_Human, ...)`, with `hitEntity` an
  `IEntity` at the `Object` parameter 6, with `Cannot convert 'IEntity' to 'Object' for argument
  '6' to method 'RaycastRV'`, and the World module did not compile (fb-20261006-030019-e074). That
  pair, an `IEntity` where an `Object` is taken, is FAIL; any other is WARN, since no refusal of it
  is measured. Judged only when the call is in a method the validator reads and the receiver's
  class, the proto's one parameter list and the argument's declared class are all known: a
  declaration under an `#ifdef` that may not compile with the call, a member of a later script
  module, or a member named as a `for` or `foreach` variable or a local of a block closed before
  the call, is not taken. Protos are read from the addon, the `--external-scripts` roots and the
  vanilla tree, so without a vanilla tree no vanilla proto is judged. A first version, FAIL for
  every pair, found nothing on the vanilla scripts of 1.30.164078 and 1.29.0.163451 and one call
  over 1037 mod folders, an `Object` passed where `ItemPreviewWidget.SetItem` takes an `EntityAI`;
  a second, with that pair WARN, found nothing on either tree and that call alone over 1040 folders
  (review of #125), and so did the versions after the fourth and fifth rounds of that review. 314
  unit tests pass (282 before).
- Vault note `dayz-engine-water`: what the engine's water queries read over water objects,
  measured on the DayZDiag server (pipeline inbox fb-20261014-123911-3f33,
  fb-20261003-203108-0303, fb-20261003-231327-2466). With no player connected they read no water
  over the streambed kit or the `stream_14` pieces until `GetObjectsAtPosition` loads the objects
  in the same frame (then 371 of 417 kit points read water). On vanilla Chernarus 562 of 660
  `river_24_*` and 388 of 460 `stream_14_*` pieces are pitched, the water follows their slope, and
  at the centres of the pieces above 50 m `SurfaceIsPond` is true for 75 of 375 river and 30 of
  384 stream pieces, while the depth is positive for 365 and 312. Over a roadway water face the
  query point goes to model space with its own height and the level is the model y of the face's
  first vertex, so on a pitched piece a query from high above is off by about dy·pitch²: query at
  gameplay heights. `enforce-script-reference` `references/pitfalls-advanced.md` and
  `dayz-physics-engine` point to it, and the README counts 18 vault notes (it said 16, with 17 in
  the folder).
- `dayz-model-pipeline` `references/config-and-packing.md`: on an `ItemBase` flag, a slot added to
  `ProxyBattery_Car`, the class of the vanilla `battery_car.001` proxy, never drew the `CarBattery`
  it held, in three layouts; a `ProxyAttachment` class of the item's own with its own proxy model
  drew it (in game 2026-10-04, one item, slot and battery, fb-20261004-211658-ce25).
  `references/memory-and-selections.md`: a proxy's `.NNN` index does not pick an entry of
  `inventorySlot[]`.
- `dayz-model-pipeline` `references/lods-and-geometry.md`: binarize's `Too many vertices` can come
  from the collision LODs. A building read `CAPACITY_FAIL` with its visual LOD as it had passed,
  once its collision grew from 1,240 to 1,263 pieces per LOD (binarize rev. 163709, 2026-10-03,
  fb-20261003-214733-b967): compare every LOD with the last build that passed before blaming the
  change just made. `dayz-vehicles` `references/binarize-vertex-budget.md`, item 3, points to it.
- `dayz-physics-engine` `SKILL.md`: `PhysicsIsFalling(true)` is not a pure read. A ride command that
  skipped it on the ticks before lifting the body with the gravity off lost the first air tick of
  every take-off (apex 0.44 to 0.61 of vy²/2g); calling it again brought the apex to 1.00 (DayZDiag
  1.30.164014 Exp, 2026-10-06, fb-20261006-165724-db6f).
- `dayz-model-pipeline`: since the DayZ Tools update of 2026-10-15 (Steam build 25460346,
  `binarize.exe` 1.30.164.078) the models you binarize are ODOL v56, like the 1.30 vanilla models;
  before it they were v55 (fb-20261017-234641-96e0). The same MLOD binarized before and after: the
  v56 file has 4 more zero bytes in the model info, and the 8 LOD offsets after them are 4 higher.
  488 vanilla 1.30 models compared with their v54 files put those bytes right after the float
  `odol_reader` reads as `ht_min`; 11 animated vanilla models still fail with them read. A v55
  reader fails on v56, and `tools/dayz-odol-strict` refuses it with `ODOL_VERSION_UNSUPPORTED`.
- Vault note `dayz-wrp-roadgraph-extraction`: in a mod map binarized by the same DayZ Tools (OPRW
  v32) the object records are 64 bytes, the 60 of v29 plus a `uint32` at +60, which was 0 in all
  58,708 records of the one map read (fb-20261017-234641-96e0).
- `dayz-pbo-build`: binarizing with AddonBuilder, the source folder must be named exactly as its
  single-segment `$PBOPREFIX$`. With `-prefix=LFHeli` on folder `LFHeli_OH1`, binarize wrote the
  ODOL under the prefix while FileBank packed the folder name, so the PBO lost all 7 models and the
  log still said "Build Successful" (AddonBuilder 1.0.240639, 2026-10-09). Accept a binarized
  build only when the PBO has one ODOL per `.p3d`. Pipeline inbox fb-20261010-150630-25af.
- `dayz-script-validator`: `ES-MULTILINE-CONDITION-OPERATOR` (WARN) reports an `if`/`while`
  condition whose line ends in `&&` or `||` and goes on to the next line: DayZ 1.30.164014 server
  refused `if ((t >= A && t < B) ||` + `(t >= C && t < D))` with `Invalid statement ')'` and
  `Syntax error` (fb-20261006-030019-e074). WARN: one measurement, vanilla control pending. No such
  header exists in the DayZ-MCP addon (compiles on 1.29 and 1.30) or in the pack's `.c` files.
  231 unit tests pass (227 before); the vanilla control was not run for this change (no vanilla
  tree on the machine that wrote it).
- `dayz-script-validator`: `ES-PROTECTED-METHOD-CROSS-CLASS` (WARN) reports `recv.Method(` where
  `Method` is `protected` or `private` in the addon class that `recv` is declared as (or its addon
  ancestor) and the caller is neither that class nor derived from it, as `PlayerBase.OnRPC`
  calling the protected `LFSK_RideCommand.LFSK_OnServerState` (fb-20261006-002741-28fa). WARN: the
  refusal is measured for protected fields, not methods. A caller or an ancestor whose header a
  directive splits skips the call. 227 unit tests pass (222 before); the
  vanilla control was not run for this change (no vanilla tree on the machine that wrote it).
  It and `ES-CAST-UNRELATED-TYPES` read the lines, methods and class bodies of a file once:
  counting lines from the start of the file at every call kept this rule running past 20 minutes
  on a 10 MB file of a recovered mod (pass over the owner's mods, 2026-10-17). The method regions
  that they and nine older rules read (`shared/method_recognition.py`) no longer collect a
  signature at a line that cannot start one, and join it once: from a `(` that never closes,
  every line ran to the end of the file, and two recovered volumes of binary data (files up to
  20 MB) still passed 20 minutes (second pass, same day). A signature is now read with tables
  built once per file: 135 KB of method headers that a directive splits (`void F(int a,` /
  `#else` / ...), the case of the second Codex review of #113, took 15 s and take 0.02 s. The
  regions are the same as before on 200 000 random files compared.
- `dayz-script-validator`: `ES-UNDECLARED-STATIC-MEMBER` (FAIL) reports `ClassName.Member` and
  `ClassName.Member(` when no addon declaration of the class or of its ancestors names `Member`:
  a lane deleted `ANIM_SWAP_ENABLED` from its own `LFSK_Constants` while seven call sites still
  read it, and DayZ refused the World module on the first boot (fb-20261006-002741-28fa). Judged
  only for a class the addon owns end to end (no declaration, modded or not, outside the addon,
  and every ancestor the addon's own); `modded class` bodies and `#ifdef` branches count as
  declarations, and the methods of `Class` always do: the ten that `1_core/proto/enscript.c`
  declares, the same in 1.29 and 1.30 (until the Codex review of #113 the list was from memory,
  without `StaticGetType` and with an `IsInstanceOf` that `Class` does not declare). 222 unit
  tests pass (217 before); the vanilla control was not run for this change (no vanilla tree on
  the machine that wrote it).
- `dayz-script-validator`: `ES-CAST-UNRELATED-TYPES` (FAIL) reports `X.Cast(y)` where neither X
  nor the declared type of `y` derives from the other: `IngameHud.Cast(mission)` with `Mission
  mission` made DayZDiag 1.29 refuse the Mission module with `Types 'IngameHud' and 'Mission' are
  not related` (fb-20261009-122148-c852). Judged only when `y` is a plain name declared once in the
  same function or as a member of the enclosing class, and the `extends` chains of both classes
  resolve through non-modded declarations in the addon, the vanilla tree or an external root;
  everything else is skipped silently, a class header that a directive splits included (Codex
  review of #113). 217 unit tests pass (210 before); the vanilla control was not run for this
  change (no vanilla tree on the machine that wrote it).
- `dayz-script-validator`: `ES-VARIABLE-NAMED-AS-TYPE` (FAIL) reports a variable, member or
  parameter named as a class, enum or typedef that the addon, the vanilla tree or an
  `--external-scripts` root declares. `bool Debug;` in a 4_World settings class made DayZDiag 1.29
  refuse the module with `Variable name 'Debug' already used as type name`
  (fb-20260928-025254-35c1, corrected by 7ce1); the local `Widget map` of SP-317 is the same error.
  Exact case; a name is judged against the types of its own module and those below it. A file
  outside any `N_Module` folder is judged only against the types of 1_Core and of its own file:
  in a mod recovered without its module folders, the pass over the owner's mods (2026-10-17) got a
  false FAIL for a member `Attachments` against the 5_Mission class. Without a
  vanilla tree the addon's and external roots' types are still judged and the vanilla part is
  listed as SKIP. Commas between template arguments (`Param3<bool, vector, int> x`) and a
  typedef's own name are not declarators: the first vanilla control (2026-10-13) found 104 such
  false findings on 1.29.0.163451 and 109 on 1.30.164014, all of this shape, and none for the
  other six new rules. After the two Codex reviews of #113, a type declared only where it never
  compiles, or only where the name never compiles with it (in another branch of the name's own
  `#ifdef` block, or under the opposite test of a macro the file never `#define`s or `#undef`s), is
  no type for that name; the `<` of a comparison (`bool first = a < b, Debug = false;`) opens no
  template, and a space before a template's `<` (`new Param3 <int, Object, int>(...)`) does not
  make its commas separate declarators. After the fourth Codex review of #113, lines are counted
  once per file: counting from the start of the file for each name that is a type took 42 s for
  64 000 such members on one machine, and takes 1.5 s. After the Codex review of #114, template
  arguments are read once per file: reading the statement again from its start at each comma of a
  declaration took 46 s for 16 000 names in one declaration, and takes 0.05 s. After the Codex
  review of #115, a `<` is read as template arguments only when a `>` closes it before the first
  character a template cannot hold: trying every `<` of a chain of 16 000 shifts with no comma
  took 37 s, and takes 0.04 s. 246 unit tests pass (242 before), four of them on the cost of this
  rule and of `line_tests`.
- `dayz-script-validator`: two FAIL rules from pipeline tickets of SimpleGroup.
  `ES-UNBALANCED-BRACKETS` reports the first `(`, `[` or `{` never closed or closed by another
  kind, and the first closer with nothing to close: `m_Objects.Clear(;` got PASS
  (fb-20261004-040148-403a). Brackets are counted on the text without comments and strings; each
  branch of a preprocessor block starts from the brackets open before it, and a file whose
  branches end with different brackets open, with an unclosed `#ifdef`, or with an unterminated
  string or comment is not judged. `ES-MODDED-ENGINE-CLASS` fails `modded class Transport`, which
  DayZDiag 1.29.163709 refused with `Engine class 'Transport' cannot be modded.`
  (fb-20261005-233046-89d1); Transport is the only class listed until another is measured, and
  `CarScript`/`BoatScript` are the bases to mod. The README now says the validator is a rule
  linter and the engine compile is the only full syntax gate. 202 unit tests pass; the vanilla
  control was not run for this change (no vanilla tree on the machine that wrote it).
- `dayz-texture-pipeline` `references/map-conventions.md`: converting a metallic map into the
  `_smdi` G source. Strykar's community rule replaces the metallic black with #383838 (4 % linear,
  0x38 checked offline); whether the Super shader reads G as sRGB is recorded as not verified, and
  his ImageMagick tool's output (`m·m + 0.2196·(1 − m)`) is derived, not run. `SKILL.md`: an RLE TGA
  and a 16-bit greyscale PNG both fail ImageToPAA with `Loading of img failed` (offline-tested);
  PAA to PNG/TGA works from the CLI. Third-party scripts cited, not vendored.
- `dayz-texture-pipeline` `references/map-conventions.md`: packing the `_smdi` from `_Specular` and
  roughness/gloss (Strykar's SMDI Channel Packer; `Pack_SMDI.bat` read, not run: roughness
  beats gloss when both exist, siblings must share the extension, no `-depth 8`). ImageToPAA forces R and A to
  255 for any `*_smdi.*` name, case-insensitive (TexConvert.cfg plus a round trip), so painting R white is
  redundant. A census of vanilla procedural SMDI (993) finds R = 0 in 564 and the commonest, `color(0,0,1,1)`,
  with G = 0, so there is no neutral "default". TexConvert.cfg labels only colour maps as sRGB, a hint
  against the sRGB reading of #383838.
- `dayz-texture-pipeline` `scripts/normal_convention.py`: proposes whether a normal map is
  OpenGL (Y+) or DirectX (Y-) from two independent readings, and only when they agree; the
  candidate is confirmed another way before a channel is inverted. The albedo reading: the albedo's dark grooves mark the hollows; across a hollow
  d(nx)/dx and d(ny)/dy share their sign in DirectX and oppose it in OpenGL, and the red channel
  calibrates the sign. The curl reading needs no albedo: a height field's slopes have no curl
  under one convention only. Exit 0 with a verdict, 2 `INCONCLUSIVE`, 1 bad input; `--json`
  writes null for undefined numbers. The albedo reading is contributed from LFPowerGrid_dev
  `assets/heater/normal_convencion.py` (commit `a4c6e29`, the Pack owner's; pipeline ticket
  `fb-20260921-164248-a140`) and returns its numbers exactly on the heater maps (red −0.1296,
  green −0.0851, 491,775 pixels); a non-finite correlation is now `INCONCLUSIVE` (the original
  read NaN as DirectX). The cross-family review found the albedo reading wrong, with strong
  correlations, on a surface that curves one way along x and the other along y, and a missing
  weak-correlation test; the curl reading, the agreement rule and both fixtures followed. Its
  second round built known-DirectX maps both readings call OpenGL (a tangent-space bake on a
  sphere patch, undersampled tileable detail) and a weak-channel mutant the tests missed: the
  output became a candidate to confirm, and one-weak-channel tests followed. Its third round
  found that a raking light parallel to U renders a map and its inverted-green copy alike: the
  docs now say that the light must cross V and the inverted copy must read the known groove as a
  ridge, and that renders that look the same are inconclusive. A product test on vanilla maps
  (2026-10-04) found that an `OpenGL` candidate cannot tell an inverted green from a red inverted
  against the relief; the docs say to check red on a known joint first. The same test found a
  vanilla map whose curl residuals sat half a quantization step apart read OpenGL: the curl
  reading now abstains unless its two medians differ by more than one 8-bit step of the normal
  (2/255), a heuristic floor rather than a bound on rounding noise. A second product test found a flat brick decal and a cloth bag that read OpenGL with
  readings that agree on the whole map but not block by block: a candidate now also has to hold
  across a 6×6 grid of blocks, with at most 1 block in 10 against it for the curl reading and
  1 in 3 for the albedo reading. On 284 vanilla pairs never used to design that check it gave
  157 `DirectX`, 119 `INCONCLUSIVE` and 8 `OpenGL`, all 8 OpenGL-consistent by their own
  features; one design-sample map (`kancel_008_nohq`, DirectX by its glass panes) still reads
  OpenGL with stable blocks. Over the three samples that is 1 wrong candidate in 502, no N1 error
  and about 41 % `INCONCLUSIVE`; the Pack owner accepted that rate on 2026-10-04, and maps that mix
  the two conventions inside every block are documented as a known limit. The review of that
  version found that an inverted-green copy could break a tie only on one side: the normal is now
  decoded as (2c − 255)/255, which negates exactly, so the copy always gives the opposite verdict
  and the same block counts. On the heater both
  readings say DirectX (curl residuals 0.013 against 0.024), not confirmed another way; nothing
  was checked in game. SKILL.md rule 3, `map-conventions.md` and `validation-checklist.md` point at it.
  `tests/test_normal_convention.py` (40 tests) encodes synthetic height fields as DirectX and as
  OpenGL and reads them back; nine mutants of the detector, nine of the floor and twenty-nine of
  the block check, the decoding and the readers' masks each fail it. It skips where numpy
  or Pillow is missing, as on the CI runner. The ticket's second script (`uv_convencion.py`,
  V convention of a validated p3d) is not part of this change.
- `dayz-mcp-verify`: one section ported from the installed copy (added 2026-10-04, written by the
  orchestration session that ran a seed-and-prune strike scenario against an LFPowerGrid PR) and
  corrected in the review of PR #105: "A server HANG is bounded by log tails first" — read both log
  tails of the run and start from the one that carries the markers (in that run the RPT tail ended
  in world-streaming warnings and the markers were in `script*.log`); the interval between the last
  printed stage and the first missing one is a candidate until the source and the run's logs
  confirm the markers' order and obligation, that they belong to the same flow and to this run,
  and that their emission is visible (otherwise instrument the stages' entries and exits; a
  missing stage proves lack of observed progress, not where the server spins); verify the
  candidate region's loop structure in source before suspecting it; and a scenario bisect within
  one revision yields a candidate sub-path, while only a controlled comparison between revisions
  (same scenario, one variable) is evidence of a regression, so the attribution to the newest
  change stays unproven and the merge on hold until that comparison closes.
- `dayz-animation-pipeline` `SKILL.md` adds two measured write-ups from LFSkateboard test R1c
  (DayZDiag 1.30.164014 Exp, 2026-10-06, server and one client on one machine). A paragraph with claim
  `CLAIM-ANIM-VANILLA-GRAPH-INGAME-130` (`runtime_verified`): a ride `HumanCommandScript` on the vanilla
  player graph bound `MovementSpeed`, `MovementDirection` and `LookDirX` with `BindVariableFloat`,
  `Stance` with `BindVariableInt`, `Look` with `BindVariableBool`, `CMD_Jump` and `CMD_Land` with
  `BindCommand` and `TagFall` with `BindTag`; the 12 bind lines of six rides returned the same ids on
  server and owner client, none −1; `PreAnim_CallCommand(CMD_Jump)` took the graph into `FallMaster`,
  its jump-and-fall state machine (`TagFall` seen in both landed flights on each side, and in a flight
  whose build left the body on the ground; the probe reads only the tag, so which state played was not
  read); and with `MovementSpeed` written every `PreAnimUpdate` (0-3) and the matching
  `GetCurrentMovement()` override, the walk, run and sprint sources played. R1c alone does not separate
  those two inputs; test R1 the night before, with the same override and no `MovementSpeed` write, stayed
  on the idle clip, which points at the write without isolating it. A subsection with claim
  `CLAIM-ANIM-SYNC-EVENTS-130` (`runtime_verified`): a clip that replaces a walk, run or sprint sync
  source needs the four foot events of its line (`Walk` or `RunSprint`), in the line's cyclic order —
  without them the logged pose stopped moving (the pelvis read the same position on 50 of 53 state
  lines while rolling, pushing and turning at 0.5-6.5 m/s; the log has only pelvis and head positions
  and toe distances); with them it moved. The other sync lines carry other events, and neither they nor
  a clip with the events out of order were tested.
- `dayz-physics-engine` `SKILL.md` adds to its Player CCT section "Lifting the player from a
  `HumanCommandScript` needs the controller's gravity off" (measured in game, DayZDiag 1.30.164014 Exp,
  LFSkateboard test R1c, 2026-10-06), claim `CLAIM-PHYS-SCRIPTCMD-GRAVITY-130` (`runtime_verified`). A
  ride command integrated its own ollie (vy 2.69 m/s at take-off) and passed `dy` as the y of
  `PrePhys_SetTranslation`, which is local space, with a `PostPhys_SetPosition` pin past 3 cm of error.
  With gravity on, the default, the body did not rise: the first air tick ended 0.088 m under the
  integrated height, and 0.2 s into the flight, pin already on, the server read the body 1 cm under its
  take-off height where the integration asked for about +0.34 m. With
  `Human.PhysicsEnableGravity(false)` from take-off to landing — the only script change — the body
  followed the translation; the server never needed the pin, and the owner client's root peaked at
  0.996 and 1.001 × vy²/2g in the two landed flights. The command switched the gravity back on at the
  landing and in `OnDeactivate`, and after the landing the rider rolled down a slope again. Not
  measured: a remote observer, flights longer than the 0.6 s these lasted, and fall damage after a
  flight with the gravity off.

### Changed

- The pack is consolidated for DayZ 1.30 stable. 1.30 reached stable on 2026-10-15 (1.30.164078),
  and the owner's stable install has run 1.30.164200 since 2026-10-21. On 2026-10-28 every vanilla
  script citation (a `.c` file, or `scripts\config.cpp`) in the skills, the `knowledge/` notes,
  `product-spec.md` and `compatibility-matrix.md` was re-checked against 1.30.164200 and moved with
  the text it cites, where some build has that text; `history/` and this changelog keep the lines
  of their dates. Citations of the game's data files were re-checked where the re-check could
  read the cited file on 1.30.164200; "Data files" in `_shared/dayz-conventions.md` says how, and
  which may still give an older tree's line. The claims on those lines move with them, and
  `sources/source-map.json` is resealed.
  - `_shared/dayz-conventions.md` gains "Vanilla line numbers: which build". A citation with no
    build named, or with an `exp\` path (the folder of the first 1.30 extraction, 1.30.164014),
    gives the 1.30.164200 line; one labelled `1.29`, or inside a "hasta 1.29" note, or of a file
    only 1.29 has (the `.agr` sub-graphs), the 1.29 line; one labelled with another build, that
    build's line. Measurements keep the build they were made on, and claim records the build they
    were verified on: the re-check moved citations and claim line ranges, and repeated no
    measurement.
  - A citation whose text 1.30 no longer has keeps its 1.29 line and is labelled `1.29` (the 1.29
    `construction.c` in `dayz-basebuilding`, for one). Where the cited code changed in 1.30, the
    text now says what 1.30 does: `CarFluid` is an alias of `ETransportFluid`, the class a ruined
    wheel becomes is derived from its name, `THERMAL_BIAS` takes index 11 of the player stats, the
    camera reads its look limits from the native `GetLookLimits`, the item sounds started in one
    frame go in one RPC, `LocalTakeEntityAsAttachmentEx` is obsolete and `Man` no longer overrides
    it, and the 1.29 fix for lights left on after the driver gets out finds nothing to fix on 1.30.
  - The headings of the 1.30 sections say "DayZ 1.30", not "DayZ 1.30 Exp"; the companion files
    keep their `dayz-1-30-*.md` names, which other files link to. The README's build coverage and
    the compatibility matrix say what was re-checked on 1.30 stable; the matrix levels are still the
    ones measured on 1.29.0.163451.
- What 1.30.164200 changed, found by the re-check and written where each skill covers it:
  - `enforce-script-reference`: `vector.Cross`, a script method in 1.30.164014 and 1.30.164078
    (`EnConvert.c:239-246`), is gone.
  - `dayz-mod-workflow`: `NVTypes` gains `NV_OPTICS_UNDERGROUND_DAY` and
    `NV_OPTICS_UNDERGROUND_SANDSTORM_DAY` in the middle of the list, so every value after
    `NV_OPTICS_UNDERGROUND` has a new number.
  - `dayz-doors`: the `Slot_Att_CodeLock*` slots' `displayName` is `#STR_CfgVehicles_codelock0`,
    not `#STR_CodeLock0`.
  - `dayz-basebuilding`: a construction part reads the int `toggle_utility_part_update` where
    1.30.164014 read the text array `utility_build`.
  - `dayz-motorbikes`: both vanilla bikes declare their front and brake reflector materials,
    `Motorbike_02_ColorBase` renames its light selections, and the bikes register their front light
    on its own index again and no longer gang tail and brake lights. The status list is re-read on
    1.30.164200, `references/sources.md` adds the line counts that differ, and the dayz-mcp note
    says that the bridge still drives only a `CarScript`.
  - `dayz-environment-hazards` and `dayz-underground`: the Nasdara map is installed
    (`nasdara\addons\`, 24 PBOs and the encrypted `worlds_nasdara.ebo`, which was not opened), where
    1.30.164014 had only a 6-file `data_nasdara.pbo`. The sickness-icon defect, which changed on
    1.30.164078, is still there.
  - `dayz-weapons`: W-STAGING1 is re-checked. On 1.30.164200 the SCARL, Luger, LeeEnfield and
    MP18, their magazines and the P1907 bayonet ship with their models and configs in
    `nasdara\addons\weapons_nasdara.pbo` (prefix `DZ\weapons_takistan`), not in `weapons_firearms`
    or `weapons_pistols`, and the vanilla Nasdara `types.xml` spawns them, so "no model and no config
    class" holds for 1.30.164014 only. `references/dayz-1-30-weapons.md` lists their classes: two
    config parents are not the script ones (`SCARL_Base` and `MP18_Base` inherit `Rifle_Base`).
    Spawning them in game was not tried.
  - `dayz-ui-development`: `day_z_hud.layout` gives its widgets' names in `Name` lines instead of
    their headers, so it grew from 5,176 lines on 1.30.164014 to 5,468 and its citations moved
    (1.30.164078's layouts were not checked). It also rounds 115 colors, positions and sizes to
    three decimals, and its 12 `mtl_down` images have `mode blend` where they had `mode additive`.
    `references/layout-format.md` describes both forms, says which vanilla layouts use each, and
    how the pack parser reads the `Name` form.
- The line numbers move to 1.30.164289, the stable build since the Steam update of 2026-11-04
  (`DayZ_x64.exe` 1.30.164.289). On 2026-11-09 the two builds were compared file by file.
  1.30.164289 changes 27 of the 3,076 script files, all `.c`, and keeps `scripts\config.cpp`; in
  its data PBOs none of the 42,357 entries that the 2026-10-28 re-check extracted changed
  (configs, layouts, XML, `.agf`, `.rvmat` and the rest), and 2,143 `.p3d` models, four
  `navmesh.nm` and `ChernarusPlus.wrp` changed size and were not compared. The citations of the
  27 files in the skills, the `knowledge/` notes, `product-spec.md` and `compatibility-matrix.md`
  move to their 1.30.164289 lines (190 by a line alignment of the two versions of each file,
  the rest by hand), and claim line ranges move with the text. `_shared/dayz-conventions.md`
  §Vanilla line numbers: which build lists the 27 files and reads a citation with no build named
  as a 1.30.164289 line; the README's build coverage, the compatibility matrix and the 1.30
  notes at the top of the companion files say so.
- What 1.30.164289 changed, written where each skill covers it:
  - `dayz-environment-hazards`: heat stroke. Phase 2's `OnDeactivate` decrements the disease
    count and phase 1's no longer does, so the sickness-icon defect is fixed; phase 2
    deactivates below 0.38 (`STAGE_DEACTIVATION_BUFFER = 0.02`), not at 0.4, and runs
    `OnActivate` again on reconnect; phase 4 does 0.01-0.15 health damage per tick, not
    0.01-0.35. `THERMAL_BIAS_POSITIVE_HC_DECREMENT` is 0.0002 (was 0.0001) and
    `THERMAL_BIAS_POSITIVE_HC_LOW_INCREMENT` 0.0002 (was 0.00022); `HeatComfortMdfr` lowers the
    bias of a player with high water through the new `RecoverThermalBias`; and washing the head
    again while its 30 s resistance runs no longer lowers the bias or restarts the 30 s (it still
    reduces eye irritation and wets the clothes).
  - `dayz-physics-engine`: `CollisionFlags` starts with `NONE = 0`, which moves every other value
    up by one.
  - `dayz-doors`: `Land_WarheadStorage_Main` and `Land_WarheadStorage_Bunker_Facility` override
    the `DoorManipulationParams` form of `CanDoorBeOpened`, not the `int` form.
  - `dayz-basebuilding`: a construction part no longer reads `item_falling_data`. The box in
    which items fall when the part goes is built from its `collision_data` plus margins by part
    category, and the new int `item_fall_trigger` (default 1) takes a part out of that check
    with `0`.

- `dayz-test-ingame`: `CLAIM-SIGN-NEGATIVE-CONTROL` adds that another build's PBO only works as a
  signature negative control when the two builds differ in an entry the signature covers. Arma2Quad
  v1.0.3-rc (2026-11-05), which differed from v1.0.2 only in `Arma2Quad_body.p3d` and the PBO
  trailer, answered `is OK` with the v1.0.2 PBO next to its new `.bisign`; its `.c`-byte control
  answered `is wrong`. For a change that only touches models or textures, the `.c`-byte control
  is the one that can fail.
- `dayz-script-validator`: the vanilla control is measured on DayZ 1.30.164289 stable
  (`DayZDiag_x64.exe` 1.30.164.289, the Steam update of 2026-11-04). On that tree it failed only
  on the tree's digest: the validator reported the same 15 errors and 424 warnings as on
  1.30.164200, with the same count for each rule in each file. The patch changes 27 of the files
  the validator reads, all `.c` (base building, the code lock, the diag menu, heat stroke,
  `game.c`, `playerconstants.c`, `miscgameplayfunctions.c` and others), and adds or removes none.
  Twelve warnings only moved, because lines were added or removed above them, and a line
  alignment of the two versions of each file maps all twelve: two `ES-CTX-READ-UNCHECKED` in
  `4_world/plugins/pluginbase/plugindiagmenu/plugindiagmenuclient.c` and two
  `ES-CTX-READ-UNSUPPORTED-PATTERN` in `plugindiagmenu.c` (+1); seven
  `ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN`, two in `4_world/classes/constructionbase.c` (+64), three in
  `4_world/entities/itembase/basebuildingbase.c` (-1) and two in `basebuildingbase/fence.c` (+14);
  and one `ES-GETTYPE-EXACT-MATCH` in `4_world/static/miscgameplayfunctions.c` (+6). None of the 15
  baseline errors is in a changed file. The baseline names that build and the digest `fd826b40`
  over 3057 files, as before; its 15 entries, their notes and its warning counts are unchanged.
  The 1.30.164200 tree, rebuilt from `P:\scripts` with the 27 old files put back, still passes
  against the old baseline (digest `d24552ff`) with this validator. The `--update` run and the
  check after it took 194 and 181 seconds by the wall clock on the owner's PC on 2026-11-05.
- `dayz-script-validator`: the vanilla control is measured on DayZ 1.30.164200 stable
  (`DayZDiag_x64.exe` 1.30.164.200). On that tree it failed only on the tree's digest: the
  validator reported the same 15 errors and 424 warnings as on 1.30.164078, with the same count
  for each rule in each file. The patch changes 68 of the files the validator reads and adds 14
  (13 under `1_core/workbenchapi/`, and `constructionpartrebuildinvertedsupport.c`); it removes
  none, and the new files report nothing. Eleven warnings only moved, because lines were added or
  removed above them: six `ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN` in `3_game/vehicles/transport.c`
  (+3, `HasCrew()`), two in `4_world/classes/constructionbase.c` (+41 and +49), two in
  `4_world/plugins/pluginmanager.c` (+1) and one `ES-GETTYPE-EXACT-MATCH` in
  `4_world/static/miscgameplayfunctions.c` (-62). The 22 findings in changed files (1 error, 21
  warnings), mapped through a line alignment of the two versions of each file, land exactly on
  the ones reported now. Of the 14 files with a baseline error only `environment.c` changed, at
  lines 696-697; its note cites lines 1-3, which did not. The baseline names that build and the
  digest `d24552ff` over 3057 files (3043 before); its 15 entries, their notes and its warning
  counts are unchanged. With the current validator the 1.30.164078 tree still passes against the
  old baseline, so none of this comes from the rule changes since 2026-10-17 (#121 to #123).
  Alone, the `--update` run and the check after it took 181 and 244 seconds by the wall clock on
  the owner's PC on 2026-10-24.
- `dayz-vehicles` `references/binarize-vertex-budget.md` item 2 and invariant 27 (SP-468): the
  offline vertex bench calls `binarize.exe -always <src under P:\> <out>` with no `-addon`. In the
  H2R import (2026-10) a variant of that call, its source outside `P:\`, waited about 5 min before
  loading its first model, and three days later, other processes busy, gave no ODOL in 30 min; with
  a dedicated `-addon` folder, as AddonBuilder passes one, the first model loaded within a second
  and all six builds converted their 8 models. A call with its source under `P:\` was not timed.
  Why the wait grew is not established, and that binarize walks `P:` meanwhile is inferred, not
  traced. Item 2 and invariant 27 keep the validated call, say that its 25/25 validation ran without
  `-addon`, and add `-addon` as [DESIGN] advice, untested for a source under `P:\` and with only
  `PASS` run so far; item 2 also says the bench's ODOLs came out with every material empty, and the
  reference's header scopes the new runs. `dayz-pbo-build` SP-155 rule 1 adds the direct-call case
  and the stall's signal, rule 3 names the stall, and rule 5 records the H2R import as a confounded
  case of a texture missing on its own: with and without `-addon` the same 65 `.rvmat` were not
  loaded and every material entry of the 8 ODOLs came out empty, while the mod's `.rvmat` sat at
  their cited path. The unstaged vanilla textures they name, the source outside `P:\` and what the
  direct call lacks against AddonBuilder are left as unmeasured leads. `dayz-model-pipeline`
  `references/py3d-direct-generation.md` points from its LFQuad note to that case.
- `dayz-script-validator`: `ES-MULTILINE-CONDITION-OPERATOR` is FAIL, no longer WARN. It was
  WARN on one measurement with the vanilla control still to run; the control has since found
  nothing for it on 1.29.0.163451 (review of #113) or on 1.30.164078 stable (#117), and its ticket,
  fb-20261006-030019-e074, asked for an error.
- `dayz-script-validator`: the vanilla control is measured on DayZ 1.30.164078 stable. Its
  baseline came from 1.29.0.163451, and on 1.30 the control failed on the tree's digest and on 13
  errors in four files that the game compiles, all of them at code that 1.29 does not have. Ten are
  `ES-SYNCVAR-CONTRACT` on `building.c` (see Fixed). The other three are allowed by name, each with
  its reason: `INPUT-ENCODING-ERROR` on `3_game/global/world.c`, whose only byte that is not UTF-8
  is a cp1252 0x99 (™) in a block comment at line 127, and `ES-EMPTY-IFDEF` on
  `4_world/classes/environment/environment.c:1-3` and
  `4_world/classes/bunkerbroadcasthandler.c:338-340`, an `#ifdef DIAG_DEVELOPER` and an
  `#ifdef ENABLE_LOGGING` that hold only a comment, the first at file level and the second inside a
  method. DayZDiag defines both macros on server and client: in the dayz-mcp v1.4 release game
  (DayZDiag 1.30.164078), the script logs of both list `DIAG_DEVELOPER` and `ENABLE_LOGGING` among
  the defines of every script module, so World compiled both blocks with their macro set, and both
  processes ended normally, against the segfault that `pitfalls-advanced.md:66` describes. The rule
  stays live until a mod measures that claim (pipeline inbox dada). The `input.c`
  note cited line 266, the `#ifdef PLATFORM_PS4`, for the declaration at 272. The
  new baseline has 15 errors and 424 warnings over 3043 files (12 and 416
  over 2806), with the same findings and digest in two runs: `ES-CTX-READ-UNCHECKED` goes from 77
  to 82, `ES-CTX-READ-UNSUPPORTED-PATTERN` from 22 to 23, `ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN` from
  254 to 260 and `ES-GETTYPE-EXACT-MATCH` from 40 to 36. `tree.dayz_build` now names the measured
  build; `sources/source-map.json` keeps 1.29.0.163451, the build the pack is anchored on. The
  seven validator rules added above report nothing on the 1.30 tree. Full runs there took 132 to
  217 seconds on the owner's PC on 2026-10-17, and a run of the control on the 1.29 tree took 167
  seconds there the same day; the 1.29 baseline recorded 86 on 2026-08-18. Pipeline inbox 818e.
- `dayz-animation-pipeline` `SKILL.md`: the section heading now reads "Locomotion in scripted commands:
  driving the vanilla graph (added 2026-06-11, measured on 1.30 Exp 2026-10-06)". The 2026-06-11
  paragraph (LFSlidingFloor, `GetCurrentMovement()` override) ends with a dated qualification: on 1.30
  Exp, with that override alone LFSkateboard's ride command left the graph on the idle clip, and with a
  `MovementSpeed` written as well the walk, run and sprint sources played, a comparison that points at
  the write without isolating it. The paragraph corrected 2026-10-04 (LFSkateboard), claim
  `CLAIM-ANIM-VANILLA-VAR-BIND-130` (`source_verified`), replaces its closing [DESIGN] sentence: both
  routes are measured in game as of 2026-10-06 — the binds hold on the server and on the owner client,
  `PreAnim_CallCommand(CMD_Jump)` takes the graph into its jump-and-fall state machine, and
  `MovementSpeed` written every `PreAnimUpdate`, with a matching `GetCurrentMovement()`, gets the walk,
  run and sprint sources — and only the continuous `MovementDirection` blend stays
  [DESIGN]: it was bound and written (the lean × 85), but the test lap leaned only while pushing, so
  there were no rolling samples at full lean and its continuous blend was not isolated.

### Fixed

- README and `AGENTS.md` give the number of skills, 44 (they said 42), and the README skill index
  lists the skills of #146, which it did not.
- The skills no longer call 1.30 "Exp" where they mean 1.30 as it is now: the descriptions of
  `dayz-basebuilding` and `dayz-weapons` ("Also 1.30:"; the Nasdara weapons are script-only on
  1.30.164014 and ship in `weapons_nasdara.pbo` since 1.30.164200), the pointers and rows of the
  `SKILL.md` of `dayz-ai-patterns`, `dayz-basebuilding`, `dayz-characters`, `dayz-model-pipeline`,
  `dayz-particles`, `dayz-physics-engine`, `dayz-sound-system`, `dayz-ui-development` and
  `dayz-weapons`, and the labels of 1.30 features in `dayz-animation-pipeline`, `dayz-clothing`,
  `dayz-particles`, `dayz-pbo-reverse-engineering`, `dayz-persistence`, `dayz-physics-engine`,
  `dayz-sound-system`, `dayz-ui-development` and `enforce-script-reference`. What was measured or
  first seen on 1.30.164014 Exp still says so, and what describes that install names the build
  (`dayz-basebuilding`, `dayz-doors`, `dayz-mod-workflow`, `dayz-particles`). `product-spec.md` and
  `compatibility-matrix.md` now say that 1.29 was the stable branch until 2026-10-15.
- `dayz-animation-pipeline` (`SKILL.md`, `references/player-skeleton.md`) and `dayz-physics-engine`
  (`references/dayz-1-30-ragdoll-and-fall.md`): the eleven masses of vanilla `human.ragdoll` add up
  to 73.9 kg, not 73.8.
- README §4 said that every playbook is the author's and MIT. It now names the two ported skills
  of #146 and their licences (`task-observer`, CC BY 4.0, modified; `systematic-debugging`, MIT),
  and `THIRD_PARTY_NOTICES.md` lists both.
- Citations that matched their text on no build, found by the re-check, now point at it:
  `dayz-physics-engine` `SKILL.md` gives the 1.29 ground fallback of the action cursor at
  `actiontargets.c:324-325` (not `:329-331`), and `references/fisica-engine-deep-dive.md` the
  1.30.164200 one at `:383-384` (not `:329-331`) and `res.hierLevel > 0` at `:271` (not `:249`);
  `dayz-animation-pipeline` `references/anim-graph.md` gives the `.unnamed` group at `zoW.ast:4`
  (not `:643`) and lists the `Facial` group of `player_main.ast` with the other migrated names.
  `dayz-vehicles` `references/proxies-and-get-in.md` gives the `OnDebugSpawn` hook at
  `entityai.c:3955` and the `OnDebugSpawnEx` that calls it at `:3937-3939`. Data citations too:
  `skeletons.anim.xml` has `EntityPosition` at `:5` and `LookAt` at `:17` (not `:4` and `:18`) and
  the bones marked `To Be removed` at `:293-302` (`dayz-animation-pipeline` and
  `knowledge/vault-notes/dayz-animations-creatures-weapons.md`), and the 1.29 `player_main.aw` and
  `player_main.agr` have `#eventtable` at `:137` and `CMD_Modifier_Additive` at `:48` (not `:136`
  and `:47`). Config lines counted in another extraction now give the DeRap line of 1.30.164200
  where the re-check reached them: the `Fence` blocks in `dayz-basebuilding`
  `references/config-contract.md`, `CivSedanWheel` in `dayz-vehicles` `SKILL.md`, the zombies'
  `enfanimsys` in `dayz-characters` `SKILL.md` and the two `reloadAction` lines of
  `DZ\data\config.cpp` in `dayz-animation-pipeline`. Ranges that began or ended one line off on
  their own build now cover the code they cite: `OnDebugSpawn` in `civiliansedan.c` (`dayz-vehicles`
  `references/proxies-and-get-in.md`), `GetTime` in `game.c` and `IsSetForDeletion` in `entityai.c`
  (`enforce-script-reference` `SKILL.md` and `references/pitfalls-advanced.md`), and
  `GetQuantityMax` in `ItemBase.c` (`dayz-basebuilding` `SKILL.md`). Ranges that stopped short of
  what they cite now take it in: `PhysicsSetSimpleDeath` with the ragdoll API in `human.c`
  (`dayz-physics-engine` `references/dayz-1-30-ragdoll-and-fall.md`), the cursor's `RaycastRVProxy`
  call in `actiontargets.c` (`references/fisica-engine-deep-dive.md` and `dayz-mcp-verify`
  `SKILL.md`) and the long horn alias in `actioninput.c` (`dayz-vehicles`). `ITEM_SOUNDS_MAX` is
  cited where `itembase.c` declares it (`dayz-sound-system` `SKILL.md`), and `CMD_Modifier_Additive`
  where the 1.29 `Locomotion.agr` applies it (`dayz-animation-pipeline` `references/anim-graph.md`
  and the vault note). The size of the cursor's cone is cited where `actiontargets.c` declares it
  (`dayz-mcp-verify` and `dayz-physics-engine` `SKILL.md`, which cited its `DrawDebugRay`), and
  `dayz-feature-spec` `references/spec-template.md` cites the `DamageZones.Engine` that the wheeled
  config declares for `OffroadHatchback`, not a script line that reads it. Nine pointers to a "DayZ
  1.30 Exp" section that `dayz-mcp-verify`, `dayz-mod-workflow`, `dayz-pbo-build` and
  `dayz-test-ingame` do not have now point at the 1.30 note at the top of each skill and its
  companion file. Citations whose text no build has, such as the `enwidgets.c` lines of
  `dayz-ui-development` `references/LFPG_UI_KnowledgeBase_v3.md`, are left as they were.
- `dayz-realistic-animation-director` (`SKILL.md` and `references/domain-gates.md`) and
  `dayz-animation-pipeline` `references/anim-graph.md` said that 1.30 removed `SurrenderDummyItem`.
  The class is still there, marked obsolete (`surrenderdummyitem.c:1-2`): 1.30 no longer puts it in
  the hands, and only the obsolete `CheckEmoteLockedState` reads it (`EmoteManager.c:1211-1214`).
- `dayz-persistence` (`SKILL.md` and `references/vanilla-stream.md`) and `rigorous-data-audit`
  `SKILL.md` said that `EntityAI.OnStoreSave` writes nine energy fields. It writes eight, on 1.29 as
  on 1.30 (`entityai.c:2917-2948`), and the stream simulator in `tests/persistence/` now writes
  eight too.
- Short citations (a line number with no file) that the re-check missed, because they were left at
  an older build's line or sat under a citation of another file, now give the 1.30.164200 line or
  name their file: `dayz-ui-development` `references/vanilla-menus-map.md` (the menu factory, the
  pause and inventory menus, the HUD and its flags, and four lines under a citation of another
  file),
  `dayz-basebuilding` (`SKILL.md`, `references/entity-lifecycle.md` and
  `references/persistence-audit.md`), `dayz-aviation`, `dayz-vehicles` (`SKILL.md` and
  `references/dayz-1-30-vehicles.md`), `dayz-motorbikes`, `dayz-weapons`, `dayz-sound-system`,
  `dayz-physics-engine` (`SKILL.md`, `references/fisica-engine-deep-dive.md` and
  `references/dayz-1-30-ragdoll-and-fall.md`), `enforce-script-reference` (`SKILL.md` and
  `references/dayz-1-30-enforce-script.md`), `dayz-environment-hazards` (`SKILL.md` and
  `references/sources.md`), `dayz-mcp-verify` and `dayz-underground`
  `references/underground-triggers.md`. Where 1.30 moved the code, the citation follows it:
  `dayz-aviation` cites the vital-parts check that 1.30 runs through
  `Transport.CheckVitalItemCallback`, not the obsolete `CarScript.CheckVitalItem`;
  `dayz-basebuilding` `references/entity-lifecycle.md` says that 1.30's `CanDismantlePart` and
  `CanDestroyPart` also require `SupportRemovalCheck`, and gives as 1.29 the `OnFinishProgressServer`
  with the "redundant at this point" comment; `dayz-basebuilding` `SKILL.md` gives the slot caps of
  `scripts\config.cpp` at their 1.30.164200 lines. `dayz-particles` `SKILL.md` cites the whole
  small-area branch of `effectarea.c` (`:348-386`), and `dayz-environment-hazards` `SKILL.md` says
  that the six-file Nasdara PBO was that of 1.30.164014.
- More of the same, found by a review of that sweep: `dayz-physics-engine` `SKILL.md` gives 1.30's
  comment "Old system for handling player death state" to `PhysicsSetSimpleDeath`
  (`human.c:1448-1449`), not to `PhysicsSetRagdoll`, and `references/fisica-engine-deep-dive.md` says
  that its block of `Human` physics lines gives 1.29's lines, and names `human.c` and `scriptmodel.c`
  next to three short citations. `enforce-script-reference` `SKILL.md` gives the 1.29 lines of the
  `#ifdef BOT` case (`ActionManagerClient.c:754-760`), where it called the 1.30 ones 1.29's, and cites
  the whole `SetIsInThirdPerson` (`dayzplayerimplement.c:307-310`); `dayz-sound-system` `SKILL.md`
  cites the whole `SetCurrentLocalPosition` override of `EffectSound` (`:746-754`, 1.29 `:742-750`);
  `dayz-basebuilding` `references/persistence-audit.md` gives the failsafe relock at
  `basebuildingbase.c:303` in its checklist too, which said `:314` (the 1.29 line). `dayz-aviation`
  `SKILL.md` (`RFFSHeli_Core.c:1892`), `dayz-basebuilding` `references/config-contract.md` and
  `references/persistence-audit.md`, and `dayz-ui-development` `references/vanilla-menus-map.md` name
  the file of short citations that had none in their item.
- Four citations that list lines with `/` gave 1.29 lines after the first, because the
  2026-10-28 re-check moved only the first number. `miscgameplayfunctions.c:1329/1345/1353`
  (`knowledge/DAYZ_TECHNICAL_NOTES.md`), `game.c:708/710` (`enforce-script-reference`
  `SKILL.md`), `carscript.c:552/577/845` (`dayz-vehicles`
  `references/network-physics-ownership.md`) and `carscript.c:1776/1783`
  (`knowledge/vault-notes/dayz-vehicles-crossproject.md`) now give 1.30.164289 lines. In
  `dayz-environment-hazards` `references/thermal-heatstroke.md` the short citations of the
  heat-stroke phase table and of the head-washing section name their file (`HeatStroke.c`,
  `ActionWashHeadWettingClothesBase.c`); by the convention they read as lines of
  `ModifiersManager.c`, the full citation before them.
- `dayz-script-validator`: a `scripts/shared/vanilla_index.json` built from DayZ 1.29 and left in
  a checkout turned the vanilla control red on 1.30 (fb-20261105-021157-4c83). The index keys
  override signatures by method name only and kept 1.29's `InitIcon(icon, item, pos_x, pos_y)`, so
  `ES-OVERRIDE-PARAM-NAME-MISMATCH` failed four parameters in each of the 1.30
  `5_mission/gui/inventorynew/containeditems/genericicon.c:9` and `slotsicon.c:3`, which the
  committed validator, without an index, passes. Nor could the index be rebuilt on 1.30:
  `build_vanilla_index.py` read the tree as strict UTF-8 and stopped on the cp1252 trademark sign
  (0x99) in a comment of `3_game/global/world.c`, in 1.30.164200 and 1.30.164289. It now decodes
  with replacement, as the detectors read that tree, and indexes the file. `vanilla_control.py`
  measures the validator without an index, so when one is loaded it SKIPs (exit 2) and names the
  file, before it compares or `--update` writes a baseline. A file the loader rejects (not JSON,
  another schema) is not loaded and does not count. The control's CLI tests now point the loader
  at an empty temporary directory, so they do not depend on an index in the checkout. 341 unit
  tests pass (336 before).
- Citations of files this pack does not ship now say so. `_shared/dayz-conventions.md` gains
  "Citation placeholders: `[PROJ]`, `[SKILLS]`, `<project>_dev/...`": what each token means, and
  that a `[PROJ]` or `*_dev` citation records provenance, not a file you can open. The project-only
  scripts and files cited in `blender-animation` `references/dayz-handoff.md`,
  `dayz-animation-pipeline` `references/weapon-anim-authoring-viewer.md`, `dayz-vehicles`
  `references/vehicle-structural-parity.md` (which now points at the pattern in `dayz-p3d-audit`
  `references/vehicle-killers.md`), `dayz-weapons` `references/p3d-selection-contract.md`,
  `enforce-script-reference` `SKILL.md` and `rip-vehicle-import` `SKILL.md` are marked as not
  shipped, and `rigorous-data-audit` `index.md` replaces its links to the 11 per-skill audit
  reports, which are not in the pack, with a note. Contributed by @kinkurono-dev (#135).
- Paths that pointed at the wrong place: Route C's exporter is the skill's own
  `scripts/seanim_export.py` (`weapon-anim-authoring-viewer.md`, `dayz-handoff.md`), and the viewer
  builder `dayz-handoff.md` cites is `dayz-animation-pipeline/scripts/build_viewer.py`;
  `dayz-mod-workflow` `SKILL.md` cites the validator's tables at
  `tools/dayz-script-validator/scripts/shared/vanilla_reference.py` and names the
  `dayz-ui-development` skill in full; its `references/audit-escalation.md` reproduces a bug with
  `dayz-test-ingame`, since the pack has no `dayz-launch-test`. The two claims after the new line in
  `weapon-anim-authoring-viewer.md` (`CLAIM-ANIM-ROUTEC-RIG-FRAMES`,
  `CLAIM-ANIM-ROUTEC-FBX-INGAME`) move down one line. Contributed by @kinkurono-dev (#135).
- Line numbers that had drifted, found while reviewing #135: `dayz-animation-pipeline`
  `references/anim-graph.md` gives the 1.30 ragdoll prototypes at `human.c:1449`, `:1451` and
  `:1452` (not 1448 to 1450), and `blender-animation` `references/dayz-handoff.md` quotes
  `weapon-anim-authoring-viewer.md` at its current lines (Route A 184-186, Route C 187-193, the quat
  convention 188-190, the switch to the JD rig 171-172).
- `dayz-vehicles` `references/dayz-1-30-vehicles.md` and `SKILL.md`, `dayz-motorbikes`
  `references/vehicle-1.30-refactor.md`: what porting a 1.29 quad (LFQuad) to DayZ 1.30.164200
  stable found, read in the 1.30.164200 and 1.29 scripts on 2026-10-26.
  - `CarScript.ToggleHeadlights()` (1.29 `CarScript.c:2088`) is deleted in 1.30 with no
    `[Obsolete]` stub, unlike the rest of the light members. An `override` of it stops the
    `4_World` compile (`CLAIM-VEH-TOGGLEHEADLIGHTS-REMOVED-130`, now measured in game: the
    1.30.164200 server logs `Can't compile "World" script module!` and crashes).
  - A battery car that does not override the three electricity-source methods reports
    `NO_BATTERY` with a battery attached: no engine start, no light switch
    (`CLAIM-VEH-NO-BATTERY-DEFAULT-130`). The refactor guide's table told readers to return `true`
    from `NeedElectricitySourceDevice()`, which is already the default; it now points at the
    getter that matters.
  - Correction: 1.29 already called `CanReachSeatFromDoors(..., 1.0)` from the get-in condition,
    and 1.30 only adds `CanGetIn()` and the DiagMenu wrapper `IsAreaAtDoorFreeDiag`
    (`CLAIM-VEH-GETIN-REACH-129`).
  - Migration checklist item 0: resolve every `override` against the target build's class chain.
    `dayz-script-validator` passed the LFQuad v1.0.0 scripts against the 1.30.164200 tree with 0
    errors (`CLAIM-VEH-OVERRIDE-RESOLVE-130`, `offline_tested`).

  The two bullets in `SKILL.md` and the refactor guide carry `CLAIM-VEH-130-PORT-BLOCKERS` and
  `CLAIM-MOTO-REFACTOR-130-PORT-BLOCKERS`.

  Measured afterwards in game on the 1.30.164200 DayZDiag (Exp and stable installs, server and
  client) while testing the port, which shipped as LFQuad v1.0.1:
  - A backslash script module path (`files[] = {"LFQuad\scripts\4_world"}`), which loaded on
    1.29, loaded nothing on 1.30.164200 and logged nothing; forward slashes load
    (`CLAIM-VEH-SCRIPT-PATH-SLASH-130`). `vehicle-structural-parity.md` advised backslashes and now
    carries the correction.
  - Every wheel class needs a `<class>_Ruined` twin: 1.30 swaps a ruined wheel for that class and
    raises a script error when it is missing. Recipe, evidence and the 1.30 tyre fields in a new
    section 11 (`CLAIM-VEH-RUINED-WHEEL-CLASS-130`).
  - `LightIsOn()` stays true on both sides after the driver gets out, and `OnDriverEnter` /
    `OnDriverExit` run on server and client (`CLAIM-VEH-LIGHTS-EXIT-130`).
  - `dayz-mcp-verify` `references/dayz-1-30-mcp-verify.md`: five bridge behaviours that shape a car
    test (automatic gearbox, fixture fuel read, `classname`, no health tool, seated `camera_set`),
    with their pipeline tickets (`CLAIM-MCPV-VEHICLE-GAPS-130`).
  - `dayz-test-ingame` `SKILL.md`: a `DSCheckSignatures` negative control made by flipping a byte
    can pass; change hashed content and recompute the trailer, or use another PBO
    (`CLAIM-SIGN-NEGATIVE-CONTROL`).
  - `dayz-mcp-verify` `SKILL.md` prerequisite 4: a Steam junction (`@SurvivorAnims`) passed the
    preflight and loaded in `extra_mods` on the stable box, against the rule measured with `@CF` on
    2026-08-02 (`CLAIM-MCPV-JUNCTION-EXTRA-MODS-130`).

- `enforce-script-reference` `references/pitfalls-advanced.md`: the performance trap on
  `SurfaceIsPond`, `SurfaceIsSea` and `SurfaceRoadY` cited them at `game.c:1181-1183`, where 1.29
  declares `SurfaceIsSea`, `SurfaceIsPond` and `GetWaterDepth`, and `SurfaceRoadY` is at `:1163`. It
  now gives their lines in 1.30 (`:1197`, `:1196`, `:1177`) and in 1.29 (`:1182`, `:1181`,
  `:1163`), read on the vanilla scripts of both on 2026-10-19 while checking the citations of
  pipeline inbox fb-20261003-231327-2466.
- `_shared/enscript-style.md`: its in-water check, `g_Game.GetWaterDepth(vectorpos) <= 0`, holds
  where there is no water, the opposite of what it describes and of the `> 0` in
  `enforce-script-reference` `references/pitfalls-advanced.md`. It now reads `> 0`. Found while
  checking the water note of pipeline inbox fb-20261014-123911-3f33, fb-20261003-203108-0303 and
  fb-20261003-231327-2466.
- `dayz-model-pipeline` `references/config-and-packing.md`: both `CfgNonAIVehicles` examples named
  a proxy class that is not `Proxy` plus the basename of its `model`, a class that draws nothing
  (`rip-vehicle-import` `cookbooks/family-b/attach-invisible.md`, rule (d)). Their models are now
  `MySlot.p3d` and `LFPG_BatterySlot.p3d`, as in `memory-and-selections.md` and
  `py3d-direct-generation.md`, and the key rules say it (fb-20261004-211658-ce25).
- `dayz-script-validator`: `ES-RESERVED-WORD-IDENTIFIER`, `ES-VARIABLE-NAMED-AS-TYPE` and
  `ES-UNDEFINED-CLASS-REF` took time quadratic in the length of a long statement
  (fb-20261017-175254-e6d6): the 8000 `array<int>` arguments of one `new Param<...>(1)` took 9, 9
  and 15 s. A lazy template in their declaration patterns let each place a declaration could
  start read on to the end of the statement, and the later declarators of each declaration were
  read from its own start. The patterns now read the file with its template arguments blanked in
  one pass, at any depth: a `<` closed by its own `>` with no `;`, `{`, `}`, `(`, `)` or newline
  between, where a run of `>` closes one, as vanilla writes `map<string, int>> name;`
  (`3_game/global/ammotypes.c:80` on 1.30). One pass then reads the later declarators of every
  declaration, and steps over the template arguments that `_template_end` finds, over lines too.
  Each rule now reads that statement, and each case built by the first two Codex reviews of the
  change (templates nested five deep, 4800 template arguments over lines, 2400 parameters one per
  line, a chain of 8000 shifts), in 0.04 s or less. A name among template arguments split by a
  newline (`new Param<` / `ref AuditEntry, ...>`), or after a space or a tab before the `<` (`new
  map <`), is no longer taken for a declared variable, which hid `AuditEntry.Method(` from
  `ES-UNDEFINED-CLASS-REF` and `ES-UNDECLARED-STATIC-MEMBER`. `ES-RESERVED-WORD-IDENTIFIER` counts
  the lines of a file once, not once for each word it finds: 64 000 such members took 12 s, and
  take 0.4 s. 282 unit tests pass (261 before).
- `dayz-script-validator`: `ES-LAYOUT-PATH-PBOPREFIX-MISMATCH` failed on a message that names a
  layout, such as `Print(LOG_TAG + " HUD mod: CreateWidgets failed for route_mode_button.layout")`
  after a CreateWidgets call whose path matches the prefix (fb-20261018-231841-22f2). A string
  literal is now taken for a layout path only when it has no whitespace, so the message is not
  judged and the path beside it still is. `ES-LAYOUT-FILE-MISSING` shares that test. A path with
  a space in it is a known false negative of both rules. A new fixture holds both lines, and the
  test also checks that the path is still judged against another prefix.
- `packctl` promotion: on Python 3.10 and 3.11 its link checks took a directory junction for a
  plain directory. `_is_junction` asked `Path.is_junction`, which is new in Python 3.12, and
  answered no without it, while `pyproject.toml` allows Python 3.10 (fb-20261018-012600-cdc5).
  Without that method it now reads the reparse tag from `os.lstat`, as `ntpath.isjunction` does.
  A Windows test hides `Path.is_junction` and checks a real junction. A junction left where a
  promotion looks for its `.packctl-old-` and `.packctl-recover-post-` residues read as absent
  once its target was gone, because `exists()` follows it and `is_symlink()` does not see a
  junction: residue checks now refuse it with `PROMOTION-FOREIGN-TARGET`, and artifact removal
  unlinks a junction where it handed it to `shutil.rmtree`, which refuses one (Codex review of
  #120, J1 and J5). A junction at a `.packctl-stage-` path was missed the same way: an apply that
  finds one stops before staging, and the rollback and the recovery refuse a stage that is or
  holds a link with `PROMOTION-FOREIGN-TARGET` and leave it, even a stage the apply made itself.
  The transaction is then left without `ABORT`, for a person to look at (J3 and J4).
- `dayz-preflight`: the promoted `preflight.py` did not parse. Promotion writes the configured
  path in place of `<dayz-projects>`, and in the plain string of the `subst P:` hint the Windows
  path's `C:\Users` reads as a `\U` escape, so Python refused the file at line 213 with
  `truncated \UXXXXXXXX escape` (fb-20261018-002910-6bdf). The hint is now a raw string, as the
  other Python payloads that carry a placeholder already were. The census test of the promotion
  map now compiles every Python payload with Windows paths in place of its placeholders, and
  fails on the old line.
- `dayz-script-validator`: `ES-SYNCVAR-CONTRACT` accepts SyncVars registered in an override of
  `RegisterConstructionSyncVariables()` when the vanilla tree (`--vanilla-root`,
  `DAYZ_VANILLA_ROOT` or `P:\scripts`) declares that hook as a method of `EntityAI`, as DayZ 1.30
  does (`3_game/entities/entityai.c:3481`). In 1.30 the `EntityAI` constructor calls
  `ConstructionInit()` when the type's `CfgVehicles` entry has a `Construction` class (`:248-249`),
  which calls the hook (`:3469`), and `BuildingBase` registers the ten `m_SyncParts` ints of its
  construction component in its override (`4_world/entities/game/super/building.c:29-44`): the
  vanilla control on 1.30.164078 got ten false FAILs there, "called outside constructor". Only an
  override without parameters counts, as the hook has none. The hook counts only as a method of
  `EntityAI`, read with comments and strings stripped: a field or a string of that name does not
  turn it on, and a brace in a string does not hide it. 1.29 has no such hook, so there a method
  of that name is the mod's own and still fails, override or not. The Codex reviews of #117 built
  four cases that passed with earlier versions and fail now: a helper of that name without
  `override` called from `EEInit()`; on 1.29, the override of a method the mod declares in its own
  base class; on 1.30, an override that takes a parameter and registers on another entity; and an
  override checked against an `EntityAI` that names the hook only in a string or a field. Without
  a vanilla tree the rule keeps that 1.29 behaviour, the build the pack is anchored on. On 1.30 the
  class must also derive from `EntityAI` (fb-20261017-210745-6b76): once every file is read, the
  rule follows its base classes across the addon, the `--external-scripts` roots and the vanilla
  tree, and fails the override when they all resolve and none is `EntityAI`; a class whose chain
  does not resolve there (a parent from a mod that was not passed, or a header that a directive
  splits) keeps the hook. 260 unit tests pass (246 before).
- `dayz-test-ingame`: SP-095 point 1 told the reader to start a missing Steam with
  `steam.exe -silent`, and the Steam prerequisite to restart it, without saying where from. From a
  shell inside the Claude or Codex app that Steam registers only in the app's private registry
  copy (LL-510). New point 1-ter: on 2026-10-16 a client started by hand from a Claude app shell
  read a Steam pid gone since 2026-10-06 and died with `Unable to locate a running instance of
  Steam` while Steam ran and the day's `dayz_test_run` launches passed; how to check the app's
  view, launch from outside the app, and remove the copy. The by-hand discriminator of point
  1-bis gives a false "host broken" from such a shell.
- `dayz-test-ingame`: renewing an installed launcher entry said to run `rollback-last` and then
  `install-dayz-test-v1`. After an earlier `replace-dayz-test-v1`, the rollback restores an older
  `dayz-test-v1` entry and install refuses it with `launcher_registry_version_already_installed`,
  as the 2026-10-16 renewal of the owner's launcher found. It now says `replace-dayz-test-v1`
  with the sha256 of the current registry. Pipeline inbox c9aa.
- `enforce-script-reference` `timers-performance.md`: the EnProfiler example used flags that do
  not exist (`FUNCTION_TIMES`, `FUNCTION_COUNT`, `CLASS_TIMES`, `CLASS_COUNT`) and methods
  `GetName`/`GetTime` that `EnProfilerTimeFuncPair` does not have. `EnProfilerFlags` is `NONE`,
  `RESET`, `RECURSIVE` and `ALL` (`1_core/proto/enprofiler.c:8-18`), the pair is
  `Param2<float, string>` (`:58`, read through `param1`/`param2`), the third parameter of the
  `...Of...` queries is `immediate`, and global functions use `GetTimeOfFuncG`/`GetCountOfFuncG`
  (`:701`, `:726`). Pipeline inbox 2783.
- `dayz-physics-engine`: "a script cannot walk a client-controlled player" is corrected. With the
  overrides set by the owner every tick and by the server in every `ConsumeMove` after `super`,
  the player walked about 1.52 m/s with owner and server ending at the same position (DayZDiag
  1.29, dayz-mcp `player_move`, #191). Pipeline inbox 5c98.
- `enforce-script-reference` `dayz-1-30-enforce-script.md` 7.8: `ActionTargetsCursor.Update()`
  became `Update(bool fullUpdate = true)` in 1.30, and a 1.29 override fails there with
  `Overloaded function 'Update' not compatible` (DayZ-MCP PBO 12, DayZDiag 1.30 Exp, 2026-10-09);
  the fix gates the override on `DAYZ_1_29`. Pipeline inbox ca47.
- `dayz-animation-pipeline` `SKILL.md` discarded two ways to drive the vanilla player graph from a
  `HumanCommandScript` (note of 2026-06-11): `PreAnim_SetFloat/SetInt` because "vanilla graph
  variable IDs are not exposed to script", and `PreAnim_CallCommand` for "0 call-sites in vanilla
  script, graph command IDs undocumented". The ID reasons rest on one false assumption: script gets
  the graph's IDs by name, on `Human.GetAnimInterface()` (`human.c:1420-1421`, DayZ 1.30.164014
  Exp), with `HumanAnimInterface.BindVariableFloat/Int/Bool(string)` (`human.c:313-315`),
  `BindCommand(string)` (`human.c:309-310`) and `BindTag(string)` (`human.c:318`). The vanilla
  `player_main.agr` declares `MovementDirection`, `Stance`, `TurnAmount` and `Lean` and a
  `Commands` block, and SIBNIC's shipped gunner binds `Stance` and forces it with `PreAnim_SetInt`
  in `OnActivate` (`dayz-vehicles` `references/gunner-shoot-from-vehicle.md`); the 0 call-sites
  only mean vanilla shows no example. A dated correction (LFSkateboard session, 2026-10-04)
  follows the original note, which is kept and now opens with a pointer to it, with claim
  `CLAIM-ANIM-VANILLA-VAR-BIND-130` (`source_verified`). Both routes are reopened, not proven:
  whether a value written every `PreAnimUpdate` survives the graph's own update of that variable
  (the `AnimSrcNodeVarUpdate` on `MovementDirection` in the player `Locomotion.agf`), and what a
  vanilla graph command does when `PreAnim_CallCommand` calls it, were not measured in game and
  are marked [DESIGN]. The pointer and the `PreAnim_CallCommand` half came from reviewing PR #106.

## [1.6.0] - 2026-10-04

Collision measured in game on 2 m boxes (DayZDiag 1.29.163709) and carried into the audit and model
skills and py3d: a box with no `ComponentNN` selection in its collision LODs, or left out of every
component beside a covered one, collided with nothing; winding is repaired per convex component or
closed shell, a collision LOD never reversed to match the Visual LOD; py3d 1.9.0, 1.10.0 and the
pinned 1.10.1; new FAIL rules in `dayz-script-validator`; `packctl validate` against merge-conflict
markers and a gate over every skill and tool test folder; collision probes in `dayz-mcp-verify`;
`types.xml` lifetimes in `dayz-persistence`; and `dayz-doors` without its third-party `assets/`.

### Added

- `dayz-persistence`: two sections from the LFPowerGrid mod (SP-459, SP-460; DayZDiag 1.29.163709). A class
  with no `types.xml` entry lives 30 to 60 minutes of server time (claim `CLAIM-PERS-CE-DEFAULT-LIFETIME`):
  `lifeMax` 1800, new entities at 1.03 to 1.98 times that, the lifetime falls with a player 10 m away, survives
  restarts and ignores server downtime, reads 0 in `EEInit` of a restored entity, and restored entities that ran
  out are deleted at startup before any player connects. Adding the entry later (`CLAIM-PERS-CE-ENTRY-LATE`)
  protects new objects only, rescues nothing that ran out, and `types.bin` keeps it after the XML is removed;
  the rule is an entry with an explicit lifetime for every class that persists, checked against `config.cpp`.
  An entry with `nominal` above 0 and without `category`, `usage` or `value` still spawns as loot
  (`CLAIM-PERS-CE-UNTAGGED-LOOT`: 202 placements on a fresh storage). `OnStoreLoad` returning false keeps the
  entity, with its script state at the defaults apart from what the load had assigned
  (`CLAIM-PERS-ONSTORELOAD-FALSE-KEEPS`: three batteries kept their wires and started with their energy at 0);
  the next save is not measured. The description names the symptom: placed objects that vanish after a restart.
- `dayz-pbo-build`: a manual release-package line in the folder-structure checks, an explicit-lifetime
  `types.xml` entry for every class that persists in the world (SP-459).
- `enforce-script-reference` `verified-api-catalog.md`: `ConfigIsExisting` with a trailing space after the class
  name still finds the class (`CLAIM-ENF-CONFIGISEXISTING-TRAILING-SPACE`; positive control only, and vanilla
  writes no space).
- `dayz-animation-pipeline`: the frame a vanilla ikpose keys its helpers in, and what to do when a
  held item points the wrong way (from CocaLab). `player-skeleton.md` (claim
  `CLAIM-ANIM-IKPOSE-OBJECT-FRAME`): `LeftHandIKTarget` is keyed in the held object's frame, the
  frame of `RightHand_Dummy`. Measured offline on five vanilla two-handed ikposes extracted with
  DayZATool 1.3: the right wrist in that frame (`-Rᵀt` of the `RightHand_Dummy` key) mirrors
  `LeftHandIKTarget` in the four symmetric grips, 0.47 to 7.31 cm off on the worst axis, and the
  truck battery and radiator rule out the opposite quaternion reading. `RightHandOrigin`'s frame is
  not known (in game, counter-rotating it with the object broke the right arm) and
  `LeftHandOrigin`'s was not tested; neither is in the bind-pose parent table. In that frame SEAnim
  Z is the object's vertical and SEAnim Y its depth, signs not fixed: read against the LOD0 of the
  vanilla pot and truck battery, and in game a 90-degree turn about SEAnim Y tipped a tray over.
  `item-ik-and-hide.md` (claim `CLAIM-ANIM-ITEM-TURN-MODEL`, confirmed in game 2026-09-27): when a
  vanilla ikpose gives a natural pose and only the item's direction is wrong, turn the model about
  its vertical, origin kept, rather than edit the ikpose; CocaLab's tray, turned 90 degrees, holds
  with the truck battery's ikpose and the pot's animation set. SKILL.md's routing rows name both.
- `dayz-mcp-verify` static-object playbook and tool table: two probes from the killer #2 run
  (2026-10-02, DayZDiag 1.29.163709). `scene_raycast(method="bullet")` queries the server's physics
  world on a fixed layer mask (`DayZPhysics.RayCastBullet`), next to the LOD rays; a hit counts only
  on the target at its face, and a miss alone is not proof. A `player_move` walk into the object
  reads player collision: blocked is `arrived:false` with the player stopped just before the face
  (about 0.36 m on that run's 2 m boxes), free is `arrived:true`, anything else inconclusive, with a
  same-distance open-ground walk as the free reference; a walk-through alone is not read as missing
  collision geometry (a low vanilla `WoodenCrate` took every ray and did not stop the player). For
  test fixtures, `rotation=64` spawned a box with its faces on the world axes where the default
  `rotation=0` (RF_DEFAULT) yawed it about 10 degrees; check the yaw with two parallel rays and the
  tilt with `bullet` normals on two faces that are not parallel before trusting face coordinates.
- `dayz-mcp-verify` static-object playbook: a standing-on-top reading of the physics body, next to
  the walk-into probe, from a later run (2026-10-02, DayZDiag 1.29.163709). A teleported player
  left idle does not fall: after `player_teleport` above a 2 m box's top or above open ground, the
  server kept the teleport height over 3-4 s, and above open ground the client still held it 15 s
  later. A short `player_move(angle_deg=0, speed="walk", hold_s=0.5)` before `query_player_state`
  applies it: above open ground the player dropped to the ground, and on two outward-wound boxes
  and an inward-wound one it stayed at the top's height (godmode on, the DayZ_MCP default). A
  reading counts only from the centre of an isolated top and with the endpoint still inside the
  top's footprint; anything else is inconclusive, and the move is kept short so the player does not
  walk off the top.

- `dayz-animation-pipeline` `scripts/extract_empties.py`, the rig step that writes
  `empties_armworld.json`. `build_rig_dayz.py` read that file, but no script of the skill wrote
  it: the extractor stayed in the `WeaponAnimPipeline_dev` project and printed its JSON between
  markers. A rig rebuilt with `{}` in its place kept its bones and lost every anchor, and
  `build_viewer.py` then put the weapon at a fixed `(0, 1.3, 0.2)` instead of on
  `RightHand_Dummy` `(-0.156, 1.368, 0.207)`. The script composes each helper's world through its
  parent chain and exits 1 without writing when the FBX has no `RightHand_Dummy`; it removes the
  previous run's file before the FBX import, read-only or not, so after a failed run
  `build_rig_dayz.py` stops instead of building on stale anchors (a file it cannot remove stops the
  extractor with that error). On the BI FBX (Blender 5.1.1), `fbx_extract.py`,
  `extract_empties.py` and `build_rig_dayz.py` rebuild the project's `data/rig_dayz.json` byte for
  byte except its `space` label. SKILL.md's scripts index and `weapon-anim-authoring-viewer.md`
  "Reusable tools" list the pipeline in the order it runs, with `--python-exit-code 1` for the
  Blender steps and a stop at the first non-zero exit (without the flag an uncaught Python
  exception exits 0).
  Regression test: `tests/test_extract_empties.py`, which skips itself where numpy is missing, as on
  the CI runner that now runs the skill test folders. Its FBX path placeholder adds it to the pinned
  census of payloads that only run once an operator edits a path (`tests/packctl/test_promotion.py`).
- `packctl validate` fails on git merge-conflict markers. The squash of #52 (`3e22429`) committed
  `<<<<<<< HEAD`, `=======` and `>>>>>>> 4de8b5a…` into this file's Unreleased → Fixed, and
  `validate` passed with 0 findings; the squash of #67 (`f27691e`) removed them. The new
  `conflict_markers` check reads every tracked file git would merge as text (no NUL byte in its
  first 8000 bytes, git's binary test), fenced code blocks included, splits it on line feeds so the
  line numbers are git's, and reports `MERGE-CONFLICT-MARKER` for each marker line: 7 `<`, `>`, `=`
  or `|` from column 0, then a space, a tab or the line end. `<<<<<<<` and `>>>>>>>` lines always
  count. `=======` and `|||||||` lines count only between a `<<<<<<<` line and the next `>>>>>>>`
  line, so the setext underline of a 7-letter heading passes, and a separator left behind once both
  side markers are gone is not reported. Git never indents a marker, so a document that shows one
  indents it. On `3e22429` the check reads 923 of the 932 tracked files (the 9 it skips are binary
  test fixtures) and reports those three lines only; a longer run, such as the 33 `=` at
  `skills/dayz-pbo-build/SKILL.md:337`, is not a marker. Tests in `tests/packctl/test_validation.py`.
- `dayz-mcp-verify`: two sections that a session testing a mod through the MCP wrote into the
  installed copy on 2026-10-03, ported in English without private names; the live copy is
  re-adjudicated in `promotions/adjudications.json`, so the next promotion replaces it with this one.
  "Check which mod a run loaded before reading its verdict": `dayz_test_run` boots the registered
  project its `project` argument names (an unregistered name is rejected with `bad_project`) and
  reports `succeeded` for it, intended or not; one run loaded another registered mod, and the missing
  compile errors of the mod under test were read as a fix, so the run's `-mod=` and `-mission=` are
  read in its RPT first, with `dayz-test-ingame`'s procedure. "`unapproved_debug_image` on a host
  with a non-English culture: check the server's code first": a build on a host with a Spanish
  culture was seen rejected for loading a localized .NET resource satellite; the MCP server's debug
  gate admits those since a fix of 2026-10-01, so the section sends the reader to the code the
  running server was started from and to its stderr log, instead of calling it a standing defect as
  the live text did.
  A third section it had written, a Mission-module lesson about a class holding a `static ref` to
  itself, was retracted by its author as measured on the wrong mod and is not ported; vanilla 1.29
  contradicts it as well (`VicinityItemManager` holds one and its module compiles).
- `dayz-mcp-verify`: the section the installed copy added on 2026-10-04 ("Audit the deployed PBO's
  file index, not just the source tree, before attributing compile failures"), ported in English
  without private names; the live copy is re-adjudicated in `promotions/adjudications.json`, so the
  next promotion replaces it with this one. Ported: the WHAT-is-packed versus WHY-it-failed limit,
  keeping experiments out of the packed tree (narrowed in review: a rebuild packs what is still in the
  tree and, without `-clear`, can pack stale source, so the index is read again after it), and the
  header-plaintext fact with the listing claim corrected (the source's grep form finds the names but
  prints whole newline-delimited chunks of binary, not one name per line, per a measurement on real
  PBOs; the section points at `dayz-aviation`'s index reader and `dayz-test-ingame`'s packed `.c`
  count check instead). Not ported: the lists-every-file reading of that grep (overstated per the
  measurement); the two-boot suspicion and its control outcome (an unnamed session, and the suspected
  construct is ordinary code, see `VicinityItemManager` above); the undescribed edit to the file under
  test; the multi-variable and one-variable-control morals, that static analysis is not a compiler,
  and the list-before-testing prescription, already in the Pack; the session narrative.
- `dayz-mcp-verify` static-object playbook, collision: the ray battery of `dayz-p3d-audit` rule 6 as
  a recipe with its two controls, and why picking an item up is not a collision test (SP-454;
  DayZDiag 1.29.163709, dayz-mcp run 606a5dbb, 2026-10-02). Nine rays per mode in `geom`, `view` and
  `fire`: one down the axis, which on a solid box rules out a LOD recentred by a missing
  `autocenter=0`; four through the middle from the sides and two more heights on one side; two from
  inside, which a sound object answers `entry 0, exit 1` at distance 0. The same battery goes at a
  control from the same PBO and load path and at a vanilla control of the same physics layer
  (`WoodenCrate` for `item_small`), and the winding is named as the cause only by a pair that
  changes the winding alone. The collision bullet no longer asks for rays "from ≥2 angles". Vanilla
  targeting adds a 30°, 3 m cone search, with no hit on the object needed, when the camera looks
  down at −45° or lower, and the target condition of `ActionTakeItemToHands` checks only distance;
  `action_use` builds its target without a ray, and in that run it put in the player's hands a kit
  box that all 27 rays of the battery missed. The item playbook points to the battery, and
  `dayz-p3d-audit` rule 6 to both. PREREQUISITES 4: when the mod under test does not compile, test a
  copy of its PBO without the offending entries, in a probe folder under `P:\Mods` written with the
  owner's OK, hosted by an approved project whose `default_base_mods` carry its dependencies (an
  absolute workshop path in `base_mods` fails with `bad_mod`).
- `dayz-physics-engine` truth #11, a sub-bullet: a Roadway face of another model across a lift's
  travel stops the ride down (SecretRock elevator, DayZDiag 1.29.163709, 2026-10-02/03). The cabin
  carried a player up through its stops, but going down it left them standing at the stop's floor
  height while it went on: the building's interior model had the shaft cut out of its collision
  slabs, not out of its Roadway LOD. With the shaft cut out of that Roadway too, the player rode
  down linked to the cabin. A character stands on Roadway where no Geometry is, and `RaycastRV`
  cannot target Roadway (`ObjIntersect`, `3_game/constants.c:31-38`), so the check is offline: no
  Roadway face of another model in the volume a moving piece's collision sweeps.
- `dayz-persistence`, after Contract 3: build what stored entities rest on inside
  `OnMissionStart` (same mod and build). A helicopter parked on a structure that the mod rebuilt
  from its sidecar 2 s after `OnMissionStart`, with parts 0.5 s after `EEInit`, came back before
  the structure after an orderly restart and fell 6.9 m; with the restore and the parts created
  inside `OnMissionStart` it stayed parked after two orderly restarts. It matches
  `enforce-script-reference` SP-LFS-3 (stored entities are created after `OnMissionStart` returns);
  the rule holds for a structure that needs nothing from the game's storage.
- `enforce-script-reference` Override Rules, rule 42, and a pointer from
  `references/vanilla-deep-dive.md`: a recipe's `CanDo` copies `ingredients[0]` and `[1]` to locals
  first and does not call `super.CanDo` (CocaLab, DayZDiag 1.29, 2026-09-27). With
  `super.CanDo(ingredients, player)` called first, the server's `CanDo` returned false while every
  part of its condition read true, and `ActionWorldCraft` cancelled the craft as it started; a probe
  that read the array after its `super` call found the tray in both slots. Copying to locals
  without `super` fixed it in game (the same commit also split the final `return` into a null
  guard, so which change mattered was not isolated). Vanilla: 1 of 206 `CanDo` overrides calls
  `super` (`craftlongtorch.c:61`, as its only statement). The mechanism is not established.
- `dayz-persistence` Hard stops item 9 and its section, and `rigorous-data-audit`
  `references/entry-point-audit.md`: an entry of a mod's own registry of world entities leaves by
  its id, never by proximity (SP-456, from a code audit of the SecretRock mod, 2026-10-03). An
  unregister that fell back to the nearest entry of the same class within 0.75 m deleted a
  neighbour's entry whenever an entity without an id was deleted: a placement refused after the
  entity was created, or an admin's console spawn. The rule: an unregister needs a matching id, and
  an entity without one never touches the file; in game (DayZDiag 1.29), with that rule, a console
  entity 0.3 m (horizontally) from a registered one was created and deleted, the registry kept its
  SHA-256 and the registered entity came back after the restart. Restore binds by id, since
  `GetObjectsAtPosition3D` promises no order and three traced cases show a position match taking
  the wrong entity or creating a second one (the [DESIGN] restore rule added with it is withdrawn,
  see Fixed); a restore pass still queued in
  `CALL_CATEGORY_SYSTEM` is removed (`ScriptCallQueue.Remove`) before the shutdown flag is set, so
  the shutdown's deletions cannot unregister entries; both were read in the code and not reproduced
  in game. The entry-point audit gains the worked example, the invariant's entry points and a search
  for proximity used as identity.
- `dayz-model-pipeline` `references/lods-and-geometry.md`: "Collision of a large building with an
  interior", from a rock-shaped building generated from Blender with a hangar, an attic and a lift
  inside (SecretRock RocaHeli R7.1-R7.3, 2026-10-01 to 2026-10-03; ledger SP-453, SP-457 and
  SP-458). An MLOD stores each named selection as one byte per point and per face of its LOD
  (py3d `Selection.write`), so collision pieces cost about the square of their count: 478 MB with
  1,150 pieces, 55-75 MB with 827-997 pieces of 6 points. Then: no room-membership test on open
  meshes; collision prisms that follow the visible face (geometric normal, neighbours by
  position, a room test with horizontal rays, every exterior triangle probed at 7 points), with
  the scope of each figure; the visual budget split into two models; and a `binarize` limit that
  prints nothing. With too many pieces in its collision LODs, `binarize.exe` wrote no ODOL and no
  capacity line (`OTHER_FAIL`). Over 9 variants, faces, named selections × points and selection
  bytes separate the passes from the failures equally, the piece and point counts alone do not,
  and the variable is not isolated; a truncated MLOD gives the same verdict. The fix, a second
  collision-only model with the same transform, took rays in game (0 holes in Geometry, Fire and
  View). Also: the pre-binarize check in `config-and-packing.md`, a pointer in `SKILL.md`'s Quick
  Reference and at `ComponentXX`, this cause of `OTHER_FAIL` with its two checks in `dayz-vehicles`
  `references/binarize-vertex-budget.md` and in `dayz-p3d-audit` SP-359, and a `dayz-p3d-audit`
  section on source meshes (zero-area faces and orphan points; faces against their normals read
  with Check A, not turned to them; `bmesh.ops.convex_hull` hulls recomputed with Qhull).
- `dayz-physics-engine` engine truth 11, the moving platform that is a separate entity: walking and
  jumping on it, from four trips played by hand (SP-452; DayZDiag 1.29.163709, one client on
  localhost, 2026-10-01). Walking during the travel kept the player linked, with no slide, and
  96.0-97.8 % of the server samples and 98.4-99.6 % of the client samples within 8 cm of the face. Two
  jumps on the way down kept the link, peaked 0.30-0.32 m above the face and landed on it, close to
  the vanilla jump on still ground (`StartCommand_Fall(2.6)`, 0.345 m by ballistics): the jump is
  relative to the platform, whether the link carries the player or the take-off inherits its
  velocity (the run cannot tell). A player who walked aboard was linked without the step a teleport
  needs, and no sample of either exit read a fall (the bottom one logged at 2 Hz). Short spikes of up to 22 cm (server) and
  12.6 cm (client) lasted one to three samples; on the client they follow long frames, and on the
  server the cause is open. A jump while the platform rises was not tried.
- `dayz-script-validator`: two FAIL rules from script modules that did not compile, each filed in
  the pipeline inbox with its log. `ES-RESERVED-WORD-IDENTIFIER` flags a variable, member or
  parameter named `sealed`, `local`, `owned` or `out`: `void Setup(vector rest, vector sealed)`
  stopped the World module on DayZDiag 1.29.163709 with `Expected name, not a keyword 'sealed'`,
  and `vector local;` stopped the Mission module on DayZDiag 1.30.164014 Exp with
  `Broken expression (missing ';'?)`, the error `owned` and `out` gave earlier
  (`enforce-script-reference`). Vanilla uses all four only as keywords; other modifiers it uses the
  same way wait for a failure on record. `ES-MODULO-FLOAT-CONTEXT` flags `%` in an arithmetic
  expression that also holds a float literal: `((g % 5) - 2) * 7.0` (DayZDiag 1.29) and
  `float ox = (n % 4) * 0.7 - 1.05;` (DayZ 1.30 Exp) failed with `Unknown operator '%'` although
  both operands of `%` are integers, and the `%` in an int local first compiles. A float variable
  is not seen, only the literal. Code under another mod's `#ifdef` is judged; `#if` blocks and the
  `#ifndef`/`#else` of a macro the same file `#define`s first are not, and an expression is never
  read through them, nor from the branch that holds the `%` into another branch of that block.
  Neither rule reports
  anything on vanilla 1.29.0.163451 (the vanilla control still matches its baseline) or on vanilla
  1.30.164014 Exp. Two errors filed with them get no rule yet: `Variable name 'X' already used as
  type name` needs the vanilla tree's class names, and `Formula too complex` has no measured limit
  (vanilla compiles a statement with 14 `+`; the one that failed had about 20 terms and its source
  is gone).
- `dayz-script-validator`: `ES-UNDEFINED-CLASS-REF` (FAIL), a third tree-level check, and
  `--vanilla-root DIR` (default `DAYZ_VANILLA_ROOT`, then `P:\scripts`). The public mod TransferZ,
  PR #12 at `11da911`, deleted a `4_World` class that `5_Mission` still called
  (`TransferZ_MaintenanceClient.c:59`, `TransferZExternalStagingSortPlanner.Sort(player, source)`).
  No module of the mod, of vanilla or of CF declared the type, so the Mission module could not
  compile, and the linter answered WARN with 0 errors. The rule flags a class-like name (first
  letter upper case) used where only a type fits (`Name.Method(`, `Name.Cast(`, `new Name`, a
  template argument, a typed declaration at the start of a line) when no `class`, `enum` or
  `typedef` of that name exists in the addon, the vanilla tree or an `--external-scripts` root.
  Not booted: the compile failure follows from the missing declaration. Where it cannot see every
  place the type could be declared, it lists what it could not judge under `info.skipped_checks`
  (and as a `SKIP` line in `--terse`) instead of a finding, and the status does not change: no
  usable vanilla tree (absent, or declaring no `class Managed`); a dependency, direct or required
  by a scanned dependency, that is not one of the 211 vanilla patch names
  (`scripts/shared/vanilla_patches.py`; mods use the `DZ_` prefix too) and that no scanned root
  declares in `CfgPatches`; a `requiredAddons[]` entry that is not a string literal; or no
  `requiredAddons[]` entry at all. Pass each dependency's root, the folder with its `config.cpp`,
  with `--external-scripts` to get verdicts. Variables declared after a comma
  (`string a, B;`) count as variables, while the commas of template arguments and of comparisons
  do not, and the `#ifndef`/`#else` branch of a macro that a scanned script `#define`s, or a
  scanned `CfgMods defines[]` lists, on a line the preprocessor always keeps is not judged.
  `vanilla_control.py` passes the tree as its own vanilla root, so the rule runs there instead of
  skipping, and the control still matches its baseline.
  On the TransferZ tree with CF passed, the first version of the rule reported one FAIL, on that
  line, and none on the mod's `main` at `2c7d5c1` (2026-09-19).

### Changed

- `dayz-p3d-audit` killer #8 (`SKILL.md` and `references/killers-detail.md` §8): a closed part
  left out of every `ComponentNN` collides with nothing also when the same LOD has other
  components, measured in game instead of expected (2026-10-02, DayZDiag 1.29.163709); a part left
  out only in part was not measured. A pair of 2 m boxes, A in
  `Component01` and B in `Component02` or in no component (byte-identical apart from those three
  tags), packed binarized and unbinarized, as `HouseNoDestruct` and as an `Inventory_Base` item:
  B in no component took 0 of 46 rays (`geom`, `view`, `fire` and the physics-world bullet ray)
  and the player walked through it as on open ground; as `Component02` it took 26 of 26 and
  stopped the player; no log line. Binarize keeps the left-out faces in the ODOL. The `dayz-doors`
  LOD reference (`references/lods-and-object-builder.md`) now says that the Expert tutorial's
  `Expert_Mode.p3d` leaves its lever out of every component in Geometry and Fire, although the
  tutorial's text puts it in Geometry: in game the lever took no Geometry, Fire or physics ray (0
  of 28) and a player walking into its knob stopped on the block behind it. In View Geometry the
  lever is `Component09`, one non-convex piece (knob and bar), and only the knob answered rays (3
  of 3, the bar 0 of 9). The reference gives the repair (the knob and the bar rebuilt as two
  closed, convex components in every collision LOD, each closed on the side they share, kept in
  `door1_open` and in `lever`, which the tutorial's View and Fire LODs lack; not tested in game)
  and a pre-export checklist line; the P3D is unchanged.
  py3d 1.10.0 raises that case as `ERR_COMPONENT_COVERAGE` (next entry); the pinned 1.9.0 wheel's
  `WARN_COMPONENT_COVERAGE` message still calls it not measured.
- py3d 1.10.0: `ERR_COMPONENT_COVERAGE`, an ERROR, for a closed part left out of every `ComponentNN`
  of a Geometry, View or Fire LOD, the case the in-game A/B of the previous entry measured (such
  parts took no ray in the LODs they were left out of, also beside covered parts, and no log line
  said so). `_check_component_coverage` groups the LOD's faces, proxy triangles aside, into pieces
  that share a corner position, read as the MLOD stores it (float32), and raises the ERROR for a
  piece that is a closed solid (each edge used by two of its faces, once each way, and thicker than
  16 float32 steps at its distance from the origin, so a flat double-sided sheet never is one) with
  no face and no point in any component. Each LOD is read on its own: the message counts the parts
  and their faces, gives each measured part its own readings (a box left out of all three LODs,
  which the player walked through; a lever left out of Geometry and Fire, whose knob did not stop a
  player) and says that a part left out of one LOD alone, component selections that hold nothing,
  and weapon fire were not measured. Every other face in no component stays
  `WARN_COMPONENT_COVERAGE` (a part left out only in part, an open piece such as a stray triangle, a
  flat double-sided sheet, a closed part too thin for the cutoff, which errs toward the WARN): its
  message says that was not measured, where 1.9.0's said "expect them to take no part in collision",
  and it no longer counts the ERROR's faces; the WARN for points alone is unchanged. A LOD whose
  component selections are all empty raises the ERROR for its closed parts (1.9.0: the WARN, every
  face counted). Owner's choice (2026-10-02): an ERROR only where measured. Downstream an ERROR
  fails `dayz-model-preflight` (`PREFLIGHT_PY3D_ERROR`), makes `dayz-vehicle-proxy-contract` refuse
  the MLOD and `python -m py3d validate` exit 1, and `validate()` skips its in-memory round trip.
  Measured offline on 414 unique MLODs (the owner's mod and vehicle projects and the three door
  models of the `dayz-doors` tutorial) with the 1.9.0 and 1.10.0 modules through
  `P3D._scan_v12_findings`: `Expert_Mode`'s lever, one closed 18-face piece in no component, becomes
  the ERROR in its Geometry and Fire LODs (its only ERROR); a vehicle's Fire LOD keeps the WARN for
  its two stray 1 mm triangles; no other finding changed. Version 1.10.0 because the pinned 1.9.0
  wheel (entry below) carries the 1.9.0 check; no new wheel. `dayz-p3d-audit` killer #8 (`SKILL.md`
  and `references/killers-detail.md` §8: the py3d text and, after review round 2, the opening
  sentence, which gave the lever the box's readings; the replaced text quoted in dated notes) and
  the `dayz-doors` LOD reference (the Expert lever paragraph and the checklist line) name both
  codes, and the py3d README the new finding. Tests: 52 new in
  `tools/py3d/tests/test_s2_validate12.py` (py3d suite 386 passed, 11 skipped; base 334 passed, 11
  skipped).

- `dayz-mcp-verify` "Axis-aligned test fixtures": a measured caveat. In one run (2026-10-02,
  DayZDiag 1.29.163709) a model with two 2 m boxes, one in `Component01` and the other in
  `Component02` or in no component, spawned with `rotation=64` came out as modelled on
  `HouseNoDestruct` and with the boxes' sides swapped on `Inventory_Base` (`item_large`), as a
  180-degree turn about Y leaves them (the boxes, symmetric in z, cannot tell it from a mirror in
  x), read from the component index of each hit and from which box took rays. Two parallel rays,
  face normals and a fixture symmetric about its origin cannot show the swap; the playbook now says
  to give the fixture sides a ray can tell apart (one component per side, read from the `component`
  of `rvproxy` hits) and check which answers where. Whether the swap is fixed or random, and its
  cause, were not measured.

- `dayz-p3d-audit` "Absolute winding check", rule 6: the kit box's missing collision is measured
  now, not a hypothesis. In a paired run (2026-10-02, DayZDiag 1.29.163709, the kit's own config on
  three classes, the MLODs packed unbinarized) the shipped `lf_kit_box.p3d` took 0 of 27
  `scene_raycast` rays in `geom`, `view` and `fire` again, and the same bytes with only the
  collision LODs' faces reversed took 27 of 27, with the collision normals negated or kept, at the
  same coordinates relative to the kit; a vanilla `WoodenCrate` took 27 of 27. Binarize writes the
  two fixed variants to the same ODOL. A server physics-world ray (`DayZPhysics.RayCastBullet`)
  finds the shipped kit where it finds the fixed ones, so the winding did not hide it from that
  static query (player contact was not measured). The misses were measured on the dayz-mcp
  bridge's `RaycastRVProxy` rays; the vanilla cursor and hologram rays in the same intersection
  modes are named as the reason to expect the defect in play, untested. The replaced sentence is
  quoted in a dated note. The first run's cursor-like ray is corrected too: the dayz-mcp bridge
  replaces a requested radius of 0 with its 0.05 m default, so it was a 0.05 m sphere, not radius 0.
- `dayz-animation-pipeline` Route C, the BI FBX rig's map `(−x,−z,−y,w)`: played in game, no longer
  offline only. In one run (2026-10-02, DayZDiag 1.29.163709) `LeftArm` alone was keyed on
  `animation_rig_character.fbx` straight ahead and 20° above horizontal, a turn about the bone's own
  X and Y where the FBX map and the JD map disagree, and spliced alone into the vanilla 1H idle.
  Through `scripts/seanim_export.py` (rig read as `fbx`) the arm came out forward of the chest; through
  the JD map it came out to the side; each matched the side offline FK gave it. The script's comment,
  `weapon-anim-authoring-viewer.md` (table status, new paragraph; claim
  `CLAIM-ANIM-ROUTEC-FBX-INGAME`), `blender-authoring.md` and `blender-animation`'s
  `dayz-handoff.md` now say so, scoped to one bone and rotations only (the offsets came from the
  vanilla clip).
- py3d wheel pinned at 1.9.0 (`tools/py3d/rollout/wheel-manifest.json`):
  `py3d_dayz-1.9.0-py3-none-any.whl`, SHA-256
  `33d8b5ba726c933d9bf1921f610e66de2e5395a7b38bee44fdebb4b49bcc635e`, built by
  `rollout/build-wheel.ps1 -UpdateManifest` from the source on main at `62c3dcc`, at the owner's
  request. Since the 1.8.0 pin it carries the winding messages of #37 and #40 and the component
  checks of #46 and #54. The toolchain was checked first: the same script rebuilt the 1.8.0 pin
  (`e7184429…`) byte for byte from the commit that sealed it (`053dc7f`), with Python 3.14.3 and
  setuptools 83.0.0; then 1.9.0 built six times to one hash, two of them in the seal. The wheel's
  `py3d/` files and `LICENSE` are byte-identical to the source, and `verify-wheel-restock.ps1`
  passed against it on synthetic skill roots. No installed skill tree vendors the wheel, so nothing
  was restocked; the user site-packages install follows the merge. The skill notes that called 1.8.0
  "the pinned wheel" now say it was pinned until 2026-10-02 (`dayz-p3d-audit` item 1 of "The three
  py3d gates", killers #2 and #8 and `references/killers-detail.md` §2 and §8; `dayz-vehicles`
  `rip-import.md` §3.5 and `vehicle-structural-parity.md`; `dayz-clothing`
  `autofit-from-official-rig.md`), and item 1 describes the 1.9.0 `ERR_WINDING_INVERTED` message
  next to the 1.8.0 one.
- py3d wheel pinned at 1.10.1 (`tools/py3d/rollout/wheel-manifest.json`):
  `py3d_dayz-1.10.1-py3-none-any.whl`, SHA-256
  `c9f000a51e6aca83104a8f021ef5e3eefe8d7f0a5b053623544b49dbdd5d1785`, built by
  `rollout/build-wheel.ps1 -UpdateManifest` from the source on main at `ea7b396` (`tools/py3d` as
  #78 left it), at the owner's request (2026-10-03). Since the 1.9.0 pin it carries
  `ERR_COMPONENT_COVERAGE` (#72, 1.10.0) and the part-by-part normals step of the two winding
  messages (#78, 1.10.1), whose entries (#72's above, #78's under Fixed) say no wheel carried them.
  The toolchain was checked first: the same script rebuilt the 1.9.0 pin (`33d8b5ba…`) byte for byte
  from the commit that sealed it (`4626f4b`), with Python 3.14.3 and setuptools 83.0.0; then 1.10.1
  built six times to one hash, two of them in the seal. The wheel's `py3d/` files and `LICENSE` are
  byte-identical to the source, `verify-wheel-restock.ps1` passed against it on synthetic skill
  roots, and the 7 CANON tests passed against upstream `7acd58b` (py3d suite with the upstream
  clone: 398 passed, 4 skipped). No installed skill tree vendors the wheel, so nothing was
  restocked; a dry run of the applicator on temporary copies of the build machine's skill roots
  planned 46 replacements, all in trees this rollout does not manage, and wrote nothing. The 1.9.0
  wheel is kept as the rollback, and the user site-packages install follows the merge. The skill
  notes that called 1.9.0 the pinned wheel, or said the pinned wheel's winding messages close with
  the per-corner normals step, now give 1.9.0 as the pin from 2026-10-02 to 2026-10-03 and name the
  1.10.1 pin (`dayz-p3d-audit` item 1 of "The three py3d gates", killer #8, "Absolute winding check"
  rule 5 and `references/killers-detail.md` §8; `dayz-doors`
  `references/lods-and-object-builder.md`, the Expert lever paragraph and the checklist line;
  `dayz-clothing` `autofit-from-official-rig.md`), and `TOOLS.md`, `README.md` and
  `GETTING-STARTED.md` give the current version, 1.10.1, and the pin, where they said 1.5.0, as do
  `dayz-model-pipeline` `references/py3d-direct-generation.md` (it said 1.7.0) and the docstring of
  `dayz-p3d-inspector` `scripts/p3d_inspector_extract.py` (it named the 1.5.0 wheel).
  `dayz-animation-pipeline` `SKILL.md` and `tools/dayz-3d-viewer/README.md`, which gave 1.6.0 as the
  pack fork's version, now give it as the minimum they need.

### Removed

- `dayz-doors` no longer ships `assets/` (nine files: three `.p3d` models, each with its
  `model.cfg` and `config.cpp`) or the six verbatim copies of those `model.cfg` and `config.cpp`
  files in `references/worked-examples.md`. They are not the Pack author's work: they are the
  examples of novoGOD's door tutorial `Doors_Buttons_Lesson` (a Discord attachment, files dated
  2025-04-23), whose archive holds no license or permission text. Their SHA-256 hashes equal the
  archive's members (the text files after LF normalisation), yet since v1.3.0 the source map
  labelled them, like the rest of the skill, "author-owned MIT", and the compatibility matrix and
  the 1.2.0 entry below called them the author's. `worked-examples.md` now describes the three
  patterns in tables (bones, animation windows, Doors entries) and, like the other two references,
  cites the tutorial's files by path and line. The source map registers the tutorial as an excluded
  source (no license or redistribution grant observed) and corrects the license of the old
  `worked-examples.md` input, which held the six copies; `THIRD_PARTY_NOTICES.md` lists the
  tutorial with the research-only sources. The files stay in the git history and in the v1.3.0 to
  v1.5.0 source archives.

### Fixed

- `dayz-persistence` Hard stops item 9 and point 2 of "A registry entry leaves by its id, never by
  proximity" (#97), and the matching search in `rigorous-data-audit`'s entry-point audit: point 2
  no longer gives a restore rule. The [DESIGN] rule merged in #97 created an entry's entity
  whenever the radius held none of its class, and a post-merge cross-family review traced that
  into a second entity. Three [DESIGN] rules written to replace it came out UNSOUND in review too:
  one kept a list of the restore's own creations per mission and bound each entity as it loaded (a
  second entity after a mission change; the wrong one when two loaded entities carry one id), one
  kept a list of every live entity through `EEInit` and `EEDelete` (a second entity from a pass
  started inside a creation), and one reserved the entry while its entity was created (a second
  entity from a pass that reloads the registry, and an entry reserved for good when its creation
  fails). Point 2 now keeps what the vanilla scripts and SecretRock's code show (only the id can
  bind; `GetObjectsAtPosition3D` promises no order, so a position match proves nothing) and lists
  the traced failures, the wrong entity and a second one, as an open problem with no rule reviewed
  sound. Item 9 stops a restore that gives an entry a new entity while one it already had may
  still live, and the audit search no longer calls a candidate without the id "a conflict to
  log". Traced through the code and the rules' text; none of it was reproduced in game.
- `dayz-pbo-build` SP-155 rule 1: a staged binarize looks for every file the p3d cite under the
  staging folder, which AddonBuilder passes as `-addon` (the source's parent), never under `P:\`,
  and embeds a face material it cannot find EMPTY in the ODOL (no shader, no stage texture, no
  `.bisurf`) while the build says "Build Successful". The rule called the "Material not loaded"
  messages of a staged build tolerable; the ArmorHneck ODOL it cited as working (deployed
  2026-08-04) carries its Fire Geometry material `armor_5mm_plate.rvmat` empty. The rule now
  stages the cited files beside the mod (copies, or a `DZ` junction to the extracted vanilla
  data). A new rule 5 checks, before the build, that every path the faces cite exists under the
  staging folder, and reads the ODOL afterwards as a control: an unresolved material has no
  shader, stage or surface and the engine's default colours, but bare vanilla `.rvmat`s
  (`half_lighted_default`, `streambed_leaves`, `default_2pass`) embed much the same, so a match
  is a lead to confirm against the text `.rvmat` (CfgConvert decoded a binarized `wood.rvmat`
  from `.bin` to `.cpp`). Measured: CocaLab
  (2026-09-27; gate control without the files: 6 failures) and the DayZ MCP v1.3.1 spike on
  SimpleGroup (2026-10-01, 11 builds): binarize parses every `config.cpp` under `-addon`, through
  junctions; AddonBuilder exits 0 with `[ResultCode]=1`; `-project=<source>` drops every `.paa`,
  `.rvmat` and `texHeaders.bin` from the PBO; with the mod alone under `-addon`, `T1_FlagKit.p3d`
  embeds its two `dz\` materials empty, and with a `DZ` junction beside it, it is byte-identical
  to the production build. `dayz-clothing` BUILD step 1 points at the rule. SP-069 rule 1 no
  longer says `-temp` "must stay under `P:\`": with the spike's nine binarized builds in a local
  `-temp` added to four earlier ones, `P:\` is the habit, not a measured requirement. The
  "Gate ordering" paragraph says AddonBuilder's own exit code is 0 on a failed build. Not
  measured: what an empty material does in game. The replaced sentences are quoted in dated
  notes.
- `dayz-ui-development`: exact units are 1/1080 of the screen height, and an unnumbered face
  with no size key follows its box. Rule 3 called `hexact*`/`vexact* 1` physical screen pixels and advised
  proportional units by default. Measured in game, exact units scale with the screen height on
  both axes: `ui_tree` rects at heights 461 to 1108 (2026-08-28/29), and on SimpleGroup's frames
  (2026-09-28) a 400-unit panel drew 400 px wide at 1920x1080 and at 2560x1080 and 267 px at
  1280x720. TEXT SIZING LAWS said the font-only default ignores the widget box, against
  `hot-iteration.md`'s "glyph height tracks the WIDGET height". SimpleGroup's shipped panel
  (unsized `Metron`/`MetronBook`, captures at 1080p and 720p) sides with the box, and the
  section now holds one law per face: an unnumbered bitmap face or an SDF face with no size key
  follows its box, a numbered bitmap face keeps its pixel size (the same ink at 1080p and 720p;
  text that must fit at 720p fills at most 2/3 of its box at 1080p), and an SDF face with
  `"exact text size"` N draws about N px per 1080 of height; the mockup calibration follows. Also from those captures:
  `WrapSpacer` + `"Size To Content V"` stacking, case-sensitive attribute keys (a GridSpacer's
  lowercase `columns`/`rows`), `rover_sim_colorable` honouring alpha, and a button with no style
  drawing no body. Aligned: the troubleshooting row, the offline preview step, S2 sorter rule 3,
  `layout-format.md` (unit comments, rect arithmetic, spacers), `layout-empirical-corpus.md`
  (the attribute table), `plan-to-implementation.md`
  (§0, §1.1, §2, the previewer note, §6.3), `widget-api.md`, `styles-format.md`,
  `advanced-patterns.md`, `admin-ui-patterns.md` (exact values need no script scaling),
  `hot-iteration.md`, the comments of the three templates, `TOOLS.md` and the layout viewer's README. The pack
  parser still lays exact units out as pixels (`tools/dayz-ui-lab/dayz_ui_lab/parse.py:772-775`);
  the docs now say so. Replaced passages are quoted in dated notes.
- `dayz-animation-pipeline` `scripts/seanim_writer.py` keeps SEAnim bone modifiers. `read_seanim`
  skipped them and `write_seanim` always wrote a count of 0, so a DayZATool extract read and
  written back lost them: `p_1hd_erc_idle_low` (65 bones, ABSOLUTE header) lost its 60 RELATIVE
  modifiers, and editing one track of a vanilla clip turned every bone ABSOLUTE. `read_seanim` now
  returns each bone's `modifier` (None when it has none) and refuses a modifier index out of range
  or repeated; `write_seanim` writes one entry per bone that carries one, in bone order, two bytes
  wide past 255 bones (four past 65,535), and refuses a value that is not a byte. That extract and
  four clips spliced from it read and write back byte for byte; bones without `modifier` write
  what they wrote before. Regression test `tests/test_seanim_writer.py`: fixtures built byte by
  byte from the SEAnim layout, 22 cases, all failing on the previous script; each mutant the
  review found surviving (modifier 0 dropped on read or write, the index width off by one at 255
  or 65,535 bones, only 0 to 3 accepted, 255 modifiers refused, `False` accepted, a repeated index
  of the same type accepted, a modifier equal to the header's type dropped) fails at least one of
  them. `skeletal-anm-enfusion.md` (claim `CLAIM-ANIM-DAYZATOOL-NO-MODIFIERS`): DayZATool's
  `--generate-anim` does not keep them either; the `.anm` built from that extract unchanged
  re-extracts with none. `weapon-anim-authoring-viewer.md` and a comment in `seanim_export.py` no
  longer say that `read_seanim` drops them.
- `dayz-model-pipeline` `references/animations.md`: a translation's `offset0`/`offset1` count
  lengths of its axis, not metres. Section 5's "Scale" rule said "Axis vector doesn't define
  scale; only direction matters" for every axis, and the examples read their offsets as metres.
  Read on 2026-10-03: Binarize stores a translation's offsets as `model.cfg` writes them and its
  axis at its own length (CocaLab's `offset1 = 1` on twelve 12.1 to 16.2 mm axes reads 1.0 in its
  binarized tray, each axis at its source length). If the older binarizer of the vanilla m249
  (ODOL v54) kept offsets the same way, the m249's compiled offsets are its authors' and only make
  sense in axis lengths (the belt runs from -1 to 0 on axes 1.11 to 1.15 cm long, the bolt from 0
  to +1 on 8.34 cm, the magazine from 0 to +1.45 on 10 cm); its rotation axes are stored as unit
  vectors. Inferred from that, not measured in game: the engine moves a selection by the offset
  times the axis. The rule now separates rotation (direction only) from translation (offset times
  axis length; on a 1 m axis the offset reads in metres, the axis `dayz-vehicles` recommends), the
  examples say their offsets assume a 1 m axis, and the troubleshooting table gains the symptom (a
  translation that barely moves or leaves the model). A dated note qualifies its "Multiple
  animations fight" row: the same m249 binds up to eight animations to one bone. Claim
  `CLAIM-MODEL-TRANSLATION-AXIS-LENGTH`; the replaced sentences are quoted in dated notes, and the
  example comments keep their text with "on a 1 m axis" added.
- `dayz-vehicles`: `references/gauge-needles.md` (twice) and
  `references/vehicle-config-and-modelcfg.md` named an unpublished skill as the tool that read the
  vanilla cars' animation classes from their ODOL, and `promotions/adjudications.json` named it in
  the reason of the `skill/ai-3d-to-dayz` adjudication. The three passages now name the capability,
  the ODOL reader of the external ODOL->MLOD converter, in the phrase the pack already uses for that
  converter. Where an installation sets the phrase alias for it (`packctl/promotion.py`,
  `promotions/local-targets.example.json`), a promotion writes the converter's local name in its
  place, so that installed copy still points at the tool; without the alias the public wording
  ships as it is. The adjudication's reason says "external converter -> the converter's local
  name"; its key and digest are unchanged, and `promote` uses only those (of a reason it checks that
  there is one). The measurements and what they cite are unchanged.
- `dayz-physics-engine` engine truth 2 said that a model with no View Geometry LOD gets no action.
  Read in the 1.29 source (not measured): at a camera pitch of −45° or lower, targeting also takes
  the objects of a 30°, 3 m cone and scores them by their distance to the cursor ray, with no hit on
  them needed, so an item on the ground can still become a target; the truth now says so and points
  to `dayz-mcp-verify`. In `dayz-mcp-verify` PREREQUISITES 4, the `extra_mods`/`base_mods` boundary
  was described as rejecting `:`, `\` and `/` in every project; it now also accepts an absolute path
  inside the project's `mod_roots`, and a workshop path, outside them, still fails with `bad_mod`
  (dated note; the old text is kept). Two more dated notes under WHAT IT DOES NOT COVER: the vanilla
  control's readings ("control HIT + mod MISS ... = reversed collision convex components") name a
  likely cause, which only a winding-only pair decides; and `entry=0` is not terrain by itself, since
  a ray that starts inside an object reads `entry 0, exit 1` at distance 0 (run 606a5dbb).
- `dayz-animation-pipeline` `weapon-anim-authoring-viewer.md`: why the helpers' world is composed
  by hand. It said plain `matrix_world` returns 0 before a depsgraph update, and even after for
  bone-parented empties. Measured on the BI FBX, `hide_viewport` decides: the 17 of 38 empties
  that import disabled in viewports, `RightHand_Dummy`, `LeftHand_Dummy` and the
  object-parented `Weapon_Root` among them, keep it at the origin before and after
  `view_layer.update()`; the 21 others, 16 of them parented to bones, agree with the formula.
  The SKILL.md entry of `fbx_extract.py` now says its `rig_raw.json` carries that
  `matrix_world` for the empties, and "Reusable tools" no longer calls `build_rig_dayz.py`'s
  output DayZ-space.
- `dayz-mcp-verify`: the pose check of "Axis-aligned test fixtures" and the `scene_raycast` entry
  of "What it does not cover" no longer read anything from the default `rvproxy` reply's `normal`.
  That field is the engine's `RaycastRVResult.dir`, for a ray the direction and size of the
  intersection: in two runs (2026-10-02) it lay along the ray in all 190 hits on an object, a box
  yawed about 10 degrees included, so its direction never showed a tilt or the side of the face.
  The face normal comes from `method="bullet"` (a unit vector in all 40 of its hits), read on two
  faces that are not parallel, since a tilt about one face's normal leaves that normal unchanged.
  The replaced sentences are quoted in dated notes.

- `dayz-p3d-audit` killer #1 and Check A's `MIXED` bullet. Killer #1 ("Inverted Face Winding")
  said a broken Geometry LOD has its normals pointing inward and fixed it by swapping
  `vertices[1]`/`[2]`; Rule 12 stores the cross product and the normals both inward, and the swap
  turns a quad into a crossed face. The killer is now a collision LOD wound opposite to the
  Visual LOD, the relative check `audit_p3d.py` runs through py3d `P3D.validate()`
  (`ERR_WINDING_INVERTED`), read as a trigger. Rule 18's per-component check decides: every face
  of every closed, convex component must point inward, and faces outside every component, or a
  face whose first three corners are collinear, leave it unresolved. `face.vertices.reverse()`
  fixes the faces that read outward, and a collision LOD is never reversed to match the Visual
  LOD ("Absolute winding check", rule 7). The decision tree's step 5a now reverses each outward
  face too (it reversed every face of the component, which turns its healthy faces outward), and
  `dayz-model-pipeline` Rule 18 gets a dated note saying the same: every face, not most, and only
  the outward faces reversed, since its whole-LOD fix moves the inversion onto the healthy
  component of a LOD with one healthy and one outward component. Measured offline
  with py3d 1.8.0 on synthetic boxes: the finding fires on an outward box and clears after
  `reverse()`, also fires on a healthy box under a Visual LOD whose cross product points outward,
  and on two boxes 4 m apart reads only `WARN_WINDING_MIXED`, healthy or not. The killer's offline
  pointer to `check_dayz_winding.py`, which then failed a correct export, and the "Z-up → Y-up flips
  collision winding but not visual" pitfall are corrected with it. Check A called any 5-95 %
  reading a CRITICAL real bug; the SUB_BRZ co-driver door, verified in game, reads `MIXED`
  (72.67 % of 11,921 faces flipped, 25.9 % agreeing) without an inverted face group (Check B: one
  stray edge in 17,542, and with it cut every welded component orients as one group), because its
  parts follow two conventions: exterior paint, black trim and mirror against their normals,
  cabin trim and glass with them. A mixed reading is now a WARNING to split by part, each part or
  group repaired from the Check A table, so a group's normals turn with its winding only when
  they agreed with it. Rule 2 of "Absolute winding check" keeps its sentence and gets the
  measurement in a dated note: on that door the twins (144 faces) do not explain the mix.
- py3d `ERR_WINDING_VS_NORMALS` message: it read every disagreement between winding and stored
  normals as faces wound backwards and prescribed `face.vertices.reverse()` on every face, and
  the py3d README called that fix always correct. The finding only says the two disagree. On the
  model of the Rule 12 in-game test, rebuilt byte for byte by the py3d tests, the correct export
  with its normals turned and the same export with its faces turned raise the same finding with
  the same text and need opposite fixes; either fix silences it, and the wrong one leaves the
  cross product and the normals both outward, the orientation of the variant that rendered
  inside-out in game. Reversing every face did exactly that to two Blender exports in DayZDiag
  (`dayz-p3d-audit`, "Absolute winding check: what 0 % means"). The message now says the two
  disagree and gives an order that works for both: settle the winding first, normals untouched
  (visual LOD: per closed shell, made coherent by turning the vertex order of the faces that
  disagree with their neighbours, then reversed whole if its signed volume by winding has the
  wrong sign; collision LOD: reverse the faces that point outward in each convex component),
  never with a `vertices[1]`/`[2]` swap; then negate each corner normal that still points
  against its face, with a negated copy for a pool entry that a kept corner also uses. Each
  part of that order answers a case measured on the same model with the steps it replaced: a
  shared entry negated in place turned a part whose normals were right (75 % agreement left);
  a closed shell with one reversed face kept its negative volume; turning that odd face with
  its normal, when the odd face was the right one, left one wrong normal that `validate()` no
  longer reports (47 of 48); and negating whole faces on a first-corner reading turned right
  corners (96 of 144 right before, 48 after, with 100 % agreement). On a synthetic ring-shaped
  FireGeometry, the centroid test read 264 of 336 correct faces as outward, hence "convex". The
  README says the same in three steps, adds that neither winding check sees faces and normals
  turned together (`transform(ROT_X_NEG90)` alone: 100 % agreement, `validate()` returns `[]`),
  and no longer gives a wrong normal sign the inside-out symptom of a wrong face order. Finding
  code and severity unchanged. No new wheel: the pinned and installed `py3d_dayz-1.8.0` still
  prints the old message.
- `dayz-p3d-audit` "Absolute winding check", rule 6: it pinned `ERR_WINDING_INVERTED` on the absolute
  check and, because that code flags the production `lf_kit_box.p3d`, called the fork's sign
  convention inverted. py3d raises that code in the relative check (`_check_winding_vs_visual`); the
  absolute check raises `ERR_WINDING_VS_NORMALS` and stays silent on the kit box. On the kit box the
  relative finding named the outward LODs: its Geometry, View and Fire components are wound outward
  (Rule 18), and in game (2026-10-02, DayZDiag 1.29.163709, the MLOD packed unbinarized) its
  collision took 0 of 27 `scene_raycast` rays in `geom`, `view` and `fire`, while `gate_and.p3d` from
  the same PBO (components wound inward) and a vanilla `WoodenCrate` on the kit's physics layer took
  21 of 21. That run did not change the kit's winding alone, so outward winding as the cause stays a
  hypothesis for this kit, supported by the paired test behind Rule 12 (which also turned the Visual
  LOD and the normals). Rule 6 now reads the finding as a trigger for Rule 18's
  per-component check and sends the fix to killer #1, and rule 7 no longer offers the kit box's
  outward sign, or a component Rule 18 cannot score, as one to keep. The old text is quoted in dated
  notes.
- `dayz-p3d-audit` killer #2 said the Geometry component MUST be `Component01` and that any other
  case silently loses all collision; `dayz-vehicles` limited that rule to `Inventory_Base` items.
  Measured in game (2026-10-02, DayZDiag 1.29.163709) with one 2 m box written three times,
  byte-identical except for the collision selection (`Component01`, `component01`, none), each
  packed unbinarized and binarized, as an `Inventory_Base` item and as a `HouseNoDestruct`: both
  names took every `scene_raycast` ray in `geom`, `view` and `fire` (6 of 6 per mode on the items),
  the physics ray, and stopped a walking player 0.36 m before the face; the box without a
  selection took none, and the player walked through it, with no log line. Binarize writes both
  names as the same ODOL, `component01`. Killer #2 is now that measured silent failure: no
  `ComponentNN` selection in the collision LODs (measured with all three unselected; other
  spellings untested). Decision-tree step 5b, the "case-sensitive" pitfall in PART 5 and the two
  `dayz-vehicles` notes are aligned; py3d `ERR_COMPONENT_NAMING` on `component01` is documented as
  a false positive (code unchanged). Killer #8 and step 5e asked for one `Component01` covering
  every face, which merges separate parts into one non-convex component; they now ask for one
  component per convex part, together covering the LOD, and note that py3d
  `WARN_COMPONENT_COVERAGE` counts `Component01` alone (it fires on the healthy six-component
  `gate_and.p3d`). The old text is quoted in dated notes.
- `dayz-p3d-audit` "From Check B to fix", step 3: it negated the stored normals of every minority
  group in the same pass as its winding, unless the pipeline recalculates normals afterwards. That
  fits a group whose normals turned along with its winding (the GunRacks case, the second row of
  the Check A table) and turns right normals wrong on a group whose winding alone was reversed,
  normals still matching its neighbours' (the fourth row). Measured offline on a Visual LOD made of
  one Rule 12 unit box with one face reversed and its normals untouched: the coupled fix left
  83.3 % agreement, reversing alone restored 100 % and the undamaged model; smoothed normals
  shared by three faces, and a two-face group with one face in each state, read the same way.
  Step 3 now reads the group with Check A before the fix and decides face by face: normals that
  agree with the inverted winding (reading at least +0.5) are negated with it, normals that
  disagree (at most −0.5) are kept, and a face that reads in between, or has a corner on the other
  side of it or within 0.1 of its plane (an average can hide one), is inspected. The reading goes
  through each face's vector area, because the first three corners of a non-planar or non-convex
  quad can read backwards once the face is reversed (measured on a planar dart quad and a twisted
  one: wrong branch in both states); Check A's definition and its `MIXED` bullet now read such
  quads the same way, and the door and Rule 12 MLODs measured there are all triangles, so their
  numbers stand. Its pool rule gives a negated copy to an entry that any kept corner also uses,
  and the fix closes on the whole LOD: Check B, plus every corner normal along its face by at
  least 0.1, a failing corner inspected rather than negated (a smoothed sharp fold fails it with
  every face wound right). py3d's absolute check reads one corner per face, and on a smoothed box
  whose shared entries had been negated in place it read 100 % with 8 corners still wrong. The
  section title and the `SKILL.md` index line said the same and are corrected with it; the
  GunRacks measurement and the recalculation caveat are kept verbatim, and the old text is quoted
  in dated notes. Item 1 of "The three py3d gates" said `ERR_WINDING_INVERTED` "suggests swapping
  vertices on every face"; the message of the pinned `py3d_dayz-1.8.0` names
  `face.vertices.reverse()` and warns against the swap. Following it on a healthy collision LOD
  still breaks the LOD: on the py3d multi-LOD fixture with its Visual LOD turned inside-out, it
  winds every face of each collision box outward and trades the finding for
  `ERR_WINDING_VS_NORMALS`, and `validate()` goes quiet only once those LODs' normals are negated
  too, with every LOD wound outward.
- `dayz-p3d-audit` killer #1 (`references/killers-detail.md`): the note on generating or editing a
  collision LOD quoted the text of py3d's relative-check message ("winding is INVERTED relative to
  the Visual LOD"), which can change with py3d; it now names the finding by its code,
  `ERR_WINDING_INVERTED`, as the automated-check note above it already does.
- py3d `ERR_WINDING_INVERTED` message: the relative check compares the share of faces wound
  outward from each LOD's centroid, files the finding on the collision LOD and told the reader to
  reverse every face of that LOD. On the clean multi-LOD model of the py3d tests, converted with
  `blender_to_dayz()`, a visual LOD turned inside-out (faces and normals together, which the
  absolute check passes) raised it on the three healthy collision LODs and nowhere else;
  reversing them traded it for `ERR_WINDING_VS_NORMALS` on each, and negating their normals as
  well left `validate()` at `[]` with every LOD wound outward, the collision LODs as
  `transform(ROT_X_NEG90)` alone leaves them, which registered no raycast in game. The pack
  already warned about this (`dayz-vehicles` `visual-gates-and-winding.md`; `dayz-p3d-audit`,
  item 1 of "The three py3d gates", "Absolute winding check" rule 7, and killer #1, which reads
  the finding as a trigger). The message now names the visual LOD it compares against, the one of
  lowest resolution, by index and resolution (`get_lod("visual")` returns the first in file
  order, which need not be it); says the collision LOD and that visual LOD disagree on which way
  is out, by a centroid test that assumes convex geometry, not which one is wrong; and gives for
  both LODs the order of `ERR_WINDING_VS_NORMALS`: the winding first, normals untouched (visual
  LOD per closed shell by its signed volume, collision LOD per convex component), steps that
  leave a part that reads right as it is, never a `vertices[1]`/`[2]` swap; then each corner
  normal still against its face. A part the steps cannot read (an open sheet, twins, a component
  that is not closed and convex) leaves it unresolved, to be checked in game or against a model
  that renders right; only with every part of both LODs reading right is there nothing to fix,
  as on a visual LOD meant to be seen from inside, which reads positive. Both messages take their
  winding steps from one helper, and every `ERR_WINDING_VS_NORMALS` text is unchanged. The README
  and KNOWN-ISSUES say the same. Finding code and severity unchanged: on that model it is the
  only finding that sees the inside-out visual LOD. No new wheel: the pinned and installed
  `py3d_dayz-1.8.0` still prints the old message.
- py3d `ERR_COMPONENT_NAMING` (py3d 1.9.0). It checked the Geometry LOD alone and also fired on a
  lowercase `component01` ("Engine requires 'Component01' (uppercase C); collision silently fails"),
  which in game collides exactly like `Component01` (the killer #2 entry above); vanilla vehicles
  name their components that way. It now flags a Geometry, View or Fire LOD that has faces outside
  its proxy triangles and no selection whose name starts with `component`, in any case; its message
  says that a model with no component in any collision LOD lost its collision silently in game, and
  that one LOD missing it alone was not measured. `WARN_COMPONENT_NAMING` now only flags a LOD whose
  component names are none of them `Component` and a number (e.g. only `Component_01`, a spelling
  never measured); `COMPONENT01` and `Component02` raise nothing. A collision LOD without faces of
  its own (a mass-only Geometry LOD, or one holding only proxy triangles) raises nothing; a
  selection under a proxy name counts as a proxy only with a proxy's shape (1 triangle, selected
  with its 3 corners). Each LOD is checked on its own. Measured offline with the old and the new
  module through `P3D._scan_v12_findings` on 414 unique MLODs (the owner's mod and vehicle projects
  and the Pack's door samples): the old check raised 94 errors, all on Geometry LODs, 88 of them
  with lowercase component names and 5 on Geometry LODs without faces (ruined wheels, one a
  debinarized vanilla `sedanwheel_destroyed`); the new one raises 1, a Geometry LOD with faces and
  no component, and nothing on View or Fire, where every LOD with faces has a component. The v2 test
  fixture's View and Fire LODs, which had no component, get `Component01`. The `dayz-p3d-audit`,
  `dayz-vehicles` and `dayz-clothing` notes on this finding now say which py3d version does what,
  and a knowledge note's claim that Object Builder is case-sensitive is marked as unmeasured. No new
  wheel: the pinned and installed `py3d_dayz-1.8.0` keeps the old check, and `apply-s2-rollout.ps1
  -WheelOnly` refuses to restock until a 1.9.0 wheel is built and pinned.
- The chiral in-game checks that #28 designed for the clothing and animation routes ran, and the
  character check got its attack (2026-10-02, DayZDiag 1.29.163709, one run driven by dayz-mcp).
  `dayz-clothing`: a test garment with an "F" on the left chest, exported with Rule 12, reads
  correctly on the wearer's left chest, opposite the item hand; the old `(x, z, −y)` + 180° + swap
  export reads mirrored on the right chest (worn by a spawned survivor with empty hands, since
  dayz-mcp cannot take a worn item off the player). `dayz-animation-pipeline`: `LeftArm` alone keyed
  in Blender on the official rig and exported through the calibrated Route C script rose on the side
  opposite the item hand; the skill's uncalibrated `scripts/seanim_export.py` left the arm at shoulder
  height. That shows the route keeps the track on `LeftArm` and raises it as keyed. It does not test
  the handedness of the frame change (the bone offsets came from the vanilla clip), nor whether Route
  C's formula, calibrated on the JD rig, fits the official FBX rig's bone frames (turned 90° about Z
  on 105 of 113 bones, within 0.5°): this raise turns mostly about the bone's own Z, so both maps
  raise the arm. `dayz-characters`: the Rule 12 LFInfectedBig build from #34 attacked the player with
  its limbs in place, like a vanilla `ZmbM_SoldierNormal`.
  The `[DESIGN, not yet run]` labels become run results with their scope. `dayz-mcp-verify` gets what the
  run taught: no verb takes a worn item off the player, so a second garment goes on a spawned survivor;
  an infected attacks only once it notices the player; in this run, infected spawned without AI later
  read health 0.
  Four claims registered.
- `dayz-characters` `check_dayz_winding.py`, the pre-PBO gate of the character pipeline, encoded the
  LFInfectedBig det +1 build: stored normals OUTWARD and `cross·normal < 0` (`NORMALS_OUTWARD_MIN =
  0.35`). It exited 1 on all three MLODs of the Rule 12 in-game test, the correct one included, with fix
  hints that would turn it inside-out, and it passed the outward-normal state. It now reads every visual
  LOD in the Rule 12 convention. The winding: the signed volume by winding of each closed shell (points
  welded, faces linked only through edges that exactly two faces share, `proxy:*` faces left out, an
  incoherent shell made coherent first); negative passes, positive is inside-out and gets
  `face.vertices.reverse()` on that shell, on the whole LOD only when every shell reads positive and
  nothing else is in it. The normals: corner by corner per shell, each corner normal against its face's
  vector area as that reversal leaves it, a normal within 5° of the face plane not read; a shell agrees
  above 90 % of its corners (a tolerance: smooth-shaded exports carry corners against their face), below
  10 % in every shell with the winding right means negate the normal pool and keep the faces (the gate
  counts the corners that agree now and that fix turns too, and withholds it when part of the LOD is not
  read), and anything else lists the shells to fix corner by corner. py3d `_pct_normal_agreement`'s
  first-corner count, over every face of the LOD, is printed alongside. Open and flat parts are reported
  as not scored, and a PASS that leaves faces unscored says so; a LOD with no closed shell, or a shell with
  no readable normal, is not measurable (exit 2). Visual LODs above resolution 10 are read too, a defect in
  one LOD now wins over another that is not measurable (exit 1; it was 2), and a missing or wrong py3d
  exits 2 instead of raising. Fixtures next to the script: the three in-game MLODs byte for byte,
  regenerated with py3d 1.8.0, plus the correct one with its normals negated; on them the exit codes go
  from 1, 1, 1, 0 (correct, mirrored, inside-out, outward normals) to 0, 0, 1, 1, and
  `test_check_dayz_winding.py` covers 39 cases. A cross-family review (gpt-6.1-sol, two rounds) showed that
  reading one corner per face passed normals wrong at the other corners, that a pool negation on a
  LOD-wide share turned a right part outward, that the first three corners of a non-convex quad point
  against the face, that the printed py3d count left proxies and incoherent shells out, and that a 0.1 mm
  flatness cut-off passed a thin inside-out part; each is a test now. Offline on the LFInfectedBig builds
  of the 2026-10-02 chiral check, the Rule 12 build passes (99.8 % of its corners agree, 99.5 % in the
  body; its open ribcage tubes, 63.5 % of the faces, not scored) and the two with outward normals fail on
  their normals. The OFFLINE GATE section of `dayz-characters`,
  `character-rigging.md` §6 and the `check_face_winding` docstring of `dayz-model-pipeline`
  `py3d-direct-generation.md` no longer say the gate fails a correct export or that characters use the
  opposite sign. The rewritten gate was not run in game; its verdicts are checked against the recorded
  in-game results of the probe and of the chiral check.
- `dayz-animation-pipeline` `scripts/seanim_export.py` wrote the viewer's bone-local quaternions and
  rest offsets as they are, in the viewer's right-handed frame. It now carries the Route C
  conversion calibrated 2026-06-29 on the JD Master Rig (rotation `(x,y,z,w) → (−y,−z,x,w)`, rest
  offset `(x,y,z) → (y,z,−x)` in cm, exact offline over 73 bone/frame pairs), one map per rig. The
  BI FBX rig that `build_rig_dayz.py` builds has the JD bone frames turned 90° about Z (113 of 114
  rest rotations within 1°, the root excepted): the literal map turns every one of its bone frames
  90° (rest offsets against DayZATool extracts of vanilla clips: 0 of 77 within 5°), so it gets
  `(−x,−z,−y,w)` / `(x,z,y)` instead, derived offline (77 of 77; rest rotations within 0.87° of the
  JD rig's against a vanilla idle). The rig is read from its rest offsets: the bone axis of its
  anatomical chains (helpers such as `RightHand_Dummy` and its child `Weapon_Root` skipped) and the
  roll of `Spine3` and both hands, within 2° of vanilla (both rigs read within 0.07°); any other rig,
  an anim bone missing from the rig and a missing `--rest-pose` file are refused, and an exported
  root bone and per-frame positions are flagged. `--rest-pose` loaded a
  vanilla SEAnim and ignored it; it now emits only that clip's bones, as the project copy does (the
  mask fixed a flop in game on 2026-06-30). Positions always come from the rig: the project copy
  also takes the reference's, but DayZATool marks most bones of vanilla action extracts RELATIVE
  (SEAnim bone modifiers, offsets from rest), so it writes their zeros as absolute offsets. On a
  real JD-rig clip without `--rest-pose` the output is byte-identical to the project copy's. The
  structural round-trip gate checks every bone's rotation and position keys.
  Docs: `blender-authoring.md` "Coordinate handling", `weapon-anim-authoring-viewer.md` (section
  "Route C bone-frame maps, per rig"), `SKILL.md` and `blender-animation`'s `dayz-handoff.md`. In
  game, the JD map played one full-body action wrong (A6_SR2M, 2026-06-30); in-game playback stays
  the gate. Regression test: `tests/test_seanim_export.py` (18 cases).
- py3d `WARN_COMPONENT_COVERAGE` (py3d 1.9.0). It read the Geometry LOD only when it held a
  selection named exactly `Component01`, and compared that selection alone with the whole LOD
  ("Component01 covers 8/48 vertices; uncovered vertices won't participate in collision" on the
  six-component `gate_and.p3d`): it fired whenever `Component01` held fewer points or faces than the
  LOD, as on a healthy LOD with several components (the killer #2 entry above), never read a LOD
  without an exact `Component01` (lowercase components included), counted proxy triangles and points
  that no face uses, and did not run on View or Fire. It now reads the union of every selection
  named `Component` and a number, in any case, on the Geometry, View and Fire LODs: one finding per
  LOD (it raised up to two) counts the faces, proxy triangles aside, that no component holds and the
  points those faces use that none holds; points that no face uses are not counted. A LOD with no
  component (`ERR_COMPONENT_NAMING`'s finding) or only proxy triangles raises nothing; one whose
  component selections are all empty is reported with every face counted. It stays a WARN: in game a
  box with no component collided with nothing (killer #2), but a face outside every component on a
  LOD that has others was not measured. Measured offline with the old and the new module through
  `P3D._scan_v12_findings` on 414 unique MLODs (the owner's mod and vehicle projects and the Pack's
  door samples): the old check raised 78 findings on 39 Geometry LODs, the new one raises 3, and no
  other finding changed. Two of the 3 are the door sample `Expert_Mode`, whose lever (18 faces) is
  in no component in its Geometry and Fire LODs, though `dayz-doors` lists the lever among its
  Geometry parts; the third is a vehicle's Fire LOD with two 1 mm triangles in no selection.
  `dayz-p3d-audit` killer #8 and `references/killers-detail.md` §8 say which py3d version does what,
  name the proxy triangles and points that no face uses as left out, and no longer state as measured
  that a face outside every component does not collide (measured only for a LOD with no component at
  all); the old text is quoted in their dated notes. No new wheel: the pinned and installed
  `py3d_dayz-1.8.0` keeps the old check.
- `dayz-p3d-audit` killer #1 no longer says that inverted collision winding lets the player walk
  through. Measured in game (2026-10-02, DayZDiag 1.29.163709): killer #2's 2 m box against the same
  bytes with every face of its Geometry, View and Fire LODs reversed and their normals negated,
  packed unbinarized and binarized, as an `item_large` `Inventory_Base` and as a `HouseNoDestruct`.
  The outward boxes took no `scene_raycast` ray in `geom`, `view` or `fire` (a cursor-like `view` ray
  went through too), while `DayZPhysics.RayCastBullet` hit them at the same faces as the inward ones,
  every probe box stopped a walking player about 0.36 m before its face, and a player stood on the
  two outward items' tops. A walk does not diagnose the winding either way. The sentence that a
  `dBodyCreateDynamicEx` body "masks inverted collision winding — the object rolls but the player
  walks through it" is replaced, and so are "no collision" in the killer's opening and "physically
  invisible" in its root cause; the old text is quoted in a dated note. `dayz-model-pipeline`'s
  SP-003 note no longer lists "walks through" among the symptoms of collision winding.
- `dayz-p3d-audit` "From Check B to fix" (`references/winding-diagnostics.md`), run on real
  models (2026-10-02). Step 1 said a healthy welded component yields one group: on the SUB_BRZ
  co-driver door (healthy, verified in game) the fill splits a 2,235-face component 2,121 + 114
  with 7 parity conflicts, and the minority follows the order of the fill (6 to 246 faces over
  41 other orders), and a real 30-face patch reversed inside that component came back mixed with
  those 114 (144 faces). Step 1 now counts conflicts: a component with one, or one that splits
  evenly, has no minority group and is inspected with item 2's visibility battery. Cutting the
  edges traversed the same way and filling again found the damaged faces in two constructed cases
  and four intact faces in a third (damage that took in a face of the door's seam), so no fill
  decides it.
  Step 3's branches were written for a part whose normals agree with its winding; on a part in
  the older convention (the door's paint) they pick the wrong side. The part's row is now decided
  first, from its faces outside the group, with the Check A table, never from its normals alone:
  brought to Rule 12, step 1 run again and the group read as written, or, kept in the older
  convention on purpose, read against it; no face outside the group, or MIXED, is inspected. One
  face with no reading stops the whole group, and the closing corner check reads a part kept in
  the older convention with `dot ≤ −0.1` (the healthy door's flags: 26,576 → 441 if all its 11
  such parts are kept). The three GunRacks MLODs of the step's own record go through it as
  before: their 156 faces read ≥ +0.99, and the result matches the files the 2026-08-28 fix saved
  byte for byte once py3d rewrites both.
  Check A's `MIXED` bullet aligned. Old text quoted in dated notes.
- `dayz-p3d-audit`: two passages still spoke of `check_dayz_winding.py` as before its Rule 12 rewrite
  (#53). Killer #1's dated note in `references/killers-detail.md` said the script "fails a correct
  export", and Check A's `UNIFORM_FLIPPED` bullet in `references/winding-diagnostics.md` named it with
  the LFInfectedBig outward-normal recipe. The gate now passes a correct export and fails the
  outward-normal state on its normals (`mirror_b_normals_out.p3d` and LFInfectedBig's outward-normal
  build, measured offline for #53); both passages say what it did then and what it does now.
- `packctl gate` ran only `tests/packctl` and `tools/py3d/tests`, and CI only `tests/packctl`, so
  the other twelve test folders the pack ships (`skills/<skill>/tests` in four skills, eight
  `tools/<tool>/tests`) could go red with both green. One pytest run over the skill folders runs
  nothing either: the four skills ship the same `test_install_py3d.py`, and the default import
  mode aborts the collection ("import file mismatch", exit 2). The gate now runs each
  `skills/<skill>/tests` and `tools/<tool>/tests` folder in its own pytest process (checks
  `skill_tests` and `tool_tests`, findings `SKILL-TESTS-FAILED` and `TOOL-TESTS-FAILED`, a log and
  a run record per folder in the report directory), and `packctl test-folders` runs those checks
  alone (its tools tree includes `tools/py3d/tests`, which the gate checks separately). The gate
  loads a pytest plugin, `packctl/pytest_observer.py`, into each run, and it records the run
  through pytest's hooks. A folder passes when pytest exits 0 or 5 ("no test collected") and that
  record shows no failure, no test deselected, dropped or added after collection, every
  collected test run to the end, and every `test_*.py` or `*_test.py` module of the folder
  either collected or skipping itself at import; exit 5 also needs that skip, which is what
  modules that skip themselves at import (`pytest.importorskip("bpy")` without Blender)
  produce. A failing or uncollectable folder, an empty one, script-style checks, a
  collection-only run, a module kept out of collection by configuration and a run ended early
  fail, and the gate's pytest runs ignore `PYTEST_ADDOPTS`. CI runs `packctl test-folders --tree
  skills`; the tool folders stay gate-only,
  since five of them import packages the runner does not install (jsonschema, numpy, Pillow,
  py3d). They add 4 to 8 minutes to the gate, almost all of it `dayz-vehicle-proxy-contract`.
  Measured on `26e76a4`, folder by folder: 24 skill tests and 629 tool tests pass,
  `dayz-odol-strict` skips 5 without `DAYZ_ODOL_BACKEND_ROOT`, and none of these twelve folders
  needs Blender, DayZ or the P: drive. Test files outside `skills/<skill>/tests` are not run:
  `dayz-realistic-animation-director/scripts/tests` (one of its modules imports `bpy`),
  `dayz-proxy-align/scripts/test_proxy_frame.py` and
  `dayz-mcp-verify/references/test_drive_ladder.py`.
- The four test files the entry above leaves out now sit in their skill's `tests/` folder, where
  the gate's `skill_tests` check and CI run them. `dayz-realistic-animation-director/scripts/tests`
  moved to `tests/` with its `fixtures/`, and `scripts/run_regression_tests.py` reads it there.
  `test_validate_motion_contract.py` stays a `unittest.TestCase` (40 tests and 8 subtests under
  pytest, the same 40 under the runner). `test_sample_blender_motion.py` was a collection error
  without Blender (`No module named 'bpy'`, exit 2), which also kept the 40 beside it from running;
  it now skips itself without `bpy` and has a `test_` entry for where `bpy` imports. It imports
  pytest only on the skip branch: Blender's bundled Python (Blender 5.1.1, Python 3.13.9) has no
  pytest, and the runner still launches the file inside Blender. `dayz-proxy-align`'s
  `test_proxy_frame.py`, module-level checks that collected no test (exit 5), is ten tests behind
  `pytest.importorskip("numpy")`, so the CI runner, which installs pytest only, skips it.
  `dayz-mcp-verify`'s `test_drive_ladder.py` asserts what its `check()` only recorded, so under
  pytest every test passed with a check failing: with R3 mutated to pass on the passenger seat it
  gave 9 passed, and now gives 1 failed. Both keep `python test_<name>.py`, exit 0 = pass, through
  `pytest.main`; `dayz-proxy-align/SKILL.md`, `dayz-mcp-verify/SKILL.md` and
  `acceptance-ladder.md` cite the new paths. Measured with `packctl test-folders --tree skills`:
  six folders pass, also with numpy hidden from the test processes, and the same two mutants fail
  `dayz-mcp-verify` and `dayz-proxy-align`.
- `dayz-characters`' `test_check_dayz_winding.py`, the 39 tests of its pre-PBO winding gate (#53),
  sat in `references/`, outside the `skills/<skill>/tests` folders the gate's `skill_tests` check
  and CI run, so a failing test there turned neither red. It now sits in `tests/` and reads
  `check_dayz_winding.py` and its fixtures where they stay, in `references/` and
  `references/winding_fixtures/`; `SKILL.md` and the gate's usage note cite the new path.
  Measured with `packctl test-folders --tree skills`: seven folders pass, `dayz-characters` with
  39 tests, on Python 3.14.3 and on 3.12.14 with pytest as the only package, as on the CI runner.
  With the gate's `DISAGREE_BELOW` mutated from 10 to 0, `dayz-characters` fails (6 of its 39
  tests), where `main` at `ea7b396` with the same mutant passes its six folders.
- py3d rollout applicator (`tools/py3d/rollout/apply-s2-rollout.ps1`): restocking a skill's
  `wheels/` counted the pinned name and legacy `py3d-*.whl` wheels but not an earlier
  `py3d_dayz-*.whl`, so a 1.8.0 → 1.9.0 restock would copy 1.9.0 beside 1.8.0, pass its own
  readback, and leave a directory the skills' `install_py3d.py` refuses (it wants exactly one
  `py3d_dayz-*-py3-none-any.whl`). Found by the cross-family review of the 1.9.0 pin; no installed
  tree vendors a wheel today, so nothing was affected. Earlier `py3d_dayz` wheels are now backed up
  and removed like legacy ones: a new case in `tests/py3d_rollout/test_apply_rollout.py` and test E
  of `verify-wheel-restock.ps1` fail on the previous applicator and pass now.
- `dayz-model-pipeline` SP-003 no longer tells you to match a collision LOD's winding to the Visual
  LOD. It said to compare the two "(centroid method) BEFORE deploying — they must agree in sign",
  and that `audit_p3d.py` does not validate this. `audit_p3d.py` does run that comparison, py3d's
  relative check (`ERR_WINDING_INVERTED`, through `P3D.validate()`), and since killer #1 was
  rewritten it is a trigger, not the verdict: it also fires on healthy collision LODs under an
  inside-out Visual LOD. Rule 18's per-component check decides (with its prerequisites met, every
  non-proxy face of every component reads inward), only the faces that read outward are reversed,
  their stored normals as killer #1's fix says, and a collision LOD is never reversed to match the
  Visual LOD. The section's title and body say so now, and so do the rule's two other copies: the
  collider recipe in `references/py3d-direct-generation.md`, which called the relative comparison
  "the operational gate", and `dayz-p3d-inspector`'s SP-003 section. The collider recipe also says
  to store the negated `hull.equations` normal on every face, reversed or not: scipy's `ConvexHull`
  returns its faces in no consistent order (measured offline, scipy 1.17.1: 22 of 44 faces of a
  12-gon cylinder wound outward), and the outward normals kept on the faces left alone read 50 %
  agreement in py3d. The old text is quoted in dated notes.
- `dayz-model-pipeline` Rule 18 no longer reverses whole collision LODs. Its body read the
  per-component check on "most faces" and fixed it with `face.vertices.reverse()` on every face of
  every collision LOD, though its own 2026-10-02 note had narrowed both: on a collision LOD holding
  one box wound inward and one wound outward, that loop swaps them (signed volumes by winding -8 and
  +8 become +8 and -8; measured offline, py3d 1.9.0, synthetic 2 m boxes), while reversing only the
  faces that read outward and negating their normals leaves both at -8. The body now carries killer
  #1's prerequisites and fix: every non-proxy face of every closed, convex component reads inward,
  only the faces that read outward are reversed, and a collision LOD is never reversed to match the
  Visual LOD. The two troubleshooting rows that reversed every face say the same; the
  symptom-triplet row also reversed Roadway, whose walkable faces it now sends to `dayz-p3d-audit`
  "Absolute winding check" rule 4, and the Check A row reversed whatever its direction check read
  outward, Visual LODs included: read literally on a closed Visual room seen from inside (signed
  volume +8, right for a room), it gave -8 with 100 % agreement and no py3d winding finding. That
  row now reads a Visual LOD shell by shell, never by the LOD-wide sum, after Check B has turned
  back any face wound against its neighbours (a face turned with its normal inside a closed solid
  left that solid at -5.33 instead of -8 with 100 % agreement, and only py3d's
  `WARN_WINDING_EDGE_INCOHERENT` saw it), and by the side meant to be seen: negative for a solid
  seen from outside, positive for a room seen from inside (rule 4); open or double-sided Visual
  parts stay unresolved by that sign. In `references/py3d-direct-generation.md`, the "Face Winding
  Order Fix" loop, which reverses every face of every LOD, proxy triangles included, is marked as
  the undo of a whole-model `P3D.transform()` reversal, its one use, and the section says how a
  collision LOD is repaired instead. Rule 18 also pointed at `check_face_winding` as its
  implementation: that function compares winding with stored normals on the first LOD only, and it
  returned no finding on a model whose first LOD is the Memory LOD over an outward collision box,
  nor with that box stored first (measured offline the same way). Rule 18 now says no function of
  the skill runs its check, and `check_face_winding`'s section says what it reads. The old text is
  quoted in dated notes.
- `dayz-model-pipeline` `references/lods-and-geometry.md`, the py3d fix for the GLB/glTF source
  case: the bullet above it reverses every face in every LOD except proxy triangles, but the loop
  under it reversed the proxy triangles too. The loop now keeps the order of each proxy triangle,
  the only face of a `proxy:<path>.<index>` selection (`py3d.PROXY_NAME_RE`) when it is a
  triangle, entries of weight 0 not counting, and reverses every other face once: a selection
  under a proxy name with more faces, or a quad, holds geometry and is reversed with the rest, and
  a vertex list that would be reversed twice (one `Face` listed twice, or two faces sharing one
  list) stops the loop before any face changes. A sentence says that `P3D.transform()` with the
  swap matrix (det<0) has already reversed every face, proxy triangles included, so after it only
  the proxy triangles go back; run after `transform()`, the loop would put every other face back
  in its original order and leave the proxies reversed. Measured offline with py3d 1.9.0 (the
  repository source and the installed wheel), running the documented block itself on synthetic
  models: the proxy triangles keep their order, one whose selection lists no points and one with a
  weight-0 entry beside it included, and every other face is reversed, a box and a quad under
  proxy names included, also after an MLOD write and read; a repeated `Face` or a shared vertex
  list raises with nothing changed; the old block, a loop that skips every face of a proxy-named
  selection and a no-op fail. On 411 MLODs of the owner's projects (13,688,834 faces, read only)
  the block raised on none, kept the 1,979 faces that are the single triangle of a proxy-named
  selection (191 of them in debinarized SUB_BRZ round trips whose proxy selections list no
  points) and reversed every other face once, the 108 faces of 18 six-face proxy-named selections
  in the LFPowerGrid logic gates' collision LODs included. The replaced block is quoted in a dated
  note. The GLB reversal itself is unchanged.
- `ai-3d-to-dayz` SP-071 no longer reverses every visual face of a Blender, OBJ, glTF or FBX
  import, and its census no longer reads a correct export as inverted. It said to reverse "every
  **visual** face" whenever the measured axis transform preserves winding, a det=+1 map: the recipe
  `dayz-model-pipeline` Rule 12 replaced after the in-game test of 2026-10-01, where that map with
  reversed faces rendered solid but mirrored. Every route of the skill reaches the MLOD as geometry
  authored in Blender, so it now takes Rule 12's FBX / Blender-authored recipe, whatever format the
  generator wrote (det=-1 map, faces in their order, normals negated); on that route LFInfectedBig,
  an AI-generated GLB retopologized in Blender, read correctly in game with Rule 12's map and
  mirrored with the det=+1 map and reversed faces (`dayz-characters`
  `references/character-rigging.md` §6, 2026-10-02). SP-071 had one calibration, the LFHeli OH-1 of
  2026-07-19: an artist's Blender model exported as OBJ, mapped with `x'=x, y'=z, z'=-y` (det=+1),
  every visual face reversed, and judged by its render side only. The reversal now needs a source
  lineage measured by an in-game A/B plus a chirality check. The census thresholds (at least 95 %
  negative `SOLID`, positive-dominant `INVERTED`) came from that pipeline's outward stored normals.
  Measured offline on the MLODs of the Rule 12 in-game test, which `tools/py3d/tests` rebuilds byte
  for byte, the export that rendered solid and read correctly reads 0 % negative, `INVERTED`, while
  the same export with every face reversed (inside-out) and SP-071's recipe (a mirror) read 100 %,
  `SOLID`. The section now sends a Rule 12 export to `dayz-p3d-audit`, whose signed volume is read
  per closed shell, never summed over the LOD, and says that the in-game A/B cannot see a mirror.
  `dayz-vehicles` invariant #10, whose generic-DCC case said "flip visual by default (SP-071;
  proxies exempt)", points to Rule 12 too. The old text is quoted in dated notes. Docs only;
  nothing re-measured in game for this change.
- `dayz-model-pipeline`: the GLB/glTF import path no longer reverses faces. `SKILL.md` (section
  "GLB/glTF imports — LL-020 refined", Rule 12's GLB bullet, the Rule 13 note, two troubleshooting
  rows and SP-071's glTF clause), `references/lods-and-geometry.md` (the rule, its py3d and Blender
  fixes and the all-LODs paragraph) and `knowledge/DAYZ_TECHNICAL_NOTES.md` (root cause, canonical
  fix, first rule) said that a GLB/glTF source mapped with the pure swap `(x,y,z)->(x,z,y)`
  (det=-1) needs every face reversed except proxy triangles. glTF front faces are CCW like
  Blender's, and Blender's glTF importer maps Y-up to Z-up with a rotation (det=+1, Blender 5.1
  `io_scene_gltf2/blender/imp/blender_gltf.py:70-72`), so after the det=-1 map the cross product
  already points inward, the MLOD convention Rule 12 measured in game on 2026-10-01; the reversal
  turned it outward, which renders inside-out. Two GLB/glTF-origin projects measured it in game:
  MercedesAMGLF (2026-06-24) rendered see-through with its faces reversed after a det=-1 map and
  solid with the glTF order kept (the case `dayz-vehicles` `references/vehicle-structural-parity.md`
  records), and A6_MK47 v12c (2026-06-11, binarized) rendered correctly with the pure swap,
  negated normals and no reversal, the rule `dayz-weapons` `references/import-rule-v4.md` already
  carried. The reversal dated from A6_MK47's v6-v7 stage (the Pack's v1.3.0 text still called its
  v7 in-game re-test pending), when that project's builds shipped a stray raw MLOD at the PBO root
  and the engine loaded that file. A GLB/glTF exported to spec and brought through
  Blender now takes Rule 12's recipe (`py3d.blender_to_dayz()`); a glTF read without Blender bakes
  its node transforms, reversing the faces of mirrored instances (glTF winds them clockwise, glTF
  2.0 §3.7.4), derives its own det=-1 map from the asset's frame and keeps that order (not tested
  in game), and ripped `.glb` assets stay with `dayz-vehicles`. A mirrored node brought through
  Blender arrives there as an object with negative scale; the text marks that case as not checked
  and points to `check_dayz_winding.py` to read the exported part. `lods-and-geometry.md` also drops
  "Flipped Geometry faces cause physics pass-through": `dayz-p3d-audit` killer #1 measured outward
  2 m collision boxes that the LOD raycasts miss while physics still stops a walking player, and a
  walk alone does not diagnose winding. The py3d block that the entry above had just made keep
  proxy triangles goes too: no face is reversed now, and after `P3D.transform()` every face goes
  back, proxy triangles included; that block is quoted in the dated note. `check_face_winding`
  could not catch the old recipe (it reads only whether the cross product and the normals
  agree), and the texts now say so.
  Documentation only: nothing was re-measured in game for this change. Every replaced passage is
  quoted in a dated note.
- py3d `ERR_WINDING_VS_NORMALS` and `ERR_WINDING_INVERTED` (py3d 1.10.1): both closed with "negate
  each corner normal that still points against its face", and the README's "Winding" step 3 said
  to go corner by corner. A corner normal smoothed across a sharp fold can point against a face
  wound right, so that step turns right normals, and `dayz-p3d-audit`'s
  `references/winding-diagnostics.md` ("From Check B to fix", item 3) rules it out. Measured
  offline in py3d's tests: a flat tetrahedron wound right, with one area-weighted normal per
  point, has 6 of its 12 corners against their faces and reads 75 %
  (`WARN_WINDING_NORMAL_MISMATCH`); the per-corner step turns those six normals through three pool
  copies and takes it to 100 % with no finding. Both messages now close with one normals step,
  part by part, never a corner on its own sign, and step 3 says how a face and a part read: a face
  by the average of its corner normals against its vector area (with its winding at ≥ 0.5, against
  it at ≤ −0.5, no reading in between, or with a corner normal that is zero or whose dot has the
  other sign or lies within 0.1 of zero); a part reads cleanly when every face of it has a reading and its larger group of faces
  wound alike reads all one way, and there the faces that read against their winding have their
  normals negated and the rest are kept; any other part is left as it is, to inspect. On the
  fixtures of every test that used the old step (the F of the Rule 12 in-game test with its
  normals turned, its faces turned, a shared pool, a plate face turned back and an odd face, and
  the multi-LOD model with its visual or geometry LOD inside-out) the new step gives back the clean
  model, and on the tetrahedron it changes nothing. Where it is more cautious it changes nothing
  and leaves the part to inspect, while the old step had fixed it: only each face's first corner
  turned, on flat normals, and a smoothed box whose shared entries were negated in place. Codes,
  severities and the checks are unchanged; the pinned 1.9.0 wheel still prints the old step.
  `dayz-characters` `check_dayz_winding.py` cited step 3 for its own per-corner fix: its fix for
  the shells between 10 % and 90 %, and the by-hand alternative to its pool fix, now read the
  shells part by part (its measurement, thresholds and exit codes are unchanged), and `SKILL.md`
  "OFFLINE GATE" says so, with the old text quoted in a dated note.
- `dayz-p3d-audit` "Absolute winding check", rule 5: when the winding was the wrong side, it
  reversed every face of every LOD, which on a model whose LODs are not all wrong moves the
  inversion onto the healthy ones, against killer #1 and rule 7. It now reverses only the faces
  the direction check of their kind reads wrong: Rule 18's per-component check on a collision
  component (prerequisites as killer #1 says), the signed volume of each closed Visual shell, read
  after Check B, against the side meant to be seen (an open or double-sided part has no sign), and
  rule 4's sign on walkable Roadway faces. The stored normals of those faces are read before the
  reversal with the Check A table, part by part (a group inside a part face by face, as "From
  Check B to fix" step 3 reads it), and a part with no clean reading keeps them; never by one
  corner's sign, which smoothed normals turn against faces that are right. Every face of every
  LOD only inside a whole-model operation, undoing the reversal `P3D.transform()` applies for a
  det<0 matrix or rule 8's reflection. The normals branch negates the whole pool only when every
  part of the LOD reads the table's third row, as on the LFSecure exports the rule was written
  for, and otherwise only those parts, through a negated copy of any entry a kept corner also
  uses. Measured offline (py3d 1.9.0, synthetic models): a correct exterior Visual LOD (signed
  volume −8) over a Geometry box wound outward (+8) ended at Visual +8 and Geometry −8 under the
  old rule, `ERR_WINDING_INVERTED` still raised, and at −8 and −8 with no winding finding under
  the new one; on an export with every face of every LOD reversed, the two write the same faces
  and normals; in a Visual LOD whose healthy and broken boxes share six pool entries, negating the
  whole pool left 24 of 48 corners agreeing and turned the healthy box's normals, where six
  negated copies for the broken box left 48 of 48; a flat tetrahedron with area-weighted normals
  has 6 of its 12 corners against their faces while healthy. The old sentence stays quoted in a
  dated note. Finding R21-ALIGN-01 of the cross-family review of #67; the normals rules answer
  this change's own review (two rounds).
- `dayz-model-pipeline` SP-071 ("Generic DCC visual-winding profile") no longer reverses every visual
  face of other raw OBJ imports, and its census no longer reads a correct export as inverted. The
  section said to reverse the vertices of every **visual** MLOD face of a raw OBJ whose measured axis
  transform preserves the source winding, a det=+1 map; from Blender's right-handed coordinates any
  det=+1 map mirrors the model, as Rule 12 measured in game on 2026-10-01. Every lineage the Pack
  records with that reversal started from Blender coordinates: SP-071's one calibration, the LFHeli
  OH-1 of 2026-07-19 (an artist's Blender model exported as OBJ, mapped with `x'=x, y'=z, z'=-y` and
  judged by which side rendered), LFInfectedBig, which read mirrored in game (`dayz-characters`
  `references/character-rigging.md` §6), and the SP-432 recipe. An OBJ exported from Blender with
  Forward Y / Up Z now follows Rule 12 as it stands, an OBJ in any other frame of a right-handed
  counter-clockwise source takes a det=-1 map derived from that frame with its faces in their order,
  and the reversal needs a source lineage measured by an in-game A/B plus a chirality check, as
  `ai-3d-to-dayz` SP-071 says. The census thresholds (at least 95 % negative `SOLID`,
  positive-dominant `INVERTED`) came from the OH-1 pipeline, which stored its normals outward against
  an inward winding: measured offline on the MLODs of the Rule 12 in-game test, which
  `tools/py3d/tests` rebuilds byte for byte, the export that rendered solid and read correctly reads
  0 % negative, `INVERTED`, while the same export with every face reversed (inside-out) and SP-071's
  recipe (a mirror) read 100 %, `SOLID`. The section now says the census reads stored normals against
  winding, sends a Rule 12 export to `dayz-p3d-audit` (agreement, then the signed volume per closed
  shell) and says the in-game A/B cannot see a mirror. The Path A note on imported vehicles no longer
  names a generic flip default, and in `dayz-characters` the LFInfectedBig case-log entry that gave
  "reverse every visual face" as the inside-out fix carries a dated note: the det=+1 map caused the
  inside-out render, and the reversal hid a mirror (`references/character-rigging.md` §6, in game
  2026-10-02). The old text is quoted in dated notes. Docs only; nothing re-measured in game for this
  change.
- packctl: in the middle of a merge, `git_tracked_files` (`packctl/common.py`) listed a path in
  conflict once per index stage, up to three times, as `git ls-files` prints it. It now lists each
  tracked path once, still sorted. None of its callers needed the repeats: `validate`'s link check
  reported a broken link in such a Markdown file three times, the gate passed such a Python file to
  `py_compile` three times and counted it three times, and `build`'s symlink check would repeat its
  finding; the source-map, privacy and conflict-marker checks read the list through a set, and
  `promote` refuses a dirty tree before it lists a route's files. Two tests in
  `tests/packctl/test_validation.py` leave a merge unresolved: the list and the link check fail on
  the old function and pass now.
- `tests/packctl/test_promotion.py`: on a Spanish-locale Windows host, the eight tests that create a
  directory link (nine runs, one test being parametrized) passed with a
  `PytestUnhandledThreadExceptionWarning` per link. Without Developer Mode `try_dir_link` falls back
  to `cmd /c mklink /J`, cmd writes its message in the console code page, the OEM one unless the
  console runs UTF-8 (cp850 here: `UnicodeDecodeError` on byte `0xa2`, the `ó` of `Unión`), and the
  helper decoded it as UTF-8 in subprocess's reader thread. It now keeps the output as bytes and
  reads only the return code. Under `-W error::pytest.PytestUnhandledThreadExceptionWarning` the nine
  runs go from failed to passed (in a console at code page 65001 both versions pass). CI never
  showed it: its `tests/packctl` step on `ea7b396` reports 359 passed and no warning.
- `dayz-test-ingame`, "Testing a mod that is not in the allow-list": project `DayZ_MCP` works as a
  carrier. The bullet said `@DayZ_MCP` could not carry other mods (its `5_Mission` failed with
  `CParser: quoted string not closed`, SP-128, 2026-07-28). On 2026-10-02 (DayZDiag 1.29.163709) it
  carried two extra mods in run `13cc2542` and four in run `1c289781`, and both peers compiled every
  script module (`Module: Mission; loaded 217x files; 540x classes`, no `CParser` line). Ten minutes
  before `13cc2542`, `LFPowerGrid`, the carrier the bullet recommended, carrying `@DayZ_MCP` and the
  same two mods, stopped at `Can't compile "Mission" script module!` on an error in its own
  `5_Mission` (run `f1afd2c3`). The bullet now says to check the carrier's `Module: Mission` line on
  the day, and quotes the replaced sentence in a dated note.
- `dayz-mcp-verify`: `telemetry_read(mode="object_at")` reads any classname, and
  `vehicle_prepare_fixture` any `CarScript`. SP-152 said object telemetry only took
  `type="MERCEDES_AMGLF"`. On 2026-10-02 `object_at` answered `telemetry.found=1` for `KP_CharAB_V1`, the
  vanilla `ZmbM_SoldierNormal` and `KP_CharAB_V3`, and the loopback checks `type` only for a non-empty
  string. The oldest copy of the tools on disk (2026-07-25) had the `MERCEDES_AMGLF` check only in the
  `vehicle_prepare_fixture` branch, and the tools' 2026-08-16 release has none: between 2026-08-18
  and 2026-10-01 that verb returned `vehicle_fixture_ready=1` on 15 other `CarScript` types, which
  the 2026-07-18 server-side conditioning section and `dayz-aviation`'s tooling note also denied.
  The zombie-command bullet now reconciles a lost spawn with `object_at` instead of logs and user
  inspection. The replaced sentences are quoted in dated notes.

## [1.5.0] - 2026-10-02

The Blender→DayZ map end to end: py3d 1.8.0 `blender_to_dayz()` and the deprecation of
`BLENDER_TO_DAYZ`; Rule 12 carried into the character route (measured in game), the clothing,
animation and model-pipeline routes; Check A labels aligned with it; and packctl promotion
unblocked for schema-1 receipts sealed in a checkout that no longer exists.

### Added

- `dayz-mcp-verify`: gating a PR through an external executor. A programmatic swap of Windows
  paths inside its TOML config edits TOML escapes, not path bytes (`TOMLDecodeError: Invalid hex
  value` in preflight); parse the rewritten TOML with `tomllib` and compare the decoded path with
  the intended one before handing it over. Check the deployed PBO against the sealed baseline
  before planning the gate. Measured in one aborted gate run; written first in an installed copy,
  ported here.

### Deprecated

- py3d `BLENDER_TO_DAYZ`: same value, now also published as `ROT_X_NEG90`, and every read
  raises a `FutureWarning` pointing at `blender_to_dayz()` (see Fixed).

### Fixed

- py3d 1.8.0: the documented Blender → DayZ path mirrored the model. `transform(BLENDER_TO_DAYZ)`
  applied the det=+1 rotation `(x, z, -y)`; Blender is right-handed and DayZ left-handed, so the
  model came out mirrored, and that call alone also inside-out. Measured in game on 2026-10-01
  (DayZDiag 1.29.163709) with one chiral model written three ways (the test behind Rule 12 in
  1.4.0). The new `blender_to_dayz(p3d)` applies the det=-1 swap `(x, z, y)`, keeps the face
  order and negates the normals; it writes, byte for byte, the MLOD that rendered solid and read
  correctly. A second probe the same day measured what the first left out: collision LODs
  converted with it register raycasts in `geom`, `view` and `fire` (the uncorrected det=+1 map:
  none), and static proxies drawn in Blender as py3d canonical triangles come out with the ODOL
  frames of `add_proxy(space="engine")` and render in the pose drawn. The binarized files with
  Blender-drawn and with engine-space proxies are byte-identical, so a crew or wheel proxy drawn
  that way with the identity frame gets the frame of the engine-space path a py3d-built motorbike
  was driven with: an equivalence of the proxy frame, not a drive through `blender_to_dayz`.
  Wheel `py3d_dayz-1.8.0-py3-none-any.whl`, SHA-256
  `e718442962df8f2d710fafd9ba9406d61f0c9a844b0f2ed40d5415862bcec304`; no installed skill tree
  vendors the wheel any more, and the site-packages install follows the merge.
- Rig handedness: the det=+1 Blender→DayZ maps that Rule 12 retired were still taught on the
  character, clothing and animation routes. `dayz-characters` (`character-rigging.md` §6): the
  official rig's `R⁻¹ = (x,z,-y)` lands in the FBX's own right-handed frame, not in the DayZ bind,
  so a rigged mesh exports with Rule 12's `(x,z,y)`, the map of `py3d.blender_to_dayz()`; this
  explains LFInfectedBig walking backward with `(x,z,-y)` and mirrored with `(-x,z,y)`.
  `check_dayz_winding.py` predates Rule 12 and fails a correct export (measured on the Rule 12
  probe); the gate to use instead is named. `dayz-clothing`: the "rotate 180° + swap L/R" worn
  fix keeps a mirror (ArmorHneck's p3d was a det=+1 export); the artist-handoff script
  `export_clothing_fbx.py` now uses the self-inverse `(x,z,y)` (offline round trip exact, faces
  outward in Blender); `autofit-from-official-rig.md` drops the face reversal and the
  mirrored-frame alternative. `dayz-animation-pipeline` and `blender-animation`: the viewer's
  `(x,z,-y)` is a rotation into a right-handed frame and is relabelled; geometry
  cross-references now point at Rule 12. Chiral in-game checks are designed for each route, not
  run. `check_dayz_winding.py` is scoped by the sign of the stored normals, not by the
  determinant: a det=+1 build with inward normals also fails it, and reversing its faces would
  turn it inside-out. Fixing a received worn p3d depends on its state: `z → −z` as received,
  `x → −x` with the L/R swap undone once it was rotated and swapped. `dayz-model-pipeline`: the
  headless OBJ export recipe exported Y-up (`(x,z,-y)`) before py3d applied Rule 12, and
  `blender-workflow.md` gave Forward -Y, a 180° turn; both now export Blender's own coordinates
  (Forward Y / Up Z, measured in Blender 5.1.1), and the four documented `wm.obj_export` calls,
  which Blender 5.1.1 rejected with `TypeError`, use its parameter names. Its troubleshooting
  row for Check A's `UNIFORM_NON_FLIPPED` reversed every face; a correct Rule 12 export reads
  exactly that, so the row now asks for a direction check (signed volume or the per-component
  check of Rule 18) first.
- `dayz-characters`: the chiral in-game check of the character route ran (2026-10-02, DayZDiag
  1.29.163709, LFInfectedBig rebuilt three ways from one dump with an "F" on the chest). The Rule 12
  build (`py3d.blender_to_dayz()`) is solid, reads the F correctly and is lit like a vanilla zombie.
  The state `check_dayz_winding.py` passes, MLOD winding with the normals stored OUTWARD, is solid
  but lit inverted (base shading, untextured client), and so is the shipped LFInfectedBig, which
  also reads the F mirrored. In the
  binarized files only the Rule 12 build keeps vanilla's relation between normals and winding. The
  docs now say to store normals inward on characters too, gate with dayz-p3d-audit's absolute check
  (it passes the Rule 12 build and fails both inverted ones), and read a PASS of
  `check_dayz_winding.py` on an outward-normal build as a lighting defect; a symptom row is added.
- packctl `promote`: schema-1 receipts sealed in a checkout that no longer exists stopped every
  `--check` (`PROMOTION-RECEIPT-JOURNAL-MISMATCH` on all nine receipts) and would have stopped
  the pre-apply journal sweep (`PROMOTION-RECOVERY-REQUIRED`). Such a receipt is now read from
  a checkout whose HEAD tracks it at `promotions/receipts/<id>.json` with the same raw bytes,
  only while its sealed path is gone, and it is still matched against the sealed plan and the
  COMMIT receipt hash. It explains only the concrete target paths it wrote that the check
  writes again, under this installation's roots. `promotions/adjudications.json` adjudicates
  the live `dayz-motorbikes` copy, which no receipt explains, for replacement by this version.
- `dayz-p3d-audit` Check A labels (`references/winding-diagnostics.md`): `UNIFORM_FLIPPED` was
  called the expected state after a Blender export and `UNIFORM_NON_FLIPPED` a skipped handedness
  step. Rule 12 writes the cross product and the stored normals both inward, so a correct export
  reads `UNIFORM_NON_FLIPPED`; `UNIFORM_FLIPPED` is the older outward-normal convention (it renders
  solid, and the 2026-04-25 Crate_Wooden in-game check stands) or a correct export with its faces
  reversed afterwards. Measured offline on the three MLODs of the Rule 12 in-game test, Check A
  reads `UNIFORM_NON_FLIPPED` on all three, the inside-out one included, so the item now maps
  agreement (counted on the same averaged normal), and the direction of the cross product relative
  to the side meant to be seen, to a state and a fix. The direction is decided per closed shell,
  faces linked only through edges that exactly two faces share (signed volume by winding on the
  visual LOD, where a LOD-wide sum hid one inverted box of four and a union through every welded
  edge moved the inversion onto a healthy box; Rule 18's per-component check on collision LODs),
  and `proxy:*` triangles stay out of the census and the fixes. The same file's
  centroid-check note no longer gives a correct model outward normals, and its pointer to Check A
  in `audit_p3d.py`, which has none, now names the check the script does run. Two other passages
  taught the old reading and are corrected: the `dayz-p3d-audit` decision tree asked for outward
  collision winding and swapped `verts[1]`/`verts[2]` when inward (it now reverses only the
  outward component), and `dayz-model-pipeline`
  `py3d-direct-generation.md` said any disagreement between winding and normals renders
  inside-out.

## [1.4.0] - 2026-10-01

DayZ 1.30 Experimental (1.30.164014) coverage across the pack, three new skills since 1.3.0
(`dayz-environment-hazards`, `dayz-underground`, `dayz-motorbikes`), the Blender→DayZ axis map
settled in game (`dayz-model-pipeline` Rule 12), the whole pack in English, the offline Enforce
linter at the source, Windows CI, and the author's pending skill-patch and lesson backlog
harvested into the governed skills.

### Added

- `dayz-motorbikes` (new skill), DayZ 1.30 Experimental (1.30.164014): single-track
  vehicles — `MotorbikeScript`, `simulation = "motorbike"`, two-wheel physics without
  `Axles`, kickstand and kickstart actions, the dedicated 3rd-person camera, the 1.30
  vehicle component refactor, rider animation and the vanilla P3D anatomy of
  `Motorbike_01`/`Motorbike_02`. Adopted from the author's live store; Spanish passages
  translated to English and machine-specific paths removed, with a mechanical gate that
  every code span, number (by value), link and heading survived (#16).
- Backlog harvest from the author's pending skill-patch ledger and lessons:
  - `enforce-script-reference` (#17): `%` only in integer context (hard rule 13);
    `Bottle_Base` liquid-action inheritance (rule 40); `ActionEmptyBottleBase` loop
    callbacks (rule 41); custom cookware, `Cooking.CookWithEquipment` and the
    cooling-fireplace double cook; client-local cable segments; field visibility when a body
    moves between script modules. Claims `CLAIM-ENF-MODULO-INT-ONLY`,
    `CLAIM-ENF-BOTTLE-LIQUID-ACTIONS`, `CLAIM-ENF-COOKWITHEQUIPMENT-HUB`,
    `CLAIM-ENF-EMPTYBOTTLE-LOOP-OVERRIDE`.
  - `dayz-model-pipeline` (#17): cookware model origin and heat-source anchor heights;
    the py3d `validate()` `_axis` heuristic; the client-local cable segment model.
  - `dayz-texture-pipeline` (#17): a config `hiddenSelectionsTextures[] = {""}` hides
    the selection.
  - `dayz-vehicles` and `rip-vehicle-import` (WP-VEH): the base seat→door table of
    `GetDoorConditionPointFromSelection` is the left-hand-drive mapping, so a
    right-hand-drive car needs the crossed override (claim `CLAIM-GETIN-LHD-BASE-TABLE`);
    a blank inventory preview when `invview` sits at the bounding-box centre (claim
    `CLAIM-INVVIEW-VIEW0-DEF`); the dashboard-light index has one writer
    (`UpdateLightsServer`, claim `CLAIM-DASHBOARD-LIGHT-RESYNC`) and coincident body/proxy
    faces with different materials flicker; a static proxy animates none of its pieces;
    sliding-plate tile margins, collapsed UVs in decimated LODs, the free-edge gate and
    the opening sense, and moving a whole wheel corner to change the track.
  - `dayz-motorbikes` (WP-VEH): shrink a lowered damper box around its own centre; log
    contacts server-side before tuning.
  - Models, textures and proxies (WP-VMOD): DayZ 1.30 vanilla P3Ds are ODOL v56 (1.29:
    v54) — read header bytes 4-7 before extracting (claim `CLAIM-ODOL-V56-130`, in
    `dayz-vehicles`, `dayz-model-pipeline`, `dayz-pbo-reverse-engineering`); crew-proxy
    frames beyond identity and the upright rider (`dayz-proxy-align`); satmap tile overlap,
    multi-atlas paint variants and `_as` encoding (`dayz-vehicles`,
    `dayz-texture-pipeline`); see-through triage from the real first-person camera, two-sided
    sheets, and control pieces for new ODOL gates (`dayz-p3d-audit`, `dayz-model-pipeline`).
  - Testing and building (WP-TEST): an unpacked `-mod` does not merge its `config.cpp`
    (world configs need a packed PBO); `class Missions` keeps a dedicated server alive
    without a client; registry views under a sandboxed (MSIX) launcher; which Steam account
    is logged in and whether it owns DayZ; a stage path that repeats the addon folder name
    packs a model-less PBO with exit 0; binarized ODOL judged by content; idle `cmd /K`
    windows from `cmd /c start`; a third-party graph mod crashing a 1.30 Exp server
    (`dayz-test-ingame`, `dayz-pbo-build`, `dayz-animation-pipeline`).
  - In-game bridge (WP-MCP): a locked Windows session fails `capture_screenshot` with
    `capture_backend_failed`; a `proto native` declaration does not prove the function is
    linked (`GetFPS` in DayZDiag 1.29); an adopted run's lease lasts 120 s and needs
    `session_heartbeat`; a native setter without a getter must not become a DTO field
    (claim `CLAIM-ENFORCE-NO-GET-TIMEMULTIPLIER`); archive a file-driver case directory and
    never re-run an answered command (`dayz-mcp-verify`, `dayz-test-ingame`,
    `enforce-script-reference`, `knowledge/dayz-mcp-bridge-protocol.md`).
  - Animation (WP-ANIM): measured authoring corrections (the vanilla aux-helper rule, the
    lossy Workbench compile, exporter constraints, no arm IK during continuous actions, the
    quaternion-sign split), syncing an object's pose to a continuous action, and the
    ~22 mm vanilla grip (`dayz-animation-pipeline`); physics truth 10 — config-driven
    animated building geometry is not a mover (`dayz-physics-engine`); `model.cfg` rotation
    sign and chained segments; raising a crop's `varStackMax` changes its harvest yield
    (claim `CLAIM-HARVEST-YIELD-STACKMAX-130`, `dayz-basebuilding`).
  - Models, persistence and QA (WP-MISC): LL-504's in-game measurement that a det=+1
    Blender→DayZ position map ships a mirrored model (claim `CLAIM-BLENDER-DAYZ-DET-NEG1`;
    Rule 12's det=+1 map is flagged for re-review); parts contained between LODs are
    recomputed per LOD; procedural face textures binarize to an undrawn section
    (`dayz-model-pipeline`); a storage copy without the CE anchor files loads nothing, and
    live cargo must not be walked by a frozen index (`dayz-persistence`); vanilla house
    furniture is proxy geometry, made interactive by replacing the model by path (claim
    `CLAIM-FURNITURE-FRIDGE-CLASS`, `dayz-doors`); `ExtractPbo -R` and friends
    (`dayz-pbo-reverse-engineering`); visibility by area sampling (`dayz-p3d-inspector`);
    inventory census before an audit (`rigorous-data-audit`); photo-resemblance scoring and
    animated-part clearance (`blender-visual-review`).
- Moving platforms and edited vanilla rocks (SP-450, SP-451, measured 2026-10-01):
  physics truth 11 — a platform that is a separate entity carries players and vehicles, with
  the vehicle mode that works, the frame hook that fires (`GetUpdateQueue(CALL_CATEGORY_GAMEPLAY)`)
  and the one that never reaches a `House` (`EOnFrame`) (`dayz-physics-engine`); three traps
  when driving a client by MCP (`dayz-mcp-verify`); editing imported vanilla rocks — double
  shell, triangle soup, a height field for inner faces (`dayz-model-pipeline`); checking moving
  mechanisms over their whole travel and sweeping sub-frame collisions (`blender-assembly`);
  absolute render paths under `blender -b` (`blender-visual-review`) (#26).

- `dayz-underground` (new skill), DayZ 1.30 Exp (1.30.164014).
  - Terrain holes: the `CfgWorlds >> <world> >> Holes >> <group> >> tiles[]`
    format taken from Livonia's config, the read-only `SurfaceIsHole(x, z)`,
    and why a tile is a heightmap cell (6.25 m on Livonia, cross-checked
    against the vanilla Dambog triggers).
  - Evidence that holes live in the world config: the `.wrp` of both
    Chernarus and Livonia moved from OPRW v29 to v32 and grew about 5 % on
    each, with or without holes.
  - Underground triggers: the JSON schema, the 256 to 4096 limit, and
    triggers tied to Object Spawner objects.
  - The underground presence the client now reports to the server.
  - The Badlands bunker-broadcast and irrigation-tunnel scripts.
  - Source-verified against the 1.30.164014 scripts; in-game behaviour is
    unverified and listed as such (claims `CLAIM-UG-*`).
- `dayz-basebuilding` §9 of the 1.30 reference.
  - The `Construction{}` activation check (`EntityAI.c:248-249`).
  - The per-part keys 1.30 reads: decay, `StaticsSupportData`, `EffectsData`,
    `custom_part_type`, `skipOnRepair`/`skipOnDismantle`.
  - Door locks on rebuilt buildings.
  - Rebuildable Nasdara buildings ship as scripts only in the Exp build.
  - `ECE_OBJECT_SPAWNER` (claims `CLAIM-BB-*`).
- `dayz-script-validator`: two tree-level checks, both derived from failures
  observed on a running server on 2026-09-17 rather than from review opinion.
  - `ES-PROTECTED-CROSS-MODULE` (FAIL). Enforce enforces `protected` across
    script modules: a class compiled into `5_Mission` cannot read a protected
    member declared by a `4_World` class, and the whole Mission module aborts.
    Verified at runtime with a disposable probe built into a PBO and booted
    (claim `CLAIM-ENFORCE-PROTECTED-CROSS-MODULE`). The check resolves the
    receiver's declared type before firing; a first version matched on the
    member name alone and produced 164 false positives on a tree that compiles
    clean, because one name was protected on an entity and public on an
    unrelated data class.
  - `ES-EXTERNAL-CONSUMER-MISSING` (FAIL), enabled by the new repeatable
    `--external-scripts DIR`. Script that lives outside the addon -- a mission
    `init.c`, another mod -- can call an addon class's methods, and no in-addon
    check sees it. A refactor removed 62 facade methods after proving no file
    under the addon's own `scripts/` called them; the offline linter, the
    implementer's gates and an independent review were all green, and the
    server then refused to compile the mission
    (claim `CLAIM-ENFORCE-EXTERNAL-CONSUMER-SURFACE`). The check only judges a
    receiver whose whole base chain is declared inside the addon, so
    vanilla-inherited and `modded class` methods stay silent. Measured against
    the real trees: 69 errors on the broken one, zero on the fixed one.
  - Paths are never hardcoded: external roots arrive by argument.
- `dayz-mcp-verify`: driving-bench traps measured on 2026-09-13 (SP-423): a
  `world_spawn` car outlives a dead run unless created with `flags=8389668`, get-in
  can seat a nearby car and still answer `ok`, the drive controller skipped gears before
  dayz-mcp `d065b0e`, and old trace dumps need the reader revision they were recorded with.
- `dayz-vehicles`: straight-line sensitivities of the vanilla sedan (SP-424): launch
  acceleration scales as torque^0.93-0.95, tyreGrip 0.70-1.00 leaves launch and braking
  unchanged, and the first upshift matches the gear-ratio formula within 1.4 %.
- Promotions that had stayed on side branches: `dayz-test-ingame` (an unfocused DayZDiag
  client runs at ~20 fps, SP-391), `dayz-pbo-build` (a content-gate string the base
  already contains cannot go red, SP-390), `dayz-mod-workflow` (tune a clock offset on
  the axis you are not investigating, SP-385), `enforce-script-reference` (a line break
  ends the statement inside a condition too, SP-386; looping `CombineItems` merges into
  pending-delete stacks) and `_shared/prompt-conventions` (single quotes in PowerShell).
- DayZ 1.30 Exp roboclients and server-side dummy bots, measured on build 1.30.164014:
  the 1.30 references of `dayz-mcp-verify`, `dayz-test-ingame` and `dayz-mod-workflow`
  record the public-Diag defines, the headless-client crash, the dummy-bot recipe, a
  server-load table and the launch/measurement traps, with three `runtime_verified`
  claims. `dayz-physics-engine` gains a section on what can and cannot be offloaded
  from the server.
- `dayz-animation-pipeline` `vehicle-rider-ik-pose.md`: a per-vehicle rider pose without a
  graph change, measured in game while the vehicle stands, for one player (DayZDiag
  1.30.164014, dedicated server and the owning client): a child `.asi` registered in
  `RegisterCustom` and swapped in with `SetAnimationInstanceByName`, as vanilla does for
  surrender. The page records the recipe, three traps (the frames after the get-out clip,
  bone names that do not resolve, the server's hand bones), the gates still open (riding,
  other riders, remote observers, weapon in hand, unconsciousness, ejection, death) and how
  the motorbike graph splits a rider pose into four pieces. Also the source-verified wiring
  of the steering-pose branch into the hand IK target nodes, and the inference that the
  steering clips set where the hands go (claims `CLAIM-ANIM-CHILD-ASI-SWAP-130`,
  `CLAIM-ANIM-HAND-IK-FROM-CLIP-130`, `CLAIM-ANIM-CHILD-ASI-RUNTIME-130`,
  `CLAIM-ANIM-POSE-PROBE-TRAPS-130`, `CLAIM-ANIM-MOTO-STOP-RIDE-SPLIT-130`).
- `dayz-animation-pipeline` `vehicle-rider-ik-pose.md` §Own clips on the rider: the same
  route with clips generated by DayZATool, measured in game riding and stopped (LFRider on
  the H2R, DayZDiag 1.30.164014, dedicated server and the owning client, one player). Our
  `ANIMSET5` clips play; the steering poses span +/-45 degrees of real wheel angle on every
  bike (`Vehicles.agf:50`, `:1466`), so frames authored over a bike's lock left the hands
  44 mm off at full lock, and with frames over 45 degrees the hands followed the frame of the
  bars' measured angle, stopped and at 24-27 km/h; DayZATool clips play as absolute poses, so
  difference-style transitions collapsed the rider's torso onto one point and whole-body
  absolute ones did not;
  a probe for the bars' real angle; a scripted get-out. Corrected: `GetBoneIndexByName`
  returns negative hash-like ids for `RightHand` and others, not -1 (claims
  `CLAIM-ANIM-OWN-ANM-PLAYS-130`, `CLAIM-ANIM-MOTO-STEER-SCALE-130`,
  `CLAIM-ANIM-TRANSITIONS-ABSOLUTE-130`, `CLAIM-ANIM-BARS-ANGLE-PROBE-130`,
  `CLAIM-ANIM-POSE-PROBE-TRAPS-130`). `skeletal-anm-enfusion.md`: the DayZATool round trip
  measured on two 1.30 player clips, and running it headless on a Windows host
  (`CLAIM-ANIM-DAYZATOOL-ROUNDTRIP-130`). `blender-animation`: DayZATool is not off limits on
  a Windows host. Scoped the one-graph-mod warnings and LL-052 against the child-`.asi`
  route and the 1.30 motorbike graph (review by Codex, one round).

### Changed

- README: the skill index lists all 42 skills (five rows were missing); the DayZ-MCP
  section reflects its 75 tools; §9 now states the editing direction of
  `CONTRIBUTING.md` item 7 (this repository is the editable source; installed trees are
  promotion targets) and the DayZ build coverage (#16).
- `AGENTS.md`, `GETTING-STARTED.md`: skill and tool counts measured on the tree (42
  skills, ten Python tools) (#16); the Copilot and Cursor agent files (`.github/copilot-instructions.md`,
  `.cursorrules`) still said 16 playbooks and five tools (#27).
- The remaining Spanish passages are now English: about 10,000 lines in 129 files (skills,
  `knowledge/`, `decisions/` and tool READMEs), translated line by line so no claim range
  moved, behind a mechanical gate (code spans, links, numbers by value, epistemic tags, claim
  markers and Markdown structure per line) and reviewed for meaning pair by pair. Left as they
  were on purpose: the sealed `MOVED-EXACT` history block, quoted game messages, section
  names of documents outside the Pack, file names, and skill front-matter descriptions
  (#25).

- Audit procedure: coverage angles no longer require eight agents or a fixed model.
  Review assignment and the bounded product-based stop rule belong to the orchestrator.
  The evidence checks and domain coverage remain; unavailable independent review must
  be declared. No game API, artifact format or runtime behavior changed.
- `dayz-model-pipeline` and `dayz-texture-pipeline`: the Option A edits made in the installed skills
  on 2026-09-26 (tickets 718f and abef) are now in the Pack. `dayz-model-pipeline` unifies Regla 12/13
  and GLB on the measured FBX/Blender recipe axis (x,z,-y) with inverted faces and negated normals
  (offline gates, no in-game proof), and its procedural-texture presets pack SMDI as R=255, G=old R,
  B=old G, as `map-conventions` does. `map-conventions` cites the measured SMDI PAAs instead of the
  stale procedural table.
- `dayz-mcp-verify` 1.30 reference: a confirmation run (run 3: 50 and 100 dummies on a
  10-wide grid, 45 s settles, back on the grid before moving) averaged 60 FPS over 45 s
  with 100 moving dummies at 0.008 server cores. Run 2 had averaged 54.7 FPS there, with
  the host at 34 % CPU from other load. The reading that 100 dummies show is withdrawn:
  the table shows both runs and the difference is not isolated. The headless roboclient
  crash is 3 of 3. `dayz-test-ingame` gains two traps measured that day (a stale script
  log in a reused `-profiles=` directory, a stalled CPU sampler) and no longer presents a
  two-minute warm-up or a 45 s settle as validated.

### Fixed

- `dayz-mcp-verify` no longer says `PrintWindow(PW_RENDERFULLCONTENT)` returns a black D3D
  area: with the session unlocked and the display on it captures the scene (measured
  2026-09-28, more than 20 captures) (#21).
- `dayz-animation-pipeline` cited `MotorBikeSTM` as `Vehicles.agf:1582-1750`; the node
  closes at `:1751` (claim `CLAIM-ANIM-MOTORBIKE-STM-RANGE`) (#22).
- `dayz-model-pipeline` `py3d-direct-generation.md` still taught the 2026-07-06 "det=+1,
  never reverse" rule that `SKILL.md` Rule 12 contradicts; it now defers to Rule 12 and to
  the LL-504 measurement (#23).
- `dayz-test-ingame` no longer presents restarting Steam as the remedy for a stale
  `ActiveProcess` pid; the deterministic fix (copy the live pid, from a shell outside any
  sandboxed app) is (#20).
- `dayz-basebuilding`: `Fence.OpenFence()` does not consult the combination lock (#16).
- `dayz-model-pipeline` Rule 12: the Blender→DayZ map is the det=-1 reflection
  `(x,y,z)→(x,z,y)` with the face order kept and the normals negated. The previous recipe
  (`(x,z,-y)` det=+1 + reversed faces + negated normals) renders solid but MIRRORED, which no
  winding gate can see: confirmed in game (DayZDiag 1.29.163709) with one chiral model exported
  three ways; `P3D.transform(py3d.BLENDER_TO_DAYZ)` on its own renders inside-out and mirrored.
  Propagated to `py3d-direct-generation.md`, `lods-and-geometry.md`, `blender-workflow.md` (its
  OBJ Forward -Y / Up Z settings are Blender's own axes, not a conversion), `blender-visual-review`
  and `knowledge/DAYZ_TECHNICAL_NOTES.md` (#26).
- A cross-family review of #16-#23 (Gemini over the 78 harvest hunks, GLM over the
  `dayz-motorbikes` translation) fixed: a wheel-proxy claim in
  `dayz-vehicles/references/rip-import.md` that generalised a door-proxy finding to vanilla
  wheels (whose frames are mirrored per side); the `dayz-mcp-verify` heartbeat rule that sat
  after the teardown, a 2026-09-07 "doors do not open by MCP" bullet that predates
  `door_index`, and a locked session read as a black frame (it fails with
  `capture_backend_failed`); the `dayz-pbo-build` "`-temp` under `P:\`" rule, which did not
  reproduce later; the inventory-preview failures filed under LIGHTS in `dayz-vehicles`; the
  cooling-fireplace double cook filed under the action-system rules; list and placement
  slips; three translation slips in `dayz-motorbikes`; and the README skill count (#24).
- `compatibility-matrix.md`: a "DayZ 1.30 Experimental" section that locates the 1.30
  content of each skill (without re-verifying it), and rows for the three 1.30-only
  skills (#16).

- `dayz-animation-pipeline` `item-ik-and-hide.md`: switching back to the base instance takes
  the `.asi` path, as vanilla does (`PlayerBase.c:2107`); the page said
  `SetAnimationInstanceByName("Empty", 0.2)`, which nobody has run. It also said 1.30
  dropped the surrender dummy item: the item no longer goes into the hands, but its profile
  is still registered so that the child `.asi` is preloaded.
- `dayz-basebuilding` cited `BaseBuildingBase.CreateConstructionComponent` at
  `basebuildingbase.c:872-876`. In 1.30.164014 the override is at `871-875`.
- `sources/source-map.json`: `validate` was red on bc042c2 with 28 errors and
  is now green. The 25 skill files and receipt 53bcac92 that 5ad3174 and
  5f6568e left unmapped are now mapped, and `adjudications.json` is resealed.
- Skill text mangled by shell escapes since 2026-09-07: PowerShell double quotes ate the
  backtick and first letter of `requiredAddons`, `nullptr`, `null`, `try`, `throw`, `for`, `break` and
  `array.Remove` in `dayz-mod-workflow`, `dayz-pbo-build` and `enforce-script-reference`, and a
  Python `\v` escape broke two `DZ\vehicles` paths in `dayz-vehicles`. The StarDZ block of
  `enforce-script-reference`, committed twice, keeps one copy.
- `dayz-animation-pipeline` said the 1.29 player graphs, the vehicle graph among them,
  were opaque binaries (`anim-graph.md`, `skeletal-anm-enfusion.md`, `tooling-and-walls.md`,
  `vehicle-rider-ik-pose.md`, `SKILL.md`). The 1.29.0.163709 extraction has nine text `.agr`
  files in the old `$AnimGraph 7` format, `Vehicles.agr` among them; 1.30 changed the
  syntax, not text versus binary (claim `CLAIM-ANIM-GRAPH-TEXT-129`). `SKILL.md` also
  called the 1.29 graph monolithic and said the master graph uses `include` directives
  (0 hits in the 1.30 `.agr` files). `dayz-realistic-animation-director` said the same of
  the creature graphs; all six 1.29 animal `.agr` files are text.
- `dayz-animation-pipeline` `tooling-and-walls.md` said 1.30 mods can patch individual
  sub-graphs. That is now marked unsupported and the one-graph-mod wall stays in force:
  adding a vehicle type touches `Vehicles.agf`, `player_main.ast`, `player_main.asi` and,
  above 12, `player_main.agr`, all at vanilla paths (claim
  `CLAIM-ANIM-VEHICLETYPE-PATHS-130`), and the official @DayZ post of 2026-09-16 tells
  graph mods to redo their changes from scratch.

## [1.3.0] - 2026-08-25

### Removed

- The ODOL→MLOD conversion skill and its scripts are no longer distributed
  with the pack. Reading-side tooling stays; every consumer that needs an
  ODOL→MLOD step now takes an external, locally supplied backend, following
  the pattern `tools/dayz-odol-strict` already used (`--odol-backend` /
  `DAYZ_ODOL_BACKEND_ROOT`). References across skills, notes and tooling now
  point at that external converter.

## [1.2.0] - 2026-08-24

The pack's own gates went looking at themselves. A winding rule that had been
corrected at its source but not at its call-sites, a face flag prescribed in
the same file that measures it inert, a far-LOD target its own census reads as
the failure, and a privacy check that passed over six physical roots because
they were spelled with dashes instead of separators. Contradictions were
adjudicated by which side carried a measurement; where neither did, the entry
says so rather than picking one.

### Added

- Three tools that reached the tree without a changelog line:
  `tools/dayz-script-validator` (pre-PBO linter for Enforce Script,
  `config.cpp`, `.layout` and `.rvmat` — the boot-time failures an editor's
  compile check does not see), `tools/dayz-layout-viewer` (one `.layout`
  rendered at four viewports in a single self-contained HTML, which is where
  exact-pixel-versus-proportional bugs become visible without a build) and
  `tools/dayz-vehicle-proxy-contract` (offline gate for proxy reachability,
  source-OBJ fit and required engine properties). The pack ships nine tools.
- Four more author-owned skills from the live store: `dayz-ai-patterns`,
  `dayz-realistic-animation-director`, `uv-clean-atlas`, `3d-generation-harness`.
  Image-to-3D generators named by the harness (`hunyuan3d-local` and kin) are
  optional/external and are not shipped. PartUV weights and Expansion eAI
  source are cited, not redistributed.
- Eight author-owned 3D/pipeline skills that the pack already cited but did not
  ship: `dayz-model-pipeline`, `dayz-p3d-audit`,
  `dayz-p3d-inspector`, `dayz-proxy-align`, `dayz-animation-pipeline`,
  `mixamo-retarget`, `blender-assembly`, `blender-visual-review`. The vendored
  py3d 1.4.0 wheel those p3d skills used to carry is not included; use
  pack `tools/py3d` 1.5.0 (`pip install -e tools/py3d`). Mixamo/Adobe assets
  are not redistributed.
- Ten author-owned skills that the pack already cited but did not ship:
  `enforce-script-reference`, `dayz-mod-workflow`, `dayz-texture-pipeline`,
  `dayz-particles`, `dayz-sound-system`, `dayz-ui-development`, `dayz-doors`
  (including the author's three worked-example `.p3d`s), `dayz-physics-engine`,
  `dayz-preflight`, `dayz-pbo-build`. The vendored py3d 1.4.0 wheel that
  `dayz-pbo-build` used to carry is not included; use pack `tools/py3d` 1.5.0.
- Routing instruction (AGENTS.md step 0 and README §0): before real
  multi-session work, ask which durable memory the human will use; recommend
  Obsidian or an equivalent plain-Markdown folder and do not proceed silently
  without one.
- `tools/dayz-3d-viewer` — sixth pack tool. Converts an MLOD `.p3d` (and
  optional PAA / RVMAT) to a deterministic `.glb` and a Three.js HTML
  viewer (`python -m dayz_3d_viewer`). Pillow and LZO are optional extras;
  three.js 0.160.0 is loaded from a CDN, not bundled.
- `skills/dayz-3d-viewer` — playbook for the viewer tool. Scripts and the
  old py3d 1.4.0 wheel stay out of the skill; invocations are
  `python -m dayz_3d_viewer`.
- `examples/end-to-end` — synthetic MLOD walked through py3d, model
  preflight and the 3D viewer. `run.py` executes steps 1–3. ODOL,
  animation and UI tools are named and skipped: they do not fit this
  asset.

### Changed

- Renamed the ripped-vehicle import skill from its previous directory to
  `skills/rip-vehicle-import/` and the companion reference
  `skills/dayz-vehicles/references/rip-import.md`. Public prose now uses
  neutral import terminology; measured geometry, hashes, LODs and gates are
  unchanged.
- Synced author working-copy updates into `dayz-feature-spec` (CHK017/CHK018),
  `dayz-vehicles` (extracted references plus day-0 viewer/signoff doctrine) and
  `rip-vehicle-import` (`B7_VISUAL_SIGNOFF`). Brand tokens stay neutralized.
- The DayZ-MCP bridge that `dayz-mcp-verify` drives is now public at
  https://github.com/willy92wins/dayz-mcp (MIT). The README, the bridge
  protocol note and `.mcp.example.json` point at it with the install one-liner
  instead of describing the skill as methodology for a private tool.

### Fixed

- README §4 said those ten skills (and the 3D playbooks still arriving) were
  first-party Anthropic content, not redistributable, and told readers to
  install the `anthropic-skills` plugin. That was false: they are the author's;
  `anthropic-skills` is only the local plugin folder name.
- `AGENTS.md` counted six tools while `TOOLS.md` counted nine, and the README's
  `tools/` row and structure diagram both named six of the nine. The canonical
  agent file was the one that was wrong.
- Eighteen tracked files had been edited without refreshing their `output_hash`
  in `sources/source-map.json`. The cost was not cosmetic: `gate` only runs the
  double build when no finding carries error severity, so the stale hashes made
  `build_reproducible` report `SKIPPED` — with no reason printed — and the
  pack's headline property went unmeasured. Gate is back to 7/7 with two
  byte-identical builds.
- The pack taught, in six places, that the Blender Z-up to DayZ Y-up rotation
  flips face handedness and that every face in every LOD must therefore be
  reversed. It does not. That rotation (`x'=x, y'=z, z'=-y`) has determinant
  +1, so it preserves winding; reversing anyway yields 100% flipped faces — a
  model visible only from inside. Only a reflection (determinant < 0, such as
  the pure swap a glTF import uses) requires the reversal. Rule 12 of
  `dayz-model-pipeline` already said so; the correction had not reached three
  stale cross-references inside that same file, two further files, or
  `references/py3d-direct-generation.md`, where the checklist at line 228 went
  as far as declaring `UNIFORM_FLIPPED` the correct post-fix state and
  `UNIFORM_NON_FLIPPED` the mark of a skipped step — the exact opposite of what
  line 263 of the same file says a correct assembly reports.
- `check_dayz_winding.py` printed its outward-normal fraction and then ignored
  it, so a model with inward normals still exited 0. The measurement is now the
  verdict, with a threshold placed where the metric can actually discriminate,
  and an unreadable model exits 2 instead of passing.
- `rip-import.md` prescribed the MLOD face flag `0x20000` for two-sided
  rendering in the same file that records, twenty lines later, the in-game test
  showing it does nothing. The prescription is withdrawn in the four places it
  appeared. What is established is bounded to what was measured: setting
  `0x20000` did not work, and double-siding the geometry does. Whether DayZ
  ignores a "both sides" face flag in general is still open, because
  `dayz-custom-infected.md` disputes the bit itself (`0x20000` against the
  Bohemia wiki's `0x00000020`) and the wiki value has never been tested.
- Invariant 13 of `dayz-vehicles` prescribed flipping a far LOD to 100%
  cross-outward, four lines above the census that measures ~98% cross-outward
  as the inverted state and lands the fix at ~2%, confirmed in-game on SUB_BRZ.
  Following the prescription delivered you into the state the measurement
  calls broken. The target is retired; the distinction the two draw — black is
  stored normals, transparent is vertex order — is kept, since it is the
  measurement's own.
- `killers-detail.md` explained that an inverted collision LOD hides behind a
  correct-looking model because "the renderer draws both sides". DayZ renders
  single-sided with backface culling, which the pack knows from two independent
  in-game cases. The same file also prescribed an absolute
  "cross-product must point AWAY from mesh center" detection fifteen lines
  above the block recording that this heuristic false-positived on every
  Blender export and was disabled — the disablement that let an inverted
  collision sphere pass a full audit as ALL PASSED. Both now name the relative
  comparison against the Visual LOD that `audit_p3d.py` actually runs.
- Six published files carried a physical system root, which `validate_privacy`
  is meant to prevent and reported zero findings on. Its two patterns require
  path separators and correctly exempt the `<you>` placeholder; neither can
  reach the same path flattened into one dash-joined name component sitting
  further along the very same line. Whoever scrubbed those files replaced the
  one occurrence the gate inspects, and the gate inspects only there. The
  roots are gone and a third pattern covers the flattened shape, with a test
  written to fail first — and which did.

### Removed

- `skills/grok-handoff-template`, `skills/qwen-handoff-template` and
  `skills/zcode-handoff-template`. They arrived under version control on
  2026-08-22 and are the process layer 1.1.0 deliberately stopped publishing:
  how to drive a paid CLI, a local Ollama model and a vendor app, not how to
  mod DayZ. They were also the only Spanish files left under `skills/`, they
  referenced a `codex-handoff-template` this pack does not ship, and one
  reference published a single machine's tool paths. They were never in
  `promotions/promotion-map.json` either, so they were never governed content.

## [1.1.0] - 2026-08-15

The first release shipped the author's project-management layer along with the
product. This one separates them, and gives agents other than Claude Code a way in.

### Added

- `AGENTS.md` — the canonical agent file, in English, covering routing, the four
  rules, layout, installation and the gates. `CLAUDE.md`, `GEMINI.md`,
  `.cursorrules` and `.github/copilot-instructions.md` are entry points that
  point at it, so the pack is discoverable from more than one host.
- `TOOLS.md` — an index of all five bundled tools with what each one does, how to
  run it and, deliberately, **what it refuses to do**. `tools/dayz-ui-lab` was
  absent from the README entirely and is now documented.
- `knowledge/dayz-mcp-bridge-protocol.md` — the in-game verification bridge that
  `dayz-mcp-verify` drives, previously present only as a one-line caveat saying
  it was not public. The note carries the tool surface, the design invariants
  worth copying, and the engine facts the bridge cost in-game cycles to learn:
  a server-side seat is not client ownership, `SetThrottle` sets *future* input
  that `CarScript.OnInput` then overwrites, `DEVELOPER` is not defined in
  DayZDiag while `DIAG_DEVELOPER` is, and freecam freezes the simulation you are
  trying to measure. Each cited to vanilla `path:line`.
- `.mcp.example.json` — example client wiring. Named `.example` on purpose:
  agents auto-start servers declared in `.mcp.json`, and a failed launch on every
  session is worse than no config.
- README §7 rule 7, **keep a durable memory outside the agent**, recommending a
  plain-Markdown vault (Obsidian) and saying what earns a note. The practice that
  produced this entire pack appeared nowhere in it: Obsidian was named only as an
  internal promotion target, and the `[[wikilink]]` syntax in `vault-notes/` was
  explained as a formatting quirk rather than as the mechanism it is.

### Removed

- `plans/`, `specs/`, `promotions/receipts/`, `promotions/adjudications.json`,
  `HANDOFF.md` and the old Spanish `CLAUDE.md`. These were the internal process
  layer: phase roadmaps, session state and promotion bookkeeping. They described
  how the work was run, not what the pack is, and one of them published a private
  workflow instruction and a set of gotchas that had been stale for weeks.

### Fixed

- The README structure diagram was missing two skills (`dayz-clothing`,
  `dayz-persistence`) and one whole tool (`dayz-ui-lab`), and still quoted py3d
  at `1.4.0` after the 1.5.0 sync.

## [1.0.0] - 2026-08-15

First public release. Everything below was accumulated across r21 phases 01-04
and is published together.

### Added

- `knowledge/vault-notes/dayz-world-arena-optimization.md`: what the Enforce
  compiler actually charges per script module, and why almost nothing that looks
  like a size proxy is one — a million source bytes removed bought 0 kB of arena.
  Includes the vanilla early-facade pattern that moves method bodies out of the
  World arena, with its four pieces re-verified in `P:\scripts` on 1.29.
- `rip-vehicle-import` cookbooks (`family-b/`), archived runbooks (`history/`) and the
  classify viewer, which reviews a Blender sitting without opening Blender. Its
  three Three.js libraries are **not** bundled; the viewer README says where to
  fetch them, matching the pack's existing policy on third-party tools.
- `dayz-vehicles` archived gate ladders (`history/`).
- `skills/_shared/pack_skill.py`: packages a skill folder into an installable
  `.skill` zip on Windows, where the upstream packager reads `SKILL.md` without
  an explicit encoding and dies on any em-dash or accent under cp1252.
- `dayz-clothing` skill: the worn-clothing pipeline verified in-game on DayZ
  1.29, covering the three silent failure modes that make a custom
  `ClothingTypes` item load as nothing, float, or come apart. Its helper
  scripts ship with placeholder paths and must be re-pointed before use.
- Compatibility-matrix rows for `dayz-clothing` and `dayz-persistence`. The
  latter closes a gap: the skill shipped without a row, so the matrix covered
  14 of 16 skills while claiming to cover all of them.
- py3d `KNOWN-ISSUES.md`: the published blind spots of the library, including
  three checks that cannot fail for the reason you would rely on them for —
  `save(verify=True)` compares no coordinates, `python -m py3d diff` calls
  materially different models equal, and `audit_p3d.py` can print `ALL PASSED`
  having checked nothing.
- py3d absolute winding check (`_check_winding_absolute` with normal-agreement
  and edge-coherence measures) and its council regression tests.
- In-game verified skill knowledge written between 2026-07-30 and 2026-08-13:
  worn clothing binds through `DayzTemporarySkeleton` rather than
  `OFP2_ManSkeleton`; starting CF on a mission whose persistence was written
  without it crashes the server hard while naming an unrelated vanilla entity;
  the diag RPT buffers about 52 KB.
- r21 Phase 04 strict 3D tooling: SEAnim v1 / `RTM_MDAT` / `RTM_0101`
  reader-writer-inspector, contract-driven MLOD pre-export validation and a
  read-only ODOL v53-v55 anatomy/diff adapter with authorized fixtures.
- py3d 1.4.0 proxy lifecycle with explicit raw/engine frames, strict anatomy,
  atomic align/remove operations and reproducible wheel manifest.
- Rollout projections for model preflight, animation formats, strict ODOL
  parity and proxy lifecycle, including an explicit-root, backup-preserving
  no-write/apply script.
- r21 Phase 01 evidence contracts: source map, executable-claim registry and
  local-root templates.
- Root MIT license, third-party notices, contribution policy and per-skill
  compatibility matrix.
- Source-verified guidance for injected-object Forward Contracts, historical
  PBO recovery, crash-safe evidence, authority and loopback boundaries,
  incremental rebuilds, vehicle get-in/action contracts, winding lineage and
  material overrides.

### Fixed

- **Two skill descriptions were not valid YAML** and no gate had said so.
  `dayz-clothing` carried `Use for: mod de ropa` and `dayz-persistence` carried
  `auditing DayZ persistence: OnStoreSave/...`; an unquoted `: ` inside a YAML
  scalar parses as a nested mapping. Found by re-pinning the external reference
  validator, which is the entire reason criterion A3 asks for a second
  implementation — the pack's own validator checks the caps and the field names
  and had passed both files.

### Changed

- **Agent Skills reference validator re-pinned to `skills-ref==0.1.1` from PyPI**,
  whose console script is `agentskills`. The previous pin was a git commit that is
  no longer reachable in `anthropics/skills`, and whose directory is gone from
  HEAD. `packctl gate` now looks for either command name, so an existing checkout
  keeps working. 16 of 16 skills validate.
- **py3d 1.4.0 → 1.5.0, distribution renamed `py3d` → `py3d-dayz`.** The pack
  now takes its py3d bytes from the published fork
  `willy92wins/py3d-dayz@c50321c`, which was ahead of the pack and already
  carried the release text. The importable module stays `py3d`; only the
  distribution name changes, because `py3d` on PyPI is an unrelated library.
  The version moved rather than being re-sealed again because `1.4.0` had come
  to designate three different contents distinguished only by a manifest seal.
  New reproducible wheel: `py3d_dayz-1.5.0-py3-none-any.whl`, SHA-256
  `16eac9218cddb02b52b533540c0259c33d5e5b2d6ad2cd28444ef049d608a73b`.
- `audit_p3d.py` moves from `tools/py3d/rollout/` to `tools/py3d/tools/`,
  matching the published layout.
- Distinguish fail-closed ODOL parity inspection from partial MLOD recovery;
  the compatible unknown-license backend remains external and SHA-256 pinned.
- Normalized all 14 skill descriptions to the official 1024-character limit.
- Coupled `dayz-test-ingame` and `dayz-mcp-verify` to the managed
  `dayz_test_run` / `dayz_test_stop` lifecycle.
- Hardened generated test launchers so credentials are scoped to child
  processes and no VPP password is packaged by default.
- Promoted the validated Phase 01 snapshot from commit
  `7a25432febc112a957a7c1ef7a7d2c16c221b24f` to Obsidian and all configured
  skill targets with create-only receipt `c7b5366cc761a8038e52f6a2`.

### Fixed

- Make the py3d wheel builder and rollout work under Windows PowerShell 5.1,
  including deferred `$PSScriptRoot` defaults and explicit native
  `git apply` exit-code capture.
- Replace a fabricated `py3d.read_p3d` reference with the verified
  `py3d.P3D(stream)` API in the animation projection.
- Promotion now durably synchronizes and safely removes verified Windows
  sidecars containing read-only files while preserving fail-closed behavior
  for unrelated permission errors.

### Security

- Explicitly exclude secrets, personal identities, private absolute paths,
  proprietary game data and incompatible third-party payloads from releases.
