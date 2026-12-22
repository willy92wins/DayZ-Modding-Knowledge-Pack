# DayZ 1.30 engine limits for a high-population server

Measured on DayZ 1.30.164.423 and 1.30.164.446 (Windows) and the Linux dedicated server (app 223350,
build 27117878, 1.30.164.446) on 2026-12-13 and 2026-12-14. Local evidence is the `fase0a` runs of
that session; dates and levels are stated per finding. The frame counter section is from 1.30.164.484.

## `maxPlayers` is silently clamped to 127

[EXACT][CLAIM-SP-MAXPLAYERS-CLAMP] A vanilla dedicated server launcher with `maxPlayers` set to 250,
200 or 128 advertised **127** through A2S every time, on both platforms and both Windows builds:

| Build / platform | Configured `maxPlayers` | A2S `players` / `max` | Notes |
|---|---|---|---|
| Windows 1.30.164.423 | 250, 200, 128 | 0 / 127 each, two reads per boot | A2S hostname echoed the per-run name, so the cfg was loaded |
| Windows 1.30.164.446 | 250, 200, 128 | 0 / 127 each, two reads per boot | No RPT line mentions `maxPlayers` or `127` for players |
| Linux 1.30.164.446 build 27117878 | 250, 200, 128 | 0 / 127 each, two reads per boot | No RPT line either |

The clamp is silent: no RPT line warns that the configured value was reduced. The same observation is
recorded in the Pack under `dayz-test-ingame` (SP-565 / `CLAIM-QUEUE-488-DAYZ-TEST-INGAME`); do not
duplicate it in new checks, link there. (runtime_verified, 2026-12-13/14)

**What the 127 does not mean:** the engine and network were reported to hold more than 127 peers on
one public 1.30 server (see the open question below). Do not plan a vanilla 1.30 server above 127
without resolving that first.

## Binary analysis: the fixed clamp and 128-entry arrays

[EXACT][CLAIM-SP-MAXPLAYERS-STATIC] Static disassembly of the Linux dedicated server (build 27117878)
located the config loader for `maxPlayers`: default `64`, read the cfg value, compare with `0x7f`,
and if greater store `0x7f` (`cmp eax,0x7f; jle ...; mov DWORD PTR [rbx+0x708],0x7f`) with no branch
that bypasses it. The exact byte pattern was found once at file offset `0xaacaca`
(`83 f8 7f 7e 0a c7 83 08 07 00 00 7f 00 00 00`). The Windows executable is MSVC-built, so that
Linux byte pattern does not match there, but the Windows clamp of `DayZServer_x64.exe`
1.30.164.446 was also located in code: VA `0x1408529b1` compares `[r14+0x7a0]` with `0x7f` and
falls through to the store of `0x7f` at `0x1408529bb`
(`41 83 be a0 07 00 00 7f 7e 0b 41 c7 86 a0 07 00 00 7f 00 00 00`).
(cross_checked, 2026-12-14; session disassembly of the Linux ELF and Windows PE plus the runtime A2S
behavior above)

The same disassembly and matching Windows patterns (`cmp eax,0x80; jbe ...; xor ecx,ecx; call`
shapes) located fixed **128-entry arrays** in several engine paths: `NetworkServer::GetPlayers`
writes players into a `StaticArray<...,128>` and at entry 129 executes `memmove(NULL, ...)`; the CE
`[CE][Avoidance]` `AddPlayer` path stores the dpid in a fixed array of 128 (`cmp r14d,0x80; ja ...`
then `memmove(NULL, ...)`); the AI tick has the same `cmp ...,0x80` pattern and two more
`StaticArray<128>` uses. A council lane counted eight callers of `GetPlayers`/`GetPlayerList`; that
caller list was not verified one by one. Consequences for the 129th player (crash at connect or in
the AI tick) are a **deduction from the code**, not a dynamic test: no test with 129 clients was run.
(cross_checked for the bytes, 2026-12-14; consequence unverified)

## The open 200/200 question (unverified)

[EXACT][CLAIM-SP-200-OPEN] One public 1.30.164.446 community server was observed in A2S at
`players=200, max=200` on 2026-12-13 and later reported by a player inside it as having more than
127 connected players (128 exact entries still fit the 128-entry arrays; 129 and above is where
those static arrays fail). Earlier tracker reads of the same community network with 1.29 showed
`/121`. The server's public web page reportedly showed 210/210 with a queue. What gives it more than
127 is unknown: hypotheses were (a) a special/partner build or agreement, (b) a platform difference,
(c) an undocumented cfg or startup parameter, (d) a byte-patched binary or equivalent hook, (e) an
A2S proxy inflating the count. (b) was refuted by the Linux 446 test; (e) was refuted by in-game
observation; the EULA of the server and BattlEye prohibit modifying/reverse-engineering the binary,
so binary patching is a rules risk and not mod work. (unverified, 2026-12-13/14; use only as an open
question, never as a capacity guarantee)

## Config strings present in the 1.30.164.446 executable

[EXACT][CLAIM-SP-CFG-STRINGS] Byte search of `DayZServer_x64.exe` 1.30.164.446 found these strings:
`maxPlayers`, `simulatedPlayersBatch`, `multithreadedReplication`, `loginQueueConcurrentPlayers`,
`loginQueueMaxPlayers`, `networkRangeClose`, `networkRangeNear`, `networkRangeFar`,
`networkRangeDistantEffect`, `networkObjectBatchSend`, `networkObjectBatchCompute`,
`networkObjectBatchSendCreate`, `networkObjectBatchSendDelete`,
`networkObjectBatchBandwidthLimit`, `networkObjectBatchEnforceBandwidthLimits`,
`networkObjectBatchUseEstimatedBandwidth`, `networkObjectBatchUseDynamicMaximumBandwidth`,
`networkObjectBatchLogSlow`. The string `networkObjectBatchEnlargeRadius` (cited by one council lane)
does **not** exist in the executable. (cross_checked, 2026-12-13, Windows 1.30.164.446; the Linux
binary was not swept for every one of these names)

**Existence is not semantics.** Finding a string in the executable proves only that the name exists;
it does not prove what reads it, its default, its range, its effect or whether it is accepted in
`serverDZ.cfg`. The official wiki documents `simulatedPlayersBatch` and `multithreadedReplication = 1`
as server config keys (cross_checked, session read 2026-12-13), but their defaults and measured effect
remain unverified. The council estimated a 25-50 % network saving from network config keys; that is
an unmeasured hypothesis, and this skill does not state a default value or a guarantee for any of the
keys. Treat each as an A/B candidate on its own.

## The frame counter overflows, and new entities are not simulated

[EXACT][CLAIM-SP-FRAME-COUNTER] The engine counts frames in one signed 32-bit integer. Past
2,147,483,647 it turns negative, and entities created from then on are not simulated. Entities that
already existed keep working. It is an engine fault, not a mod fault: it was reproduced on DayZDiag
with no mod but the dayz-mcp bridge. (runtime_verified, 2026-12-22, 1.30.164.484)

What it looks like, many hours into one uptime:

- New infected stand still and do not react. When killed, they stay upright: health reaches 0, but the
  death animation never starts. New animals are not simulated either.
- Doors desync. The client shows the door open, while on the server its phase stays at 0 and a ray
  through the doorway still hits it.
- A restart clears it, until the counter gets there again. Left alone, it should clear when the counter
  climbs back to 0, which takes as long again (read in the code, not waited for).

**Why.** In `DayZServer_x64.exe` 1.30.164.484, VA `0x1405f6cd2` adds 1 to the counter at `0x1417462c0`
every frame. An entity is born with "last checked frame" = -1 (`0x1409a0294`) and its simulate flag at
0. The engine recomputes that flag only if `last < counter`, a signed compare (`0x1409abf5e`). With a
negative counter that is never true, so the flag stays at 0.

**When.** Hours to overflow = 2,147,483,647 / FPS / 3600. A fast, nearly empty server gets there first:

| Server FPS | Time to overflow |
|---|---|
| 30,000 | 20 h |
| 20,000 | 30 h |
| 12,000 | 50 h |
| 6,000 | 99 h |
| 200 (capped) | 124 days |
| 60 (capped) | 414 days |

**Seen on a live retail server** (process memory, read only): 27.3 h up, no FPS cap, 20,587 frames/s,
counter at -1,533,044,387. All 58 entities born before the overflow were being simulated, and none of
the 457 born after it. Two servers with the same build, 2.3 h up, had no stuck entity.

**Check this before blaming a mod.** If infected freeze on a server that has been up for about 18 h or
more without `-limitFPS`, suspect the counter first. "It started after the last mod update" fits it
too: an update can simply be followed by the first long uptime.

**Fix.** Start the server with `-limitFPS=200`, or restart it well before the time in the table.

- The switch is case-insensitive. It sets a ceiling that the main loop enforces with `Sleep`. An
  overshoot of `Sleep` only lowers the rate, so it never brings the overflow closer.
- On DayZDiag, `-limitFPS=60` averaged 60.0 FPS in an earlier run (`dayz-test-ingame`,
  [Measuring server load](../../dayz-test-ingame/references/dayz-1-30-test-ingame.md#measuring-server-load)).
  A cap of 60 written to the same engine field held the counter at 59.9 steps per second. Infected
  spawned under it moved, and one that was killed fell.
- The limiter code is identical in DayZDiag and in the retail executable. A copy of it held 200.0 FPS
  on the live server's Windows.
- Not tested: a retail server started with the switch, and an uptime of several days under the cap.
- The local reproduction wrote the counter in a private DayZDiag process. Do not do that to a live
  server: the cap is enough, and changing the server's memory is against its rules (see above).

## Capacity planning consequences

- An unmodified 1.30.164.446 server (Windows or Linux) advertises and accepts at most **127**
  `maxPlayers`. Do not promise 200 seats from cfg alone.
- Even if the clamp were bypassed, fixed 128-entry arrays in three engine subsystems would need to be
  addressed, and that is outside a script mod.
- Script-level work can still reduce per-frame script cost at the population the server supports.
  Measure P95/P99 by player-count bin and keep expectations to the script share of frame time.
