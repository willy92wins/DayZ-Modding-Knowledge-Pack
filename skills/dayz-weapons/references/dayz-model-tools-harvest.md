# DayZ Model Tools 1.37.2 harvest for dayz-weapons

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

- A **mandatory weapon LOD chain** — `Geometry → Memory → View Geometry → Fire Geometry` — plus the exact
  re-read check that rejects a weapon export still missing a required LOD (`LANDCONTACT` removed first).
  Directly fills the "chain is not validated" gap noted against this skill (§1).
- The **weapon memory-point catalogue**, including `nabojnicestart`/`nabojniceend`, and the geometric recipes
  for deriving `eye` (from the front sight) and `barrel_length` (euclidean `usti hlavne`↔`konec hlavne`) (§2).
- A **moving-selection list** (12 names) and concrete geometric tests for classifying `bolt`, `magazine` and
  each accessory — the rule behind W-SEL1 and W-MAG1, not just the symptom (§4).
- The **P3D↔Blender axis convention** (length along X, muzzle toward −X) and the 24-rotation + chamfer + ICP
  template-alignment algorithm (§3).
- The **`hiddenSelections` trap**: an inherited vanilla camo repaints a multi-texture model and makes the weapon
  body invisible in game; empty the three arrays when there is more than one texture (§5).
- Ready **`CfgPatches`/`CfgWeapons`/`model.cfg` templates** with `requiredAddons`, `units[]` vs `weapons[]`,
  `CfgSkeletons` and the `camo`/`zbytek` sections (§5, `## Templates`).
- **Optics**: the 2D-overlay ocular mechanism, the exact FOV formula (`0.5236` / `0.3926/zoom`) and the rule
  that `OpticsInfo` must be materialised without inheritance because binarize rejects the vanilla parent (§6).
- **Melee**: `CfgVehicles` not `CfgWeapons`, hand-at-origin / length-toward-+Y convention, and the
  `meleerangeend` rescale by model length (§7).

## 1. Weapon LOD chain, mandatory LODs and proxy placement

The add-on validates a weapon export by name and by re-reading the written P3D. The chain below is the
add-on validator's own list (`WEAPON_REQUIRED_LOD_TYPES`), not an independently verified game contract,
and "Geometry" here means the collision body (`Component01`), not the visual LOD.

- On export, if `asset_type=='WEAPON'` (or a weapon marker is present) it: **removes `LANDCONTACT`**, re-adds
  any required LOD that is missing (`is_required_weapon_lod`), **strips the mass from `VIEW_GEOMETRY` and
  `FIRE_GEOMETRY`**, and after writing and re-reading raises `Weapon export: ve výsledném P3D chybí: …`
  ("the resulting P3D is missing …") if `missing_weapon_lods(exported)` is non-empty — so the check runs on
  the actual output, not on the intent. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/p3d_blender.py:100`, `:101`, `:102`, `:103`, `:104`, `:127`, `:129`, `:130`, `:131`, `:132`
- The mandatory chain is named literally **«Geometry → Memory → View Geometry → Fire Geometry»**. This is
  the scene validator (`validate_model`), separate from the export gate below. For `asset_type=='WEAPON'`
  it computes `missing_weapon_lod_types(...)` over the scene LOD types and reports
  `err('Weapon LOD řetězec chybí: …')` ("Weapon LOD chain missing: …") when any required type is absent,
  otherwise `ok` with the chain name. Geometry, when present, must carry `Component01` (the check also
  accepts lowercase `component01`; `✗` otherwise); **Memory**, when present, is checked name by name —
  `usti hlavne, konec hlavne, bolt_axis, trigger_axis, eye, boundingbox_min, boundingbox_max, invview,
  magazine` — as a **warning, not an error**, and it warns if Memory carries proxy selections; **View** and
  **Fire**, when present, must each contain at least one `component\d+` selection (`✗` if a present LOD
  has none). A generic existence check earlier in the same function warns when Memory, View or Fire is
  absent, but for a weapon the missing-type result above is the error. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/validation.py:29`, `:30`, `:72`, `:73`, `:74`, `:75`, `:76`, `:77`, `:78`, `:79`, `:81`, `:82`, `:83`, `:84`, `:85`, `:87`, `:88`
- **The export gate is narrower than the scene validator.** After writing and re-reading, the exporter
  only computes `missing = missing_weapon_lods(exported)` (the missing required LOD types) and only that
  result raises `Weapon export: ve výsledném P3D chybí: …`. An output that keeps the four LOD types can
  therefore pass the re-read gate even with an incomplete Memory LOD or without `Component01`; those are
  scene-validator diagnostics, not export-gate conditions. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/p3d_blender.py:129`, `:130`, `:131`, `:132`;
  `dayz_model_tools/modules/rv_assets.py:77`, `:78`, `:79`, `:80`
- **The four special weapon LODs share one transform**, so `Geometry`, `Memory`, `View Geometry` and
  `Fire Geometry` stay aligned with each other. The autofit uses the bounds of the real weapon body **without
  proxy points**, and proxy selections are **ignored entirely** — including helper triangles/bodies that used
  to deform the bounds. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:298-301`, `:305-306`
- **Proxies do not belong in the Memory LOD.** The memory dict drops keys starting with `proxy:` and any
  key containing a `DROP_PROXY` name (`buttstock`/`handguard`). The code comment states, in translation:
  proxies go in the LOD with surface area (the visual/resolution LOD); in Memory, binarize rejects them
  (vanilla only has them there from the editor). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:769`, `:770`, `:771`

**Box-LOD resolutions the add-on writes** `[UPSTREAM-CODE]` (`dayz_model_tools/modules/weapon_fit.py`):

| LOD | Resolution | Extras | Citation |
|---|---|---|---|
| `GEOMETRY` | `1.0e13` | properties copied from the template's first Geometry LOD (fallback `autocenter=0` only if the template has none), mass distributed `mass/8` per vertex | `:765-766`, `:587-597` |
| `VIEW_GEOMETRY` | `6.0e15` | — | `:767` |
| `FIRE_GEOMETRY` | `7.0e15` | `metalplate.rvmat` | `:768` |
| `MEMORY` | `1.0e15` | `autocenter=0` | `:608` |

**Generated visual-LOD ratios** (`LOD_RATIOS`; the loop value is an input label and the written
resolution is that value − 1, via `_set_lod(obj,'RESOLUTION',resolution-1.0,...)`) `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/weapon_fit.py:20`, `:754-763`):

| Loop value | Resolution written | Ratio | Notes |
|---|---|---|---|
| 1.0 | 0.0 | 1.0 | first LOD; only this one receives the template LOD0 properties, or `lodnoshadow=1` if the template has none |
| 2.0 | 1.0 | 0.5 | |
| 3.0 | 2.0 | 0.25 | |
| 4.0 | 3.0 | 0.12 | |
| 5.0 | 4.0 | 0.06 | |

## 2. Memory points: catalogue and derivation

The add-on's weapon memory-point list (the operator reports which ones already exist as vertex groups)
`[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:127`, `:128`:

```
['usti hlavne','konec hlavne','nabojnicestart','nabojniceend','bolt_axis','trigger_axis',
 'eye','boundingbox_min','boundingbox_max','invview','magazine']
```

This overlaps the nine names the validator requires (§1) and adds `nabojnicestart`/`nabojniceend`
(shell-eject side, see W-MEM1 in `p3d-selection-contract.md`). The Czech memory-point names stay as-is.

- **`eye` height follows the front sight.** In the Blender-frame mesh `Q`, `sight` is `front[:,2].max()`
  over vertices with `Q[:,0] < Q[:,0].min()+0.09`; if the template stores `front_sight_top`, that
  difference is added to component `[1]` (the P3D up component) of the stored `eye` point. In the
  template, `front_sight_top` is the maximum P3D Y (component `[1]`) of points near the muzzle
  (`x < usti.x+0.09`). The two frames are not interchangeable: the mesh value is index 2 in Blender
  order, the stored point value is index 1 in P3D order. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:777`, `:778`, `:779`;
  `dayz_model_tools/modules/weapon_templates.py:156`, `:157`, `:158`, `:159`
- **`barrel_length` is the euclidean distance `usti hlavne`↔`konec hlavne`**, stored in the template; the
  700-point `surface` is used to compare shape. The AKM/AK101 template gives **0.4079 m**. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_templates.py:161-164`; `dayz_model_tools/resources/weapon_templates.json`
- **Memory-point schema in `weapon_templates.json`** `[UPSTREAM-CODE]` — the packaged JSON derives from
  Bohemia assets (see `## Not verified`), so only five example rows are shown; the rest is field names:
  `ce_center`/`ce_radius` (bounding sphere), `axis_rotation_a`/`axis_rotation_b` (rotation axes),
  `shell_parent`, `magazine_axis`, `recoil`, `proxy:\dz\…\<att>` (per-accessory anchor),
  `weapon back` (AKM), plus the names already listed above. Source:
  `dayz_model_tools/resources/weapon_templates.json`.

  Point counts below are from the `AK101` entry only; they are not universal (the `B95` entry, for
  example, stores 4 points for `usti hlavne`). Source:
  `dayz_model_tools/resources/weapon_templates.json` (`AK101`, `B95` entries).

  | Memory point | Points (AK101) | Meaning |
  |---|---|---|
  | `usti hlavne` | 1 | muzzle |
  | `konec hlavne` | 1 | chamber / end of barrel |
  | `nabojnicestart` / `nabojniceend` | 1 + 1 | shell ejection |
  | `bolt_axis` | 2 | bolt axis |
  | `magazine` | varies by template | magazine outline (point count is template data, not a fixed 8) |

## 3. Model axes, orientation and template alignment

The canonical weapon frame and the import alignment are the same problem: get the axes right, then snap the
mesh onto a vanilla template. This is the algorithm behind the "align by grip / flat faces" results the skill
only states as a symptom today.

- **Axis convention.** The P3D is `(x, y up, z)`; Blender is `(x, z, y)`. Conversion helpers
  `_bl(p)=Vector((p[0],p[2],p[1]))` and `_p3d(V)` (stacks `(V[:,0],V[:,2],V[:,1])`). The **canonical weapon
  orientation is length along X, muzzle toward −X**, magazine and grip pointing down; what counts as
  the top is decided by shape match to the template. Code comment, in translation: length along X,
  muzzle on −X like vanilla, magazine and grip down. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:23`, `:26`, `:182-184`
- **Template alignment by 24 cube rotations.** Enumerates the cube's own 24 rotations (`_rotations`), tries
  each with a translation that equalises the bounding-box centres, and scores with `_chamfer` (mean
  bidirectional nearest-neighbour distance). For curved blades (kukri) it then refines, only when a
  surface sample exists (`surf is not None`), with **up to 10 translation steps and up to 30
  bidirectional ICP iterations**, each loop breaking early on convergence. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/melee_fit.py:24-40`, `:43-89`
- **Muzzle seat and the pistol special case.** Take the extreme-end vertices (`x < x.min()+0.012`; if fewer
  than 4, fall back to 0.03) and compute the "bore": normally the median Y/Z of the end; but if the front
  section is very tall and narrow (`ptp(tip[:,2]) > 2.2·max(width, 0.004)` — the width in the
  comparison has a 4 mm floor), place the bore at `top − width·0.55` in Z, using the unfloored
  `width` (the barrel is inside the slide, not at the centre of both). Then translate so that bore lands on the template's
  `usti hlavne`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:268-278`
- **Pistol grip shift.** Only when the template category starts with `pistol` and the template has a
  `surface`: shift X over the range −0.10…+0.10 m (step 4 mm, refine 0.5 mm) so the part of the
  model below the bore (`z < bore−0.03`) matches the vanilla pistol grip; record `grip_shift_mm`. Then
  reclassify pieces. (`_grip_shift` itself returns 0.0 when either side has fewer than 20 such points.)
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:244-254`, `:714`, `:715`, `:716`, `:717`, `:718`
- **Second fit by the magazine seat.** Otherwise (`elif`), when a magazine seat exists and a magazine
  was detected, take the top of the model's magazine (`M[:,2] > max−0.02`) and shift X so its mean
  falls on the template's `magazine_seat.top_centre`; then reclassify. A pistol template without a
  `surface` can therefore still take this branch. Comment, in translation: the hand holds the grip
  and the well; barrel length can differ. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:712`, `:713`, `:714`, `:715`, `:716`, `:717`, `:718`, `:719`, `:720`, `:721`, `:722`
- **Orientation by flat faces, not mass distribution.** Axes come from the **flat faces** (side and spine of
  the receiver); muzzle and "up" are decided by **shape match to the vanilla template**; round models
  (shotguns, bows) are refined by shape; bows/crossbows are tried in all **24 positions**. Upstream claims
  **74 of 75 vanilla weapons** recovered under 3 random rotations. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:164`, `:155`
- **Pistols align by the grip, units from the template length.** The frame with grip and trigger guard no
  longer ends at the magazine; the weapon is aligned by the **grip** (Glock onto Glock: **1 mm length,
  2 mm height**). Without its own magazine it uses the **vanilla magazines**. Units are deduced from the
  **template length** (cm, mm, inches), not fixed limits. Upstream claims 14 vanilla pistols × 64 rotations
  (90°, random, cm, inches) now **≤0.7°** where before they deviated 6–14° or rotated 180°. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:165`, `:164`
- **Melee: ICP over flat faces, 3–6 mm.** For melee weapons the axes come from the **flat faces**, compared
  with the template surface, with rotation refined by **ICP**. Upstream claims 12 vanilla knives/axes/bats in
  40 rotations give the same result (**≤3 mm**, round bat ≤6 mm) where before half rotated differently.
  `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:156`, `:179`
- **Melee template choice.** For each melee template that has a `cloud`, orient the model and compute
  `err = shape_error_mm/max(template_length_m*1000,1) + abs(log(length_m/template_length_m))`; pick
  the minimum. Comment, in translation: a short knife must not come out as a knuckle-duster.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/melee_fit.py:182-191` (the comment line is `[UPSTREAM-CLAIM]`)
- **Firearm template choice.** `DAYZ_OT_weapon_suggest` first collects vanilla classes of at least 3
  characters whose normalized name appears in the object/folder/material names text (excluding
  `testbed` and matching the firearm/melee kind) and picks the longest such name; if none,
  `_shape_pick`: orient every non-melee template with a cloud and a muzzle point, trim the cloud on
  the muzzle side (`x>usti−0.03 & x<usti+2.0`), sum the two mean nearest-neighbour distances and add
  `0.1` times the outside fraction only when the vanilla has no buttstock proxy. Melee uses
  `MF.suggest`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_ui.py:95-117`, `:77-92`

## 4. Moving selections and part classification

The skill names `bolt`, `trigger`, `magazine` in isolation. This is the full set the add-on recognises and the
geometric tests it uses to decide which mesh region is which — usable as an offline audit (`p3d-selection-contract.md`).

**Moving pieces (`MOVING`, 12 names)** `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:17`:

```
trigger, bolt, firemode, mag_release, hammer, slide, pump, charging, selector, boltrelease, bolthandle, boltbody
```

Only those that exist as a region in the template are detected. `[UPSTREAM-CODE]`
`dayz_model_tools/modules/weapon_fit.py:382-391`

- **Moving-piece acceptance.** A piece is accepted if it falls **entirely** inside the region box with
  **16 mm** slack, has **≥8 vertices** (the per-component vertex count, not a face count), and its max size is **< 35 %** of the total length. For `bolt`
  additionally `hi[p].x ≥ max_region.x − 0.06`: the bolt sits in the receiver, not along the gas tube (which
  is also upper rings/handguard). This is the concrete geometric version of W-SEL1. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:375-391`
- **Magazine detection.** First by words (`MAG_WORDS`, pieces of at least 4 vertices), then by position
  in the `magazine_seat` box expanded by **60/30/60 mm on the low side and 60/30/0 mm on the high side**.
  The position test requires all of: not **behind** the seat (`centre.x ≤ seat.max.x + 0.008`); size
  `size.x ≤ raw.x·1.7 + 0.03` and `size.y ≤ raw.y·2.0 + 0.02` (`raw` is the seat size); **strictly more
  than 60 %** of the piece volume inside the expanded seat box; not above the seat top edge
  (`hi.z ≤ seat_top + 0.015`); centre inside the expanded box on every axis; `centre.z < bore − 0.03`
  (bore is the Z of `usti hlavne`); and `size.max() > 0.01`. Pistol case (`category` starts with
  `pistol`) adds: `frac ≥ 0.85`, where `frac` is the fraction of the piece's vertices inside the seat
  box padded by `(0.02 + 0.15·raw.x, 0.012, 0.03)`; `size.y ≤ raw.y + 0.004` (4 mm tolerance);
  centre in Y within **±6 mm** of the seat mid-Y; `size.z ≥ 0.5·raw.z`; and volume **≥20 %** of the
  seat volume (so grip straps are not mistaken for a magazine). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:392-424`
- **Accessory recognition.** `ATT_WORDS` maps words to `muzzle/optic/buttstock/handguard/light`; a `=word`
  form requires a whole word (`=mag`, `=ris`, `=peq`). Only kinds present in the template's `proxy_items`
  are assigned, and only free components (not already a named part, at least 3 vertices) are considered.
  An unnamed buttstock is assigned by position relative to the origin `o` of the template's buttstock
  proxy frame (`_proxy_frame` over `proxy_tris` for that proxy): `centre.x > o.x − 0.08` and
  `lo.x > o.x − 0.3`, **except** a long thin tube (`size.y<0.045 & size.z<0.045 & size.x>0.08`) which
  stays with the weapon. Remaining unnamed pieces are grouped by source object (`comp_obj`, from the
  `dmt_obj` face attribute): the main object (most faces) is skipped, an object already partly assigned
  is not split, and a whole object joins the accessory kind whose assigned box it overlaps most, only
  when the overlap volume is positive and the object's box volume is `< 1.5×` that accessory box.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:299-304`, `:316-323`, `:326-372`

**`ATT_WORDS` keyword lists** `[UPSTREAM-CODE]` (`dayz_model_tools/modules/weapon_fit.py:300-304`; `=x` means whole word):

| kind | words |
|---|---|
| `muzzle` | suppressor, supressor, silencer, tlumic, muffler, moderator |
| `optic` | acog, scope, optic, reflex, holo, eotech, aimpoint, reddot, killflash, =kill, sunshade, =pso, kobra, zamerovac, dalekohled |
| `buttstock` | stock, buttstock, =butt, pazba |
| `handguard` | =rail, handguard, =ris, quadrail, predpazbi, =rails, frontgrip, foregrip, verticalgrip, vertgrip, =afg |
| `light` | flashlight, =light, torch, laser, =peq, svitiln, =lamp |

- **Slicing a composite weapon into accessories (upstream).** A weapon imported as one composite model is
  split into: **suppressor, optic, buttstock, handguard (with grip), light and magazine**. Each piece is
  located by object **name** (`suppressor`, `acog`, `scope`, `stock`, `handguard`, `grip`, `flashlight`…) or by
  **position relative to the template proxy** (buttstock behind the receiver; the stock tube stays with the
  weapon). Small unnamed pieces join the piece they overlap. Each piece gets its own P3D in proxy coordinates
  and a **class inherited from the vanilla piece**: `M4_Suppressor`, `ACOGOptic`, `M4_OEBttstck`,
  `M4_PlasticHndgrd`, `UniversalLight`, in the same slot, with memory points (muzzle, optic eye, light beam).
  Upstream claims validated in game with the M4: the six pieces mount and fit. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:120`
- **Only the magazine is a magazine (upstream).** An object named `magazine`/`zasobnik`/`stanag`/`mag` has
  priority; otherwise only what sits **below the lower edge of the receiver** counts as the magazine. The
  magwell and the top of the chamber stay in the weapon. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:121`
- **Business rule from the docs.** A weapon arrives assembled with suppressor/optic/light; the plugin splits it
  into items by slot: suppressor, optic, buttstock, handguard (with grip), light and magazine. Recognised by
  object name (`suppressor, acog, scope, stock, handguard, grip, flashlight…`) or by position; each part
  inherits a vanilla class. **Only the magazine counts as a magazine** — the magwell and the top of the chamber
  stay on the weapon. `[UPSTREAM-CLAIM]` `dayz_model_tools/docs/en/zbrane.html`
- **`attachments[]` filtering.** Entries containing `buttstock`/`handguard` are removed from `cfg.attachments`
  **unless** they were extracted as a standalone accessory; the rest is kept. In `model.cfg`,
  `DROP_PROXY=('buttstock','handguard')`: the new weapon already carries the buttstock/handguard in the model,
  so it does not need those proxies. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:18-19`, `:748-751`, `:961-962`
- **Accessory check names and the low-confidence orientation warning.** The check's accessory keys are
  `muzzle` (suppressor), `optic`, `buttstock`, `handguard`, `light`. If `LAST_FRAME_SCORE < 0.3` it
  warns, in translation: "orientation: less certain (round shape)". For `MELEE` the check only
  reports that the weapon is rotated by its template and separates nothing. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/model_check.py:127`, `:133`, `:134`, `:138`, `:139`, `:143`, `:144`

## 5. Config classes, `hiddenSelections`, mass and per-part defaults

These are the config deltas the add-on writes around a new weapon or accessory. The literal templates are in
`## Templates`; this section records the decisions and the trap that makes a weapon invisible.

- **`model.cfg` skeleton.** It generates `class CfgSkeletons` with `<name>_skeleton` (`IsDiscrete=1`,
  `SkeletonInherit=""`), `SkeletonBones[]` as `"bone", ""` pairs for the present moving pieces (and always
  `magazine`), plus `class CfgModels { class Default{…}; class <name>: Default { SkeletonName="<name>_skeleton";
  Sections[]=…; }; class <name>_mag: Default{Sections[]={"camo","magazine"};}; }`. Accessory models are declared
  `class <att>: Default { Sections[]={"camo","zbytek","light_body"}; }`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:886`, `:887` … `:924`
- **Sections and bones.** Sections always include `camo` and `zbytek`; bones are the consulted names
  that appear in `template['sections']`, plus a forced `magazine`. The complete list consulted is the
  12 `MOVING` names plus `magazine` and `bullet` (14 names). `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:888-890`
- **`requiredAddons` and `requiredVersion`.** Firearm `CfgPatches` writes `requiredVersion=0.1` and
  `requiredAddons[]={"DZ_Data","DZ_Weapons_Firearms","DZ_Weapons_Magazines","DZ_Pistols","DZ_Weapons_Muzzles",
  "DZ_Weapons_Optics","DZ_Weapons_Supports","DZ_Weapons_Lights"}`. Melee is `{"DZ_Data","DZ_Weapons_Melee"}`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:979-988`;
  `dayz_model_tools/modules/melee_fit.py:141-150`
- **`units[]` vs `weapons[]`.** `units[]` lists the extracted accessory classes; `weapons[]` holds only the
  weapon; both live in `class <name>` of `CfgPatches`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:979-988`
- **`hiddenSelections`: one texture vs many.** With **one** texture it writes
  `hiddenSelections[]={"camo"}; hiddenSelectionsTextures[]={"<tex>"}; hiddenSelectionsMaterials[]={"<rvmat>"};`.
  With **several** textures (each face with its own material) it empties all three arrays. Comment, in
  translation: the inherited vanilla camo (e.g. M4A1 `m4_body_co` + `m4_body.rvmat`) would overwrite
  them and the weapon body then disappears completely in game.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:952-956`, `:741-745`
- **The invisible-weapon trap, restated from the changelog.** On weapons and knives with **several textures**
  the config empties the inherited `hiddenSelections`. The vanilla camo (e.g. M4A1 with `m4_body_co` and
  `m4_body.rvmat`) previously **overwrote the model textures and the weapon body was completely invisible in
  game**. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:122`, `:125`
- **Materials gathered from all pieces, deduplicated.** For a weapon/knife made of several objects or
  materials, materials are taken **from every piece** (before, only the first, so the whole weapon got its
  texture). With several textures **no camo** is used in config (it would overwrite everything with the
  first). **The same material on several pieces is converted only once.** Upstream claims validated on the
  AKS-74: body, wood and magazine each with their own texture. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:125`
- **Accessory classes.** Each is `class <vanilla>; class <cls>: <vanilla> { scope=2; displayName; model;
  <empty hidden arrays>; [hasRailFunctionality=1 if handguard and a light exists];
  [OpticsInfo only when `a.get('sight')` is truthy]; }`. `a['sight']` is set by `make_sight(...)` for an
  optic attachment, and `make_sight` returns `None` when the plan kind is not `'2d'`, so a non-2D optic
  gets no `OpticsInfo` block here. The light keeps the vanilla `hiddenSelections` (its model has no
  camo); the rest empty theirs so textures are not lost. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:818-821`, `:930-949`;
  `dayz_model_tools/modules/optic_sight.py:231-234`
- **Mass defaults.** A template's `mass` is built as `round(sum(geometry.mass),3)` (or `None` when the
  Geometry LOD has no mass); creating the weapon GEOMETRY box uses `template.mass or 4.0`; the
  weapon's own magazine carries `mass=0.43`; each accessory uses
  `ATT_MASS={muzzle:0.35, optic:0.45, buttstock:0.4, handguard:0.3, light:0.15}`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_templates.py:160`; `dayz_model_tools/modules/weapon_fit.py:766`, `:800`, `:827`

## 6. Optics: 3D vs 2D, `OpticsInfo`, FOV and reticles

The add-on treats a separate optic as either a true 3D sight or a **2D ocular overlay** drawn over the screen.
This section recovers the mechanism and the exact values. It is new territory for this skill; the closest
existing notes are the 1.30 pistol/optic material in `dayz-1-30-weapons.md`.

- **Two kinds of optic, as described in the add-on's module header** `[UPSTREAM-CLAIM]` (the header
  states this was checked against the vanilla optics config, the `ItemOptics` script and the author's
  local MLOD conversions; this pack has not repeated that check):
  - `modelOptics="-"` → **3D**: camera at `eyeScope` looking through the model; collimators carry a surface in
    the hidden selection `reddot` and an `opticSightTexture`; ACOG/PSO/PU use transparent lenses with a
    reticle.
  - `useModelOptics=1` → **2D**: on aiming, a small model is drawn full-screen: a frame with the reticle at
    `z=−0.045` and glass out to the edges (about `±3.07 × ±2.30`, `z=−0.028` in the header's rounded
    figures; the generator's own constants are in the `opticview` item below). Upstream lists the 2D
    optics as **Mark4, Hunting, LongRange, Groza, Kazuar, Starlight**.
  `dayz_model_tools/modules/optic_sight.py:3-12`, `:135-141`
- **The 2D ocular is an overlay, not a 3D model** `[UPSTREAM-CLAIM]`. Aiming through a separate optic
  taken from a downloaded (imported) weapon model spawns a **2D ocular**: a small model drawn over the
  screen while aiming, like the vanilla Mark 4 or Hunting. The ocular's **camera sits in front of the
  optic's front lens**, so the optic model does not block the view. Before this fix it aimed "through an
  opaque glass": nothing visible and no crosshair. Mechanical sights (M4 carry handle, BUIS) stay 3D.
  `dayz_model_tools/CHANGELOG.md:4-5`, `:12`
- **Reusable vanilla reticles and magnifications** `[UPSTREAM-CLAIM]`. The default "like vanilla" takes the
  reticle and magnification of the reference vanilla optic (**ACOG 4×, ACOG 6×, PSO-1, PU**, dot collimators,
  holo and Kobra); Mark 4, Hunting and PSO VSS reuse the vanilla ocular directly. The panel offers a reticle
  among (ACOG, PSO, PU, Starlight, Mark 4, Hunting, dot, chevron, holo, ring) and magnification **1× to 12×**.
  `dayz_model_tools/CHANGELOG.md:6`, `:8-9`
- **Exact FOV.** `fov(zoom) = 0.5236 if zoom<=1 else 0.3926/zoom`. When writing config it emits `"@FOV@"`,
  later replaced by `0.5236` or `"0.3926/<zoom>"`. In the add-on's own extracted
  `optics_vanilla.json` (an upstream extraction, not an independent check by this pack), example
  `opticsZoomInit` values include ACOG `"0.3926/4"`, ACOG6 `"0.3926/6.0"`, PU `"0.3926/3.5"`, PSO
  `"0.3926/4*5/4"` and Mark4 `"0.3926/10"`. `[UPSTREAM-CODE]` for the formula;
  `[UPSTREAM-CLAIM]` for the extracted examples.
  `dayz_model_tools/modules/optic_sight.py:58-64`, `:279-292`;
  `dayz_model_tools/resources/optics_vanilla.json:383-385`, `:1316-1318`
- **`OpticsInfo` must be materialised without inheritance.** The code comment states, in translation:
  the parent is only declared in the mod, so binarize rejects `class OpticsInfo: OpticsInfo`. It
  therefore declares the parent class with no inheritance and writes every value inherited from
  `optics_vanilla.json`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/optic_sight.py:264-296`;
  `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:11`
- **2D `OpticsInfo` parameters.** It copies the vanilla `values`, sets
  `memoryPointCamera`/`cameraDir` to `('eyescope2d','cameradir2d')`, `useModelOptics=1`,
  `modelOptics="\<model_path>"`, `opticsDisablePeripherialVision=0.67 if zoom>1 else 0.0`, sets
  `opticsZoomMin/Max/Init="@FOV@"` and **removes** `discretefov, discreteInitIndex, opticSightTexture,
  opticSightMaterial, preloadOpticType`. If `discreteDistance` is missing: zoom>1 → `100…600` in steps of 100;
  zoom≤1 → `25…200` with `[25,50,100,200]`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/optic_sight.py:270-288`
- **2D camera points in front of the front glass.** For a separate optic it generates `eyescope2d` (at
  `x.min()−0.012`) and `cameradir2d` (at `x.min()−0.4`) in the proxy frame. Comment, in translation:
  under the 2D ocular the optic model is still drawn, and the opaque glass of the imported model
  would otherwise block the view (stated as verified in game, upstream). It also generates `eyescope`, `cameradir`,
  `eyeironsights`, `cameradirironsights`, `usti hlavne` (muzzle only) and `beamstart`/`beamend` (light only).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:856-871`;
  `dayz_model_tools/modules/optic_sight.py:265-268`
- **Post-processing by eyepiece type.** `_mask_for` returns fixed triples by kind: **dot** →
  `[0.5,0.5,0.4,0.05]`, `[1,0.15,0,0]`, blur `0.2`; **model** → `[0.5,0.5,0.48,0.1]`,
  `[0.075,0.15,0,0]`, `0.3`; **eyepiece (any other kind)** → `[0.5,0.5,0.375,0.05]`,
  `[0.5,0.15,0,0]`, `0.6`. Only the eyepiece mask coincides with the ACOG entry in the extracted
  JSON; other extracted entries differ (e.g. Hunting and Starlight carry different mask values in
  that file), so the code's fixed triples must not be read as per-optic vanilla values.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/optic_sight.py:256-261`
- **`zoom`/`plan` policy.** `plan()` returns `{'kind':'2d'|'iron', 'reticle', 'zoom', 'image'}` (the
  `iron` result carries only `kind`). AUTO uses the reticle/zoom of the template's vanilla optic; a
  class with no mapped reticle and no custom image stays `iron` — the comment gives mechanical sights
  (carry handle, BUIS) as the reason, in translation: there you aim through a hole in the model and
  an ocular would cover it. `[UPSTREAM-CODE]` `dayz_model_tools/modules/optic_sight.py:117-131`
- **`vanilla_zoom` evaluation.** `_eval_fov` parses chained multiplications/divisions; `vanilla_zoom` is `1.0`
  if `fov≥0.5`, otherwise `round(0.3926/fov,1)`; `is_vanilla_2d` is `modelOptics` other than `''`/`'-'`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/optic_sight.py:94-114`
- **`optics_vanilla.json` schema.** `{class: {'OpticsInfo': node, 'OpticsInfoWeaponOverride': node|null,
  'OpticsModelInfo': node|null, 'model': str, 'hiddenSelections': [str], 'battery': bool}}`. Built by
  parsing the vanilla optics `config.cpp` (on the author's machine) and resolving inheritance with
  `vehicle_templates.resolve`; the packaged JSON is then loaded at runtime, so no vanilla tree is
  needed on another machine. `[UPSTREAM-CODE]` `dayz_model_tools/modules/optic_sight.py:74-91`
  (schema only — Bohemia-derived, not reproduced in full)

**Reticle catalogue (`RETICLES`; key, type, square half, zoom, material)** `[UPSTREAM-CODE]`
(`dayz_model_tools/modules/optic_sight.py:24-53`):

| Key | Label | Type | Half | Zoom | Material |
|---|---|---|---|---|---|
| ACOG | ACOG 4× | eyepiece | 0.34 | 4.0 | nodiffuse |
| ACOG6 | ACOG 6× | eyepiece | 0.34 | 6.0 | nodiffuse |
| PSO1 | PSO-1 4× | eyepiece | 0.34 | 4.0 | nodiffuse |
| PSO11 | PSO-1-1 4× | eyepiece | 0.34 | 4.0 | nodiffuse |
| PU | PU 3.5× | eyepiece | 0.34 | 3.5 | nodiffuse |
| STARLIGHT | Starlight | eyepiece | 0.34 | 4.0 | nodiffuse |
| MARK4 | Mark 4 | model (vanilla) | 0 | 6.5 | — |
| LONGRANGE | Hunting/LongRange | model (vanilla) | 0 | 4.0 | — |
| PSOVSS | PSO VSS | model (vanilla) | 0 | 4.0 | — |
| REDDOT | Red dot | dot | 0.03 | 1.0 | nodiffuse_glowing |
| CHEVRON | Chevron Kobra | dot | 0.05 | 1.0 | nodiffuse_glowing |
| HOLO | Holographic | dot | 0.09 | 1.0 | nodiffuse_glowing |
| DONUT | Ring | dot | 0.07 | 1.0 | nodiffuse |

`VANILLA_RETICLE` maps each vanilla class to its reticle. `[UPSTREAM-CODE]`
`dayz_model_tools/modules/optic_sight.py:24-53`. Literal per-entry assets: MARK4/LONGRANGE/PSOVSS use the
vanilla models `opticview_mark4.p3d`, `opticview_longrange.p3d`, `opticview_pso1_vss.p3d`; STARLIGHT uses
`starlight_scope_reticle_co.paa`; the dot reticles are glowing at half `0.03` (REDDOT), `0.05` (CHEVRON),
`0.09` (HOLO), `0.07` (DONUT).

- **2D `opticview` geometry.** `SCREEN=(3.0714, 2.3039)` (vanilla frame), reticle at `zr=-0.045`, glass at
  `zg=-0.0277`; `EYE_HALF=0.34` (the vanilla ACOG eyepiece image is 0.74 of the screen height). Upstream
  reports verified in game at 1920×1080: with the vanilla frame the scale is equal on both axes, ~1180 px/unit
  at 1080 height; without the frame the small (dot) model stretches to the whole screen, which is why every
  eyepiece carries a glass frame. `[UPSTREAM-CODE]` `dayz_model_tools/modules/optic_sight.py:134-141`, `:154-173`
  (in-game statement is `[UPSTREAM-CLAIM]`)

## 7. Melee weapons

This skill is firearm-centric today. The add-on treats melee as a second entity family with its own config
surface; these are the deltas that matter if a melee branch is ever added here.

- **Melee convention.** The module docstring states, in translation: the hand holds the model at the
  origin, length runs along **+Y** (P3D), and blade/head side is per template. Grip and strikes are
  defined by the class (`AddItemInHandsProfileIK` applies to derived classes too), so a new weapon
  **inherits the template class**. `[UPSTREAM-CODE]` `dayz_model_tools/modules/melee_fit.py:1-5`
- **Melee config uses `CfgVehicles`, not `CfgWeapons`.** `class CfgPatches { class <name> { units[]={"<name>"};
  weapons[]={}; requiredVersion=0.1; requiredAddons[]={"DZ_Data","DZ_Weapons_Melee"}; }; }` and
  `class CfgVehicles { class <base>; class <name>: <base> { scope=2; displayName; descriptionShort; model;
  <hidden>; <damage> }; }`. `model.cfg` declares only `Sections[]={"camo"}` in `CfgModels`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/melee_fit.py:134-179`
- **Melee reach scales with model length.** If `meleerangestart` and `meleerangeend` exist, the end is moved to
  `start + (end−start)*k` with `k = (hi.y−lo.y)/template_cloud_y_len`. `proxy:*` and `view pilot` are filtered
  out of the template memory; `boundingbox_min`/`boundingbox_max` and `ce_center`/`ce_radius` are rewritten for
  the new model. `[UPSTREAM-CODE]` `dayz_model_tools/modules/melee_fit.py:116-126`
- See §3 for the melee template-alignment (24 rotations + ICP) and `MF.suggest` shape scoring.

## 8. Mass, hitpoints and category data

These are reference tables the add-on ships to set QA defaults; the category map is source code and the
hitpoints table is a packaged resource, shown here with a handful of example rows (see `## Not verified`).

- **`weapon_hitpoints.json` — hitpoints per class.** Dictionary `class → hp` (schema only; the file is
  a packaged resource whose provenance is not established here, so only a few single examples are
  shown). It is consumed by `rvmat_builder.vanilla_hitpoints(chain, default)`, which loads the JSON
  once, returns the value of the first class in `chain` present in the file, and otherwise returns
  `default`. Both config emitters pass the template chain with default `100`, and
  `rvmat_builder.damage_system` writes that value as `hitpoints` (emitting nothing when no valid
  rvmat slot exists). `[UPSTREAM-CODE]` `dayz_model_tools/modules/rvmat_builder.py:393-419`;
  `dayz_model_tools/modules/weapon_fit.py:959-960`; `dayz_model_tools/modules/melee_fit.py:139-140`

  | Class | hp |
  |---|---|
  | `AK101` | 300 |
  | `AK_Suppressor` | 4 |
  | `PSO1Optic` | 50 |
  | `UniversalLight` | 70 |
  | `CombatKnife` | 150 |

- **Weapon categories from the vanilla parent chain (`CATEGORIES`).** `category(chain)` iterates the
  `CATEGORIES` tuple in its own order and returns the kind of the first base that appears anywhere
  in the chain — priority is the tuple order, not the position in the chain; otherwise `other`.
  `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_templates.py:12-16`, `:117-120`

  | Base class | Category |
  |---|---|
  | `BoltActionRifle_ExternalMagazine_Base` | `bolt_external` |
  | `BoltActionRifle_InnerMagazine_Base`, `Mosin9130_Base` | `bolt_inner` |
  | `DoubleBarrel_Base` | `double_barrel` |
  | `Shotgun_Base` | `shotgun` |
  | `Pistol_Base` | `pistol` |
  | `NonlethalPistol` | `pistol_nonlethal` |
  | `Archery_Base` | `archery` |
  | `Launcher_Base` | `launcher` |
  | `RifleSingleShot_Base` | `single_shot` |
  | `Rifle_Base` | `rifle` |

  The skill already warns that `BoltActionRifle_Base` and `Pistol_Base` extend `Weapon_Base` directly; this
  map (category → base, by chain) is the other direction and should be checked against vanilla.

## 9. Template library, config parser and surface sampling

The add-on builds its whole alignment/validation logic on a parsed config tree and a per-weapon template JSON.
Both are portable to a headless Python tool (see `## Porting candidates`).

- **`parse_config` — a `config.cpp`/`CfgVehicles` tokenizer.** Tokenises braces and double-quoted
  strings, `class NAME : PARENT {…|;}` and assignments `key[] = …;`, respecting nesting and commas. `_value` converts
  `{…}` to lists, `"…"` to str, numbers (int if no `.`/`e`). `_strip` removes `//`, `/*…*/` and `#` directives.
  `load_configs` walks every `config.cpp` under a folder and treats the header name case-insensitively
  (`CfgWeapons`≡`cfgWeapons`). `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_templates.py:23-97`
- **`resolve` — config inheritance with depth limit 30.** Returns `(values_merged, [name, parent, …])`; merges
  by `_canon` (case-insensitive over `model, scope` + `FIELDS`); cuts at `depth>30`. The resulting chain feeds
  `chain`/`category`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_templates.py:100-114`
- **`surface_samples` — area-weighted sampling, proxies excluded.** Picks **700 points** sampled
  barycentrically from triangles chosen with probability proportional to area (RNG seed **7**), and
  **excludes** faces of `proxy:` selections and faces whose connected component has at most 3
  vertices. Comment, in translation: the AK101 has two triangles over 2 m that would take almost
  all samples by area. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_templates.py:194-228`
- **`model_layout` — reads LODs/memory/sections/proxies/bbox/regions.** Walks the MLOD; classifies LOD by
  `lod_type`; in MEMORY reads selections to points; in RESOLUTION collects sections and proxies (stripping the
  `.NNN` suffix); in the first RESOLUTION computes `regions` (min/max/faces per selection) and `proxy_tris`
  (first triangle of the proxy selection). `front_sight_top` and `barrel_length` as in §2; `mass` is
  `round(sum(geometry.mass),3)` when a Geometry LOD with mass exists, otherwise `None`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_templates.py:128-164`
- **`weapon_templates.json` — per-weapon schema.** **117 keys**. The field names seen across entries
  are `class, chain, category, model, config_file, config{…}, lods, memory, sections, proxies,
  bbox_lod0, front_sight_top, regions, proxy_tris, mass, barrel_length, cloud, magazine_seat{proxy,
  top_centre, min, max}, surface, proxy_items{kind, class, slots}`; the `config{…}` subfields are the
  `FIELDS` names (`weight, itemSize, magazines, chamberableFrom, chamberSize, modes, attachments,
  weaponStateAnim, simpleHiddenSelections, hiddenSelections, hiddenSelectionsTextures,
  PPDOFProperties, recoilModifier, swayModifier, repairableWithKits, repairCosts,
  initSpeedMultiplier, DisplayName, descriptionShort, barrelArmor`, among others in `FIELDS`). Not
  every entry carries every key: `config` is built as `{k: values[k] for k in FIELDS if k in values}`,
  so absent config fields are omitted; `magazine_seat` is set only when a `magazine` proxy and its
  donor model resolve (`_magazine_seat` returns without setting it otherwise); and
  `front_sight_top` / `barrel_length` are set only when the muzzle points they derive from exist.
  List lengths and point counts vary per weapon and are not part of the schema. `[UPSTREAM-CODE]`
  `dayz_model_tools/resources/weapon_templates.json`; field selection in
  `dayz_model_tools/modules/weapon_templates.py:17-19`, `:156-163`, `:179-191`, `:253-255`

  Example values (five single examples; the JSON is Bohemia-derived, see `## Not verified`):

  | Weapon | Field | Value |
  |---|---|---|
  | AK101 | `PPDOFProperties` | `[1,0.5,50,160,4,10]` |
  | AK101 | `swayModifier` | `[2.2,2.2,0.85]` |
  | AK101 | `barrelArmor` | 1.806 |
  | AK74 | `initSpeedMultiplier` | 0.7 |
  | AKM | `barrel_length` | 0.4079 m |

- **What the packaged resource is.** Upstream's changelog names a single JSON,
  `resources/weapon_templates.json`: weapon templates (87 as of 1.23.0) with config parents, LODs, memory
  points, selections, proxies, barrel length, magazines, ammo, modes, state animations; since 1.28.0 it also
  holds surface samples to decide muzzle/up by shape match. `[UPSTREAM-CLAIM]`
  `dayz_model_tools/CHANGELOG.md:189`, `:163-164`

## 10. End-to-end flow (as a checklist)

The four documented steps of a firearm import, useful as an ordering checklist. `[UPSTREAM-CLAIM]`
`dayz_model_tools/docs/en/zbrane.html`, `dayz_model_tools/docs/en/noze.html`:

1. `Import model…` (kind = Firearm).
2. `SUGGEST TEMPLATE` — pick the vanilla by name and shape (AK-47 → AKM).
3. `CREATE WEAPON` — orient, seat the magazine in the magwell, find trigger/bolt/selector, and create LODs,
   memory points, attachment points, the weapon's own magazine and the config.
4. `BUILD MOD`.

## Templates

`[DESIGN]` Firearm `config.cpp` (the f-string result, `{name}`, `{base}`, etc. substituted; the
`CfgMagazines` block is emitted only when a magazine class exists, and a `CfgVehicles` block for
extracted accessories follows it when there are attachments). Citation:
`dayz_model_tools/modules/weapon_fit.py:979-1002`.

```cpp
class CfgPatches
{
	class <name>
	{
		units[] = {<attachments>};
		weapons[] = {"<name>"};
		requiredVersion = 0.1;
		requiredAddons[] = {"DZ_Data","DZ_Weapons_Firearms","DZ_Weapons_Magazines","DZ_Pistols","DZ_Weapons_Muzzles","DZ_Weapons_Optics","DZ_Weapons_Supports","DZ_Weapons_Lights"};
	};
};
class CfgWeapons
{
	class <base>;
	class <name>: <base>
	{
		scope = 2;
		displayName = "<display>";
		descriptionShort = "<display>, sestaveno pluginem DayZ Model Tools z predlohy <base>.";
		model = "\\<game_prefix>\\<name>.p3d";
		attachments[] = {<keep>};
		magazines[] = {<mags>};
		hiddenSelections[] = {"camo"};
		hiddenSelectionsTextures[] = {"<texture>"};
		hiddenSelectionsMaterials[] = {"<rvmat>"};
		<damage>
	};
};
class CfgMagazines
{
	class <mag_parent>;
	class <mag_class>: <mag_parent>
	{
		scope = 2;
		displayName = "<display> zasobnik";
		model = "\\<game_prefix>\\<name>_mag.p3d";
		<hidden>
	};
};
```

The Czech player-facing literals in the block above read, in translation:
`descriptionShort` = "<display>, assembled by the DayZ Model Tools plugin from the <base>
template." and `displayName` = "<display> magazine" (`zasobnik` = magazine).

`[DESIGN]` `model.cfg` of a weapon with a skeleton. Citation: `dayz_model_tools/modules/weapon_fit.py:891-924`.

```cpp
class CfgSkeletons
{
	class <name>_skeleton
	{
		IsDiscrete = 1;
		SkeletonInherit = "";
		SkeletonBones[] =
		{
			"magazine", "",
			"trigger", "",
			/* ... */
		};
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
			"camo",
			"magazine",
			"trigger",
			"zbytek"
		};
	};
	class <name>_mag: Default
	{
		Sections[] = {"camo","magazine"};
	};
	class <att>: Default
	{
		Sections[] = {"camo", "zbytek", "light_body"};
	};
};
```

`[DESIGN]` Melee `config.cpp` (`CfgVehicles`). Citation: `dayz_model_tools/modules/melee_fit.py:141-162`.

```cpp
class CfgPatches
{
	class <name>
	{
		units[] = {"<name>"};
		weapons[] = {};
		requiredVersion = 0.1;
		requiredAddons[] = {"DZ_Data","DZ_Weapons_Melee"};
	};
};
class CfgVehicles
{
	class <base>;
	class <name>: <base>
	{
		scope = 2;
		displayName = "<display>";
		descriptionShort = "<display>, sestaveno pluginem DayZ Model Tools z predlohy <base>.";
		model = "\\<game_prefix>\\<name>.p3d";
		hiddenSelections[] = {"camo"};
		hiddenSelectionsTextures[] = {"<texture>"};
		hiddenSelectionsMaterials[] = {"<rvmat>"};
		<damage>
	};
};
```

The Czech `descriptionShort` literal in the block above reads, in translation: "<display>,
assembled by the DayZ Model Tools plugin from the <base> template."

`[DESIGN]` Generated 2D `OpticsInfo` (values substituted; `@FOV@` → `0.5236` or `"0.3926/<zoom>"`).
Citation: `dayz_model_tools/modules/optic_sight.py:264-296`. The emitter starts from a copy of the
donor's stored `OpticsInfo` values and preserves every donor field it does not overwrite — including
`discreteDistance`, `distanceZoomMin`/`distanceZoomMax`, `discreteDistanceInitIndex`, `opticsFlare`
and `opticsPPEffects` when present. It overwrites the camera points, `useModelOptics`, `modelOptics`,
the zoom/FOV fields and the `PP*` properties, and removes `discretefov`, `discreteInitIndex`,
`opticSightTexture`, `opticSightMaterial` and `preloadOpticType`. Only when `discreteDistance` is
absent does it synthesise distances: 100–600 in steps of 100 for `zoom > 1`, or 25–200 for
`zoom ≤ 1`. The `OpticsInfoWeaponOverride` variant, when the donor has one, re-emits its stored
values unchanged (`dayz_model_tools/modules/optic_sight.py:293-296`).

Two coherent cases must not be mixed. In the `model` case (e.g. `MARK4`, which selects the vanilla
`opticview_mark4.p3d`), `make_sight` sets the view path to that vanilla ocular and creates no
`_view.p3d`; the mask for kind `model` is `{0.5,0.5,0.48,0.1}`, `{0.075,0.15,0,0}`, blur `0.3`. In the
generated case (`eyepiece`, `dot`, or a custom image), `opticview_p3d(...)` creates
`<cls>_view.p3d`, `modelOptics` points to that file, and the mask is the one for that kind:
`eyepiece` → `{0.5,0.5,0.375,0.05}`, `{0.5,0.15,0,0}`, blur `0.6`; `dot` → `{0.5,0.5,0.4,0.05}`,
`{1,0.15,0,0}`, blur `0.2`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/optic_sight.py:36`,
`:235-251`, `:256-261`, `:273-292`

The example below is the generated `eyepiece` case. All distance values in it are fictitious short
placeholders, not donor data; a real donor list is preserved verbatim and is not reproduced here.

```cpp
class OpticsInfo
{
	memoryPointCamera = "eyescope2d";
	cameraDir = "cameradir2d";
	modelOptics = "\\<game_prefix>\\<cls>_view.p3d";
	useModelOptics = 1;
	opticsDisablePeripherialVision = 0.67;
	opticsZoomMin = "@FOV@";
	opticsZoomMax = "@FOV@";
	opticsZoomInit = "@FOV@";
	distanceZoomMin = 100;
	distanceZoomMax = 300;
	discreteDistance[] = {100,200,300};
	discreteDistanceInitIndex = 0;
	PPMaskProperties[] = {0.5,0.5,0.375,0.05};
	PPLensProperties[] = {0.5,0.15,0,0};
	PPBlurProperties = 0.6;
};
```

`[DESIGN]` 2D `opticview` quad, in prose: each quad is emitted in the order top-left, top-right,
bottom-right, bottom-left in its plane; the reticle plane sits at `z = -0.045` and the glass plane
at `z = -0.0277`, with `SCREEN = (3.0714, 2.3039)` and `EYE_HALF = 0.34`. Citation:
`dayz_model_tools/modules/optic_sight.py:144-173`.

## Porting candidates

Algorithms worth lifting into a headless Python script. Each is self-contained enough to test offline.

| Candidate | What it solves | Inputs | Outputs | Dependencies |
|---|---|---|---|---|
| Config parser + resolver (§9) | Read `config.cpp`/`CfgVehicles` without Object Builder; resolve inheritance and category chain. | folder of `config.cpp` | merged values + `[name, parent, …]` chain | none (stdlib); `[UPSTREAM-CODE]` |
| `surface_samples` (§9) | Compare model shape to a vanilla template, ignoring proxies and orphan tris. | MLOD mesh | 700 area-weighted barycentric samples | math (numpy-friendly); `[UPSTREAM-CODE]` |
| `model_layout` extractor (§9) | Turn an MLOD into LODs/memory/sections/proxies/bbox/regions/`front_sight_top`/`barrel_length`/`mass`. | MLOD `.p3d` | template dict | a P3D reader (e.g. `py3d`); `[UPSTREAM-CODE]` |
| Orientation + template fit (§3) | Recover muzzle/up and seat the mesh on a vanilla template for arbitrary import rotations. | mesh + template cloud | rotation + translation (`grip_shift_mm`) | numpy + ICP; `[UPSTREAM-CODE]` |
| Moving-selection classifier (§4) | Decide which mesh region is `bolt`/`magazine`/each accessory by geometry. | mesh regions + template boxes | selection→part map + confidence | none; `[UPSTREAM-CODE]` |
| Weapon LOD/export validator (§1) | Scene validator: report a missing LOD type as an error and missing Memory names / proxy selections as warnings. Export gate: reject only a re-read P3D missing a required LOD type. | scene LODs; P3D (written then re-read) | error/warning list; export error only on a missing LOD type | P3D reader; `[UPSTREAM-CODE]` |
| Optics config generator (§6) | Emit a materialised `OpticsInfo` and compute FOV for 2D/3D optics. | optic model + zoom + reticle | config block + `@FOV@` value | none; `[UPSTREAM-CODE]` |

`bpy` is **not** required by any of these; the two that touch geometry are numpy-portable. The `py3d` reader
is the natural backend for `model_layout` and the validator (see `../../dayz-3d-viewer/SKILL.md`,
`../../dayz-p3d-audit/SKILL.md`).

## Not verified

Everything in this file is unverified by this pack (see the header). Before adopting the highest-value items,
probe these:

- **The LOD chain and `missing_weapon_lods` re-read** (§1): confirm on a debinarized vanilla weapon and on a
  real `binarize` run which LODs are actually mandatory and whether `LANDCONTACT` must be absent on a weapon.
- **The memory-point catalogue and the nine required names** (§1, §2): diff against `akm.p3d` / `ak101.p3d`
  memory LODs. The add-on's validator requires fewer points than its own exporter writes.
- **Axis convention and orientation** (§3): the "74 of 75 weapons" and "14 pistols ≤0.7°" figures are
  `[UPSTREAM-CLAIM]`; they were not reproduced here.
- **The 2D ocular trick** (§6): upstream says "verified in game"; this pack has not confirmed the
  `eyescope2d`/`cameradir2d` placement, the `0.67` peripheral-vision value, or the `SCREEN`/`EYE_HALF`
  numbers in 1.30.
- **FOV and `OpticsInfo` values** (§6): confirm `0.5236` / `0.3926/zoom` and the "binarize rejects
  `class OpticsInfo: OpticsInfo`" restriction against the 1.30 toolchain.
- **Category base names** (§8): check `BoltActionRifle_ExternalMagazine_Base` / `BoltActionRifle_InnerMagazine_Base`
  and the rest against the vanilla `CfgWeapons` tree; the map is only as good as those names.
- **Packaged JSON/P3D provenance** (§2, §6, §9): `resources/weapon_templates.json`,
  `resources/optics_vanilla.json`, `DayzSkeleton.p3d`, `WeaponSpecialLODs.p3d`, `InfectedSpecialLODs.p3d`
  derive from Bohemia assets. Their schemas are described here; their contents are **not** reproduced, and a
  consumer must not treat them as this pack's data. `resources/weapon_hitpoints.json` is a packaged resource
  too; its origin was not established here, and only single example values are shown (§8).
- **Melee** (§7): the add-on's melee branch is new to this skill; validate `CfgVehicles` inheritance and the
  `meleerangeend` rescale against a shipped melee weapon before relying on them.

