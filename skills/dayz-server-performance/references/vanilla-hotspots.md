# Vanilla script hot spots that scale with players

All paths are relative to the vanilla scripts root (`VANILLA`, 1.30 files read 2026-12-16). None of
these was measured with the profiler under load yet: they are **source_verified candidates** from the
2026-12-13 session handoff and the 2026-12-15 catalog, to confirm with telemetry/`EnProfiler` before
claiming a gain.

## The 30 s statistics pulse

[EXACT][CLAIM-SP-HOTSPOT-STATS] `MissionServer.MissionServer()` schedules `UpdatePlayersStats` every
30 s and calls it once immediately:
`VANILLA/5_mission/mission/missionserver.c:68` (`CallLater(this.UpdatePlayersStats, 30000, true)`) and
`:71` (immediate call). `UpdatePlayersStats` at `VANILLA/5_mission/mission/missionserver.c:245-265`
allocates a fresh `array<Man> players = new array<Man>()` (`:249`), fills it with
`g_Game.GetPlayers(players)` (`:250`), loops all players in that single frame (`:252-262`) calling
`StatUpdateByTime`, `StatUpdateByPosition` and `moduleLifespan.UpdateLifespan(player)`, then calls
`UpdateCorpseStatesServer()` (`:264`). Everything in that loop happens in one frame every 30 s, so its
cost grows linearly with players and shows up as a periodic P99/max spike. (source_verified,
2026-12-16)

Candidate work: reuse the array (catalog K02, default-on, claimed behavior-identical) or process up to
four players per frame across the 30 s pulse (K01, off, changes sampling instants); K03 reduces the
cadence, K04 moves the corpse sweep off the same frame. Only K02 is default-on.

## The per-frame TickScheduler

[EXACT][CLAIM-SP-HOTSPOT-SCHEDULER] Every `MissionServer.OnUpdate` calls `TickScheduler(timeslice)`
(`VANILLA/5_mission/mission/missionserver.c:121`). `TickScheduler` is at
`VANILLA/5_mission/mission/missionserver.c:795-813`: it refreshes the whole player list with
`g_Game.GetWorld().GetPlayerList(m_Players)` on **every frame** (`:797`; the native declaration is
`VANILLA/3_game/global/world.c:8`), computes `tick_count_max = Math.Min(players_count,
SCHEDULER_PLAYERS_PER_TICK)` (`:799`), and calls `OnTick()` on that many players round-robin
(`:801-812`). `SCHEDULER_PLAYERS_PER_TICK = 5` is at `VANILLA/5_mission/mission/missionserver.c:12`.
(source_verified, 2026-12-16)

So vanilla already spreads per-player ticks over five players per frame; each player's `OnTick` runs
roughly every `ceil(players / 5)` frames, and the per-frame cost includes a native `GetPlayerList`
call plus array fill that grows with the player count. Candidate: cache the census and refresh it on
connect/disconnect or after 250 ms (K05, off, medium-high risk: identity/order divergence from
`GetPlayerList`). Raising players per tick to ten (K06) costs more per frame and changes per-player
delta. **Do not** space `OnTick` further to "save CPU": see discarded ideas in the catalog
(balance breaks; some gameplay uses random rolls per call).

## The OnUpdate chain

[EXACT][CLAIM-SP-HOTSPOT-ONUPDATE] `MissionServer.OnUpdate(float timeslice)` at
`VANILLA/5_mission/mission/missionserver.c:108-129` runs, in order: `UpdateDummyScheduler()` (`:120`,
implemented at `VANILLA/5_mission/mission/missionbase.c:496-505`, iterating `m_DummyPlayers` and
calling `OnTick` on each non-null dummy), `TickScheduler(timeslice)` (`:121`), `UpdateLogoutPlayers()`
(`:122`), `m_WorldData.UpdateBaseEnvTemperature(timeslice)` (`:123`),
`m_RainProcHandler.Update(timeslice)` (`:124`), `m_BunkerBroadcastHandler.Update(timeslice)`
(`:125`), `RandomArtillery(timeslice)` (`:127`) and `super.OnUpdate(timeslice)` (`:129`).
(source_verified, 2026-12-16)

The same file also shows why a blanket `OnUpdate` throttle (GainZ shape) is wrong: the game loop calls
`mission.OnUpdate(timeslice)` at `VANILLA/3_game/dayzgame.c:3013` and then ticks the GAMEPLAY call,
update and timer queues at `:3079-3084`; the mission's own managers are driven from the same
`OnUpdate`. Skipping or throttling the whole `OnUpdate` delays timers, queues, the player scheduler and
artillery for every system. Small early-outs (empty logout map, no dummies — K10 and K14, default-on)
are the safe end of this family.

## SendPlayerList on connect

[EXACT][CLAIM-SP-HOTSPOT-SENDLIST] On a new client connection `MissionServer` calls
`SyncEvents.SendPlayerList()` at `VANILLA/5_mission/mission/missionserver.c:357` (and again for
`ClientReadyEventTypeID` around `:379`). `SyncEvents.SendPlayerList` at
`VANILLA/3_game/syncevents.c:47-54` creates a `SyncData`/`SyncPlayerList`, fills the list
(`CreatePlayerList`) and sends a reliable sync event:
`SendSyncEvent(ERPCs.RPC_SYNC_EVENT, ESyncEvent.PlayerList, data, true)` (`:53`). The call is
source-verified; the bandwidth spike at 200 connections is a hypothesis from the 2026-12-14 round, not
measured. Catalog K08 batches census emissions in 250 ms windows (off, changes the reliable-list
latency seen by clients). (source_verified, 2026-12-16)

## Persistence and economy are native

[EXACT][CLAIM-SP-HOTSPOT-PERSIST] On disconnect `MissionServer.PlayerDisconnected` calls
`player.Save()` (`VANILLA/5_mission/mission/missionserver.c:739`) and
`GetHive().CharacterExit(player)` (`:742`); `Hive.CharacterSave` is a native declaration at
`VANILLA/3_game/hive/hive.c:19` (`proto native void CharacterSave(Man player);`), as is
`CharacterExit` at `:21`. For `globals.xml` values, quotas and persistence scheduling the Central
Economy script surface offers only read-only global getters and no setters or scheduler hooks:
`GetCEGlobalInt` at `VANILLA/3_game/ce/centraleconomy.c:585`, `GetCEGlobalFloat` at `:592` and
`GetCEGlobalString` at `:599`; there is no setter for quotas and no hook to stagger CE/Hive
persistence. The other retail `CEApi` methods (`:227-642`) are lifetime, avoidance, export and
spawn helpers (for example `ExportSpawnData` at `:239`, `RadiusLifetimeReset` at `:570`,
`AvoidPlayer` at `:619`), not quota or persistence controls. (source_verified, 2026-12-16)

Consequence: CE/Hive persistence cannot be staggered from script; only the mod's own file writes can.
Any "staggered persistence" proposal that promises CE/Hive savings is outside script.

## Player modifiers and RNG without delta

[EXACT][CLAIM-SP-HOTSPOT-CHOLERA] `CholeraMdfr.OnTick(PlayerBase player, float deltaT)` at
`VANILLA/4_world/classes/playermodifiers/modifiers/diseases/cholera.c:63-72` uses `deltaT` for water
loss (`:65`) but calls `Math.RandomInt(0, 100)` (`:71`) once per tick to decide vomiting. Its outcome
depends on how often the tick runs, not only on elapsed time. This is why changing per-player tick
cadence (the scheduler, modifier intervals, spacing `OnTick`) changes gameplay balance; any cadence
change must be gated and checked functionally. (source_verified, 2026-12-16)

## Hot spot checklist before optimizing

1. Confirm the path is active in the scenario you are measuring (items, bases, vehicles and zones need
   a populated scenario; an empty map does not exercise them).
2. Measure the function cost with `EnProfiler` on diag, or with a local probe; record the baseline
   P95/P99 and the event that triggers it.
3. Check whether the change is behavior-identical (catalog column) or changes timing/state.
4. Check whether another mod may extend the same method; an override that does not call `super` drops
   that extension (see compatibility in the catalog reference).
5. A/B one switch at a time against the same scenario.
