# DayZ Model Tools 1.37.2 harvest for dayz-clothing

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

- A complete **auto-fit pipeline** for worn clothing with a fixed stage order (align → conform → tighten → collide
  → limit ends → pull hem → rigid parts → weights → openings), all evaluated in REST pose, plus per-garment numeric
  presets. None of this ordering or these numbers exist in this skill; see `autofit-from-official-rig.md` for the
  pack's own rig-based fit and this file for the add-on's variant.
- **Concrete body landmarks in metres** (shoulder/elbow/wrist, hip/knee/ankle) and the clarification of the
  bone counts that circulate in clothing (44 reference skin groups and 159 packaged skeleton pairs are the two
  counts the add-on citations here support).
- A **weight-transfer algorithm** to replace bone-heat on a garment: nearest-face inverse-distance, a per-vertex
  bone mask that forbids crossing the midline, spatial and mesh smoothing, rigid small parts, top-4 normalisation.
- A **quantitative fit gate**: `inside_pct`, `pokes`, `min_mm`, `median_mm`, `gap_mm` per region, `through_layers`,
  `rigid_moved` — metrics this pack has no equivalent of.
- **Gear (boots/helmet/gloves/mask/glasses) target measurements** derived from SFM MLODs, plus the add-on's
  helmet-by-external-shell, glove geodesic and scarf-vs-hood heuristics.
- **Packaging contract** details the skill only partly states: literal `config.cpp`/`model.cfg` templates, vanilla
  parent classes per slot, injury selection names, worn and ground LOD tables, and a folded ground-mesh generator.

## Canonical body landmarks and the reference rig

### Joint landmarks (`player_testing.xob`, metres, Blender space)

`[UPSTREAM-CODE]` Joint constants read from `player_testing.xob`: left side = +X, front = −Y, Z up. Arm chain:
shoulder `(0.160, 0.010, 1.430)`, elbow `(0.376, 0.078, 1.249)`, wrist `(0.586, 0.073, 1.072)`. Leg chain: hip
`(0.103, 0.000, 0.920)`, knee `(0.134, 0.004, 0.501)`, ankle `(0.163, 0.077, 0.104)`. Citations:
`dayz_model_tools/modules/clothing_fit.py:15`, `dayz_model_tools/modules/clothing_fit.py:16`,
`dayz_model_tools/modules/clothing_fit.py:17`.

| Chain | Root | Middle | Tip |
|---|---|---|---|
| Arm | shoulder (0.160, 0.010, 1.430) | elbow (0.376, 0.078, 1.249) | wrist (0.586, 0.073, 1.072) |
| Leg | hip (0.103, 0.000, 0.920) | knee (0.134, 0.004, 0.501) | ankle (0.163, 0.077, 0.104) |

### `DayzSkeleton.p3d` is a weighted reference mesh of 44 groups, not an armature

`[UPSTREAM-CODE]` The bundled reference is a **weighted reference mesh** that fixes DayZ proportions and the **exact
names of 44 skin groups**. A Blender weight-armature can optionally be created from it; the ideal validated state is
`44/44 DayZ bones`. For the author's exact animation, a real armature imported from DayZ Tools is used instead.
Citations: `dayz_model_tools/README_AUTOFIT_1_9.md:19`, `dayz_model_tools/README_AUTOFIT_1_9.md:20`,
`dayz_model_tools/README_AUTOFIT_1_9.md:35`, `dayz_model_tools/README.md:68`, `dayz_model_tools/README.md:70`.

`[UPSTREAM-CLAIM]` The **"Create DayZ Weight Armature"** option builds a Blender preview/bind armature from the local
`DayzSkeleton.p3d` using the **same DayZ Weight Paint names**, inserts it into the DayZ Armature field, and keeps the
chain spine → shoulder → arm → forearm → hand so shoulder flexion can be checked. It hides unused leg bones in the
viewport but **keeps their names for transfer/bind**. Citations: `dayz_model_tools/CHANGELOG.md:410-413`,
`dayz_model_tools/CHANGELOG.md:398-400`.

`[UPSTREAM-CLAIM]` The built-in reference fixes DayZ proportions and Weight Paint group names; for a more exact fit of
one specific garment it can be **disabled** in favour of a **vanilla clothing mesh** with correct skinning (e.g. a
similar jacket). Citations: `dayz_model_tools/modules/clothing_ui.py:50`, `dayz_model_tools/README.md:54-58`,
`dayz_model_tools/README.md:63`.

### Real player rig from `player_testing.xob`

`[UPSTREAM-CODE]` The **"Načíst skutečný Player Rig (XOB)"** button loads
`P:\DZ\characters\bodies\player_testing.xob` through DayzAnimationTools and uses its exact rest joints; validation's
ideal state is `44/44 DayZ bones`. Citations: `dayz_model_tools/modules/clothing_blender.py:341-357`,
`dayz_model_tools/README_AUTOFIT_1_9.md:28-35`.

`[UPSTREAM-CLAIM]` The add-on uses the real DayZ Player Rig (XOB) from DayZ Tools at
`P:\DZ\characters\bodies\player_testing.xob` via the installed **DayzAnimationTools** importer; it hides the player's
technical mesh and fixes the exact XOB armature as the DayZ Armature. Auto Sleeve Fit prefers the real REST joints
`Left/RightArm`, `ForeArm`, `WristExtra` over estimating them from Weight Paint groups. Citations:
`dayz_model_tools/CHANGELOG.md:368-373`.

`[UPSTREAM-CLAIM]` The automatic Sleeve Fit target uses the DayZ groups **`Shoulder`, `ElbowExtra`, `WristExtra`**
directly. Previously the elbow was estimated at the midpoint of `Arm`/`ForeArm`, so the armature and the fitted
sleeve used different axes. Citations: `dayz_model_tools/CHANGELOG.md:391-394`.

### Bone counts that must not be confused

`[UPSTREAM-CODE]` Only two of the bone counts in circulation are supported by the add-on citations here:
(a) **44** skin groups of the reference mesh `DayzSkeleton.p3d` (proportions + Weight Paint names, not an
armature); (b) **159** bone→parent pairs of `DayzTemporarySkeleton` in `clothing_skeleton.cfg`. Citations:
`dayz_model_tools/README_AUTOFIT_1_9.md:19-20`, `dayz_model_tools/resources/clothing_skeleton.cfg:9-167`.
Other counts used elsewhere in this pack (for the player's real rig, a community FBX armature, or a zed rig)
are not established by those citations and are not restated here as add-on facts. The **44** must not be
mistaken for the number of bones in a clothing p3d.

### Clothing skeleton hierarchy

`[UPSTREAM-CODE]` Two distinct skeleton definitions exist and must not be conflated. (a) The short tuple
`DAYZ_CLOTHING_SKELETON` in code defines `(bone, parent)` pairs in lowercase; examples only: `pelvis→""`,
`spine→pelvis`, `leftleg→leftupleg`, `leftkneeextra→leftupleg`. Citations:
`dayz_model_tools/addon.py:869-875`; lowercase/reference-sample comment at `dayz_model_tools/addon.py:866-868`.
(b) The packaged resource `dayz_model_tools/resources/clothing_skeleton.cfg` (159 pairs, lines 9–167) is a
different, fuller skeleton loaded for the packaged `model.cfg`: in that resource, by contrast,
`leftleg→propthighleft` and `leftkneeextra→propthighleft` via the intermediate `propthighleft→leftupleg`.
Citations: `dayz_model_tools/resources/clothing_skeleton.cfg:150-156`. Parents quoted for the short tuple do
not describe the packaged resource, and vice versa.

## The fit pipeline: order, REST pose and stages

### Stage order by garment kind (all in REST pose, Blender space)

`[UPSTREAM-CODE]` The module describes: (1) align scale/proportion, (2) straighten sleeves and trouser legs to the
joints, (3) adapt to the body with a slow field that preserves details, (4) push intersections out, (5) transfer
weights by body region. The master function `fit_garment` is conditional on `kind`, not one mandatory order for
all garments: `align → conform → [tighten only if kind != 'pants'] → collide → 3×(relax+collide) →
[if kind == 'pants': pants_waist → collide] → [if kind in ('top','pants'): limit_ends → collide →
[pull_hem only if kind == 'top']] → rigid/attach pieces → weights → openings`. Applying the bracketed steps to
the wrong kind changes the fit. Citations: `dayz_model_tools/modules/clothing_fit.py:1-6`,
`dayz_model_tools/modules/clothing_fit.py:977-1003`, `dayz_model_tools/README.md:61`.

### REST for transfer and bind; Parent Inverse prevents the jump

`[UPSTREAM-CODE]` Weight transfer and bind happen in REST pose (the tool temporarily sets `pose_position` to REST and
restores it) and warns if the armature is in POSE. The final bind uses standard linear skinning (**not** Preserve
Volume) and sets **Parent Inverse** so the jacket and sleeves do not jump when connected. Citations:
`dayz_model_tools/modules/clothing_blender.py:636-648`, `dayz_model_tools/modules/clothing_blender.py:671-693`,
`dayz_model_tools/README_AUTOFIT_1_9.md:39-41`, `dayz_model_tools/modules/clothing_ui.py:29`.

`[UPSTREAM-CLAIM]` For jacket and pants **with a skeleton, the source pose and scale do not decide**; **without a
skeleton and with arms stuck to the body, the plugin warns**. Citation: `dayz_model_tools/CHANGELOG.md:211`.

### Automatic torso/limb detection and limb axes

`[UPSTREAM-CODE]` `detect_top` uses a low band at 3–20 % of height for the centre, a central strip in X for the torso
midline, and accepts an arm only if the subset already beyond `half*1.05` has ≥20 vertices and its maximum reach
is at least `half*1.35` (`reach.max() >= half*1.35`; equality is accepted, because the code only rejects
`reach.max() < half*1.35`); the arm tip is the mean of the vertices whose reach is within `height*0.03` of the maximum reach.
`detect_pants` finds the crotch as the last Z (scanning upward, breaking after 30 % of height once sections stop
separating) where the section separates from the centre. `_limb_axis` refines the axis with an SVD of slice centres
(each centre is the midpoint of slice min/max, outer half of slices only). Citations:
`dayz_model_tools/modules/clothing_fit.py:257-293`, `dayz_model_tools/modules/clothing_fit.py:178-195`.

### Alignment by shoulder/hip width plus torso depth

`[UPSTREAM-CODE]` `stage_align_top` scales by shoulder width: with two arms `scale = 0.45 / (torso_half*2)`, else
`0.47 / …`; it places the centre at `(0, 0.012, 1.425)`. `stage_align_pants` scales by hip `scale = 0.40 / src_hip`,
puts the crotch at `z=0.815` and lengthens the leg by `PANTS_CUFF_EXTRA=0.05`. The pants waist is only compressed
toward `PANTS_WAIST=1.065` when the scaled top already exceeds it (`if top>PANTS_WAIST:`); a lower waist is not
raised to that value. Citations: `dayz_model_tools/modules/clothing_fit.py:302-309`,
`dayz_model_tools/modules/clothing_fit.py:331-348`, `dayz_model_tools/modules/clothing_fit.py:32`.

`[UPSTREAM-CODE]` Beyond width, `stage_align_top` measures the model torso's front-back depth (percentiles 1/99 of Y)
and rescales it toward the body depth `(back-front)+2*0.018` m, but only when more than 8 torso vertices qualify
(`if torso.sum()>8:`) and only downward: the factor is capped at `k=min(1.0, wanted/max(hi-lo,1e-6))`, so a narrower
torso is not widened. Sleeves are left untouched (weight `free` excludes them). Citations:
`dayz_model_tools/modules/clothing_fit.py:296-299`, `dayz_model_tools/modules/clothing_fit.py:322-327`.

### Conform: a slow field that keeps pockets and zips

`[UPSTREAM-CODE]` `stage_conform` applies up to 8 rounds of a smooth field (sigma 0.024–0.055 by garment) that pushes
the cloth toward the body without copying the skin; for sample points whose body face is on a `push_only` bone
(neck/head/hands), the direct pull amount is zeroed only when the cloth is outside the target gap (`excess>0`),
before the field is smoothed on the grid and applied to every vertex, so a smoothed pull from neighbouring points
can still move them; when too close (`excess<0`) those points still push out.
The leg below the knee is allowed to fall (not cinched to the calf) and the edge is relaxed. The intent is stated
explicitly: "silhouette yes, pockets and zips stay". Citations: `dayz_model_tools/modules/clothing_fit.py:390-411`,
`dayz_model_tools/modules/clothing_fit.py:42`, `dayz_model_tools/modules/clothing_fit.py:396-407`.

### Collision: minimum gap and poke expulsion with caps

`[UPSTREAM-CODE]` `stage_collide` pushes vertices whose signed distance to the body is below `min_gap`; `body_pokes`
detects body vertices that pierce the cloth (raycast from just outside the body inward) and injects displacement.
For non-pants kinds only (`if cfg['kind']!='pants' and attempts[vi]>5: continue`), the same body point is skipped
after more than 5 attempts; pants take a separate branch with no such repeat limit. Likewise the per-step
displacement cap of 0.02 m and the total displacement cap of **0.03 m** apply only under
`if cfg['kind']!='pants':`; pants are not capped by those two limits. The field is smoothed (wider at hem/crotch).
Citations: `dayz_model_tools/modules/clothing_fit.py:414-468`, `dayz_model_tools/modules/clothing_fit.py:462-467`.

### Tighten and hem against the body

`[UPSTREAM-CODE]` `stage_tighten` (6 rounds, non-pants only in `fit_garment`) pulls the cloth to `gap` from the body
per vertex with along-mesh smoothing (it does not shrink or wrinkle); the direct pull amount is zeroed for vertices
whose nearest body face is on a push-only bone (`amount[np.isin(body.poly_bone[poly],body.push_only)]=0.0`), before
the move is smoothed along the mesh (`_smooth_scalar`, 5 iterations) and applied to every vertex
(`Q=Q+move*0.8`), so a smoothed pull from neighbouring vertices can still move them.
`pull_hem` keeps the lower edge close to the torso by computing a narrower `limit` at the lower border
(`HEM_EDGE=0.020` rising to `HEM_LIMIT=0.028`) and measuring only against a fixed bone set (`pelvis`, `spine`,
`spine1`, both `upleg`/`uplegroll`/`hipextra`), not against a hanging arm.
Citations: `dayz_model_tools/modules/clothing_fit.py:691-701`, `dayz_model_tools/modules/clothing_fit.py:631-660`,
`dayz_model_tools/modules/clothing_fit.py:981` (the non-pants gate), `dayz_model_tools/modules/clothing_fit.py:36-37`
(the two hem constants).

### Sleeve/leg ends and boot tuck

`[UPSTREAM-CODE]` `limit_tube` computes the body radius around the arm/leg axis in bands of the normalised axis
parameter `t` (bin edges from −0.4 to 1.8 in steps of 0.05, not 0.05 m bands) and compresses what overhangs toward
the axis (keeping 12 % of the excess, `keep=0.12`); at the sleeve end it blends with `smoothstep`.
`stage_limit_ends` applies a 0.011 m gap at the wrist (using the glove layer beneath if present) and, for pants,
tucks the leg under the boot (`BOOT_TUCK=0.22`, gap 0.004→0.032 rising with Z above the boot top). Citations:
`dayz_model_tools/modules/clothing_fit.py:602-620`, `dayz_model_tools/modules/clothing_fit.py:663-688`.

### Pants waist tucked so the jacket hem clears it

`[UPSTREAM-CODE]` `stage_pants_waist` limits the pants to `pant_max=0.022` m from the body with a weight that ramps
in over `z=0.84..0.92` (`_smoothstep(0.84,0.92,z)`) and stays at full weight above 0.92 — it is a ramp, not a
bounded 0.84–0.92 zone — so the jacket hem does not intersect; it iterates up to 6 times (breaking early when the
excess is below 0.0005) and smooths. Citations:
`dayz_model_tools/modules/clothing_fit.py:567-579`, `dayz_model_tools/modules/clothing_fit.py:51`.

### Small parts follow the cloth with an SVD rotation

`[UPSTREAM-CODE]` `stage_attach_parts`/`stage_rigid_parts` move connected components as rigid bodies, but skip the
main component and any component that is >25 % of vertices, has <3 vertices, or has a bbox span norm >0.40 m.
The two stages handle the rest (zips, loops, pockets) differently. In `stage_attach_parts`, the translation is
the averaged displacement of the nearest main-cloth face: for each source vertex of the component it adds
`shift+=(P[face]-P0[face]).mean(0)` and finally divides by the hit count. Its rotation does not come from that
face: it is an SVD fit (with reflection correction `sign(det)`) between the component's own centred source
vertices (`a=P0[sel]-P0[sel].mean(0)`) and its current centred vertices (`b_=P[sel]-P[sel].mean(0)`), placed at
`P0[sel].mean(0)` plus that averaged shift, then re-seated toward `min_gap` with up to 3 pushes of the worst
vertex. In `stage_rigid_parts` the same own-vertex SVD rotation is placed at the component's current centre
(`P[sel].mean(0)`), its signed height above the cloth is restored along the averaged cloth normal
(`height0-now.mean()`), and only then, if still below `min_gap` against the body, a single mean body-normal
shift is applied. Citations: `dayz_model_tools/modules/clothing_fit.py:704-747`.

### Opening linings and the neck plug

`[UPSTREAM-CODE]` `add_openings` detects boundary loops whose point-span norm is larger than 0.05 m, **duplicates
the faces whose centres are within 0.035 m of those boundary points, inverts them and offsets them 0.003 m** to
give an inner lining (so the game does not see the body through the neckline). For torso garments (`kind=='top'`
only) it adds a "neck plug": it copies only the exposed part of the reference torso (raycast finds no garment
within 0.15 m) in the zone `z 1.15..1.535, |x|<0.13, n.y<0.2`, offset 0.002 m along the body normal, with a single
sampled UV and the bone weights above 0.02. Citations: `dayz_model_tools/modules/clothing_fit.py:750-812`.

### Which body part each garment covers (for poke checks)

`[UPSTREAM-CODE]` `covered_body_mask` maps garment→bone substrings; only those body vertices count as "covered".
Citations: `dayz_model_tools/modules/clothing_fit.py:471-478`.

| kind | bone substrings | excludes |
|---|---|---|
| top | spine, shoulder, pelvis, arm, elbow | hand |
| vest | spine2, spine3 | hand |
| pants | upleg, hipextra, knee, pelvis, leftleg, rightleg | hand |

### Outer-to-inner layering, thickness map and clearance

`[UPSTREAM-CLAIM]` Clothing is fitted **bottom layer upward: pants, shirt, jacket, vest**. A **layer thickness map**
makes the upper piece **measure the clothing underneath** and cover it only where needed. Citation:
`dayz_model_tools/CHANGELOG.md:223`.

`[UPSTREAM-CLAIM]` The fit **pushes intersections outward (even mid-way through large faces)**, leaves **clearance per
layer** (jacket over pants) and distributes **weights by body region**; small parts are treated as a whole. Citation:
`dayz_model_tools/CHANGELOG.md:219`.

`[UPSTREAM-CLAIM]` A jacket is fitted to the body along its whole length, **typically 9 mm**: torso depth per the
body, sleeves narrowed, hem without spike or wings, a smooth torso–sleeve weight transition, small parts stuck to
the cloth as a unit. Citations: `dayz_model_tools/CHANGELOG.md:222`, `dayz_model_tools/CHANGELOG.md:219`.

`[UPSTREAM-CLAIM]` The **default size reserve** for new Clothing Auto Fit operations is **1.06** (was 1.02), to give
natural looseness to torso and sleeves before REST and Weight Paint. Citation:
`dayz_model_tools/CHANGELOG.md:478`.

`[UPSTREAM-CLAIM]` A fine **"shoulder/armpit softness"** control defaults to **0.35**; the correction is applied only
to the `_DAYZ` working copy. The **shoulder/armpit blend** is **widened and smoothed from 10 % to 46 % of the upper
arm**, so a hard crease or depression under the shoulder does not pass into the copy. The rigid shoulder transition in
REST uses only 0–10 % near the seam. Citations: `dayz_model_tools/CHANGELOG.md:485`,
`dayz_model_tools/CHANGELOG.md:350-352`, `dayz_model_tools/CHANGELOG.md:469`.

### Gloves and boots as layers underneath

`[UPSTREAM-CODE]` `scene_layer(kind)` returns the vertices of the last finished garment of that kind (world space);
sleeves are limited above the gloves (`GLOVES`) and legs are tucked under the boots (`BOOTS`,
`top=max(0.22, max z of boots)`). Citations: `dayz_model_tools/modules/clothing_fit.py:593-599`,
`dayz_model_tools/modules/clothing_fit.py:663-688`.

### Sleeve detection: separate OBJ sleeves and a wrist connection

`[UPSTREAM-CODE]` Since 1.9.21 the tool also finds sleeves as separate OBJ pieces; if the cuff is closed or the sleeve
is welded to the torso, it uses only a conservative corridor around the DayZ arm and **still requires a safe
connection to the wrist**. Citations: `dayz_model_tools/README_AUTOFIT_1_9.md:13-15`.

`[UPSTREAM-CODE]` The tool creates 6 markers (`DZ_SRC_L/R_RAMENO`, `_LOKET`, `_ZAPESTI` = shoulder/elbow/wrist per
side) to correct a mis-detected sleeve; the manual flow assigns sleeve vertices to left/right and "adjusts safely"
only in REST, creating a backup first. Citations: `dayz_model_tools/README_AUTOFIT_1_9.md:48-58`.

`[UPSTREAM-CLAIM]` The main button looks **first for topologically separate sleeve components** and only then applies
the **boundary-loop** heuristic. A separate sleeve is fitted directly between the DayZ shoulder and wrist landmarks,
so it is not confused with the neck hole, hem or a pocket. The result always prints the number of sleeve axes found
(`2/2`); if both are not present it **explicitly forbids continuing to Weight Transfer**. A wrist-distance safety
filter can discard a sleeve already validated by topology/corridor; fixed so it no longer rejects it just because it
still has to move to the DayZ wrist. Citations: `dayz_model_tools/CHANGELOG.md:265-267`,
`dayz_model_tools/CHANGELOG.md:234`.

## Fit presets, layers and numeric constants

### Layer ranking (what sits on top of what)

`[UPSTREAM-CODE]` `LAYER_RANK = {PANTS:1, SHIRT:2, JACKET:3, VEST:4, BELT:5}`; a piece only stacks over
already-made layers of lower rank (`under_layers`, latest object per kind). The rigid-piece rule is not uniform:
in `_fit_rigid`, `HEADGEAR`/`GLASSES` get no displacement iterations at all (`range(0 …)`), while other rigid
kinds get up to 6 settle/push rounds per component. Citations: `dayz_model_tools/modules/clothing_fit.py:20`,
`dayz_model_tools/modules/clothing_fit.py:22-27`, `dayz_model_tools/modules/clothing_fit.py:868-888`,
`dayz_model_tools/modules/clothing_fit.py:915-926`.

| Rank | Type |
|---|---|
| 1 | PANTS |
| 2 | SHIRT |
| 3 | JACKET |
| 4 | VEST |
| 5 | BELT |

### Rigid pieces: bones and minimum gaps

`[UPSTREAM-CODE]` `RIGID`: `BELT` uses `('pelvis',)` with `min_gap 0.004`; `VEST` uses
`('spine2','spine3','spine1')` with 0.004; `HEADGEAR` uses `('head',)` with 0.004; `GLASSES` uses `('head',)` with
0.001. In `VEST`, weights shift from `spine2` (bottom) to `spine3` (top) with `smoothstep` z 1.15→1.35; in
`HEADGEAR`/`GLASSES` the piece moves as a whole. Citations:
`dayz_model_tools/modules/clothing_fit.py:22-27`, `dayz_model_tools/modules/clothing_fit.py:868-888`.

| Type | Bones | min_gap (m) |
|---|---|---|
| BELT | pelvis | 0.004 |
| VEST | spine2, spine3, spine1 | 0.004 |
| HEADGEAR | head | 0.004 |
| GLASSES | head | 0.001 |

### Per-garment fit presets

`[UPSTREAM-CODE]` `GARMENTS`: JACKET `gap 0.009, min_gap 0.005, tight 1.0, layered, relax 40, sigma 0.024,
sleeve_tube 0.062`; SHIRT `0.007/0.004/1.0/40/0.024/sleeve_tube 0.056`; VEST `gap 0.032, min_gap 0.020, tight 0.8`;
PANTS `gap 0.012, min_gap 0.005, tight 0.9, pant_max 0.022, sigma 0.055, relax 70`. Values are in metres. `ease`
(looseness) is added only for non-pants kinds: under `if kind!='pants' and ease:`, `gap += ease` and
`min_gap += ease*0.5`, and `sleeve_tube += ease` only under its own separate condition `if cfg.get('sleeve_tube'):`;
none of those additions adjusts pants. Citations:
`dayz_model_tools/modules/clothing_fit.py:44-52`, `dayz_model_tools/modules/clothing_fit.py:966-969`.

| Garment | kind | gap (m) | min_gap (m) | tight | layered | relax | sigma | sleeve_tube | pant_max |
|---|---|---|---|---|---|---|---|---|---|
| JACKET | top | 0.009 | 0.005 | 1.0 | yes | 40 | 0.024 | 0.062 | — |
| SHIRT | top | 0.007 | 0.004 | 1.0 | yes | 40 | 0.024 | 0.056 | — |
| VEST | vest | 0.032 | 0.020 | 0.8 | yes | (code default 120) | (code default 0.03) | — | — |
| PANTS | pants | 0.012 | 0.005 | 0.9 | no | 70 | 0.055 | — | 0.022 |

### `ease` semantics: 0 = tight, ~0.010 = vanilla/SFM

`[UPSTREAM-CODE]` `fit_garment(ease=...)` is in metres; `0` = stuck to the body; "vanilla and SFM jackets correspond
to about 0.010". The docstring also confirms the original parts are not touched (work is done on a copy). Citations:
`dayz_model_tools/modules/clothing_fit.py:961-968`.

### Hem, waist and boot constants

`[UPSTREAM-CODE]` `HEM_TOP=0.885` (a jacket hem sits above the crotch), `HEM_COAT=0.70` (long coats are not
shortened), `HEM_PIVOT=1.25` (shortening pivot), `HEM_LIMIT=0.028` and `HEM_EDGE=0.020` (hem separation from the body;
SFM ~42 mm), `BOOT_TUCK=0.22`, `PANTS_TUCK_GAP=0.004`, `DEFAULT_WAIST=((0.84,1.12),0.020)`, `LAYER_CAP=0.040`.
Citations: `dayz_model_tools/modules/clothing_fit.py:29-40`,
`dayz_model_tools/modules/clothing_fit.py:650-660`, `dayz_model_tools/modules/clothing_fit.py:680-688`.

| Constant | Value | Line |
|---|---|---|
| DEFAULT_WAIST (z0,z1) / value | (0.84, 1.12) / 0.020 | 29 |
| LAYER_CAP | 0.040 | 30 |
| PANTS_WAIST | 1.065 | 32 |
| PANTS_CUFF_EXTRA | 0.05 | 32 |
| HEM_TOP | 0.885 | 34 |
| HEM_COAT | 0.70 | 34 |
| HEM_PIVOT | 1.25 | 34 |
| HEM_LIMIT | 0.028 | 36 |
| HEM_EDGE | 0.020 | 37 |
| SLEEVE_MIN_X | 0.30 | 38 |
| BOOT_TUCK | 0.22 | 40 |
| PANTS_TUCK_GAP | 0.004 | 40 |
| Shoulder scale (2 arms) | 0.45 / (torso_half*2) | 306 |
| Upper centre | (0, 0.012, 1.425) | 309 |
| Pants hip scale | 0.40 / src_hip | 336 |
| Pants crotch | 0.815 | 337 |
| Collision displacement cap (non-pants only) | 0.03 total / 0.02 per step | 462-467 |
| L/R side threshold (bone mask) | 0.065 | 490 |

### Push-only bones

`[UPSTREAM-CODE]` `PUSH_ONLY = ('neck','neck1','head','lefthand','righthand')`. In conform and tighten only the
direct pull toward those bones is vetoed, and only before smoothing: conform zeroes the pull amount for
push-only faces when `excess>0`, and tighten zeroes `amount` for vertices whose nearest body face is on a
push-only bone. Both stages then smooth the field/move (grid smoothing in conform, `_smooth_scalar` along the
mesh in tighten) and apply the result to every vertex, so movement from neighbouring vertices can still
propagate onto push-only vertices; they are not guaranteed to stay unpulled. Citations:
`dayz_model_tools/modules/clothing_fit.py:42`, `dayz_model_tools/modules/clothing_fit.py:395-410`,
`dayz_model_tools/modules/clothing_fit.py:691-701`.

`neck`, `neck1`, `head`, `lefthand`, `righthand`.

### The reference has no hair/beard: `_ca.paa` materials are dropped

`[UPSTREAM-CODE]` When building the `Body` from the reference, faces whose material ends in `_ca.paa` (hair and beard
with a transparent texture) are omitted. The head texture is called `body_bearded_co` and **is kept**. For the
neckline cover, it copies the torso part not covered by the garment as a "neck plug". Citations:
`dayz_model_tools/modules/clothing_fit.py:117-123`, `dayz_model_tools/modules/clothing_fit.py:783-812`.

### "Rotated model" is fixed by 180° about vertical before weighting

`[UPSTREAM-CODE]` `if flip: V = V * (-1,-1,1)` in Blender space (det +1: a 180° turn about vertical Z, no
reflection; faces are not inverted). It is applied before aligning/weighting, and since weights are recomputed from
the body there is no need to swap L↔R selections (unlike re-exporting an already-weighted p3d). Citation:
`dayz_model_tools/modules/clothing_fit.py:976`, `dayz_model_tools/docs/en/obleceni-kus.html`.

`[INFERRED]` The "no L/R swap needed" follows from the transfer being later and body-based
(`dayz_model_tools/modules/clothing_fit.py:996-997`). This is a different point in the flow from the skill's killer
#2 (rotate 180° about +Y **and** swap `left*`/`right*`), which applies to re-exporting an already-weighted mesh.

## Weighting: masks, transfer, cleanup and blend

### Per-vertex bone mask (lateral veto only outside the midline band)

`[UPSTREAM-CODE]` `_bone_mask` zeroes left bones only for vertices with `x<-0.065` and right bones only for
`x>0.065` (`mask[np.ix_(P[:,0]<-0.065,left)]=0.0`, `mask[np.ix_(P[:,0]>0.065,right)]=0.0`); vertices inside
`|x|<=0.065` keep both sides, so the mask alone does not guarantee that no vertex crosses the midline. On torso
garments the sleeve is faded from spine bones and the torso from arm bones by smoothstep weights (not a hard veto);
the hem follows mostly `pelvis` (thigh only ×0.3). On pants, bones whose names contain `arm`, `hand`,
`shoulder`, `neck`, `head`, `spine2`, `spine3`, `wrist` or `elbow` are nulled for every vertex
(`mask[:,upper]=0.0`, with no height condition) — `spine` and `spine1` are outside that veto and remain
available; only the opposite-leg veto is height-gated, applying below the crotch
(`below=P[:,2]<labels.get('crotch',0.8)`), and `toebase` is always nulled for pants. The final weights are not guaranteed by the mask alone: vertices left empty after masking are
filled from the pre-mask raw weights (`if empty.any(): W[empty]=raw[empty]`). Citations:
`dayz_model_tools/modules/clothing_fit.py:481-511`, `dayz_model_tools/modules/clothing_fit.py:538-553`.

### Weight transfer by inverse distance to the nearest face

`[UPSTREAM-CODE]` `stage_weights` takes the nearest body face, interpolates its weights by `1/max(dist,1e-4)`,
applies the bone mask, smooths in space (`Grid`, sigma 0.022) and along the mesh (`_smooth_scalar`, 12 iterations);
fills empty spots with the pre-mask raw weights (see the bone-mask section above); makes small parts rigid
(<20 % of vertices and bbox span norm < 0.08 m: zips, loops, buttons, averaged per component, which can re-spread
weights within that component) and normalises top-4 with threshold 0.05 for pants and 0.07 otherwise. It reports
`rigid_parts` and `components`. Citations: `dayz_model_tools/modules/clothing_fit.py:532-553`.

The add-on's README names the equivalent as **"Nearest Face Interpolated"** transfer:
`dayz_model_tools/README_AUTOFIT_1_9.md:37`.

### Leg bones removed from torso garments (for the bind)

`[UPSTREAM-CODE]` `_remove_upper_clothing_leg_weights` deletes leg bone groups in `JACKET/SHIRT/VEST/BACKPACK`; the set
is `_DAYZ_LOWER_BODY_BONES` (16 bones from the hip down, including `*hipextra`, `*upleg(roll)`, `*kneeextra`,
`*leg(roll)`, `*foot`, `*toebase`). Citation: `dayz_model_tools/modules/clothing_blender.py:1056-1063`.

`lefthipextra, leftupleg, leftuplegroll, leftkneeextra, leftleg, leftlegroll, leftfoot, lefttoebase,
righthipextra, rightupleg, rightuplegroll, rightkneeextra, rightleg, rightlegroll, rightfoot, righttoebase`.

### Pants preview re-transfers full-body weights

`[UPSTREAM-CODE]` In the weight preview, if the garment is `PANTS` and lacks the stamp
`dayz_pants_preview_weights=='full-body-v1'`, it redoes the transfer from the reference in REST with
`clear_existing=True` and then calls `_cleanup_weights(context,obj,settings.clothing_weight_clean,settings.clothing_max_influences,...)`
— a weight-clean threshold and a maximum-influences limit, not a garment looseness value — because the preview
needs whole-body weights. Citation: `dayz_model_tools/modules/clothing_blender.py:1066-1077`.

### `weight_stats` ignores technical selections; 1e-6 threshold

`[UPSTREAM-CODE]` A vertex counts as "unweighted" if it has no group with weight `>1e-6`; if `weight_names` is
passed, only those groups (DayZ bone groups) count, so technical selections do not enter the influence computation;
`over` counts vertices with >4 groups and returns the maximum. Citations:
`dayz_model_tools/modules/clothing.py:6-15`, `dayz_model_tools/modules/clothing.py:66-76`.

### Cleaning old groups without destroying named selections

`[UPSTREAM-CODE]` Before transfer, old groups are deleted, but only if the name belongs to the reference (old DayZ
weights) or matches a bone of the attached armature; technical **named selections** (e.g. `hiddenSelection`) are
**not** deleted and do not count toward the influence limit, because `normalized_weight_plan` receives only DayZ bone
groups. Citations: `dayz_model_tools/modules/clothing.py:18-24`,
`dayz_model_tools/modules/clothing.py:66-76`, `dayz_model_tools/README_AUTOFIT_1_9.md:44-46`.

### `merge_parts`: clear foreign weights, custom normals, UVs and ngons

`[UPSTREAM-CODE]` When merging parts it bakes `matrix_world`, clears *custom split normals*, renames the first UV to
`UVMap`, deletes shape keys, **deletes all vertex groups** ("weights from a foreign FBX skeleton must not reach the
P3D"), sets `use_smooth`, applies 60° auto-smooth (or `set_sharp_from_angle` on Blender ≥4.1) and triangulates ngons
(>4 vertices). Citations: `dayz_model_tools/modules/clothing_fit.py:823-853`.

### Temporary armature + Preserve Volume for sleeves; final bind is linear

`[UPSTREAM-CODE]` To fit sleeves, v1.9 uses a **temporary armature with Preserve Volume** (which keeps the sleeve
section, shoulder seam and elbow) instead of deforming vertices directly; the **final bind, however, is standard
linear skinning** (no Preserve Volume) with Parent Inverse. The sleeve fit stores a reversible copy in the
`DayZ Sleeve Fit Backup` collection. Citations: `dayz_model_tools/README_AUTOFIT_1_9.md:11`,
`dayz_model_tools/README_AUTOFIT_1_9.md:39-41`, `dayz_model_tools/README_AUTOFIT_1_9.md:53-57`.

`[UPSTREAM-CLAIM]` Each Auto/Manual sleeve fit creates a **hidden return copy** in the `DayZ Sleeve Fit Backup`
collection; a button **restores the pre-fit coordinates without losing the global DayZ scale/position**. The
automatic fit is a **non-destructive preview** by default: it uses a **temporary Armature modifier with Preserve
Volume** but **never applies it** to the vertices. After the first `AUTO FIT + WEIGHT`, the "Ropa de origen" field
moves by itself to the prepared target. On a new Auto Fit, old `_DAYZ` copies are hidden (recoverable via
Outliner/Alt-H) and **the new fit always copies the intact original import**, so scale and pose do not accumulate.
Citations: `dayz_model_tools/CHANGELOG.md:260`, `dayz_model_tools/CHANGELOG.md:227-228`,
`dayz_model_tools/CHANGELOG.md:271-272`, `dayz_model_tools/CHANGELOG.md:384-387`,
`dayz_model_tools/CHANGELOG.md:377-380`.

### Bind from the source pose: bone heat on the source skeleton, then reset to REST

`[UPSTREAM-CLAIM]` `FIT A LA POSTURA DAYZ (REST)` and `AUTO FIT + WEIGHT` use a **real source-pose bind**: Blender
**Bone Heat / Automatic Weights** first computes the weights **by jacket topology on the source skeleton**, and
**then the same armature is reset to the DayZ REST pose**. This replaces hand-estimated weight fields and resolves the
shoulder seam without visible helper sleeves; when done, the source rig is removed and only the DayZ Player Rig
remains. Citation: `dayz_model_tools/CHANGELOG.md:453`.

### Working-copy hygiene: never accumulate transforms on the old `_DAYZ`

`[UPSTREAM-CODE]` Each import gets a `batch` id (`dayz_clothing_<ms>`) and each working copy a
`dayz_clothing_working_batch` (`dayz_working_<ms>`); the fit always creates a new copy from the original import,
because anatomical fit must not accumulate transforms on the previous `_DAYZ`. Old copies are hidden. Citations:
`dayz_model_tools/modules/clothing_blender.py:281-286`,
`dayz_model_tools/modules/clothing_blender.py:393-405`,
`dayz_model_tools/modules/clothing_blender.py:530-542`.

## Mesh and geometry helpers (portable)

### `Grid`: topology-independent normalised volumetric smoothing

`[UPSTREAM-CODE]` A grid that "spreads" values through space and blurs them with a separable 3-axis Gaussian kernel,
with trilinear reads at arbitrary points. It applies smooth fields (normals × displacement, weights) without
depending on mesh density or topology; points outside the range clamp to the border. Citations:
`dayz_model_tools/modules/clothing_fit.py:60-102`.

### Safe BVH, weld and pairwise split

`[UPSTREAM-CODE]` `_safe_tree` filters faces with out-of-range, non-unique, non-finite or <3 vertices before
`BVHTree.FromPolygons`; with `DMT_DEBUG` it prints how many were dropped. `_weld` merges vertices by distance
(tolerance 2e-4 of size) regardless of orientation. `_split_pair` looks for a cut between two adjacent pieces (a gap
on one axis, 20–80 % split). Citations: `dayz_model_tools/modules/clothing_gear.py:32-37`,
`dayz_model_tools/modules/clothing_gear.py:63-89`.

### Fit diagnostics (quantitative gate)

`[UPSTREAM-CODE]` The log reports `inside_pct` (vertices inside the body), `pokes` (body points through the cloth),
`min_mm`, `median_mm`, `gap_mm` per zone (`rukav`/sleeve, `trup`/torso, `lem`/hem), `through_layers` (intersections
with lower layers) and `rigid_moved`; the final message concatenates "inside body X %, body through cloth Y points,
min gap Z mm, typical W mm". Citations: `dayz_model_tools/modules/clothing_fit.py:1008-1013`,
`dayz_model_tools/modules/clothing_oneclick.py:60-65`, `dayz_model_tools/modules/clothing_fit.py:929-938`.

`[UPSTREAM-CODE]` The gear path's `_result_log` records `final={inside_pct, min_mm, median_mm, pokes}` against the
body (`sd<0` = inside), but its `pokes` field is hard-coded to 0, not computed; only `inside_pct`, `min_mm` and
`median_mm` are measured criteria there. Citations:
`dayz_model_tools/modules/clothing_gear.py:105-108`, `dayz_model_tools/modules/clothing_gear.py:1010-1020`.

## Gear: boots, helmets, gloves, masks and glasses

`[UPSTREAM-CODE]` Target measurements "from SFM MLOD items (gap from the body, median)": boots 12–23 mm gap and
0.29–0.34 m length; gloves 2 mm; masks 7–14 mm; helmets 20–30 mm. Constants: `BOOT_LENGTH=0.31`, `BOOT_SOLE=-0.010`,
`HELMET_GAP=0.008`, `HELMET_SHELL=0.024`, `HELMET_SHELL_MIN=0.008`, `HAND_MIN_VERTS=1200`,
`HEAD_CENTER=(0.0,-0.015,1.69)`. Boot orientation is by "long sole down, shaft up over the heel", with vertical Z
favoured (×1.7). Citations: `dayz_model_tools/modules/clothing_gear.py:1-5`,
`dayz_model_tools/modules/clothing_gear.py:21-29`, `dayz_model_tools/modules/clothing_gear.py:124-144`.

| Constant | Value |
|---|---|
| BOOT_LENGTH | 0.31 m |
| BOOT_SOLE | -0.010 m |
| HELMET_GAP | 0.008 m |
| HAND_MIN_VERTS | 1200 |
| HELMET_SHELL | 0.024 m |
| HELMET_SHELL_MIN | 0.008 m |
| HEAD_CENTER | (0.0, -0.015, 1.69) |
| boots | gap 12–23 mm; length 0.29–0.34 m |
| gloves | gap 2 mm |
| masks | gap 7–14 mm |
| helmets | gap 20–30 mm |

### Helmet fitted by the internal cavity

`[UPSTREAM-CODE]` `fit_helmet` detects the inner cavity with rays from an origin at 42 % of height; it computes
`ratio_x/ratio_y` so the head fits (`gap=HELMET_GAP+ease`); if the front face is open (`open_face`, forward rays with
`dirs[:,1]<-0.45` and <55 % hit) it uses only `ratio_x`; it limits external size to 0.205–0.34 m; it then pushes so
skull/helmet do not pass through the shell and re-scales toward the outer shell target `HELMET_SHELL` using the
35th percentile of shell excess (scale factor clipped to 0.82–1.0, and unchanged if fewer than 40 shell rays hit).
If no cavity is detected (<20 points) it raises a `RuntimeError` reporting that the helmet has no recognisable
inner cavity. Citations: `dayz_model_tools/modules/clothing_gear.py:938-988`,
`dayz_model_tools/modules/clothing_gear.py:917-935`.

`[UPSTREAM-CLAIM]` Helmet size is decided by the **outer shell above the skull (24 mm like the templates)**, not by
the inner cavity; a thick helmet used to come out giant. Citation: `dayz_model_tools/CHANGELOG.md:203`.

`[UPSTREAM-CODE]` If the helmet's minimum Z is <1.48, the lower part (a hood over the shoulders) blends with body
weights (`1-smoothstep(1.48,1.60,z)`); otherwise all weight goes to the `head` bone. Citation:
`dayz_model_tools/modules/clothing_gear.py:983-987`.

`[UPSTREAM-CODE]` `_scene_mask` takes the mesh marked `dayz_clothing_working` of type `MASK` and passes it as an extra
obstacle (`under`) to the helmet, so the helmet does not pass through an already-fitted mask. It uses `matrix_world`
to transform. Citations: `dayz_model_tools/modules/clothing_gear.py:1001-1016`.

### Gloves: geodesic hand analysis and finger fitting

`[UPSTREAM-CODE]` It separates hands by connected components; finds the border (largest open loop); runs a geodesic
Dijkstra from the cuff; identifies up to 4 fingers by "fusion points"/valleys; reconstructs the thumb by position in
the knuckle row; deforms fingers as a "tube" over DayZ hand curves (rig `resources/hand_rig.json`), with a radius
table by ray onto the body finger (`_finger_table`, rows=22, cols=24, clip 0.002–typical*1.5). If it does not
recognise fingers (mitten), it uses a length/direction rigid fit. Citations:
`dayz_model_tools/modules/clothing_gear.py:209-318`, `dayz_model_tools/modules/clothing_gear.py:440-503`,
`dayz_model_tools/modules/clothing_gear.py:548-555`, `dayz_model_tools/modules/clothing_gear.py:730-788`.

`[UPSTREAM-CODE]` Glove weights use a temporary `dmt_hand` armature with bones `prefix+'hand'` and, per finger,
`prefix+'hand'+{thumb,index,middle,ring,pinky}+{1,2,3}`; it does `parent_set(type='ARMATURE_AUTO')` (heat weights) and
blends the body's hand weight with the phalanx weights; for finger vertices (`finger>=0`) the hand share is forced
to 1.0 and then redistributed across hand+phalanx bones by the heat weights (not left as 100 % on the hand bone
alone). At the end it limits to top-k with threshold 0.03 and normalises. Citations:
`dayz_model_tools/modules/clothing_gear.py:657-689`, `dayz_model_tools/modules/clothing_gear.py:692-711`.

`[UPSTREAM-CODE]` If `verts/hands < HAND_MIN_VERTS(1200)` it subdivides (up to 2 rounds). If only one hand of a pair is
recognised, the other is discarded and the good one mirrored (`mirror_copy` on X) instead of deforming badly; a
single-glove input is likewise mirrored to form the pair. Citations:
`dayz_model_tools/modules/clothing_gear.py:714-721`, `dayz_model_tools/modules/clothing_gear.py:741-743`,
`dayz_model_tools/modules/clothing_gear.py:771-775`, `dayz_model_tools/modules/clothing_gear.py:111-119`.

`[UPSTREAM-CODE]` The cuff is limited with `limit_tube` over `forearm`, `forearmroll`, `forearmextra`, `wristextra`,
allowance 0.007, blend `1-smoothstep(0.92,1.04)`, `keep=0.25`, and only for non-finger vertices of that side; palm
gap 2.5 mm + ease and cuff 4.5 mm + ease (`_hug_palm`). Citations:
`dayz_model_tools/modules/clothing_gear.py:779-785`, `dayz_model_tools/modules/clothing_gear.py:563-578`.

`[UPSTREAM-CODE]` `_finger_table` samples the body finger radius with rays on a 22×24 grid: each ray starts
0.035 m outward from the finger-axis point (`Vector(origin+d*0.035)`), is cast inward (`Vector(-d)`) with a
0.06 m ray length, and the recorded radius is `0.035-hit[3]`; the table is clipped to 0.002–typical*1.5 and
smoothed 3 times. `_unfold` detects folded faces (`cross·normal<0.25`), smooths them and returns them to the body
(gap); budget 4 cycles × 16 iterations. Citations: `dayz_model_tools/modules/clothing_gear.py:440-453`,
`dayz_model_tools/modules/clothing_gear.py:593-620`.

`[UPSTREAM-CLAIM]` Gloves carry **finger bones** and hold the weapon; fingers **wrap around the DayZ fingers**, and
the **palm and cuff fit to 2–5 mm of the hand**. If the second glove is missing it is **duplicated by mirror**. Internet
gloves are **smoothed before fitting** (sparse mesh), points split at **texture seams** are kept together, and an
**unknown hand is replaced by the mirror of the good one**. Citations: `dayz_model_tools/CHANGELOG.md:207`,
`dayz_model_tools/CHANGELOG.md:206`, `dayz_model_tools/CHANGELOG.md:198`, `dayz_model_tools/CHANGELOG.md:194`.

### Mask vs scarf: "tube" topology

`[UPSTREAM-CODE]` `_tube_axis` decides whether the model is a scarf/collar (at least two openings with the second
at least 35 % of span, separation length ≥15 % of span, axis aligned ≥0.8 with a coordinate axis, height ≤2× width);
if so it uses `fit_scarf` (scale by neck+lower-jaw width + 18 mm; it must not go above z 1.675 or it blocks the
view). Otherwise it treats it as a hood/mask over the skull. Citations:
`dayz_model_tools/modules/clothing_gear.py:863-875`, `dayz_model_tools/modules/clothing_gear.py:878-893`,
`dayz_model_tools/modules/clothing_gear.py:896-909`.

`[UPSTREAM-CODE]` Target width = neck + lower-face width (z<1.66) + 18 mm; the bottom rests 1 cm below the neck's
minimum Z; `fit_scarf` uses cfg `gap=0.006+ease, min_gap=0.002+ease*0.5, tight=1.0, sigma=0.014, relax=24, hug=0.04`
and weights by `stage_weights(...,'head')`. Citation: `dayz_model_tools/modules/clothing_gear.py:878-893`.

### Glasses: width from the face at eye height

`[UPSTREAM-CODE]` It scales so width is `eyes[:,0].ptp()*1.04` where `eyes` = head vertices with z in (1.66,1.73);
centres on x, fixes z to 1.695 and moves forward in Y ahead of the nose (`eyes[:,1].min()-0.008`). 100 % weight to
the `head` bone. Citation: `dayz_model_tools/modules/clothing_gear.py:991-998`.

### Gear fit delegates to the clothing fit module

`[UPSTREAM-CODE]` The gear module delegates to `clothing_fit` (`Body`, `stage_conform`, `stage_collide`,
`stage_weights`, `limit_tube`, `Grid`, `_smoothstep`, `_components`, `_top_k_normalize`, `ARM_JOINTS`, `LEG_JOINTS`,
`GARMENTS`); the conform/collision/weight thresholds it inherits are those defined in `clothing_fit`.
Citations: `dayz_model_tools/modules/clothing_gear.py:19`,
`dayz_model_tools/modules/clothing_gear.py:198-201`, `dayz_model_tools/modules/clothing_gear.py:291-292`.

### Per-piece controls: looseness and orientation

`[UPSTREAM-CLAIM]` "Looseness mm – 0 = tight to the body, 10 = looser". "Model faces backwards" is ticked when the
model faces the wrong way. For gloves the tool finds the fingers, boots go over the trouser leg and the helmet sits
on the skull. Citation: `dayz_model_tools/docs/en/obleceni-kus.html`.

---

The harvest continues in [dayz-model-tools-harvest-2.md](dayz-model-tools-harvest-2.md): character split and import,
packaging (LODs, selections, config, ground), UI/workflow, literal templates, porting candidates, conflicts and the
"not verified" list.
