# DayZ Model Tools 1.37.2 harvest for dayz-animation-pipeline

> **Third-party source.** "DayZ Model Tools" is a Blender add-on (version 1.37.2, MIT licence, archive sha256
> `ddbf6e2f7a558fceb6ce6638dd10e4220741f989f655e458afaebb67061c84db`). Citations are `path:line` relative to
> the add-on root `dayz_model_tools/`.
>
> **Evidence level.** Every item below was read from the add-on's source. This pack has not verified any of it
> against the vanilla game data or in game. Upstream's own "verified in game (DayZ 1.30)" statements are tagged
> `[UPSTREAM-CLAIM]`. Treat each item as a lead: verify it before relying on it. Harvested 2026-11-29.
>
> Tags: `[UPSTREAM-CODE]` a constant or template literally present in the add-on's code; `[UPSTREAM-CLAIM]`
> something its changelog, comments or docs state; `[INFERRED]` deduced by the reader. Code blocks are `[DESIGN]`.

## What is worth taking

- A working **`.anm` reader** for both `ANIMSET5` and `ANIMSET6` clips: two magic constants plus a scale
  constant and a data-section signature, a layout that mixes little-endian and big-endian fields, a 56-byte v5
  table entry and a variable-length v6 entry that adds a scale track — the part `skeletal-anm-enfusion.md` only
  mentions as a state-file format.
- The exact **track decoding**: frame indices read first, then `u16` values scaled by `mult*value+bias`,
  quaternions normalized with a `(0,0,0,1)` fallback at length `<= 1e-8`. This is what a headless `.anm` tool
  would need.
- The **ANM→Blender axis map** (`quat=(q3,q0,q2,q1)`, position `(p0,p2,p1)`), with the rotation base taken in
  stored component order and the scale tracks ignored by that importer, spelled out so an importer can be
  reproduced.
- A **hand rig reference** (`hand_rig.json`) with one hand's phalanges, wrist and forearm points, consumed by
  the glove-fitting code, for adjusting a grip or a glove.
- A shape-matching **item-grip finder**: 48 vanilla donor items, 24 orientations, no rescale, donors restricted
  by behaviour group in automatic mode (and by UI validation for explicit choices), and a near-tie rule that
  prefers the rotation closest to identity — a different approach
  from the IK-pose grip this skill already describes.

## `.anm` binary format (AnimSet 5 and 6)

The add-on reads a `.anm` in `modules/dayz_anm.py`. The file mixes endianness: a leading `u32`, then a `be32`, a
little-endian `u64` magic, then `be32, u32, be32, i32 fps, u32, be32 table_size`. The stored fps is clamped with
`max(1, i32)`.

| Constant | Value | Meaning |
|---|---|---|
| `ANIMSET5` | `3842772606135127617` | Magic for animation-set version 5 |
| `ANIMSET6` | `3914830200173055553` | Magic for animation-set version 6 |
| `SCALE` | `1.52590219e-05` | Multiplier applied when reading the `pm`/`rm`/`sm` fields |
| `SIG_DATA` | `1096040772` | Signature checked before the data section |

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/dayz_anm.py:9` (`ANIMSET5`), `:10` (`ANIMSET6`),
`:11` (`SCALE`), `:12` (`SIG_DATA`), `:33-35` (header field order, fps clamp and magic dispatch).

### v5 animation table — 56 bytes per entry

Each entry is 56 bytes (`table_size//56` entries are read):

| Field | Type | Notes |
|---|---|---|
| `name` | 32 bytes | Track / bone name (NUL-terminated ASCII, stripped) |
| `pb` | `f32` | Position bias |
| `pm` | `f32` | Position multiplier; read as `f32 * SCALE` |
| `rb` | `f32` | Rotation bias |
| `rm` | `f32` | Rotation multiplier; read as `f32 * SCALE` |
| `frames` | `i16` | Frame count stored in the table |
| `tc` | `i16` | Translation track count |
| `rc` | `i16` | Rotation track count |
| `flags` | `i16` | `flags > 0` marks the track `additive` |

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/dayz_anm.py:36-39`.

### v6 animation table — adds a scale track and a length-prefixed name

v6 is parsed on a separate path, from a sub-reader over `table_size` bytes, until that buffer is exhausted. The
entry is `pb, pm, rb, rm, sb, sm, frames, tc, rc, sc, flags u8, name_len u8, name`. Here `sb`/`sm` are the scale
bias/multiplier (with `sm` also read as `f32 * SCALE`), and `sc` is the scale track count — so v6 can carry
**scale tracks** in addition to position and rotation. The entry length varies with the name.

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/dayz_anm.py:41-45`.

### Track decoding

After `SIG_DATA` is checked, the reader loads `data_length` (`be32`) and records the expected end of the data
section. Per track it then reads, in order:

- the `tc` translation frame indices (`u16` each), then for each listed frame 3 `u16` values; each position is
  `tuple(r.u16()*pm + pb for _ in range(3))`;
- the `sc` scale frame indices, then for each listed frame 3 `u16` values decoded with `sm`/`sb`;
- the `rc` rotation frame indices, then for each listed frame 4 `u16` values decoded with `rm`/`rb`; the
  quaternion is normalized, with a fallback of `(0, 0, 0, 1)` when its length is `<= 1e-8`.

The returned `frames` is a clip-level value, not a per-track field: `max_frame` is the maximum over every listed
frame index and every `max(0, frames-1)` from the table entries, and the reader returns `max_frame + 1`. Each
returned track holds only `positions`, `rotations`, `scales` and `additive`. A last listed index of 12 with a
table `frames=90` therefore still returns 90 frames for the clip.

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/dayz_anm.py:46-58`.

## ANM → Blender import (axis and quaternion mapping)

When the add-on imports a `.anm` through its own importer it:

- maps tracks to bones by **lowercase bone name** and skips tracks with no matching bone;
- converts rotations with `Quaternion((q[3], q[0], q[2], q[1]))` — an explicit **Y/Z component swap** — and then
  multiplies by the inverted base rotation (see below);
- converts positions with `(p[0], p[2], p[1])` — the same Y/Z swap — after subtracting the base position;
- takes each base from the entry at the **smallest frame index** (`rotations[min(rotations)]`,
  `positions[min(positions)]`). The position base is subtracted after the same swap, but the rotation base is
  built from the stored component order **without** the swap, while the current rotation is swapped first:
  `Quaternion((q[3],q[0],q[2],q[1])).normalized() @ base_q.inverted()`. The first imported rotation is therefore
  not guaranteed to be identity, even for a stored identity first key;
- ignores the scale tracks: this importer only reads `rotations` and `positions`;
- inserts keyframes at `frame+1`, sets `fps` from the clip, `frame_start=1` and
  `frame_end=max(2, clip['frames'])`.

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/clothing_blender.py:958-970` (track mapping,
conversion, base handling, fps and range). This is the import counterpart to this skill's
`skeletal-anm-enfusion.md` extraction notes: the axis inversion there is described qualitatively, this is the
literal component order. A separate helper in the same file converts an already-imported Blender Action to
rest-relative deltas (`dayz_model_tools/modules/clothing_blender.py:994-1026`); that is a different route from
this importer and it does handle `scale` curves.

## Hand rig reference (`hand_rig.json`)

`resources/hand_rig.json` is a reference rig laid out as
`{thumb, index, middle, ring, pinky: [4 points each], wrist, ring_meta, forearm}`, where `wrist`, `ring_meta`
and `forearm` are single 3-component points. The stored points all have positive X, and the consuming code
treats side `+1.0` as left and mirrors the rig with an X flip for the other hand, so the stored rig is the
left-hand side, mirrored for the right. It is consumed by the glove-fitting code: `_load_rig()` loads it and
`fit_gloves()` uses it when fitting gloves. The coordinate values themselves are not reproduced here.

`[UPSTREAM-CODE]` (the schema, the consumer and the side convention) — citations:
`dayz_model_tools/resources/hand_rig.json:1-127`, `dayz_model_tools/modules/clothing_gear.py:40-42` (`_load_rig`),
`:583`, `:704`, `:731` (`fit_gloves` loads the rig), `:779` (left/right side mapping). `[INFERRED]` (that the
coordinates belong to the player skeleton, their frame and their units are deduced; the code states none of
these). This skill's `weapon-in-hands.md` covers the weapon-side grip pattern but ships no rig file; this is a
candidate reference for that gap.

## Item-grip finder (shape matching against vanilla donors)

To place a new item in a gripping hand, the add-on **shape-matches** the model against **48 vanilla items**
(for example a cereal box, a can, a bottle, an apple, a bandage) and tries **24 orientations**. It **does not
change the model's size**. In automatic mode, donor choice is restricted by behaviour group: food, drink,
bandage, pills and case items only match donors of their own group, while a generic item may match any group.
The item UI enforces the same restriction for an explicit choice: its grip dropdown only lists donors returned
by `grip_names(kind)`, and `build()` coerces any other value to `AUTO`. A `forced` donor passed directly to
`fit_grip()` bypasses that restriction whenever it is present in the library, because `fit_grip()` uses
`[forced]` in that case. The similarity score is defined in the code: a two-sided mean nearest-neighbour
distance between surface point sets, `_near(Q, C).mean() + _near(C, Q).mean()`, over candidate surface points
— 240 points requested from the sampler — against every second donor surface point, each orientation recentred
on the donor's bounding-box centre before scoring. If the sampler raises, `fit_grip()` falls back to
`P[::max(1, len(P)//240)]`, which is not capped at 240 (a 300-vertex mesh yields all 300 points). It
picks the most similar donor and rotates/translates the model to that donor's place; the translation is then
refined by up to 12 nearest-point shift iterations. Near-ties resolve toward the original orientation: among
candidates scoring `<= low * 1.05 + 1e-4` for the winning donor, the winner maximises the rotation trace (the
rotation closest to identity), which is why the two symmetric cases (a can, and a folded paper face-down) fail.

Validation stated upstream: **46 of 48** vanilla items returned exactly to their place after a random rotation.

`[UPSTREAM-CLAIM]` (the 48 / 24 / 46-of-48 figures and the two symmetric failures) — citations:
`dayz_model_tools/CHANGELOG.md:59-60`, `dayz_model_tools/CHANGELOG.md:87`. `[UPSTREAM-CODE]` (the metric, the
automatic and UI group restriction, the forced-donor bypass, the sampler request and stride fallback, and the
near-tie rule) — citations: `dayz_model_tools/modules/item_fit.py:87-88` (`GRIP_GROUPS`), `:104-106` (donor
names by group), `:109-149` (`_near` and `fit_grip`), `:120-127` (forced donor choice, 240-point sampler
request and stride fallback), `dayz_model_tools/modules/item_ui.py:48-51` (grip dropdown limited to
`grip_names(kind)`), `:105` (out-of-group value coerced to `AUTO`),
`dayz_model_tools/modules/weapon_fit.py:146-151` (`surface_points` sampler), `dayz_model_tools/modules/melee_fit.py:30-40`
(the 24 rotations). Note the contrast with this skill:
`weapon-in-hands.md` and `dayz-weapons` state that a grip is fixed by the IK pose in the `.anm` and geometric
parity, **not** by points in the weapon. This add-on adds a donor-item lookup as an alternative, not a
replacement: it still ends at a hand pose, it just derives that pose from the closest vanilla item rather than
from IK targets.

## Templates

[DESIGN] The `.anm` header/table layout in the format section above is a parser layout, not an emitted
artefact. The one emitted text template in this batch is the hand-pose script: for each fitted item the add-on
writes `scripts/4_World/<mod>_grips.c`, a `modded class ModItemRegisterCallbacks` whose
`RegisterOneHanded(DayZPlayerType pType, DayzPlayerItemBehaviorCfg pBehavior)` registers the donor's
`asi`/`anm` pair for the new class with an `AddItemInHandsProfileIK` call, alongside a `grips.json` registry of
`[donor, asi, anm]` per class. `[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/item_fit.py:152-172`.

## Porting candidates

| Candidate | What it solves | Inputs | Outputs | Dependencies |
|---|---|---|---|---|
| `.anm` reader (v5 + v6) | Decode an Enfusion `.anm` into per-bone position/rotation/scale tracks, which `dayz-animation-formats` deliberately does not do | binary `.anm` | clip `fps`, clip `frames`, and per-track `positions`/`rotations`/`scales` keyed by frame index plus an `additive` flag (bias/multiplier and track counts are consumed internally, not returned) | Python stdlib only (`struct`); no `bpy`, no `numpy` |
| ANM→Blender mapping | Import an `.anm` clip onto a Blender armature with correct axes | parsed tracks + armature | keyframes on the armature, base-relative positions, fps/range adjusted; scale tracks ignored by this importer | `bpy`, `mathutils` |
| Item-grip finder | Choose a grip pose by matching an item against vanilla donor shapes | mesh + 48 donor shapes + their in-hand transforms | rotation/translation to apply to the item | `numpy` (metric defined in the code), `bpy` at module import |

The `.anm` reader is the strongest port: it is small, stdlib-only, and fills a gap the pack's existing tools
declare out of scope. The importer and grip finder depend on Blender and on donor assets, so they are leads
rather than drop-in code.

## Conflicts with this skill

- **Grip mechanism.** `weapon-in-hands.md` and the `dayz-weapons` skill say a held item's orientation comes from
  the IK pose in the `.anm` plus geometric parity, not from memory points in the weapon. The add-on's grip finder
  instead derives the pose by matching 48 vanilla donor items (`CHANGELOG.md:59-60`, `:87`). These are different
  methods, not a contradiction of the vanilla fact: present the donor-lookup as the add-on's own simplification.
- **`.anm` support boundary.** This skill currently declares `.anm`/BMTR unsupported in the sandbox
  (`SKILL.md` Layer 2). The add-on's reader shows the format is tractable in pure Python; adopting it would move
  `.anm` reading into scope. That is a scope decision for the pack, not a claim that the format is documented.

## Not verified

- Nothing here was checked against vanilla `.anm` files or in game; all of it is read from the add-on source.
- The `ANIMSET5`/`ANIMSET6` magic values, `SCALE`, `SIG_DATA` and the field order were not compared to a known-good
  vanilla clip. A first test would read a vanilla clip and check that the parsed track count and frame counts
  match the clip's bone set.
- Whether the v6 `sb`/`sm` scale track maps cleanly onto a Blender armature scale channel was not tested; the
  add-on's own importer ignores scale tracks, so this is open.
- The ANM→Blender `(q3,q0,q2,q1)` / `(p0,p2,p1)` swap assumes the add-on's import convention (DayZ left-handed
  model space into Blender). Confirm the resulting pose is not mirrored before trusting it, and note the rotation
  base is taken in stored order, so the first imported rotation is not guaranteed to be identity, even for a
  stored identity first key.
- The item-grip finder's metric and near-tie rule are defined in the code (`item_fit.py:109-149`); the
  48 / 24 / 46-of-48 figures are an upstream claim, not a measurement here. Re-run the 46-of-48 round-trip before
  relying on it.
- `hand_rig.json`'s coordinates were not confirmed to be the `OFP2_ManSkeleton` frame used by this pack; the
  stored side is the left hand as the code mirrors it, and the frame and units are inferred.
- Any change that widens `.anm` reading to a supported capability must be reconciled with the scope boundaries in
  `SKILL.md`; this harvest does not decide that.
