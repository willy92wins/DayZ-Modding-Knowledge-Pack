# Writing and reading survivor `.anm` directly (DayZ Animation Studio, SET6)

Until 2026-12 this skill had no way to write or read a DayZ `.anm` itself: the routes were
SEAnim → DayZATool and `.txa` → Workbench (`skeletal-anm-enfusion.md`). DayZ Animation Studio
0.9.5, an MIT-licensed Blender add-on and creator kit by a third party, adds a direct writer and
a reader for the survivor `.anm` (the SET6 layout). This page says what it covers, the in-game
measurement that backs it, and where it stops. The Pack does not vendor the kit; the line numbers
below are from its 0.9.5 zip (SHA-256 `32cf19b1b59b2b63e78b059289d5bc79c02c95cf6e02b528bdc560745511dc6c`).

## What the kit does with `.anm`

- **Writer, clips without events only.** `set6.encode` (`dayz_anim_studio/set6.py:57`) writes a
  baked full-body survivor clip straight to `.anm`. It refuses a clip with animation events or
  custom properties and sends it to the Workbench export (`set6.py:58-59`), and needs at least two
  frames and a whole-number frame rate (`set6.py:60-61`).
- **Reader, survivor clips with an optional `EVNT` chunk.** `set6.read` (`set6.py:195`) wants all
  150 survivor tracks (the 149 joints of its bundled bind file plus `Scene_Root`, `set6.py:196-208`)
  and refuses an IK carry pose (`set6.py:206-207`). `set6.decode_events` (`set6.py:151`) parses one
  `EVNT` chunk after `DATA` into (frame, name, label, number) tuples and refuses any other trailing
  metadata (`set6.py:155-156`).
- **Weapon layers keep their events by patching.** The weapon panel's `weapon_layer.encode`
  (`weapon_layer.py:142`) rewrites an existing native layer and writes its `EVNT` chunk back
  (`weapon_layer.py:132-139`); it does not author events on a new full-body clip.
- **Emote registration.** The script the kit generates switches to a child `.asi` with
  `SetAnimationInstanceByName` and plays the clip on the `CMD_GESTUREFB_SALUTE` full-body
  command, then switches back to `player_main.asi` (`dayz_anim_studio/fullbody.py:35`, `:145-147`,
  `:167`). The kit's `LookAndNod` example is the one measured below.

## Measured in game (DayZDiag 1.30.164484, 2026-12-16)

[EXACT][CLAIM-ANIM-DZAS-SET6-EMOTE-130] The kit's `LookAndNod` example PBO (SHA-256
`56a0adcbdd443ab427c439b810c373e3d450a23cf330ea5ec5cb0af0f4d7b15f`, its clip written by
`set6.encode`) played in game on a local dedicated server with one client, both DayZDiag
1.30.164484. The server started with 0 script errors. A probe mod on the client waited for the
player to stand still with empty hands, then sampled every 50 ms the angle of the `Head` bone's
model-space rotation (`GetBoneRotationMS`) against its value at the start of each phase,
`2·acos(|q0·q|)`:

| Phase | Peak head turn | At | Playing |
|---|---:|---:|---:|
| Rest, 2 s (noise) | 1.11° | — | — |
| The kit's emote through `GetEmoteManager().CreateEmoteCBFromMenu(430403939)` | 36.90° | 1.037 s | 0.053–2.080 s |
| The kit's `DZAS_StudioExample_LookAndNod.Play(player, false)` | 37.00° | 0.987 s | 0.053–2.018 s |
| Vanilla `ID_EMOTE_NOD` (control) | 25.50° | 0.462 s | 0.051–1.487 s |

"Playing" is `GetEmoteManager().IsEmotePlaying()`, and for the `Play()` phase
`GetCommand_Action() != null`. The kit publishes 36.389° at 1005 ms and a natural finish at
2056 ms for this clip (its `emote_test.json`); the measurement agrees within about 0.6° and 30 ms.
The vanilla nod still played with the kit's modded emote manager loaded.

Not measured: what a second client or the server sees (only the owner client sampled), the
kit's key binding, `Play()` in multiplayer (it was called on the client only), any stance but
standing with empty hands, and any clip with events. The visual check is missing too: the only
screenshot was first person with textures still streaming.

The client's RPT logged `ANIMATION (E): Can't load <mod>/Anims/cfg/skeletons.anim.xml` for each
loaded mod, the kit's, the probe's and two mods unrelated to it alike, none of which ships that
file; it is logged for every mod and is not a symptom of the kit.

## Look clips written straight to `.anm` (added 2026-12-24)

[EXACT][CLAIM-ANIM-LOOK-CLIP-ADDITIVE-130] A look clip — the additive pose layered on locomotion as
the head and torso follow `LookDirX` and `LookDirY` — can be written straight to `.anm` as SET6
(the author's own writer, which lays its entries out as `dayz-model-tools-harvest.md` describes
them). Two things to get right; read from the game's files and the author's programs, not measured
in the game:

- **Additive only if every track carries the additive flag.** The flag is per track: the author's
  reader takes it from the track table. In the 56-byte SET5 entry it is the ninth and last field:
  `name` (32 bytes), `pb`, `pm`, `rb`, `rm` (four floats), then `frames`, `tc`, `rc`, `flags` as
  four 16-bit integers, so `flags` sits at offset +54 (the fourth field of the entry is `rb`,
  rotation bias). In the SET6 entry it is one byte at offset +32, right after the six floats and
  the four 16-bit counts (`frames`, `tc`, `rc`, `sc`) and before the name length. This is the
  layout `dayz-model-tools-harvest.md` describes, where `flags > 0` is read as additive. The
  author's writer gives every track of the look clip flag `1` (23 bones, 9 frames), and the
  `Pelvis` also gets a 9-key position track under the same flag `1`: the pelvis moves with the
  look, and its position track is additive too, not absolute. Vanilla, in
  `anims_anm_player.pbo`: `p_movelook.anm`, the clip behind `Locomotion.<stance>.MoveLook`, has 9
  frames and 3 tracks (`Neck`, `Neck1`, `Head`), all with flag 1; `p_cro_look.anm` and
  `p_erc_look.anm`, the `Locomotion.<stance>.Look` poses, have 46 tracks, 45 of them flag 1 and a
  keyless `Scene_Root` with flag 6. That a look clip with any track left absolute stops being
  additive is the author's word: not measured in the game.
- **The look nodes read `LookDirX` and `LookDirY` from a fixed table, whatever `SetLookLimits` says.**
  In the installed 1.30 game's player graph (`player/player_main/Locomotion.agf` in
  `anims_workspaces.pbo`), `MoveLookPose` is an `AnimSrcNodePose2` with `Source "Locomotion.MoveLook"`,
  `ValueX "LookDirX"`, `ValueY "LookDirY"` and a 3 x 3 table: rows `Y(-90)`, `Y(0)`, `Y(90)`, columns
  `X(-90)`, `X(0)`, `X(90)`. `MoveHeadLookPose` and the `*RestrainedLook` nodes have the same table.
  The nodes of the `Look` clips (`ErcLookPose`, `CroLookPose`, `PneLookPose`, `IdleLookPose`) have 15
  frames: the same rows by five columns, from `X(-180)` to `X(180)` every 90 degrees. `SpineLookPose`
  has those columns and the rows `Y(-180)`, `Y(0)`, `Y(180)`. The node picks the clip's frame from
  those two angles, and `SetLookLimits` only limits how far the player can turn: a narrower travel
  does not rescale the table. So the frames of a `MoveLook` clip for a travel of less than 90 degrees
  are still laid out at ±90 degrees, extrapolated from poses solved at the real ends of the arc: the author's
  solver lays nine frames at LookDirX -90, 0, +90 by LookDirY -90, 0, +90 (variant B, the one the
  final clip uses) and blends them with weights yaw/90 and pitch/90.

## Which route to take

| The clip | Route |
|---|---|
| A full-body survivor emote or action clip with no events (no footsteps, no sounds, no sync line) | Direct `.anm` with the kit's writer: measured above |
| A clip that replaces a walk, run or sprint source, or any clip that needs events | Not the direct writer: it refuses events. SEAnim notes → DayZATool, or `.txa` → Workbench (`../SKILL.md` §A clip that replaces a walk, run or sprint source needs the foot events) |
| A weapon layer whose events must survive an edit | The kit's weapon panel patches the native layer; not measured by the Pack |
| Checking a built `.anm` before a test: does it carry an `EVNT` chunk, which events, which tracks | The kit's reader (`set6.read`, `set6.decode_events`) |

The reader is the cheap check before a locomotion test: a clip whose events got lost (the R1c
failure in `../SKILL.md`) reads back with an empty event list.
