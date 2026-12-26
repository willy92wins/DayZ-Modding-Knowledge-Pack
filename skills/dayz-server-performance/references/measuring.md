# Measuring DayZ server frame time

Target: DayZ 1.30 dedicated server. All API citations are relative to the vanilla scripts root
(`VANILLA`). Dates and evidence levels are given with each finding.

## Hook point and clock

[EXACT][CLAIM-SP-MEASURE-HOOK] The server mission update is
`MissionServer.OnUpdate(float timeslice)` at `VANILLA/5_mission/mission/missionserver.c:108`; the game
loop calls it from `DayZGame.OnUpdate(bool doSim, float timeslice)` at
`VANILLA/3_game/dayzgame.c:3001` -> `:3013` before ticking the GAMEPLAY queues at `:3079-3084`.
(source_verified, 2026-12-16, 1.30 files read locally)

[EXACT][CLAIM-SP-MEASURE-TICKTIME] `GetTickTime()` is declared as `proto native float GetTickTime();`
at `VANILLA/3_game/global/game.c:914`, with the doc comment "Returns current time from start of the
game ... time in seconds" at `:911-913`. Take the delta between two consecutive `OnUpdate` calls and
multiply by 1000 for milliseconds. (source_verified, 2026-12-16)

[EXACT][CLAIM-SP-TIMESLICE-ROUND] Measured on a retail dedicated DayZServer 1.30.164.446 with the
telemetry mod (2026-12-15 and 2026-12-16, empty server): the `timeslice` argument arrives with
whole-millisecond steps. In one recorded window (row 1) `slice_p95 = 1 ms` and `slice_max = 300 ms`
while the `GetTickTime()` delta in that same row was fractional (`wall_p95 = 0.999451 ms`,
`wall_max = 615.002 ms`).
Treat `timeslice` as a rounded cross-check and use the `GetTickTime()` delta as the frame-time metric.
(runtime_verified, 2026-12-15/16, 1.30.164.446; this is a measured property of that build, not a
source contract)

Caveat from the catalog: a clock that reports several zeros in a row also limits the wall delta
resolution; do not read sub-resolution differences as a trend.

## Idle baseline

[EXACT][CLAIM-SP-IDLE-FPS] An idle retail 1.30.164.446 server runs at roughly 5600-7600 FPS.
Recorded 60 s windows with 0 players in the successful run gave `fps_avg` 5665.12, 6273.95 and
6477.17; an earlier telemetry run gave 6569.18, 7408.72 and 7606.85. A server with no players is
therefore not evidence about script cost at 100 or 200 players: use it only to validate that the
telemetry starts, writes rows and closes cleanly. (runtime_verified, 2026-12-15/16, 1.30.164.446)

## Metrics and fixed histogram (`[DESIGN]`)

Telemetry that was built and ran in retail but whose window values were only read on an empty server:

- **Metric set:** `frames`, `fps_avg`, `wall_p50_ms`, `wall_p95_ms`, `wall_p99_ms`, `wall_max_ms`,
  `slice_p50_ms`, `slice_p95_ms`, `slice_p99_ms`, `slice_max_ms`, `frames_over_50ms`,
  `frames_over_100ms`, `players_now`, `players_max_window`, `uptime_s`, `utc`, `config_active`,
  `rows_lost`. One row per completed 60 s window, written as CSV under `$profile:`.
- **Fixed histogram instead of sorting:** collect one sample per frame into `int counts[472]`; no
  per-frame allocation and no sort at window close. Buckets: one bucket for zero; 0.1 ms steps up to
  10 ms; 1 ms steps up to 200 ms; 10 ms steps up to 2000 ms; overflow bucket. A percentile returns the
  inclusive upper bound of its bucket, and if the rank falls into the overflow bucket, report the
  observed maximum. Keep the true maximum and the slow-frame counters from the real sample.
- **Why:** sorting N frames at window close costs O(N log N) and allocates; at several thousand frames
  per second that work lands in the very frames you are measuring. A fixed histogram is O(1) per
  sample and costs 472 ints.
- **Slow frames:** count `> 50 ms` and `> 100 ms` using the real wall delta, not the bucket bound.
- **Occupancy:** record `players_now` at the window close and the max seen during the window; the CSV
  is only interpretable together with the player count and `frames`.
- **Label:** `config_active` names the servermod switches active for that run (for example
  `v1+T+K29`). Mission/config changes and mod-list changes must be recorded externally with the file
  name, its hash and the variant; the CSV label only describes the servermod.
- **Cost of the instrument:** one `GetTickTime()` call and a few integer operations per frame. Measure
  the overhead with a baseline run when in doubt; the empty-server run exists to check mechanics, not
  performance.

## UTC date pitfall

[EXACT][CLAIM-SP-UTC-DATE] The first telemetry build wrote `utc = 58-12-15T13:58:58Z` and the file
name `telemetry_151215.csv` on 2026-12-15 (wrong year). That broken build already called
`GetYearMonthDayUTC` and `GetHourMinuteSecondUTC` (`VANILLA/1_core/proto/ensystem.c:100` and `:76`)
but declared the `out` variables comma-separated on one line (`int h, mi, s, y, mo, d;`) and
formatted with `string.Format`. The fix that ran correctly in retail kept the same two `proto`
calls and changed four things: declare each `out` variable on its own line with a distinct name;
convert each field to a string separately with `ToStringLen(4)`/`ToStringLen(2)` and concatenate
with `+` instead of `string.Format`; reject an out-of-range year (`2000..9999`); and re-read the
date and time when the date changes across midnight. The engine-side root cause is only a
hypothesis (aliasing of comma-separated `out` declarations in one statement), not isolated. The
corrected retail run, on 2026-12-16 local time (UTC+01:00), wrote `2026-12-15T23:45:06Z` and the
file name `telemetry_20261215.csv`: the UTC date can be the previous/next day relative to the
server's local date. (runtime_verified 2026-12-15/16, 1.30.164.446; root-cause hypothesis)

Do not use the world date (`World.GetDate`, `VANILLA/3_game/global/world.c:28`) for telemetry stamps:
that is the in-game calendar, not the system UTC clock.

## EnProfiler

[EXACT][CLAIM-SP-ENPROFILER] `VANILLA/1_core/proto/enprofiler.c:3` states: "Only available on
developer and diag builds". Retail server use therefore must be treated as **unavailable**: call it
defensively, verify with `EnProfiler.IsEnabledC()` after `Enable` (`:152-155`, `Enable` at `:103`), and
write an explicit `UNAVAILABLE` result instead of silently reporting zeroes. Profile with DayZDiag in
server mode under a reproducible load. (source_verified for the warning and API, 2026-12-16; retail
availability not measured)

API surface (`VANILLA/1_core/proto/enprofiler.c`, 1.30):

| Call | Line | Purpose |
|---|---|---|
| `Enable(bool enable, bool immediate = false, bool sessionReset = true)` | `:103` | Enable/disable profiling; `immediate` applies now instead of next frame |
| `IsEnabled()` / `IsEnabledC()` | `:114` / `:152` | Current flags / actually profiling inside script context |
| `SortData()` | `:172` | Fill sorted data now (normally sorted at frame end) |
| `SetModule(EnProfilerModule module, bool sessionReset = true)` | `:333` | Choose CORE/GAMELIB/GAME/WORLD/MISSION/MISSION_CUSTOM |
| `GetTimePerFunc(out array<ref EnProfilerTimeFuncPair>, int count)` | `:610` | Top functions by time (`Param2<float, string>`, typedefs `:55-59`) |
| `GetCountPerFunc(out array<ref EnProfilerCountFuncPair>, int count)` | `:622` | Top functions by call count |
| `GetTimePerClass(out array<ref EnProfilerTimeClassPair>, int count)` | `:574` | Top classes by time |
| `GetAllocationsPerClass(out array<ref EnProfilerCountClassPair>, int count)` | `:586` | Top classes by allocations |
| `Dump()` | `:484` | Print sorted data to the script log |

Other API facts from the same header: `EnProfilerFlags` has only `NONE`, `RESET`, `RECURSIVE`, `ALL`
(`:8-18`); `proto` methods are not tracked individually but contribute to the calling script method's
total (`:70` comment); sampling has a cost, so sample in short windows (for example 30 s every 300 s)
and keep the same profiler settings in both A and B runs. The full usage notes and the DIAG UI limits
are in `../dayz-enforce-script-reference/references/timers-performance.md`.

### Reading `GetTimePerFunc` results

- **A function missing from the top N is not a saving.** In two DayZDiag 1.30.164.484 captures, script
  methods that a mod replaces without calling `super` were missing from the list while a child they
  call stayed in it: `PlayerBase::OnScheduledTick` was missing with `Environment::Update` at
  95.1 ms/s, and `StaminaHandler::Update` with `ProcessStaminaChanges` at 11.0 ms/s. Why the engine
  omits them is unknown. Compare a parent or child that neither variant replaces. (runtime_observed,
  2026-12-21)
- **Times are inclusive.** In the same capture `PlayerBase::OnTick` (105.0 ms/s) contained
  `OnScheduledTick` (104.8), which contained `Environment::Update` (101.0). Do not add nested rows. The
  difference between a parent and its largest child bounds what a switch on the rest can save.
- **Sampling slows the server**, so keep `EnProfiler` windows out of FPS and percentile comparisons: one
  30 s sample ran at about 24 FPS.

## Minimal telemetry checklist

1. Add one `modded class MissionServer` in `5_Mission`; override `OnUpdate(float timeslice)`, call
   `super.OnUpdate(timeslice)` first or last consistently, and keep the hook cheap.
2. On the first call record the start time and last tick; on every call compute `(now - last) * 1000`.
3. Observe the wall histogram, the slice histogram, the slow-frame counters and peak players.
4. Every 60 s of wall time close the window, write one CSV row, clear the histograms and reset the
   window peak.
5. Validate the empty-server run: boot compiles the module, the CSV has a header and at least three
   rows, UTC date is correct, and the process exits cleanly on `WM_CLOSE`.
