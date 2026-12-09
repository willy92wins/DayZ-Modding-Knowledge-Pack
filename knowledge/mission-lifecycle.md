# Mission lifecycle — bootstrap order and the exact `super` chain (build 119356)

Most mission bugs that look like engine caprice are order bugs: code that runs before
the object it touches exists, a `super` call placed where vanilla does not place it, or
a second `OnInit` pass a modder did not know could happen. This note is the script-side
map for build `119356`: which mission entry points exist, what each one calls first and
last, and which guards decide whether the body runs at all. It covers only what the
scripts show; the native calls that create the mission and invoke these entry points are
not in the script tree (see Limits).

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.
From "Audio at mission end" to "Terrain intro cutscene" the evidence is that mod's scripts
(`source_verified`), plus the vanilla hooks they override where the mod lands on one; the rest of
the file stays build-`119356` vanilla.

The class spine, root first, is `Mission` → `MissionBaseWorld` → `MissionBase` →
`MissionServer` / `MissionGameplay` (`scripts/3_game/gameplay.c:685`;
`scripts/4_world/classes/missionbaseworld.c:1`;
`scripts/5_mission/mission/missionbase.c:1`;
`scripts/5_mission/mission/missionserver.c:5`;
`scripts/5_mission/mission/missiongameplay.c:1`).

## The order

Script-visible order, per side. The constructor is the first script code of the mission
object; `OnInit`, `OnMissionStart` and `OnUpdate` follow as separate engine-invoked
entry points.

| Step | Server | Client |
|---|---|---|
| Construct | `MissionServer()` after `MissionBase()` | `MissionGameplay()` after `MissionBase()` |
| Initialise | `MissionServer.OnInit()` | `MissionGameplay.OnInit()` |
| Start | `MissionServer.OnMissionStart()` | `MissionGameplay.OnMissionStart()` |
| Tick | `MissionServer.OnUpdate(timeslice)` | `MissionGameplay.OnUpdate(timeslice)` |

Two asymmetries in that table do real damage when assumed away: the server `OnUpdate`
calls `super` **last**, the base `OnUpdate` calls it **first**; and
`MissionGameplay.OnMissionStart` does not call `super` at all, while
`MissionServer.OnMissionStart` does. Both are spelled out below.

## MissionBase and MissionServer

The `MissionBase` constructor (`scripts/5_mission/mission/missionbase.c:17`) calls
`InitialiseWorldData()` at `:30`, and `InitialiseWorldData` (`:107`) assigns
`m_WorldData = new ChernarusPlusData()` for `chernarusplus` at `:116` and again as the
default branch at `:148`; the constructor therefore runs before any `OnInit`, and a
custom mission must not assume world data is absent at `OnInit`.
[EXACT][CLAIM-MISSION-BASE-CONSTRUCTOR]

`MissionServer.OnInit` (`scripts/5_mission/mission/missionserver.c:85`) calls
`super.OnInit()` at `:87` and then the server data loads:
`CfgGameplayHandler.LoadData()` (`:88`), `PlayerSpawnHandler.LoadData()` (`:89`),
`CfgPlayerRestrictedAreaHandler.LoadData()` (`:90`),
`UndergroundAreaLoader.SpawnAllTriggerCarriers()` (`:91`) and
`CfgBunkerBroadcastHandler.LoadData()` (`:95`); the chain bottoms out in
`Mission.OnInit`, which is empty (`scripts/3_game/gameplay.c:700`), and the rain handler
is not created here but in the `MissionServer` constructor
(`scripts/5_mission/mission/missionserver.c:66`), which assigns `m_RainProcHandler = new
RainProcurementHandler(this)` at `:76`. [EXACT][CLAIM-MISSION-SERVER-ONINIT]

`MissionServer.OnUpdate` (`scripts/5_mission/mission/missionserver.c:108`) runs its own
systems first — dummy scheduler, tick scheduler, logout players, base-environment
temperature — calls `m_RainProcHandler.Update(timeslice)` at `:124`, and only then calls
`super.OnUpdate(timeslice)` at `:129`; below it, `MissionBase.OnUpdate`
(`scripts/5_mission/mission/missionbase.c:85`) calls `super.OnUpdate(timeslice)` first,
at `:87`, and `Mission.OnUpdate` (`scripts/3_game/gameplay.c:703-708`) only advances the
cursor timestamp under `FEATURE_CURSOR`; the rain handler is a `MissionServer` member
(`scripts/5_mission/mission/missionserver.c:11`), returned by its
`GetRainProcurementHandler` override at `:864-866`, while
`MissionBaseWorld.GetRainProcurementHandler`
(`scripts/4_world/classes/missionbaseworld.c:3-6`) returns `null`, so a custom
`MissionBase` that is not a `MissionServer` has no rain handler.
[EXACT][CLAIM-MISSION-SERVER-UPDATE]

## MissionGameplay

`MissionGameplay.OnInit` (`scripts/5_mission/mission/missiongameplay.c:102`) calls
`super.OnInit()` at `:104`, then returns at once if `m_Initialized` is set (`:106-109`)
— the flag its constructor clears at `:67` — then, under `DIAG_DEVELOPER` on a
non-multiplayer session only, loads gameplay, underground and bunker-broadcast data
(`:115-117`), calls `PPEffects.Init()` at `:122` (marked deprecated in the source),
`MapMarkerTypes.Init()` at `:123`, takes the UI manager at `:125`, sets `m_Initialized =
true` at `:127`, and creates the HUD from `gui/layouts/day_z_hud.layout` at `:132`.
[EXACT][CLAIM-MISSION-GAMEPLAY-ONINIT]

That guard is the whole override recipe for the client:

- A second `OnInit` on the same mission object returns after the `super` call and
  re-creates nothing. That is the designed re-entry path.
- A modded override that sets `m_Initialized = true` **before** calling `super.OnInit()`
  makes the vanilla body skip itself: no HUD layout, no chat or action-menu wiring from
  this method. That is a deliberate replacement of the base UI, not a shortcut — do it
  only if the mod creates everything `:130-167` creates.
- Leaving the flag alone and calling `super.OnInit()` first is the normal case: the base
  UI exists before any mod line runs.

`MissionGameplay.OnMissionStart` (`scripts/5_mission/mission/missiongameplay.c:193`)
does **not** call `super.OnMissionStart()`: its body starts with
`g_Game.SetConnecting(false)` at `:195`, hides the UI cursor at `:199`, sets the mission
state to game at `:202`, and its `EffectAreaLoader` zone/bunker block at `:209-211` sits
inside the `DIAG_DEVELOPER` / `!IsMultiplayer` guard at `:204-214`; by contrast,
`MissionServer.OnMissionStart` (`scripts/5_mission/mission/missionserver.c:99`) calls
`super.OnMissionStart()` at `:101` and then `EffectAreaLoader.CreateZones()` at `:104`
unconditionally, and `Mission.OnMissionStart` (`scripts/3_game/gameplay.c:701`) is
empty. [EXACT][CLAIM-MISSION-GAMEPLAY-ONMISSIONSTART]

Two traps follow. Adding `super.OnMissionStart()` to a modded `MissionGameplay` override
does not call an empty base: it runs the vanilla `MissionGameplay.OnMissionStart` body
above (`SetConnecting`, cursor, mission state, and the developer-only zone block), so
omitting it skips the client bootstrap and cuts the chain of other mods. The vanilla
`MissionGameplay.OnMissionStart` itself does not call `super`, so the empty
`Mission.OnMissionStart` is not reached on the client; the server override, by contrast,
calls `super` and then `CreateZones()`. And the client zone creation a modder sees in a
developer single-player session is not the multiplayer path: on a real client those zones
arrive from the server, whose `CreateZones()` is not guarded.

## Audio at mission end: `AbortMission`

`MissionGameplay.AbortMission()` is the hook the mod uses across the screen change into the main
menu: it overrides an empty base method (`scripts/3_game/gameplay.c:775`), forces the dynamic music
category to `EDynamicMusicPlayerCategory.NONE`, `Stop()`s and `Start()`s its own loading wave so it
plays again from zero, and only then calls `super.AbortMission()`. `MissionMainMenu.OnMissionStart`
calls `super` first and starts the fade of that same static wave
(Moon: moonmisc/scripts/5_Mission/MoonLogoutMusic.c:3-24). The
reverse direction is guarded by state, not by a second hook: the wave is stopped when the
login queue closes, and the ambient menu category is re-armed only if
`DayZGame.Cast(g_Game).GetGameState() == DayZGameState.MAIN_MENU`
(Moon: moonmisc/scripts/3_Game/MoonLoadingScreen.c:195-234).

## RPC routing

`DayZGame.OnRPC` (`scripts/3_game/dayzgame.c:3142`) calls `super.OnRPC(sender, target,
rpc_type, ctx)` at `:3144`, fires its RPC event invoker at `:3145`, and, when a target
object exists, calls `target.OnRPC(sender, rpc_type, ctx)` at `:3152`; with no target it
switches on the RPC type, and the gameplay-config case calls
`CfgGameplayHandler.OnRPC(null, ctx)` at `:3162`, a separate static handler declared at
`scripts/3_game/cfggameplayhandler.c:102`. [EXACT][CLAIM-MISSION-RPC-ROUTING]

So there are three distinct places an RPC can land, and they are not interchangeable:
the game object itself, the target object's own `OnRPC`, and — only for the named
config-sync types and only with no target — a static config handler. A custom `OnRPC`
override that does not call `super.OnRPC` for IDs it does not recognise cuts the chain
below it; handle the IDs the mod owns, then pass the rest through.

## Persistence hooks

`skills/dayz-persistence/` already owns the stream contract (field order, version,
failed-read behaviour); this section only fixes what exists in this build. Counting
every occurrence in the `.c` files under `scripts/` gives 135 `OnStoreSave` and 148
`OnStoreLoad`; `RegisterPersistent` does not occur, and the only `RegisterPersistent*`
symbol is `RegisterPersistentObject` in `scripts/4_world/entities/building/underground/powergeneratorstatic.c:18,26`;
the per-entity pair is `EntityAI.OnStoreSave` at `scripts/3_game/entities/entityai.c:2910` and `EntityAI.OnStoreLoad` at `:2978`.
[EXACT][CLAIM-MISSION-PERSISTENCE-HOOKS]

A mod that goes looking for a registration call is looking for something the build does
not have: persistence is the override pair above, called by the engine per entity, and
nothing registers an entity for it in script.

The same saved state carries deferred work. A reset that must not interrupt anybody is
marked due when its trigger fires (a dust storm ends), the flag is stored with the state, and
a coarse 5 s server tick performs it on the first pass where no storm is running, no teleport
gate is mid-cycle and no living player — `IsAlive()`, so unconscious players count — is inside
the arrival area; while waiting it logs only when that count changes, not every tick. Doors
relock after the event instead of at its start, a restart does not forget a pending reset, and
a restart is not a reset: unlocked doors and the cycle are saved too
(Moon: moonsdc/scripts/5_Mission/MoonRoomsReset.c:1-19,61-82).

## Terrain-owned economy scene (`ceFiles`)

A terrain can carry its own Central Economy and mission, and then the map boots with no
external mission folder. `ceFiles = "Moon\ce"` in the world class points at a PBO whose root
carries a `CfgPatches` (here `smpl_worlds_utes_ce`, `requiredAddons[] = {}`) and an `init.c`
with `Hive ce = CreateHive(); if (ce) ce.InitOffline();` plus a
`Mission CreateCustomMission(string path)` that returns `new CustomMission()`
(Moon: world/config.cpp:47, ce/config.cpp:10-16, ce/init.c:5-8,272-275). The CE addon is a PBO of
its own (`moon\ce`), separate from the world PBO; only the pointer to it lives in the world class.

The same `init.c` resets the date AFTER the economy init: it reads
`GetGame().GetWorld().GetDate(year, month, day, hour, minute)` and, unless the date is already
inside [20 Sep, 20 Oct], calls `SetDate(year, 9, 20, hour, minute)`. Hour and minute survive,
day and month do not — which is why the world's `startDate = "11/10/2011"` is a nominal value
only (Moon: ce/init.c:17-39, world/config.cpp:179).

## What a custom mission can override

Three things worth taking out of a hand-written `CustomMission: MissionServer`. First, dump the
craft tree to text from the mission constructor: cast the plugin
`PluginRecipesManager recipeManager; if (PluginRecipesManager.CastTo(recipeManager,
GetPlugin(PluginRecipesManager)))` and call `GenerateHumanReadableRecipeList()`, which writes
`RecipeDump.txt` into the server profile without starting a client (Moon: ce/init.c:64-71).

Second, a starting kit that lives INSIDE the clothes and is bound to the quickbar: take the
`Body` attachment, wear it with `SetHealth01("", "", Math.RandomFloat(0.45, 0.65))`, create
`BandageDressing` in that attachment's inventory and then bind it with
`player.SetQuickBarEntityShortcut(itemEnt, 2)`; a chemlight picked by `Math.RandomInt(0, 4)`
goes the same way to slot 1 (Moon: ce/init.c:93-125). The `SetQuickBarEntityShortcut` call is
what binds the item: the map and the plum created afterwards with
`player.GetInventory().CreateInInventory` get no bind call of their own
(Moon: ce/init.c:115-117). `CreateCharacter` in the same class is the full classic override —
`CreatePlayer(identity, name, pos, 0, "NONE")`, `Class.CastTo`, `SelectPlayer` — with no
`super` call (Moon: ce/init.c:82-91).

Third, **weather events through an event manager the mission is expected to carry.** After
`super.OnInit()` in `CustomMission.OnInit` the mod guards the whole block with
`if ( m_EventManager )`, calls `m_EventManager.Run( 600, 1200, 1 )` and then one
`RegisterEvent(<class>, <probability>)` per weather class, two of them with `0.0` — registered
but never fired (Moon: ce/init.c:47-62). A comment in the block names the feature "Anastara
Weather Events" and reads the three `Run` arguments as minimum seconds, maximum seconds between
events and maximum simultaneous events; neither `m_EventManager` nor the `LXD*` classes appear
anywhere else in this mod's scripts or in the vanilla `scripts/` tree, so the block only does
anything with that addon installed — and with nothing declaring `m_EventManager`, it may not even
compile without it. The argument meaning is the author's, not checked.

## Terrain intro cutscene

The intro camera of a terrain is a miniature mission inside the world's data PBO, in three
pieces: `cutscenes[] = {"Moon_terrainintro1"}` in the world class; a
`class CfgMissions { class Cutscenes { class <name> { directory = "<pbo>\data\scenes\intro.X";
}; }; };` block pointing at the folder; and inside that folder a five-line `init.c` that
creates and selects an actor — `CreatePlayer(NULL, "SurvivorM_Elias", "250 0 250", 0, "NONE")`
with the position as a space-separated string, then `SelectPlayer`. The shot itself is a
`CfgCharacterScenes` entry with `target[]`, `position[]`, `fov`,
`date[] = {2011,10,11,20,22}`, `overcast = 0`, `rain = 0`, `fog = 0`
(Moon: world/config.cpp:46,721-746, data/scenes/intro.Moon/init.c:1-6).

## What this changes

For a modded mission in this build, in order:

1. Construction already happened — world data included — before any `OnInit` line runs.
   Put nothing in `OnInit` whose job is to "beat" the world-data creation.
2. Server `OnInit`: call `super.OnInit()` first, then add work; the vanilla loads follow
   the call in the same body, so mod code in an override runs after them only if it also
   runs after its own `super` call returns.
3. Client `OnInit`: call `super.OnInit()` first for the base UI, or set `m_Initialized`
   before it to replace that UI wholesale — never set the flag by accident in a
   constructor or a helper the constructor calls, because the skip is silent.
4. `OnMissionStart`: the server override keeps `super` first; the gameplay override must
   also call `super` to run the vanilla client body above, even though that vanilla body
   does not itself call `super` and the empty `Mission.OnMissionStart` is not reached.
5. `OnUpdate`: pick the side of `super` deliberately per level — the server body
   finishes with it, the base body starts with it.
6. `OnRPC`: own specific IDs, pass everything else to `super`.

## How to reproduce

From the root of the extracted build-119356 script tree:

```text
grep -n "InitialiseWorldData\|void MissionBase()" scripts/5_mission/mission/missionbase.c
grep -n "super.OnInit\|super.OnMissionStart\|super.OnUpdate\|m_RainProcHandler" scripts/5_mission/mission/missionserver.c
grep -n "m_Initialized\|PPEffects.Init\|MapMarkerTypes.Init\|day_z_hud" scripts/5_mission/mission/missiongameplay.c
grep -n "target.OnRPC\|CfgGameplayHandler.OnRPC" scripts/3_game/dayzgame.c
grep -R -E '\bOnStoreSave\b' --include='*.c' scripts | wc -l    # 135
grep -R -E '\bOnStoreLoad\b' --include='*.c' scripts | wc -l    # 148
grep -R -E '\bRegisterPersistent\b' --include='*.c' scripts | wc -l    # 0
grep -R -n -E '\bRegisterPersistentObject\b' --include='*.c' scripts   # 2 hits
```

The last four commands reproduce the figures in the persistence section: 135 and 148
occurrences, zero exact `RegisterPersistent`, and the two `RegisterPersistentObject` hits.

## Limits

- Build `119356` only. Line numbers, the guard placement and the empty base bodies are
  this build's; re-verify before citing them on another.
- The script-visible order above is exact; the native dispatch that creates the mission
  object and invokes `OnInit`, `OnMissionStart` and `OnUpdate` is not in the scripts, so
  nothing here says when the engine calls them relative to world or player creation.
- No runtime verification: this is source reading, not an in-game test, and no statement
  here claims measured in-game behaviour.
- No vanilla code is copied into the Pack; the note paraphrases and cites `scripts/...` locations only.
