# DayZ 1.30 — MCP / script-console tooling

Companion to the `since 1.30` note at the top of `SKILL.md`. The managed `dayz_test_run` /
`dayz_test_stop` lifecycle and Mode=all capture rule still hold.

## `ScriptConsoleTabRegistry` (inject a Diag console tab)

(until 1.29: adding a Script Console tab meant editing / replacing
`ScriptConsole.c`.) (since 1.30: tabs register through
`ScriptConsoleTabRegistry.Register`.)

```
// [EXACT] exp\scripts\scripts\5_Mission\GUI\ScriptConsole.c:33-43
class ScriptConsoleTabRegistry
{
	protected static ref array<ref ScriptConsoleTabRegistryEntry> s_Entries;
	
	static void Register(int id, string displayName, string widgetName, typename tabClass)
	{
		if (!s_Entries)
			s_Entries = new array<ref ScriptConsoleTabRegistryEntry>();
			
		s_Entries.Insert(new ScriptConsoleTabRegistryEntry(id, displayName, widgetName, tabClass));
	}
```

Vanilla `InitializeRegistry` (`:50-66`) registers GENERAL through WEATHER.
`ScriptConsole` ctor calls `InitializeRegistry()` then iterates `GetAll()`
(`:293-296`).

[DESIGN] A verification / debug tab for a mod: `modded` the registry
initializer or register from a mission module **after** vanilla init, with a
new `ScriptConsoleTabID` value **below** `COUNT`. Do not replace the whole
`ScriptConsole.c`. Tabs are Diag/developer UI, not MCP verbs — they do not
replace `bridge_status` / spawn / raycast.

[UNVERIFIED] Whether a mod can `Register` from `4_World` before
`InitializeRegistry` clears the array (`:52-53` Clear). Prefer registering
inside a `modded` `InitializeRegistry` after `super` (if super exists) or by
appending after vanilla Register calls via modded class. Confirm in-game
before treating the order as contract.

## Headless vs rendered MCP

(since 1.30) `IsHeadless()` / `IsHeadlessOrDedicatedServer()` exist on
`CGame` (`exp\scripts\scripts\3_Game\Global\Game.c:1130-1136`). This skill
already forbids `-Mode server` for capture (no window). Roboclients are
headless: they poll neither a client_peer suitable for `capture_screenshot`
nor a rendered HUD.

[DESIGN] Keep `-Mode all` + `@DayZ_MCP` for visual smokes. Do not treat a
headless roboclient as the MCP client_peer.

## Roboclients vs server-side dummy bots (measured 2026-09-26)

Build 1.30.164014 Exp, public DayZDiag, local server outside the managed
lifecycle. Evidence: `VAULT/AI/10_Projects/DayZ_MCP/lanes/2026-09-26-roboclient-130/`
(`evidence_extracts.txt`, `results/`). Source paths below are under
`exp\scripts\scripts\`.

[EXACT][CLAIM-DZ130-ROBOCLIENT-DEFINE-PUBLIC-DIAG] The public 1.30 Exp DayZDiag
compiles every script module with `ROBOCLIENT` and `INPUT_OVERRIDE` defined, as
client and as `-server` (script log: `Module: …; defines: "…,ROBOCLIENT,INPUT_OVERRIDE,…"`).
`-headlessMode=1` adds `NO_GUI,NO_GUI_INGAME`. The 1.29 executables carry no
`ROBOCLIENT` or `RoboclientUtils` strings.

What that switches on (source-read):
- Every `PlayerBase` builds a `Bot` in `Init()` (`4_World\Entities\ManBase\PlayerBase.c:607-613`),
  and so does a Script Console spawn through `OnSpawnedFromConsole` (`:5286-5301`,
  called from `4_World\Plugins\PluginBase\PluginDeveloper.c:350-362`).
- Without `-roboclient` the bot idles in a debug FSM whose states start on
  `EActions.PLAYER_BOT_*` (`4_World\Systems\Bot\Bot.c:344-383`, `:331-342`; enum
  `3_Game\Enums\EActions.c:92-107`): stance and movement randomizers, user-action
  spam, attach/drop cycle, item move back and forth, spawn/open/eat/destroy a can,
  hand swaps. The Diag debug-action menu lists them (`PlayerBase.c:8432-8461`) and
  `OnAction` forwards them to `m_Bot.StartAction` (`:8361-8368`).
- With `-roboclient` the FSM comes from config through
  `RoboclientUtils.ReadStateMachines` (`Bot.c:80-84`). Vanilla ships none that we
  found, so a rendered `-roboclient` connects and stands still.

[EXACT][CLAIM-DZ130-DUMMY-BOT-SERVER-MOVES] A server-side dummy moves with no client
connected. Recipe used (APIs: `3_Game\Global\Game.c:703`, `PlayerBase.c:5286`,
`Bot.c:205-215`):

```c
// [DESIGN] server mission script; m_Bot exists only under #ifdef ROBOCLIENT
PlayerBase d = PlayerBase.Cast(GetGame().CreateObjectEx("SurvivorM_Mirek", pos, ECE_PLACE_ON_SURFACE|ECE_INITAI|ECE_EQUIP_ATTACHMENTS));
d.OnSpawnedFromConsole();                                    // scheduler + Bot, as the console does
d.m_Bot.StartAction(EActions.PLAYER_BOT_RANDOMIZE_MOVEMENT); // start
d.m_Bot.StartAction(EActions.PLAYER_BOT_STOP_CURRENT);       // back to idle
```

Measured: ~33.7 m per 5 s (sprint, ~6.75 m/s) in a straight line north, ~1.7 m/s
once in water. Mean displacement: 169.2, 169.1, 168.1 and 158.9 m in 25 s for 10, 25,
50 and 100 dummies (run 2); 297.1 and 291.0 m in 45 s for 50 and 100 (run 3). The
"randomizer" is not random: it forces `OverrideMovementSpeed(ONE_FRAME, 3.0)`
and `OverrideMovementAngle(ONE_FRAME, 0.0)` every frame
(`4_World\Systems\Bot\Bot_MovementRandomizer.c:26-40`). Spawn inland; from the
coast the dummies run into the sea.

[EXACT][CLAIM-DZ130-HEADLESS-CLIENT-CRASH] The headless roboclient is unusable in
this build: `-headlessMode=1 -roboclient` crashes with
`Access violation. Illegal read … at 0x0` at the same instruction, standalone and
with `-connect` (3 of 3 on 2026-09-26), after compiling `Game` and before `World`.

Load: one server at `-limitFPS=60`, no client, Ryzen 7 7800X3D. Two runs on
2026-09-26, one sample per cell:

- Run 2 added dummies in steps of 10, 25, 50 and 100 with 15 s settles, and did not
  move them back between steps.
- Run 3 spawned 50 and then 100 on a 10-wide grid (6 m by 8 m), settled 45 s, and put
  every dummy back on the grid before each moving window.

| Moving dummies | Run 2 FPS | Run 2 server CPU (cores) | Run 2 machine CPU | Run 3 FPS | Run 3 server CPU (cores) | Run 3 machine CPU |
|---:|---:|---:|---:|---:|---:|---:|
| 0 (final baseline) | 60.0 | 0.007 | 0.6 % | 60.0 | 0.001 | 0.4 % |
| 25 | 60.0 | 0.010 | 0.4 % | not run | not run | not run |
| 50 | 60.0 | 0.032 | 2.0 % | 60.0 | 0.024 (32 of 45 s sampled) | 3.2 % |
| 100 | 54.7 | 0.384 | 34.2 % | 60.0 | 0.008 | 2.0 % |

FPS is the mean over each window (run 2: 25 s for moving windows and 30 s for the final
baseline; run 3: 45 s); machine CPU is the whole host. In run 3's setup the 100-dummy moving window averaged 60.0 FPS (33 ms
max frame) at 0.008 server cores. Run 2's averaged 54.7 FPS while the host ran at
34.2 % CPU, of which the server's 0.384 cores are about 2.4 %. The runs differ in
settles, placement, window length and host load, and none of them was isolated, so
neither run is a capacity figure. Other contamination seen that day:

- Post-spawn idle windows. In run 2 the idle window right after spawning 25 dummies
  used 0.201 server cores against 0.010 in the moving window after it, with the host
  nearly idle; the idle window after spawning 50 ran with the host at 49.2 %.
- Startup. Machine CPU was 36-84 % in the first three windows of run 2, and the run-3
  baseline after a 120 s warm-up still used 0.276 server cores against 0.001 at its
  final baseline.

Method and traps:
`dayz-test-ingame/references/dayz-1-30-test-ingame.md` § Measuring server load.

[DESIGN] For the MCP: server verbs `bot_dummy_spawn(n, pos)` plus `bot_start(action)`
and `bot_stop()` on this path would give N moving players on one machine for load
and soak tests. (The last two were built later and are now `bot(op="start")` and
`bot(op="stop")`.) 1.30 is the stable build now, so the managed launcher runs it. This
is not a way to offload simulation: dummies and roboclients alike run under server
authority.

## What an input override reaches, and the door for a mod's own key (measured 2026-12-27)

[EXACT][CLAIM-MCPV-INPUT-OVERRIDE-REACH-130] To drive the game's view, hold its view actions on the client
with `input_trigger(kind="input")` ("Turn the view"). To drive a mod's own key, the mod has to read it
through one function that asks the test tool first ("Press a mod's own key"). What does not work is listed
after both, so that nobody loses a day on it. The calls are those of the dayz-mcp version after 2.0 (not
published on 2026-12-27); in 2.0 `input_trigger(kind="input")` does not drive an action and answers
`input_not_drivable`. All the measurements are DayZDiag 1.30.164484, client and `-server` server on one PC,
first person, the game window in front, from two games of 2026-12-27.

### Turn the view

`UAInterface.SyncedOverride(action, value, type, oneTime)`, `SyncedRemoveOverride` and `OverrideInputType`
sit under `#ifdef INPUT_OVERRIDE` (`3_game/inputapi/uainput.c:4`, `:172`, `:201`; the enum at `:5-12`, the
calls at `:179-180` and `:187-188`). DayZDiag 1.30 compiles it on both ends. The game's own view actions obey
it on the client, on foot and seated, in first person: `UAAimRight` at 0.1, 0.5, 1.0 and 2.0 turned the
camera about 18, 91, 183 and 365 degrees per second; `UAAimUp` and `UAAimDown` at 0.3, about 55 either way
(54.5 to 54.9 up, -54.5 to -55.1 down); that is about 182 degrees per second for a held value of 1.0. In a
seat the turn stops at the seat's limit. In a `CivilianSedan`, with the steps one after another and the view never
turned back, 0.1 and 0.5 turned as on foot, 1.0 met the limit (an average of 6.7 degrees per second for the
passenger and 8.6 for the driver) and 2.0 turned nothing more. From there `UAAimLeft` at 0.5 still gave -91.
`SyncedRemoveOverride` returned true on the client and nothing stayed after it.

In the version after 2.0, `input_trigger(kind="input", phase="hold", inputs={"UAAimRight": 0.5}, hold_s=1)`
makes that call on the client (the default `authority="client"`) and turns the view about 91 degrees in that
second; `UAAimLeft` turns the other way, `UAAimUp` and `UAAimDown` tilt up and down. It needs a game
that compiles `INPUT_OVERRIDE`, as DayZDiag 1.30 does (without it the answer is `input_override_unavailable`), and
a PBO that announces `input_override`. It is the way to aim when
`weapon_aim` or `player_look_at` refuses a seated player (`player_in_vehicle`, `in_vehicle`): read
`camera_get` before and after. Each entry of `inputs` in the answer carries `name`, `input_id` and `value`
(what was asked); beside them, `window_active` is `GetGame().IsAppActive()` on the client while the override
is held, and false on the server.

### Press a mod's own key

The engine does not show the override to the mod's script: a mod's own action stays at 0 for it. The version
after 2.0 has a second door, and the mod has to have it: one function that every read goes through, which
asks the test tool first and the key after.

```c
static float ReadAction(Man player, string action)
{
#ifdef DAYZ_MCP_HELD_INPUT
    float held;
    if (MCPHeldInput.Get(player, action, held))
        return held;
#endif
    return player.GetInputInterface().SyncedValue(action);
}
```

The mod calls it in place of reading the key directly. Without the addon loaded `DAYZ_MCP_HELD_INPUT` (a
`defines[]` entry of the addon's `config.cpp`) is undefined and the mod stays as it was. The door is
`MCPHeldInput.Get(player, action, value)`, filled by `input_trigger(kind="input")`: `authority="client"`
(the default) holds on the client, and `authority="server"` holds only in `MCPHeldInput` on the server for
the player that `uid` names (empty is the first player). Hold the action on the side where the mod reads it,
which is not always the side that moves the vehicle: a mod whose vehicle the server simulates can still read
the keys on the pilot's client and send them in its own move. On the server only `phase="press"` (with `ttl_s`) and `phase="release"` are accepted;
`click` and `hold` are `bad_args`. There is no engine call in it, so it should not depend on DayZDiag, but it was not
tried on a `DayZServer_x64.exe`. It answers in the same tick with `window_active` false.

On the client, `input_trigger(kind="input", phase="press", inputs={"UAMyCollectiveUp": 1.0, "UAMyCyclicForward": 0.3}, ttl_s=5)`
holds those actions. A new `press` releases the actions that the new map drops, gives the rest the new
value and restarts `ttl_s`. End with `input_trigger(kind="input", phase="release")`; `restore_gameplay`, a
player change or death, shutdown and the lease close release them too, and `ttl_s` releases them on its own.
On the server use `input_trigger(kind="input", authority="server", phase="press", ...)` and
`input_trigger(kind="input", authority="server", phase="release")`. If the mod reads on both sides, make one
call per side: each side holds its own table and releases it on its own, and `restore_gameplay` is not sent
to the server.

Seen in the second game with a mod that read its keys through that function: the client read the held value
(1.0, 0.4, 0.25) and the server read its own 0.6; in one phase the client read 1.0 and the server 0.6, each
side with its own value. The server's release freed only the server's value, and during a `click` and during
a `hold` the mod's read reached 1.0. A mod helicopter whose axes went through that function, held on the server
because that build read them there, took off (15.4 m above ground), held 19.4 to 19.5 m, moved forward
(8.4 km/h, 6.9 m), turned 96.9 degrees, stopped at 0.1 km/h and landed without damage.

### What does not work

- **A mod's own key through the override.** On the client and on the server, for the mod's two actions (one
  with a default key, one without), `SyncedValue(action)`, `SyncedValue(action, false)`, `SyncedPress`,
  `SyncedHold`, `SyncedClick`, `SyncedRelease`, `SyncedDbl` and `UAInput.LocalValue`, `LocalPress`,
  `LocalHold`, `LocalClick`, `LocalRelease` stayed 0 or false, while every call on the client returned true.
  Across the two actions these were tried: the five `OverrideInputType` values (`PRESS`, `HOLD`, `CLICK`,
  `DBL_CLICK`, `RELEASE`), `oneTime` true and false, and the values 1.0, 0.4, 2.5 and -1.0. A mod helicopter
  that read `SyncedValue` did not move.
- **`UAMoveForward` and `UAGetOver`.** `UAMoveForward` did not walk the player and `UAGetOver` did not jump.
  On foot use `player_move`.
- **On the server (`DayZDiag -server`)** `SyncedOverride` returned false every time it was tried, and so did
  `SyncedRemoveOverride`.
- **`UAInput.ForceEnable(true)`** on the client is not the override: `UAInput.LocalValue()` read 1.0 and
  `UAInput.LocalHold()` true on the client while it was on, and `SyncedValue` stayed 0 on both sides;
  `UAMoveForward` with it on did not walk the player.

**Read in the tool's source, not seen in the two games:** the answer `input_override_unavailable`, the release on a
death, a player change, a shutdown and a lease close, and that `restore_gameplay` is not sent to the server.

**Not measured:** the game window behind another window, a retail client or a `DayZServer_x64.exe` server, a
third person camera, the view from a seat of any vehicle other than a `CivilianSedan`,
and any build other than DayZDiag 1.30.164484.

## Action injection vs 1.30 SP pending

MCP `action_use` / `PerformActionStart` in singleplayer now no-ops if
pending/current is set (`ActionManagerClient.c:811-821`). A plain `action_use`
does not complete a continuous action either: hold it
(CLAIM-MCPV-HOLD-CONTINUOUS in SKILL.md). Instant
actions: if a second inject returns `setup_failed` / no-op, wait for
`GetActionState()` to leave `UA_AM_INIT`. Detail:
`dayz-test-ingame/references/dayz-1-30-test-ingame.md`.

## Vehicle tests on 1.30.164200: what the LFQuad port ran into (2026-10-26)

[EXACT][CLAIM-MCPV-GAPS-CLOSED-IN-1-5] **This list and the next one describe the bridge of 2026-10-26.
dayz-mcp 1.5 (2026-11-11) changed most of it**, so use their ways round only with an older build:

| Behaviour in the lists | Since dayz-mcp 1.5 |
|---|---|
| an automatic gearbox stays in neutral | `vehicle_control` shifts it up to D and gives it throttle (#270, #363); an automatic car moved in the game on 2026-11-10 |
| `fixture_not_ready` right after `OnDebugSpawn()` | `vehicle_prepare_fixture` waits for the fuel (#272) |
| no tool sets an item's health | `object_set_health`, with `slot` for a mounted part (#278); a wheel at 0 turned ruined in the game on 2026-11-10 |
| `camera_set` fails with the player seated | it reads the camera it mounted, `view=scripted` (#273) |
| no reader for the lights | `lights_on_server` in `telemetry_read`, `lights_on_client` in `vehicle_telemetry` (#274) |
| `port_in_use_foreign` sends you to another port | the answer offers the queue instead, `queue_offer` (#275) |
| `wait_for(role=server)` returns the client's line | `role` limits the read to that side's logs (#276) |
| `vehicle_enter` answers `timeout` with the player seated | it still can: the bridge waits 5 s whatever `timeout_s` says, so read `in_vehicle` in `query_all_players` before you retry (#277) |

The rows without a date were read in the source and the changelog, not seen in the game. What the table does not
name still holds.

[EXACT][CLAIM-MCPV-VEHICLE-GAPS-130] Five behaviours of the bridge that shaped a car test,
on 1.30.164200 DayZDiag (Exp and stable installs), each with its way round:

- `vehicle_control` does not shift an automatic gearbox: the bridge changes gear only when
  `GearboxGetType()` is manual (`MCP_CarScript.c:790-810` of the deployed `@DayZ_MCP`), so an
  automatic car stays in neutral with the throttle open (pipeline ticket
  `fb-20261026-142708-3efe`). To drive one, test a copy of the build whose `Gearbox.type` is
  `GEARBOX_MANUAL` and every other entry byte-identical, and say so in the verdict.
- `vehicle_prepare_fixture` answered `fixture_not_ready` with `fuel_fraction=0.0` right after
  `OnDebugSpawn()`, in four runs on two boxes, although `OnDebugSpawn()` fills the tank:
  `telemetry_read object_at` read `fuel_fraction=1` afterwards, and the car started and drove.
  The bridge reads the tank in the tick of the `Fill()` (ticket `fb-20261026-150310-9582`).
  Confirm with `telemetry_read` before calling it a failure.
- `entities_query` returns the config class as `type` and the script class as `classname`:
  a mod wheel with no script class of its own reads `CarWheel`, its `_Ruined` twin with one
  reads its own name. That is a cheap check that a mod's script class binds.
- No tool sets an item's health (request `fb-20261026-150310-c703`), so health-level
  transitions such as the 1.30 ruined-wheel swap cannot be driven. An RGD5 dropped unpinned
  1.5 m from a loose wheel took it only to 0.971. A grenade unpinned in the hands
  (`action_use ActionUnpin`, target `hands`) arms only when it leaves them
  (`grenade_base.c:273-281`); `ActionDropItem`, target `hands`, drops it.
- With the player seated, `camera_set` failed with `camera_unmoved_cabin`, yet the next
  capture showed the requested outside view and carried the warning `camera_unverified`
  (ticket `fb-20261026-152109-2277`). The camera had moved: that is how the driver's pose
  was checked from outside. It stays mounted until `restore_gameplay`.

## Vehicle tests on 1.30.164200: what the Arma2Quad port added (2026-10-26)

[EXACT][CLAIM-MCPV-VEHICLE-GAPS-A2Q-130] Six more behaviours of the bridge, from the stable
box (DayZDiag 1.30.164200 of the stable install) with a second 1.29 quad, Arma2Quad:

- In-vehicle actions need the client seat, `vehicle_enter(pos, authority="client")`
  (`vehicle_get_in_client` in that run), as well as the server one, `vehicle_enter(pos, uid)`. After
  the server seat alone, `action_use ActionSwitchLights` (target `self`) answered
  `condition_failed`; after the client one it started and the lights came on (ticket
  `fb-20261026-203150-6f62`). The client stays bound to that first car: after
  `ActionGetOutTransport`, `vehicle_enter` into a second car seated the server player, and the
  switch failed there twice. Plan one car per run.
- `vehicle_enter` with its default 15 s timeout answered `timeout` with the player already in
  the seat (`query_player_state`); with `timeout_s=30` it answered in 1.3 s.
- Parts that `OnDebugSpawn` mounts are not world objects: `object_resolve` on a mounted
  `HeadlightH7` gave `object_not_found` at 0.3 and 3 m. To remove a part during a test, mount it
  with `inventory_give(dest="attachment")`, `inventory_attach` in that run, keep its
  `item_object_id` and `object_delete` that id; the detach
  path runs (the headlights went from the two-bulb to the one-bulb state in game).
- No bridge reader exposes the light state: `vehicle_telemetry` and `telemetry_read` have no
  light field. Log it from the mod under `#ifdef DIAG_DEVELOPER` (Arma2Quad prints it in
  `OnDriverExit`) or compare captures.
- With another box's DayZ server holding port 2302, `dayz_test_run` on the stable box answered
  `port_in_use_foreign` with a hint to pass another `port=`; with `port=2402` it answered
  `active_run_exists` and only queued until that server exited (ticket
  `fb-20261026-203149-88fe`).
- `wait_for(log_matches, role=server, lookback_from=launch)` returned the client's
  `Module: World` line and listed only `_client` files in `scanned` (ticket
  `fb-20261026-203149-33c3`). Check `scanned.files`, or the defines of the returned line
  (`SERVER`), before taking it for the server's.

## Deleting vehicles and checking what a run loaded: lessons from #298, #300, #301 and #302 (2026-11-01)

[EXACT][CLAIM-MCPV-DELETE-OCCUPIED-130] On 1.30.164200, deleting a car with a player in a crew
seat brings the game down: `ObjectDelete` on an occupied car crashed the server (runs `0ac3f9dd`
and `7eddedd4` on dayz-mcp main `f4bec4a4`), and on the client the vanilla `CarHud.RefreshVehicleHud`
hit a NULL in `CarScript.EngineGetRPM` (`carhud.c:104`) until the client stopped polling. LBAdmin
works around the same bug. dayz-mcp #300 (`c7f09b7d`) ejects every occupant, on every crew
position, before `ObjectDelete` in `object_delete`, `scene_clear` and the loadout cleanup, and
answers `vehicle_eject_failed` without deleting when a seat cannot be emptied. With it the server
survived (runs `0761a892` and `9cb9a5ee`). Eject first, then delete, in any tool or test you write.

[EXACT][CLAIM-MCPV-DELETE-CLIENT-SEAT-130] The server only sees its own crew. A player seated with
`vehicle_enter(authority="client")` alone (`vehicle_get_in_client` then) sits in the car on the client
and not in the server's crew, so the
#300 eject finds nobody, the car goes, and the client's `HumanCommandVehicle` is left pointing at
a deleted car: native `ACCESS_VIOLATION` on the client (dayz-mcp #302). The fix, dayz-mcp PR #309
(merged, squash `cbea6034`, in release 1.5), reads the client's seat telemetry
before deleting a car. When the client reports the player seated, `object_delete` refuses with
`vehicle_client_seated`, `deleted=0`: this is the main #302 case. When the seat cannot be verified
(unreadable status in embedded mode, an absent or stale client, unreadable telemetry, and also in
live mode with admin), it refuses with `vehicle_seat_unverified`, `deleted=0`. Treat either answer
as a refusal, not a transient error: get the player out on the client, then retry.

[EXACT][CLAIM-MCPV-CLIENT-SEAT-EXIT-130] **Getting out of the client seat (added 2026-12-26).** The server does not
know about that seat, so `ActionGetOutTransport` alone answers `started` 1 and leaves the player where they are.
Take the server seat as well, then get out:

1. `vehicle_enter(pos, uid)` on the same vehicle.
2. If that seat has a door, open it with `vehicle_door`: the action's condition fails while it is closed.
3. `action_use("ActionGetOutTransport", classname=<type>, pos=<the vehicle's>, radius=10)`. dayz-mcp's own
   description gives `target="self"` instead of the class and position.
4. Read `seated` 0 in `vehicle_telemetry`, and only then `object_delete`.

Measured on 2026-12-02 (run `c074129a`, DayZDiag 1.30.164423 Experimental) with the helicopter `LFHeli_OH1`: with the
client seat alone the player stayed seated and `object_delete` answered `vehicle_client_seated`; with both seats they
were out on both sides 4 s later and the delete worked. It was not measured with a car seated this way. In a
`CivilianSedan` that the player got into with the vanilla action, the same get-out worked with that seat's door open.

[EXACT][CLAIM-MCPV-CLEAN-REBUILDS-PBO-130] Historical behavior reported in dayz-mcp issue #301:
the `dayz-test-v1` launcher rebuilt the bridge PBO from `default_source` even with `build=false`
when `clean=true`. The confirmed rule was `effective_build = build or clean`
(`dayz_test_request.py:538`, same rule at `server.py:6130` in the issue's snapshot).
The quad run `43b9f3cb` (PBO `3DA69CD1` to `52F9A9E5`) is not verifiable from the issue.
The `-serverMod=` guidance is dayz-mcp #296, not #301.

Source update (2026-11-08): PR #314 fixed this rule in commit
`de772447f5adac9814257a212c29244be6bc140a`. At dayz-mcp main snapshot
`4129522921241b2d4fb3e97f62343a360fe9f173`, `tools/dayz_mcp/dayz_test_request.py:577-578`
says that clean only modifies an explicitly requested build and sets `effective_build = build`;
`clean=true` alone no longer requests a build through this rule. This is a source check, not a
new in-game test. Retain SHA-256 checks of the live server and client PBOs after launch and at
run end as provenance checks; do not describe the old rebuild rule as current behavior.

[EXACT][CLAIM-MCPV-PROVENANCE-NO-WMI] On a Windows box where `Get-CimInstance Win32_Process`
answers access denied, a provenance check that reads command lines through WMI fails before any
test step runs (run `43b9f3cb`). Measure without WMI: `Get-Process` for the DayZDiag processes,
and the command line DayZ writes at the top of each RPT for the `-mod=` and `-serverMod=` lists
(the retry, run `0a98badc`, passed that way).

