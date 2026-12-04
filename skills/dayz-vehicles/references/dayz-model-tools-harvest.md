# DayZ Model Tools 1.37.2 harvest for dayz-vehicles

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

- The **whole import pipeline is geometric heuristics**: unit auto-scale, axis rotation, nose-by-vote, wheel
  circle fit, seat/steering/light/opening detection. None of it needs Blender except mesh I/O; it ports as a
  headless preprocessor (see `## Porting candidates`).
- **Wheel wobble has a measurable cause**: fit a circle to the tyre perimeter and use its centre and the
  wheel's own axis, and only include geometry inside the tyre outline. Upstream measured 0.2–0.5 mm residual
  (`[UPSTREAM-CLAIM]`), and the code threshold recipe is here.
- **A door/hood/trunk submodel recipe**: proxy-relative origin, duplicated inverted faces so the inside is
  visible when open, per-role model class and hinge axis, LOD ratios, Geometry/View/Fire content.
- **A literal `model.cfg` skeleton + animation set** (bone list, wheel spin, damper, steering, driving
  wheel, door angles) and a **literal `config.cpp` set** (CfgPatches, CfgSlots, ProxyVehiclePart, wheel
  classes with `radiusByDamage`, DamageZones HP/transfers, Crew).
- **The 1.30 script overrides** the pack only names: electricity-source device, engine-heat
  `UniversalTemperatureSource`, door/get-in contract, seat indices, sound attenuation, debug spawn.
- **A transferable-template idea**: a JSON baked from a vanilla MLOD (memory points, seat boxes, wheel
  centres, damper clouds) plus a piecewise `Mapper` that re-anchors each point on the new car.
- One hard **conflict**: the add-on's fixed 65535/60000 vertex budget against this pack's measured, lower,
  non-portable ceiling. The pack's measurement wins (see `## Conflicts with this skill`).

## Coordinate frame, scale and orientation

The add-on does all its arithmetic in one frame and converts only at the Blender boundary.

- **P3D frame of the plugin: `x = driver side (+)`, `y = up`, `z = nose (−)`.** Blender is `(x, z, y)`, so
  the bridge is `_bl(p) = (p[0], p[2], p[1])` and every subsequent calculation stays in the plugin frame.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:8`, `:25-28`
  The left-handed `+x` = driver side agrees with the pack's convention; the explicit triple
  `x / y-up / z-nose−` is the add-on's own convention note.
- **Unit auto-detection from the model's extent.** The extent is the 0.5–99.5 percentile range per axis.
  If its maximum is `> 1500` assume millimetres (×0.001); if `> 25` assume centimetres (×0.01); if
  `< 1.5` try factors `(10, 100, 1000, 39.37)` until that same maximum extent measures 2.5–15 m, and
  if none fits use **×100**. It annotates `jednotky zdroje x{scale}` (source units, formatted with `%g`).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:388-395`
  The 39.37 (inches) and the ×100 fallback are heuristics, not an engine limit.
- **Longitudinal-axis auto-rotation.** If the X extent exceeds the Z extent ×1.05, rotate 90° with
  `(x,y,z) → (−z, y, x)`, leaving the length along Z. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:397-398`
- **Nose detection by weighted votes.** It decides "nose at −z" by scoring (sign `+1` means the nose
  is at `+z`): a seat pair (weight 2.0, sign `+1` when the cushion centre Z is greater than the backrest
  centre Z), a one-piece seat (2.0, from `_whole_seats`), the steering wheel (1.0, sign `+1` when its
  centre Z is greater than the mean backrest centre Z), and `front`/`rear` face names. The name vote
  only fires when a side has more than 20 vertices: weight 3.0 when both sides have `> 20` vertices
  (comparing their median Z), 1.5 when only one side has `> 20` (compared against the median Z of all
  points). Seats and steering are only counted between the axles (see the detectors below). If
  `score > 0` it rotates 180° with `(−x, y, −z)` and re-detects once. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:405-428`
- **Front/rear word lists** (`FRONT_WORDS` / `REAR_WORDS`), matched by word prefix against each face's
  object and material name. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:199-212`
  - FRONT: `engine, motor, grille, grill, headlight, head_light, headlamp, radiator, hood, bonnet, front,
    kapota, predni, frontbumper, bumper_f, f_bumper`
  - REAR: `taillight, tail_light, tail, exhaust, muffler, trunk, boot, rear, back, kufr, zadni, tailgate,
    rearbumper, bumper_r, r_bumper`
- **Final placement: axles centred and tyres on the ground.** After orienting, it centres on the
  midpoint of the extremes of the wheel centres in X and Z (not a mean, not the model bounding box)
  and lowers the car until the lowest tyre point (`centre_y − radius`) is at `y=0`:
  `move = (−(max(xs)+min(xs))/2, −bottom, −(max(zs)+min(zs))/2)` where `xs`/`zs` are the wheel-centre
  coordinates. If the steering wheel then sits at negative X it also mirrors X and re-detects.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:429-441`
- **The changelog's own account of the same heuristics** (a second, human-readable statement with the
  failure it fixed): front/rear by votes, seats only between the axles, steering wheel and
  `engine`/`grille`/`headlight` vs `tail`/`exhaust`/`trunk`; the Dodge came out reversed and mirrored before
  because bumper pieces looked like seats. A round piece on the car's side or turned sideways is not a
  steering wheel — that made the Olga look mirrored. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:140`,
  `dayz_model_tools/CHANGELOG.md:130`

## Wheel detection and wheel geometry

- **`wheel_fit`: exact wheel axis and centre.** Fits a plane by SVD (least-variance direction is the axis),
  forces the axis toward `+x`, and if `abs(axis_x) < 0.9` (not a cylinder) falls back to the car axis
  `(1,0,0)`. It projects to the plane and **least-squares fits a circle** on the outer ring
  (`r >= 70th percentile`) by solving `[2X 2Y 1]·[cx,cy,k] = X²+Y²`. The returned centre uses that fit
  (with the axial midpoint), but the returned radius is the maximum radial distance of all projected
  points, not the fitted circle radius; the deviation is the maximum departure of ring radii from
  their 95th percentile. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:80-98`
- **Why this matters (upstream):** the centre and axis must come from the tyre itself — *without this the
  wheel wobbles and bounces when it spins*; and **only parts inside the tyre outline belong to the wheel** — a
  wheel-arch plate at the box corner rotated with the wheel and looked off-centre. If the circle fit departs
  more than `0.25·R` from the box centre, it uses the box centre. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/modules/vehicle_fit.py:122-130`, `dayz_model_tools/CHANGELOG.md:133`
  Measured residual of the fitted centre: Dodge 0.2 mm, Olga 0.5 mm. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:129`
- **`find_wheels`: acceptance criteria and the `1_1/2_1/1_2/2_2` key.** A component is a wheel candidate
  when `count >= 12`, mean diameter `d = (size_y + size_z)/2` with `0.3 < d < 1.8`, near-cylindrical
  (`abs(size_y − size_z) <= 0.15d`, `size_x <= 0.8d`), low (`lo_y <= ground + 0.12d`) and off-centre
  (`abs(centre_x) >= 0.2·width`, where `width` is the model's X extent). Per key only the candidate
  with the largest `d` is kept. Key = `('1' if x>0 else '2') + '_' + ('1' if z < median_z else '2')`
  where `median_z` is the median centre Z of the candidates; all four keys are required (no 3-wheel
  path). `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:101-131`, `:22`
- **Wheel submodel P3D: origin at the centre, axis exactly `+x`, outside face at `−x`.** It rebuilds the
  wheel relative to the detected centre and rotates the measured axis onto exact `+x` ("a slightly tilted
  tyre — camber, toe — would oscillate when it spins"); the outer side is left at `−x` "like the vanilla
  `nivaWheel`". The wheel call passes `ratio/2.5` as the argument (0.4, 0.2, 0.1 for the three
  `WHEEL_LODS` ratios) to `_lod_from_parts` with the single part `wheel`; inside that function
  `wheel` is a moving part (`part != 'zbytek'`), so the effective decimation ratio is
  `min(1.0, (ratio/2.5) * 2.5) = min(1.0, ratio)`, i.e. 1.0, 0.5 and 0.25 (written resolutions
  0, 1, 2). Its own collision
  cylinder is separate from the body one below: `_cylinder((0,0,0), r, w, 12)` with the full detected
  radius `r`, `w = max(width, 0.12)` and no selection names (`names=()`), used for Geometry, View and
  Fire; Geometry has `autocenter=0` and mass 15.0, Fire `rubberplate.rvmat`, Memory
  `invview=[-1.05,0,0]`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:886-910`,
  `dayz_model_tools/modules/weapon_fit.py:561-571`
- **`wheel_*_damper_land` as a cylinder in the body Geometry.** Per wheel the body Geometry adds a
  cylinder of radius `min(0.18, r*0.5)` and width `max(width, 0.15)` with selection
  `wheel_X_Y_damper_land`, built by `_cylinder` with its default `n=8` sides. This is not the wheel
  submodel's collision cylinder above. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:739-740`, `:522-527`
- **Wheel proxy arms are built per side.** From centre `c` the triangle is
  `[c, c + (0, 0, -0.21 if the key starts with '1' else +0.21), c + (0, 0.42, 0)]` in the P3D frame:
  a fixed 0.42 m arm in `+y` and a fixed 0.21 m arm at `−z` for driver-side (`1_*`) wheels and `+z`
  for passenger-side (`2_*`) wheels. Since the nose is at `−z`, the signed offsets are toward the
  nose on the driver side and toward the tail on the passenger side; the source comment describes
  them with the opposite direction words. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:673-678`
- **Wheel class numbers** (config): `width = max(detected_width*0.85, 0.12)`, and
  `radiusByDamage[] = {0, r, 0.3, r*0.83, 0.9998, r*0.69, 0.9999, r*0.55}`; the ruined twin gets
  `radius = r*0.55` and the same width. The final radius `r` is
  `detected_radius * wheel_cfg_radius / wheel_visual_radius` (template config radius over the
  measured vanilla wheel radius stored in the JSON). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1057-1058`, `:1164-1188`

## Steering wheel, seats, lights and openings

- **`find_steering`: tell the wheel from a round side part.** Requires `count >= 16` and a flat PCA
  (the candidate is discarded first when `s[0] < 1e-6`, before the quotients are evaluated; then
  `s[1]/s[0] >= 0.7`, `s[2]/s[0] <= 0.35`), radius 0.13–0.3 m (maximum radial distance in the PCA
  plane), centre height 0.6–1.7 m above ground, off-centre `abs(x) >= 0.12` (the code discards
  `abs(centre[0]) < 0.12`), normal `abs(n_x) <= 0.5`
  and `abs(centre_x) <= 0.75·half-width`; score is `s[1]/s[0] − s[2]/s[0]`. `find_steering` returns
  the PCA normal unflipped; the flip happens later, when the Memory axis is built: if `n_z>0` the
  normal is negated (no Y check). Callers also reject a steering wheel whose centre is not between
  the axles. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:138-152`, `:866-870`,
  `:450-451`
- **`find_seats`: horizontal cushion + vertical backrest.** Cushion when `count >= 8`, `size_y<0.2`,
  `0.3<size_x<0.8`, `0.28<size_z<0.85`, top height 0.3–1.1, `0.08<abs(x)<0.85`. Backrest when
  `count >= 8`, `0.3<size_y<1.0`, `size_z<0.45`, `0.3<size_x<0.8`, `abs(Δx)<=0.15`,
  `lo_b_y <= hi_c_y+0.2` and `hi_b_y >= hi_c_y+0.2`; the Z gap is `abs(centre_b_z − centre_c_z) <= 0.7`
  with no sign requirement, so "behind" is not enforced by this pairing. The pair with the smallest
  gap per side wins (driver if `x>0`); callers keep only seats between the axles (±0.3 m).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:155-176`, `:452-453`
- **One-piece seats split by shape.** With the nose already at `−z`, the cushion is the 85th percentile height
  of the front part; the backrest is everything well above `cushion + 0.12`; if the backrest lands in the
  front (`bz <= z0+0.1`) it is discarded (not a seat). Emits `cushion_box` / `back_box`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:344-382`
  Upstream's changelog: a one-piece seat is split into seat and backrest by shape, and the figure sits 24 cm
  lower and 17 cm behind (Dodge), hands on the wheel. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:134`
- **Orientation from a whole-seat pair, and a split rear bench.** With one-piece seats, a mirror pair in the
  cabin (opposite x within 0.12, nearly equal z within 0.15, both between the axles ±0.3) gives the nose
  direction: the upper part's mean Z is compared with the component centre; if it is at `−z` the vote is
  for a nose at `+z`. In the final allocation a full-width bench (`0.9 < size_x < 1.8`,
  `abs(centre_x) < 0.2`, behind the driver's backrest) is split in half only when a cargo role is still
  missing and a driver seat was found: the `+x` half is `cargo1`, the `−x` half is `cargo2`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:325-341`, `:373-381`
- **`find_lights`: front mirror pair, then pick the headlight.** Candidates are discarded when
  `count < 6` or `size.max() > 0.35`; valid when `min(size_x,size_y) >= 0.06`,
  `size_z <= 0.6·max(size_x,size_y)`, `max(size_x,size_y) <= 2.2·min(size_x,size_y)`, height 0.4–1.4,
  `0.15<abs(x)<1.0`, `lo_z < front+0.6`. Mirror pair when `abs(x_a+x_b)<0.08`, `abs(Δy)<0.05`,
  `abs(Δz)<0.08`, `abs(Δsize_x)<0.05`. Among pairs it picks the **largest area** (then the smallest
  `lo_z` on ties), so headlights, not indicators or bumper bolts; the `+x` member is returned as
  `left`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:179-196`
- **`find_openings`: doors/hood/trunk by name (multilingual) or by shape.** First by object/material name
  using `DOOR_WORDS`, `HOOD_WORDS`, `TRUNK_WORDS`, `REAR_DOOR_WORDS` (full lists under T04 below;
  named candidates need `count >= 4`). Rear doors are only split if the template's door set has them
  (`cargo1/2`); otherwise they stay in the body. If the name does not help: a door is a vertical
  lateral plate between the axles (`count >= 12`, `sign·centre_x > 0.7·half` for `sign` in
  `(1.0, −1.0)`, `size_x<0.3`, `0.4<size_y<1.2`, `0.7<size_z<1.8`, `lo_y>0.08`, centre strictly between
  the front and rear axle Z); hood/trunk is a flat top plate (`count >= 12`, `abs(x)<0.15`,
  `size_x > half`, `size_y<0.5`, `0.4<size_z<2.2`, `hi_y>0.45·H`, `size_x<2.1·half`, and centre within
  0.6 m past the relevant axle). Each door also takes same-side glass or skin within its Z range;
  one part cannot be two roles (first role in driver, codriver, cargo1, cargo2, hood, trunk order
  wins), and a part with `size.max()>=2.6` is dropped as body, not opening. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:215-302`
- **`opening_hinge`: hinge axis per role.** Doors = front vertical edge (`x = hi_x` for
  driver/cargo1, `lo_x` for codriver/cargo2; `z = lo_z+0.03`; axis points at `hi_y−0.08` and
  `lo_y+0.08`); trunk = upper front edge (`y=hi_y−0.02`, `z=lo_z+0.03`, X inset 0.15 from both
  sides); hood = upper rear edge (`y=hi_y−0.02`, `z=hi_z−0.03`, X inset 0.15) and, for **every**
  hood (not only the Niva's), the returned angle is the negation of the stored template angle.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:305-316`
- **Roles follow the chosen template, not a fixed list.** Crew roles are
  `roles = [r for r in CREW_ORDER if r in template['crew']]`, so seat detection runs only for the
  template's crew (driver+codriver in the first template, plus cargo1/cargo2 in the second).
  Separately, `find_openings` receives `tuple(doors)` — the keys of the template's door dict — not a
  fixed list, so rear-door roles exist only when that dict has them. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:624-630`, `:216`
  Upstream: the Olga 24 (`CivilianSedan`) is the 4-seat, 4-door template; rear doors (`cargo1`/`cargo2`) are
  found by name **or as the second panel behind the fronts**; rear seats or a full-width bench; script and
  `Crew` cover every seat; a seat with no door of its own (coupé) uses the front doors. **"Validated in
  game"**: 4 seats, 4 doors + trunk in slots, opening and entry follow door state. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:128`

## Template library and memory-point transfer

The add-on ships a JSON distilled from two vanilla cars and re-anchors it onto the imported model.

- **Origin of `resources/vehicle_templates.json`.** It is generated **only on the development machine**
  from the author's local MLOD conversions of vanilla cars (an `odol_reader` tool plus
  `p3d.write_p3d`). Coordinates are as the plugin writes them (`x` driver side `+`, `y` up, `z` nose `−`).
  Driving (engine, gearbox, sounds) is inherited in `config.cpp`; this file only holds data to seat the
  model. `[UPSTREAM-CLAIM]` `dayz_model_tools/modules/vehicle_templates.py:1-5`; generation
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_templates.py:112-165`
- **`Mapper`: transfer memory points in pieces.** It re-assigns a vanilla-template point to the new car by
  piecewise linear interpolation with three knots on X and Y and four on Z: **width**
  `[0, track, half]`, **height** `[ground, wheel axle, roof]`, **length**
  `[nose, front axle, rear axle, tail]`. `_interp` does not clamp its segment parameter `t`, so a
  value outside the knot range is extrapolated along the end segment (the last segment at the top
  end, the first at the bottom end). On X it keeps the sign
  (`copysign`). This is what lets a Niva template fit a car of another scale. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:463-488`
  It is exactly the "procedural anchor" that can drift out of line; each proxy should still be gated
  against its real memory point. `[INFERRED]`
- **Engine-part and headlight proxies from `template['parts']`.** For each key in `template['parts']`
  (proxy paths ending in `battery_car`, `radiator_car`, `sparkplug`, `replacement_headlight.001/.002`)
  it places a triangle at the mapped point; for a `replacement_headlight` key, when lights were
  detected, the anchor is instead the detected light centre on the matching side (`+x` side uses
  `left_centre`) offset by `(0, 0, 0.08)` — `+z` in the P3D frame, height unchanged. It adds the name
  `battery` or `radiator` when the path contains that word, otherwise no extra name. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:704-709`
- **`VANILLA` per-class data.** Per class (`OffroadHatchback`, `CivilianSedan`) the dict fixes the
  field names `p3d`, `wheel_p3d`, `wheel_class`, `wheel_ruined`, `anim_instance`, `camera`,
  `engine_pos`, `label`, `sounds`, `horn`, `lights`, `glow_plug`, `suspension`, `wheel_cfg`,
  `crew_proxy`, `parts`, `required`, `doors` (selection, slot, vanilla class, stored angle) and
  `seat_anim`. As single examples only: `anim_instance` is `HATCHBACK` for the first class and
  `glow_plug` is `False` in both. The sound assignments are template-dependent (10 fields in the
  first class, 8 in the second, which has no seat-shift sounds). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:13-58`
  The literal sound-set / light-profile values derive from Bohemia assets: read them there, do not
  copy them here.
- **Config-inheritance resolver (`_merge` / `resolve`).** `resolve()` recurses on the named class's
  `parent` first. `_merge` starts from that resolved base (`values` and `classes`), applies the
  node's own values, then merges each nested class: `external` classes are skipped; a child whose
  `parent` equals its own name inherits from the same-named class in the base; a child with any
  other `parent` inherits from the already-merged sibling of that name in the output; a child with
  no parent starts empty. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_templates.py:76-95`
- **Mass and wheel are measured, not invented.** Mass = sum of the vanilla Geometry-LOD point masses
  (fallback 1300 kg when the LOD has no mass array); wheel radius = `max sqrt(y²+z²)` over the first
  LOD of the wheel MLOD's points; width = `ptp(x)`. One example value only: the first template's
  stored mass is 1306.34 kg. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:154-158`; example value `[UPSTREAM-CODE]`
  `dayz_model_tools/resources/vehicle_templates.json:5`

- **Seat-box fallback when the template does not split them.** If the vanilla Geometry (or, for the
  cushion, ViewGeometry) has no `seat_<role>` + `seatback_<role>` pair, it derives boxes from the
  second stored point of the crew proxy triangle (which the source comment places at cushion
  height, 7 cm in front of the backrest): cushion
  `[x−0.26, y−0.38, z−0.45] .. [x+0.26, y, z+0.07]`, backrest
  `[x−0.26, y, z+0.07] .. [x+0.26, y+0.6, z+0.22]`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:143-147`
- **`damper_land` index.** Per wheel the template stores the centre in `wheels` and the Geometry
  points of the `wheel_<key>_damper_land` selection in `damper_land` (16 points per wheel in both
  templates, at two X offsets around the centre), used to locate the wheel's damping zone.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_templates.py:148-153`
- **Top-level JSON schema** (one object per vanilla class). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:157-163`,
  `dayz_model_tools/resources/vehicle_templates.json:1-2072`

  | Key | Content | Code use |
  |---|---|---|
  | `class` | vanilla class | parent of the generated `CfgVehicles` |
  | `label` | UI text | template selector |
  | `mass` | sum of Geometry mass | mass of the generated Geometry LOD |
  | `memory` | point → coord list | mapped onto the new car |
  | `parts` | proxy path → triangle | part proxies (battery, radiator, spark plug, headlight) |
  | `crew` | role → 3 points | crew proxy |
  | `crew_paths` | role → `crew_*.pNNN` path | `proxy:` selection |
  | `seats` | role → `seat`/`back` boxes | action boxes |
  | `wheels` | `1_1`…`2_2` → centre | mapping and wheel proxy |
  | `damper_land` | wheel → 16-point cloud | damper zone |
  | `wheel_visual` | radius/width | final radius scale |
  | `visual_box` | min/max | `Mapper` knots |
  | `geometry_props` | key/value pairs | Geometry properties |
  | `vanilla` | dict (see above) | sounds, lights, doors, suspension… |
  | `config` | stored config nodes (up to SimulationModule, AnimationSources, Cargo, ObstacleGenerator) | only SimulationModule, AnimationSources and Cargo are emitted as text into `config.cpp`; ObstacleGenerator stays stored and is not emitted by that loop |
  | `config_values` | fluid capacities/consumption values present in the class | emitted as plain assignments into `config.cpp` |

- **Memory-point catalog: schema, with a five-value sample.** The catalog is JSON content derived from
  Bohemia's assets, so only the shape is reproduced here, with one example key per group (five in
  total) and no coordinates. `[UPSTREAM-CODE]`
  `dayz_model_tools/resources/vehicle_templates.json:6-919`

  | Group | Example key (JSON line) |
  |---|---|
  | Suspension/wheel | `wheel_1_1_axis` :31 |
  | Door hinges | `axis_doors_driver` :79 |
  | Crew/entry | `pos_driver` :129 |
  | Seats | `seat_driver` :730 |
  | Lights/damage | `light_left` :203 |

  The remaining groups are described by category only, without reproducing their keys: further
  suspension, door-hinge, crew/entry, seat, light and damage points, plus engine/accessory,
  dashboard-axis, refill and exhaust/coolant points, and the template's own part-slot and proxy
  points. **Caveat from the code:** `_memory_points` skips whole prefix groups (among them the
  suspension, steering-hub, door/seat-axis, dashboard-axis, drive-wheel, proxy and wheel groups),
  and template-slot keys survive only when they are wheel-related and not the spare; the remaining
  chassis/engine/damage keys are transferred, mapped. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:846-856`
- **Two templates, schema only.** Both entries carry the same top-level keys above; they differ in
  crew roles (the first has driver/codriver, the second adds cargo1/cargo2) and in the door set (the
  second adds the two cargo doors). Their per-class values are read from the JSON / `VANILLA` dict
  at build time and are not reproduced here. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:13-58`
- **`parse_config` dependency.** The library is built by parsing the vanilla `config.cpp` with
  `weapon_templates.parse_config` and lifting `CfgVehicles/classes`, which yields `config` and
  `config_values`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_templates.py:112-116`, `:161-163`
  That parser was not inspected for this reference.

## LODs, collision geometry and mass

- **LOD ratios.** Car `LOD_RATIOS = ((1.0,1.0),(2.0,0.5),(3.0,0.25),(4.0,0.12))`; wheel
  `WHEEL_LODS = ((1.0,1.0),(2.0,0.5),(3.0,0.25))`. The second value is the decimation ratio.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:20-21`
- **Vertex budget: 65535 ceiling, two different targets** (conflict with this pack — see
  `## Conflicts with this skill`). The initial global scale comes from `budget_scale`, which aims at
  an internal estimate budget of 45000 rendered vertices (fixed parts are not decimated, floor
  0.02). Each visual car LOD is then measured with `odol_vertices(obj)` and, while
  `count > 60000`, the ratio is rescaled `ratio *= 60000/count*0.92` and the LOD rebuilt, with at
  most 6 measurements per LOD. The 65535 figure itself appears only in code comments as the
  binarize ceiling. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:712-721`;
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:487-510`
  The counter counts unique vertex×normal (×UV when a UV layer exists) combinations per loop; this
  pack's measured ceiling is lower and not portable (46.133 on the HH-60G, ×1.4205; ×1.46 on the
  OH-1). A dense mesh can pass the add-on's gate and still be refused by `binarize` with
  `Too many vertices`. `[INFERRED]`
- **Special LOD resolutions.** Geometry `1.0e13`, ViewGeometry `6.0e15`, FireGeometry `7.0e15`; Memory
  at `1.0e15` via `WF._memory_lod`. Car visual LODs are written at resolutions 0–3
  (`resolution − 1.0`). FireGeometry carries `rvmat='dz\\data\\data\\penetration\\metalplate.rvmat'`
  (body, doors) and `rubberplate.rvmat` (wheel). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:742`, `:753`, `:763`, `:801-804`, `:904-906`, `:713-722`;
  `dayz_model_tools/modules/weapon_fit.py:600-609`
- **`geometry_props` of the template.** The generated body Geometry LOD receives the template's
  stored `geometry_props` pairs (both templates store `autocenter=0`, `class=vehicle`,
  `lodnoshadow=1`). The first visual LOD (written resolution 0) also gets `lodnoshadow=1`; the
  others get no properties. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:157-160`,
  `dayz_model_tools/modules/vehicle_fit.py:722`, `:741-742`
- **Mass per point, weighted low (`1/(0.35+h)`).** Total mass is spread over the Geometry vertices with
  weight `w = 1/(0.35 + max(h,0))`, normalised, stored as the point attribute `p3d_mass` (FLOAT), so the
  centre of gravity sits low "like vanilla". `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:546-549`
- **Body split into convex hulls by zone.** It divides the body into three segments (front / cabin / rear)
  by seat positions (cabin `[min cushion Z −0.35, max backrest Z +0.1]`; without seats, cabin is the
  35–75 % span between the axles and the sill is the 60th height percentile), trims height (cabin to
  the `sill` threshold — or to the floor argument in the View call — the rest to the 92nd percentile)
  and generates convex hulls, skipping segments with fewer than 8 points. So wheels do not end up
  inside the body, front/rear are further split into: an inner slab (`abs(x)` at most the inner wheel
  edge minus 0.04), the upper part over the axle (`y >= axle height + 0.13`), and the bumper
  ahead/behind the tyre (past `axle Z ∓ (radius + 0.04)`). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:556-599`
- **`face_zones`: damage zones by centroid.** Each visual polygon is labelled `dmgzone_front` if its
  centroid `z < front+0.3`, `dmgzone_back` if `z > rear−0.3`, `dmgzone_fender_1_1`/`2_1` when
  `z < cab0` and `dmgzone_fender_1_2`/`2_2` when `z > cab1` (suffix `1` for `x>0`, else `2`), and
  `dmgzone_chassis` between `cab0` and `cab1`. These lower-case names are the visual-mesh groups;
  the Geometry/Fire pieces use `dmgZone_*` spellings. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:602-612`
- **Seat action boxes in Geometry and ViewGeometry.** Per role it adds `seat_<role>` and
  `seatback_<role>` to both (roles with neither a detected seat nor a template seat are skipped).
  In Geometry a detected cushion box is lowered to `max(cushion_lo_y − 0.25, 0.05)` at its base; a
  template-only seat is mapped through `Mapper`. The cabin floor height is
  `min(cushion box lo_y) − 0.02`, so the "sit" action points at the seat. In ViewGeometry the
  **cushion** box top is raised `+0.03` (the backrest box is unchanged). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:727-753`
- **FireGeometry: engine, fuel tank and lights.** Besides the body zones it adds `dmgZone_engine`
  (X `−0.35..0.35`, from `front+0.35` to `cab0−0.05`, top at `max(90th percentile of front-section
  heights − 0.05, wheel height + 0.2)`), `dmgZone_fuelTank` (X `−0.4..0.4`, `rear−0.9 .. rear−0.35`,
  between `max(wy−0.15, 0.15)` and `wy+0.05`) and a ±0.09 m box per detected front light
  (`dmgZone_lights_1_1` / `_2_1`). `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:754-763`
- **ViewGeometry excludes the doors so the action targets the door.** "Doors have their own View Geometry in
  the proxy: the body must not cover them, or the open action does not target them." It builds `view_ids`
  excluding both wheels and opening components. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/modules/vehicle_fit.py:744-747`
  This agrees in substance with the pack's rule that the door action is a raycast against the item's VG.
- **`_pieces_lod`: each piece = `componentNN` + its own selection.** Each convex piece is written to the LOD
  with a `componentNN` group (two digits) plus the extra selections the piece asks for (`dmgZone_*`,
  `seat_*`, …), so the mesh has identifiable components dual-tagged with their selections.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:530-553`
- **`_opening_p3d`: minimum 0.04 m collision box, `autocenter=0`.** The door box is thickened to
  `max(hi−lo, 0.04)` about its centre so a thin panel still has collision geometry; Geometry uses
  `autocenter=0` and mass 20. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:800-804`
- **LOD/geometry constants, condensed.** `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:20-21`, `:536-553`, `:712-722`, `:739-742`, `:753`, `:763`,
  `:900-909`; `dayz_model_tools/resources/vehicle_templates.json:1469-1482`

  | Constant | Value |
  |---|---|
  | Car LOD ratios | `1.0, 0.5, 0.25, 0.12` for resolutions 1/2/3/4 |
  | Wheel LOD ratios | argument `ratio/2.5` (0.4, 0.2, 0.1); effective `1.0, 0.5, 0.25` after the moving-part ×2.5 in `_lod_from_parts`, capped by `min(1.0, …)` |
  | Vertex budget | comment ceiling `65535`; estimate budget `45000`; per-LOD target `60000`, ×0.92, at most 6 measurements (conflict) |
  | Geometry / View / Fire | `1.0e13` / `6.0e15` / `7.0e15` |
  | Mass per point | `w = 1/(0.35+max(h,0))`, normalised |
  | Body damper_land cylinder | `r=min(0.18, r*0.5)`, `width=max(w,0.15)`, 8 sides, named `wheel_X_Y_damper_land` |
  | Wheel submodel collision cylinder | full `r`, `w=max(width,0.12)`, 12 sides, no names; mass 15.0; `invview=[-1.05,0,0]` |
  | Door Geometry | min box 0.04 m; mass 20.0; `autocenter=0` |

## `model.cfg`: skeleton, sections and animations

- **One model class per opening.** Each opening emits a `model.cfg` class named by its model field
  `class <name>_<role>: Default { SkeletonName = "<name>_CarDoors"; Sections[] = {"<sel>", "dmgzone_doors",
  "camo"}; }` (role as in driver/codriver/cargo1/cargo2/hood/trunk), on the shared skeleton
  `<name>_CarDoors` with a single bone `doors`. This model name is not the `config.cpp` part class
  (`<name>_Door_Driver` etc.), which points at this model's `.p3d`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:992-997`, `:1011-1016`, `:702-703`, `:1093-1099`
- **Bone list and `Sections[]` (literal).**
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:915-923`, `:976-991`
  - Bones (name/parent pairs): `drivewheel`, `wheel_1_1_damper`, `wheel_1_1_steering`, `wheel_1_1`,
    `wheel_2_1_damper`, `wheel_2_1_steering`, `wheel_2_1`, `wheel_1_2_damper`, `wheel_1_2`,
    `wheel_2_2_damper`, `wheel_2_2`, `crewdriver`, `crewcodriver`, plus `crew<role>` for each further
    crew role and one bone named by each opening's selection (`<sel>`, parent empty).
  - Sections: `camo, drivewheel, light_left/right, light_brake_1_2/2_2, light_reverse_1_2/2_2,
    light_1_2/2_2, light_dashboard, reflector_1_1/2_1, dmgzone_chassis, dmgzone_front/back,
    dmgzone_fender_1_1/1_2/2_1/2_2`.
- **Wheel spin animation.** `type="rotation"`,
  `source="wheelfrontleft|wheelfrontright|wheelbackleft|wheelbackright"`, `selection="wheel_X_Y"`,
  `axis="wheel_X_Y_axis"`, `minValue=0`, `maxValue=6.2831855`, `angle0=0`, `angle1=-6.2831855` (one full
  turn, negative sign). `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:926-937`
- **Damper animation (translation).** `source="damper_X_Y"`, `selection="wheel_X_Y_damper"`,
  `axis="wheel_X_Y_damper_axis"`, `minValue=0`, `maxValue=1`, `offset0 = −down`, `offset1 = +up`,
  taken from the template's suspension for that axle (front for `_1`, rear for `_2`). One example
  only: the first template's front axle uses down 0.0833 and up 0.0882. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:938-949`;
  `dayz_model_tools/modules/vehicle_templates.py:24`
  The axis is built from 1 m, so metres and fraction coincide — coherent with the pack's note on the
  `offset0/offset1` ambiguity.
- **Steering and steering-wheel animation.** `steering_X_Y` is emitted only for the front wheels
  (`source=turnfrontleft|turnfrontright`, `axis=wheel_X_Y_steer_axis`, `minValue=-1.5707964`,
  `maxValue=1.5707964`, `angle0=1.5707964`, `angle1=-1.5707964`). `DrivingWheel` is emitted only when
  a steering wheel was detected: `source="steeringwheel"`, `selection="drivewheel"`,
  `axis="drivewheel_axis"`, `minValue=-1`, `maxValue=1`, `angle0=3.1415927`, `angle1=-3.1415927`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:950-973`
- **Opening animation.** `class Doors_<role>` with `type="rotation"`,
  `source="doorsdriver|doorscodriver|doorscargo1|doorscargo2|doorshood|doorstrunk"`,
  `selection="<sel>"`, `axis="<sel>_axis"`, `minValue=0`, `maxValue=1`, `angle0=0`,
  `angle1=<emitted angle>`. Stored template angles and emitted angles differ for the hood: the
  stored hood angle is −1.4835298 in both templates, but `opening_hinge` negates it for every hood,
  so the emitted `angle1` is **+1.4835298**. Other roles emit their stored angle (for example the
  stored driver angle −1.3962635 is emitted unchanged). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:974-991`, `:305-316`;
  `dayz_model_tools/modules/vehicle_templates.py:29-33`, `:50-55`

## `config.cpp`: classes, slots, wheels, damage and crew

- **CfgPatches.** `units[] = { "<name>", "<name>_Wheel", "<name>_Wheel_Ruined", <one part class per
  opening> }`; `requiredAddons[]` comes from the template's `required` tuple; `requiredVersion = 0.1`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1117-1126`;
  `dayz_model_tools/modules/vehicle_templates.py:28`, `:49`
  The opening part classes appear in `units[]` as well as the car and its two wheel classes.
- **CfgSlots per wheel.** For each of the four:
  `class Slot_<name>_Wheel_X_Y { name="<name>_Wheel_X_Y"; displayName="<display> - kolo X_Y";
  selection="wheel_X_Y"; ghostIcon="set:dayz_inventory image:wheel"; }` (`kolo` is Czech for
  "wheel"). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1145-1154`
- **CfgNonAIVehicles `ProxyVehiclePart` for wheel and doors.**
  `class Proxy<name>_wheel: ProxyVehiclePart { model="\<prefix>\<name>_wheel.p3d";
  inventorySlot[]={"<name>_Wheel_1_1",…}; }`, and per opening
  `class Proxy<name>_<role>: ProxyVehiclePart { model="\<prefix>\<name>_<role>.p3d";
  inventorySlot[]={"<slot>"}; }` (the proxy class is named from the opening's model field).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1155-1163`, `:1092`
- **Car class attachments and light materials.**
  `attachments[] = {"CarBattery","Reflector_1_1","Reflector_2_1","CarRadiator","SparkPlug", <4 wheel
  slots>, <door slots>}`; `hiddenSelections[]` with 9 lights and 9 empty textures;
  `hiddenSelectionsMaterials[] = {lamp, lamp, body×7}` where `lamp` is the light slot's rvmat (or the
  body rvmat when no light slot is known); `frontReflectorMatOn = <lamp_on>` (that same rvmat with
  `.rvmat` replaced by `_on.rvmat`), `frontReflectorMatOff = <lamp>`, and the brake/reverse/tail/
  dashboard `On`/`Off` are all the body rvmat. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1196-1209`, `:1054-1055`
- **Crew class contract.**
  `class Driver { actionSel="seat_driver"; proxyPos="crewDriver"; getInPos="pos_driver";
  getInDir="pos_driver_dir"; isDriver=1; }`; `CoDriver` uses the emitter's mixed casing literally:
  `actionSel="seat_coDriver"`, `proxyPos="crewCoDriver"`, `getInPos="pos_coDriver"`,
  `getInDir="pos_coDriver_dir"` and no `isDriver`. Per cargo role (class name capitalised from the
  role) `actionSel="seat_cargo1"`, `proxyPos="crewCargo1"`, `getInPos="pos_cargo1"`,
  `getInDir="pos_cargo1_dir"`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1210-1227`,
  `:1108-1115`
- **DamageZones: exact HP and transfers.** `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1059-1087`, `:1254-1306`

  Zone transfers (`transferToZones`) and inventory-slot coefficients are separate lists in the
  emitter; the table keeps them apart. All listed zones use `fatalInjuryCoef = -1` except Engine
  (`0.001`).

  | Zone | HP | transferToGlobal | Zone transfers | Slot coefs |
  |---|---|---|---|---|
  | Chassis | 3000 | 0 | none | none |
  | Front | 1200 | 0 | Fender_1_1, Fender_2_1, Engine: 0.1, 0.1, 0.15 | CarRadiator 0.25, front wheels 0.1 each |
  | Back | 1500 | 0 | Fender_1_2, Fender_2_2, FuelTank: 0.15, 0.15, 0.1 | rear wheels 0.1 each |
  | Fender_1_1 / 2_1 | 1200 | 0 | Front, own Reflector, Engine: 0.1, 0.05, 0.08 | own front wheel 0.1 |
  | Fender_1_2 / 2_2 | 1200 | 0 | Back, FuelTank: 0.15, 0.2 | own rear wheel 0.1 |
  | Reflector_1_1 / 2_1 | 10 | 0 | Front, own Fender: 1.0, 1.0 | own Reflector slot 1.0 |
  | Engine | 1000 | 1 | none | CarBattery 0.1, SparkPlug 0.05 |
  | FuelTank | 500 | 0 | none | none |
  | GlobalHealth | 1000 | n/a | health levels at 1.0/0.7/0.5/0.3/0.0 with empty material sets | n/a |

- **`CfgVehicles` inherits a vanilla car and patches the simulation.** `class <name>: <base>`
  (`OffroadHatchback` or `CivilianSedan`); copies `SimulationModule`, `AnimationSources`, `Cargo` from the
  template and rewrites per wheel the `inventorySlot`, `animDamper` and `wheelHub` names to the generated
  ones (e.g. `wheel_1_1_damper_land`). The rest of the driving config is inherited unchanged.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1189-1196`, `:1338-1351`
- **Stored driving config: schema only.** The template's `config` node can hold `SimulationModule`,
  `AnimationSources`, `Cargo` and `ObstacleGenerator` subtrees (nested classes with `values` and
  `classes`); `_sim_text` emits only the first three as text, after rewriting each wheel's
  `inventorySlot`, `animDamper` and `wheelHub`, and prepends the `config_values` assignments.
  `ObstacleGenerator` is stored in the JSON but is **not** emitted by that loop, so in the generated
  car it comes only from inheriting the vanilla base class. The stored values (drive, brakes,
  suspension, engine, gearbox, animation sources, cargo size, obstacle shapes) derive from Bohemia
  assets and are not reproduced here; read them in the JSON. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:161-163`,
  `dayz_model_tools/modules/vehicle_fit.py:1338-1351`
- **Fluids (`config_values`): schema only.** The stored keys are `fuelCapacity`, `fuelConsumption`,
  `brakeFluidCapacity`, `oilCapacity` and `coolantCapacity` (only those present in the vanilla class
  are kept); they are emitted as plain `key = value;` assignments. One example value only: the first
  template's `fuelCapacity` is 42. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:163`,
  `dayz_model_tools/modules/vehicle_fit.py:1350-1351`

- **`GUIInventoryAttachmentsProps`: Engine / Body / Chassis groups.**
  `Engine { name="$STR_attachment_Engine0"; icon="set:dayz_inventory image:cat_vehicle_engine";
  attachmentSlots[]={"CarBattery","CarRadiator","SparkPlug"} }`; `Body {…} {"Reflector_1_1",
  "Reflector_2_1"}`; `Chassis {…} {4 wheel slots}`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1309-1332`

## `script.c`: initialisation, 1.30 patches, doors, seats, sounds

- **Constructor: sounds, lights, horn and engine position.** It assigns every `m_*` sound field in the
  template's `sounds` dict (10 in the first template, 8 in the second), registers
  `m_LightsComponent.RegisterLight("Front", new VehicleLightData(new <LightProfileFront>()))` and
  `"Rear"`, `m_HornComponent.RegisterSound(VehicleHornMode.SHORT/LONG, "<horn>")`, and
  `SetEnginePos("<−x, y, −z>")` from the first `dmgzone_engine` Memory point (fallback
  `[0, 0.8, −1.2]` in P3D coordinates before inversion; the script has the nose at `+z`, so it
  inverts the point's x and z). The template's stored `engine_pos` string is not used here.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1456-1485`, `:780-781`
- **1.30 electricity patch.** Emits `NeedElectricitySourceDevice()→true`, `GetElectricitySourceDevice()`
  returning `GetInventory().FindAttachment(CarBattery.SLOT_ID)` (its `super` call's result is
  discarded), and `GetElectricitySourceDeviceType() →"CarBattery"`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1503-1517` (block in P08).
- **Engine heat.** In `EEInit`, only when `g_Game.IsServer() || !g_Game.IsMultiplayer()`, creates a
  `UniversalTemperatureSource` with `m_ManualUpdate=true`,
  `m_TemperatureItemCap=GameConstants.ITEM_TEMPERATURE_NEUTRAL_ZONE_MIDDLE`, `m_TemperatureCap=0`,
  `m_RangeFull=0.5`, `m_RangeMax=2`; under the same guard (and when the source exists) toggles it
  with `SetDefferedActive(true,20.0)` in `OnEngineStart` / `(false,10.0)` in `OnEngineStop`, and
  updates it in `EOnPostSimulate` only while active. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1487-1537` (block in P09).
- **Doors and get-in contract.** `CrewCanGetThrough` and `CanReachDoorsFromSeat` are always emitted:
  a seat uses its own door when present, otherwise the front door on its side when present,
  otherwise `CrewCanGetThrough` returns `true`. `GetCarDoorsState` (uses
  `FindAttachmentBySlotName` and `TranslateAnimationPhaseToCarDoorState`),
  `GetAnimSourceFromSelection`, `GetSeatIndexFromDoor`, `GetDoorSelectionNameFromSeatPos` and
  `GetDoorInvSlotNameFromSeatPos` are emitted only when at least one opening exists.
  `CanDisplayCargo` is emitted only with a trunk (requires the trunk not closed) and
  `CanDisplayAttachmentCategory` only with a hood (category containing "engine" requires the hood
  not closed). `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1354-1453` (block in P10).
- **Sound attenuation by door state.** `OnSound(CarSoundCtrl ctrl, float oldValue)` when
  `ctrl==CarSoundCtrl.DOORS`: adds, only for openings the model actually has, `0.5` per closed
  driver/codriver door, `0.25` per closed rear door and `0.3` for a closed trunk, then returns
  `Math.Clamp(value,0,1)`; for other controls it returns the `super` result. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1449-1450`, `:1586-1595`
- **`CanReleaseAttachment` and `OnDebugSpawn`.** `CanReleaseAttachment` blocks removing
  `CarRadiator`, `CarBattery` and `SparkPlug` when `EngineIsOn()` **or** (only when the model has a
  hood) the hood is closed — either condition alone blocks. `OnDebugSpawn` calls
  `SpawnUniversalParts()`, `SpawnAdditionalItems()`, `FillUpCarFluids()` and
  `inventory.CreateInInventory("<name>_Wheel")` ×4 plus one part class per opening.
  `IsVitalGlowPlug()` follows the template's `glow_plug` (false in both). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1557-1569`, `:1597-1609`
  Note the add-on uses `CreateInInventory` for wheels and doors, while the pack's rule is
  `CreateAttachment` for vital parts. This is consistent: wheels/doors are loose cargo items, not vital
  attachments. `[INFERRED]`
- **Seat indices, `CanReachSeatFromSeat` and animation selection.** `GetSeatAnimationType` returns
  `DayZPlayerConstants.<value>` from the template's `seat_anim` per role (default
  `VEHICLESEAT_PASSENGER_L` for an unmapped role, 0 for an unmapped index); `GetCrewIndex` maps
  `seat_<role>`/`seatback_<role>` to the role index (−1 otherwise); `CanReachSeatFromSeat` allows
  0↔1 and 2↔3; `GetTransportCameraDistance` and `GetAnimInstance` come from the template's
  `camera` and `anim_instance` fields. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1539-1584`, `:1465-1468`

## Opening submodels (door, hood, trunk)

- **Proxy-relative origin and doubled faces.** The submodel is written in coordinates relative to the
  opening's bounding-box centre (the point also used as the proxy triangle's middle point); because
  the panel is usually single-sided, it duplicates the vertices and appends reversed faces (with
  reversed UV loops and duplicated material indices) so the back is visible when the part opens.
  LODs 0–3 (ratios 1/0.5/0.25/0.12, every visual LOD with `lodnoshadow=1`), Geometry box with
  `autocenter=0` and mass 20.0, a ViewGeometry box, FireGeometry `metalplate.rvmat`, Memory
  `boundingbox_min/max`, `ce_center`, `ce_radius`, `invview` (centre offset `(0,−1,0)` in Blender
  coordinates before conversion); the selection group is added to every LOD and `dmgzone_doors`
  also to Fire. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:786-810` (recipe in P11).
- **Model/skeleton per door and hinge.** Each opening has its own `<name>_<role>` model class on the
  single-bone `<name>_CarDoors` skeleton, and its own hinge axis: doors on the front vertical edge,
  trunk on the upper front edge, hood on the upper rear edge with its angle negated for every hood.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:305-316`, `:992-997`
- **Minimum 0.04 m collision box.** A thin panel is thickened to `max(hi−lo, 0.04)` so it has collision
  geometry; Geometry `autocenter=0`, mass 20. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:800-804`

## Validation and import hygiene

- **`source_objects` discards unusable objects.** It ignores objects that are not MESH, have no polygons,
  whose name starts with `text` or contains `watermark`, whose material is all `wire_*` (3ds Max wire), or
  that have two dimensions below `1e-6`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:32-44`
- **`clean_mesh` removes watermarks and pop-ups.** Flat pieces (minimum thickness
  `<= 1e-4·max extent`) with a `wire_*` material and no "other" material are a 3ds Max watermark; it
  also deletes any flat piece whose base is above the 99.5th height percentile (labels sitting on
  the model). The count of dropped components is recorded as `removed_parts`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:51-70`
- **Four separate wheels is a hard requirement.** `orient` and `detect` raise a `RuntimeError` with a
  Czech message to the effect of "I did not find 4 wheels; wheels must be separate mesh pieces" —
  no silent 3- or 5-wheel path. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:435`, `:448`
- **The add-on's own vehicle check.** Wheel display names map `1_1`/`2_1`/`1_2`/`2_2` to the four
  corners (driver-side front, passenger-side front, driver-side rear, passenger-side rear in the
  P3D frame); seat roles come from the template and opening roles from its door set; when analysis
  fails it reports an error line plus a Czech message to the effect of "wheels must be separate
  mesh pieces, not fused with the body", and otherwise reports each wheel's diameter and
  `roundness_mm`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/model_check.py:89-113`
- **Roles come from the chosen template** (2 vs 4 seats); see the openings item above.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:624-630`, `:216`

## Detection thresholds and name vocabulary (tables)

**T03 — geometric detection thresholds (literal).** `[UPSTREAM-CODE]`
`dayz_model_tools/modules/vehicle_fit.py:101-196`, `:262-281`

| Element | Literal conditions |
|---|---|
| Wheel | `count>=12`; `0.3<d<1.8` with `d=(size_y+size_z)/2`; `abs(size_y−size_z)<=0.15d`; `size_x<=0.8d`; `lo_y<=ground+0.12d`; `abs(centre_x)>=0.2·width`; 4 keys required |
| Steering wheel | `count>=16`; `s[0]>=1e-6` (discarded below that, before the quotients); `s[1]/s[0]>=0.7`; `s[2]/s[0]<=0.35`; `0.13<r<0.3`; `0.6<h<1.7`; `abs(x)>=0.12`; `abs(n_x)<=0.5`; `abs(x)<=0.75·half` |
| Cushion | `count>=8`; `size_y<0.2`; `0.3<size_x<0.8`; `0.28<size_z<0.85`; `0.3<top<1.1`; `0.08<abs(x)<0.85` |
| Backrest | `count>=8`; `0.3<size_y<1.0`; `size_z<0.45`; `0.3<size_x<0.8`; `abs(Δx)<=0.15`; `lo_b_y<=hi_c_y+0.2`; `hi_b_y>=hi_c_y+0.2`; `abs(Δz)<=0.7` |
| Whole seat | `count>=30`; `0.35<size_x<0.8`; `0.55<size_y<1.25`; `0.45<size_z<1.1`; `0.15<abs(x)<0.75`; `0.7<top<1.6`; between axles ±0.3 |
| Light | `count>=6`; `size.max()<=0.35`; `min(size_x,size_y)>=0.06`; `size_z<=0.6·max(size_x,size_y)`; `max(size_x,size_y)<=2.2·min(size_x,size_y)`; `0.4<h<1.4`; `0.15<abs(x)<1.0`; `lo_z<front+0.6`; pair `abs(x_a+x_b)<0.08`, `abs(Δy)<0.05`, `abs(Δz)<0.08`, `abs(Δsize_x)<0.05` |
| Door by shape | `count>=12`; `sign·centre_x>0.7·half` for sign in (1, −1); `size_x<0.3`; `0.4<size_y<1.2`; `0.7<size_z<1.8`; `lo_y>0.08`; centre between axle Z values |
| Hood/trunk by shape | `count>=12`; `abs(x)<0.15`; `size_x>half`; `size_y<0.5`; `0.4<size_z<2.2`; `size_x<2.1·half`; `hi_y>0.45·H`; centre within 0.6 m past the relevant axle |
| "Too big" piece | `size.max()>=2.6` → dropped as body, not an opening |

**T04 — multilingual name vocabulary (literal).** `[UPSTREAM-CODE]`
`dayz_model_tools/modules/vehicle_fit.py:199-200`, `:221-224`

| Group | Words |
|---|---|
| FRONT | engine, motor, grille, grill, headlight, head_light, headlamp, radiator, hood, bonnet, front, kapota, predni, frontbumper, bumper_f, f_bumper |
| REAR | taillight, tail_light, tail, exhaust, muffler, trunk, boot, rear, back, kufr, zadni, tailgate, rearbumper, bumper_r, r_bumper |
| DOOR | door, doors, dvere, dveri, tur, tuer, porte, puerta, porta, drzwi, dver |
| HOOD | hood, bonnet, kapota, capot, motorhaube, cofano, maska_motoru |
| TRUNK | trunk, boot, tailgate, hatch, kufr, liftgate, heckklappe, coffre, bagagliaio, zavazadl |
| REAR DOOR | rear, back, rl, rr, lr, zadni, hinten, arriere |

## Templates

The add-on emits these literally. In its source the newlines/indentation are `\t` escapes and f-string
`{{`/`}}` become single braces in the emitted `.cfg`/`.cpp`; the blocks below are shown rendered.

**P01 — `model.cfg`: `CfgSkeletons` + `CfgModels`.**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1000-1043`
```
class CfgSkeletons
{
	class <name>_skeleton
	{
		IsDiscrete = 1;
		SkeletonInherit = "";
		SkeletonBones[] =
		{
			"drivewheel", "",
			"wheel_1_1_damper", "", "wheel_1_1_steering", "wheel_1_1_damper", "wheel_1_1", "wheel_1_1_steering",
			"wheel_2_1_damper", "", "wheel_2_1_steering", "wheel_2_1_damper", "wheel_2_1", "wheel_2_1_steering",
			"wheel_1_2_damper", "", "wheel_1_2", "wheel_1_2_damper",
			"wheel_2_2_damper", "", "wheel_2_2", "wheel_2_2_damper",
			"crewdriver", "", "crewcodriver", ""
		};
	};
	class <name>_CarDoors
	{
		IsDiscrete = 1;
		SkeletonInherit = "";
		SkeletonBones[] = {"doors", ""};
	};
};
class CfgModels
{
	class Default
	{
		Sections[] = {};
		SectionsInherit = "";
		SkeletonName = "";
	};
	class <name>: Default
	{
		SkeletonName = "<name>_skeleton";
		Sections[] =
		{
			"camo", "drivewheel", "light_left", "light_right", "light_brake_1_2", "light_brake_2_2", "light_reverse_1_2", "light_reverse_2_2",
			"light_1_2", "light_2_2", "light_dashboard", "reflector_1_1", "reflector_2_1", "dmgzone_chassis", "dmgzone_front", "dmgzone_back",
			"dmgzone_fender_1_1", "dmgzone_fender_1_2", "dmgzone_fender_2_1", "dmgzone_fender_2_2"
		};
		class Animations { /* see P02-P04 */ };
	};
	class <name>_wheel: Default
	{
		Sections[] = {"camo"};
	};
	class <name>_driver: Default
	{
		SkeletonName = "<name>_CarDoors";
		Sections[] = {"doors_driver", "dmgzone_doors", "camo"};
	};
}
```
The skeleton also gains a `crew<role>` bone for each further crew role and one bone per opening
selection. Model names for door/hood/trunk in `model.cfg` (and their `.p3d` files) are
`<name>_driver`, `<name>_codriver`, `<name>_cargo1`, `<name>_cargo2`, `<name>_hood`,
`<name>_trunk`, one `class …: Default` each. The distinct `config.cpp` part classes are
`<name>_Door_Driver`, `<name>_Door_CoDriver`, `<name>_Door_BackLeft`, `<name>_Door_BackRight`,
`<name>_Hood`, `<name>_Trunk`; each inherits its vanilla part class and points at the
`<name>_<role>.p3d` model. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:702-703`,
`:992-997`, `:1093-1105`.

**P02 — `model.cfg`: wheel spin, damper, steering, driving wheel.**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:926-973`
```
class wheel_1_1
{
	type = "rotation";
	source = "wheelfrontleft";
	selection = "wheel_1_1";
	axis = "wheel_1_1_axis";
	minValue = 0;
	maxValue = 6.2831855;
	angle0 = 0;
	angle1 = -6.2831855;
};
class damper_1_1
{
	type = "translation";
	source = "damper_1_1";
	selection = "wheel_1_1_damper";
	axis = "wheel_1_1_damper_axis";
	minValue = 0;
	maxValue = 1;
	offset0 = -<front down>;
	offset1 = <front up>;
};
class steering_1_1
{
	type = "rotation";
	source = "turnfrontleft";
	selection = "wheel_1_1_steering";
	axis = "wheel_1_1_steer_axis";
	minValue = -1.5707964;
	maxValue = 1.5707964;
	angle0 = 1.5707964;
	angle1 = -1.5707964;
};
class DrivingWheel
{
	type = "rotation";
	source = "steeringwheel";
	selection = "drivewheel";
	axis = "drivewheel_axis";
	minValue = -1;
	maxValue = 1;
	angle0 = 3.1415927;
	angle1 = -3.1415927;
};
```
Sources: `wheelfrontleft`, `wheelfrontright`, `wheelbackleft`, `wheelbackright`; `turnfrontleft`,
`turnfrontright`. `DrivingWheel` is emitted only if a steering wheel was detected;
`[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:950-962`.

**P03 — `model.cfg`: door/hood/trunk opening animation.**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:979-991`
```
class Doors_driver
{
	type = "rotation";
	source = "doorsdriver";
	selection = "doors_driver";
	axis = "doors_driver_axis";
	minValue = 0;
	maxValue = 1;
	angle0 = 0;
	angle1 = -1.3962635;
};
```
Per-role sources: `doorsdriver`, `doorscodriver`, `doorscargo1`, `doorscargo2`, `doorshood`, `doorstrunk`;
`[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:975`.

**P04 — `config.cpp`: wheel class and `radiusByDamage`.**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1167-1188`, `:1057-1058`
```
class <vanilla_wheel_class>;
class <name>_Wheel: <vanilla_wheel_class>
{
	scope = 2;
	displayName = "<display> - kolo";
	descriptionShort = "Kolo pro <display>, sestaveno pluginem DayZ Model Tools.";
	model = "\<prefix>\<name>_wheel.p3d";
	inventorySlot[] = {"<name>_Wheel_1_1", "<name>_Wheel_2_1", "<name>_Wheel_1_2", "<name>_Wheel_2_2"};
	radius = <computed radius>;
	width = <computed width>;
	radiusByDamage[] = {0, <r>, 0.3, <r*0.83>, 0.9998, <r*0.69>, 0.9999, <r*0.55>};
};
class <vanilla_wheel_ruined>;
class <name>_Wheel_Ruined: <vanilla_wheel_ruined>
{
	scope = 2;
	displayName = "<display> - zničené kolo";
	model = "\<prefix>\<name>_wheel.p3d";
	inventorySlot[] = {"<name>_Wheel_1_1", "<name>_Wheel_2_1", "<name>_Wheel_1_2", "<name>_Wheel_2_2"};
	radius = <computed radius*0.55>;
	width = <computed width>;
};
```
The Czech player-facing strings in this block mean, in order: "<display> - wheel",
"Wheel for <display>, assembled by the DayZ Model Tools plug-in." and "<display> - ruined wheel".
`radiusByDamage` is generated as `0, r, 0.3, r*0.83, 0.9998, r*0.69, 0.9999, r*0.55`;
`width = max(w*0.85, 0.12)`; the final radius is `r_detected * r_vanilla / r_template`;
`[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1057-1058`, `:1175-1177`.

**P05 — `config.cpp`: `CfgSlots` + `CfgNonAIVehicles`.**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1145-1163`
```
class CfgSlots
{
	class Slot_<name>_Wheel_1_1
	{
		name = "<name>_Wheel_1_1";
		displayName = "<display> - kolo 1_1";
		selection = "wheel_1_1";
		ghostIcon = "set:dayz_inventory image:wheel";
	};
	/* ... one per wheel ... */
};
class CfgNonAIVehicles
{
	class ProxyVehiclePart;
	class Proxy<name>_wheel: ProxyVehiclePart
	{
		model = "\<prefix>\<name>_wheel.p3d";
		inventorySlot[] = {"<name>_Wheel_1_1", "<name>_Wheel_2_1", "<name>_Wheel_1_2", "<name>_Wheel_2_2"};
	};
	class Proxy<name>_driver: ProxyVehiclePart
	{
		model = "\<prefix>\<name>_driver.p3d";
		inventorySlot[] = {"<door slot>"};
	};
};
```
In the slot block above, `kolo` is Czech for "wheel" (so the display name reads
"<display> - wheel 1_1").

**P06 — `config.cpp`: damage zone `Front` (pattern for the six zones).**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1069-1087`
```
class Front
{
	displayName = "$STR_CfgVehicleDmg_Bumper0";
	fatalInjuryCoef = -1;
	memoryPoints[] = {"dmgZone_front"};
	componentNames[] = {"dmgZone_front"};
	class Health
	{
		hitpoints = 1200;
		transferToGlobalCoef = 0;
		RefTexsMats[] = {"<body rvmat>", ...};
		healthLevels[] = {{1.0, {<mats>}}, {0.7, {<mats>}}, {0.5, {<dam>}}, {0.3, {<dam>}}, {0.0, {<dest>}}};
	};
	transferToZonesNames[] = {"Fender_1_1", "Fender_2_1", "Engine"};
	transferToZonesCoefs[] = {0.1, 0.1, 0.15};
	inventorySlots[] = {"CarRadiator", "<wheel slot 1_1>", "<wheel slot 2_1>"};
	inventorySlotsCoefs[] = {0.25, 0.1, 0.1};
};
```
`Front`/`Back` use `$STR_CfgVehicleDmg_Bumper0`; fenders use `$STR_CfgVehicleDmg_Fender0`. Exact values:
Front 1200, Back 1500, Fender 1200, Chassis 3000, Engine 1000, FuelTank 500, Reflector 10;
`[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1059-1087`, `:1278-1306`.

**P07 — `config.cpp`: hidden light materials.**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1197-1209`
```
hiddenSelections[] = {"light_left", "light_right", "light_brake_1_2", "light_brake_2_2", "light_reverse_1_2", "light_reverse_2_2", "light_1_2", "light_2_2", "light_dashboard"};
hiddenSelectionsTextures[] = {"", "", "", "", "", "", "", "", ""};
hiddenSelectionsMaterials[] = {"<lamp>", "<lamp>", "<body>", "<body>", "<body>", "<body>", "<body>", "<body>", "<body>"};
frontReflectorMatOn = "<lamp_on>";
frontReflectorMatOff = "<lamp>";
brakeReflectorMatOn = "<body>";
brakeReflectorMatOff = "<body>";
ReverseReflectorMatOn = "<body>";
ReverseReflectorMatOff = "<body>";
TailReflectorMatOn = "<body>";
TailReflectorMatOff = "<body>";
dashboardMatOn = "<body>";
dashboardMatOff = "<body>";
```
`lamp` is the light slot's rvmat (body rvmat as fallback); `lamp_on` is that path with `.rvmat`
replaced by `_on.rvmat`, used only for `frontReflectorMatOn`. `[UPSTREAM-CODE]`
`dayz_model_tools/modules/vehicle_fit.py:1054-1055`.

**P08 — `script.c`: 1.30 electricity-source patch.**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1503-1517`
```
override bool NeedElectricitySourceDevice()
{
	return true;
}

override EntityAI GetElectricitySourceDevice()
{
	super.GetElectricitySourceDevice();
	return GetInventory().FindAttachment(CarBattery.SLOT_ID);
}

override string GetElectricitySourceDeviceType()
{
	return "CarBattery";
}
```

**P09 — `script.c`: engine heat (`UniversalTemperatureSource`).**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1487-1537`
```
override void EEInit()
{
	super.EEInit();
	if (g_Game.IsServer() || !g_Game.IsMultiplayer())
	{
		m_UTSSettings = new UniversalTemperatureSourceSettings();
		m_UTSSettings.m_ManualUpdate = true;
		m_UTSSettings.m_TemperatureItemCap = GameConstants.ITEM_TEMPERATURE_NEUTRAL_ZONE_MIDDLE;
		m_UTSSettings.m_TemperatureCap = 0;
		m_UTSSettings.m_RangeFull = 0.5;
		m_UTSSettings.m_RangeMax = 2;
		m_UTSLEngine = new UniversalTemperatureSourceLambdaEngine();
		m_UTSource = new UniversalTemperatureSource(this, m_UTSSettings, m_UTSLEngine);
	}
}
override void OnEngineStart() { super.OnEngineStart(); if ((g_Game.IsServer() || !g_Game.IsMultiplayer()) && m_UTSource) m_UTSource.SetDefferedActive(true, 20.0); }
override void OnEngineStop()  { super.OnEngineStop();  if ((g_Game.IsServer() || !g_Game.IsMultiplayer()) && m_UTSource) m_UTSource.SetDefferedActive(false, 10.0); }
override void EOnPostSimulate(IEntity other, float timeSlice)
{
	if ((g_Game.IsServer() || !g_Game.IsMultiplayer()) && m_UTSource && m_UTSource.IsActive())
		m_UTSource.Update(m_UTSSettings, m_UTSLEngine);
}
```

**P10 — `script.c`: door/get-in overrides (skeleton).**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1371-1426`
```
override bool CrewCanGetThrough(int posIdx)
{
	switch (posIdx)
	{
	case 0:
		return GetCarDoorsState("<slot driver>") != CarDoorState.DOORS_CLOSED;
	/* ... one case per seat; true if it has no door ... */
	}
	return false;
}

override bool CanReachDoorsFromSeat(string pDoorsSelection, int pCurrentSeat)
{
	if (pCurrentSeat == 0)
		return pDoorsSelection == "DoorsDriver";
	/* ... */
	return false;
}

override int GetCarDoorsState(string slotType)
{
	CarDoor carDoor;
	Class.CastTo(carDoor, FindAttachmentBySlotName(slotType));
	if (!carDoor)
		return CarDoorState.DOORS_MISSING;
	switch (slotType)
	{
	case "<slot>":
		return TranslateAnimationPhaseToCarDoorState("DoorsDriver");
	}
	return CarDoorState.DOORS_MISSING;
}

override string GetAnimSourceFromSelection(string selection)
{
	switch (selection)
	{
	case "doors_driver":
		return "DoorsDriver";
	}
	return "";
}

override int GetSeatIndexFromDoor(string pDoorSelection)
{
	if (pDoorSelection == "DoorsDriver")
		return 0;
	return -1;
}

override string GetDoorSelectionNameFromSeatPos(int posIdx)
{
	switch (posIdx)
	{
	case 0:
		return "doors_driver";
	}
	return super.GetDoorSelectionNameFromSeatPos(posIdx);
}

override string GetDoorInvSlotNameFromSeatPos(int posIdx)
{
	switch (posIdx)
	{
	case 0:
		return "<door slot>";
	}
	return super.GetDoorInvSlotNameFromSeatPos(posIdx);
}
```

**P11 — door P3D: two-sided faces and LOD loop (algorithm in prose).**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:790-801`

[DESIGN] The panel sheet is usually single-sided, so the algorithm duplicates the vertex list,
appends a copy of every face with reversed vertex order (and reversed UV loops plus duplicated
material indices) so the back is visible from inside when the part opens, then for each
resolution/ratio pair `(0.0, 1.0), (1.0, 0.5), (2.0, 0.25), (3.0, 0.12)` builds the mesh object,
decimates it by that ratio, adds the selection, `dmgzone_doors` and `camo` groups over all
vertices, and marks the LOD with `lodnoshadow=1`. The Geometry box that follows uses
`autocenter=0` and mass 20.

## Porting candidates

Algorithms worth reimplementing headless. "Input" is what the routine consumes; "output" what it returns.

| Candidate | What it solves | Input | Output | Dependencies |
|---|---|---|---|---|
| Unit auto-scale (`vehicle_fit.py:388-395`) | Models authored in mm/cm/m/inches | Point cloud extent | Scale factor + label | none (pure Python) |
| Axis rotation + nose vote (`:397-428`) | Wrong longitudinal axis, nose at wrong end | Vertices, seat/steering/face-name evidence | Rotation transform | none |
| Ground/centre placement (`:436-441`) | Tyres floating, axles off-centre | Wheel centres/radii, bbox | Translation vector | none |
| `wheel_fit` (`:80-98`) | Exact wheel centre/axis; wobble | Wheel vertices | Centre, axis, radius, contour deviation | numpy (SVD + least squares) |
| `find_wheels` (`:101-131`) | Locate the four wheels; enforce 4 | Mesh components, ground | 4 keys + centres | numpy |
| `find_steering` (`:138-152`) | Tell the wheel from side round parts | Components | Wheel centre/normal | numpy (PCA) |
| `find_seats` (`:155-176`) | Cushion/backrest pairs | Components | Seat boxes per role | numpy |
| One-piece seat split (`:344-382`) | Split whole seats by shape | Seat component, nose direction | `cushion_box`/`back_box` | numpy |
| `find_lights` (`:179-196`) | Headlight mirror pair | Components, front position | Light centres | numpy |
| `find_openings` (`:215-302`) | Doors/hood/trunk by name or shape | Components + name vocabulary | Opening pieces + roles | numpy |
| `opening_hinge` (`:305-316`) | Hinge axis per role | Opening boxes, side | Axis point/direction | none |
| `Mapper` (`:463-488`) | Move a vanilla template onto another-scale car | Point + template knots | Re-anchored point | numpy (or stdlib) |
| Config inheritance (`vehicle_templates.py:76-95`) | Flatten `config.cpp` class hierarchy | Parsed class tree | Resolved values/classes | none |
| Watermark/clean mesh (`vehicle_fit.py:32-70`) | Remove 3ds Max wire and watermark pops | Mesh objects | Clean mesh + removed list | mesh API only |
| Body hull split (`:556-599`) | Collision hulls without swallowing wheels | Body mesh, seat boxes | Convex hulls per zone | numpy + hull library |
| `_pieces_lod` (`:530-553`) | `componentNN` + selections per piece | Convex pieces | LOD objects with groups | writer (`py3d`-like) |
| Door submodel (`:786-810`) | Openable part with visible inside | Panel mesh, proxy origin | Submodel P3D | numpy + writer |
| Mass spread (`:546-549`) | Low centre of gravity | Geometry points | Per-point `p3d_mass` | none |
| `Vehicle` check (`model_check.py:89-105`) | Verify 4 named wheels, report roundness | Mesh + names | Report / errors | none |

`bpy` is needed only for the mesh-object plumbing the add-on uses; the numeric core is plain Python plus
numpy. The template builder also depends on `weapon_templates.parse_config`, which was not inspected
for this reference.

## Conflicts with this skill

- **Vertex budget: the add-on hardcodes what this pack measured as lower and non-portable.**
  The add-on's comments say "binarize: max 65535 vertices per LOD"; its estimate budget is 45000
  and the per-LOD rebuild target is 60000 (`ratio *= 60000/count*0.92`, at most 6 measurements),
  counting unique vertex×normal (×UV when present) combinations.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:712-721`;
  `dayz_model_tools/modules/weapon_fit.py:475-510`
  This pack measures the resolved-vertex ceiling at **46.133** on the HH-60G (×1.4205) and ×1.46 on the
  OH-1; the 65535 figure is a false friend and the cap is model-dependent
  (see `SKILL.md:1124`, `SKILL.md:1135` invariants 24/27, and
  `references/binarize-vertex-budget.md:68`). `[INFERRED]`
  A model that passes the add-on's gate can still be refused by `binarize` with `Too many vertices`.
  **This pack's measurement wins**: re-measure per model and let the three-state `binarize` verdict be the
  gate, not the add-on's constant.
- Nothing else in this harvest contradicts this skill. The `CreateInInventory` vs `CreateAttachment` point
  is a difference of purpose, not a conflict: the add-on uses `CreateInInventory` for loose wheels/doors and
  still treats `CarRadiator`/`CarBattery`/`SparkPlug` as attachments (`[INFERRED]`).

## Not verified

- Nothing here was checked against vanilla data or in game. In particular, **the whole import heuristic
  chain** (unit thresholds, 1:100 fallback, nose vote, wheel/seat/light/opening acceptance criteria) is
  untested on this pack's models; each threshold is a lead, not a contract.
- The wheel-fit claims — 0.2 mm / 0.5 mm residual and "no wobble/bounce" — are upstream measurements only.
  Reproduce them on a known wheel before adopting the recipe.
- The 1.30 script blocks (electricity source, `UniversalTemperatureSource` engine heat, `OnSound`
  attenuation) have not been compiled or run here; the `g_Game.IsServer() || !g_Game.IsMultiplayer()`
  guards and `SetDefferedActive` semantics need a compile/in-game check on 1.30.
- Door and hood ViewGeometry exclusion, the 0.04 m door collision box, and the duplicated-face interior
  need an in-game action/raycast check; the pack's existing rule already says the door action is a VG
  raycast, so this is a concrete implementation to test, not verified behaviour.
- The DamageZones HP/transfer numbers (3000/1500/1200/1000/500/10 and their coefficients) are upstream
  choices, not balance-tested.
- Template JSON values are derived from Bohemia assets and are described here by schema with at
  most a few single example values. Their licence and accuracy for redistribution were not
  audited; read them from the JSON, do not copy the catalog.
- `weapon_templates.parse_config` was not inspected; the library-building path is unverified.
- The generated part-class names `<name>_Door_BackLeft` / `<name>_Door_BackRight` are the emitter's
  mapping for cargo1/cargo2; confirm them against the target vanilla part before relying on them.
- The add-on's JSON and P3D catalogs derive from Bohemia assets: they are described here by schema
  plus at most five example values in total in the memory-point sample, not dumped.

