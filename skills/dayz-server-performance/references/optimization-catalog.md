# Script optimization catalog: summary, tradeoffs and compatibility

Source: the 2026-12-15 optimization council and its consolidated catalog (155 measures) and the
servermod built from it against DayZ 1.30.164.446. All gains are **hypotheses**; nobody has measured
them with players yet. The full 155-row table is local session evidence and is not shipped in this
Pack; this file is the summary needed to choose and risk-assess a measure.

## Size of the catalog

[EXACT][CLAIM-SP-OPT-CATALOG] The consolidated catalog has **155 measures**: **122 script switches**
(**26 on by default**, 96 off by default), **8 config-only measures**, **15 measures discarded by the
owner**, and **10 measures that are not implementable with a controllable script**. Four extra "KD"
notes live outside the table. Counts are from the catalog state after the third compile fix
(2026-12-16, DayZ 1.30.164.446); the measures removed after engine compile errors (K20 and K26 in the
third fix, and the earlier K99, K128, K144, K148) keep their catalog rows marked as not implementable
or removed, so the switch count is 122, not 128. (cross_checked, 2026-12-16, local catalog + retail
JSON key count)

## Families at a glance

| Family | Representative IDs | What they do | Default posture |
|---|---|---|---|
| Mission 30 s pulse, scheduler, logouts, dummies | K01-K06, K08-K16 | Batch or reuse `UpdatePlayersStats`, cache the scheduler census, early-outs for empty logout/dummy lists, batch list emissions | K02, K09, K10, K14 on (claimed identical); the rest off |
| Player periodic systems | K29-K65 | Stamina cooldown arrays, HUD masks, water/heat flags, bleeding, modifiers, immune/contagion pools, symptoms, stomach, zombie orientation, AI vision/noise/movement, injury, zone frame flags, soft skills | Low-risk rewrites on (K29, K32, K35-K38, K48, K50, K55, K57, K60); cadence/state changes off |
| Environment and thermal | K78-K98, K100-K102 | Wet/dry/temperature passes, shadow/roof raycast intervals, wind/temperature caches, universal temperature sources, item temperature | Identical rewrites on (K78, K82, K88, K89, K91, K92, K93); cadence and freeze ideas off |
| Devices, structures, vehicles, items | K109-K112, K143-K157 | Energy manager, chargers, construction/fence checks, flags and decay, vehicle battery/water/health | K112 on; most off; several limited by engine-class rules |
| Triggers, gardens, geysers | K105-K108, K113-K119 | Shared timers, trigger frame suspension, geyser array reuse and delete cleanup | K119 on; trigger suspension off (extension risk) |
| Telemetry and profiler | K19, K130, K134 | Defer own CSV writes, batch rows, reuse profiler arrays | K130 on (only with profiler); K19/K134 off |
| Config-only (8) | K27, K103, K122, K137, K138, K140, K142, K150 | Mission/config values: bunker broadcast off, `WorldWetTempUpdate = 0`, reduced effect areas, restricted areas, sandstorm frequency, underground trigger entries, base/container damage off, `FlagRefreshFrequency` | Mission value kept by default; each is a gameplay/economy decision |

The catalog also assigns each row a `how to measure it` field and a tradeoff/risk; use those columns
when enabling a row. Representative tradeoffs:

- **Cadence changes** (K03, K06, K34, K40, K41, K47, K53, K56, K59, K84, K85, K97, K100, K106,
  K108, K111, K116): lower call counts, but sampling instants and reaction latency move; some affect
  health, temperature, contagion or damage. K06 raises the scheduler batch from 5 to 10 players per
  tick, increasing work per frame while shortening the per-player interval.
- **State/side changes** (K17, K31, K33, K42, K45, K59, K62-K64, K67, K73, K75, K79): may drop
  client sync, change what a client sees, or leave caches stale for a bounded time.
- **Config-heavy** (K103 `WorldWetTempUpdate = 0` high gain with much loot, breaks cold survival;
  K142/K150 change base decay and flag refresh (K158, vehicle decay to 0, was discarded by the
  owner); K122/K140 change zones/triggers): high behavior
  impact, not script micro-optimizations.

## Default-on (26) versus behavior-changing

Default-on (claimed behavior-identical in the catalog): **K02, K09, K10, K14, K29, K32, K35, K36,
K37, K38, K48, K50, K55, K57, K60, K68, K78, K82, K88, K89, K91, K92, K93, K112, K119, K130**. They are
reuse/caching/early-out rewrites with the vanilla result preserved under the stated condition. Even
these keep a compatibility caveat (next section) and must be checked with the mod's functional test.

Of the 96 off switches, 21 are marked behavior-identical in the catalog (K23, K24, K39, K44, K49,
K58, K64, K70, K72, K74, K76, K77, K95, K109, K113, K115, K118, K120, K127, K153, K157) but stay off
for mod compatibility, small cost/benefit in small scenarios, startup-only effect or per-patch
maintenance. The other 75 change cadence, sampling instant, state, side behavior or a gameplay rule.
Enabling any off switch is a feature decision: enable a single switch, measure, run the row's
functional check, and keep a rollback.

## Compatibility risk: overrides that do not call `super`

[EXACT][CLAIM-SP-OPT-COMPAT] When this servermod loads **after** another mod in the `modded class`
chain, the other mod's code runs only if this override calls `super`. The catalog lists **24
default-on switches** whose active paths omit that call in at least one branch. If another mod
extends the same method, disable that switch and restart.

| Area / mod type | Default-on switches that can skip the earlier implementation |
|---|---|
| Mission statistics, exit emote, logout, dummy scheduler | K02, K09, K10, K14 |
| Stamina, HUD, surrender, AI visibility | K29, K32, K60, K57 |
| Medicine, bleeding, contagion, impact logs | K37, K38, K48, K50, K68 |
| Weather, heat, clothing, water contact, thermal sources | K35, K36, K78, K82, K88, K89, K91, K92, K93 |
| Infected orientation, battery charger | K55, K112 |

K119 calls through after removing its callback, and K130 lives inside this servermod's own profiler.
The remaining default-on Ks not in this table keep the vanilla call chain in their active path, but
the chain itself has no guaranteed order: `modded class` order follows `requiredAddons` resolution,
not the `-mod`/`-servermod` string (measured on 1.30; see
`../dayz-mod-workflow/references/dayz-1-30-server-measured.md`). Never assume you are outermost; make
a change order-independent or disable the switch. (cross_checked, 2026-12-15/16, catalog compatibility
table + review)

## Maintenance cost per DayZ patch

The servermod patched roughly 60 vanilla script classes with about 140 method overrides (counted after
the third compile fix). Every DayZ update can change a signature, a method body or a class's
construction (the three rejected engine-class targets and the two private-constructor classes came out
of retail compile attempts, not from the validator). Each patch requires: re-read the changed vanilla
files, re-check each override signature and visibility, recompile all three modules in the actual
engine, re-run the offline validator, and rerun the A/B baseline if a hot path changed. Budget this
cost before shipping; a smaller switch set with fewer overrides is cheaper to maintain.

## Not implementable with a controllable script (10)

- **K12** PluginManager `OnUpdate` dispatch filtering: the API exposes the inherited callback on all
  plugins and does not say which class implements `OnUpdate`; a name list would miss vanilla plugins
  extended by `modded class`.
- **K13** Diagnostic plugin registration: already conditioned on `DIAG_DEVELOPER`; no registry work
  remains in retail.
- **K20, K26** Bunker broadcast handler/scheduler: both are singletons created by their own factory
  with `new`, and their constructors are `private` (`VANILLA/4_world/classes/bunkerbroadcasthandler.c:137,144`
  and `VANILLA/4_world/classes/bunkerbroadcastscheduler.c:30,35`). A `modded class` fails to compile in
  the engine (`Method '...' is private`); see compile pitfalls.
- **K99, K128, K144, K148** Engine-class and private-bank limits: `EntityAI`, `DamageSystem` and
  related engine classes cannot be `modded` (link `dayz-enforce-script-reference` SP-568), and
  `ComponentsBank`/`DamageSystem` state is private or static; the alternatives lost coverage or
  intercepted other events, so the measures were removed.
- **K136** `FeatureTimeAccel`: already excluded from retail dedicated builds by `DIAG_DEVELOPER`; no
  work to govern.
- **K149** Totem flag double `RadiusLifetimeReset`: `RadiusLifetimeReset` is native and idempotence is
  unknown; suppressing one call risks persistence.

## Discarded ideas

Owner discards in the catalog, with the reason recorded in the catalog row:

| ID | Idea | Why discarded |
|---|---|---|
| K18 | GainZ literal: limit `DayZGame.OnUpdate` to N Hz | ~0 % real gain when frame >5 ms; delays timers, queues, `TickScheduler`, actions; inflates RPT average FPS; one user reported 1.30 broke it; council rejected 3/3 |
| K30 | `GetWeightEx` server: stop recalculating every frame | Probably ~0: vanilla already respects dirty state and only forces it with a flag; stale cap risk; not a native call |
| K66 | `CommandHandler`: skip input branches on server | Potentially high if profiler confirms, but high behavior risk (aiming, weapons, water); owner did not take it |
| K98 | Universal temperature sources: skip `Execute` when no players in range | Items next to fires stop evolving away from players; medium risk |
| K102 | Freeze temperature/humidity/decay far from players | Food/fridges stop evolving; medium risk |
| K104 | `FoodDecay = 0` (globals.xml) | Food never rots; medium-high economy effect |
| K121 | Do not create particles/lights/VFX on dedicated | Grok guessed 0 in gameplay; in vanilla probably ~0; no application found |
| K123 | `SoundSetMap.Init()` / music registration on server | Startup and RAM only; mods reading `SoundSetMap` on server risk |
| K131 | Recipes: compatible or delayed cache | Startup only; stale cache hides recipes; medium-high |
| K132 | Object spawners: stagger or trim | Startup only; collision/navigation availability; low-high |
| K133 | Underground triggers: read JSON once and index | Startup only; invalidation when the world changes; medium |
| K135 | Notifiers: do not increase polling | Vanilla already cheap; no application |
| K139 | `disablePersonalLight` | 0 gain; no application |
| K151 | Disable base decay (`disableBaseDecay`) | Avoids evaluating parts short-term, but entities pile up: medium-high long-term cost |
| K158 | Vehicle decay to 0 by family | Eternal scrap; eliminates timers/polls but medium-high economy |

Discarded outside the 155 rows (session decisions 2026-12-13/14):

- **Spacing player `OnTick`** (component 3): 4/4 lanes agreed vanilla already distributes `OnTick`
  across five players per frame and each player computes its own delta; spacing more breaks balance
  (unconsciousness, RNG without delta such as cholera's roll at
  `VANILLA/4_world/classes/playermodifiers/modifiers/diseases/cholera.c:71`, hunger via velocity
  sampling). Removed from v1; at most measure the P95 interval between `OnTick`.
- **Staggered persistence for CE/Hive** (component 6): native C++ with no script API; only the mod's
  own writes can be batched. Promising CE/Hive savings is false.
- **Removing infected without lowering XML quotas** (component 2): CE has no script API to change
  quotas or stop respawn (its retail `CEApi` methods are lifetime, avoidance, export and spawn
  helpers plus read-only globals getters); it respawns deleted infected in a loop if quotas stay;
  lower `globals.xml`,
  `zombie_territories.xml` and `events.xml` first; script only as a layer on top.
- **Distance-based script LOD** (component 4): only the mod's own logic can use it, and distance to
  other players is a bad criterion; demoted to optional.
- **GainZ** (Workshop servermod): same as K18; its option limits a per-tick function to 200/s, which
  only trims a light loop and inflates the RPT average FPS; rejected.
- **Council claims rejected in verification:** `simulatedPlayersBatch` is documented (the assertion
  that it is undocumented is false); `MaxDynamicObjects` was probably invented; the exact FPS API name
  was unverified; `networkObjectBatchEnlargeRadius` does not exist in the executable (see
  [engine limits](engine-limits.md)).

## Honest expected gain

Script-only optimization is a small lever on total server cost. The 2026-12-13 plan and council
estimates were order-of-magnitude guesses, **never measurements**: a hypothesis of **2-10 % frame time**
from script work, with more visible effect on tail frames (the 30 s pulse and periodic spikes) than on
the median. Network/config keys were called the dominant lever (25-50 % estimate, unmeasured) by the
council; config hygiene and reducing entities are likely larger than script micro-rewrites. Do not
quote any of these numbers as measured. Replace them with this server's A/B numbers as they arrive.
