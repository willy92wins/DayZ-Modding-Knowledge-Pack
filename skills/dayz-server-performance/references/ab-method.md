# Fair A/B method for a server performance mod

[DESIGN] The protocol below is a proposal built from the catalog's "how to measure a switch" section
and the servermod README; no A/B with players has been executed yet on DayZ 1.30.

## Question the A/B answers

One question per run: **does switch Kxx reduce frame time (especially P95/P99) for a given player
population without changing behavior?** A result on an empty server answers only whether the telemetry
and CSV mechanics work; it is not a performance result (an idle 1.30 server already runs at
5600-7600 FPS).

## Setup

- **Same server and same baseline.** Same machine, same DayZServer build, same map and mission, same
  mod list, same player count bin, same weather/event state and same persistence copy. Use a copy of
  the mission when the test changes mission/CE files; record the file, its hash and the variant
  externally (the CSV label only names the servermod switches).
- **Pass A (reference):** the servermod installed with **all optimization switches off**: the
  minimal JSON `{"Schema":1,"Enabled":true,"Optimizations":true,"Telemetry":true,"Profiler":false}`
  omits every `K` key, so all stay off and the telemetry label is `v1+T`. The telemetry remains on in
  both passes.
- **Pass B (defaults):** the servermod with its default switches (the 26 default-on set), everything
  else unchanged. This is the main comparison: **all switches off vs defaults**.
- **Then one switch at a time:** for an off-by-default measure, run A and B with the same baseline and
  only that one K enabled (`config_active` changes from `v1+T` to `v1+T+Kxx`). Adding `"Kxx": true`
  only takes effect with `"Optimizations": true`; with `"Optimizations": false` every `K` key is
  ignored (only Telemetry/Profiler are kept), so an A/B from that JSON would compare `v1+T` with
  `v1+T`. Do not enable several new measures in one pass.
- **Alternate the order** (A, B, then B, A) and keep the warm-up identical (first 60 s after mission
  load can include warm-up; discard or align it). Take enough 60 s windows to include the event being
  measured (30 s statistics pulse, corpse sweep, join wave, base activity).
- **Populate the scenario.** Bases, vehicles, inventory, infected, zones and specific events do not
  exist on an empty map; populate the scenario that exercises the code path. If the scenario does not
  reach the path, or the change fits inside the histogram bucket resolution, the result is
  **inconclusive**.
- **A bench without real players does not exercise per-player switches.** `PlayerBase::OnScheduledTick`
  returns at once unless the player is selected (`VANILLA/4_world/entities/manbase/playerbase.c:3012`),
  so script-spawned `PlayerBase` bots need `OnSelectPlayer()` and an `OnTick()` cadence of five per
  frame. Bots without identity still exercise neither networking nor HUD RPCs.
- **Do not pack the load around the bots.** `Environment::GatherTemperatureSources` scans a box of 20 m
  around each player (`VANILLA/3_game/constants.c:833`). With 16,000 infected inside a 100 m radius it
  checked about 830 entities per query and took 62 % of `OnTick`: a bench artifact, not a hot spot.
- **Measure the noise first.** Three identical 10 min retail runs per variant differed by up to 4.5 ms
  per frame on a laptop, more than any variant differed from the baseline. Compare ms per frame, not
  FPS, and check that a gain fits inside the cost of the functions the switch touches.
- **Profiler runs:** when using `EnProfiler`, enable the diag profiler in both passes with identical
  settings and window length (for example 30 s every 300 s), and remember `EnProfiler` is a
  developer/diag-only facility. Compare profiler output on diag separately; do not mix a diag profile
  cost into retail frame times.

## Player-count bins

Group windows by load, not only by time: bin by `players_max_window` (for example 0, 1-32, 33-64,
65-96, 97-127; extend to 128+ only where the server supports it). Within one bin compare:

- `wall_p95_ms`, `wall_p99_ms`, and `wall_max_ms` (the tails are where script spikes show);
- `frames_over_50ms` and `frames_over_100ms` normalized by `frames` in the window;
- `frames` and `players_max_window` to interpret every window; a window with fewer frames or a
  different peak player count is a different condition.

Do not compare an average alone, and do not use the RPT "Average server FPS" as the metric. The
telemetry's `slice_*` columns are a cross-check of the rounded `timeslice`, not the primary metric.

## Reporting

For each switch and each player-count bin report: baseline value, candidate value, number of windows,
player range, event exercised, and the functional check result from the row's "how to measure it"
column (for example, did drinking, damage, fever, vehicles or items still behave as vanilla). Keep
the raw CSV rows and the JSON profile used; a label in `config_active` without the matching profile and
PBO hash is not reproducible.

## Stop and rollback

- If the scenario does not exercise the path or the effect is below resolution: report **inconclusive**,
  do not claim a gain.
- If a functional check fails, disable that K, record the failure, and do not ship it.
- Rollback of one switch: edit `dzperf.json` to `false` and restart; rollback of the whole mod: remove
  `@DZPerf` from `-servermod` and restore the previous PBO (keep a copy of `dzperf.json`). A previous
  profile retains values for removed keys; see the servermod README for that cleanup.
- Do not turn reduced call counts or a lower `EnProfiler` time into a claim of higher player FPS
  without the frame-time A/B.
