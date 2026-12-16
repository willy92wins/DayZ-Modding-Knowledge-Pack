# Compile pitfalls of a server performance mod

[EXACT][CLAIM-SP-COMPILE-SURVEY] Measured on retail DayZServer **1.30.164.446** (Windows dedicated
server) during four compile attempts of a script-only server performance mod, 2026-12-15/16:
`17:19:52` (engine classes rejected in `3_Game`), `18:13:10` (`4_World` private constructor),
`00:23:27` (5_Mission array-cell post-increment) and `00:43:31` (successful compile + telemetry).
All four validation outputs before the engine run had passed the offline `script_validator.py`
(`status: PASS`, 0 errors, 0 warnings). The three failures are recorded as runtime_verified evidence
of what the retail compiler rejects. (runtime_verified, 2026-12-15/16, 1.30.164.446)

## 1. `modded class` on an engine class

[EXACT][CLAIM-SP-COMPILE-ENGINE-CLASS] A `modded class` declaration on `EntityAI`, `DayZCreatureAI` or
`DamageSystem` failed in `3_Game` on 2026-12-15 17:19:56. The script log shows one `SCRIPT (E)` per
file and then `Can't compile "Game" script module!`:

```text
SCRIPT    (E): @"...": Engine class 'DamageSystem' cannot be modded.
SCRIPT    (E): @"...": Engine class 'DayZCreatureAI' cannot be modded.
SCRIPT    (E): @"...": Engine class 'EntityAI' cannot be modded.
SCRIPT    (E): Can't compile "Game" script module!
```

The rule, alternatives and the validator rule `ES-MODDED-ENGINE-CLASS` are in
`../dayz-enforce-script-reference/SKILL.md` and
`../dayz-enforce-script-reference/references/pitfalls-advanced.md` ("Engine classes that reject modded
class", SP-568, `CLAIM-ENF-MODDED-TARGETS-SP568`). Summary: mod `ItemBase` for items, `ZombieBase` for
infected, `AnimalBase` for animals; wrap static `DamageSystem` calls in your own script. Moving the
same declaration to `4_World` or `5_Mission` gives `Unknown type`, not a fix. This conclusion is
already merged in the Pack; link it instead of re-testing the three class names. (runtime_verified
2026-12-15 retail 1.30.164.446; SP-568 runtime_verified 2026-12-15 DayZDiag 1.30.164.484)

## 2. `modded class` on a class whose own factory calls `new` with a private constructor

[EXACT][CLAIM-SP-COMPILE-PRIVATE-CTOR] `BunkerBroadcastHandler` is a singleton created by its own
factory: `GetInstance()` calls `new BunkerBroadcastHandler()` and its constructor is `private`
(`VANILLA/4_world/classes/bunkerbroadcasthandler.c:134-144`, `new` at `:137`, private constructor at
`:144`). A `modded class BunkerBroadcastHandler` overriding the public `Update(float)` compiled only
up to the engine, which rejected it in `4_World` on 2026-12-15 18:13:16:

```text
SCRIPT    (E): @"...": Method 'BunkerBroadcastHandler' is private
SCRIPT    (E): Can't compile "World" script module!
```

The compiler points at the vanilla file and line `137` (the factory `new`), not at the mod's override.
A second class has the same shape: `BunkerBroadcastScheduler` has a static `GetInstance(handler)`
using `new BunkerBroadcastScheduler(handler)` and a private constructor
(`VANILLA/4_world/classes/bunkerbroadcastscheduler.c:27-35`, `new` at `:30`, private constructor at
`:35`); a modded hook there was removed preventively for the same reason. Publishing a public
constructor in a `modded class` would also allow construction outside the vanilla factory, so the fix
is **not** to modify those two classes: do not hook them; hook another point without duplicating the
mission's own call (`Update` is called from `MissionServer.OnUpdate` at
`VANILLA/5_mission/mission/missionserver.c:125`, and `UpdateBaseEnvTemperature`/rain update share the
same frame). (runtime_verified, 2026-12-15, 1.30.164.446)

## 3. Post-increment on an indexed array cell

[EXACT][CLAIM-SP-COMPILE-POSTINC] The histogram's `m_Counts[bin]++` on a fixed `int[472]` array failed
in `5_Mission` on 2026-12-16 00:23:27 with:

```text
SCRIPT    (E): Operator '++' is not supported on temporary values (TODO)
```

The indexed cell expression is treated as a temporary value for `++`. Rewrite the increment as an
explicit read, add and store:

```text
m_Counts[bin] = m_Counts[bin] + 1;
```

Vanilla uses the same indexed read/add/write shape, for example
`VANILLA/4_world/entities/building/underground/water/land_underground_waterreservoir.c:251,303`.
After the fix, a sweep of 68 scripts over 52 `++`/`--` operators found no other temporary increment;
the other 51 operators remain in the tree. (runtime_verified, 2026-12-16, 1.30.164.446; offline
sweep 2026-12-16)

## 4. One first error per module; the rest is a cascade

[EXACT][CLAIM-SP-COMPILE-CASCADE] In the `BunkerBroadcastHandler` failure the script log contains 26
`SCRIPT (E)` lines: the first names the mod's real problem (private constructor), then 24 lines report
`Bad type 'Param2'`, `Param3`, `Param4`, `Param5`, `Param6`, `Bad type 'map'`, `Bad type 'array'`,
`Bad type 'JsonFileLoader'` and `Can't find class ParamN` at 14 vanilla files (20 `file:line` sites),
and the last line closes `Can't compile "World" script module!`. The 24 later diagnostics point at
vanilla files whose classes are not touched by the mod (each type is declared in
`VANILLA/1_core/param.c:59,88,119,148,179`, `VANILLA/1_core/proto/enscript.c:374,846` or
`VANILLA/3_game/tools/jsonfileloader.c:1`). A control run with a telemetry-only servermod compiled the
2325 vanilla World files with CRC32 `1b285620` and reached Mission. (runtime_verified for the log,
2026-12-15)

The later diagnostics are a cascade of the first error (probable; not individually isolated).
**Read only the first error of each module**, fix it, and recompile; do not chase `Bad type` lines at
vanilla paths. A later `Mission` failure showed the same shape (15 lines, 9 sites in 4 GUI files,
local evidence 2026-12-16).

## 5. After a compile failure DayZServer did not exit on `WM_CLOSE`

[EXACT][CLAIM-SP-COMPILE-NOEXIT] In all three compile-failure runs (2026-12-15 17:19, 2026-12-15
18:13, 2026-12-16 00:23) the server process was still alive 90 s after a verified `WM_CLOSE` was sent
to its window (3/3 `NO_EXIT`). A successful compile run (2026-12-16 00:43, all three modules loaded,
telemetry written) exited in 4.159 s with code `-1` after `WM_CLOSE`, and the RPT ended with
`--- Termination successfully completed ---`. Operational rule: after a boot that fails to compile,
expect graceful close to hang; verify the PID and stop the process explicitly according to the
operator's procedure instead of waiting indefinitely for `WM_CLOSE`. (runtime_verified, 2026-12-15/16,
1.30.164.446)

## 6. The offline validator is not the engine

[EXACT][CLAIM-SP-VALIDATOR-GAP] The offline `script_validator.py` reported PASS (0 errors, 0
warnings) on every one of the three builds that DayZServer 1.30.164.446 then rejected. It did not
catch the private-constructor `modded class` or the array-cell post-increment, and the engine-class
rule only gained `EntityAI`, `DayZCreatureAI` and `DamageSystem` after SP-568 (the SP-568 work was
merged into the validator after these fails). An offline PASS is a structural pre-check, never
permission to declare the mod good: boot the real server, read the first `SCRIPT (E)` per module, and
only then call it compiled. (offline_tested validator PASS; runtime_verified engine rejection,
2026-12-15/16)

## Compile checklist for a server performance mod

1. Run the offline script validator; fix every error/warning.
2. Boot the actual target server build with the mod as `-servermod`, from the installation folder.
3. Read the script log: find the module lines for `Game`, `World` and `Mission`; the first `SCRIPT
   (E)` of each module is the one to fix; ignore the `Bad type` cascade until the first is fixed.
4. Check for these three known groups before a second boot: `modded` on engine classes (SP-568),
   `modded` on a private-constructor/own-factory singleton, and `++`/`--` on an indexed cell.
5. Confirm a clean exit after `WM_CLOSE` (a compile failure hangs in 3/3 observed runs).
