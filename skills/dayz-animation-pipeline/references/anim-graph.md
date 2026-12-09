# Anim graph, state machines, commands & ASI structure (sprint 2026-05-28)

The animation **graph** is the layer DayZ uses to drive characters and creatures: state machines, transitions, commands fired by the engine/AI/script, variables that conduct blending, and the **ASI** (animsetinstance) catalog that maps state names to `.anm` files. This reference covers the parts of that system that you can read in plain text from vanilla unpacked data — and refuses the parts that don't exist.

All `[VERIFIED-vanilla]` items below were greped directly against the unpacked vanilla in `DZ/` + `SurvivorAnims/` (sprint 2026-05-28). Cross-ref vault: `20_Knowledge/dayz-animations-creatures-weapons.md`.

## Where the source of truth lives in vanilla

| Topic | Vanilla path | Format |
|---|---|---|
| Player master graph index (1.30 Exp) | `DZ/anims/workspaces/player/player_main/player_main.agr` (added 2026-09-16, DayZ 1.30 Exp) [EXACT] | text (`AnimSrcGraph` with `GraphFilesResourceNames` at `player_main.agr:1587`) |
| Player sub-graphs (Locomotion, Vehicles, Actions, Combat...) | `DZ/anims/workspaces/player/player_main/*.agf` (added 2026-09-16, DayZ 1.30 Exp) [EXACT] | text Enfusion Config (`AnimSrcGraphFile`); in 1.29 these were `.agr` files, also text, in the old `$AnimGraph 7` format (corrected 2026-09-28, see §Vehicles.agf) |
| Player commands + transitions (pre-1.30 source) | `SurvivorAnims/animgraph/player_main/*.agr` | text |
| Animal/infected/predator graphs | `DZ/animals/animations/!graph_files/<species>/*_graph.agr` | text |
| Skeleton LOD and missing bones | `DZ/anims/cfg/skeletons.anim.xml` (added 2026-09-16, DayZ 1.30 Exp) [CHANGELOG] | XML (`lod` attribute only; 250 bone limit removed) |
| ASIs (player + props + weapons) | `DZ/anims/workspaces/player/player_main/` | text (`$animsetinstance`) |
| Event table | `DZ/anims/workspaces/player/Player_EventTable.ae` | text |
| Workspaces | `DZ/anims/workspaces/player/player_main/*.aw` (compiled), `SurvivorAnims/animgraph/player_main/*.aw` (source) | text |

You can `grep` all of these in-sandbox if the vanilla data is unpacked on the user's `P:\`. The `.anm` files themselves are binary — leave them to DayZATool / Workbench.

## Commands — `CMD_*` UPPER_SNAKE [VERIFIED-vanilla]

Casing is real and exact: prefix `CMD_`, `UpperCamel` suffix. Community tutorials and video transcripts often render these as `cmd death` or `cmd_death` — **wrong**, use the column from the table.

### Animal commands

Source: `DZ/animals/animations/!graph_files/ambientlife/ambientlife_graph.agr`. Same set appears in herbivores/predators/wolf graphs.

| Command | Triggers |
|---|---|
| `CMD_Death` | death state |
| `CMD_LookAt` | head/look tracking towards target |
| `CMD_LookAtXChange` | sub-command for look-at axis change |
| `CMD_Attack` | enter attack state |
| `CMD_AttackSuccess` | attack connected → apply damage. **There is no `CMD_Success` alone** — community tutorials get this wrong |
| `CMD_Hit` | recv hit |
| `CMD_AnimCallBack` | generic event callback |

### Player commands

Source: `SurvivorAnims/animgraph/player_main/{combat,locomotion,player_main}.agr`.

| Command | Triggers |
|---|---|
| `CMD_WeaponFire` | weapon fire (value 2 = fire while cocked-empty, see `combat.agr:850`) |
| `CMD_Reload_Magazine` | full magazine reload |
| `CMD_Reload_BoltAction` | bolt-action reload |
| `CMD_Reload_Chambering` | chamber a round |
| `CMD_Reload_ChamberingFast` | fast chambering variant |
| `CMD_Reload_Clip` | clip reload |
| `CMD_Modifier_Additive` | **state modifier** for sickness/cough/sneeze (`locomotion.agr:3935-3962`). **NOT for reload** — see the refutation below |

### Driving a graph branch from script: an additive-modifier id of your own (source_verified)

An `AnimSrcNodeBlendT` can be switched by a script integer with no new command and no `.agr` edit: the node tests `TriggerOn "GetCommandI(CMD_Modifier_Additive) == 77"` and `TriggerOff "GetCommandI(CMD_Modifier_Additive) == -1"`, and the script side raises that value with `GetCommandModifier_Additives().StartModifier(77)` and clears it with `CancelModifier()` on the same handle. `GetCommandI` reads it like any other command — 77 while the modifier is on, -1 once it expires — so the whole "script changes the animation branch" channel is one integer and one trigger pair on a node type that already exists. The node is still yours to add: the mod put `MoonAirLegsBT` in its own `master.agf`; what it does not touch is the `.agr` graph. `77` is the mod's own id — vanilla passes symptom `animID`s from config, and this pass did not check whether 77 collides with one.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

The modifier is time-limited: the mod re-issues `StartModifier` every 0.1 s (`MOONAIR_SIGNAL_INTERVAL`) for as long as the state must hold, and repeats it a few times on cancel, so treat it as a pulse you keep alive, not as a latch. The expiry period itself is not measured here; the mod only works around it (Moon: moongrav/anims/master.agf:85-97, moongrav/scripts/4_World/MoonAirAim.c:1, :106-128).

### New Player Commands in DayZ 1.30 [EXACT]

In DayZ 1.30 (`exp\scripts\scripts\3_Game\dayzplayer.c:766-767, 889-899`), 11 new Full-Body action commands (`CMD_ACTIONFB_*`) and new modifier action commands (`CMD_ACTIONMOD_*`) are registered in `DayZPlayerConstants`:

| Command | Constant Value | Stance / Context (`dayzplayer.c`) |
|---|---|---|
| `CMD_ACTIONMOD_COMBINATIONLOCK` | `256` | Mod action: combination lock (erc, cro) (`dayzplayer.c:766`) |
| `CMD_ACTIONMOD_WASHFACE` | `257` | Mod action: wash face (`dayzplayer.c:767`) |
| `CMD_ACTIONFB_COMBINATIONLOCK` | `256` | Full-body: combination lock (pne) (`dayzplayer.c:889`) |
| `CMD_ACTIONFB_WASHFACEPOND` | `257` | Full-body: wash face in pond (cro) (`dayzplayer.c:890`) |
| `CMD_ACTIONFB_BUILDROPELADDER` | `258` | Full-body: build rope ladder (cro) (`dayzplayer.c:891`) |
| `CMD_ACTIONFB_BRICKSTACK` | `259` | Full-body: brick stacking (erc, cro) (`dayzplayer.c:892`) |
| `CMD_ACTIONFB_BRICKTROWEL` | `260` | Full-body: brick trowel (erc, cro) (`dayzplayer.c:893`) |
| `CMD_ACTIONFB_MIX_MORTAR` | `261` | Full-body: mix mortar in bucket (cro) (`dayzplayer.c:894`) |
| `CMD_ACTIONFB_DRINKWELL_BUCKET` | `262` | Full-body: drink from well bucket (erc) (`dayzplayer.c:895`) |
| `CMD_ACTIONFB_SHARPEN` | `263` | Full-body: sharpen tools with stone (cro) (`dayzplayer.c:896`) |
| `CMD_ACTIONFB_WASHFACEWELL` | `264` | Full-body: wash face at well (erc) (`dayzplayer.c:897`) |
| `CMD_ACTIONFB_WETCLOTH` | `265` | Full-body: wet cloth in pond (cro) (`dayzplayer.c:898`) |
| `CMD_ACTIONFB_WETCLOTHWELL` | `266` | Full-body: wet cloth at well (erc) (`dayzplayer.c:899`) |

## Player command state machine — swapping `COMMANDID_FALL` for `COMMANDID_MOVE` (source_verified)

Aiming while airborne does not need a physics change: the fall command can be released and a move command started while the body keeps falling. In `ModCommandHandlerBefore`, when the current command is `COMMANDID_FALL`, not finished, and the player wants to aim: call `GetCommand_Fall().Land(HumanCommandFall.LANDTYPE_NONE)` to release the graph and mark the state pending; the swap to `StartCommand_Move()` happens on the first later tick where the command id has left FALL or is finished, the fall command no longer reports `IsLanding()`, or three ticks have passed. The physics keeps falling and the command reads Move, so the graph serves the move branch with whatever pose the mod layers on top.

The rest of the state exists to keep the engine consistent with that lie:

- `GetInputController().OverrideMovementSpeed(HumanInputControllerOverrideType.ONE_FRAME, 0)` every tick, so the moving command does not actually walk the player; when the stance is a crouch, `GetCommand_Move().ForceStance(STANCEIDX_RAISEDERECT)` raises it for the aim.
- `override bool IsAlreadyInFallingCommand(int)` returns true while pending or aiming, so the engine does not re-enter the fall branch.
- `override bool IsLanded(int)` returns false until `!PhysicsIsFalling(false)` and 0.25 s of airtime, then plays the landing clip and returns true.
- `CanJump()` and `CanClimb()` return false in that state.
- The aim flag is a synced bool: `RegisterNetSyncVariableBool` plus `SetSynchDirty()` on the server, so remote instances animate the same.

(Moon: moongrav/scripts/4_World/MoonAirAim.c:177-260, :272-298, :382-396)

## Variables — `#Var` declarations [VERIFIED-vanilla]

Animal graphs declare variables with `#Var <name> <type> <default> <min> <max> ""`. Examples from `herbivores_graph.agr`:

- `#Var speed float 0.0 0.0 5.0 ""` — used by the locomotion blend tree.
- `#Var SlopeAngleX float 0.0 -90.0 90.0 ""` — provided by the engine, drives terrain alignment.
- `#Var SlopeAngleZ float 0.0 -90.0 90.0 ""` — same.

`swimming` is **NOT** a `#Var` in any animal graph. In the player it appears as a state tag (`TagSwimming`, `SwimmingMaster` in `locomotion.agr`), not as a numeric variable. Community tutorials that treat `swimming` as a creature variable are inventing it.

### DayZ 1.30: ControlTemplate in AnimSrcGraph (.agr) [EXACT]

(until 1.29: `#Var` declarations were used in animal graphs; since 1.30: `#Var` is completely replaced by `ControlTemplate AnimSrcGCT`). In 1.30, variables are declared in the root `.agr` file (`AnimSrcGraph`) under `ControlTemplate`:

```enfusion
// [EXACT] exp\animals\DZ\animals\animations\!graph_files\wolf\wolf_graph.agr:4-16
 ControlTemplate AnimSrcGCT "{6930A8DF8B23ACB9}" {
  Variables {
   AnimSrcGCTVarFloat speed {
    DefaultValue 0
    MinValue 0
    MaxValue 5
   }
   AnimSrcGCTVarFloat turn {
    DefaultValue 0
    MinValue -180
    MaxValue 180
   }
   AnimSrcGCTVarInt behaviorAction {
```

## Terrain alignment [VERIFIED-vanilla]

There is no special "terrain alignment node". It's an `AnimNodeRot` that consumes `SlopeAngleX/Z` multiplied by `0.01745329` (= π/180, degrees → radians):

- Wolf: `wolf_maingraph.agr:3` — `"AlignToTerrain_Rot" "" "Master_SM" "SlopeAngleX * 0.01745329..."`
- Herbivores: `TerrainRot_Deers`, `TerrainRot_CowAndBull`, `TerrainRot_BoarAndPig`, `TerrainRot_SheepAndGoat` — same shape.

For a new creature, **copy the formula from the vanilla animal closest in proportions** (large quadruped → cow, medium → boar, small → sheep). Don't reinvent.

### DayZ 1.30: AnimSrcNodeProcTransform in .agf [EXACT]

(until 1.29: terrain alignment was declared as `AnimNodeRot` inside `.agr`; since 1.30: terrain alignment is declared as an `AnimSrcNodeProcTransform` procedural node inside the submodule `.agf` file):

```enfusion
// [EXACT] exp\animals\DZ\animals\animations\!graph_files\wolf\wolf_maingraph.agf:5-18
    AnimSrcNodeProcTransform AlignToTerrain_Rot {
     EditorPos -1 -4.7
     Child "Master_SM"
     Expression "SlopeAngleX  * 0.01745329251994329576923690768489"
     Bones {
      AnimSrcNodeProcTrBoneItem "{6930A8DF8B23795C}" {
       Bone "scene_root"
       Axis X
       Space Model
       Op Rotate
       Amount 1
      }
      AnimSrcNodeProcTrBoneItem "{6930A8DF8B237969}" {
       Bone "lflegcollarbone"
```

The same node type is also a **fixed pose offset**, and that is a second use the terrain-alignment examples do not show (source_verified). `Expression "1.0"` makes it always on; `Child "LocomotionQ"` puts it in the locomotion branch; the `Bones` block carries 37 constant rotations — every one of them an `AnimSrcNodeProcTrBoneItem` with `Space Local` / `Op Rotate` — over 16 leg bones (`LeftUpLeg`, `LeftUpLegRoll`, `LeftHipExtra`, `LeftKneeExtra`, `LeftLeg`, `LeftLegRoll`, `LeftFoot`, `LeftToeBase` and the right-side mirrors), with `Amount` between −0.44 and 0.62 rad. The blend with normal locomotion comes from being a child of `LocomotionQ`, not from the expression — a constant expression does not cross-fade anything. The node ids are hand-written ASCII: `{4D4F4F4E41495200}` spells `MOONAIR` plus an index, so at least in this node type they do not have to be generated hashes; type your own and keep them unique in the file (Moon: moongrav/anims/master.agf:112-377).

## ASI — `$animsetinstance` structure [VERIFIED-vanilla]

ASIs map `StateName.SubName.Phase` → `{GUID}path.anm`. They form a parent chain (one base `.asi` + children that override). Example from the 1.29 `DZ/anims/workspaces/player/player_main/player_main_rifle.asi:1-6`:

```
$animsetinstance {
  #template "{GUID}DZ/anims/workspaces/player/player_main/player_main.ast"
  #nparents 1
  #parent  "{GUID}DZ/anims/workspaces/player/player_main/player_main.asi"
  $animations {
    "ActionContinuous.BlowFireplaceCro.In" "{GUID}DZ/anims/anm/player/..."
    ...
  }
}
```

- `#template` → the `.ast` (animset template) that defines which states this instance can populate.
- `#parent` → another `.asi` to inherit from. `player_main.asi` is the root of the player chain.
- `$animations` → the state-to-anm mapping. State path is dotted: `Category.SubCategory.StateName`.

### DayZ 1.30: AnimSetInstanceSource (.asi) [EXACT]

(until 1.29: `.asi` files used the proprietary `$animsetinstance` syntax with `#template`, `#parent`, `$animations`; since 1.30: `.asi` files use Enfusion Config syntax `AnimSetInstanceSource`):

```enfusion
// [EXACT] exp\anims_workspaces\DZ\anims\workspaces\player\player_main\player_main_rifle.asi:1-15
AnimSetInstanceSource {
 Template "{F0C651DE8E24A5DE}DZ/anims/workspaces/player/player_main/player_main.ast"
 ParentTemplates {
  "{0F5E6205A5E823C3}DZ/anims/workspaces/player/player_main/player_main.asi"
 }
 Lines {
  AnimSetInstanceSource_Line "ActionContinuous.BlowFireplaceCro.In" {
   Resource "{DACEA97B45382D18}DZ/anims/anm/player/actions/items/p_rfl_cro_blow_fireplace_in.anm"
  }
  AnimSetInstanceSource_Line "ActionContinuous.BlowFireplaceCro.Loop" {
   Resource "{71CBDFD73BA4352D}DZ/anims/anm/player/actions/items/p_rfl_cro_blow_fireplace_loop.anm"
  }
  AnimSetInstanceSource_Line "ActionContinuous.BlowFireplaceCro.Out" {
   Resource "{17BC83680E9A434B}DZ/anims/anm/player/actions/items/p_rfl_cro_blow_fireplace_out.anm"
  }
```

### Player ASI catalog [VERIFIED-vanilla `DZ/anims/workspaces/player/player_main/`]

| ASI | Purpose |
|---|---|
| `player_main.asi` | base / root parent for all |
| `player_main_1h.asi` | one-handed items/weapons |
| `player_main_1h_restrained.asi` | one-handed + restrained |
| `player_main_2h.asi` | two-handed items/weapons |
| `player_main_heavy.asi` | heavy items (wheel/door/barrel) — target of `AddItemInHandsProfileIK` for heavy |
| `player_main_pistol.asi` | pistols |
| `player_main_rifle.asi` | rifles |
| `player_main_bow.asi` | bow (partial, see vol.3 caveat — additive locomotion unfinished) |
| `player_main_surrender.asi` | hands up |
| `menu_rifle.asi` | rifle in menu/preview |
| `props/*.asi` | 30+ ASIs, one per prop |
| `weapons/*.asi` | one per specific weapon (`player_main_akm.asi`, `player_main_1911.asi`, ...) |

### Weapon state path convention [VERIFIED-vanilla]

Weapon-specific ASIs use `WeaponOperations.<RigKey>.<StateName>` where `<RigKey>` encodes pose + rail accessory system (e.g. `ErcRas` = erected + rail-accessory).

Example (`weapons/player_main_1911.asi`):

| State path | Maps to |
|---|---|
| `WeaponOperations.ErcRas.FireCocked` | `p_erc_empty_cocked_1911_ras.anm` |
| `WeaponOperations.ErcRas.ReloadMagazineDetach` | `p_erc_reload_mag_remove_1911_ras.anm` |

Real state names corrected from community/video tutorial naming:

| Tutorials call it | Real state | Notes |
|---|---|---|
| "weapon cocked" | `FireCocked` | fired while cocked-empty |
| "mag remove" | `ReloadMagazineDetach` | the `.anm` filename has `_mag_remove_` but the state name is `ReloadMagazineDetach` |
| "bullet in chamber" | **no such state** | chambering uses commands (`CMD_Reload_Chambering`, `CMD_Reload_ChamberingFast`), not a state name |

## Vehicles.agf & Enfusion .agf format (added 2026-09-16, DayZ 1.30) [EXACT]

Starting with DayZ 1.30 Exp, the player sub-graphs live in `.agf` text files (`AnimSrcGraphFile`) referenced by `GraphFilesResourceNames` in `player_main.agr:1587`. The vehicle graph `DZ/anims/workspaces/player/player_main/Vehicles.agf` (3654 lines) is the reference implementation. Extraction root for the citations below: `E:\DayZ-Exp-Extract\1.30.164014\exp\anims_workspaces\DZ\anims\workspaces\player\player_main\`.

```
// Vehicles.agf:1564-1576
AnimSrcNodeBlendT MotorBikeB {
 EditorPos 4 -18.3
 BlendTime "0.3"
 BlendFn S
 Condition "VehicleType == 10 || VehicleType == 11"
 Child0 "VehicleSTM"
 Child1 "MotorBikeSTM"
 OptimizeMin 1
 OptimizeMax 1
 SelectMainPath 0
}
```

Node types seen in the file (each with the line where the first instance starts):
- `AnimSrcNodeBlendN`: multi-input threshold blend (`BlendWeight "VehicleSpeed"`, `Thresholds { 3.5 8 }`, `Vehicles.agf:5-16`).
- `AnimSrcNodeBlendT`: conditional transition selector (`Condition`, `BlendTime`, `Child0`/`Child1`, `Vehicles.agf:1564`).
- `AnimSrcNodeBlend`: continuous 2-input formula blend (`MotoYIntertiaB`, `Vehicles.agf:1556`).
- `AnimSrcNodePose`: 1D static pose evaluated along its timeline by a variable (`Vehicles.agf:47-51`).
- `AnimSrcNodeStateMachine`: hierarchical state machine with `states { AnimSrcNodeState ... }` and `transitions { AnimSrcNodeTransition ... }` (`MotorBikeSTM`, `Vehicles.agf:1582-1751`; the node's closing brace is at `:1751`) [EXACT][CLAIM-ANIM-MOTORBIKE-STM-RANGE].
- `AnimSrcNodeIK2Target` and `AnimSrcNodeIK2`: two-bone IK pinning the driver's hands to the handlebar (`AnimNodeIK2Target0` at `Vehicles.agf:17`, `AnimNodeIK2hands` at `:31`).
- `AnimSrcNodeSourceSync`: clip playback bound to a sync line (`Vehicles.agf:69-80`).

`MotorBikeSTM` rider states: `Idle`, `GetIn_L`, `GetIn_R`, `GetOut_L`, `GetOut_R`, `JumpOut_L`, `JumpOut_R`, `Death`, `GettingInDeath` (`Vehicles.agf:1582-1751`) [EXACT]; transitions test integer direction flags (`GetCommandI(CMD_Vehicle_GetIn) == 0` left, `== 1` right).

(corrected 2026-09-28) [EXACT][CLAIM-ANIM-GRAPH-TEXT-129] This paragraph used to end by saying the 1.29 `.agr` was binary and could not be diffed in text. It was text. In the 1.29 stable extraction (build 1.29.0.163709, root `stable-1.29\anims_workspaces\DZ\anims\workspaces\player\player_main\`), `player_main.agr:1` is `$AnimGraph 7 {`; `:99` declares `#Var VehicleType int -1 -1 10 ""` and no `Jawa_*` column exists anywhere in that graph, so the motorbike rider is new in 1.30; `:540-547` list eight sub-graphs as `.agr` files, among them `Vehicles.agr` (`:544`), which also opens with `$AnimGraph 7 {`. None of the nine files holds a NUL byte. What 1.30 changed is the syntax, not text versus binary: 1.29 writes `$Node AnimNodeGroupSelect {` with positional fields (`"Boat_01ActionG" "" "VehicleTalkingT" "VehicleActions" "Boat_01"`, `Vehicles.agr:3-4`), 1.30 writes named ones (`AnimSrcNodeGroupSelect Jawa_BitrakActionG { ... Group "VehicleActions" Column "Jawa_Bitrak" }`, `Vehicles.agf:1381-1386`). A line diff across the two formats is noise; compare parsed nodes, variables and commands instead. Bohemia's warning when 1.30 Exp shipped says the same: in 1.29 a graph mod could be compared with vanilla in a text editor, and for 1.30 graph mods must redo their graph changes from scratch, with new limits such as the number of groups ([@DayZ, 2026-09-16](https://x.com/DayZ/status/2100152871580823661)).

A measured instance of that warning (2026-09-24, dedicated server, DayZ 1.30.164014 Exp): the Workshop mod Survivor Animations (2918418331) replaces the player graph — the Workshop build tested, of 2026-07-20, predates 1.30 — and the server CRASHED at character creation with it loaded (`CreateCharacter`, native fault; twice with a dependent addon, once with ONLY the mod and a vanilla-init mission — nothing of ours in the stack). Before building on a third-party graph mod in a newer game version, load it ALONE with a vanilla mission and check a player can join; with a native fault under third-party mods, that single-mod isolation run is the cheapest way to split "theirs" from "ours". Consume its vehicle anim types via a runtime `ConfigIsExisting("CfgPatches <Mod>")` check, never `#ifdef` (see dayz-enforce-script-reference). [EXACT] (measured in game, DayZ 1.30.164014 Exp)

## Reload is NOT additive in vanilla [REFUTED-vanilla]

Some community tutorials say "reload is an additive animation: only torso/shoulders, the rest is handled by another layer". Vanilla does not confirm this:

- `CMD_Modifier_Additive` (in 1.29 `player_main.agr:48` and applied in `locomotion.agr:3935-3948`) drives **sickness/cough/sneeze** state modifiers (`SickSneezeStanceSTM`, `SickCoughStanceSTM`). Nothing about reload.
- Reloads use dedicated commands without an additive flag: `CMD_Reload_Magazine`, `CMD_Reload_BoltAction`, `CMD_Reload_Chambering`, `CMD_Reload_ChamberingFast`, `CMD_Reload_Clip`.
- There is no `AnimNodeAdditive` or `TagAdditive` for reload in the player animgraph.

The tutorial may be describing authoring convention in Blender (only animate torso/arms during reload, leave legs to locomotion) — not a runtime additive system. When you author a custom reload, look at the vanilla weapon graph closest in feel and copy how it transitions in/out of the state; don't assume the engine will mix layers for you.

## Workbench Animation Editor — the `#eventtable` line [VERIFIED-vanilla]

Tutorials say "to load the Player Animation Editor in Workbench you have to edit the player graph and remove an event table line". Mechanism confirmed:

- **Compiled workspace** (1.29) `DZ/anims/workspaces/player/player_main/player_main.aw:137` contains:
  ```
  #eventtable "{3037156104937B91}DZ/anims/workspaces/player/Player_EventTable.ae"
  ```
- **Source workspace** `SurvivorAnims/animgraph/player_main/player_main.aw` does NOT have that line.

To edit the player graph in Workbench Animation Editor: take a `.aw` that has `#eventtable`, delete that line, and the editor will open. Workbench/Workshop re-binds the `.ae` on export/compile.

(added 2026-09-16, DayZ 1.30 Exp) [CHANGELOG] In 1.30 the Workbench Animation Editor moved to the 2021 Enfusion editor with live editing of a running graph and a "Show In Explorer" context action; `Buffer Save` / `Buffer Use` nodes and the default unnamed group of animation set templates were removed. [EXACT] The 1.30 `player_main.aw:15` declares its event table directly: `EventTable "{3037156104937B91}DZ/anims/workspaces/player/Player_EventTable.ae"`. [UNVERIFIED] Whether the `#eventtable` deletion trick is still needed with the 2021 editor has not been tried on this host.

## Building a creature anim graph — minimal-first workflow

1. Create the graph + state machine with **one state** (idle) and **one anim source** (one `.anm`).
2. Set up the creature in-game with a minimal `model.cfg` (geometry, mass, basic FireGeo). Cross-ref `dayz-p3d-audit` and `dayz-model-pipeline`.
3. Confirm the creature spawns, plays idle, does not crash. **Only then** add walk → run blending by `speed`, terrain alignment, hit, death, attack/success.

Building the whole graph offline and discovering the bug on first spawn is the recurring failure mode — incremental validation is the only protection.

## Creature special bones [VERIFIED-vanilla]

See `references/player-skeleton.md` for the full bone catalog. The two creature-critical bones referenced by anim graphs:

- `EntityPosition` (`skeletons.anim.xml:5`, `movement="true"`) — the bone the engine reads for predicted entity displacement. Animal graphs reference it explicitly, e.g. wolf uses `"PredictionTurn" "EntityPosition"`.
- `LookAt` (`skeletons.anim.xml:17`) — head/look tracking. The name is literally `LookAt`, not `Pin Look At` or `PinLookAt`.

## Animation tags and HumanAnimInterface.IsTag (added 2026-09-16, DayZ 1.30) [EXACT]

DayZ 1.30 lets script query the active animation-graph tags on the fixed tick via `HumanAnimInterface.IsTag` (`3_Game/human.c:318-319`):
```c
// E:\DayZ-Exp-Extract\1.30.164014\exp\scripts\scripts\3_Game\human.c:318-319
proto native TAnimGraphTag 			BindTag(string pTagName);
proto native bool                   IsTag(TAnimGraphTag iTag);
```

In the graph, states declare tags with a `Tags { "TagName" }` block. In `Vehicles.agf`: `TagVehicleGetIn` in `GetIn_L` / `GetIn_R` (`Vehicles.agf:1594, 1614`) and `TagVehicleGetOut` in the get-out / jump-out states (`:1604, 1624, 1634, 1651`). Transitions consume them, e.g. the driver death animation is blocked while boarding is in progress: `Condition "IsCommand(CMD_Death) && !IsTag(\"TagVehicleGetIn\")"` (`Vehicles.agf:1719`). [DESIGN] Script can cache the handle with `BindTag("TagVehicleGetIn")` and poll `IsTag(handle)` on the fixed tick to sync gameplay with an animation phase; no vanilla script caller was found in this extraction, so treat the usage pattern as a proposal.

## What this reference does NOT cover

- The exact `.ast` template grammar — vanilla `.ast` files exist but the dialect is not fully documented; treat them as schemas to be copy-edited from the closest vanilla example.
- Player animation **FPS** — not declared in any text file under `SurvivorAnims/animgraph/` or `DZ/anims/workspaces/`. Probably baked into the `.anm` binary or set by the exporter. Convention reported by tutorials is 30 fps; assume that and round-trip-test before committing a full set.
- Binary `.anm` / `.xob` internals — out of scope; route via DayZATool / Workbench.

## [2026-06-28] Weapon-anim corrections (verified vs dayzplayer.c / human.c)

### The one-anim-mod wall does NOT apply to weapon anims via the ASI route [VERIFIED-vanilla]

The "only one mod modifying player/creature animations at a time" wall (in this skill's anchor 3, `tooling-and-walls.md` wall #1, and `skeletal-anm-enfusion.md`) applies ONLY to mods that REPLACE the player animation graph (`player_main.aw`/`.agr`, e.g. Expansion-Animations). A custom-weapon animation authored via the ASI route does **NOT** touch the graph and is therefore **conflict-free across mods** — multiple weapon-anim mods coexist.

Why: a player weapon animation reaches the engine through three decoupled layers, none of which edits `.agr`/`.aw`:
1. Author `.txa` → Workbench `.anm`.
2. A per-weapon `.asi` (`$animsetinstance`) maps `WeaponOperations.<RigKey>.<State>` → your `.anm`, inheriting the parent chain (`your.asi` → `player_main_rifle.asi` → `player_main.asi`).
3. Enforce Script `AddItemInHandsProfileIK(itemClass, asi, behavior, ikPose.anm, weaponStates.anm)` binds the weapon classname to the `.asi` + a one-time IK pose + a weapon-states `.anm`; `AddItemBoneRemap(itemClass, pairs[])` maps the weapon's part selections to the player's `Weapon_*` bones.

Because binding is per-item via these script calls (not a graph replacement), each weapon mod registers its own items independently. (`dayzplayer.c:243` `AddItemInHandsProfileIK` 5-arg; `dayzplayercfgbase.c:382,412`; refuted the "needs a full player-anim mod" pessimism. Vehicles are the unsupported exception.) When the user's plan is a custom WEAPON animation, do NOT warn about the one-anim-mod wall — it is a false blocker here.

### Weapon-states `.anm` is 2–4 keys/channel, not "exactly 3 frames" [VERIFIED-vanilla]

The 3-frame closed/open/jammed is the AUTHORING intent (one frame per init state); Workbench TRIMS near-identical consecutive keys, so the stored per-channel keycount across 47 vanilla `w_*_states.anm` is 2, 3 or 4. `w_akm_states.anm` = 2 distinct frames @30fps (`Weapon_Bolt` slides f0→f1, `Weapon_Bullet` ejects). All player weapon reload/fire/jam/state/ikpose anims are authored at framerate 30.0; `frame_count = last-key-index + 1`. See `references/weapon-anim-blender-complete.md` for the full AKM frame budget.

### ikpose_* keys live in the WeaponIK graph node, not player_main.ast [VERIFIED-vanilla]

The `ikpose_chainoffset`/`ikpose_weaponoffset`/`ikpose_secchainoffset`/`ikpose_chainmiddledir`/`ikpose_secchainmiddledir` keys (plus two omitted by community sources: `ikpose_chainmiddlediro`, `ikpose_secchainmiddlediro`) are parameters of the `AnimNodeWeaponIK` node in the `.agr`/compiled `.aw` graph — `DZ/anims/workspaces/player/player_main/combat.agr:24-30`, 14× across 6 `.agr` files. They are NOT in `player_main.ast`/`.aw` top-level (a grep there returns 0) and NOT in config.cpp/model.cfg. They are explicit IK-role→bone mappings, identical in every vanilla occurrence. Full block in `references/weapon-anim-blender-complete.md`.

## DayZ 1.30: Animation Set Templates (.ast) & Elimination of Unnamed Groups [EXACT]

(until 1.29: `.ast` files allowed anonymous groups `$groupType { #ngroupnames 0 ... }`; since 1.30: unnamed groups are rejected by the compiler).

In DayZ 1.30, `.ast` files are formatted as `AnimSetTemplateSource` and **must** declare an explicit `Name` for every group (`AnimSetTemplateSource_AnimationGroup`):

```enfusion
// [EXACT] exp\anims_workspaces\DZ\anims\workspaces\player\player_main\player_main.ast:1216-1224
  AnimSetTemplateSource_AnimationGroup "{694EE03ABF952F04}" {
   Name "WeaponOperations"
   Animations {
    "ChamberingBulletL"
    "ChamberingBulletR"
    "ChamberingCancel"
    "ChamberingFast_Closed"
    "ChamberingFast_Open"
    "ChamberingIn"
```

In vanilla templates, previously unnamed groups were migrated to `Name "Default"` (`infected.ast:76`, `wolf.ast:4`), to `Name "Facial"` in `player_main.ast` (`player_main.ast:441`), or to `Name ".unnamed"` in sample and test templates (`zoW.ast:4`).

## Porting a 1.29 `$AnimGraph 7` graph to 1.30 — field-by-field mapping (added 2026-10-15, DayZ 1.30.164.078 stable)

Whether 1.30 still loads a custom creature graph in the 1.29 format is untested: the contributor's 1.29-format files were never loaded on 1.30 (their server failed to compile scripts before reaching them). Vanilla 1.30 ships its graphs in the new format; the only old-format `.agr` it keeps are samples (`samples/cow_example/Locomotion.agr`, `samples/zombie_commonsamples/zow_graph_*.agr`), each next to its new `.agf`. To move a custom graph to 1.30, port it as below, or load the old one first and read the RPT.

[VERIFIED-vanilla] claim: CLAIM-ANIM-AGR-PORT-129-130. The mapping below was read off old/new pairs of the same vanilla graph and re-read on review (2026-10-27 and 2026-10-28) in the 1.29 stable and 1.30.164014 extractions. Vanilla 1.29 ships seven graphs in `$AnimGraph 7`, and 1.30 rewrote all seven in the new format: infected, `player_main`, `player_menu`, and the Wolf, AmbientLife, Herbivores and bear animal graphs (`player_inventory` is `$AnimGraph 6`). The bear graph is `animals_bliss/DZ/animals_bliss/animations/!graph_files/bear/Bear_Graph.agr`, named by `ursus_arctos/config.cpp:724`; the 1.29 extraction also has a `bear - Copy (2)` folder that no config names, left out of the counts below. The review re-read the infected pair, and counted the node tags in all seven: 1.29 `DZ/anims/workspaces/infected/infected_main/{infected,Locomotion,Combat,Interaction}.agr` against 1.30 `infected.agr` + `Locomotion.agf`, `Combat.agf`, `Interaction.agf`, with `infected.ast` and `infected_main.asi`. The samples are older layouts on 1.29: `samples/cow_example/*.agr` is `$AnimGraph 3` and `samples/zombie_commonsamples/zow_graph_*.agr` is `$AnimGraph 2`. The contributor applied the mapping end to end in a generator of their own project (`make_graph.py`, commit `ec472c8`; not shipped with this pack). [TBD-verify in game] that port has not been loaded in game yet.

**File set.** The master stays `.agr` (now `AnimSrcGraph`); every sub-graph becomes `.agf` (`AnimSrcGraphFile`); `.ast` → `AnimSetTemplateSource`; `.asi` → `AnimSetInstanceSource`. Delete the old sub-graph `.agr`. `config.cpp` `graphname`/`defaultinstance`/`startnode` need no change (vanilla 1.30 configs still use backslash paths here). `DefaultRunNode` is optional: of the ten vanilla 1.30 masters only `infected.agr` and `player_main.agr` set one (the config `startnode` picks the entry). `AnimSyncTable` is optional too: `player_inventory.agr`, `player_menu.agr` and `AmbientLife_Graph.agr` have none, while `Wolf_Graph.agr:3` does.

**Master `.agr`:**

```enfusion
AnimSrcGraph {
 AnimSetTemplate "{GUID}Mod/anims/X_Template.ast"
 ControlTemplate AnimSrcGCT "{GUID}" {
  Variables {
   AnimSrcGCTVarFloat MovementSpeed {      // was  #Var MovementSpeed float 0.0 0.0 3.0 ""
    DefaultValue 0
    MinValue 0
    MaxValue 3
   }
   AnimSrcGCTVarInt IdleState {            // was  #Var IdleState int 0 0 2 ""
    DefaultValue 0
    MinValue 0
    MaxValue 2
   }
   AnimSrcGCTVarBool Look {                // was  #Var Look bool 0 ""   (DefaultValue only)
    DefaultValue 0
   }
  }
  Commands {
   AnimSrcGCTCmd CMD_ATTACK {              // was   CMD_ATTACK -1
    Synchronized 1
   }
  }
 }
 Debug AnimSrcGD "{same GUID as ControlTemplate}" {
 }
 GraphFilesResourceNames {
  "{GUID}Mod/anims/X_Graph.agf"
 }
}
```

Every command in every vanilla 1.30 master is `Synchronized 1` (120 of 120); none is `0`. Numbers are written bare (`0`, `-180`), not `0.0`.

**Sub-graph `.agf`:** `AnimSrcGraphFile { Sheets { AnimSrcGraphSheet <Sheet> { Nodes { ...nodes... } } } }`. Node names follow the class (`AnimSrcNodeSource Idle_SRC {`); quote a name only if it has spaces or punctuation (`AnimSrcNodeGroupSelect "Swings-Short"`).

| 1.29 positional fields | 1.30 named fields |
|---|---|
| `AnimNodeSource "N" "Tag" "Key" "loop"` | `AnimSrcNodeSource N { Tags { "Tag" } EditorPos x y Source "Key" Looptype Loop }` — `noloop` → `Looptype "No Loop"`; omit `Tags` when the tag string is empty; drop an empty `$Predictions`; a non-empty one (126 of the 840 Source nodes in the seven graphs) becomes a `Predictions { AnimSrcNodePrediction ... }` block, which this table does not map |
| `AnimNodeBlend "N" "" "Weight" "C0" "C1" F` | `AnimSrcNodeBlend N { EditorPos BlendWeight "Weight" Child0 "C0" Child1 "C1" OptimizeMin F&1 OptimizeMax F>>1&1 }` |
| `AnimNodeBlendT "N" "" "C0" "C1" "On" "Off" "Cond" T "Fn" F` | `AnimSrcNodeBlendT N { EditorPos BlendTime "T" BlendFn Fn TriggerOn "On" TriggerOff "Off" Condition "Cond" Child0 "C0" Child1 "C1" OptimizeMin F&1 OptimizeMax F>>1&1 SelectMainPath F>>2&1 }` — both triggers are kept; `Fn` is copied as is: `S` on 154 of the 155 BlendT nodes of the seven graphs and `S2` on the other (`player_main` `Locomotion.agr:8938` → `Locomotion.agf:13346`) |
| `AnimNodeGroupSelect "N" "Tag" "Child" "Group" "Column"` | `AnimSrcNodeGroupSelect N { Tags { "Tag" } EditorPos Child "Child" Group "Group" Column "Column" }` — omit `Tags` when the tag string is empty |
| `AnimNodeStateMachine "N" "Tag"` + `$States` + `$Transitions` | `AnimSrcNodeStateMachine N { Tags { "Tag" } EditorPos states { ... } transitions { ... } }` — omit `transitions` when there are none |
| `$State { "S" "Tag" "Child" "Cond" "notime" X }` | `AnimSrcNodeState S { Tags { "Tag" } EditorPos Child "Child" StartCondition "Cond" TimeStorage Inherit IsExit X }` — omit `Tags` when the tag string is empty; `realtime` → `TimeStorage "Real Time"`, `normtime` → `TimeStorage "Normalized Time"` (infected `Locomotion.agr:79` → `Locomotion.agf:92`) |
| `$Transition { "A" "B" "Cond" "D" "T" P "Fn" }` | `AnimSrcNodeTransition "{GUID}" { FromState "A" ToState "B" Duration "D" StartTime "T" Condition "Cond" BlendFn Fn PostEval 1 MotionVecBlend 0x33 0 }` — `"T"` is the start time: copy it as is, number or expression, escaped quotes included, and write `StartTime ""` only when it is empty (infected `Locomotion.agr:1148` `"0.2"` → `Locomotion.agf:1380`, `Interaction.agr:59` `"0.7"` → `Interaction.agf:62`, `Locomotion.agr:170` `"GetLowerTime()"` → `Locomotion.agf:223`, `Combat.agr:107` `"GetEventTime(\"Attack.Attack Left Light\", \"BlendIn\")"` → `Combat.agf:113`); `P` is a set of flags: 1 → `PostEval 1` (no `PostEval` line without it), 6 → `MotionVecBlend 0x30 0` and 24 → `MotionVecBlend 0x3 0` instead of `0x33 0` (`player_main` `Locomotion.agr:923` `6` → `Locomotion.agf:1211`, `Locomotion.agr:7391` `25` → `Locomotion.agf:11283-11284`; the seven graphs use only 0, 1, 6, 7 and 25); `Fn` keeps `S` and `S2` and renames `Lin` → `Linear` (`player_main` `Locomotion.agr:8729` → `Locomotion.agf:13094`) and `SEnd` → `"Ease Out"` (`Wolf_MainGraph.agr:1925` → `Wolf_MainGraph.agf:2472`); empty `"A"` (any state) → no `FromState` line |
| `AnimNodeRot "N" "Tag" "Child" "Expr"` + `$rotitems { $ri { "Bone" "ymr" k } }` | `AnimSrcNodeProcTransform N { Tags { "Tag" } EditorPos Child "Child" Expression "Expr" Bones { AnimSrcNodeProcTrBoneItem "{GUID}" { Bone "Bone" Axis Y Space Model Op Rotate Amount k } } }` — omit `Tags` when the tag string is empty |

Empty strings are written out (`StartCondition ""`, `Condition ""`, `TriggerOn ""`, and `StartTime ""` for an empty start time), as vanilla does. In the seven vanilla `$AnimGraph 7` graphs the start time is set on 495 of 1,251 Transition lines, and each of those values occurs as a `StartTime` in the 1.30 rewrite; the 1,105 Transition lines that pair one to one with a 1.30 transition (same from, to, duration and start time) all follow the `P` and `Fn` rules of the row. Only an empty `Tags`, `FromState`, `PostEval 0` and empty `transitions`/`Predictions` blocks are dropped. The second string of a 1.29 node or `$State` line is its tag field, which 1.30 writes as `Tags { ... }` (infected `Interaction.agr:39` `"TagVaultStart"` → `Interaction.agf:32-35`; the `player_main` GroupSelect at `Locomotion.agr:3582` → `Locomotion.agf:5065-5068`; the bear Rot `behaviorAction10Chest_Rot`, `Bear_MainGraph.agr:2907` `"TagPhysicsOn"` → `Bear_MainGraph.agf:4241-4244`). The field can hold several tags separated by spaces; 1.30 writes one quoted string per tag, so split the field on spaces (`player_main` `Locomotion.agr:1193` and `:2483`, `"TagWater TagErected"` → `Locomotion.agf:1610-1613` and `:3712-3715`, `Tags { "TagWater" "TagErected" }`; the only two such fields in the seven graphs). In the seven vanilla `$AnimGraph 7` graphs the field is set on 260 of 1,452 State lines, 3 of 641 GroupSelect lines and 1 of 70 Rot lines, and empty on every Blend (100) and BlendT (155) line, so no vanilla pair shows a tag on those two. The table maps only the node types above; the same graphs also use others it does not cover, such as `AnimNodeSourceSync`, `AnimNodeSwitch`, `AnimNodeBlendN` and `AnimNodeQueue`. `EditorPos x y` comes from the 1.29 `$EditorData { #EditorPos x y }` block with x kept and y negated (1.29 `#EditorPos 1.9 11.6000004` → 1.30 `EditorPos 1.9 -11.6` for `DeathT`; the same for all 236 nodes and states whose name occurs once in the three infected sub-graphs, which hold 257 of them under 246 names).

Where each row is confirmed:
- [VERIFIED-vanilla] State, Transition, Source and GroupSelect come from the sample pairs.
- [VERIFIED-vanilla] The Blend and BlendT flag bits hold for every node that pairs by name with its 1.30 rewrite in the seven graphs: all 155 BlendT nodes, each also keeping its blend function, and 99 of the 100 Blend nodes (the hundredth, `player_main` `VehicleAccelerationB`, is an `AnimNodeBlend` on 1.29, `Vehicles.agr:1604-1605`, and an `AnimSrcNodeBlendT` on 1.30, `Vehicles.agf:2769-2781`). The vanilla infected death BlendT (`AnimSrcNodeBlendT DeathT`, `infected_main/Locomotion.agf:1594-1606`, `TriggerOn "IsCommand(CMD_DEATH)"`) has Min 1, Max 1, SelectMainPath 1, matching the trailing `7` of the same node on 1.29 (`Locomotion.agr:1369`, `... "" 0.1 "S" 7`). Old Blend `3` is Min 1, Max 1.
- [VERIFIED-vanilla] The rot code letters are axis (`x`/`y`/`z`), space (`m` Model, `l` Local) and op (`r` Rotate, `t` Translate).
- [VERIFIED-vanilla] `Amount` takes the old coefficient unchanged, and the child and the expression are unchanged. This and the letters hold for all 70 Rot nodes of the seven graphs against the 1.30 `AnimSrcNodeProcTransform` of the same name, item by item (430 bone items, with the codes `xlr`, `xlt`, `xmr`, `ylr`, `ylt`, `ymr`, `zlr`, `zlt` and `zmr`). Vanilla converted the wolf terrain tilt this way: `Expression "SlopeAngleX * 0.01745..."`, `Amount 1`.
- [TBD-verify in game] If a procedural twist over- or under-rotates, `Amount` is the knob.

**Template `.ast` and instance `.asi` — every key is three-part.** A 1.29 group type with group names becomes one `AnimSetTemplateSource_AnimationGroup { Name "G" Animations { ... } Columns { ...old groupnames... } }`; keep groups, animations and columns sorted (vanilla is). The 1.29 unnamed group (`#ngroupnames 0`, keys like `"Melee0"`) has no 1.30 equivalent: use the shipped pattern `Name "Default"` with `Columns { "Normal" }` (`wolf.ast:4`, `infected.ast:76`), instance keys `"Default.Normal.Melee0"`, and graph sources `Source "Default.Normal.Melee0"`. `.unnamed` appears only in sample and test templates (`samples/zombie_commonsamples/zoW.ast:4`, `samples/cow_example/cow_sample.ast:4`, `anims_cfg/DZ/anims/cfg/testWorkspaces/zoW.ast:4`); every template of the seven graphs, and `player_inventory.ast`, has such a group on 1.29 and calls it `Default` on 1.30, except `player_main.ast`, which calls it `Facial` (`player_main.ast:441`, graph sources such as `Source "Facial.FacialHitHeavy"` at `player_main/Combat.agf:393`). Two source forms both work in vanilla: `"Group.Anim"` with the column chosen by an enclosing `AnimSrcNodeGroupSelect` (infected `Source "Attack.Attack Left Heavy"`, `infected_main/Combat.agf:7`), or explicit `"Group.Column.Anim"` (wolf `Source "Default.Normal.attack_high"`, `Wolf_MainGraph.agf:49`). Instance lines: `AnimSetInstanceSource_Line "G.C.Anim" { Resource "{GUID}path.anm" }` inside `Lines { }`, after `Template "{GUID}path.ast"` and `ParentTemplates { }`.

**GUIDs.** Each `{16 hex}` prefix is a resource id. Vanilla clip GUIDs are unchanged from 1.29: all 187 clips of the 1.29 `infected_main.asi` keep their GUID in 1.30 (43 of them hit or death clips). For your own files and for the node-local ids (`AnimSrcNodeTransition`, `AnimSrcNodeProcTrBoneItem`, `AnimSrcGCT`), derive them from a stable seed, such as the first 16 hex characters of sha1(path or node name), so regenerating gives byte-identical files. Give each resource one GUID everywhere it appears.

**Packing.** As the contributor reports it (not re-checked here), RaG PBO Builder packs `.agf` as plain text next to the `.agr`/`.ast`/`.asi`. Check this in the built PBO, not the source tree.

## DayZ 1.30: Elimination of Buffer Save / Buffer Use Nodes [EXACT]

In DayZ 1.30, `Buffer Save` and `Buffer Use` nodes were completely eliminated from the animation graph compiler and engine (`changelog:41`). An audit of all 1.30.164014 `.agf` sub-graphs (`Vehicles.agf`, `Locomotion.agf`, `wolf_maingraph.agf`) confirms zero instances of Buffer nodes. Custom graphs relying on buffer nodes must migrate to variables (`AnimSrcGCTVar*`) or direct state machine transitions.

## DayZ 1.30: Script Animation APIs in Enforce Script [EXACT]

DayZ 1.30 introduces several native proto methods for script-side animation control:

1. **Dynamic Animation Instance Control**:
   `proto native void SetAnimationInstanceByName(string animationInstanceName, float blendingTime);` (`exp\scripts\scripts\3_Game\human.c:1384`)
2. **Decoupled Item in Hands Notifications**:
   `proto native void OnItemInHandsChanged(bool pInstant = false, bool pChangeAnimationInstance = true);` (`exp\scripts\scripts\3_Game\humanitems.c:112`)
   `proto native void EnableAutoAnimInstUpdateOnHandsChange(bool pNewValue);` (`humanitems.c:115`)
3. **Locomotion Speed Limits & Camera Horizontal Locks**:
   `proto native void SetErectSpeedLimit(bool bShouldDisable, int pMaxErectSpeed = DayZPlayerConstants.MOVEMENTIDX_SPRINT);` (`human.c:230`)
   `proto native void SetCrouchSpeedLimit(bool bShouldDisable, int pMaxErectSpeed = DayZPlayerConstants.MOVEMENTIDX_SPRINT);` (`human.c:231`)
   `proto native void SetProneSpeedLimit(bool bShouldDisable, int pMaxErectSpeed = DayZPlayerConstants.MOVEMENTIDX_SPRINT);` (`human.c:232`)
   `proto native void DisableProneCameraHorizontalRotation(bool pDisable);` (`human.c:242`)
4. **Vehicle Transition State Query**:
   `bool IsTransitioning()` returns `IsGettingIn() || IsGettingOut() || IsSwitchSeat();` (`exp\scripts\scripts\3_Game\human.c:735-738`)
5. **Simple Death vs Ragdoll Physics**:
   `proto native void PhysicsSetSimpleDeath(bool pEnable);` (`human.c:1449`)
   `proto native void PhysicsSetRagdoll(bool pEnable);` (`human.c:1451`)
   `proto native bool PhysicsIsRagdoll();` (`human.c:1452`)
   These are `Human`-only (`class Human : Man`, `human.c:1359`; the same lines in 1.30.164078 and 1.30.164200). In the contributor's in-game test (2026-10-16, 1.30.164078) an infected graph did not get a ragdoll death: `ragdoll =` in its `enfanimsys` plus player death clips that carry the `Ragdoll` event still played the full clip and froze. Other setups, such as a custom `.ragdoll` for the infected skeleton, are untested. Detail and the corpse-swap route: `dayz-physics-engine` `references/dayz-1-30-ragdoll-and-fall.md` §1.
6. **Client Render Optimization**:
   `proto native bool IsFirstRenderFrame();` (`exp\scripts\scripts\3_Game\dayzplayer.c:1189`)

## DayZ 1.30: Refactor of Surrender (Hands Up) System [EXACT]

DayZ 1.30 no longer puts `SurrenderDummyItem` in the hands: the class remains, marked obsolete (`surrenderdummyitem.c:1-2`), and only the obsolete `CheckEmoteLockedState` checks for it there (`EmoteManager.c:1214-1217`). Surrender state transitions are handled natively:
- `m_Player.SetSurrenderState(bool)` (`exp\scripts\scripts\4_World\Entities\ManBase\PlayerBase.c:2121-2130`)
- `m_Player.IsSurrendered()` (`exp\scripts\scripts\3_Game\Entities\Man.c:67`)
- `SetAnimationInstanceByName("dz/anims/workspaces/player/player_main/player_main_surrender.asi", 1)` (`PlayerBase.c:2093`)
- Hand state reset via `"Empty"` profile in `DayZPlayerCfgBase.c:1548`.

## DayZ 1.30: Workbench Animation Editor (Enfusion 2021) [EXACT]

The Animation Editor in Workbench 1.30 was upgraded to Enfusion 2021:
- Live Editing against active game clients (`changelog:48, 62`).
- Native `.ae` EventTable support (`player_main.aw:15`).
- Native Ragdoll Editor for `.ragdoll` files (`DZ/characters/bodies/human.ragdoll`).
