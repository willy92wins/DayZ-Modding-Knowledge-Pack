# Expansion eAI: freezing far groups (measured prototype, 2026-11-30)

A server-side prototype of the idea in `eai-server-cost.md` ("What it suggests for design"):
groups that no player approaches are frozen in place instead of simulated, their route position
advances in memory, and they resume from there when a player comes near. It was built as a
private mod over Expansion AI and tested in four DayZDiag runs with the DayZ MCP Expansion
adapter. Raw data:
`VAULT/AI/10_Projects/Expansion_Study/research/2026-11-29-virtualization-bubble/evidence-2026-11-30.md`;
design: `design.md` in the same folder.

## Why `DisableSimulation` alone is not a freeze

Read against Expansion revision `8f75d554` (see SKILL.md):

[EXACT][CLAIM-EAI-FREEZE-SIMDISABLED-STILL-TICKS]
- **A bot with simulation disabled still runs its FSM and targeting.** The AI loop in
  `ExpansionWorld.c` walks `eAIBase.s_eAI_Alive` (`:236`). For a bot whose
  `GetIsSimulationDisabled()` is true (`:256`) it skips movement and aiming, but still calls
  `eAI_Targeting` (`:265`) and `eAI_UpdateFSM` (`:267`).
- **That is how `Dormant` wakes itself.** Its `OnUpdate` re-checks the entry guard every tick
  (`eaistate_dormant.c:19`).
- **`Dormant` re-enables simulation when it exits** (`eaistate_dormant.c:11-16`). A freeze built
  only on `DisableSimulation(true)` is undone the first time the FSM leaves `Dormant`.

The prototype therefore cuts the FSM and targeting while a bot is frozen, with a flag checked
in a `modded class eAIBase` (`eAI_UpdateFSM` and `eAI_Targeting` are plain methods at
`eAIBase.c:7057` and `:6927`). `[EXACT]` from the tested mod:

```c
modded class eAIBase
{
	bool m_Bubble_Frozen;

	override void eAI_UpdateFSM(float pDt, int simulationPrecision)
	{
		if (m_Bubble_Frozen)
			return;

		super.eAI_UpdateFSM(pDt, simulationPrecision);
	}

	override void eAI_Targeting(float pDt, EntityAI entityInHands, bool checkLOS = true)
	{
		if (m_Bubble_Frozen)
			return;

		super.eAI_Targeting(pDt, entityInHands, checkLOS);
	}
}
```

## How the prototype works

- **Scope:** every `eAIGroup` from `eAIGroup.GetAll()`. It skips groups with a player, an
  `eAINPCBase` member, or a member that is unconscious, parented (vehicle), fighting, in acute
  danger or hit in the last 10 s. Any of these resets the group's eligibility window.
- **Freeze:** when no player with an identity is within `RadiusOut` (1000 m) of any member for
  `TimeOut` (30 s), each living member gets the flag and `DisableSimulation(true)`. The entities
  stay, so whoever owns the group keeps valid references. The manager stores the waypoints,
  `m_CurrentWaypointIndex`, `m_BackTracking`, the behaviour, and a speed measured from the
  leader's path during the window.
- **Advance:** every 2 s the stored position moves along the waypoint polyline at that speed,
  following the index rules of `TraversingWaypoints` (LOOP wraps, ALTERNATE turns back, HALT
  and the end of ONCE stop). Roaming groups stay where they are.
- **Wake:** when a player is within `RadiusIn` (900 m) of the physical or the virtual position,
  the members move to the virtual position (leader offsets kept, snapped to the surface), the
  group index is restored, pathfinding is reset and the flag is cleared. A resume point is
  refused in water, in an Expansion danger area, closer than 150 m to a player, or in line of
  sight of a player closer than 300 m. If no point along the line back to the physical position
  passes, the group wakes where it stands.
- **A member in a transient command** (anything but MOVE or SWIM, such as vaulting) holds the
  window instead of resetting it. Any of the reasons above still resets it.

## Results

[EXACT][CLAIM-EAI-FREEZE-RESUME-ROUTE] One 8-member `LOOP` group on a 4-waypoint route (run
`fe57ad22`):
- **It froze about 35 s after the player moved ~3 km away.** The log reported index 2/4 and a
  speed of 4.616 m/s. Thirty seconds later the leader was still at the logged freeze position.
- **It resumed at the position computed by hand.** After 84 s frozen, the route gives 387.7 m:
  101.1 m to waypoint 2, 223.6 m to waypoint 3 and 63.0 m towards waypoint 0, which is
  (14194.5, 13105.5) with index 0. The wake log gave (14194.6, 13105.4) and index 0.
- **It kept walking.** Seven seconds later the leader was in `TraversingWaypoints` about 25 m
  further towards waypoint 0, with `waypoint_index` 0 and the other seven in `FollowFormation`.

[EXACT][CLAIM-EAI-FREEZE-DORMANT-WAKE] An 8-member `HOLD` group in `Dormant`, frozen and then
woken:
- **Re-enabling simulation left 7 of 8 in a simulated `Dormant`.** The build that re-enabled
  simulation on every member left them in `Dormant` in the FSM with simulation on (run
  `fe57ad22`).
- **The fix keeps them without simulation.** It skips `DisableSimulation(false)` for a member
  whose current FSM state is `eAIState_Dormant`, leaving that to `Dormant`'s own exit. The log
  read `kept 8 Dormant bots without simulation` (run `72b20b94`).
- **Not observed:** those bots leaving `Dormant` afterwards.

[EXACT][CLAIM-EAI-FREEZE-FRAMETIME] Server frame time (1000 / `avg_fps` of one `server_perf`
window), player ~3 km away, consecutive windows of run `72b20b94`:

| Window | Our 24 bots (3 `LOOP` groups of 8) | ms |
|---|---|---:|
| A1 (30 s, right after the teleport) | walking (manager paused) | 1.113 |
| B1 (30 s) | frozen | 0.466 |
| A2 (15 s / 30 s) | walking (manager paused) | 0.997 / 1.000 |
| B2 (30 s) | frozen | 0.404 |
| C1 / C2 (30 s each) | removed | 0.438 / 0.381 |

- **Freezing cut the frame time in both pairs.** It went from ~1.0-1.1 ms to ~0.40-0.47 ms.
  Besides our 24 bots, 9-11 one-member Expansion `ROAMING` patrols already on the map were
  frozen and woken with them; `counts.ai` was 35 with our bots and 11 without.
- **Frozen bots cost about the same as no bots.** The frozen and removed windows differ by less
  than the spread between C1 and C2 (0.057 ms). In this run, deleting far groups instead of
  freezing them would have bought nothing measurable over the freeze.

## Limits

- **One to two windows per state, on DayZDiag** with the client on the server PC, no
  `-limitFPS` and no combat. A1 follows a long teleport.
- **The line-of-sight test counts a soft tree as an occluder.** One wake at 194 m was blocked
  by a larch. Rejecting a point in clear view was not exercised.
- **Not tested with a provoked fight.** Busy and hit groups were only seen staying unfrozen in
  the logs.
- **The manager runs on every group, including Expansion's own dynamic patrols.** Those
  patrols still despawn by their own rules (`DespawnTime`); the manager drops a group when its
  members are deleted, which was tested with `scene_clear`.
- **The Expansion build loaded in these runs is not `8f75d554`.** Its `ExpansionWorld.c` matched
  a later clone; the methods the mod overrides were re-checked in the loaded PBO.
