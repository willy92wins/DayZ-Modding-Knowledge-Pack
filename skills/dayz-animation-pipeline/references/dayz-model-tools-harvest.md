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

- A working **`.anm` reader** for both `ANIMSET5` and `ANIMSET6` clips: the four magic constants, a layout that
  mixes little-endian and big-endian fields, a 56-byte v5 table entry and a v6 entry that adds a scale track —
  the part `skeletal-anm-enfusion.md` only mentions as a state-file format.
- The exact **track decoding**: `u16` frames scaled by `mult*value+bias`, quaternions normalized with a
  `(0,0,0,1)` fallback. This is what a headless `.anm` tool would need.
- The **ANM→Blender axis map** (`quat=(q3,q0,q2,q1)`, position `(p0,p2,p1)`) and first-keyframe relative
  handling, spelled out so an importer can be reproduced.
- A **hand rig reference** (`hand_rig.json`) with the right hand's phalanges, wrist and forearm positions, for
  adjusting a grip.
- A shape-matching **item-grip finder**: 48 vanilla donor items, 24 orientations, no rescale, "original position
  wins ties" — a different approach from the IK-pose grip this skill already describes.

## `.anm` binary format (AnimSet 5 and 6)

The add-on reads a `.anm` in `modules/dayz_anm.py`. The file mixes endianness: a leading `u32`, then a `be32`, a
`u64` magic, then `be32, u32, be32, i32 fps, u32, be32 table_size`.

| Constant | Value | Meaning |
|---|---|---|
| `ANIMSET5` | `3842772606135127617` | Magic for animation-set version 5 |
| `ANIMSET6` | `3914830200173055553` | Magic for animation-set version 6 |
| `SCALE` | `1.52590219e-05` | Multiplier applied to the `pm`/`rm` fields |
| `SIG_DATA` | `1096040772` | Signature that starts the data section |

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/dayz_anm.py:9` (`ANIMSET5`), `:10` (`ANIMSET6`),
`:11` (`SCALE`), `:12` (`SIG_DATA`), `:25` (header field order), `:33` (mixed-endian read sequence),
`:35` (magic dispatch).

### v5 animation table — 56 bytes per entry

Each entry is 56 bytes:

| Field | Type | Notes |
|---|---|---|
| `name` | 32 bytes | Track / bone name |
| `pb` | `f32` | Position bias |
| `pm` | `f32` | Position multiplier; stored `* SCALE` |
| `rb` | `f32` | Rotation bias |
| `rm` | `f32` | Rotation multiplier; stored `* SCALE` |
| `frames` | `i16` | Frame count |
| `tc` | `i16` | Translation track count |
| `rc` | `i16` | Rotation track count |
| `flags` | `i16` | A positive flag marks the track `additive` |

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/dayz_anm.py:36`, `:37`, `:38`, `:39`.

### v6 animation table — adds a scale track and a length-prefixed name

v6 is parsed on a separate path. The entry is
`pb, pm, rb, rm, sb, sm, frames, tc, rc, sc, flags u8, name_len u8, name`. Here `sb`/`sm` are the scale
bias/multiplier, and `sc` is the scale track count — so v6 can carry **scale tracks** in addition to position
and rotation.

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/dayz_anm.py:41`, `:42`, `:43`, `:44`, `:45`.

### Track decoding

After `SIG_DATA`, the reader loads `data_length` (`be32`). Per track it then reads:

- `tc` translation frames of `u16`; each position is
  `tuple(r.u16()*pm + pb for _ in range(3))`.
- `sc` scale frames decoded with `sm`/`sb`.
- `rc` rotation frames of 4 components; the quaternion is normalized, with a fallback of `(0, 0, 0, 1)` when its
  length is below `1e-8`.

`max_frame` is the largest frame index seen; the track's `frames` is `max_frame + 1`.

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/dayz_anm.py:46`, `:47`, `:48`, `:49`, `:50`, `:51`,
`:52`, `:53`, `:54`, `:55`, `:56`, `:57`, `:58`.

## ANM → Blender import (axis and quaternion mapping)

When the add-on imports a `.anm` it:

- maps tracks to bones by **lowercase bone name**;
- converts rotations with `Quaternion((q[3], q[0], q[2], q[1]))` — an explicit **Y/Z component swap**;
- converts positions with `(p[0], p[2], p[1])` — the same Y/Z swap;
- makes each track relative to its **first keyframe** (the base pose);
- adjusts `fps` and the frame range to the clip.

`[UPSTREAM-CODE]` — citations: `dayz_model_tools/modules/clothing_blender.py:958-971` (track mapping and
conversion), `dayz_model_tools/modules/clothing_blender.py:994-1026` (base-relative handling, fps and range).
This is the import counterpart to this skill's `skeletal-anm-enfusion.md` extraction notes: the axis inversion
there is described qualitatively, this is the literal component order.

## Hand rig reference (`hand_rig.json`)

`resources/hand_rig.json` is a reference rig for the **right hand**, laid out as
`{thumb, index, middle, ring, pinky: [4 points each], wrist, ring_meta, forearm}`. The coordinates look like the
player skeleton's, in metres/cm as authored: the index finger is around `[0.6472, 0.0282, 1.0246]`, the wrist
`[0.5805, 0.0821, 1.0612]`, the forearm `[0.5463, 0.0792, 1.1039]`. It is a rig for adjusting a grip; it is not
consumed by the modules in this directory.

`[INFERRED]` (the schema is literal; that the coordinates belong to the player skeleton and how the rig is used
are deduced) — citation: `dayz_model_tools/resources/hand_rig.json:1-127`. This skill's `weapon-in-hands.md`
covers the weapon-side grip pattern but ships no rig file; this is a candidate reference for that gap.

## Item-grip finder (shape matching against vanilla donors)

To place a new item in a gripping hand, the add-on **shape-matches** the model against **48 vanilla items**
(box, can, jar, bottle, bar, apple, banana, bandage, pills, pen, battery, walkie-talkie, briefcases, and more)
and tries **24 orientations**. It **does not change the model's size**. It picks the most similar donor item and
rotates/translates the model to the pose in which the hand holds that vanilla item. Ties resolve to the
**original position**, which is why the two symmetric cases (a can, and a folded paper face-down) fail.

Validation stated upstream: **46 of 48** vanilla items returned exactly to their place after a random rotation.

`[UPSTREAM-CLAIM]` (the 48 / 24 / 46-of-48 figures) — citations: `dayz_model_tools/CHANGELOG.md:59-60`,
`dayz_model_tools/CHANGELOG.md:87`. The similarity metric itself is `[INFERRED]` to be geometric: the changelog
text does not define it. Note the contrast with this skill: `weapon-in-hands.md` and `dayz-weapons` state that a
grip is fixed by the IK pose in the `.anm` and geometric parity, **not** by points in the weapon. This add-on adds
a donor-item lookup as an alternative, not a replacement: it still ends at a hand pose, it just derives that pose
from the closest vanilla item rather than from IK targets.

## Templates

No literal `config.cpp`, `model.cfg`, `.rvmat` or command-line template is carried by this batch of findings.
The closest thing to a reusable template is the `.anm` header/table layout in the format section above, which is
`[DESIGN]` from the add-on's parser rather than an emitted artefact.

## Porting candidates

| Candidate | What it solves | Inputs | Outputs | Dependencies |
|---|---|---|---|---|
| `.anm` reader (v5 + v6) | Decode an Enfusion `.anm` into per-bone position/rotation/scale tracks, which `dayz-animation-formats` deliberately does not do | binary `.anm` | tracks: bone name, bias/mult, frames, `tc`/`rc`/`sc`, flags, per-frame positions/quaternions | Python stdlib only (`struct`); no `bpy`, no `numpy` |
| ANM→Blender mapping | Import an `.anm` clip onto a Blender armature with correct axes | parsed tracks + armature | keyframes on the armature, base-relative, fps/range adjusted | `bpy`, `mathutils` |
| Item-grip finder | Choose a grip pose by matching an item against vanilla donor shapes | mesh + 48 donor shapes + their in-hand transforms | rotation/translation to apply to the item | mesh geometry; likely `numpy` (metric not defined upstream) |

The `.anm` reader is the strongest port: it is small, stdlib-only, and fills a gap the pack's existing tools
declare out of scope. The importer and grip finder depend on Blender and on donor assets / an undefined metric,
so they are leads rather than drop-in code.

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
- Whether the v6 `sb`/`sm` scale track maps cleanly onto a Blender armature scale channel was not tested.
- The ANM→Blender `(q3,q0,q2,q1)` / `(p0,p2,p1)` swap assumes the add-on's import convention (DayZ left-handed
  model space into Blender). Confirm the resulting pose is not mirrored before trusting it.
- The item-grip finder's similarity metric is undefined upstream; the 48 / 24 / 46-of-48 figures are an upstream
  claim, not a measurement here. Re-run the 46-of-48 round-trip before relying on it.
- `hand_rig.json`'s coordinates were not confirmed to be the `OFP2_ManSkeleton` frame used by this pack; the
  frame and units are inferred.
- Any change that widens `.anm` reading to a supported capability must be reconciled with the scope boundaries in
  `SKILL.md`; this harvest does not decide that.
