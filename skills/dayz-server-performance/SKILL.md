---
name: dayz-server-performance
description: "Use when: DayZ dedicated server performance, frame time, server FPS, p95/p99 latency, EnProfiler, maxPlayers 127, 200-player server, infected frozen or upright after death on a server up for many hours, -limitFPS, script optimization servermod, A/B measurement, compile errors from a server perf mod. Covers measurement, 1.30 engine limits, vanilla script hot spots, optimization tradeoffs and compatibility, discarded ideas, compile pitfalls and a fair A/B. Not mod implementation or debugging: dayz-mod-workflow; not Enforce syntax: dayz-enforce-script-reference; not local server launch: dayz-test-ingame; not PBO packaging: dayz-pbo-build; not persistence: dayz-persistence."
---

# DayZ Server Performance (1.30)

Scope: **one dedicated server**, many players (goal around 200, no sharding). This skill covers how to
measure server script performance, the engine limits found in 1.30, which script-level optimizations
exist and what they cost, what was discarded and why, the compile pitfalls of a server performance mod,
and how to run a fair A/B.

Every fact below carries an evidence level and a date: `runtime_verified`, `source_verified`,
`offline_tested`, `cross_checked`, `historical` or `unverified`. Vanilla citations are relative to the
scripts root and written `VANILLA/<path>:<line>`. One-off measurements are evidence for the build named,
not a promise about other builds.

## Ground rules

1. **Measure frame time in milliseconds, not the RPT "Average server FPS".** Use the delta of
   `GetTickTime()` as the main metric. Percentiles P50/P95/P99 and the count of frames over 50 ms and
   100 ms show the tail; an average hides it.
   - An idle 1.30 retail server runs at roughly **5600-7600 frames per second** (runtime_verified
     2026-12-15/16). Idle numbers prove nothing about a populated server.
2. **Script-only changes cannot touch the engine's own work.** Physics, navmesh, infected AI,
   replication transport and C++ CE/Hive persistence are outside script. A servermod can only change
   the script callbacks it can reach, and the config values the server reads.
3. **Read the engine limits before planning capacity.** Unmodified 1.30 Windows (423/446) and Linux
   (446) servers silently clamp `maxPlayers` to **127**; A2S advertises 127 and the RPT prints no line
   (runtime_verified 2026-12-13/14). Fixed 128-entry arrays also exist in the engine (static analysis
   2026-12-14). See [engine limits](references/engine-limits.md).
4. **A script optimization is a behavior change until proven otherwise.** Some rewrites are claimed
   behavior-identical; most change timing, sampling instants or state. Only defaults that were reviewed
   as identical ship on by default, and overrides that skip `super` can drop another mod's extension.
5. **Compile in the engine before declaring a servermod good.** The offline script validator passed
   all three builds that DayZServer 1.30.164.446 then rejected (runtime_verified 2026-12-15/16). See
   [compile pitfalls](references/compile-pitfalls.md).

## Working procedure

1. **Install telemetry first.** Add a `modded MissionServer.OnUpdate(float timeslice)` hook that
   records the `GetTickTime()` delta per frame into a fixed histogram and writes 60 s windows to CSV:
   players now and max per window, P50/P95/P99/max, frames over 50/100 ms, plus the `timeslice`
   percentiles as a cross-check. Design and verified APIs: [measuring](references/measuring.md).
2. **Profile the script before choosing a target.** Use `EnProfiler` on a diag build. `enprofiler.c`
   states it is only available on developer/diag builds, so on a retail server expect it to be
   unavailable and detect that explicitly (`IsEnabledC()` after `Enable`). Details and API list:
   [measuring](references/measuring.md).
3. **Check the engine limits** for the build and platform: `maxPlayers`, the 128-entry arrays, and the
   config keys that exist in the binary. Existence of a string is not a guarantee of its meaning.
   [engine-limits](references/engine-limits.md).
4. **Read the vanilla hot spots** that scale with players: the 30 s `UpdatePlayersStats` pulse, the
   per-frame `TickScheduler` with its `GetPlayerList` call, the `OnUpdate` chain, `SendPlayerList` on
   connect, and native CE/Hive persistence. [vanilla hot spots](references/vanilla-hotspots.md).
5. **Pick measures from the catalog by family and risk.** Start with config levers (the dominant
   network/config lever according to the council, unmeasured) and with behavior-identical default-on
   rewrites; enable behavior-changing measures one at a time. Check the `super` compatibility table
   before shipping a build next to other mods. [optimization catalog](references/optimization-catalog.md).
6. **Compile in the engine and read only the first error per module.** Link the Enforce reference for
   `modded class` rules. [compile pitfalls](references/compile-pitfalls.md).
7. **Run a fair A/B.** Same server and mission, same player-count bins, all switches off vs defaults,
   compare P95/P99 per player bin, then enable off-by-default measures one at a time.
   [A/B method](references/ab-method.md).

## Facts to remember

| Topic | Finding | Evidence |
|---|---|---|
| Main metric | `GetTickTime()` delta in ms; P50/P95/P99/max; frames >50/>100 ms | source_verified API (`VANILLA/3_game/global/game.c:914`); runtime_verified 2026-12-15/16 |
| `timeslice` | Arrives rounded to whole milliseconds; keep it as a cross-check, not the main metric | runtime_verified 2026-12-15/16 |
| UTC pitfall | First build wrote year `58` using the same `GetYearMonthDayUTC`/`GetHourMinuteSecondUTC` but with comma-declared `out` vars and `string.Format`; fix: one var per line, per-field `ToStringLen`, `+`, range guard, midnight re-read. Local date can be the next day | runtime_verified 2026-12-15/16; `VANILLA/1_core/proto/ensystem.c:76,100` |
| `EnProfiler` | Developer/diag builds only; retail expects unavailable; profile with DayZDiag | source_verified `VANILLA/1_core/proto/enprofiler.c:3`; availability not tested in retail |
| `maxPlayers` | Silently clamped to 127 on 1.30.164.423 and .446 (Windows) and Linux 446; A2S max=127; no RPT line | runtime_verified 2026-12-13/14 |
| 128-entry arrays | Fixed 128 arrays in NetworkServer::GetPlayers, CE Avoidance and AI tick (disassembly); 129th player not tested | cross_checked 2026-12-14; consequence unverified |
| 200/200 server | One public 1.30 server advertised 200/200 and was reported above 127 players in game (128 exact still fits the 128-entry arrays); cause unknown | unverified 2026-12-13/14 |
| Frame counter | Signed 32-bit, +1 per frame. After 2^31 frames (20 h at 30,000 FPS, 99 h at 6,000) new infected, animals and doors are not simulated. Cap with `-limitFPS=200` or restart earlier: [engine limits](references/engine-limits.md#the-frame-counter-overflows-and-new-entities-are-not-simulated) | runtime_verified 2026-12-22 on 1.30.164.484 |
| Script gain | Script-only; **not measured with players**; hypothesis 2-10 % frame time, more on tails | local council catalog 2026-12-15; unverified |
| Compile order | Engine rejects `modded` on `EntityAI`, `DayZCreatureAI`, `DamageSystem`; private-constructor classes; array-cell `++` | runtime_verified 2026-12-15/16 on 1.30.164.446 |

## What was discarded (short list)

- **Spacing player `OnTick`** (component 3): vanilla already spreads `OnTick` over five players per
  frame and each player gets its own delta; spacing further breaks balance (unconsciousness, RNG
  without delta, hunger velocity sampling). At most measure the P95 of the tick interval.
- **Staggered CE/Hive persistence**: implemented in native C++ with no script API; only the mod's own
  I/O can be staggered.
- **GainZ-style `DayZGame.OnUpdate` Hz limiter**: 0 % gain when the frame already lasts more than 5 ms;
  only trims the light loop and inflates the RPT average FPS. Rejected 3/3 by the council.
- **Wiping infected without lowering XML quotas**: CE respawns them in a loop; lower the mission
  config (`globals.xml`, `zombie_territories.xml`, `events.xml`) first.
- **Distance LOD for arbitrary entities**: only the mod's own logic can use it, and distance to other
  players is a poor criterion.
- Fifteen catalog rows were discarded by the owner (K18, K121, K123, K135, K139, K30, K131-133, K66,
  K102, K98, K104, K151, K158); reasons per row in
  [optimization catalog](references/optimization-catalog.md#discarded-ideas).

## References

| File | Open when |
|---|---|
| [measuring.md](references/measuring.md) | Designing telemetry, histogram buckets, CSV columns, UTC date, EnProfiler |
| [engine-limits.md](references/engine-limits.md) | Infected or doors frozen after a long uptime, `maxPlayers` clamp, 128-entry arrays, cfg strings in the exe, open 200/200 question |
| [vanilla-hotspots.md](references/vanilla-hotspots.md) | Choosing script targets with `VANILLA` path:line evidence |
| [optimization-catalog.md](references/optimization-catalog.md) | Catalog by family, default-on vs behavior-changing, `super` compatibility, not-implementable, discarded |
| [compile-pitfalls.md](references/compile-pitfalls.md) | Engine compile failures found while building a server perf mod |
| [ab-method.md](references/ab-method.md) | Running the A/B, player-count bins, labels, reporting |

## Related Pack content

- [dayz-enforce-script-reference](../dayz-enforce-script-reference/SKILL.md): Enforce syntax, `modded`
  class rules and the SP-568 engine-class table
  ([pitfalls-advanced.md](../dayz-enforce-script-reference/references/pitfalls-advanced.md)); EnProfiler
  usage is also summarized in
  [timers-performance.md](../dayz-enforce-script-reference/references/timers-performance.md).
- [dayz-mod-workflow](../dayz-mod-workflow/SKILL.md): implementation protocol, offline gates, and the
  measured 1.30 server facts in
  [dayz-1-30-server-measured.md](../dayz-mod-workflow/references/dayz-1-30-server-measured.md).
- [dayz-test-ingame](../dayz-test-ingame/SKILL.md): starting and checking a local server; its capacity
  check records the same 127 advertised slots (SP-565 / `CLAIM-QUEUE-488-DAYZ-TEST-INGAME`).
- [dayz-persistence](../dayz-persistence/SKILL.md): persistence contracts before changing any save or
  storage path.
- [dayz-pbo-build](../dayz-pbo-build/SKILL.md): building and packaging the servermod.

## Limits of this skill

- No A/B with real players has been run yet: all gains are hypotheses from a 2026-12-15 council and a
  local catalog. Do not present them as measurements.
- `EnProfiler` was wired opt-in in a test mod but not compiled in retail; its retail behavior is
  expected unavailable, not measured here.
- The 128-entry array analysis is static disassembly (Linux and Windows 1.30.164.446); the 129th-player
  failure is a deduction, not a dynamic test.
- The public 200/200 server observation is unverified and its cause is unknown.
