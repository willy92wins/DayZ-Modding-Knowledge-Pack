# Expansion eAI: server FPS and sampled group states (2026-11-27)

One measured session on DayZDiag (build not recorded in the evidence), with Expansion AI
loaded through the DayZ MCP Expansion adapter. It bears on one design question: when eAI
loads the server, is it the bot existing or the bot being simulated? The figures are
aggregate server frame times of this run. Dividing a contrast by 24 gives its size per
group member, not an isolated marginal cost per bot. Raw data:
`VAULT/AI/10_Projects/Expansion_Study/research/2026-11-27-eai-server-cost/evidence.md`.

## Setup

- `dayz_test_run(mode="all")`: DayZDiag server and client on the same host, Chernarus,
  no `-limitFPS`. Mods: CF, Expansion Core, Expansion AI and the MCP Expansion adapter.
  The server compiled with 0 script errors.
- One player with godmode. Bots spawned with `ai_group_spawn`: faction `Passive`,
  formation `Column`, three groups of 8 (the adapter caps at 8 per group and 24 living).
- Two behaviours: `LOOP` with 2 waypoints (the group keeps walking), and `HOLD`
  (Expansion `HALT`), spawned without waypoints.
- Each sample is one `server_perf` window of 15-30 s. Frame time is 1000 / avg_fps of
  the mean avg_fps of the windows listed.
- The map already had 15 AI (`counts.ai`) before any spawn; their origin was not checked.

## Results

[EXACT][CLAIM-EAI-SERVER-COST-ACTIVE-VS-DORMANT] Observed server frame-time differences
with 24 bots, at matching player positions. Evidence window numbers are in brackets.

| State (24 bots) | With bots | Without bots, same spot | Difference (total / per bot) |
|---|---:|---:|---:|
| `LOOP`, player ~40 m away | ~6.97 ms [6-7] | ~2.55 ms [11-12] | +4.4 ms / ~0.18 ms |
| `LOOP`, player ~3 km away | ~2.05 ms [8-9] | 0.90 ms [10] | +1.15 ms / ~0.05 ms |
| `HOLD`, player ~40 m away | ~2.09 ms [13-14] | ~2.55 ms [11-12] | -0.46 ms / below resolution |

- **The near `LOOP` row is not a consecutive pair.** Its baseline [11-12] was taken later,
  after the teleport to ~3 km, the far windows and the removal of the bots.
- **The far `LOOP` and the `HOLD` rows are consecutive blocks.** The far `LOOP` row
  [8-9 → 10] and the `HOLD` row [11-12 → 13-14] follow each other in the evidence order.
  The single windows closest to each change give smaller gaps: [9 → 10] is +0.75 ms
  and [12 → 13] is -0.18 ms.
- **The `HOLD` overhead is unresolved.** These windows cannot resolve it: the no-bot
  baseline at the starting spot itself moved by ~1.4 ms during the session (window 1
  against [11-12]).

[EXACT][CLAIM-EAI-DORMANT-STATE-OBSERVED] `ai_group_state` snapshots:

- **After windows 6 and 8, the sampled `LOOP` group was walking.** Its leader reported
  `TraversingWaypoints` and the other members `FollowFormation`. Positions changed and the
  waypoint index advanced; the snapshot after window 8 was taken with the player ~3 km away.
- **After window 14, the sampled `HOLD` group was `Dormant`.** All eight members reported
  `Dormant` with `formation_state NONE`, with the player ~40 m away.

Only one group of each behaviour was sampled, and transitions were not observed.

## Reading against the source

Source revision `8f75d554` (see SKILL.md); it was not shown to match the PBOs loaded in
this run.

- **Dormant stops simulation.** Entering `Dormant` calls `DisableSimulation(true)` (PC-5 in
  `eai-fsm-combat.md`).

[EXACT][CLAIM-EAI-DORMANT-GUARD-WAYPOINTS] Two conditions of the `Dormant` entry guard
(`Scripts/4_World/DayZExpansion_AI/Classes/FSM/states/eaistate_dormant.c`):

- **A group with more than one waypoint cannot enter `Dormant`.** The `Dormant` entry guard
  fails when `group.GetWaypoints().Count() > 1` (`eaistate_dormant.c:72`), which is
  consistent with the `LOOP` snapshots.
- **A player in visibility range blocks `Dormant`.** The same guard also fails when
  `m_eAI_PlayersWithinVisibilityDistanceLimit` is not empty (`eaistate_dormant.c:53`).

The `HOLD` snapshot recorded `Dormant` at approximately 40 m. The visibility list and the
loaded Expansion revision were unverified.
- **The far `LOOP` cost may come from the slower update rate.** Far bots drop to a 5x update
  interval only when `s_eAI_FTO >= 2` and no player is in visibility range (PC-2). This run
  did not record those conditions or the effective cadence, so it does not show that this
  is why far `LOOP` groups cost less than near ones.

## What it suggests for design

- **Walking groups showed a cost; the `HOLD` cost is unresolved.** The `LOOP` windows showed
  positive frame-time gaps against their listed baselines. `HOLD` overhead remained
  unresolved. One eight-member `HOLD` group was observed in `Dormant`. The run did not split
  animation, physics, pathfinding and FSM, and did not measure replication.
- **Freezing far groups is the idea to prototype, not a proven saving.** A group with more
  than one waypoint stays out of `Dormant` wherever the players are (guard above).
  `[DESIGN]` The idea, untested:
  - prototype a server-side manager that suspends eligible distant groups;
  - advance their stored route position;
  - restore simulation when a player approaches.

  It must handle the waypoint guard (store the route outside the group while it sleeps).
  Measure total frame time, and verify that each group resumes its route.
- **Headless clients were not part of this run.** In a separate test of public DayZDiag
  1.30.164014 Exp in September, the headless roboclient crashed in all three attempts
  (`CLAIM-DZ130-HEADLESS-CLIENT-CRASH` in
  `skills/dayz-mcp-verify/references/dayz-1-30-mcp-verify.md`). Offloading AI to a client
  was not tested in the November eAI run.
- **The vanilla dummy-bot measurements are not comparable.** That same file measures vanilla
  `Bot` dummies, not eAI, with `-limitFPS=60` and no client, so they cannot be compared
  directly with the table above.

## Limits of this measurement

- **The baseline drifted.** Without bots at the starting spot the server ran at 851 fps at
  the start of the session and at 376-409 fps later; the cause was not identified.
- **Each cell has 1-2 windows.**
- **The run was not isolated.** The client ran on the server host, and one 16-bot window
  coincided with human input on the PC. The 8 → 16 → 24 ramp (749 → 398-510 → 128-449 fps)
  is too noisy for a per-bot slope.
- **There was no combat.** The faction was `Passive` with threat 0. Combat cost and the
  cost of each subsystem were not measured.
- **This is DayZDiag, not a retail `DayZServer_x64` with `-limitFPS`.**
