# Sidecar File Contract

## Scope and available primitives

Use a sidecar for state that is not owned by one entity, must be inspected or
repaired outside the game, or needs an explicit file-level recovery surface. The
file owns its format header and mod version.

DayZ exposes these relevant primitives:

- `FileExist`, `OpenFile`, `ReadFile`, and `CloseFile`
  (`VANILLA/1_core/proto/ensystem.c:397,417,425,443`).
- `FPrint`, `FGets`, and `MakeDirectory`
  (`VANILLA/1_core/proto/ensystem.c:462,501,525`).
- `DeleteFile` and `CopyFile`
  (`VANILLA/1_core/proto/ensystem.c:528,531`).

There is no DayZ rename or move primitive; a search for `Rename` or `MoveFile`
in the cited `1_core` surface returns no match
(`VANILLA/1_core/proto/ensystem.c`). A design that says rename, move, or atomic
replace is using an API DayZ does not provide.

For JSON, use
`JsonFileLoader<T>.LoadFile(string, out T, out string)` and check its `bool`
return before accepting the output; preserve or report `errorMessage` without
private paths or player identifiers
(`VANILLA/3_game/tools/jsonfileloader.c:7-40`). Do not use `JsonLoadFile`: it is
deprecated and returns no success signal
(`VANILLA/3_game/tools/jsonfileloader.c:99-131`).

## Load contract

1. If the destination cannot be opened, return failure with the original
   untouched and create nothing.
2. Read into staged bytes. A failed or short read returns failure and applies no
   state.
3. Parse and validate magic/header, version, schema, declared lengths, and the
   complete payload before applying state.
4. Invalid JSON, a foreign schema, trailing data, or truncation preserves the
   original as evidence and applies no partial values.

**Degrade, never blank.** A parse failure must not leave a half-built object in
service. One shipped mod logs the `LoadFile` error and returns from the middle of
its loader (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2612-2620),
before the default seeding, the named-area load and the validation; the server then
keeps the freshly constructed object — width 0, arrays null — and clients receive
zero zones at zero size. Leaving the file untouched was right; continuing with an
empty object was not. Degrade in memory instead: log once, apply the built-in
defaults, keep the file as evidence, and say in the log — and for the session — that
the server runs on defaults, so an admin can see why his edits stopped mattering.
Refusing to serve the feature at all is the other honest option; silently serving
nothing is not.

**Validate row by row, once the file as a whole parses.** A well-formed file an
administrator edits by hand fails differently from a broken one: rule 4 rejects the
file for invalid JSON or a foreign schema, but after it parses, repair each entry
instead of the batch. A shipped list loader drops rows whose box degenerates
(`HalfLength`/`HalfWidth`/`HalfHeight <= 0`), migrates the old flat target fields
into the list form, drops targets outside the map (`0 < x < 10240`), clamps a
negative radius to 0, and drops a row left with no targets — logging the index and
name of every drop so the admin can find it
(Moon: moonsdc/scripts/4_World/MoonPlumeExits.c:168-210). One bad row must not
disable the other twenty. Built-in defaults are written only when the file is
missing, never over an existing one, and a failed write is a logged error, not a
crash (Moon: moonsdc/scripts/4_World/MoonPlumeExits.c:147-153,
Moon: moonsdc/scripts/4_World/MoonPlumeExits.c:218-228).

## Payload shapes to flatten before saving

Keep the in-memory map out of the DTO: `MoonRoomsState` holds a `map<string,int>` while the server
runs, writes an `array` of `{Id, Cycle}` records on save and rebuilds the map on load
(Moon: moonsdc/scripts/4_World/MoonRoomsState.c:78-106,
Moon: moonsdc/scripts/4_World/MoonRoomsState.c:60-74). Whether `JsonFileLoader` would round-trip a
map on its own was not tested here; the flattening is one mod's choice, and it also keeps the file
readable. Three policies from the same file are worth copying:

- The corrupt/missing policy is written down, not implied: an absent or unreadable
  file starts CLEAN — cycle 0, doors locked, no player records — and nobody is moved
  out for lacking a record (Moon: moonsdc/scripts/4_World/MoonRoomsState.c:46-58).
  "Clean" is a decision; state which one the feature needs.
- The file stays bounded on a long-lived server: records older than 20 resets are
  pruned on every reset, before the save (Moon: moonsdc/scripts/4_World/MoonRoomsState.c:31,
  Moon: moonsdc/scripts/4_World/MoonRoomsState.c:147-151).
- Saving is event-driven and gated by a dirty flag, so a server with nothing
  happening writes nothing (Moon: moonsdc/scripts/4_World/MoonRoomsState.c:155-159). Two limits:
  `JsonFileLoader.SaveFile` opens the target itself for writing (`3_game/tools/jsonfileloader.c:42-63`),
  so a crash during the write can damage the only copy; and the mod clears the flag even when the save
  fails (Moon: moonsdc/scripts/4_World/MoonRoomsState.c:103-105), so the change is not retried. Keep
  the flag set when `SaveFile` returns false, and keep a previous copy to fall back to.

## Admin-editable settings sidecar

Ship the settings file with a README the mod itself writes on first run, in the same
folder, documenting every key with its range and effect: the admin reads the manual
where he edits, and the README survives updates of the JSON
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:3099-3130). Write it
only when it is missing, so an admin who annotated it keeps his annotations
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:3099-3104).

Startup order that works
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2600-2660):

1. `MakeDirectory(settingsFolder)`, then write the README if it is missing.
2. `LoadFile(path, obj, err)` into a fresh object, assigned to the live settings object only on
   success; seed the built-in defaults only when the file did not exist.
3. `ValidateSettings()`, then merge the built-in rows (next section).
4. Save back only if something was actually added or fixed — a missing key, a value
   clamped, a newly appended row — and never otherwise; re-serialising an unchanged
   config on boot is what destroys admin comments, ordering and indentation
   (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2640-2651).

Mind the asymmetry at the two ends: the mod reads with the `bool` + `errorMessage`
form and writes with the deprecated `JsonSaveFile`, which returns no status
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2616,
Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2649). Do not copy
that: use `SaveFile(path, obj, err)` and check the `bool` in both directions.

## Changing an admin-edited file without rewriting it

Full re-serialisation destroys the admin's comments, ordering and indentation, so a
key added by an update is inserted into the text, not parsed and dumped. The recipe
read in the mod (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2504-2598):
read every line with `FGets` into an array; record the line index and character
offset of the root object's `{`; rewrite the file line by line, inserting the new
`"key": value` line right after that brace, splitting that line when the brace
carried content (`"key": {` becomes two lines) and copying every other line byte for
byte. Append the trailing comma only when the file already had a key — a line
containing `"` is this mod's test, set in the same pass. Verify by re-reading the
file and looking for the key; on failure log a warning and let the normal serialiser
rewrite it, formatting lost
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2597,
Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2624-2630).

The same "add, never rewrite" rule covers the built-in rows a mod ships into the file
(map zones, spawn anchors, named locations). Match them by identity the admin cannot
accidentally change — normalised map name plus X plus Z within a tolerance, ignoring
display name and radius — and append only the rows that are missing
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2786-2834; the
tolerance is 0.01 m at Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2825-2833).
The file then heals itself on every boot: a renamed row or an enlarged radius
survives, while a row moved more than a centimetre, or deleted, is re-seeded.
Document the tolerance in the README, or the "it came back" report gets filed as a
bug (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:3299-3301).

Cost trap: answering "is key K present?" by scanning the text re-opens and re-reads
the whole file once per key. This mod does it for eight date keys plus four other
checks on every boot, for what the loaded object already knows, and a substring match
is a false positive when the key is quoted inside a string value
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2437-2457,
Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2459-2501). Ask the
DTO; reserve the text scan for deciding, once, whether the surgical insert is needed.

## Identity for objects the engine creates on demand

The server creates map objects when a player comes near, not at world load — the mod's own note records
zero of its doors existing five seconds after start (Moon: moonsdc/scripts/4_World/MoonKeycardDoor.c:12-15)
— so an object pointer cannot key persisted state: it does not exist until someone walks past, and it
changes when the CE drops and recreates the object.

Key the state by position instead: `"x:y:z"` with each component rounded to 0.1 m
(`Math.Round(pos * 10)`) held in a `set<string>`
(Moon: moonsdc/scripts/4_World/MoonKeycardDoor.c:23-29). Each instance then
initialises itself when it appears — `CallLater(ServerInit, 100, false)` from the
constructor, and in `ServerInit` the default action (lock) is skipped when its key is
already in the set (Moon: moonsdc/scripts/4_World/MoonKeycardDoor.c:56-68,
Moon: moonsdc/scripts/4_World/MoonKeycardDoor.c:98-106). A door the CE deletes and
recreates comes back as it was left, and a restart keeps it because the set lives in
the sidecar. The cost is that position is the whole identity: two instances whose three
rounded coordinates are equal share an entry (a class prefix does not separate two doors
of the same class), two positions 2 mm apart can still round to different keys, and moving
the object changes the entry it looks up on recreation only if the rounded coordinate triple changes (Moon: moonsdc/scripts/4_World/MoonKeycardDoor.c:23-28). Accept
that, or give each instance a key of its own when positions can coincide. This is not licence for the entity registry of
the skill's hard stop 9 (SP-456): an entity the mod creates and must bind back to its
entry still needs an id, because its position is exactly what moves.

## Diagnostic log sidecar

A mod log is a sidecar too, and it fails in two ways: it grows without bound, and it
loses lines exactly when the disk is the problem. The pattern read in the mod's
logger (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementLog.c:46-140):
append-only, one line per event, `MakeDirectory` on each folder level, the timestamp
from `GetYearMonthDayUTC` / `GetHourMinuteSecondUTC` with `ToStringLen(2)`,
`OpenFile(..., FileMode.APPEND)` and `CloseFile` per write, so a crash costs one line.

Collapse repeats instead of flooding: escape `\r` and `\n` so an entry is always one
line, keep the seen entries in a `map<string,int>`, write the first occurrence, and
every 60 s write the count once per entry seen again —
`" (repeated N additional times since the previous log flush)"`
(Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementLog.c:63-93).

A failed `OpenFile` must not drop the line: set a flag, buffer the entry with its
count, and on the next successful open write
`[ERROR] Earlier attempts to open log file <path> failed. Affected diagnostics were buffered in memory.`
before the buffered entries
(Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementLog.c:105-140).

## Recoverable save flow

Use deterministic sibling names: `<dest>.tmp`, `<dest>.bak`, and
`<dest>.sha256`.

1. Serialize the complete new record in memory, including its own version
   header and lengths.
2. Write it to `<dest>.tmp` and close the handle. If writing fails, discard the
   incomplete fragment; the original remains intact.
3. Reopen `<dest>.tmp`, read it fully, parse it, and verify it reproduces the
   intended record. A completed candidate that fails this verification is kept
   as evidence.
4. If `<dest>` exists, copy it to `<dest>.bak`. If backup fails, stop before
   replacement; keep the original and verified temporary file.
5. Delete `<dest>`, then copy the verified `<dest>.tmp` to `<dest>`. If deletion
   fails, stop with the original, temporary file, and backup available. If the
   process stops after deletion or the copy fails, the destination is absent but
   the temporary file and backup make recovery deterministic.
6. Reopen and fully verify the copied destination against the intended bytes and
   schema. If it is truncated or invalid, delete the bad destination and retain
   `<dest>.tmp` and `<dest>.bak`.
7. Write the verified destination digest to `<dest>.sha256`. If this fails, keep
   the destination, temporary file, and backup as evidence; do not claim a clean
   save.
8. Delete `<dest>.tmp` only after destination verification and sidecar creation
   succeed. A completed candidate is never deleted on a verification failure.

The production sequence is temp -> verify -> backup -> delete -> copy -> verify
-> hash sidecar -> delete temp
(`LFVS_SOURCE/Scripts/4_World/LFV_FileStorage.c:28-45`). Post-copy verification
exists because `CopyFile` can produce an incomplete destination; compare the
copied bytes before removing the temporary source
(`LFVS_SOURCE/Scripts/4_World/LFV_FileStorage.c:998-1009,1281-1282`).

An incomplete fragment from a failed temp write is discardable. That is distinct
from a completed `.tmp` that reached verification: once complete, it is retained
until the post-copy verify and digest sidecar succeed.

## Atomicity honesty

Temp -> verify -> replace is not atomic in DayZ. The actual replace operation is
`DeleteFile(dest)` followed by `CopyFile(tmp, dest)`. Between those calls the
destination does not exist. A backup and retained temporary file make the window
recoverable; they do not make it atomic. Document the window and every recovery
artifact explicitly.

## Nine I/O boundaries

| Boundary | Injected failure | Required invariant |
|---|---|---|
| open (read) | Handle is `0` | Original intact; no new file is created. |
| read | Input is cut halfway | No partial state is applied. |
| parse | Invalid JSON or foreign schema | Original intact and preserved as evidence. |
| backup / rotate | Backup copy fails | Stop before replacement; original and `.tmp` remain. |
| temp-write | `FPrint` fails or storage is full | Incomplete temp is discardable; original remains intact. |
| temp-verify | Header or payload does not reproduce | Preserve the completed `.tmp`; original remains intact. |
| replace | Failure between destination delete and temp copy | Destination may be absent; `.tmp` and `.bak` are present and recoverable. |
| post-copy verify | Destination copy is truncated | Delete the bad destination; do not delete `.tmp`; retain backup. |
| orphan `.tmp` | Candidate is valid or truncated | Promote only verified content; never decide from mtime. |

Every boundary preserves either the original bytes or deterministic recovery
evidence. Returning failure without identifying which artifacts remain is not a
complete result.

## Orphan policy

Evaluate `<dest>.tmp` by content, never by modification time.

- If the candidate cannot be opened/read fully, has an invalid header, declares
  a length it does not contain, or otherwise fails schema verification, do not
  promote it. Preserve it as truncated evidence and leave the destination
  untouched.
- If the candidate verifies, back up an existing destination, perform the same
  delete-and-copy replacement, verify the copied destination, create the digest
  sidecar, and only then delete the orphan temporary file.
- If orphan promotion fails after destination deletion, retain the temporary
  file and backup. The same non-atomic window applies.

mtime says when a directory entry changed, not whether its bytes form a complete
record. It is never a promotion or deletion criterion.

## Verification checklist

- The file has an independent mod-format header.
- Every loader result and `errorMessage` is checked before state is applied.
- Reads are staged; parse or length failure applies nothing.
- Temp data is reopened and verified before backup or replacement.
- Backup failure stops before deleting the destination.
- The delete-copy window is documented as non-atomic.
- Post-copy verification compares complete bytes and schema.
- A bad copied destination is removed while `.tmp` and `.bak` remain.
- The digest sidecar is created before `.tmp` cleanup.
- Valid and truncated orphan candidates take different deterministic actions.
- No orphan decision uses mtime.
- (desde 1.30) A `$mission:` `FileSerializer` overwrite is not this
  contract. See the bunker exception below.

## DayZ 1.30: `$mission:BunkerBroadcastPersistenceStorage.bin`

Vanilla 1.30 adds a mission-level binary that is **not** a sidecar in this
contract's sense: no version header, no JSON, no `.tmp`/`.bak`, no post-write
verify. Path and types:

`exp\scripts\scripts\4_World\Classes\BunkerBroadcastHandler.c:16-82`

- `STORAGE_PATH = "$mission:BunkerBroadcastPersistenceStorage.bin"` (`:18`).
- `BunkerBroadcastHandlerPersistenceData.m_LastActiveBunkers` (`TIntStringMap`,
  bunker id → lock code) (`:11-14`).
- `BunkerBroadcastSchedulerPersistenceData.m_LastReportHour` /
  `m_LastReportMinute` (`:5-9`).
- `Save()` opens `FileMode.WRITE` and `Write`s both objects (`:73-81`).
- `Load()` opens `FileMode.READ`, `Read`s both, returns `true` if `Open`
  succeeded (`:56-68`). `Serializer.Read` returns `bool`
  (`exp\scripts\scripts\1_Core\proto\Serializer.c:58`) and is not checked.

`DeleteFile` / `CopyFile` still only work on `$profile:` and `$saves:`
(`exp\scripts\scripts\1_Core\proto\EnSystem.c:527-531`). The recoverable
replace in this file cannot be implemented on `$mission:` with those
primitives.

(hasta 1.29: this file did not exist.)
(desde 1.30: the bunker scheduler persists across mission restarts in
that `.bin`. It does not touch the character/world entity stream.)

[DESIGN] Do not copy this as a persistence template. If a mod needs
administrator-inspectable bunker-like state, keep this sidecar contract on
`$profile:` / `$saves:` with an explicit version header. If the data must
live next to the mission, document that `DeleteFile` cannot rotate it and
that a failed `Read` is undetectable in vanilla.

`JsonFileLoader<T>.LoadFile` / deprecated `JsonLoadFile` line numbers in this
build still match the 1.29 cites
(`exp\scripts\scripts\3_Game\tools\JsonFileLoader.c:7-40`, `:99-131`).

Full `[EXACT]` copies:
[dayz-1-30-persistence.md](dayz-1-30-persistence.md).
