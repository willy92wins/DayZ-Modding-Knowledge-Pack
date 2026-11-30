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
- **Unit auto-detection from the model's extent.** If `max > 1500` assume millimetres (×0.001); if `> 25`
  assume centimetres (×0.01); if `< 1.5` try factors `(10, 100, 1000, 39.37)` until a part measures
  2.5–15 m, and if none fits use **×100**. It annotates `"jednotky zdroje x{factor}"` (source units).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:388-395`
  The 39.37 (inches) and the ×100 fallback are heuristics, not an engine limit.
- **Longitudinal-axis auto-rotation.** If the X extent exceeds the Z extent ×1.05, rotate 90° with
  `(x,y,z) → (−z, y, x)`, leaving the length along Z. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:397-398`
- **Nose detection by weighted votes.** It decides "nose at −z" by scoring:
  a seat (weight 2.0, sign from cushion-vs-backrest), a one-piece seat (2.0), the steering wheel (1.0,
  compared with the mean Z of the backrests), and `front`/`rear` face names (3.0 if both vocabularies hit,
  1.5 if only one). If `score > 0` it rotates 180° with `(−x, y, −z)`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:409-428`
- **Front/rear word lists** (`FRONT_WORDS` / `REAR_WORDS`), matched by word prefix against each face's
  object and material name. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:199-212`
  - FRONT: `engine, motor, grille, grill, headlight, head_light, headlamp, radiator, hood, bonnet, front,
    kapota, predni, frontbumper, bumper_f, f_bumper`
  - REAR: `taillight, tail_light, tail, exhaust, muffler, trunk, boot, rear, back, kufr, zadni, tailgate,
    rearbumper, bumper_r, r_bumper`
- **Final placement: axles centred and tyres on the ground.** After orienting, it centres the axles (mean of
  X and Z centres) and lowers the car until the lowest tyre point (`centre_y − radius`) is at `y=0`:
  `move = (−(maxx+minx)/2, −bottom, −(maxz+minz)/2)`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:436-441`
- **The changelog's own account of the same heuristics** (a second, human-readable statement with the
  failure it fixed): front/rear by votes, seats only between the axles, steering wheel and
  `engine`/`grille`/`headlight` vs `tail`/`exhaust`/`trunk`; the Dodge came out reversed and mirrored before
  because bumper pieces looked like seats. A round piece on the car's side or turned sideways is not a
  steering wheel — that made the Olga look mirrored. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:140`,
  `dayz_model_tools/CHANGELOG.md:130`

## Wheel detection and wheel geometry

- **`wheel_fit`: exact wheel axis and centre.** Fits a plane by SVD (least-variance direction is the axis),
  forces the axis toward `+x`, and if `|axis_x| < 0.9` (not a cylinder) falls back to the car axis `(1,0,0)`.
  It projects to the plane and **least-squares fits a circle** on the outer ring (`r >= 70th percentile`) by
  solving `[2X 2Y 1]·[cx,cy,k] = X²+Y²`; returns centre, axis, radius and contour deviation.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:80-98`
- **Why this matters (upstream):** the centre and axis must come from the tyre itself — *without this the
  wheel wobbles and bounces when it spins*; and **only parts inside the tyre outline belong to the wheel** — a
  wheel-arch plate at the box corner rotated with the wheel and looked off-centre. If the circle fit departs
  more than `0.25·R` from the box centre, it uses the box centre. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/modules/vehicle_fit.py:122-130`, `dayz_model_tools/CHANGELOG.md:133`
  Measured residual of the fitted centre: Dodge 0.2 mm, Olga 0.5 mm. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:129`
- **`find_wheels`: acceptance criteria and the `1_1/2_1/1_2/2_2` key.** A component is a wheel when
  `count >= 12`, mean diameter `0.3 < d < 1.8`, near-cylindrical (`|size_y − size_z| <= 0.15d`, `size_x <=
  0.8d`), low (`lo_y <= ground + 0.12d`) and off-centre (`|centre_x| >= 0.2·width`). Key =
  `('1' if x>0 else '2') + '_' + ('1' if z < median_z else '2')`; all four keys are required (no 3-wheel
  path). `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:101-131`, `:22`
- **Wheel submodel P3D: origin at the centre, axis exactly `+x`, outside face at `−x`.** It rebuilds the
  wheel relative to the detected centre and rotates the measured axis onto exact `+x` ("a slightly tilted
  tyre — camber, toe — would oscillate when it spins"); the outer side is left at `−x` "like the vanilla
  `nivaWheel`". LODs at ratio/2.5; Geometry cylinder with `autocenter=0`, mass 15.0; Fire
  `rubberplate.rvmat`; Memory `invview=[-1.05,0,0]`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:886-910`
- **`wheel_*_damper_land` as a cylinder in Geometry.** Per wheel it adds a Geometry cylinder of radius
  `min(0.18, r*0.5)` and width `max(width, 0.15)`, selection `wheel_X_Y_damper_land`, 12 sides in the
  wheel-submodel version and 8 in the generic one. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:739-740`, `:522-527`
- **Wheel proxy arms are built per side.** From centre `c`, one long arm points up (`+r` in y) and one short
  arm points back on left wheels (`z − s`) or forward on right wheels (`z + s`), because "the left wheels are
  turned 180°". `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:673-678`
- **Wheel class numbers** (config): `radius`, `width = max(w*0.85, 0.12)`, and
  `radiusByDamage[] = {0, r, 0.3, r*0.83, 0.9998, r*0.69, 0.9999, r*0.55}`; the ruined twin gets
  `radius = r*0.55`. The final radius is rescaled by `r_detected * r_vanilla / r_template`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1057-1058`, `:1164-1188`

## Steering wheel, seats, lights and openings

- **`find_steering`: tell the wheel from a round side part.** Requires a flat PCA
  (`s1/s0 >= 0.7`, `s2/s0 <= 0.35`), radius 0.13–0.3 m, centre height 0.6–1.7 m, off-centre `|x|>0.12`,
  normal `|n_x| <= 0.5` and `|centre_x| <= 0.75·half-width`; score is `s1/s0 − s2/s0`. The normal points
  back/up, then is inverted if `n_z>0`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:138-152`, `:866-870`
- **`find_seats`: horizontal cushion + vertical backrest behind it.** Cushion when `size_y<0.2`,
  `0.3<size_x<0.8`, `0.28<size_z<0.85`, top height 0.3–1.1, `0.08<|x|<0.85`. Backrest when
  `0.3<size_y<1.0`, `size_z<0.45`, `0.3<size_x<0.8`, `|Δx|<0.15`, and its base/roof bracket the cushion
  height (`lo_b_y <= hi_c_y+0.2` and `hi_b_y >= hi_c_y+0.2`); gap `|Δz| <= 0.7`. The pair with the smallest
  gap per side wins (driver if `x>0`). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:155-176`
- **One-piece seats split by shape.** With the nose already at `−z`, the cushion is the 85th percentile height
  of the front part; the backrest is everything well above `cushion + 0.12`; if the backrest lands in the
  front (`bz <= z0+0.1`) it is discarded (not a seat). Emits `cushion_box` / `back_box`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:344-382`
  Upstream's changelog: a one-piece seat is split into seat and backrest by shape, and the figure sits 24 cm
  lower and 17 cm behind (Dodge), hands on the wheel. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:134`
- **Orientation from a whole-seat pair, and a split rear bench.** With one-piece seats, a mirror pair in the
  cabin (opposite x, nearly equal z) gives the nose direction: if the "backrest" (upper part) is at `−z`, the
  nose is `+z`. In the final allocation a full-width bench (`0.9 < size_x < 1.8`, centred in x) is split in
  half: driver side = `cargo1`, passenger side = `cargo2`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:325-341`, `:373-381`
- **`find_lights`: front mirror pair, then pick the headlight.** Valid when
  `min(size_x,size_y) >= 0.06`, `size_z <= 0.6·max`, `max <= 2.2·min`, height 0.4–1.4, `0.15<|x|<1.0`,
  `lo_z < front+0.6`. Mirror pair when `|x_a+x_b|<0.08`, `|Δy|<0.05`, `|Δz|<0.08`, `|Δsize_x|<0.05`. Among
  pairs it picks the **largest area** (headlights, not indicators or bumper bolts). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:179-196`
- **`find_openings`: doors/hood/trunk by name (multilingual) or by shape.** First by object/material name
  using `DOOR_WORDS`, `HOOD_WORDS`, `TRUNK_WORDS`, `REAR_DOOR_WORDS` (full lists under T04 below).
  Rear doors are only split if the template has them (`cargo1/2`); otherwise they stay in the body. If the
  name does not help: a door is a vertical lateral plate between the axles (`x>0.7·half`, `size_x<0.3`,
  `0.4<size_y<1.2`, `0.7<size_z<1.8`, within the wheelbase); hood/trunk is a flat top plate (`|x|<0.15`,
  `size_x>half`, `size_y<0.5`, `hi_y>0.45·H`). Each door also takes the same-side glass; one part cannot be
  two roles, and `size.max()>=2.6` means body, not opening. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:215-302`
- **`opening_hinge`: hinge axis per role.** Doors = front vertical edge (`x = hi_x` on the driver side,
  `lo_x` on the passenger side; `z = lo_z+0.03`); trunk = upper front edge (`y=hi_y−0.02`, `z=lo_z+0.03`);
  hood = hinge at the windscreen, and on the Niva it is in front, so it **inverts the angle sign**.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:305-316`
- **Roles follow the chosen template, not a fixed list.** `roles = [r for r in CREW_ORDER if r in
  template['crew']]`, so a 4-door model only opens as 4 seats if the template (Olga) declares them; with the
  Niva it stays at driver+codriver. `find_openings` receives `tuple(doors)` from the template, not a fixed
  list. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:624-630`, `:216`
  Upstream: the Olga 24 (`CivilianSedan`) is the 4-seat, 4-door template; rear doors (`cargo1`/`cargo2`) are
  found by name **or as the second panel behind the fronts**; rear seats or a full-width bench; script and
  `Crew` cover every seat; a seat with no door of its own (coupé) uses the front doors. **"Validated in
  game"**: 4 seats, 4 doors + trunk in slots, opening and entry follow door state. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:128`

## Template library and memory-point transfer

The add-on ships a JSON distilled from two vanilla cars and re-anchors it onto the imported model.

- **Origin of `resources/vehicle_templates.json`.** It is generated **only on the development machine**
  from MLOD conversions of vanilla cars (`P:\DMT_Ref\vehicles_wheeled`, "Renegade Tools `odol_reader`" +
  `p3d.write_p3d`). Coordinates are as the plugin writes them (`x` driver side `+`, `y` up, `z` nose `−`).
  Driving (engine, gearbox, sounds) is inherited in `config.cpp`; this file only holds data to seat the
  model. `[UPSTREAM-CLAIM]` `dayz_model_tools/modules/vehicle_templates.py:1-5`; generation
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_templates.py:112-165`
- **`Mapper`: transfer memory points in pieces.** It re-assigns a vanilla-template point to the new car by
  piecewise linear interpolation with three knots per axis: **width** `[0, track, half]`, **height**
  `[ground, wheel axle, roof]`, **length** `[nose, front axle, rear axle, tail]`. On X it keeps the sign
  (`copysign`). This is what lets a Niva template fit a car of another scale. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:463-488`
  It is exactly the "procedural anchor" that can drift out of line; each proxy should still be gated
  against its real memory point. `[INFERRED]`
- **Engine-part and headlight proxies from `template['parts']`.** For each route in `template['parts']`
  (`battery_car`, `radiator_car`, `sparkplug`, `replacement_headlight.001/.002`) it places a triangle at the
  mapped point; the spare headlight anchors to the detected light centre `+0.08` in y; and it adds the names
  `battery` or `radiator` according to the route. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:704-709`
- **`VANILLA` per-class data.** Per class (`OffroadHatchback`, `CivilianSedan`) the template fixes:
  `p3d`, `wheel_p3d`, `wheel_class`, `wheel_ruined`, `anim_instance` (`HATCHBACK`/`SEDAN`), `camera`
  (3.5/4.5), `engine_pos` (`0 0.7 1.2` / `0 0.7 1.6`), `label`, ten `M_*` sound sets, horn, front/rear
  light profiles, `glow_plug=False`, `suspension` up/down, `wheel_cfg` radius/width/weight, `crew_proxy`,
  `parts`, `required` addons, `doors` (selection, slot, vanilla class, angle), `seat_anim`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_templates.py:13-58`
  The literal sound-set / light-profile lists come from the packaged JSON, which derives from Bohemia
  assets: treat them as data to be read there, not copied here.
- **Config-inheritance resolver (`_merge` / `resolve`).** It flattens the vanilla `config.cpp` class
  hierarchy: inherit `values` and `classes`; `parent==name` inherits from the parent; if `parent` is another
  class, inherit from its resolved form; skip `external`. `resolve()` is recursive. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:76-95`
- **Mass and wheel are measured, not invented.** Mass = sum of the vanilla Geometry-LOD point masses
  (fallback 1300 kg); wheel radius = `max sqrt(y²+z²)` over the wheel MLOD's points; width = `ptp(x)`.
  Example rows (from the JSON, sample only): `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:154-158`; values `[UPSTREAM-CODE]`
  `dayz_model_tools/resources/vehicle_templates.json:5`, `:1453-1455`, `:3802-3804`

  | Template | Mass | Wheel visual r / w |
  |---|---|---|
  | Niva (`OffroadHatchback`) | 1306.34 kg | 0.37721 / 0.20701 m |
  | Olga (`CivilianSedan`) | 1500.00 kg | 0.35971 / 0.17599 m |

- **Seat-box fallback when the template does not split them.** If the vanilla Geometry has no
  `seat_<role>` + `seatback_<role>` (the Olga ships one box), it derives boxes from the crew-proxy origin
  (which sits at cushion height, 7 cm in front of the backrest): cushion
  `[x−0.26, y−0.38, z−0.45] .. [x+0.26, y, z+0.07]`, backrest
  `[x−0.26, y, z+0.07] .. [x+0.26, y+0.6, z+0.22]`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:143-147`
- **`damper_land` index.** Per wheel the template stores the centre in `wheels` and a cloud of 16 points in
  `damper_land` (two rings of 8, `x = centre ± ~0.1`), used to locate the wheel's damping zone.
  `[UPSTREAM-CODE]` `dayz_model_tools/resources/vehicle_templates.json:1101-1122`, `:1123-1205`;
  `dayz_model_tools/modules/vehicle_templates.py:148-153`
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
  | `config` | SimulationModule/AnimationSources/Cargo/ObstacleGenerator | copied into `config.cpp` |
  | `config_values` | fluids | copied into `config.cpp` |

- **Memory-point catalog: schema, with a 5-row sample.** The catalog is JSON content derived from
  Bohemia's assets, so only the shape is reproduced here. `[UPSTREAM-CODE]`
  `dayz_model_tools/resources/vehicle_templates.json:6-919`

  | Group | Example keys (JSON line) |
  |---|---|
  | Suspension/wheel | `wheel_1_1_axis` :31, `susp_damper_1_1_axis` :451, `susp_hub_1_1_axis` :427 |
  | Door hinges | `axis_doors_driver` :79, `axis_doors_hood` :103, `axis_doors_trunk` :143 |
  | Crew/entry | `pos_driver` :129, `pos_codriver` :115, `pos_cargo1` :316 |
  | Seats | `seat_driver` :730, `seatback_driver` :744, `seat_cargo1` :758 |
  | Lights/damage | `light_left` :203, `dmgzone_front` :558, `dmgzone_engine` :616 |

  Other groups in the full catalog: engine/accessories (`axis_drivewheel`, `axis_speed`, `axis_rpm`,
  `axis_fuel`, `axis_temp`, `refill`, `drown_engine`, `carradiator`, `carbattery`, `sparkplug`,
  `carcargoaccess`, the `ptc*` exhaust/coolant/engine points, `pos_carhorn`, `ptcdustpos`), vanilla part
  slots (`nivawheel_*`, `nivadriverdoors`, `nivahood`, `nivatrunk`) and vanilla proxies (`nivaengine.002`,
  window proxies). **Caveat from the code:** `build_vehicle` does **not** copy `susp_*`, `steer_hub*`,
  `axis_doors*`, `axis_seats*`, `axis_speed/rpm/fuel/temp`, `axis_drivewheel`, `proxy:*` or `wheel_*`; the
  `niva*` keys survive only if they contain `wheel` and not `spare`. Chassis/engine/damage keys are
  transferred, mapped. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:846-856`
- **Two-template numbers (sample; the full set is JSON content).** `[UPSTREAM-CODE]`
  `dayz_model_tools/resources/vehicle_templates.json:5`, `:1453-1455`, `:1483-1572`, `:3802-3804`,
  `:3832-3928`

  | Field | Niva (`OffroadHatchback`) | Olga (`CivilianSedan`) |
  |---|---|---|
  | Wheel class / ruined | `HatchbackWheel` / `_Ruined` | `CivSedanWheel` / `_Ruined` |
  | Anim instance | `HATCHBACK` | `SEDAN` |
  | 3rd-person camera | 3.5 | 4.5 |
  | `engine_pos` | `0 0.7 1.2` | `0 0.7 1.6` |
  | Seats / doors | 2 / driver, codriver, hood, trunk | 4 / driver, codriver, cargo1, cargo2, hood, trunk |

  Also in the JSON: `wheel_cfg` r/w/weight `0.362/0.17/15000` (Niva) and `0.34/0.17/15000` (Olga);
  suspension travel front up/down 0.0882/0.0833 (Niva) and 0.079/0.06 (Olga), rear 0.1587/0.1059 and
  0.086/0.133; crew paths `crew_driver.001`/`crew_cargo.001` (Niva) and `…/002/003` (Olga); required
  addons `DZ_Data, DZ_Vehicles_Wheeled, DZ_Vehicles_Parts, DZ_Sounds_Effects` for both.
- **`parse_config` dependency.** The library is built by parsing the vanilla `config.cpp` with
  `weapon_templates.parse_config` and lifting `CfgVehicles/classes`, which yields `config` and
  `config_values`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_templates.py:112-116`, `:161-163`
  The parser lives in `weapon_templates`, outside this lane and **not verified** here.

## LODs, collision geometry and mass

- **LOD ratios.** Car `LOD_RATIOS = ((1.0,1.0),(2.0,0.5),(3.0,0.25),(4.0,0.12))`; wheel
  `WHEEL_LODS = ((1.0,1.0),(2.0,0.5),(3.0,0.25))`. The second value is the decimation ratio.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:20-21`
- **Vertex budget: 65535 hardcoded, 60000 target** (conflict with this pack — see `## Conflicts with this
  skill`). It measures `odol_vertices(obj)`, and if `count > 60000` rescales the ratio
  `ratio *= 60000/count*0.92` and rebuilds, up to 6 attempts; the initial global scale comes from
  `budget_scale`. `[UPSTREAM-CLAIM]` (code comment "binarize: max 65535 vertices per LOD")
  `dayz_model_tools/modules/vehicle_fit.py:712-721`
  The add-on counts vertex×UV×normal triplets; this pack's measured ceiling is lower and not portable
  (46.133 on the HH-60G, ×1.4205; ×1.46 on the OH-1). A dense mesh can pass the add-on's gate and still be
  refused by `binarize` with `Too many vertices`. `[INFERRED]`
- **Special LOD resolutions.** Geometry `1.0e13`, ViewGeometry `6.0e15`, FireGeometry `7.0e15`; Memory via
  `WF._memory_lod`. FireGeometry carries `rvmat='dz\\data\\data\\penetration\\metalplate.rvmat'` (body,
  doors) and `rubberplate.rvmat` (wheel). `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:742`,
  `:753`, `:763`, `:801-804`, `:904-906`
- **`geometry_props` of the template.** The Geometry LOD is created with `autocenter=0`, `class=vehicle`,
  `lodnoshadow=1` (both templates). Visual LOD 0 also gets `lodnoshadow=1`; the others get none.
  `[UPSTREAM-CODE]` `dayz_model_tools/resources/vehicle_templates.json:1469-1482`, `:3818-3831`;
  `dayz_model_tools/modules/vehicle_fit.py:722`, `:741-742`
- **Mass per point, weighted low (`1/(0.35+h)`).** Total mass is spread over the Geometry vertices with
  weight `w = 1/(0.35 + max(h,0))`, normalised, stored as the point attribute `p3d_mass` (FLOAT), so the
  centre of gravity sits low "like vanilla". `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:546-549`
- **Body split into convex hulls by zone.** It divides the body into three segments (front / cabin / rear)
  by seat positions (cabin `[min cushion −0.35, max backrest +0.1]`), trims height (cabin to the `sill`
  threshold, the rest to the 92nd percentile) and generates convex hulls. So wheels do not end up inside the
  body, front/rear are further split at: the midpoint between wheels, the upper part over the axle, and the
  bumper ahead/behind the tyre. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:556-599`
- **`face_zones`: damage zones by centroid.** Each visual polygon is labelled `dmgzone_front` if
  `z < front+0.3`, `dmgzone_back` if `z > rear−0.3`, `dmgzone_fender_{1|2}_{1|2}` between cabin and axles by
  the sign of x, and `dmgzone_chassis` in the cabin. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:602-612`
- **Seat action boxes in Geometry and ViewGeometry.** Per role it adds `seat_<rol>` and `seatback_<rol>` to
  both; the cabin floor height is `min(seat bottom) − 0.02`, so the "sit" action points at the seat. The
  ViewGeometry backrest is raised `+0.03`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:727-753`
- **FireGeometry: engine, fuel tank and lights.** Besides the body zones it adds `dmgZone_engine` (from
  `front+0.35` to `cab0−0.05`, height up to the 90th percentile of the hood), `dmgZone_fuelTank`
  (`rear−0.9 .. rear−0.35`, between `wy−0.15` and `wy+0.05`) and a ±0.09 m box per light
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
  | Wheel LOD ratios | `1.0, 0.5, 0.25` (divided by 2.5 when decimating) |
  | Vertex cap | `65535`, target `60000`, ×0.92, 6 attempts (conflict) |
  | Geometry / View / Fire | `1.0e13` / `6.0e15` / `7.0e15` |
  | Mass per point | `w = 1/(0.35+max(h,0))`, normalised |
  | Wheel Geometry cylinder | `r=min(0.18, r*0.5)`, `width=max(w,0.15)` |
  | Wheel submodel | mass 15.0; `invview=[-1.05,0,0]` |
  | Door Geometry | min box 0.04 m; mass 20.0; `autocenter=0` |

## `model.cfg`: skeleton, sections and animations

- **One model class per opening.** Each opening emits
  `class <name>_<role>: Default { SkeletonName = "<name>_CarDoors"; Sections[] = {"<sel>", "dmgzone_doors",
  "camo"}; }`, using its own skeleton `<name>_CarDoors` with a single bone `doors`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:992-997`, `:1011-1016`
- **Bone list and `Sections[]` (literal).**
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:915-923`, `:976-977`
  - Bones (name/parent pairs): `drivewheel`, `wheel_1_1_damper`, `wheel_1_1_steering`, `wheel_1_1`,
    `wheel_2_1_damper`, `wheel_2_1_steering`, `wheel_2_1`, `wheel_1_2_damper`, `wheel_1_2`,
    `wheel_2_2_damper`, `wheel_2_2`, `crewdriver`, `crewcodriver` (+ `crew<role>` per role).
  - Sections: `camo, drivewheel, light_left/right, light_brake_1_2/2_2, light_reverse_1_2/2_2,
    light_1_2/2_2, light_dashboard, reflector_1_1/2_1, dmgzone_chassis, dmgzone_front/back,
    dmgzone_fender_1_1/1_2/2_1/2_2`.
- **Wheel spin animation.** `type="rotation"`,
  `source="wheelfrontleft|wheelfrontright|wheelbackleft|wheelbackright"`, `selection="wheel_X_Y"`,
  `axis="wheel_X_Y_axis"`, `minValue=0`, `maxValue=6.2831855`, `angle0=0`, `angle1=-6.2831855` (one full
  turn, negative sign). `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:926-937`
- **Damper animation (translation).** `source="damper_X_Y"`, `selection="wheel_X_Y_damper"`,
  `axis="wheel_X_Y_damper_axis"`, `minValue=0`, `maxValue=1`, `offset0 = −down`, `offset1 = +up`. Template
  values: Niva front 0.0833/0.0882, rear 0.1059/0.1587. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:938-949`;
  `dayz_model_tools/resources/vehicle_templates.json:1511-1520`
  The axis is built from 1 m, so metres and fraction coincide — coherent with the pack's note on the
  `offset0/offset1` ambiguity.
- **Steering and steering-wheel animation.** `steering_X_Y`
  (`source=turnfrontleft|turnfrontright`, `axis=wheel_X_Y_steer_axis`, `minValue=-1.5707964`,
  `maxValue=1.5707964`, `angle0=1.5707964`, `angle1=-1.5707964`). `DrivingWheel`:
  `source="steeringwheel"`, `selection="drivewheel"`, `axis="drivewheel_axis"`, `minValue=-1`, `maxValue=1`,
  `angle0=3.1415927`, `angle1=-3.1415927`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:950-973`
- **Opening animation.** `class Doors_<role>` with `type="rotation"`,
  `source="doorsdriver|doorscodriver|doorscargo1|doorscargo2|doorshood|doorstrunk"`,
  `selection="doors_<role>"`, `axis="doors_<role>_axis"`, `minValue=0`, `maxValue=1`, `angle0=0`,
  `angle1=<vanilla angle>`. Angles: driver −1.3962635, codriver +1.3962635, cargo ±1.3962635, hood
  −1.4835298, trunk −1.7453293 (Niva) / −1.2217306 (Olga). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:974-991`;
  `dayz_model_tools/modules/vehicle_templates.py:29-33`, `:50-55`

## `config.cpp`: classes, slots, wheels, damage and crew

- **CfgPatches.** `units[] = { "<name>", "<name>_Wheel", "<name>_Wheel_Ruined", "<door1>", … }`;
  `requiredAddons[] = {"DZ_Data","DZ_Vehicles_Wheeled","DZ_Vehicles_Parts","DZ_Sounds_Effects"}`;
  `requiredVersion = 0.1`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1117-1126`;
  `dayz_model_tools/modules/vehicle_templates.py:28`
  The doors appear in `units[]` as well as the car and its two wheel classes.
- **CfgSlots per wheel.** For each of the four:
  `class Slot_<name>_Wheel_X_Y { name="<name>_Wheel_X_Y"; displayName="<display> - kolo X_Y";
  selection="wheel_X_Y"; ghostIcon="set:dayz_inventory image:wheel"; }`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1145-1154`
- **CfgNonAIVehicles `ProxyVehiclePart` for wheel and doors.**
  `class Proxy<name>_wheel: ProxyVehiclePart { model="\\<prefix>\\<name>_wheel.p3d";
  inventorySlot[]={"<name>_Wheel_1_1",…}; }`, and per opening
  `class Proxy<model>: ProxyVehiclePart { model=…; inventorySlot[]={"<slot>"}; }`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1155-1163`, `:1092`
- **Car class attachments and light materials.**
  `attachments[] = {"CarBattery","Reflector_1_1","Reflector_2_1","CarRadiator","SparkPlug", <4 wheel
  slots>, <door slots>}`; `hiddenSelections[]` with 9 lights; `hiddenSelectionsMaterials[] = {lampOn, lampOn,
  body×7}`; `frontReflectorMatOn/Off = <lamp_on>/<lamp>` and the rest `On=Off=body`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1196-1209`, `:1056`, `:1054-1055`
- **Crew class contract.**
  `class Driver { actionSel="seat_driver"; proxyPos="crewDriver"; getInPos="pos_driver";
  getInDir="pos_driver_dir"; isDriver=1; }`; `CoDriver` analogous; per cargo role
  `actionSel="seat_cargo1"`, `proxyPos="crewCargo1"`, `getInPos="pos_cargo1"`,
  `getInDir="pos_cargo1_dir"`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1210-1227`,
  `:1108-1115`
- **DamageZones: exact HP and transfers.** `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1059-1087`, `:1254-1306`

  | Zone | HP | `transferToGlobalCoef` | slots / transfers |
  |---|---|---|---|
  | Chassis | 3000 | 0 | — |
  | Front | 1200 | 0 | to Fender_1_1/2_1/Engine `{0.1,0.1,0.15}`; slots CarRadiator + 2 wheels `{0.25,0.1,0.1}` |
  | Back | 1500 | 0 | to Fender_1_2/2_2/FuelTank `{0.15,0.15,0.1}`; 2 wheels `{0.1,0.1}` |
  | Fender_1_1 / 2_1 | 1200 | 0 | corresponding front wheel (`0.1`) |
  | Fender_1_2 / 2_2 | 1200 | 0 | corresponding rear wheel (`0.1`) |
  | Reflector_1_1 / 2_1 | 10 | 0 | transfer to Front + Fender; Reflector 1.0 |
  | Engine | 1000 | 1 | CarBattery `0.1`, SparkPlug `0.05` |
  | FuelTank | 500 | 0 | — |
  | GlobalHealth | 1000 | — | 5 levels `1.0/0.7/0.5/0.3/0.0` |

- **`CfgVehicles` inherits a vanilla car and patches the simulation.** `class <name>: <base>`
  (`OffroadHatchback` or `CivilianSedan`); copies `SimulationModule`, `AnimationSources`, `Cargo` from the
  template and rewrites per wheel the `inventorySlot`, `animDamper` and `wheelHub` names to the generated
  ones (e.g. `wheel_1_1_damper_land`). The rest of the driving config is inherited unchanged.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1189-1196`, `:1338-1351`
- **`SimulationModule` / suspension / engine / gearbox (Niva) — 5-row sample.** Full block is JSON content
  derived from Bohemia assets. `[UPSTREAM-CODE]`
  `dayz_model_tools/resources/vehicle_templates.json:1574-1819`

  | Field | Value |
  |---|---|
  | `drive` | `DRIVE_AWD` |
  | brakes front / rear / handbrake | `maxBrakeTorque` 1900 / 1560, `maxHandbrakeTorque` 5000 |
  | wheel hub | `wheelHubMass=5`, `wheelHubRadius=0.15` |
  | steering | `maxSteeringAngle=30` with ramps |
  | aerodynamics | `frontalArea=2.18`, `dragCoefficient=0.56` |

  The same block also holds `Suspension` (front `stiffness=40000, compression=2100, damping=7500`;
  rear compression 2200 / damping 7600; travel up/down as in the template table), `Engine`
  `torqueCurve {650,0, 750,40, 1400,80, 3400,114, 5400,95, 8000,0}`, `rpmIdle=800/rpmMin=900/rpmClutch=1400/
  rpmRedline=6000`, `Gearbox` manual 4 gears `{3.667,2.1,1.361,1.0}` with `reverse=3.526`,
  `Differential ratio=4.1 OPEN` and `CentralDifferential 1.5 LOCKED`.
- **AnimationSources — 5-row sample.** Full set is JSON content.
  `[UPSTREAM-CODE]` `dayz_model_tools/resources/vehicle_templates.json:1821-2008`

  | Class | source | initPhase | animPeriod | hitpoint |
  |---|---|---|---|---|
  | DoorsDriver/CoDriver/Hood/Trunk | user | 0 | 0.5 | — |
  | SeatDriver/SeatCoDriver | user | 0 | 0.8 | — |
  | damper_1_1 / damper_2_1 | user | 0.4857 | 1 | — |
  | damper_1_2 / damper_2_2 | user | 0.4002 | 1 | — |
  | AnimHitWheel_1_1…2_2 | Hit | — | — | `HitWheel_X_Y`, raw=1 |

  Also present: `HideDestroyed_1_1/1_2/2_1/2_2` (`animPeriod` 0.001) and `HitDoors{Hood,Trunk,Drivers,
  CoDrivers,Cargo}` (`source="Hit"`, `raw=1`).
- **Cargo and ObstacleGenerator (inherited).** `Cargo { itemsCargoSize={10,30};
  allowOwnedCargoManipulation=1; openable=0; }`; `ObstacleGenerator { carve=1; timeToStationary=5.0;
  moveThreshold=0.5; Shapes/Cylindric: Cyl1 {r=1.0,h=1.5,center=(0,0,0.7)}, Cyl3 {r=1.0,h=1.5,
  center=(0,0,−0.7)} }`. `[UPSTREAM-CODE]` `dayz_model_tools/resources/vehicle_templates.json:2010-2063`
- **Fluids (`config_values`).** `[UPSTREAM-CODE]`
  `dayz_model_tools/resources/vehicle_templates.json:2065-2071`, `:4425-4430`

  | | fuelCapacity | fuelConsumption | brakeFluidCapacity | oilCapacity | coolantCapacity |
  |---|---|---|---|---|---|
  | Niva | 42 | 11 | 1 | 4 | 6 |
  | Olga | 55 | 13 | 1 | 4 | 6 |

- **`GUIInventoryAttachmentsProps`: Engine / Body / Chassis groups.**
  `Engine { name="$STR_attachment_Engine0"; icon="set:dayz_inventory image:cat_vehicle_engine";
  attachmentSlots[]={"CarBattery","CarRadiator","SparkPlug"} }`; `Body {…} {"Reflector_1_1",
  "Reflector_2_1"}`; `Chassis {…} {4 wheel slots}`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1309-1332`

## `script.c`: initialisation, 1.30 patches, doors, seats, sounds

- **Constructor: sounds, lights, horn and engine position.** It assigns the template's ten `m_*` sound sets,
  registers `m_LightsComponent.RegisterLight("Front", new VehicleLightData(new <LightProfileFront>()))` and
  `"Rear"`, `m_HornComponent.RegisterSound(SHORT/LONG, "<horn>")`, and
  `SetEnginePos("<−x, y, −z>")` (the script has the nose at `+z`, so it inverts the memory point's x and z).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1456-1485`, `:1459`
- **1.30 electricity patch.** Emits `NeedElectricitySourceDevice()→true`, `GetElectricitySourceDevice()`
  returning `GetInventory().FindAttachment(CarBattery.SLOT_ID)`, and `GetElectricitySourceDeviceType()
  →"CarBattery"`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1487-1537` (block in P08).
- **Engine heat.** Creates a `UniversalTemperatureSource` with `m_ManualUpdate`,
  `m_TemperatureItemCap=GameConstants.ITEM_TEMPERATURE_NEUTRAL_ZONE_MIDDLE`, `m_TemperatureCap=0`,
  `m_RangeFull=0.5`, `m_RangeMax=2`, and toggles it with `SetDefferedActive(true,20.0)` in `OnEngineStart`
  / `(false,10.0)` in `OnEngineStop`, updating it in `EOnPostSimulate`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1487-1537` (block in P09).
  This is the part the pack did not cover at all.
- **Doors and get-in contract.** Generates `CrewCanGetThrough` (returns `true` if the seat has no door),
  `CanReachDoorsFromSeat`, `GetCarDoorsState` (uses `FindAttachmentBySlotName` and
  `TranslateAnimationPhaseToCarDoorState`), `GetAnimSourceFromSelection`, `GetSeatIndexFromDoor`,
  `GetDoorSelectionNameFromSeatPos`, `GetDoorInvSlotNameFromSeatPos`, `CanDisplayCargo` (only opens while the
  trunk is not closed) and `CanDisplayAttachmentCategory` (category "engine" only with the hood open).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1354-1453`, `:1428-1448` (block in P10).
- **Sound attenuation by door state.** `OnSound(CarSoundCtrl ctrl, float oldValue)` when
  `ctrl==CarSoundCtrl.DOORS`: adds `0.5` per closed driver/codriver door, `0.25` per closed rear door and
  `0.3` for a closed trunk, then `Math.Clamp(value,0,1)`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1449-1450`, `:1586-1595`
- **`CanReleaseAttachment` and `OnDebugSpawn`.** `CanReleaseAttachment` blocks removing `CarRadiator`,
  `CarBattery` and `SparkPlug` while the engine is running and the hood is not open. `OnDebugSpawn` calls
  `SpawnUniversalParts()`, `SpawnAdditionalItems()`, `FillUpCarFluids()` and
  `inventory.CreateInInventory("<name>_Wheel")` ×4 plus one class per opening. `IsVitalGlowPlug()` follows
  the template's `glow_plug` (false in both). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:1557-1569`, `:1597-1609`
  Note the add-on uses `CreateInInventory` for wheels and doors, while the pack's rule is
  `CreateAttachment` for vital parts. This is consistent: wheels/doors are loose cargo items, not vital
  attachments. `[INFERRED]`
- **Seat indices, `CanReachSeatFromSeat` and animation selection.** `GetSeatAnimationType` returns
  `VEHICLESEAT_DRIVER/CODRIVER/PASSENGER_L/PASSENGER_R` from the template's `seat_anim`; `GetCrewIndex` maps
  `seat_<role>`/`seatback_<role>` to the index; `CanReachSeatFromSeat` allows 0↔1 and 2↔3;
  `GetTransportCameraDistance` = 3.5/4.5; `GetAnimInstance` = `VehicleAnimInstances.HATCHBACK/SEDAN`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1539-1584`, `:1465-1468`

## Opening submodels (door, hood, trunk)

- **Proxy-relative origin and doubled faces.** The submodel is written in coordinates relative to the proxy
  origin; because the panel is usually single-sided, it duplicates the vertices and appends reversed faces so
  the back is visible when the part opens. LODs 0–3 (ratios 1/0.5/0.25/0.12), Geometry box with
  `autocenter=0` and mass 20.0, a ViewGeometry box, FireGeometry `metalplate.rvmat`, Memory
  `boundingbox_min/max`, `ce_center`, `ce_radius`, `invview`; groups `sel`, `dmgzone_doors`, `camo`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:786-810` (recipe in P11).
- **Model/skeleton per door and hinge.** Each opening has its own `<name>_<role>` model class on the
  single-bone `<name>_CarDoors` skeleton, and its own hinge axis: doors on the front vertical edge, trunk on
  the upper front edge, hood at the windscreen (sign inverted on the Niva).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:305-316`, `:992-997`
- **Minimum 0.04 m collision box.** A thin panel is thickened to `max(hi−lo, 0.04)` so it has collision
  geometry; Geometry `autocenter=0`, mass 20. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:800-804`

## Validation and import hygiene

- **`source_objects` discards unusable objects.** It ignores objects that are not MESH, have no polygons,
  whose name starts with `text` or contains `watermark`, whose material is all `wire_*` (3ds Max wire), or
  that have two dimensions below `1e-6`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:32-44`
- **`clean_mesh` removes watermarks and pop-ups.** Flat pieces (thickness `<= 1e-4·max extent`) with a
  `wire_*` material and no "other" material are a 3ds Max watermark; it also deletes flat pieces above the
  99.5th height percentile (labels sitting on the model). Removed parts are recorded in `removed_parts`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:51-70`
- **Four separate wheels is a hard requirement.** `orient` raises
  `RuntimeError('Nenašel jsem 4 kola. Kola musí být samostatné kusy sítě (každé kolo zvlášť).')` and
  `detect` raises `'Nenašel jsem 4 kola.'` — no silent 3- or 5-wheel path. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_fit.py:435`, `:448`
- **The add-on's own vehicle check.** Wheel names `1_1` (front left), `2_1` (front right), `1_2` (rear
  left), `2_2` (rear right); roles `driver/codriver/cargo1/cargo2/hood/trunk`; when analysis fails it reports
  the Czech message "Kola musí být samostatné kusy sítě (ne slitá s karoserií)" (wheels must be separate mesh
  pieces, not fused with the body) and also reports diameter and `roundness_mm`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/model_check.py:89`, `:90`, `:99`, `:103`, `:105`
- **Roles come from the chosen template** (2 vs 4 seats); see the openings item above.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:624-630`, `:216`

## Detection thresholds and name vocabulary (tables)

**T03 — geometric detection thresholds (literal).** `[UPSTREAM-CODE]`
`dayz_model_tools/modules/vehicle_fit.py:101-196`, `:262-281`

| Element | Literal conditions |
|---|---|
| Wheel | `count>=12`; `0.3<d<1.8`; `|size_y−size_z|<=0.15d`; `size_x<=0.8d`; `lo_y<=ground+0.12d`; `|centre_x|>=0.2·width`; 4 keys required |
| Steering wheel | `count>=16`; `s1/s0>=0.7`; `s2/s0<=0.35`; `0.13<r<0.3`; `0.6<h<1.7`; `|x|>0.12`; `|n_x|<=0.5`; `|x|<=0.75·half` |
| Cushion | `size_y<0.2`; `0.3<size_x<0.8`; `0.28<size_z<0.85`; `0.3<top<1.1`; `0.08<|x|<0.85` |
| Backrest | `0.3<size_y<1.0`; `size_z<0.45`; `0.3<size_x<0.8`; `|Δx|<=0.15`; `|Δz|<=0.7` |
| Whole seat | `0.35<size_x<0.8`; `0.55<size_y<1.25`; `0.45<size_z<1.1`; `0.7<top<1.6`; between axles ±0.3 |
| Light | `count>=6`; `max(size)<0.35`; `min(size_x,size_y)>=0.06`; `size_z<=0.6·max`; `max<=2.2·min`; `0.4<h<1.4`; `0.15<|x|<1.0`; `lo_z<front+0.6`; pair `|x_a+x_b|<0.08`, `|Δy|<0.05`, `|Δz|<0.08`, `|Δsize_x|<0.05` |
| Door by shape | `count>=12`; `x>0.7·half`; `size_x<0.3`; `0.4<size_y<1.2`; `0.7<size_z<1.8`; `lo_y>0.08`; within the wheelbase |
| Hood/trunk by shape | `count>=12`; `|x|<0.15`; `size_x>half`; `size_y<0.5`; `0.4<size_z<2.2`; `hi_y>0.45·H` |
| "Too big" piece | `size.max()>=2.6` → body, not an opening |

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
	class <name>_Door_Driver: Default
	{
		SkeletonName = "<name>_CarDoors";
		Sections[] = {"doors_driver", "dmgzone_doors", "camo"};
	};
}
```
Model names for door/hood/trunk are `<name>_Door_Driver`, `<name>_Door_CoDriver`,
`<name>_Door_BackLeft`, `<name>_Door_BackRight`, `<name>_Hood`, `<name>_Trunk`, one
`class …: Default` each; `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:702-703`, `:992-997`.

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
	offset0 = -0.0833;   // = -Suspension.front.travelMaxDown
	offset1 = 0.0882;    // = +Suspension.front.travelMaxUp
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
	model = "\\<prefix>\\<name>_wheel.p3d";
	inventorySlot[] = {"<name>_Wheel_1_1", "<name>_Wheel_2_1", "<name>_Wheel_1_2", "<name>_Wheel_2_2"};
	radius = 0.362;
	width = 0.170;
	radiusByDamage[] = {0, 0.362, 0.3, 0.300, 0.9998, 0.250, 0.9999, 0.199};
};
class <vanilla_wheel_ruined>;
class <name>_Wheel_Ruined: <vanilla_wheel_ruined>
{
	scope = 2;
	displayName = "<display> - zničené kolo";
	model = "\\<prefix>\\<name>_wheel.p3d";
	inventorySlot[] = {"<name>_Wheel_1_1", "<name>_Wheel_2_1", "<name>_Wheel_1_2", "<name>_Wheel_2_2"};
	radius = 0.199;
	width = 0.170;
};
```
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
		model = "\\<prefix>\\<name>_wheel.p3d";
		inventorySlot[] = {"<name>_Wheel_1_1", "<name>_Wheel_2_1", "<name>_Wheel_1_2", "<name>_Wheel_2_2"};
	};
	class Proxy<name>_Door_Driver: ProxyVehiclePart
	{
		model = "\\<prefix>\\<name>_Door_Driver.p3d";
		inventorySlot[] = {"<slot de la puerta>"};
	};
};
```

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
		RefTexsMats[] = {"<rvmat cuerpo>", ...};
		healthLevels[] = {{1.0, {<mats>}}, {0.7, {<mats>}}, {0.5, {<dam>}}, {0.3, {<dam>}}, {0.0, {<dest>}}};
	};
	transferToZonesNames[] = {"Fender_1_1", "Fender_2_1", "Engine"};
	transferToZonesCoefs[] = {0.1, 0.1, 0.15};
	inventorySlots[] = {"CarRadiator", "<slot rueda 1_1>", "<slot rueda 2_1>"};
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
hiddenSelectionsMaterials[] = {"<lampOn>", "<lampOn>", "<body>", "<body>", "<body>", "<body>", "<body>", "<body>", "<body>"};
frontReflectorMatOn = "<lampOn>";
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
`lampOn = <lamp>.rvmat → _on.rvmat`; `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1054-1056`.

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
		return "<slot puerta>";
	}
	return super.GetDoorInvSlotNameFromSeatPos(posIdx);
}
```

**P11 — door P3D: two-sided faces and LOD loop (source pseudo-code).**
`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:790-799`
```
# plech z modelu byva jednostranny (jen vnejsi strana); otevreny dil se divame zevnitr: rub jako kopie s obracenymi plochami
n=len(verts); verts=np.vstack((verts,verts))
data=dict(data); data['faces']=list(data['faces'])+[[i+n for i in f][::-1] for f in data['faces']]
...
for res,ratio in ((0.0,1.0),(1.0,0.5),(2.0,0.25),(3.0,0.12)):
    obj=WF._mesh_obj(...)
    WF._decimated(context,obj,ratio)
    for g in (sel,'dmgzone_doors','camo'): WF._add_group(obj,g,range(len(obj.data.vertices)))
    WF._set_lod(obj,'RESOLUTION',res,[('lodnoshadow','1')])
```
This is the source's own pseudo-code (comment in Czech: the sheet is single-sided, the open part is viewed
from inside, so the back is a copy with reversed faces). The real LOD emission is that loop; the Geometry box
uses `autocenter=0` and mass 20: `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:800-801`.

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
| Watermark/clean mesh (`:32-70`) | Remove 3ds Max wire and watermark pops | Mesh objects | Clean mesh + removed list | mesh API only |
| Body hull split (`:556-599`) | Collision hulls without swallowing wheels | Body mesh, seat boxes | Convex hulls per zone | numpy + hull library |
| `_pieces_lod` (`:530-553`) | `componentNN` + selections per piece | Convex pieces | LOD objects with groups | writer (`py3d`-like) |
| Door submodel (`:786-810`) | Openable part with visible inside | Panel mesh, proxy origin | Submodel P3D | numpy + writer |
| Mass spread (`:546-549`) | Low centre of gravity | Geometry points | Per-point `p3d_mass` | none |
| `Vehicle` check (`model_check.py:89-105`) | Verify 4 named wheels, report roundness | Mesh + names | Report / errors | none |

`bpy` is needed only for the mesh-object plumbing the add-on uses; the numeric core is plain Python plus
numpy. The template builder also depends on `weapon_templates.parse_config`, which is outside this lane.

## Conflicts with this skill

- **Vertex budget: the add-on hardcodes what this pack measured as lower and non-portable.**
  The add-on's comment says "binarize: max 65535 vertices per LOD", and the code targets 60000
  (`ratio *= 60000/count*0.92`, up to 6 attempts), counting **vertex×UV×normal triplets**.
  `[UPSTREAM-CLAIM]` `dayz_model_tools/modules/vehicle_fit.py:712-721`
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
- Template JSON values (mass, wheel radii, suspension travel, fluids, simulation/gearbox numbers) are
  derived from Bohemia assets and are reproduced here only as samples/points of schema. Their licence and
  accuracy for redistribution were not audited; read them from the JSON, do not copy the catalog.
- `weapon_templates.parse_config` was not inspected; the library-building path is unverified.
- The door model names `<name>_Door_BackLeft` / `<name>_Door_BackRight` come from the add-on's note, not
  from a vanilla config; confirm them against the target vanilla part before relying on them.
- The add-on's JSON and P3D catalogs derive from Bohemia assets: they are described here by schema plus at
  most five example rows, not dumped.

