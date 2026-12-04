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
- **A bot with simulation disabled is still visited by Expansion's scheduled AI update.** That
  update (`s_eAI_FTO > 0`, the default is 2) walks `eAIBase.s_eAI_Alive` in
  `ExpansionWorld.c` (`:236`). When a bot's update is due and `GetIsSimulationDisabled()` is
  true (`:256`), it skips movement and aiming but still calls targeting with line-of-sight
  checks off (`:265`) and the FSM update method (`:267`).
- **That is how `Dormant` wakes itself.** When `Dormant.OnUpdate` runs, it rechecks its entry
  guard (`eaistate_dormant.c:19-25`).
- **`Dormant` re-enables simulation when it exits** (`eaistate_dormant.c:11-16`). From this
  code it follows that a freeze built only on `DisableSimulation(true)` is undone the first
  time the FSM leaves `Dormant`.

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

- **Scope:** every `eAIGroup` from `eAIGroup.GetAll()`. The hard exclusions reset the group's
  eligibility window:
  - a player member, an `eAINPCBase` member, an eAI with an identity or a null member;
  - an excluded group name, or no leader;
  - a member that is unconscious, parented (in a vehicle), fighting, in acute danger or hit in
    the last 10 s;
  - a living player with an identity within `RadiusOut` (1000 m) of a living member.
- **Transient commands hold the window instead of resetting it.** A member in any command
  other than MOVE or SWIM (vaulting, for example) holds the eligibility timer, while speed
  sampling continues. A hard exclusion on any member still wins.
- **Freeze:** at the default 2 s cadence, a group freezes after 30 s (`TimeOut`) of eligible
  ticks. Each living member gets the flag and `DisableSimulation(true)`. The entities stay, so
  whoever owns the group keeps valid references. The manager stores the waypoints,
  `m_CurrentWaypointIndex`, `m_BackTracking`, the behaviour, and the leader's sampled speed,
  capped at 7 m/s.
- **Advance:** on each tick, the stored position moves along the waypoint polyline by the
  elapsed time at that speed. It follows the index rules of `TraversingWaypoints`: LOOP wraps,
  ALTERNATE turns back, and HALT and the end of ONCE stop. Routes with fewer than two points
  and both `ROAMING` modes stay where they are.
- **Wake:** a player within `RadiusIn` (900 m) of the physical or the virtual anchor wakes the
  group, at most two groups per tick. A hit after the freeze also wakes it in place.
  - **Resume point:** the manager tries up to five candidate anchors, from the virtual position
    towards the physical one. Each is snapped to the surface and refused in sea or pond water,
    in an Expansion danger area, closer than 150 m to a player, or in line of sight of a player
    closer than 300 m.
  - **Moving the members:** the leader's horizontal offsets are applied to the living members
    after validation. Pathfinding is reset and the flag is cleared.
  - **No valid point:** the bots stay where they are. The manager still writes the virtual
    waypoint index and backtracking flag when they are valid.

## Results

[EXACT][CLAIM-EAI-FREEZE-RESUME-ROUTE] One 8-member `LOOP` group on a 4-waypoint route (run
`fe57ad22`):
- **It froze about 35 s after the player moved ~3 km away.** The log reported index 2/4 and a
  speed of 4.616 m/s. Thirty seconds later the leader was still at the logged freeze position.
- **It resumed at the position computed by hand.** After 84 s frozen, the route gives 387.7 m:
  101.1 m to waypoint 2, 223.6 m to waypoint 3 and 63.1 m towards waypoint 0, which is about
  (14194.6, 13105.4) with index 0. The wake log gave (14194.6, 13105.4) and index 0.
- **It kept walking.** Seven seconds later the leader was in `TraversingWaypoints` about 25 m
  further towards waypoint 0, with `waypoint_index` 0 and the other seven in `FollowFormation`.

[EXACT][CLAIM-EAI-FREEZE-DORMANT-WAKE] An 8-member `HOLD` group in `Dormant`, frozen and then
woken:
- **Re-enabling simulation left 7 of 8 in a simulated `Dormant`.** The build that re-enabled
  simulation on every member left them in `Dormant` in the FSM with simulation on (run
  `fe57ad22`).
- **The fix skips re-enabling simulation for `Dormant` members.** It skips
  `DisableSimulation(false)` for a member whose current FSM state is `eAIState_Dormant`, leaving
  that to `Dormant`'s own exit. The wake logged eight members in `Dormant` for whom it skipped
  the call (`kept 8 Dormant bots without simulation`, run `72b20b94`).
- **Not observed:** those bots leaving `Dormant` afterwards.

[EXACT][CLAIM-EAI-FREEZE-FRAMETIME] Server frame time (1000 / `avg_fps` of one `server_perf`
window), player ~3 km away, in run `72b20b94`, in this order:

| Window | Our 24 bots (3 `LOOP` groups of 8) | ms |
|---|---|---:|
| A1 (30 s, right after the teleport) | walking (manager paused) | 1.113 |
| B1 (30 s) | frozen | 0.466 |
| A2 (15 s / 30 s) | walking (manager paused) | 0.997 / 1.000 |
| B2 (30 s) | frozen | 0.404 |
| C1 / C2 (30 s each) | removed | 0.438 / 0.381 |

- **Both A/B comparisons showed lower frame time with the manager enabled.** It went from
  ~1.0-1.1 ms to ~0.40-0.47 ms, over three walking, two frozen and two removal windows.
  - **The windows were not back to back.** About three minutes passed between A1 and B1, and
    A2 was read against B2.
  - **Background patrols varied.** The manager also froze 8-9 one-member Expansion `ROAMING`
    patrols in the B windows and 9 of 11 in C.
  - **`counts.ai`, read at the end of each window,** was 35 with the 24 test bots and 11 after
    they were removed.
- **The frozen and removed ranges overlapped in this run.** These windows do not establish the
  incremental saving of removing far groups over freezing them.

## Limits

- **One to two windows per state, on DayZDiag** with the client on the server PC and no
  `-limitFPS`. A1 follows a long teleport. No combat was staged for the test groups. The logs
  show eAI bots entering `Fighting` during A1 and B1; which bots they were was not determined.
- **The line-of-sight test was only partly exercised.** At 194 m the group moved to its virtual
  point. A separate raycast hit a soft larch, consistent with occlusion. Rejection with clear
  line of sight was not exercised.
- **Not tested with a provoked fight.** Busy and hit groups were only seen staying unfrozen in
  the logs.
- **The manager runs on every group, including Expansion's own dynamic patrols.** Those
  patrols still despawn by their own rules (`DespawnTime`); the manager drops a group when its
  members are deleted, which was tested with `scene_clear`.
- **The Expansion build loaded in these runs is not `8f75d554`.** Its `ExpansionWorld.c` matched
  a later clone; the methods the mod overrides were re-checked in the loaded PBO.
