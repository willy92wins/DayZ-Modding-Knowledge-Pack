# Script network limits (DayZDiag 1.30.164289.70)

Runtime measurements from a local DayZ diag client/server pair. No reverse engineering was used. The numbers describe the tested string payloads on this executable, not wire bytes or universal engine limits. The probe is `@NetProbe`; the full evidence and raw log names are in the vault note `VAULT/AI/20_Knowledge/dayz-script-network-limits-probe.md`.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.
The `source_verified` paragraphs below are its scripts, not measurements.

## ScriptRPC string payload

A repeated ASCII string was sent from the client to the server through a custom `ScriptRPC`; the server read the payload and the probe sent an ACK after the read attempt.

- 1023 ASCII characters were read successfully (`read_ok=true`); at 1024 the server recorded `read_ok=false` with `blob_len=0` and a script VM exception on the failed read, and the probe still sent its ACK. No process crash was recorded.

Evidence: server `script_2026-11-12_15-02-54.log:52-63`; server `script_2026-11-12_14-50-00.log:81-82`. [EXACT][CLAIM-NET-RPC-ASCII]

- With two-byte UTF-8 `ñ`, 511 characters (`Length()=1022`) were read successfully; 512 characters (`Length()=1024`) and 1023 characters (`Length()=2046`) recorded `read_ok=false` with `blob_len=0`.

Evidence: server `script_2026-11-12_16-59-00.log:53,63,73`; client `script_2026-11-12_16-59-23.log:166-172`. [EXACT][CLAIM-NET-RPC-UTF8]

[DESIGN] Practical reading: keep `ScriptRPC` string payloads at or below the observed successful sizes and fragment larger data. Do not treat the probe's ACK as proof that the payload was read.

**Framing a variable-length list: START / count / item × N / END.** [source_verified in the mod] A list that does not fit the string budget is not serialised as one array. The sender opens with a START message carrying `Param1<int>(count)`, sends one packet per element (`Param5<string,string,float,float,float>` — map, name, x, z, radius) and closes with END carrying `NULL` (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:3797-3816). The receiver clears its array on START, appends on each item and raises its "complete" flag on END; it reads the count and throws it away, so the flag says "END arrived", not "every element arrived" (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:894-945). The mod pairs this with a re-request loop: the client asks again every 2 s, at most 10 passes, while any group flag is still missing, and each pass resends the whole document (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:518-530). That loop only repairs a run whose END was lost. A run that lost an element but received END sets the flag, so the loop stops and the client keeps a truncated list for the session. One RPC per element plus two framing messages means a few hundred zones cost a few hundred RPCs per pass.

[DESIGN] Keep the count that START carries and compare it on END. Set the "complete" flag only when the number of elements received equals that count. Otherwise, leave the flag unset, so the re-request loop asks for the whole list again. With guaranteed RPCs a loss is rare, but this check is what turns a silent truncation into a retry.

## ScriptInputUserData string payload

Different sizes were sent through `ScriptInputUserData` than in the RPC sweep, and read by the server.

- 143 ASCII characters arrived (`read_ok=true`); at 144, `CanStoreInputUserData()` was still true but `Write` returned false and nothing arrived.

Evidence: server `script_2026-11-12_15-14-47.log:48-49`; client `script_2026-11-12_15-15-01.log:70-76`. [EXACT][CLAIM-NET-INPUT-ASCII]

- With two-byte UTF-8 `ñ`, 71 and 72 characters (`Length()` 142 and 144) arrived; 143 characters (`Length()=286`) was rejected by `Write`. The probe did not isolate a character limit from a byte limit: the observed byte boundary lies somewhere between 144 bytes accepted and 286 bytes rejected, so no 144-byte limit is stated here.

Evidence: server `script_2026-11-12_16-59-00.log:75-78`; client `script_2026-11-12_16-59-23.log:178-185`; server `script_2026-11-12_15-14-47.log:48`; client `script_2026-11-12_15-15-01.log:76`. [EXACT][CLAIM-NET-INPUT-UTF8]

[DESIGN] Practical reading: always check the return value of `Write`; `CanStoreInputUserData()==true` is not enough.

## Input queue

For each tested payload size, ten input slots were checked in a burst (payload sizes of 1, 16, 64, 128 and 143 characters). At every tested size, four messages were sent (`Q_SENT`) and received, and six were not sent (`Q_FULL`) because `CanStoreInputUserData()` returned false. Four were admitted at every tested size; this does not exclude a byte or per-frame budget.

Evidence: client `script_2026-11-12_16-59-23.log:188-363`; server `script_2026-11-12_16-59-00.log:79-118`. [EXACT][CLAIM-NET-QUEUE]

[DESIGN] Practical reading: check the gate before sending and retry after the queue drains.

## RPC burst and ordering

Ten small RPCs were sent, alternating `guaranteed=true` and `guaranteed=false`. All ten arrived on the server, in the order 5000, 5002, 5004, 5006, 5008, then 5001, 5003, 5005, 5007, 5009, so the original interleaving was not preserved, and the client received all ten ACKs.

Evidence: server `script_2026-11-12_14-50-00.log:151-170`; client `script_2026-11-12_14-50-13.log:520-529,535-544`. [EXACT][CLAIM-NET-ORDER]

[DESIGN] Practical reading: carry a sequence number and make handlers idempotent; do not rely on send order across reliability modes.

## ACK semantics

The probe's ACK is the probe's own design, not engine behaviour: its handler sent the ACK after the read attempt, whether or not the read succeeded. The ACK was a small RPC carrying sequence and declared size, not the payload. An ACK arrived for RPC payloads whose `ctx.Read(blob)` had failed, including 1024, 2048 and 4096 ASCII characters; the server log records a script VM exception on those failed reads, and nothing crashed.

Evidence: server `script_2026-11-12_14-50-00.log:71-102`; client `script_2026-11-12_14-50-13.log:397-405,447-451`. [EXACT][CLAIM-NET-ACK]

[DESIGN] Practical reading: the probe's ACK means the RPC envelope reached the handler, not that the payload was read. Send an ACK only after `ctx.Read` succeeds, and bind it to the sequence, the actual received length and a hash or checksum of the received content; a declared length or a small ACK alone does not prove payload integrity.

## Measurement scope

- The executable that ran was DayZDiag 1.30.164289.70; the script logs show only the define `DAYZ_1_30`. The value 26220720 is the buildid of the DayZ Server install, which provided the mission folder, not the executable that ran, and is not used as the build here.
- Local loopback client/server on one machine; the client launch shows `-connect=127.0.0.1 -port=2302`. Packet loss was not measured, and no Internet latency was measured.
- Strings only: ASCII and two-byte UTF-8; arrays, integers and binary serialization were not measured in these string runs.
- `Length()` returned bytes for UTF-8; the exact wire overhead was not measured.
- No fragmentation and no real-loss test were measured, and no reverse engineering was used.
- No probe source or PBO hash is published here as verified for the string runs; the hashes recorded in the vault note are not reproduced.

Evidence: `DayZDiag_x64_2026-11-12_16-59-23.RPT:3,7`; `DayZDiag_x64_2026-11-12_16-59-00.RPT:2-3,7`; server `script_2026-11-12_16-59-00.log:4`; client `script_2026-11-12_16-59-23.log:167-169,179-182`; `appmanifest_221100.acf:6,13`; `appmanifest_223350.acf:6,13`; `VAULT/AI/20_Knowledge/dayz-script-network-limits-probe.md:97-104`. [EXACT][CLAIM-NET-SCOPE]
