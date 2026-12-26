---
name: dayz-animation-pipeline
description: "Use when: DayZ animations, model.cfg AnimationSources, SetAnimationPhase, RTM, SEAnim, anim graph, CMD_Death, vehicle rider pose. Config-driven and skeletal. Not Blender .txa authoring: dayz-blender-animation; not Mixamo: dayz-mixamo-retarget."
---

# DayZ Animation Pipeline

Produce and modify DayZ animations end to end. DayZ has **two parallel animation systems**, and the single most common failure is conflating them. This skill keeps them straight, tells you exactly which parts run where, and refuses to confabulate the reverse-engineered formats.

## Dependencies

```bash
# py3d = DayZ fork of the pack, >= 1.6.0 (sealed wheel vendored in this skill).
# NEVER `pip install py3d` (PyPI = point-cloud lib) NOR git+upstream (without guards).
command -v python3 >/dev/null 2>&1 || { echo "ABORT: python3 is required to install the sealed DayZ py3d wheel" >&2; exit 1; }; python3 scripts/install_py3d.py
python3 -c "import py3d; assert getattr(py3d,'IS_DAYZ_FORK',False) and tuple(map(int,py3d.__version__.split('.')))>=(1,6,0), (py3d.__version__, py3d.__file__)"
```

Only the `.p3d` scripts need py3d; the SEAnim/RTM writers are pure Python. The assert
is not decoration: without it a wrong `py3d` installs silently and every geometry read
returns plausible garbage.

## The seam: what runs in the sandbox vs what needs Windows/GUI (anchor 1)

This matters more than any config detail. Claude runs in a Linux sandbox with no `P:\`, no DayZ Tools, no Workbench, no Object Builder. Be honest about the boundary in every plan — promising work Claude cannot run is the worst outcome.

- **Layer 1 — Claude produces directly (sandbox, text + Python):** `model.cfg` (CfgSkeletons, CfgModels, class Animations), `config.cpp` AnimationSources, the script wiring (SetAnimationPhase / GetAnimationPhase), item carry-IK registration, hide-on-attach. Fully deliverable here.
- **Layer 2 — Claude assists via interchange formats (sandbox Python + Blender headless):** generate or edit strict **SEAnim v1** (bridges to `.anm` via DayZATool) and unbinarized **RTM_0101/RTM_MDAT** with the Knowledge Pack's dependency-free `dayz-animation-formats` tool, plus keyframe authoring in Blender headless. `.anm`/BMTR remain unsupported here. (added 2026-12-17) One exception, outside the Pack's own tools: a full-body survivor clip **without events** can be written straight to `.anm`, and any survivor `.anm` read back with its `EVNT` chunk, with the third-party DayZ Animation Studio kit (`references/anm-direct-set6.md`, measured in game).
- **Layer 3 — user or computer-use only (Windows GUI):** Workbench compile (`.txa` to `.anm`), `FBXToRTMGui.exe`, Arma3ObjectBuilder export from interactive Blender, PBO signing, in-game test. Claude can drive these via computer-use when granted, or hand the user precise steps — but never claim to run them in-sandbox.
  A strict interchange round-trip is not evidence that DayZ accepts the converted animation; keep the DayZATool/Object Builder/DayZDiag gate.

Additional layer-specific notes from the LFQuad rider-pipeline sprint (2026-05-28):

- **Layer 1 — handlebar/steering-wheel rotation**: pure `model.cfg` with `source = "drivingWheel"` plus a two-memory-point axis. No `AnimationSources` entry. See `references/handlebar-and-steering-config.md`.
- **Layer 1.5 — scripted (Enforce Script)**: a `modded ActionGetInTransport` that snaps the player to the correct seat side using 4 memory points per seat (`pos_*_L/_R`) before `super.OnStartServer` runs. Fixes the >180° yaw spin from the wrong side. See `references/dual-entry-action-pattern.md`. Sandbox-deliverable.
- **Layer 1.5 — native directional in/out (DayZ 1.30 Exp)**: (added 2026-09-16, DayZ 1.30 Exp) [EXACT] vanilla now provides native directional boarding for single-track vehicles via `Transport.HasDirectionalInOutAction()` (`3_Game/Vehicles/Transport.c:903`) and `GetSeatAnimationTypeDirectional(posIdx, directionIndex)` (`Transport.c:916`), with the side chosen by a dot product in `ActionGetInTransport.c:81-100` (`seat = transport.GetSeatAnimationTypeDirectional(crewIndex, direction)`). Single-track vehicles also get a dedicated spring-smoothed 3rd person camera `DayZPlayerCamera3rdPersonVehicleMotorbike` (`DAYZCAMERA_3RD_VEHICLE_MOTORBIKE = 32`, `DayZPlayerCameras.c:20`, registered at `:63`). [DESIGN] For a custom vehicle that implements `GetSeatAnimationTypeDirectional`, the manual snap script above may be unnecessary; not measured. Details: `dayz-motorbikes/references/rider-animation.md`.
- **Layer 2 — IK pose from .p3d anchors → SEAnim**: 2-bone analytic IK on `OFP2_ManSkeleton` from 6 anchors (`scripts/ik_pose_to_seanim.py`). Produces SEAnim variants without a per-bone keyframer. **Critical caveat**: SEAnim rotations are rest-pose-relative, so the script needs `--rest-pose` extracted from a vanilla `.anm` via DayZATool to produce in-game-ready output; without it the output is positionally approximate. See `references/vehicle-rider-ik-pose.md`.

**The `.p3d` geometry an animation needs is NOT Layer 3 — don't punt it to Object Builder.** A config-driven animation needs a named selection to drive and (for rotation/translation) an axis = a pair of memory points; a skeletal bone is also a named selection. Adding/editing those and rebuilding the `.p3d` is sandbox work via the sibling p3d skills: `dayz-p3d-inspector` (extract → Recipe JSON → edit memory points / axis endpoints / selections → rebuild `.p3d`) or `dayz-model-pipeline` (py3d assembly, or from scratch). Run an external ODOL→MLOD converter first if the model is binarized (ODOL, not editable), and `dayz-p3d-audit` to verify winding and `Component01` naming. Honest caveats: py3d edits an MLOD `.p3d`, and authoring a brand-new selection that groups specific geometry leans on the model-pipeline/inspector context (memory points and the axis pair are trivially addable). So when a plan needs a selection or an axis, offer to do it in-sandbox — interactive Object Builder is a *preference*, not a requirement. For Layer 1 work the only true Layer 3 remnants are PBO signing and the in-game test.

When you produce a deliverable, say where it sits on this seam and what the user must run next.

## The wall you must always flag (anchor 3)

**Only one mod that modifies player/creature animations can be loaded at a time.** Loading two crashes the client/server — this is an Enfusion engine limit, not a policy. Any plan that ships a character/creature animation mod MUST warn the user it will conflict with every other animation mod on their server. (scoped 2026-09-28) That is a graph replacement; the child-`.asi` routes (weapons, and one vehicle class's rider: `references/vehicle-rider-ik-pose.md`) replace no graph file. This does not apply to config-driven object animation (Layer 1) — doors and levers are per-model and do not hit this wall.

## Cite-then-verify, because half this domain is reverse-engineered (anchor 2)

The RTM format carries an explicit Bohemia notice that it is internal and undocumented; the `.anm` format is proprietary. Community wikis disagree on edge details. So this skill labels every fact:

- **[VERIFIED]** — confirmed against a primary source actually read (PMC wiki model.cfg, an official repo, a working mod in this vault). Safe to act on.
- **[TBD-verify]** — reported by a secondary source or a single community guide, not confirmed. Before relying on it, open the real file (the user's `P:\` vanilla config, a vanilla `model.cfg`) and confirm. Never silently promote a [TBD-verify] to a fact.

When you cite a property/type/source in output, give the source. If you cannot verify and cannot reach the file, say so and mark it [TBD-verify] — do not invent a plausible config key to make a list look complete. This domain has burned us before (see the vault's `verificacion-outputs-multi-agente.md`).

## Decide which route you are on

Ask first: is this **object/prop animation** or **skeletal animation**?

| If the user wants… | Route | Read |
|---|---|---|
| A door, lever, wheel, turret, hatch, gauge, or any moving part of an object driven by a controller or by script | Config-driven (Layer 1) | `references/config-driven-animation.md` |
| An attached item to appear/disappear, or a carried item held with the right hand pose (including a held item that points the wrong way: turn the model, not the ikpose) | Item IK + hide (Layer 1) | `references/item-ik-and-hide.md` |
| A clip of your own that follows an item's draw with no pause (a flourish, a check) | Child `.asi` + `.anm` event + script (Layer 1.5) | `references/item-ik-and-hide.md` §A clip of your own right after an item's draw, with no pause |
| A character/infected/animal body animation, or a weapon animation | Skeletal — Enfusion `.anm` | `references/skeletal-anm-enfusion.md` |
| A legacy prop/man RTM animation, or to use FBXToRTM / Arma3ObjectBuilder | Skeletal — RTM | `references/skeletal-rtm.md` |
| Strict SEAnim v1 or unbinarized RTM read/write/inspect, bounded parsing or deterministic JSON | Interchange tooling | Knowledge Pack `tools/dayz-animation-formats/README.md` |
| To write an event-free survivor emote/action clip straight to `.anm`, or to read an `.anm` back and check its `EVNT` events | Direct `.anm` (third-party kit, Layer 2) | `references/anm-direct-set6.md` |
| To author keyframes from scratch or retarget in Blender | Authoring | `references/blender-authoring.md` |
| To apply Mixamo (or any FBX) mocap onto a rig — auto bone mapping, retarget, NLA — as a keyframe SOURCE for Layer 2 | Sibling skill | invoke `dayz-mixamo-retarget` (runs via Blender MCP); output feeds the SEAnim path below. Mixamo FBX download is manual (no API) |
| To know which tool does what, the walls, and signing | Tooling | `references/tooling-and-walls.md` |
| Anim graph / state machine for a creature or for the player; CMD_* commands; ASI structure; weapon state names (`FireCocked`, `ReloadMagazineDetach`); Workbench Animation Editor `#eventtable` mechanism | Anim graph (Layer 2/3) | `references/anim-graph.md` |
| Player skeleton bone catalog by zone (core/legs/arms/IK helpers/weapon attachment); `RightHand_Dummy`, `LeftHand_Dummy`, `EntityPosition`, `LookAt`; twist bones at every joint and the measured 148-bone parent table (`references/ofp2-manskeleton-parents.txt`); the frame an ikpose keys `LeftHandIKTarget` in, and which SEAnim axis is a held object's vertical | Skeleton bones | `references/player-skeleton.md` |
| Body pose of a vehicle driver/passenger from data (seat + grips + footpegs anchors) without per-bone keyframing | Data-driven IK + SEAnim (Layer 1 + 2 hybrid) | `references/vehicle-rider-ik-pose.md` |
| Handlebar or steering-wheel rotation driven by `drivingWheel`; axis from two memory points; cross-contract with rider IK angular range | Layer 1 config | `references/handlebar-and-steering-config.md` |
| Get-in action that snaps the player to the correct side of the seat before the engine plays the climb-on animation, killing the >180° yaw spin from the wrong side | Layer 1.5 scripted | `references/dual-entry-action-pattern.md` |
| `.p3d` named selections that drive action raycasts (seat, handlebar grip, door handle) with interactive painter + adjacency-dilation refiner | Sandbox tooling pattern | `references/selection-painter-for-actions.md` |
| How a custom weapon sits in the hands / ADS: weapon-side memory-point pattern (`eye`, `usti/konec hlavne`, axes) validated vs a vanilla reference, bore/ADS lines, estimated hand zones, grip parity overlay | Weapon-in-hands (Layer 1 + sandbox tooling) | `references/weapon-in-hands.md` + `scripts/weapon_grip_viewer.py` |
| Author a weapon animation interactively: pose the vanilla skeleton + weapon with IK handles + a keyframe timeline, get an offline preview, export SEAnim | Weapon-anim authoring viewer (Layer 2 interactive) | `references/weapon-anim-authoring-viewer.md` |
| Author a complete custom PLAYER weapon animation end-to-end (Blender `.txa` → Workbench `.anm`; per-weapon `.asi` `WeaponOperations.<RigKey>.<State>` map; `AddItemInHandsProfileIK` + `AddItemBoneRemap` binding; ikpose vs weapon-states vs action-anim artifacts; vanilla AKM frame budget; conflict-free-across-mods ASI route; reloadAction is legacy; RPT failure catalog) | Weapon-anim complete (Layer 2/3) | `references/weapon-anim-blender-complete.md` |
| In-sandbox `.p3d` edit / rebake via py3d 1.0.0 (selections, memory points, frame flip) where Object Builder "cannot read" or selections silently empty are real risks | Sandbox tooling quirks | `references/py3d-1.0.0-quirks.md` |

Most requests that say "animate X in DayZ" where X is an object are Layer 1 and never touch RTM/anm. Confirm before reaching for the heavy skeletal path.

## Layer 1 workflow (the high-certainty core)

This is what Claude can fully deliver in-sandbox. Read `references/config-driven-animation.md` for the exact properties, then:

1. **Model the motion.** Which named selection in the `.p3d` moves, around/along which axis, driven by what. An axis is two memory points; a hide needs none. If the `.p3d` doesn't yet have that selection or the axis memory points, add them in-sandbox with `dayz-p3d-inspector` / `dayz-model-pipeline` — don't send the user to Object Builder for it.
2. **Declare the skeleton and animation** in `model.cfg`: a `CfgSkeletons` entry listing the bones (named selections), and a `CfgModels` entry with `skeletonName` and a `class Animations` block (type `rotation*`/`translation*`/`hide`, with `source`, `selection`, `axis`/`begin`+`end`, `minValue`/`maxValue`, `angle0/1` or `offset0/1`).
3. **Wire the source** in `config.cpp` `class AnimationSources`: `source = "user"` for script control (with `animPeriod`, `initPhase`), or an engine source (`wheel`, `reload`, …) that needs no AnimationSources entry.
4. **Drive it from script** with `SetAnimationPhase("<animClassName>", phase)` on the right server/client side and the right lifecycle event.
5. **Verify names match exactly** across `model.cfg`, `config.cpp`, and the script call — a typo is the most common silent failure. Generate the `model.cfg` with `scripts/gen_model_cfg.py` to avoid hand-typo drift.

Output `.cpp`/`.c` files to the project's compilable folder; never invent vanilla paths — double-backslash texture/model paths and confirm against the user's data.

## Layer 2 workflow (programmatic intermediate authoring)

`scripts/seanim_writer.py` remains a legacy project helper.
For new format work, prefer the Knowledge Pack's strict
`tools/dayz-animation-formats/` package. Its verified public API is:
`read_seanim[_bytes]`, `write_seanim[_bytes]`, `read_rtm[_bytes]` and
`write_rtm[_bytes]`; the CLI is
`python -m dayz_animation_formats inspect FILE`.

The strict tool supports complete SEAnim v1 channels, modifiers, notes and
float32/float64 precision, plus one unbinarized `RTM_0101` block optionally
preceded by `RTM_MDAT`. It rejects unknown flags/blocks, malformed counts,
truncation, invalid UTF-8/NUL fields, non-finite values, wrong RTM bone order
and trailing bytes. It does not read or write `.anm`/BMTR.

`references/weapon-anim-authoring-viewer.md` is the interactive viewer route
for weapon authoring (IK handles + timeline + offline preview + SEAnim
export). The viewer reads `bone.quaternion` directly, so the
`positions_to_local_rotations` stub is not on its path.

For skeletal work Claude can take you partway. Read `references/skeletal-anm-enfusion.md` and `references/blender-authoring.md`, then:

1. Author or edit keyframes — either Blender headless (`bpy`) against the DayZ skeleton, or by writing strict **SEAnim v1** / unbinarized **RTM_0101** through `dayz-animation-formats`. A third source: retarget Mixamo/FBX mocap onto the DayZ skeleton with the `dayz-mixamo-retarget` skill, then treat the baked action as the keyframe input here (mind its rest-pose caveat).
2. Hand the intermediate to the closed converter the user runs: SEAnim → `.anm` via **DayZATool** (`--generate-anim`), or FBX → `.rtm` via **FBXToRTMGui.exe**, or `.txa` → `.anm` via **Workbench**.
3. Bone names MUST match `OFP2_ManSkeleton` exactly or the RPT logs `Bone X doesn't exist`. Verify the target skeleton's bone list before authoring.

The pure-Python RTM writer was cross-read by external Arma3ObjectBuilder 2.5.1
with first-party motion, phases, metadata and transforms preserved. A3OB is a
GPL external oracle only; no A3OB source is imported or redistributed.

## Animating a sub-piece of a proxy requires separating it (added 2026-05-23)

`model.cfg` rotates/translates whole selections/proxies. To animate a SUB-PIECE of a proxy
(e.g. one moving part within a proxied attachment), separate it into its own proxy/selection —
you cannot animate part of a proxy's geometry in place. Also: a derived mod that inherits the
base's `.p3d`/`model.cfg` needs its OWN `.p3d` + `model.cfg` + `model=` entry to rig new
animations; inheriting the config alone won't bind a new skeleton/anim. (SP-004, LL-012)

## Sprint 2026-05-28: vanilla-verified anim graph + skeleton additions (anchor 4)

The two newest references (`anim-graph.md`, `player-skeleton.md`) are the result of a vanilla-verification sprint against unpacked `DZ/` + `SurvivorAnims/`. They cover the gap this skill had: the **anim graph / state machine** layer where creature behavior and player weapon states actually live. Read them when:

- The user wants to **animate a creature** (animal/infected/predator) and needs commands, variables, terrain alignment, or the special `EntityPosition`/`LookAt` bones → `references/anim-graph.md` first, `references/player-skeleton.md` for bone names.
- The user wants to **author or modify a weapon/item animation** and needs the real state path (e.g. `WeaponOperations.ErcRas.FireCocked`) or the right hand/left hand anchor bones → both references.
- The user wants to **open the player graph in Workbench Animation Editor** (`#eventtable` removal trick) → `references/anim-graph.md`.

### Things community tutorials get wrong (correct them on output)

These corrections come from the same sprint. State them when the user repeats the tutorial naming, so they don't ship the wrong identifier:

- "Entity Position" / "Pin Look At" → real bones are `EntityPosition` and `LookAt` (no `Pin`, no spaces).
- "right hand dummy" → `RightHand_Dummy` (PascalCase + underscore).
- "cmd death" / "cmd success" / "cmd attack" → `CMD_Death`, `CMD_AttackSuccess` (not `CMD_Success`), `CMD_Attack` — UPPER_SNAKE with `CMD_` prefix.
- `discrete = 1` / `discrete = 0` → the model.cfg property is `isDiscrete`.
- `skeletonAnims.xml` / `skeletonanim.xml` → the vanilla file is `skeletons.anim.xml` (literal, with the dots). (added 2026-09-16, DayZ 1.30 Exp) [CHANGELOG] the 250 global bone limit is removed in 1.30 and the global bone index is derived from the bone name instead of the value in `skeletons.anim.xml`; the changelog says most of that file is now unused except the `lod` attribute and bones missing from the `.xob`. [EXACT] In the 1.30 file only `EntityPosition` still carries an `index` attribute; the other bones are bare `<bone name="..."/>` entries (`exp\anims_cfg\DZ\anims\cfg\skeletons.anim.xml:986-1045`, 1336 lines in total).
- "weapon cocked" / "mag remove" as state IDs → the real state names are `FireCocked` and `ReloadMagazineDetach`. `BulletChambered` is not a state name — chambering is done by command (`CMD_Reload_Chambering`, `CMD_Reload_ChamberingFast`).
- "reload is additive" → REFUTED by vanilla: `CMD_Modifier_Additive` is for sickness/cough/sneeze modifiers, not reload. Reloads use dedicated commands with no additive flag. Authoring convention in Blender may animate only torso/arms, but the engine does not blend it as an additive layer at runtime — verify how the vanilla weapon graph closest in feel transitions in/out of the state before assuming.

## Caveats from the LFQuad rider-pipeline sprint (anchor 5, added 2026-05-28)

Three operational gotchas that bit during the LFQuad work. Add to your context when authoring or extending this skill, or when writing sandbox tooling for animation work.

### LL-edit-tool-truncation (reproduced again)

The Edit tool truncates `new_string` silently around 5–8 KB when the target path lives on OneDrive or under `LocalCache\Packages\Claude_*\…\<skills>\` (plugin mount: `skills-plugin`). The file is written but the second half is cut off; no error is raised. Read-after-write looks normal in chat until you read the file from the host and see it ends mid-line.

Mitigation when patching this skill (or any skill in the plugin mount):

1. Write the new block to `/tmp/<name>.md` with a bash heredoc.
2. Validate with `py_compile` (for scripts) or `wc -lc` plus a manual check that the tail matches the intended end of the block.
3. Copy from `/tmp/` to the destination with `open(dst, 'w').write(src)` in a Python heredoc — NOT `bash cp` if the destination is OneDrive (LL-onedrive-write-safe).
4. Read the destination back with the Read tool (host-direct) and assert the tail matches what you wrote.

This skill prefers heredoc-bash + Python writes specifically because of this bug. If you find yourself reaching for `Edit` on a `references/` file that is more than ~5 KB, stop and use the bash route.

### LL-baked-viewer-reuse

Re-parsing a 10+ MB `.p3d` with py3d in the bash sandbox commonly exceeds the 45 s timeout. Building viewers / painters / pose tools on top of py3d from scratch is slow and fragile.

Faster pattern: if any HTML viewer for the same `.p3d` already exists (output of `dayz-3d-viewer` or `dayz-p3d-inspector`), it contains the geometry base64-encoded in a `const DATA = "..."` literal. Reuse that DATA block: decoding it takes ~1 s vs ~30 s of py3d parsing.

Tell users this when they ask "can you make a new viewer for this model?" — first check whether an existing viewer's DATA can be lifted, only fall back to py3d when no prior viewer exists or the geometry has changed.

### LL-overlay-vs-lighting

In Three.js viewers that use PBR + environment map for the base geometry, overlay meshes (selection brushes, anchor markers, axis visualizers) drawn with `MeshStandardMaterial` get dimmed enough to be effectively invisible against chrome or dark plastic.

Two fixes, both required:

- Use `MeshBasicMaterial` (unlit) for overlays, with saturated high-luminance colors (yellow `0xffe000`, green `0x00ff66`, blue `0x33bbff`).
- Inflate the overlay mesh's vertices 5 mm along their per-vertex normal so it wins the z-fight against the base. Without this the overlay flickers in/out as the camera moves.

Applies to any sandbox tooling this skill or its consumers produce. Cross-ref: `selection-painter-for-actions.md` covers this in the painter context.

## py3d 1.0.0 quirks for in-sandbox `.p3d` writes (anchor 6, added 2026-05-29)

(historical — the pack fork, py3d 1.6.0 or later as this skill requires, supersedes these quirks; see
`references/py3d-1.0.0-quirks.md` header.)

The Layer-1 scripts this skill ships (or this skill's consumers write on top
of) edit `.p3d` files in-sandbox via py3d 1.0.0. Five quirks of that version
silently corrupt the output unless handled; a sixth pattern (frame
auto-detect when re-baking) is required for any project that has more than
one coordinate frame for the same model. All six are extracted from the
LFQuad rider-pipeline sprint (2026-05-28, LL-055 + LL-056).

Full detail and reference implementations in `references/py3d-1.0.0-quirks.md`.
Summary so a plan can flag them without re-reading the ref:

1. `py3d.Selection()` constructor requires `(points, faces)` positional args
   — the no-arg form silently produces empty selections.
2. Weights are `int`, not `float` — `1.0` corrupts the byte stream and
   Object Builder reports "cannot read".
3. Material name lookup is case-sensitive in py3d but DayZ vanilla `.p3d` uses
   lowercase; normalize on lookup with `.lower()`.
4. Memory points must be **overwritten in place** when the name already exists
   in the LOD (very common when extending a vanilla model); appending duplicates
   silently degrades to the vanilla value (LL-056).
5. Selections must be rebound (`py3d.Selection(lod.points, lod.faces)` after the
   last grow) when the script adds memory points or vertices, otherwise the
   selection references go stale.
6. A rebake script that crosses authoring and production frames must accept
   an explicit `--frame {plusZ|minusZ|auto}` and auto-detect from the bounding
   box (LL-054). Hard-coding the flip silently mirrors output for the other
   frame.

When you produce a plan that writes a `.p3d` (selections, memory points,
properties), name these six explicitly as criteria the script must satisfy
(R26 fixtures). Validation gate after the write: round-trip the file with
`py3d.P3D(open(path, "rb"))` (there is no `py3d.read_p3d`) or `dayz-p3d-inspector`
`extract_recipe`, and assert non-empty
selections, exact memory-point coords, and unchanged material count. If any
check fails, restore from backup before iterating — the failure modes here
cannot be "tweaked out" of a corrupted file.

Cross-references already covered in this skill:

- `vehicle-rider-ik-pose.md` §"Frame-of-reference caveat" addresses Quirk 6
   from the pose side (the anchor placement step). The rebake step is what
   Quirk 6 covers; both must agree on the frame in use.
- `selection-painter-for-actions.md` §"Pipeline (start to finish)" step 6
   calls into a `p3d_update.py`-style writer that needs all five quirks. The
   LFQuad case (`LFQuad_dev/task4_handoff/p3d_update.py`) is the canonical
   reference.
- `dual-entry-action-pattern.md` §"Bail-out for non-LFQuad" relies on
   `crewdriver` / `crewcodriver` having been overwritten in place (Quirk 4).
   If the rebake step skipped that, the modded action silently sees vanilla
   positions and L/R routing degrades.
- `dayz-debinarizer-inspector-memory-selection-bugs.md` (vault knowledge note)
   covers an adjacent failure mode on the READ side: ODOL → MLOD round-trip can
   preserve selection names but lose membership (LL-018). py3d 1.0.0 Quirks 1,
   2 and 5 reproduce a *similar* symptom on the WRITE side: name present,
   body empty or corrupted. If you see name-present-body-empty after either
   step, check the matching skill before assuming the source `.p3d` is wrong.

## Locomotion in scripted commands: driving the vanilla graph (added 2026-06-11, measured on 1.30 Exp 2026-10-06)

Origin: LFSlidingFloor POC-A4, verified in-game 2026-06-10. `HumanCommandScript` exposes the overrides `int GetCurrentStance()` / `int GetCurrentMovement()` (human.c:1238-1247, "Override this!") without ANY vanilla script call-sites: ENGINE queries them, and player graph reproduces reported locomotion during COMMANDID_SCRIPT. Overriding `GetCurrentMovement()` returning `DayZPlayerConstants.MOVEMENT_RUN` (dayzplayer.c:647) made character RUN while a scripted command translated them (without override it showed locomotion inherited from previous command). Modulable by state (IDLE/WALK/RUN/SPRINT, dayzplayer.c:645-648) without magic IDs. (qualified 2026-10-06: on DayZ 1.30 Exp, with this override alone LFSkateboard's ride command left the vanilla graph on the idle clip (test R1); with the override plus a `MovementSpeed` written every `PreAnimUpdate` (test R1c) the walk, run and sprint sources played. That comparison points at the write without isolating it; measured below, with its limits.)

(Reasons here corrected 2026-10-04 in the next paragraph; original text kept.) DISCARDED routes to drive player vanilla graph from a scripted command: `PreAnim_CallCommand` (0 call-sites in vanilla script, graph command IDs undocumented) and `PreAnim_SetFloat/SetInt` (vanilla graph variable IDs are not exposed to script). Those APIs do work with CUSTOM graphs defining their own variables (BI sample Test_ScriptCmdSwim brings its own).

(corrected 2026-10-04, LFSkateboard) [EXACT][CLAIM-ANIM-VANILLA-VAR-BIND-130] The reasons given above for discarding `PreAnim_SetFloat/SetInt` and `PreAnim_CallCommand` rest on one false assumption, that script cannot get the graph's IDs: it gets them by NAME. On `Human.GetAnimInterface()` (`exp/scripts/scripts/3_Game/human.c:1420-1421`, commented "usable in HumanCommandScript implementations"), `HumanAnimInterface` binds a variable with `BindVariableFloat/BindVariableInt/BindVariableBool(string pVariable)` (`human.c:313-315`), a command with `BindCommand(string pCommandName)` (`human.c:309-310`, "returns command index") and a tag with `BindTag(string pTagName)` (`human.c:318`). The vanilla player graph declares variables such as `MovementDirection`, `TurnAmount` and `Lean` (`exp/anims_workspaces/DZ/anims/workspaces/player/player_main/player_main.agr:11,21,88`) and its commands in a `Commands` block (`player_main.agr:211-419`, for example `CMD_Action` at `:218`). A shipped third-party command does this on the vanilla graph: SIBNIC's gunner binds `Stance` (declared `AnimSrcGCTVarInt Stance` at `player_main.agr:16`) with `BindVariableInt` and forces it with `PreAnim_SetInt` in `OnActivate` (`skills/dayz-vehicles/references/gunner-shoot-from-vehicle.md:48-51`). `PreAnim_CallCommand` still has 0 call-sites in vanilla script, which only means vanilla shows no example. Both routes have since been measured in game (next paragraph, 2026-10-06): the binds hold on the server and on the owner client, `PreAnim_CallCommand(CMD_Jump)` takes the graph into its jump-and-fall state machine, and `MovementSpeed` written every `PreAnimUpdate`, with a matching `GetCurrentMovement()`, gets the walk, run and sprint sources. [DESIGN] Still not measured: whether a `MovementDirection` written every `PreAnimUpdate` survives the graph's own update of that variable, the `AnimSrcNodeVarUpdate` with `UpdateOnInit 1` / `UpdateOnMainPath 1` (`exp/anims_workspaces/DZ/anims/workspaces/player/player_main/Locomotion.agf:9481-9488`), so a continuous lean blend driven from script is still a design.

(measured 2026-10-06, LFSkateboard test R1c: DayZDiag 1.30.164014 Exp, server and one client on one machine) [EXACT][CLAIM-ANIM-VANILLA-GRAPH-INGAME-130] A skateboard ride `HumanCommandScript` on the vanilla player graph, with a child `.asi` swapping the locomotion and jump clips:

- **The binds hold on both sides.** `OnActivate` bound `MovementSpeed`, `MovementDirection` and `LookDirX` with `BindVariableFloat`, `Stance` with `BindVariableInt`, `Look` with `BindVariableBool`, `CMD_Jump` and `CMD_Land` with `BindCommand`, and `TagFall` with `BindTag` (all declared in `player_main.agr:6,11,16,26,34,245,263`; the tag at `Locomotion.agf:1067`). The 12 bind lines of six rides, server and owner client, all returned the same ids and none returned −1: `MovementSpeed` 0, `MovementDirection` 1, `Stance` 2, `Look` 4, `LookDirX` 6, `CMD_Jump` 11, `CMD_Land` 17, `TagFall` 108504. Bind by name every time anyway; nothing here says those numbers are stable across builds.
- **`PreAnim_CallCommand(CMD_Jump)` takes the graph into `FallMaster`.** The command called it once at the ollie's pop and polled `PrePhys_IsTag(TagFall)` (`human.c:1310`) on every air tick. `TagFall` tags `FallMaster` (`Locomotion.agf:1065-1067`), the state machine that holds the jump states and also the fall and landing states; the master enters it on `IsCommand(CMD_Jump) || IsCommand(CMD_Fall)` (`Master.agf:293`, state `Falling` at `:102-104`). The tag was seen in both landed flights on the server and in both on the client, and also in the flight of the test's first cycle, whose build left the body on the ground (`dayz-physics-engine`, Player CCT), so it followed the command, not the physics. The probe reads only the tag. That the machine started in a jump state comes from the graph, not from the measurement: the jump states start on `IsCommand(CMD_Jump)` (`Locomotion.agf:1134`, `:1148`, `:1162`) and the other entry states on `CMD_Fall` or `CMD_Restrained_Fall` (`:1077`, `:1085`, `:1120`, `:1127`), which this command never called. Which state played was not read.
- **`MovementSpeed` written every `PreAnimUpdate`, with a matching `GetCurrentMovement()`, gets the walk, run and sprint sources.** The graph chooses idle or movement on `MovementSpeed` (`StanceMaster`: `IdleLow` on `!Raised && MovementSpeed == 0`, `MovementLow` on `!Raised && MovementSpeed > 0`, `Locomotion.agf:6640,6650`; declared 0-3 at `player_main.agr:6`). The command wrote 0 stopped, 1 rolling, 2 pushing and 3 pushing with Shift, and returned the matching `MOVEMENT_*` from `GetCurrentMovement()`; with both, the walk, run and sprint sources played, once their clips carried the events of the next subsection. R1c does not separate the two inputs. The build of the same command tested the night before (test R1) had the same `GetCurrentMovement()` override, the same locomotion clips (byte-identical) and the same locomotion lines in its `.asi`, and wrote no `MovementSpeed`: the owner's pelvis stayed inside the idle clip's band, 0.894-0.927 m over 994 state lines, 292 of them moving at 1 m/s or more (217 sprinting), where those clips, which had no events, would have frozen in the walk, run or sprint sources. So the override alone left that graph on idle. The two builds also differ in other writes (`Stance`, `Look`, `LookDirX`, the jump and land commands), so the comparison points at `MovementSpeed` without isolating it: write both.
- [DESIGN] `MovementDirection` was bound and written (the lean × 85), but the test lap leaned only while pushing, so there were no rolling samples at full lean and its continuous blend was not isolated.

### A clip that replaces a walk, run or sprint source needs the foot events of its sync line (measured 2026-10-06)

[EXACT][CLAIM-ANIM-SYNC-EVENTS-130] The vanilla erect walk, run and sprint sources are sync sources: `AnimSrcNodeSourceSync WalkFSrc` plays `Locomotion.WalkF` on `SyncLine "Walk"`, and `RunFSrc` and `SprintFAnim` play `Locomotion.RunF` and `Locomotion.SprintF` on `SyncLine "RunSprint"` (`exp/anims_workspaces/DZ/anims/workspaces/player/player_main/Locomotion.agf:9463-9467`, `:5427-5431`, `:6096-6100`; the file holds 115 sync sources, 34 of them on `Walk` and 15 on `RunSprint`). The idle is a plain `AnimSrcNodeSource IdleAnim`, with no line (`:11977-11981`). The graph names its sync table at `player_main.agr:3`, and the lines are defined there by foot events:

| line | events, in cyclic order (normalized time) | `exp/anims_workspaces/DZ/anims/workspaces/player/Player_SyncTable.asy` |
|---|---|---|
| `Walk` | `RFootDown` 0.25, `LFootUp` 0.31, `LFootDown` 0.85, `RFootUp` 0.9 | `:23-42` |
| `RunSprint` | `LFootUp` 0.15, `RFootDown` 0.4, `RFootUp` 0.6, `LFootDown` 0.9 | `:43-62` |

The vanilla clips carry them as events inside the `.anm`: `p_erc_walkF.anm` has `RFootDown`, `LFootUp`, `LFootDown` and `RFootUp` at frames 8, 12, 24 and 27, `p_erc_runF.anm` has `LFootUp`, `RFootDown`, `RFootUp` and `LFootDown` at frames 5, 9, 15 and 19, both with `Step` and `SoundAttachment` events beside them, and `p_erc_idle.anm` has no events (`DZ/anims/anm/player/moves/unarmed/`, mapped at `player_main.asi:3333-3334`, `:3273-3274` and `:3237-3238`; read in a P: drive copy from an earlier build, since the 1.30 Exp extract carries no `.anm`).

- **Without the events the logged pose stopped moving.** In test R1c a child `.asi` mapped `Locomotion.Erc.WalkF`, `WalkFL` and `WalkFR` to three rolling clips and the `Erc` `RunF` and `SprintF` lines to one push clip, all generated without events, while the command drove the locomotion through `MovementSpeed` (previous paragraph). The owner's pelvis read the same (x, y) = (−0.0569, 0.9386) m on 50 of 53 state lines, rolling, pushing and turning at 0.5-6.5 m/s with the lean going from −1 to +1; the head's (x, y) did not change either (49 of those lines identical, the other at the sixth decimal), and the front foot stayed 8-9 cm under the deck. The three other lines fell in the ollie's flight and in the 0.6 s after its landing. The log carries only the model-space x and y of the pelvis and the head and the toe-to-deck distances, not rotations or the rest of the skeleton, and nobody looked at the pose: a locomotion clip held still is the reading these numbers fit, not an observation of the whole skeleton.
- **With the four events of the line, the pose moved.** The next build added the four events of their line to those four clips and to the charge clip of the crouched lines, and changed nothing else but a gravity switch for the flight, which does not touch the lines on the ground: the pelvis moved between 0.86 and 1.17 m over 153 lines with 152 distinct values, and the front foot sat on the deck (median 0 mm). The idle clip has no events either, and it animated in R1 and in this second cycle.
- **The fix, measured for `Walk` and `RunSprint` only.** Give a clip that replaces a `Walk` or `RunSprint` source the four foot events of that line, in the line's cyclic order. The table defines 13 lines, and the others carry other events or other orders: `Turn` has four `Turn*` events, `Transitions` only `TransitionIn` and `TransitionOut`, `TurnCro` three `TurnCroFoot*` (`Player_SyncTable.asy:123-170`). A clip that replaces a source on another line needs that line's events, read from the node's `SyncLine` and the table; none of those was tested. The 28-frame rolling clips carried their events at the line's phases (frames 7, 9, 24, 25). The 63-frame push clip carried `RFootDown` and `RFootUp` around the pushing foot's contact as the project measured it (down at frame 34, up at 39), which puts `RFootDown` at 0.54 instead of the line's 0.4, and it played too. A clip with the events out of order was not tested. On the SEAnim → DayZATool route, write each event as a SEAnim note named `RFootDown||-1`. DayZATool wrote each such note into the `.anm` as an event with the same three fields the vanilla foot events carry: the name, an empty string and −1. `dayz-animation-formats` reads and writes SEAnim notes. Before a test, check that the built `.anm` holds the event names (plain ASCII inside its `EVNT` chunk): the clips of the build that stopped moving had no `EVNT` chunk at all. The DayZ Animation Studio reader lists them (`references/anm-direct-set6.md`).

### `Raised` under a scripted command: the raised-fists idle, and a weapon raised under one (2026-10-06 to 2026-10-09)

[EXACT][CLAIM-ANIM-HCS-RAISED-IDLERAS-130] (in game, DayZ 1.30.164014 Exp, LFSkateboard, 2026-10-06/07) A ride `HumanCommandScript` whose child `.asi` has no `ErcRas` or `CroRas` lines sometimes started in the vanilla raised-fists idle. The graph's idle for a raised stance is the `StanceMaster` state `IdleRas`, which starts on `Raised && MovementSpeed == 0` (`exp/anims_workspaces/DZ/anims/workspaces/player/player_main/Locomotion.agf:6620-6623`, the condition at `:6623`; the same machine's `IdleLow` and `MovementLow`, after it at `:6637-6650`, start on `!Raised`), and `Raised` is a graph bool, 0 by default (`player_main.agr:49-51`). These lines are from the 1.30.164014 Experimental extraction; `Locomotion.agf` and `player_main.agr` have the same lines in the 1.30.164200 extraction (checked 2026-10-28), and there is no 1.29 line to compare them with: the workspace on the P: drive is in another format, with no `.agf`.

(claim: CLAIM-ANIM-HCS-RAISED-FALSE-FIX) The cause and the fix are LFSkateboard's, plausible, not verified in game. Its reading: the move command leaves `Raised` set, and the `StanceMaster` then enters `IdleRas`. Its fix: bind `Raised` with `BindVariableBool` in `OnActivate` (`3_game/human.c:315`) and write it false with `PreAnim_SetBool` on every `PreAnimUpdate` (`human.c:1294`, among the functions usable in `PreAnimUpdate` or `OnActivate`, `:1290`); lines of 1.30.164.200, `:296` and `:1263-1267` in 1.29. The owner played several builds carrying the fix and saw no raised-fists start, but did not confirm that case explicitly. The automated check through the MCP bridge verified only the bind (it returned 9, not −1): it could not raise unarmed fists, since `weapon_raise` answered `no_weapon_in_hands` and `input_trigger` with `UATempRaiseWeapon` answered `input_locked`.

[EXACT][CLAIM-ANIM-HCS-WEAPON-LIFT-NULL-130] (in game, DayZ 1.30 Experimental, LFSkateboard R1f, reported 2026-10-09) A weapon can be raised and fired under a `HumanCommandScript` main command: the bridge's `weapon_raise` and `weapon_fire` worked once the command's `GetCurrentStance()` returned `STANCEIDX_RAISEDERECT`. While the weapon is raised, though, vanilla's lift check throws a NULL VM exception each time it runs: `Weapon_Base.LiftWeaponCheckEx` (`4_world/entities/firearms/weapon_base.c:1679`) takes the move command from `player.GetCommand_Move()` (`:1726`) and passes it to `ApproximateWeaponLiftTransform` (`:1778`; declared at `:1592`), which calls `IsChangingStance()` on it with no null check (`:1653`). `GetCommand_Move` is native (`3_game/human.c:1481`) and, like the other `GetCommand_` getters (`GetCommand_Script`, `:1626-1627`, "if current command is action"), returns the command only while it is the current one, so under any other main command it returns null. A test verdict that reads only its own log lines misses these exceptions: 241 of them went unnoticed in the F0 probe. Lines of 1.30.164.200; in 1.29 `weapon_base.c:1657`, `:1704`, `:1756`, `:1570` and `:1631`, and `human.c:1447` and `:1592-1593`.

### A command class in `4_World`, started twice, crashes the exit (measured 2026-10-07, open)

Started two or more times, a `HumanCommandScript` subclass declared in `4_World` crashed every orderly exit of client and server, the project's ride command and an empty class alike; the empty class declared in `3_Game`, or started once, exited clean (DayZDiag 1.30.164014 Exp, LFSkateboard). The cause is not known. The measurements, what is interpretation, and the workaround the project adopted (a thin `3_Game` shell that forwards to a `Managed` logic object in `4_World`, still being verified when reported): `dayz-mod-workflow` `references/error-catalog.md`, E23.

### Scripted turns and a backwards glance

**SP-493.** When a scripted ride drifts sideways only while looking back, log heading, body orientation and requested yaw on the same tick. The vanilla `HeadingModel` can delegate to `DayZPlayerImplementHeading.RotateOrient` (`4_world/entities/dayzplayerimplement.c:1635-1715`). It unwraps the angle using the previous difference and can rotate the body beyond a gap of `0.95 * Math.PI` (`dayzplayerimplementheading.c:64-114`). Per-tick `SetHeading` alone did not prevent that turn in a 1.30 Exp ride.

[DESIGN] Compare straight ahead, just below the limit, just above it and crossing the wrap point in both directions. Check body orientation and the actual path. Preserve the rest of vanilla heading processing if constraining the view. <!-- claim: CLAIM-QUEUE-493-DAYZ-ANIMATION-PIPELINE -->

## [2026-06-28] CORRECTION to anchor 3 — the wall is GRAPH-replacement, not weapon anims [VERIFIED-vanilla]

The wall in anchor 3 ("Only one mod that modifies player/creature animations can be loaded at a time") applies ONLY to mods that REPLACE the player/creature animation GRAPH (`player_main.aw`/`.agr`, e.g. Expansion-Animations). It does **NOT** apply to custom WEAPON animations authored via the ASI route.

A custom weapon animation reaches the engine through three decoupled, per-item layers, none of which edits the graph: author `.txa`→`.anm`; a per-weapon `.asi` (`$animsetinstance`) maps `WeaponOperations.<RigKey>.<State>`→`.anm` inheriting `player_main_rifle.asi`→`player_main.asi`; and Enforce Script binds it per item via `AddItemInHandsProfileIK(itemClass, asi, behavior, ikPose.anm, weaponStates.anm)` (`dayzplayer.c:243`) + `AddItemBoneRemap`. Because binding is per-item and never replaces `.agr`/`.aw`, **multiple weapon-anim mods are conflict-free across mods**. (added 2026-09-16, DayZ 1.30 Exp; corrected 2026-09-28) [EXACT] **The vehicle graph is readable text, and was in 1.29 too**: DayZ 1.30 ships it as Enfusion Config `Vehicles.agf` (`DZ\anims\workspaces\player\player_main\Vehicles.agf`, 3654 lines), 1.29 as the text `Vehicles.agr` in the old `$AnimGraph 7` format (this paragraph used to call vehicles an opaque binary exception; evidence in `references/anim-graph.md` §Vehicles.agf). Rider anims map via `.ast` columns (`Jawa_05`, `Jawa_Bitrak` in `player_main.ast:1119-1120`) and `.asi` bindings (`Vehicle.Jawa_05.*` in `player_main.asi:5088`). A custom vehicle can inspect or borrow from the vanilla motorbike state machine (`MotorBikeSTM`); extending it means shipping vanilla-path graph files (`references/tooling-and-walls.md` §Named Filesystems for Mods). A per-vehicle rider pose through a child `.asi` swap, with no graph change, works standing and riding, with clips we generate (measured in game on the H2R 2026-09-28; remote observers and the edge cases still open): `references/vehicle-rider-ik-pose.md` §Per-vehicle pose without a graph change and §Own clips on the rider (the steering poses span +/-45 degrees of wheel angle on every bike; DayZATool clips play as absolute poses, so transitions are written whole). [DESIGN] Whether two graph-replacing mods can now coexist has NOT been measured: the one-graph-mod wall of anchor 3 stands until someone loads two and reports. Source extraction: `E:\DayZ-Exp-Extract\1.30.164014\exp\anims_workspaces\` (see the `dayz-motorbikes` skill for the rider/vehicle side).

Practical rule: when the user's plan is a custom WEAPON animation, do NOT warn about the one-anim-mod wall — it is a false blocker. Keep the wall warning for character/creature/player-GRAPH-replacing mods only. See `references/weapon-anim-blender-complete.md` for the full binding contract, frame budgets, and the `ikpose_*`/`reloadAction` verified facts.

## scripts/ index (added 2026-07-06 — previously unreferenced)

Viewer-pipeline scripts shipped in `scripts/` but not referenced elsewhere in this file, in the order they run. They pass their files through `DAYZ_ANIM_SCRATCH` (default `<tempdir>/dayz-anim-pipeline`), except `seanim_export.py`, which takes paths as arguments; the FBX and `.p3d` paths are set at the top of the scripts that read them. Run the Blender steps as `blender -b --python-exit-code 1 --python <script>` and stop at the first non-zero exit: without the flag an uncaught Python exception still exits 0.

- `scripts/fbx_extract.py` — Blender headless: dumps the BI rig FBX (`animation_rig_character.fbx`) to `rig_raw.json` — per-bone rest world matrices (Blender Z-up), parents, lengths, the `Male_body` mesh, plus every empty's `matrix_world`, which sits at the origin for the helpers the FBX imports disabled in viewports. First step of the viewer rig build.
- `scripts/extract_empties.py` — Blender headless, same FBX path as `fbx_extract.py`: world matrices of the helper empties (`RightHand_Dummy`, `Weapon_Root`, `LeftHand_Dummy`, `weapon`, the IK helpers) composed through their parent chain (`references/weapon-anim-authoring-viewer.md` §Where the rig comes from), to `empties_armworld.json`. Exits 1 and writes nothing when the FBX has no `RightHand_Dummy`: `build_viewer.py` places the weapon on that anchor, and without it at a fixed `(0, 1.3, 0.2)` (`scripts/build_viewer.py:139`). It removes the previous run's `empties_armworld.json` before the FBX import, read-only or not, so after a failed run `build_rig_dayz.py` finds none and stops instead of building on stale anchors; a file it cannot remove stops the extractor with that error.
- `scripts/build_rig_dayz.py` — converts `rig_raw.json` and `empties_armworld.json` to `rig_dayz.json` in the viewer's Y-up frame, the helpers as its `anchors`: uniform scale + translate alignment against the mesh, frame `Rf=[[1,0,0],[0,0,1],[0,-1,0]]` (det +1). That frame is right-handed like Blender and Three.js, not DayZ's left-handed model space despite the file name; its coordinates written into a p3d as they are land mirrored.
- `scripts/extract_weapon.py` — py3d: extracts a weapon `.p3d` LOD0 visual geometry (proxy faces excluded) + memory points to `weapon.json` for the viewer; it does not depend on the rig steps.
- `scripts/build_viewer.py` — generates the self-contained weapon-anim authoring viewer HTML (rig + weapon mesh, Three.js r128 UMD, SkinnedMesh + analytic 2-bone IK + FK controls + keyframe timeline + JSON export). See `references/weapon-anim-authoring-viewer.md`.
- `scripts/seanim_export.py` — converts a viewer anim JSON (per-frame per-bone LOCAL quaternions) to SEAnim via `seanim_writer`, through the bone-frame map of the rig it reads (JD rig: calibrated; FBX rig from `build_rig_dayz.py`: derived offline; any other rig refused, see `references/weapon-anim-authoring-viewer.md`); `--rest-pose` limits the export to the bones of a DayZATool-extracted vanilla SEAnim (positions always come from the rig). NOT valid for full-body action anims — those go Route A (JD plugin → `.txa` → Workbench Register&Import → `.anm`); hand-rolled SEAnim export is for weapon-bone/partial tracks only.
- `scripts/bind_pose_check.py` — Blender headless: checks an armature's rest locals and, on a `jd` rig, its `Pelvis`/`EntityPosition`/`Collision` roots against the game bind pose in a DayZATool-extracted SEModel, in double precision. Why the rest pose has to be the game's, how to get the SEModel and run it, and the measured Rigify-template case: `references/rig-bind-check.md`.

## Rules promoted from lessons learned corpus (added 2026-07-27)

Promoted from `AI/20_Knowledge/lessons-learned.md` so they trigger automatically rather
than depending on someone remembering to look them up. Each rule cites its originating `LL-NNN`;
the full entry lives there. Do not remove citation: the index detects promotion by it.

- **LL-052** — Define a single angular range for the animated part and for the IK solver maintaining contact. Propagate the same value to `angle0/angle1` and `steerMax`, and verify both extremes. (bounded 2026-09-28, LL-533) Not in the 1.30 motorbike graph: its steering poses span ±45° of wheel angle regardless of model turn; frames are made at 45° and clamped at stop (`references/vehicle-rider-ik-pose.md`, `CLAIM-ANIM-MOTO-STEER-SCALE-130`).
- **LL-053** — Do not add scripted snap or `pos_*_L/R` points for bilateral get-in. Replicate vanilla structure: crew proxies and valid seat selections/components in ViewGeometry and FireGeometry; preserve vanilla action.
- **LL-102** — Use `source="steeringwheel"`; `DrivingWheel` is the usual class name, not the source. Replicate standard hierarchy `damper → steering → wheel`; do not attempt to feed a second animation from a wheel source.
- **LL-171** — Before adjusting a pose offline, enumerate the real determinants of in-game state: weapon origin, bone remap, ikpose, geometry, and stance/aim-space. Build viewer from those data; do not chain visual heuristics.
- **LL-189** — For joints resolved by IK at runtime, dump model-space bone positions from client and reconstruct offline pose from positions. Do not guess swivel or rely on raw rotations with unverified convention.

---

## DayZ 1.30 — What changes, breaking points & migration

### 1. Modular Animation Graphs (.agf Submodules) & Schema Evolution
- **Modular Graphs**: sub-graphs move from old-format text `.agr` files (`$AnimGraph 7`; 1.29 already split the player graph into eight of them) to Enfusion Config `.agf` files (`AnimSrcGraphFile`), such as `Vehicles.agf` (3,654 lines) and `Wolf_MainGraph.agf`. The master graph (`.agr`, now `AnimSrcGraph`) lists them in `GraphFilesResourceNames` (`player_main.agr:1587`, `Wolf_Graph.agr:157-159`). (corrected 2026-09-28: this bullet used to call the 1.29 setup monolithic and to say the master graph uses `include` directives, which have 0 hits in the 1.30 `.agr` files; evidence in `references/anim-graph.md` §Vehicles.agf.)
- **Node Graph Format**: Graph nodes use Enfusion class syntax, such as `ControlTemplate AnimSrcGCT` and procedural transform nodes like `AnimSrcNodeProcTransform`.
- **Class-Based AnimSet Sources**: Legacy `$animsetinstance` blocks transition to `AnimSetInstanceSource` (with typed `IKPoses`, `Runtimes`, and `Animations`), while templates transition to `AnimSetTemplateSource` with explicit `AnimSetTemplateSource_AnimationGroup`.

### 2. Removal of the 250 Bone Limit & Dynamic Bone Hashing
- **No Global Bone Cap**: The engine no longer limits skeletons to 250 global bones.
- **Dynamic Hashing**: Bone indices are hashed directly from bone names at engine boot. In `skeletons.anim.xml`, manual `index` attributes are removed (retained only on `EntityPosition`), simplifying multi-mod skeleton coexistence.
- **Physical Ragdoll Skeletons**: Physics bone rosters (e.g. `characters/bodies/human.ragdoll`, 11 physical bones, 73.9 kg) remain aligned with the primary skeleton hierarchy.

### 3. Script Animation API Table (1.30 Additions)

| Script API / Hook (declaration as in the file) | `exp\scripts\scripts\...:line` | Purpose / Mechanics |
|---|---|---|
| `proto native void SetAnimationInstanceByName(string animationInstanceName, float blendingTime);` | `exp\scripts\scripts\3_Game\human.c:1384` | Switches the player's animation instance (.asi profile) at runtime with a blend time; no entity recreation. Dangerous in multiplayer, see the source comment. |
| `proto native void SetErectSpeedLimit(bool bShouldDisable, int pMaxErectSpeed = DayZPlayerConstants.MOVEMENTIDX_SPRINT);` | `exp\scripts\scripts\3_Game\human.c:230` | `HumanInputController`: caps the erect movement speed (sibling `SetCrouchSpeedLimit`/`SetProneSpeedLimit`). |
| `proto native void DisableProneCameraHorizontalRotation(bool pDisable);` | `exp\scripts\scripts\3_Game\human.c:242` | `HumanInputController`: locks horizontal camera rotation in prone (siblings for erect/crouch, note the vanilla typo `DisableErectCameratHorizontalRotation`). |
| `proto native bool IsTag(TAnimGraphTag iTag);` | `exp\scripts\scripts\3_Game\human.c:319` | `HumanAnimInterface`: queries an animation tag bound with `BindTag` on the fixed tick (changelog item). |
| `bool IsTransitioning()` | `exp\scripts\scripts\3_Game\human.c:735` | `HumanCommandVehicle`: true while a get-in/get-out/seat-switch transition is playing. |
| `proto native void PhysicsSetSimpleDeath(bool pEnable);` | `exp\scripts\scripts\3_Game\human.c:1449` | Toggles the simple physics death simulation. |
| `proto native bool IsFirstRenderFrame();` | `exp\scripts\scripts\3_Game\dayzplayer.c:1189` | `DayZPlayer`: true on the first rendered frame after a catch-up, to limit per-frame work (changelog item). |

### 4. 1.29 -> 1.30 Animation Migration Checklist
- [ ] **Audit `skeletons.anim.xml`**: Strip hardcoded `index` attributes from custom skeleton declarations (except `EntityPosition`), relying on engine bone name hashing.
- [ ] **Adopt `.agf` Modularity**: Break down custom monolithic animation graphs into `.agf` submodules included by the main `.agr` workspace.
- [ ] **Port custom creature graphs**: whether 1.30 still loads a graph in the 1.29 format is untested. To port one, regenerate the master `.agr`, the `.agf` sub-graphs, the `.ast` and the `.asi` from the field-by-field mapping in `references/anim-graph.md` §Porting a 1.29 `$AnimGraph 7` graph to 1.30. It covers state, transition, tag (one string per tag), blend-flag and rot-code fields, command declarations, bool variables, and the `Default.Normal` three-part keys that replace the unnamed group, but not every node type vanilla uses. Read off vanilla old/new pairs (re-read on the infected graph, and for transitions and the Blend, BlendT and Rot nodes on all seven vanilla `$AnimGraph 7` graphs) and applied by the contributor of #135 in a generator of their own project; not yet checked in game.
- [ ] **Dynamic Grip/Stance Profiles**: Migrate attachment-based grip and weapon stance hacks to native `SetAnimationInstanceByName(asiName)` within `OnItemInHandsChanged`.
- [ ] **Directional Boarding Support**: For custom vehicles and motorbikes, implement `HasDirectionalInOutAction()` and `GetSeatAnimationTypeDirectional(posIdx, directionIndex)` to take advantage of native directional entry/exit without scripted snaps.
- [ ] **Workbench 2021 Filepatching**: Use `-resolveFilePatchingUsingEnfusion=1` in Workbench launch parameters when iterating on loose `.anm` and `.asi` resources.

## On Linux

Everything above is the Windows workflow and stays valid there. On Linux, the Proton setup, the measured tool matrix and the pitfalls are in [`_shared/linux-proton.md`](../_shared/linux-proton.md); this section only says what changes for this skill.

- `.rtm` binarize: `dayzmake build --proton-binarize` with dayzmake >= 3.1.0 (https://github.com/bzed/dayzmake, pinned to tag `v3.3.1`, which contains the alpha fix `0a0ce3b`; dayzmake 3.x fixes a lot of security and file-handling issues of the earlier releases; verified install: `dayz-pbo-build/references/dayzmake-linux.md`, "Get the right dayzmake"); `.p3d` likewise.
- Workbench starts under Proton (`dayz-proton.sh gui Workbench`) and compiles its bundled scripts; the Animation Editor, `.agr`/`.asi` editing and the `.txa` → `.anm` import were **not verified** there. Without `P:\dz` extracted it logs missing vanilla config entries.
- Object Builder: `dayz-proton.sh gui ObjectBuilder`. `dayz-animation-formats` (RTM/SEAnim inspection) is Python and runs natively.
- In-game checks: the Linux notes of `dayz-test-ingame`. `.ps1` helpers: translate to `sh`.

## Building, testing and publishing the mod

When this work has to end in a mod that builds, loads and ships (`config.cpp`/`CfgMods`, `requiredAddons`, the PBO and its signature, a boot on a local server, the Workshop), follow the loop and the rules every mod task needs in [`dayz-mod-dev`](../dayz-mod-dev/SKILL.md), the Pack's entry point for mod development.

## DayZ Model Tools harvest (third-party leads)

- `references/dayz-model-tools-harvest.md` — what the MIT Blender add-on "DayZ Model Tools" 1.37.2 encodes about the `.anm` AnimSet 5/6 reader layout and related notes. Read from its source with upstream `path:line` citations; this pack has not verified it against vanilla or in game, so check an item before adopting it.

### Scripted command lifecycle

[DESIGN] Start and stop the command at least twice and then exercise orderly shutdown. Separate a clean first start from cleanup after reuse. If the second cycle leaves a leaked class, compare a minimal command declaration in the game script module against the world-module version. Keep world logic behind a narrow callback. Check the animation instance's parent and test a transition with and without a held object.
