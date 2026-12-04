# DayZ Model Tools 1.37.2 harvest for dayz-model-pipeline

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

## Collision, View and Fire geometry generation

- **Mandatory Geometry properties per asset type** `[UPSTREAM-CODE]`: after creating Geometry, `INFECTED` → `class=man`;
  `ANIMAL` → `autocenter=0`; `WEAPON` → `autocenter=0`, `canocclude=0`, `canbeoccluded=1`; anything else →
  `autocenter=0`, `lodnoshadow=1`. A property is only added if it does not already exist (case-insensitive). Citation:
  `dayz_model_tools/modules/dayz_lod_blender.py:83-85`.
- **Geometry templates per asset type** `[UPSTREAM-CODE]`: literal labels — Animal = "collision box + 1a–34a +
  Component01"; Weapon = "Component01, proxies ignored"; Infected = "class=man, 1a–34a / 1c–8c". The `MODEL` mode uses a
  simplified copy; `BOX` uses `box_from_source`. Citations: `dayz_model_tools/modules/dayz_lod_blender.py:70`,
  `dayz_model_tools/modules/dayz_lod_blender.py:72-79`.
- **Fire Geometry uses its own material/rvmat and all faces at index 0** `[UPSTREAM-CODE]`: for `FIRE_GEOMETRY`,
  `selected_fire_rvmat(scene)` is stored in `obj['dayz_fire_rvmat']`, materials are emptied, `selected_fire_material(scene)`
  is added and `polygon.material_index=0` is forced on all faces. Citation:
  `dayz_model_tools/modules/dayz_lod_blender.py:111-114`.
- **`box_mesh_from_points`: a closed AABB of 8 vertices and 6 quads in literal order** `[UPSTREAM-CODE]`: compute per-axis
  min/max and return vertices `(min,min,min),(max,min,min),(max,max,min),(min,max,min),(min,min,max),(max,min,max),
  (max,max,max),(min,max,max)` and faces `(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(4,0,3,7)`. Citations:
  `dayz_model_tools/modules/dayz_lod.py:81`, `dayz_model_tools/modules/dayz_lod.py:83`,
  `dayz_model_tools/modules/dayz_lod.py:84`, `dayz_model_tools/modules/dayz_lod.py:86-93`.
- **Connected-component labelling by edge adjacency + DFS** `[UPSTREAM-CODE]`: `components_from_mesh` builds `adjacency`
  from each pair of vertices of each edge and walks with a stack from every unseen vertex; it returns lists of vertex
  indices per topological component, in pure Python over `mesh.vertices`/`mesh.edges` (no numpy). Citations:
  `dayz_model_tools/modules/dayz_lod.py:59`, `dayz_model_tools/modules/dayz_lod.py:61-78`.
- **Animal Geometry: collision box + `component01` + `1a`..`34a`** `[UPSTREAM-CODE]`: `create_animal_geometry` builds a
  `Geometry [Animal]` LOD (`res=1.0e13`) as a box from the source points, sets `component01=1.0` on all vertices (the
  generated literal is lowercase `component01`; `Component01` is the UI label) and adds
  empty vertex groups `1a`..`34a` (loop `range(1,35)`), plus `component01` in the selection map. Comment: reference
  animal P3Ds use numeric selections `1a..34a` + `Component01`; they are created empty so they can be assigned by hand
  without losing the expected P3D structure. Citations: `dayz_model_tools/addon.py:713-739`; UI
  `dayz_model_tools/modules/ui_panels_blender.py:79-80`, `dayz_model_tools/modules/ui_panels_blender.py:95-99`.
- **Infected selections (UI text)** `[UPSTREAM-CODE]`: in `INFECTED` mode the LOD panel says the collision Geometry comes
  from the infected template: `1a–34a`, `1c–8c`, `component01/03`; Geometry uses `class=man` + infected selections;
  Memory uses axes/points from the template; View/Fire keep `ComponentXX` + body/damage selections. Citations:
  `dayz_model_tools/modules/ui_panels_blender.py:74-77`, `dayz_model_tools/modules/ui_panels_blender.py:90-94`.
- **Choosing the source mesh for Geometry/View/Fire** `[UPSTREAM-CODE]`: `resolve_geometry_source` discards the active
  object if it is already a special LOD other than `RESOLUTION`; it prefers the visual active object, then the
  Resolution LOD with the lowest `dayz_lod_level` and lowest resolution (name as tie-breaker), and finally any non-LOD
  mesh in the scene. Citation: `dayz_model_tools/addon.py:145-177`.
- **Penetration material presets for Fire Geometry** `[UPSTREAM-CODE]`: `FIRE_RVMATS` maps presets to `dz\data\data\penetration\`
  paths; `CUSTOM` uses the chosen Blender material if it has `dayz_rvmat`, otherwise `scene.dayz.penetration_rvmat`.
  Citations: `dayz_model_tools/addon.py:74-81`, `dayz_model_tools/addon.py:205-222`.

| Preset | Path |
|---|---|
| PLASTIC | `dz\data\data\penetration\plastic.rvmat` |
| FABRIC_THIN | `dz\data\data\penetration\fabric_thin.rvmat` |
| WOOD | `dz\data\data\penetration\wood.rvmat` |
| METAL | `dz\data\data\penetration\metal.rvmat` |
| CONCRETE | `dz\data\data\penetration\concrete.rvmat` |
| GLASS | `dz\data\data\penetration\glass.rvmat` |

- **Infected/Animal named selections, quick table** `[UPSTREAM-CODE]`:

| Asset | Selections | Citation |
|---|---|---|
| Animal Geometry | `component01` + `1a`..`34a` (35 groups; `Component01` in UI text only) | `dayz_model_tools/addon.py:713-739` |
| Infected Geometry | `1a–34a`, `1c–8c`, `component01/03` (UI text) | `dayz_model_tools/modules/ui_panels_blender.py:94` |
| Infected View/Fire | `ComponentXX` + body/damage selections | `dayz_model_tools/modules/ui_panels_blender.py:77` |

## Weapons

- **Recommended weapon work order** `[UPSTREAM-CODE]`: the RV Assets UI shows literally "Weapon LOD workflow:
  Geometry → Memory → View → Fire" as the checked order. Citation: `dayz_model_tools/modules/ui_panels_blender.py:133`.
- **The P3D export validates weapons through injected callbacks** `[UPSTREAM-CODE]`: `_build_export_tools` receives,
  besides `read_p3d/write_p3d/lod_type/from_bl/rev/weight_encode/special_res/infer_lod_type`, three
  weapon-validation callbacks resolved from `modules/rv_assets.py`: `has_weapon_marker` (true when any object name
  contains `[weapon]`, case-insensitive), `is_required_weapon_lod` and `missing_weapon_lod_types`. The required list is
  `WEAPON_REQUIRED_LOD_TYPES = ('GEOMETRY','MEMORY','VIEW_GEOMETRY','FIRE_GEOMETRY')`. Citations:
  `dayz_model_tools/addon.py:278-288` (callbacks at 285-287), `dayz_model_tools/modules/rv_assets.py:8`,
  `dayz_model_tools/modules/rv_assets.py:68-80`.
- **Vanilla weapon LOD counts** `[UPSTREAM-CLAIM]`: the upstream `dayz_model_tools/docs/en/predlohy.html` table lists
  vanilla weapons with class, type, parent and **LOD count** (five examples at most are kept here, e.g.
  `M4A1`/`M4A1_Base`/11, `AK74`/`AK74_Base`/10, `Crossbow`/`Crossbow_Base`/9, `CZ75`/`CZ75_Base`/10,
  `Mosin9130`/10), and cars with door counts. It is a reference for imitating a vanilla weapon's LOD count; the full
  table is in the cited document, not reproduced here. Citation: `dayz_model_tools/docs/en/predlohy.html`.
- **Weapon accessory reference classes** `[UPSTREAM-CLAIM]`: suppressor `M4_Suppressor`, optic `ACOGOptic`, stock
  `M4_OEBttstck`, handguard `M4_PlasticHndgrd`, light `UniversalLight`; each with its memory (e.g. suppressor → muzzle,
  optic → optic eye, light → beam). Citation: `dayz_model_tools/CHANGELOG.md:120`.

| Part | Inherited class | Associated Memory (per text) |
|---|---|---|
| Suppressor | `M4_Suppressor` | barrel muzzle |
| Optic | `ACOGOptic` | optic eye |
| Stock | `M4_OEBttstck` | — |
| Handguard | `M4_PlasticHndgrd` | — |
| Light | `UniversalLight` | light beam |
| Magazine | (vanilla magazine class) | — |

- **Vanilla reticles and magnifications** `[UPSTREAM-CLAIM]`: ACOG 4× and 6×; PSO-1 own reticle; PU own reticle;
  Mark 4 / Hunting / PSO VSS direct vanilla eyepiece; red dots point; holo holo; Kobra own; Starlight available in the
  reticle list; manual magnification 1×–12×. Citation: `dayz_model_tools/CHANGELOG.md:6`, `dayz_model_tools/CHANGELOG.md:8-9`.

| Reference | Reticle / magnification |
|---|---|
| ACOG | 4× and 6× |
| PSO-1 | own |
| PU | own |
| Mark 4 / Hunting / PSO VSS | direct vanilla eyepiece |
| Red dots | point |
| Holo | holo |
| Kobra | own |
| Starlight | in the reticle list |
| Manual magnification | 1×–12× |

*Weapon LOD ratios, box-LOD resolutions, melee LOD derivation, bounds excluding proxies and the weapon memory catalogue
are in the "LOD inventory", "Memory points" and "Writing the P3D" sections of the first file.*

## Clothing

- **Weight cleanup and statistics (max 4 influences)** `[UPSTREAM-CODE]`: `_cleanup_weights` restricts itself to
  DayZ bone groups only when the caller passes `weight_names`: it builds
  `names={n.lower() for n in (weight_names or [])}` and keeps a group when `not names or g.name.lower() in names`,
  so with no list (or an empty one) every vertex group is treated as a weight group and cleaned. When a list is
  passed, only the named groups enter the per-vertex plan `(removed, normalized)` from `normalized_weight_plan` in
  `modules/clothing.py` (present in this tree) and have their weights rewritten; the protection of technical named
  selections therefore depends on the caller supplying the bone list. `_weight_stats` applies the same
  `not names or ... in names` filter when counting unweighted vertices and vertices with >4 influences. Scene
  defaults are `clothing_weight_clean=0.005` and `clothing_max_influences=4`. Citations:
  `dayz_model_tools/addon.py:3462-3489`, `dayz_model_tools/__init__.py:265-266`,
  `dayz_model_tools/modules/clothing.py:18-39`.
- **DayZ rig paths and hidden preview bones** `[UPSTREAM-CODE]`: expected local XOB player rig paths are
  `P:\DZ\characters\bodies\player_testing.xob` and `P:\DZ\characters\bodies\player_f_testing.xob`; armature names
  `DayZ_Player_Rig_XOB` / `DayZ_Player_Weight_Armature`. Bones hidden by default in preview (feet/legs): `leftfoot,
  lefthipextra, leftkneeextra, leftleg, leftlegroll, lefttoebase, leftupleg, leftuplegroll` (and the `right*` equivalents).
  Citation: `dayz_model_tools/addon.py:3165-3174`.
- **Clothing region groups by garment type** `[UPSTREAM-CODE]`: `CLOTHING_REGION_GROUPS` lists the relevant DayZ bones per
  garment type; used to limit the fit and the bone view. Citation: `dayz_model_tools/addon.py:49-59`,
  `dayz_model_tools/addon.py:1142-1150`, `dayz_model_tools/addon.py:3188-3193`.

| Type | Bones included |
|---|---|
| JACKET | spine, spine1-3, neck, left/rightshoulder, arm, armroll, forearm, forearmroll |
| SHIRT | spine, spine1-3, neck, left/rightshoulder, arm, forearm |
| VEST | pelvis, spine, spine1-3, neck, left/rightshoulder |
| PANTS | pelvis, left/rightupleg, uplegroll, kneeextra, leg, legroll, foot, toebase |
| BOOTS | left/rightleg, foot, toebase |
| GLOVES | left/rightforearm, forearmroll, hand, wristextra |
| BACKPACK | pelvis, spine, spine1-3, neck, left/rightshoulder |
| HEADGEAR | head, neck, neck1 |
| MASK | head, neck, neck1 |

- **A DayZ P3D carries no Blender Armature** `[UPSTREAM-CODE]`: the comment in `_create_dayz_weight_armature` says the
  DayZ P3D carries weights/bone names, **not** a Blender Armature object; the armature is built from the centres of the
  weight groups as a preview/bind aid, and P3D export still uses named selections, not the Blender bone datablock.
  Citation: `dayz_model_tools/addon.py:3272-3280`.
- **Weight transfer with `DATA_TRANSFER` and bone-name canonicalisation** `[UPSTREAM-CODE]`:
  `_transfer_vertex_weights` creates a `DATA_TRANSFER` modifier with `data_types_verts={'VGROUP_WEIGHTS'}`,
  `vert_mapping='POLYINTERP_NEAREST'`, `layers_vgroup_select_src='ALL'`, `layers_vgroup_select_dst='NAME'`; then
  `_canonicalize_weight_group_names_for_armature` renames groups to the exact XOB bone name (e.g. `leftupleg` →
  `LeftUpLeg`) because the Armature modifier requires exact matches; if the destination exists, weights are merged.
  Citations: `dayz_model_tools/addon.py:3439-3460`, `dayz_model_tools/addon.py:3129-3156`.
- **`_bind_dayz_armature`: linear skinning, no Preserve Volume, with `matrix_parent_inverse`** `[UPSTREAM-CODE]`: the final
  armature removes ARMATURE modifiers from any other armature, creates/uses the DayZ one, forces
  `use_deform_preserve_volume=False` (comment: DayZ runtime uses classic linear skinning; Preserve Volume only belongs to
  the temporary Auto Fit rig) and parents the mesh setting `matrix_parent_inverse = armature.matrix_world.inverted_safe()`
  and restoring `matrix_world` so it does not "jump". Citation: `dayz_model_tools/addon.py:3412-3437`.
- **Clothing fit: uniform scale with 82 % height weight + 18 % secondary** `[UPSTREAM-CODE]`: for
  `JACKET/SHIRT/VEST/BACKPACK/PANTS` the uniform factor is `rz*0.82 + secondary*0.18` (height dominant, the other
  dimension only corrects), with `secondary` = whichever of `rx,ry` is closest to 1 in log;
  `factor=(1-strength + uniform*strength)*margin`. For the rest it uses the median of the three ratios. Then it centres X/Y
  and aligns Z by type (torso/backpack/pants/headgear/mask by top edge, boots by bottom edge). Citation:
  `dayz_model_tools/addon.py:1213-1261` (ratio 1231-1239; Z 1247-1258).
- **Destructive Auto Fit vs non-destructive preview** `[UPSTREAM-CODE]`: the default
  `clothing_sleeve_non_destructive_preview=True` uses a temporary Armature modifier (preview); the destructive mode
  (`SAFE_CHAIN`, default in the enum) applies an explicit vertex warp (`_fit_arm_pose_v3`), and `VOLUME_RIG` uses the
  temporary Preserve Volume rig. There is coordinate backup/restore (`_save_sleeve_fit_backup`/`_restore_sleeve_fit_backup`)
  and a maximum displacement limit (`AUTOFIT_MAX_VERTEX_STEP=1.25` arm lengths) that reverts if exceeded. Citations:
  `dayz_model_tools/addon.py:2949-2970`, `dayz_model_tools/addon.py:2958-2965`, `dayz_model_tools/addon.py:2779-2785`,
  `dayz_model_tools/addon.py:2344-2348`.
- **Sleeve helper markers: literal Czech names** `[UPSTREAM-CODE]`: manual markers `DZ_SRC_L_RAMENO/LOKET/ZAPESTI` and
  `DZ_SRC_R_...` (shoulder/elbow/wrist), groups `DAYZ_SLEEVE_L/R`, helpers `DZ_AUTO_RUKAV_LEVY/PRAVY`, collections
  `DayZ Sleeve Markery`, `DayZ Sleeve Pomocne Zony`, `DayZ Sleeve Fit Backup`. Citations:
  `dayz_model_tools/addon.py:1591-1595`, `dayz_model_tools/addon.py:1647`, `dayz_model_tools/addon.py:2348`.
- **Sleeve selection by boundary loops + geodesic (Dijkstra) and corridor** `[UPSTREAM-CODE]`: the algorithm finds the
  cuff as a small lateral boundary loop near the DayZ wrist, computes geodesic distance along edges from that loop
  (Dijkstra with heapq), and grows only across the connected component touching the cuff, with lateral/radial gates. If
  there is no loop, it uses a proximity corridor to the shoulder-elbow-wrist polyline, seeded at the wrist and restricted
  to the connected component. Citations: `dayz_model_tools/addon.py:1288-1327`, `dayz_model_tools/addon.py:1330-1354`,
  `dayz_model_tools/addon.py:1807-1869`, `dayz_model_tools/addon.py:1871-1991`.
- **`mesh_closed_info`/`_weight_stats` as the clothing validation base** `[UPSTREAM-CODE]`: besides the closed-mesh and
  influence checks above, `_weight_stats` returns `(total, unweighted, over, max_influences)` and the UI/validator use
  it to decide whether a clothing mesh is ready. `_remove_foreign_deform_groups` deletes vertex groups that look like
  another rig's bones, keeping non-bone selections as `hiddenSelection`. Citations: `dayz_model_tools/addon.py:3379-3399`,
  `dayz_model_tools/addon.py:3481-3489`.
- **Clothing preset: slot, forced `requiredAddons` and `Clothing` fields** `[UPSTREAM-CODE]`: `clothing_preset` maps
  JACKET/SHIRT → `Body` + `DZ_Characters_Tops`, VEST → `Vest` + `DZ_Characters_Vests`, PANTS → `Legs` +
  `DZ_Characters_Pants`, BOOTS → `Feet` + `DZ_Characters_Footwear`, GLOVES → `Gloves` + `DZ_Characters_Gloves`
  (in `addon.py:877-882`; the `modules/config_generator.py:42-47` copy maps GLOVES to `DZ_Characters_Footwear`). It
  forces `DZ_Data`, `DZ_Characters` and the preset addon in `requiredAddons`. The config emits `inventorySlot[]`,
  `simulation="clothing"`, `itemInfo[]={"Clothing",slot}`, `itemSize`, `itemsCargoSize`, `weight`, `quickBarBonus`,
  `absorbency`, `heatIsolation`, `visibilityModifier`, `repairableWithKits[]={2}`, `repairCosts[]={10}`,
  `hiddenSelections[]`, `class ClothingTypes { male/female = worn }` and `DamageSystem`; base `scope=0` + variant
  `scope=2`. The default "worn" model derives from the ground one by changing `_g.p3d`→`.p3d`. Citations:
  `dayz_model_tools/modules/config_generator.py:42-47`, `dayz_model_tools/modules/config_generator.py:92-108`.
- **Clothing skeleton: 44 bones with literal hierarchy** `[UPSTREAM-CODE]`: `DAYZ_CLOTHING_SKELETON` lists
  `(bone, parent)` pairs of the DayZ human skeleton — `pelvis→spine→spine1..3→neck→neck1→head`, arms
  (`leftshoulder→leftarm→leftarmextra/leftarmroll→...→lefthand`), legs (`leftupleg→leftkneeextra/leftleg→leftlegroll→
  leftfoot→lefttoebase`), etc. It is emitted in `CfgSkeletons/DayzTemporarySkeleton` with `isDiscrete=0`. The full
  literal hierarchy is in the `DayzTemporarySkeleton` template below. Citations:
  `dayz_model_tools/modules/config_generator.py:13-19`, `dayz_model_tools/modules/config_generator.py:50-59`.
- **Rig path table** `[UPSTREAM-CODE]`:

| Element | Value |
|---|---|
| Player rig XOB (M) | `P:\DZ\characters\bodies\player_testing.xob` |
| Player rig XOB (F) | `P:\DZ\characters\bodies\player_f_testing.xob` |
| Armature XOB | `DayZ_Player_Rig_XOB` |
| Generated armature | `DayZ_Player_Weight_Armature` |
| Hidden preview bones (left) | leftfoot, lefthipextra, leftkneeextra, leftleg, leftlegroll, lefttoebase, leftupleg, leftuplegroll |
| Hidden preview bones (right) | rightfoot, righthipextra, rightkneeextra, rightleg, rightlegroll, righttoebase, rightupleg, rightuplegroll |

## Buildings, doors and ladders

- **Marking doors by hand: 1/-1/0 in an INT layer per face or per-object property** `[UPSTREAM-CODE]`: in Edit Mode it
  writes `DOOR_ATTR` (face INT layer) with `value` 1 (is a door), -1 (is not a door) or 0 (clear); in Object Mode it
  writes `o[DOOR_ATTR]` for 1/-1 and deletes the property (and any face attribute) for 0. If there is no selection it
  warns. The building check only searches doors by name/type when none are marked by hand. Citations:
  `dayz_model_tools/modules/model_check.py:178`, `dayz_model_tools/modules/model_check.py:182`,
  `dayz_model_tools/modules/model_check.py:184`, `dayz_model_tools/modules/model_check.py:189`,
  `dayz_model_tools/modules/model_check.py:191`, `dayz_model_tools/modules/model_check.py:197`,
  `dayz_model_tools/modules/model_check.py:202`, `dayz_model_tools/docs/en/kontrola.html`.
- **Building: `class=house` mandatory on Geometry** `[UPSTREAM-CODE]`: for `BUILDING`, `BUILDING_DOORS`,
  `LADDER_BUILDING`, require a `class=house` property (case-insensitive) on Geometry; otherwise `✗`. Citation:
  `dayz_model_tools/modules/validation.py:40-42`.
- **BUILDING_DOORS: each animation needs its selection in Geometry, View and Fire** `[UPSTREAM-CODE]`: for each
  animation, Geometry requires `animation.selection`; View Geometry and Fire Geometry require
  `animation.source or animation.selection`; `✗` if missing in any. Citation:
  `dayz_model_tools/modules/validation.py:43-46`.
- **LADDER_BUILDING: literal catalogue of 10 `ladder<N>_*` memory points + View selection** `[UPSTREAM-CODE]`: with
  `base=f'ladder{scene.dayz.ladder_index}'`, Memory requires `{base}_bottom_front`, `_middle_left`, `_middle_right`,
  `_top_front`, `_top_left`, `_top_right`, `base`, `{base}_dir`, `{base}_con`, `{base}_con_dir`; and View Geometry requires
  selection `base`. Citation: `dayz_model_tools/modules/validation.py:47-52`.
- **Check-model documentation confirms the flow and warnings** `[UPSTREAM-CLAIM]`: "The CHECK MODEL button … creates
  nothing – it only shows what the plugin found and highlights the found parts in colour"; buildings: size, how many
  buildings, door sizes, glass, unit/size warnings; vehicle: 4 wheels with diameter and roundness, steering wheel, seats,
  lights, doors, hood, trunk; weapon: template, length, magazine, accessories. When a door is marked by hand "no others
  are searched for", and it warns if the panel is not vertical or covers almost the whole building. Citation:
  `dayz_model_tools/docs/en/kontrola.html`.
- **Ladder selection names (Memory + View Geometry)** `[UPSTREAM-CODE]`: the `dayz.prepare_asset` operation
  (`DAYZ_OT_prepare_asset`) prepares the ladder groups for `LADDER_BUILDING`: it calls
  `ensure_named_group(view, base)` for the `ladderN` selection in View Geometry and
  `ensure_named_group(mem, name)` for each Memory name (`ladderN_bottom_front`, `ladderN_middle_left`,
  `ladderN_middle_right`, `ladderN_top_front`, `ladderN_top_left`, `ladderN_top_right`, `ladderN`, `ladderN_dir`,
  `ladderN_con`, `ladderN_con_dir`), and adds `class=house` to Geometry when missing. The operation only creates
  the named groups; the **position** of those memory points must be placed by hand. Citations:
  `dayz_model_tools/modules/asset_workflow_blender.py:46-48`,
  `dayz_model_tools/modules/asset_workflow_blender.py:77-86`, `dayz_model_tools/README.md:27`.
- **Door/ladder selections are only names; the validator checks existence and axis point count** `[UPSTREAM-CLAIM]`: the
  empty selections created for doors/ladders are **only names**; the plugin cannot guess which vertices are the door or
  where to put the axis/ladder points without user intervention. Hence the validator checks their **existence** and, for
  axes, the **number of points**. Citation: `dayz_model_tools/README.md:42`.
- **`LADDER_BUILDING` asset type** `[UPSTREAM-CODE]`: the asset-type enum includes `LADDER_BUILDING` ("Budova se
  žebříkem" = building with a ladder), described as "Budova s ladder Memory/View selectiony" (building with ladder
  Memory/View selections). It exposes `ladder_index: IntProperty` with `min=1, max=99`; the UI shows it only when
  `asset_type=='LADDER_BUILDING'`. Citations: `dayz_model_tools/__init__.py:100-115` (entry 108),
  `dayz_model_tools/__init__.py:131`, `dayz_model_tools/modules/ui_panels_blender.py:200`.
- **Voxelised collision at 10 cm (20 cm if large)** `[UPSTREAM-CODE]`: fills the voxels occupied by the faces (triangle
  sampling at step `h/2`), and `_fill_gaps` seals gaps up to 3 voxels **only within one component**, so a two-face wall is
  solid without joining bars or crossbeams. Voxel size `0.1` m, raised to `0.2` when the mesh size is `>= 40` m
  (`h=voxel if size.max()<40 else 0.2`), and re-run at `0.2` only if it yields >1500 boxes and `h<0.2`. Citations:
  `dayz_model_tools/modules/building_fit.py:261-297`, `dayz_model_tools/modules/building_fit.py:523-527`.
- **Greedy collision boxes and walkable-step filter** `[UPSTREAM-CODE]`: `greedy_boxes` merges occupied voxels first in X,
  then Z, then Y, returning inclusive boxes. When building `GEOMETRY`, "walkable" boxes are excluded: height ≤0.45 m and
  minimum footprint ≥0.2 m (steps, thresholds, low boards) so collision does not block a character climbing via Roadway;
  the comment says vanilla does not have them either. Citations:
  `dayz_model_tools/modules/building_fit.py:300-314`, `dayz_model_tools/modules/building_fit.py:556-560`.
- **Roadway: walkable floor = top face of a voxel with 1.8 m free above** `[UPSTREAM-CODE]`: `CLEARANCE=1.8`;
  `roadway()` takes the top faces of occupied voxels with `ceil(1.8/h)` free voxels above, groups them into greedy
  rectangles per Y layer, discards areas <0.04 m² and picks the surface texture by the closest material (`ROAD`). Faces
  are emitted with UV 0..1 (comment: Roadway needs UV, it is MLOD) at resolution `3.0e15`. Citations:
  `dayz_model_tools/modules/building_fit.py:21`, `dayz_model_tools/modules/building_fit.py:360-389`,
  `dayz_model_tools/modules/building_fit.py:425-442`.
- **Stair detection to turn steps into a Roadway ramp** `[UPSTREAM-CODE]`: chains small rectangles (<2.5 m²) whose
  edges are within `h*1.5` of each other horizontally (the `touch` test allows that separation, not only literal
  contact) and where each step rises strictly between 0.08 and 0.36 m above the previous (`0.08 < d < 0.36`);
  requires a chain of ≥3 steps and generates a ramp from the low edge to the high one, textured
  `concrete_stairs_int`. Citations: `dayz_model_tools/modules/building_fit.py:388`,
  `dayz_model_tools/modules/building_fit.py:392-422`.
- **Material → floor surface and material → penetration rvmat** `[UPSTREAM-CODE]`: `ROAD`: wood/parquet/floor →
  `wood_parquet_int`, carpet → `textile_carpet_int`, tile/roof → `ceramic_tiles_roof_ext`, stone → `stone_ext`,
  metal/iron → `metal_thin_ext`; default `concrete_ext`. Final texture `dz\surfaces\data\roadway\<surf>.paa`. `FIRE`:
  wood/plank/door → `wood`, brick → `bricks`, metal → `metalplate`, iron/steel → `iron`, glass → `glass_house`,
  cloth/fabric → `cloth`; default `concrete`; rvmat `dz\data\data\penetration\<key>.rvmat`. Citations:
  `dayz_model_tools/modules/building_fit.py:22-24`, `dayz_model_tools/modules/building_fit.py:539-542`,
  `dayz_model_tools/modules/building_fit.py:430`.
- **Documented building flow and limitations** `[UPSTREAM-CLAIM]`: import → CHECK MODEL (doors in red) → fill folder/names
  → CREATE BUILDING → BUILD MOD. After creation, Blender shows only LOD1; the other LODs, collision and Roadway are hidden
  in the same place (enable with the Outliner eye). "A house without an interior (only an outer box) will have no floors or
  rooms inside" — a direct consequence of the Roadway algorithm. Citation: `dayz_model_tools/docs/en/budovy.html`.
- **Building collision from 10 cm voxels merged into boxes** `[UPSTREAM-CLAIM]`: **Geometry, View and Fire Geometry** are
  generated from **10 cm voxels merged into boxes** (like vanilla). Gaps are filled **only within one mesh piece**, so
  **windows with rubble/broken glass stay open**. Citation: `dayz_model_tools/CHANGELOG.md:169`.
- **Stairs and low plates ≤45 cm do not collide; you climb by Roadway** `[UPSTREAM-CLAIM]`: **stairs and low plates up to
  45 cm do not enter collision**; movement is via **Roadway**. Citation: `dayz_model_tools/CHANGELOG.md:169`.
- **Roadway from faces with 1.8 m free above** `[UPSTREAM-CLAIM]`: Roadway is built from the **faces with 1.8 m free space
  above**, textured by material surface and with **stairs as a ramp**. Citation: `dayz_model_tools/CHANGELOG.md:170`.
- **Door names as whole words, with an exclusion list** `[UPSTREAM-CLAIM]`: the name is taken as a **whole word**: `Door`,
  `door_01`, `DoorLeft`, `dveře`, `Tür`, `porte`, `gate`. **Not doors**: `Outdoor_Wall`, `Indoor`, `Doorway`, nor the
  frame (`DoorFrame`, `frame`, `jamb`, `trim`); before this an entire wall or even the frame would open. Citation:
  `dayz_model_tools/CHANGELOG.md:106`.
- **A door is only its faces; separate from the wall; one leaf per hinge** `[UPSTREAM-CLAIM]`: only the **door's faces**
  are the door, not the whole connected mesh piece: a door **welded to the wall is separated from it**. An object or
  material with **several leaves** (double door, all doors in one object) is **split into leaves**, each with its **own
  hinge**. **Handles and hinges within ≤30 cm** are added to the leaf; **small cabinet doors stay fixed**. **Glass inside
  the leaf rotates with the door.** Citation: `dayz_model_tools/CHANGELOG.md:107`.
- **Unnamed door: thin vertical plate 1.6–2.8 × 0.5–2.0 m, ≤20 cm** `[UPSTREAM-CLAIM]`: without names a door is recognised
  by shape: **thin vertical plate 1.6–2.8 × 0.5–2.0 m, thickness up to 20 cm, even if made of several planks**. Citation:
  `dayz_model_tools/CHANGELOG.md:108`.
- **Doors marked by hand, warning if they cover >50 % of the building** `[UPSTREAM-CLAIM]`: in Edit Mode objects or faces
  can be marked **"Mark as door / Not a door / Remove mark"**; the plugin makes leaves, hinge, animation, Geometry and
  Memory **only** from what is marked (manual marking **does not search other doors**; "not a door" excludes that part of
  the automatic result). If the marked doors cover **more than half the building** (e.g. the whole building was marked),
  the check and the build result **warn prominently**. Citations: `dayz_model_tools/CHANGELOG.md:97`,
  `dayz_model_tools/CHANGELOG.md:92`.
- **File with several buildings: split by touching groups** `[UPSTREAM-CLAIM]`: a file with **several buildings** (variants,
  clean and destroyed version, sample scene) is **split into groups of objects that touch**. It uses the building chosen
  in the Model field and, if only a small piece is selected, **the larger building**; before this all were merged into one
  and Geometry/Roadway/centre crossed both. Citation: `dayz_model_tools/CHANGELOG.md:117`.
- **P3D centred with walls on the axes, but the LODs return to their place in Blender** `[UPSTREAM-CLAIM]`: the **saved
  P3D is centred with the walls along the axes** (as DayZ needs), but in Blender the **Geometry, Roadway, View/Fire and
  LODs return to the source model's position** (before they appeared centred at the origin and, with an offset/rotated
  house, ended up beside it). Validated with a house offset 12×8 m and rotated 30°. After creating the building, Blender
  shows **only LOD1**; the others stay hidden in the same place (enable in the Outliner). Citations:
  `dayz_model_tools/CHANGELOG.md:114`, `dayz_model_tools/CHANGELOG.md:103`.
- **Material maps for Roadway and Fire** `[UPSTREAM-CLAIM]`:

| Word in material | Roadway surface | Penetration rvmat |
|---|---|---|
| wood / parquet / floor | wood_parquet_int | wood |
| carpet | textile_carpet_int | concrete (default; `carpet` is not a FIRE key) |
| tile / roof | ceramic_tiles_roof_ext | concrete (default; neither is a FIRE key) |
| stone | stone_ext | (concrete by default) |
| metal / iron | metal_thin_ext | metalplate / iron |
| plank / door | – | wood |
| brick | – | bricks |
| steel | – | iron |
| glass | – | glass_house |
| fabric | – | cloth |
| (default) | concrete_ext | concrete |

  Citation: `dayz_model_tools/modules/building_fit.py:22-24`, `dayz_model_tools/modules/building_fit.py:430`,
  `dayz_model_tools/modules/building_fit.py:539-542`.
- **Door detection thresholds** `[UPSTREAM-CODE]`:

| Rule | Literal value |
|---|---|
| maximum leaf thickness | `< 0.2 m` |
| leaf height (shape) | `1.6 < dy < 2.8` |
| leaf width (shape) | `0.5 < w < 2.0` |
| candidate thin component | `min(dx,dz)<0.2`, `dy<2.8`, `max(dx,dz)<2.0` |
| contact join (components) | gap `0.01 m` |
| contact join (leaves) | gap `0.02 m` |
| "tall" piece for several leaves | `dy ≥ 1.2 m` |
| wide group to split leaves | `max(dx,dz) > 2.0 m` |
| group accepted as a door | `dy < 3.2` and `max(dx,dz) < 2.6` |
| small piece (manual mark) | `max(side) < 0.3 m` |
| warning `door_share` | `> 0.5` |
| hinge/action | action at `lo.y + 1.0 m`; rotation ±90° = ±1.5707964 |

  Citation: `dayz_model_tools/modules/building_fit.py:111-127`, `dayz_model_tools/modules/building_fit.py:168-170`,
  `dayz_model_tools/modules/building_fit.py:213-243`.
- **Door words and exclusions** `[UPSTREAM-CLAIM]`:

| Accepted as a door | Rejected / not a door |
|---|---|
| `Door`, `door_01`, `DoorLeft`, `dveře`, `Tür`, `porte`, `gate` | `Outdoor_Wall`, `Indoor`, `Doorway`, `DoorFrame`, `frame`, `jamb`, `trim` |

  Citation: `dayz_model_tools/CHANGELOG.md:106`.

## Items, containers, inventory and economy

- **Inventory-size calibration: 0.09 m per cell and 1.9 l per slot** `[UPSTREAM-CODE]`: `CELL = 0.09` m per inventory
  cell, `LITRES_PER_SLOT = 1.9`. `item_size` takes the two larger sides, `ceil(side/0.09 - 1e-6)` clamped to 1..10,
  smaller first (width×height). Docstring calibrates against vanilla: `BoxCereal 0.21x0.32x0.07` → itemSize 3x3, `WaterBottle` →
  1x3, `Bandage`/`Painkillers` → 1x2, `Protector_Case` → 3x4, `wooden_case 0.43x0.26x0.80` cargo 10x5,
  `sea_chest 0.43x0.50x0.89` cargo 10x10. Citations: `dayz_model_tools/modules/item_fit.py:6-8`,
  `dayz_model_tools/modules/item_fit.py:39-40`, `dayz_model_tools/modules/item_fit.py:50-54`.
- **Container cargo: `flat` inherits the itemSize; the rest derives from volume** `[UPSTREAM-CODE]`: `MAX_CARGO_W=10`,
  `MAX_CARGO_H=100` (comment: DayZ shows at most 10 columns; vanilla reaches 10 wide). If `cargo='flat'` (case) the cargo
  equals the item size; otherwise `n = round(volume_m³*1000/1.9)` slots clamped to 1..1000, width=min(10,n),
  height=ceil(n/width), with a manual width or height override (both given wins over the automatic size). Example:
  CRATE 88 l → 46 slots (vanilla 50), SeaChest 191 l → 100 (vanilla 100).
  Citations: `dayz_model_tools/modules/item_fit.py:40`, `dayz_model_tools/modules/item_fit.py:57-80`.
- **Item model scale validation** `[UPSTREAM-CODE]`: `check_size` is an `if/elif` chain: it warns if the largest side
  <0.01 m (possible unit error), else if a non-container measures >1.5 m, else if it exceeds 12 m; messages go to
  `log['warnings']`. Citation: `dayz_model_tools/modules/item_fit.py:214-223`.
- **Item grip fit against vanilla references** `[UPSTREAM-CODE]` algorithm / `[INFERRED]` portability: loads
  `resources/item_grips.json`. In automatic mode the candidate names come from `grip_names(kind)`, which restricts
  them by behaviour group (`FOOD`/`DRINK`/`BANDAGE`/`PILLS`/`CASE`; `GENERIC` may use any because "it has no
  actions"). Inside `fit_grip` a forced name that is present in the library is used as the sole candidate regardless
  of group (`names = [forced] if forced in lib else grip_names(kind)`); through the UI that case does not arise,
  because the UI first validates the chosen grip against `grip_names(kind)` and falls back to `AUTO` when it is not
  allowed for the kind. For each candidate it tries **24 rotations**, centres the point cloud and measures a mean
  bidirectional surface-to-surface distance; it keeps candidates with score `<= low*1.05 + 1e-4`, picks the template
  with the lowest score among them, and within that template the rotation with the largest trace (closest to
  identity, so a symmetric can does not end upside down); it then refines translation for up to 12 iterations until
  the step is <2e-4. The sampler is asked for 240 surface points (`surface_points(P, F, 240)`); if sampling raises,
  the fallback `P[:: max(1, len(P) // 240)]` strides the raw vertices and can yield more than 240 points (for
  example all 300 vertices of a 300-vertex mesh, where the stride is 1). Inputs: points `P` (P3D) and triangles;
  output: template name, transform P→P′ and error in metres. It depends on `numpy` plus two add-on modules
  (`weapon_fit.surface_points`, `melee_fit._rotations`, both present in this tree). Citations:
  `dayz_model_tools/modules/item_fit.py:87-88`, `dayz_model_tools/modules/item_fit.py:92-101`,
  `dayz_model_tools/modules/item_fit.py:116-149`, `dayz_model_tools/modules/item_ui.py:103-106`.
- **Item `config.cpp` fields** `[UPSTREAM-CODE]`: `scope=2`, `displayName`, `descriptionShort`, `model`,
  `itemSize[]={w,h}`, `weight` (only if computed), `rotationFlags=17` for GENERIC, `hiddenSelections[]={"camo"}` +
  textures/materials (or empty arrays if several textures), `itemsCargoSize[]` flat or a block
  `class Cargo { itemsCargoSize; openable=0; allowOwnedCargoManipulation=1; }`, and `class DamageSystem/GlobalHealth/Health`
  with `hitpoints` 600 (container) or 100 and `healthLevels[]` from `rvmat_builder.health_levels(slots)` (the repeated
  single-rvmat 5-level form is only the fallback when that returns empty). Citations:
  `dayz_model_tools/modules/item_fit.py:313-360` (`rotationFlags` 322; hiddenSelections 323-328; cargo 329-334; health
  337-340).
- **Automatic weight only for GENERIC (litres×120, bounded 10..5000 g)** `[UPSTREAM-CODE]`: `_weight_g`: if a manual weight
  >0 is passed it is used; for `GENERIC` it computes `litres*120`, bounded to [10, 5000]; for the rest it returns `None`
  (inherits the vanilla class weight). Citation: `dayz_model_tools/modules/item_fit.py:304-310`.
- **`types.xml`: nominal, lifetime, flags, category and `usage` per type** `[UPSTREAM-CODE]`: `types_entry` generates
  `<type name>`, `nominal` (4 container / 10 item if unset), `lifetime` 3888000 s (container) or 14400 s (item),
  `restock=0`, `min=max(1,nominal//2)`, `quantmin/quantmax=-1`, `cost=100`, `flags`
  (`count_in_cargo=0 count_in_hoarder=0 count_in_map=1 count_in_player=0 crafted=0 deloot=0`), `<category name=...>` and one
  `<usage name=...>` per use. Citation: `dayz_model_tools/modules/item_fit.py:385-393`.
- **`cfgeconomycore.xml`: `types.xml` goes outside the PBO, in the mission** `[UPSTREAM-CODE]`: `write_server_files` creates
  `<mod>_server` **beside** the mod folder (so it is not packed into the PBO) with a merged `types.xml` (regex preserves
  previous entries) and a `cfgeconomycore_radek.xml` with `<ce folder="<mod>_ce"><file name="types.xml" type="types"/></ce>`
  plus a note to copy the folder to `mpmissions\<mission>\`. Citation: `dayz_model_tools/modules/item_fit.py:396-414`.
- **Item operator flow** `[UPSTREAM-CODE]`: `item_ui.build` attaches textures from `dayz_source_folder` (`+textures`,
  `../textures`), creates a holder to dedupe materials, `PK.write_materials(...'item')` returns `slots`, validates the
  chosen grip against `grip_names(kind)` (invalid → `AUTO`), calls `IF.build_item`, writes `config.cpp` (UTF-8) and
  `model.cfg` (ASCII) and creates the server files. `item_build_mod` binarizes and packs into `<DayZ>\@mod\addons`.
  Citations: `dayz_model_tools/modules/item_ui.py:82-114`, `dayz_model_tools/modules/item_ui.py:146-159`.
- **`item_grips.json` schema** `[UPSTREAM-CODE]`: a dict keyed by class name; each entry has `group`
  (`FOOD`/`DRINK`/`BANDAGE`/`PILLS`/`GENERIC`/`CASE`), `asi`, `anm`, `model`, `dims`, `lo`, `hi` and `surface`. This resource
  derives from Bohemia assets: only its schema is described here, with at most five example keys (for example
  `BoxCerealCrunchin`, `WaterBottle`, `BandageDressing`, `PainkillerTablets`, `SmallProtectorCase`). Citation:
  `dayz_model_tools/resources/item_grips.json`; `dayz_model_tools/modules/item_fit.py:130`,
  `dayz_model_tools/modules/item_fit.py:140`, `dayz_model_tools/modules/item_fit.py:163`.
- **Concrete vanilla classes for generic items** `[UPSTREAM-CLAIM]`: the item panel inherits a vanilla class by type:
  `BoxCerealCrunchin`, `WaterBottle`, `BandageDressing`, `PainkillerTablets`, `SmallProtectorCase`, `WoodenCrate`,
  `SeaChest`. Panel types: general object, food, drink (bottle), bandage, pills, case/briefcase with space, crate,
  cabinet/chest/shelf and tent/shelter. Citation: `dayz_model_tools/CHANGELOG.md:47-48`.
- **Inventory size ≈9 cm per cell, derived from the dimensions** `[UPSTREAM-CLAIM]`: inventory size is computed from the
  model dimensions, **≈9 cm per cell**, like vanilla items; it can be overridden by hand. Citation:
  `dayz_model_tools/CHANGELOG.md:53`.
- **Containers: vanilla-box hologram; tent as a non-folding box** `[UPSTREAM-CLAIM]`: containers on the ground are placed
  with a **hologram** like the vanilla box. The **tent is built as a box and does not fold**. Citation:
  `dayz_model_tools/CHANGELOG.md:54`.
- **Hand pose by a generated `ModItemRegisterCallbacks` script** `[UPSTREAM-CLAIM]`: the hand pose is assigned to the new
  class by a **generated script** using **`modded ModItemRegisterCallbacks`**, in the mod's `<mod>_scripts` folder; the
  script is packed with the mod. Behaviour (eat, drink, bandage) follows the type, which is why the pose is chosen only
  among items with the same behaviour. Citations: `dayz_model_tools/CHANGELOG.md:61-62`.
- **Container capacity and vanilla limits** `[UPSTREAM-CLAIM]`: capacity is given as **width × height in cells**;
  **0 = automatic by volume** (an **88 l box gets 46 cells**, the vanilla box 50); if one axis is filled the other is
  computed. **Max width 10** (like vanilla containers) and **max height 100**. The panel shows the result (e.g.
  "Bude: 8 × 14 = 112 míst"). Citations: `dayz_model_tools/CHANGELOG.md:68-72`.
- **`KINDS`: family → parent class / addon / cargo / mass / volume / category / usages / invview** `[UPSTREAM-CODE]`,
  citation `dayz_model_tools/modules/item_fit.py:19-38`:

| kind | parent class | addon | container | ground | cargo | fire | mass kg | vol l | category | usage | invview |
|---|---|---|---|---|---|---|---|---|---|---|---|
| GENERIC | Inventory_Base | DZ_Data | no | no | – | plastic | 0.3 | 1.0 | tools | Town,Village | (0.34,0.28,0.24) |
| FOOD | BoxCerealCrunchin | DZ_Gear_Food | no | no | – | plastic | 0.5 | 4.7 | food | Town,Village | (0.0,-0.01,-1.0) |
| DRINK | WaterBottle | DZ_Gear_Drinks | no | no | – | plastic | 0.1 | 1.5 | food | Town,Village,Industrial | (-0.31,0.0,-0.95) |
| BANDAGE | BandageDressing | DZ_Gear_Medical | no | no | – | cloth | 0.25 | 0.3 | tools | Medic,Town | (0.71,0.58,0.49) |
| PILLS | PainkillerTablets | DZ_Gear_Medical | no | no | – | plastic | 0.1 | 0.15 | tools | Medic,Town | (-0.75,0.6,-0.55) |
| CASE | SmallProtectorCase | DZ_Gear_Containers | yes | no | flat | plastic | 10.0 | 6.9 | containers | Military,Industrial | (0.46,0.5,0.79) |
| CRATE | WoodenCrate | DZ_Gear_Camping | yes | yes | class | wood | 40.0 | 88.0 | containers | Farm,Village,Industrial | (0.41,0.91,0.0) |
| CABINET | SeaChest | DZ_Gear_Camping | yes | yes | class | wood | 25.0 | 191.0 | containers | Town,Village,Farm | (-0.94,0.34,-0.01) |
| TENT | SeaChest | DZ_Gear_Camping | yes | yes | class | cloth | 25.0 | 191.0 | containers | Hunting,Farm,Military | (-0.94,0.34,-0.01) |

- **Grip groups** `[UPSTREAM-CODE]`, citation `dayz_model_tools/modules/item_fit.py:87-88`:

| kind | allowed templates |
|---|---|
| FOOD | FOOD |
| DRINK | DRINK |
| BANDAGE | BANDAGE |
| PILLS | PILLS |
| CASE | CASE |
| GENERIC | GENERIC, FOOD, DRINK, BANDAGE, PILLS, CASE (comment: "a generic object has no actions: any grip") |
| CRATE/CABINET/TENT | (empty: they go on the ground, not held) |

- **Vanilla base class per item type (mapping inferred)** `[UPSTREAM-CLAIM]` list, `[INFERRED]` pairing:

| Item type | Inherited vanilla class |
|---|---|
| General object (collectible, key, card, trophy) | (no concrete class in the source) |
| Food | `BoxCerealCrunchin` |
| Drink (bottle) | `WaterBottle` |
| Bandage | `BandageDressing` |
| Pills | `PainkillerTablets` |
| Case/briefcase | `SmallProtectorCase` |
| Crate | `WoodenCrate` |
| Cabinet/chest/shelf | (the source cites `SeaChest` among the classes) |
| Tent/shelter | (no class named) |

  Citation: `dayz_model_tools/CHANGELOG.md:47-48`. The source lists 9 types and 7 classes but does not pair them
  one-to-one; rows left "no class" could use one of the cited ones.

## Animals and infected

- **INFECTED: `class=man`, `1a` selection, 10 memory points and a dmgzone** `[UPSTREAM-CODE]`: Geometry needs `class=man`
  (`✗`); `1a` recommended (`⚠`); Memory requires `aimpoint, aiming_axis, head_axis, camera, pilot, pelvis, head, neck,
  leftfoot, rightfoot`; View and Fire require `component01` (`✗`) and `dmgzone_spine` (`⚠`). Citation:
  `dayz_model_tools/modules/validation.py:53-64`.
- **ANIMAL: `Component01` mandatory, `1a`/`34a` recommended, 5 memory points** `[UPSTREAM-CODE]`: Geometry requires
  `component01` (`✗`) and recommends `1a` and `34a` (`⚠`); Memory requires `aimpoint, camera, head, pilot, spine2`.
  Citation: `dayz_model_tools/modules/validation.py:65-71`.
- **Animal typing** `[UPSTREAM-CLAIM]`: for type **Animal**, **Geometry** is an automatic **collision box** from the model
  dimensions, with **`Component01`** and named selections **`1a`–`34a`**. **Memory** automatically creates
  **`aimpoint`, `camera`, `head`, `pilot`, `spine2`**. A **head-direction** switch (+X/−X/+Y/−Y) places Memory correctly.
  View/Fire use Box or "per model" with automatic `ComponentXX`. The validator checks the basic Animal Geometry/Memory
  structure. Citations: `dayz_model_tools/CHANGELOG.md:312-316`.
- **Named selections per asset (changelog)** `[UPSTREAM-CLAIM]`:

| Asset | Selections |
|---|---|
| Animal | `Component01`, `1a`–`34a` |
| Infected | `1a`–`34a`, `1c`–`8c`, `component01`, `component03`; View/Fire with `ComponentXX` + bone + damage zones |
| View/Fire (general) | `ComponentXX` recreated from separate mesh parts |

  Citations: `dayz_model_tools/CHANGELOG.md:312`, `dayz_model_tools/CHANGELOG.md:320`,
  `dayz_model_tools/CHANGELOG.md:328`, `dayz_model_tools/CHANGELOG.md:434`.

*The animal memory fractions, the infected reference bounds, the animal Geometry/Memory generator and the infected
selections are detailed in the "Memory points" and "Collision, View and Fire geometry" sections.*

## `config.cpp` / `model.cfg` generation and asset typing

- **General `model.cfg`: CfgSkeletons + CfgModels + Animations** `[UPSTREAM-CODE]`: emits
  `class CfgSkeletons { class Default { isDiscrete=1; skeletonInherit=""; skeletonBones[]={}; } }`; if there are bones it
  adds `class <sk>: Default { skeletonInherit="Default"; skeletonBones[]={ "<bone>","", ... }; }`; then
  `CfgModels { class Default {...}; class <model>: Default { skeletonName="<sk>"; sections[]={...}; class Animations { class
  <name> { type/selection/source + rotation|translation } } } }`. `rotation`: `axis`, `memory` (0/1), `minValue`,
  `maxValue`, `angle0`, `angle1`. `translation`: `axis`, `memory`, `minValue`, `maxValue`, `offset0`, `offset1`.
  Citations: `dayz_model_tools/addon.py:895-922` (CfgSkeletons 902-906, Animations 913-920, rotation 917,
  translation 918). The literal block is template P1.
- **Clothing `model.cfg`: `DayzTemporarySkeleton` + two classes (normal and `_g`)** `[UPSTREAM-CODE]`:
  `_clothing_model_cfg_text` emits `CfgSkeletons` with `Default` (`isDiscrete=0`, `skeletonInherit=""`) and
  `class DayzTemporarySkeleton: Default { skeletonInherit=""; skeletonBones[]={ ...(bone,parent) pairs... }; }`; then
  `CfgModels` with `Default` and **two** classes: `<name>: Default { skeletonName="DayzTemporarySkeleton"; sections[]=... }`
  and `<name>_g: Default { sections[]=... }` (ground model). `sections` come from `collect_sections` or, if empty,
  `['camo','zbytek']`. Citations: `dayz_model_tools/addon.py:884-893`, `dayz_model_tools/addon.py:971-973`. The literal
  block is template P2.
- **`collect_sections`: explicit sections ∪ hiddenSelections; fallback to named selections** `[UPSTREAM-CODE]`: the
  `model.cfg` sections are `csv(sections) ∪ csv(hidden_selections)`. If the set is empty and the asset is `STATIC_ITEM`,
  `CONTAINER` or `CLOTHING`, it uses the names of the Resolution LODs' vertex groups, excluding those matching
  `(?i)^component\d+$`. Final order: `sorted(s)`. Citation: `dayz_model_tools/addon.py:852-864`.
- **General `config.cpp`: CfgPatches + CfgVehicles per asset type** `[UPSTREAM-CODE]`: `config_cpp_text` emits
  `CfgPatches { class <model_cls> { units[]=...; weapons[]={}; requiredVersion=0.1; requiredAddons[]=...; } }` and
  `CfgVehicles { class <parent>; class <game_cls>: <parent> { scope; displayName; descriptionShort?; model; ... } }`.
  Rules: `game_cls = 'land_'+model_cls` for `BUILDING/BUILDING_DOORS/LADDER_BUILDING` if it does not already start with
  `land_`, otherwise `model_cls`; `units[] = {}` for `CUSTOM` (and, via the early-returned clothing emitter, for
  `CLOTHING`), otherwise `{game_cls}`; `requiredAddons` defaults to
  `['DZ_Data']`; `model` defaults to `\<model_cls>\<model_cls>.p3d`; `STATIC_ITEM/CONTAINER` add `weight`, `itemSize[]{x,y}`
  and optional `inventorySlot`; `CONTAINER` adds `itemsCargoSize[]{x,y}`; `hiddenSelections[]`,
  `hiddenSelectionsTextures[]`, `hiddenSelectionsMaterials[]` are added if filled. Citation:
  `dayz_model_tools/addon.py:924-948`. The literal block is template P3.
- **Inheritance and `scope` per asset type** `[UPSTREAM-CODE]`: in `config_cpp_text`, `CLOTHING` never reaches the
  parent/`scope` logic below: both copies return early to `clothing_config_cpp_text` (`dayz_model_tools/addon.py:926`,
  `dayz_model_tools/modules/config_generator.py:113`), whose emitter sets the parent of the public class via
  `<name>_Base` (see the clothing bullet and template below). For the types that do reach it, the default parent is
  `HouseNoDestruct` for `BUILDING/BUILDING_DOORS/LADDER_BUILDING` if the parent is empty or `Inventory_Base`,
  `Container_Base` for `CONTAINER`, and `Inventory_Base` for the rest. `scope = 1` for the three building types,
  `scope = 2` for the rest. Citation: `dayz_model_tools/addon.py:927-938`.
- **Clothing `config.cpp`: `Clothing_Base`/`Clothing` and `ClothingTypes`** `[UPSTREAM-CODE]`: emits
  `class Clothing_Base; class Clothing: Clothing_Base {}; class <name>_Base: Clothing { scope=0; ... }` with
  `simulation="clothing"`, `inventorySlot[]`, `simulation="clothing"`, `itemInfo[]={"Clothing","<slot>"}`, `itemSize`,
  `itemsCargoSize`, `weight`, `quickBarBonus`, `absorbency`, `heatIsolation`, `visibilityModifier`,
  `repairableWithKits[]={2}`, `repairCosts[]={10}`, `hiddenSelections[]` (default `['camo','zbytek']`), and
  `class ClothingTypes { male="<worn>"; female="<worn>"; }`, `DamageSystem > GlobalHealth > Health { hitpoints=<n> }`;
  then `<name>: <base> { scope=2; }`. Default/guaranteed `requiredAddons`: `DZ_Data`, `DZ_Characters`, plus the preset addon
  (`DZ_Characters_Tops`/`_Vests`/`_Pants`/`_Footwear`/`_Gloves`). Slot by type: `Body` (JACKET/SHIRT), `Vest`, `Legs`,
  `Feet`, `Gloves`. Citations: `dayz_model_tools/addon.py:966-982` (preset 877-882). The literal block is template P5.
- **Config presets documented by asset type** `[UPSTREAM-CLAIM]`: **Object** base `Inventory_Base` + `scope`,
  `displayName`, `descriptionShort`, `model`, `weight`, `itemSize`, optional `inventorySlot`, hidden
  selections/textures/materials. **Container** base `Container_Base` + `itemsCargoSize[]`. **Building** base
  `HouseNoDestruct`, game class uses prefix `land_`, Geometry with `class=house`. **Building with door** generates
  `class Doors`, sounds and `DamageSystem/DamageZones`; the `source` in `model.cfg` matches the class in `Doors`.
  **Clothing** = Clothing template with its own parent class, inventory slot, hidden selections, textures and materials.
  Citation: `dayz_model_tools/README.md:12-31`.
- **Parent and `scope` table** `[UPSTREAM-CODE]`, citation `dayz_model_tools/addon.py:927-938`:

| `asset_type` | `game_cls` | Default parent | `scope` | `units[]` |
|---|---|---|---|---|
| STATIC_ITEM | `model_cls` | `Inventory_Base` | 2 | `{game_cls}` |
| CONTAINER | `model_cls` | `Container_Base` | 2 | `{game_cls}` |
| BUILDING | `land_<model_cls>` | `HouseNoDestruct` | 1 | `{game_cls}` |
| BUILDING_DOORS | `land_<model_cls>` | `HouseNoDestruct` | 1 | `{game_cls}` |
| LADDER_BUILDING | `land_<model_cls>` | `HouseNoDestruct` | 1 | `{game_cls}` |
| CUSTOM | `model_cls` | `Inventory_Base` | 2 | `{}` |

  `CLOTHING` has no row here: `config_cpp_text` returns early to `clothing_config_cpp_text` for that type (see the
  bullet above), so the parent/`scope`/`units[]` logic in this function does not apply to it. In the clothing
  emitter the intermediate class `<name>_Base: Clothing` carries `scope = 0` and the model and clothing parameters,
  and the public class is `<name>: <name>_Base` with `scope = 2`
  (`dayz_model_tools/modules/config_generator.py:102`, `dayz_model_tools/modules/config_generator.py:107`).

- **`config_generator`: asset type → parent and `scope`** `[UPSTREAM-CODE]`, citation
  `dayz_model_tools/modules/config_generator.py:111-125`:

| asset_type | Game class | Parent | scope |
|---|---|---|---|
| CLOTHING | (early return to `clothing_config_cpp_text`) | `<name>_Base` (itself `: Clothing`) | 0 base / 2 public |
| BUILDING / BUILDING_DOORS / LADDER_BUILDING | `land_<model>` (if not already starting with land_) | explicit parent if given and not `Inventory_Base`, else HouseNoDestruct | 1 |
| CONTAINER | `<model>` | explicit parent if given and not `Inventory_Base`, else Container_Base | 2 |
| STATIC_ITEM / rest | `<model>` | explicit parent if given, else Inventory_Base | 2 |

  Note: `building_fit.config_cpp` uses `scope=2` for buildings (`dayz_model_tools/modules/building_fit.py:707`), an
  **internal** contradiction with `config_generator`'s `scope=1`; see "Not verified". It is not a contradiction with this
  skill.

## Build pipeline, preview and tooling

- **Vehicle `build()` orchestration: what each car writes** `[UPSTREAM-CODE]`: per car it creates `<root>/<name>/` and
  writes `<name>.p3d` (body), `<name>_wheel.p3d`, one `<name>_<role>.p3d` per door/hood/trunk, `config.cpp`, `model.cfg`
  and `scripts/4_World/<name>.c`. Game prefix is `f'{mod}\\{name}'`. Materials pass through
  `PK.write_materials(..., 'vehicle')`, then `VF.extra_rvmats(...)` generates the damage/light rvmats. Citation:
  `dayz_model_tools/modules/vehicle_ui.py:35-61`.
- **Scene-settings defaults (domain subset)** `[UPSTREAM-CODE]`: `asset_type='STATIC_ITEM'`, `model_name='my_model'`,
  `model_path='\my_mod\my_model.p3d'`, `parent_class='Inventory_Base'`, `required_addons='DZ_Data'`, `item_weight=1000` g,
  `item_size 2x2`, `cargo 5x5`, `door_sound_set='SMALL_METAL'`, `total_mass=40.0`, `geometry_shape_mode='BOX'`,
  `view/fire_geometry_shape_mode='MODEL'`, `fire_material_preset='PLASTIC'`,
  `penetration_rvmat='dz\data\data\penetration\plastic.rvmat'`, `special_geometry_add_mass=True`,
  `special_geometry_check_closed=True`, `clothing_type='JACKET'`, `clothing_max_influences=4`,
  `clothing_weight_clean=0.005`, `clothing_fit_margin=1.06`, `clothing_sleeve_fit_method='SAFE_CHAIN'`. Citation:
  `dayz_model_tools/__init__.py:100-132,136-199,204-212,218-277`.
- **`DAYZ_ObjectSettings` and `DAYZ_AnimationItem` (data model)** `[UPSTREAM-CODE]`: each DayZ object stores `is_lod`
  (bool), `lod_resolution` (float, default 1.0), `lod_type` (string, default `RESOLUTION`) and a key/value `properties`
  collection. Each animation stores `name='Door1'`, `anim_type` ∈ {rotation, translation, hide}, `selection='door1'`,
  `source='door1'`, `axis='door1_axis'`, `memory=True`, `min=0`, `max=1`, `angle0=0`, `angle1=π/2`, `offset0=0`,
  `offset1=1`. Citations: `dayz_model_tools/__init__.py:18-34`, `dayz_model_tools/__init__.py:55-60`.
- **How the active module is decided** `[UPSTREAM-CODE]`: `module_is_enabled` reads `module_<key>_enabled` and, if absent,
  returns `True` (compatibility with old settings). The module catalogue is `P3D Core, DayZ LOD, Clothing, Weapons,
  Vehicles, Buildings, Items, RV Assets, Materials, Config Generator, Validation, UI` in stable order. Each module is
  declared with `ToolModule(key,label,description,status,legacy_owner)`. Citations:
  `dayz_model_tools/modules/__init__.py:21-39`, `dayz_model_tools/modules/ui.py:6-32`.
- **Add-on version and metadata** `[UPSTREAM-CODE]`: `bl_info` declares `name="DayZ Model Tools"`, `author="OpenAI"`,
  `version=(1,37,2)`, `blender=(4,2,0)`, category `Import-Export`, location `View3D > Sidebar > DayZ`. Citation:
  `dayz_model_tools/__init__.py:1-9`.
- **`dayz_model_tools/docs/en/panel.html`: UI guide only, no modding facts** `[UPSTREAM-CLAIM]`: opens the sidebar with `N` in the 3D view,
  chooses the `DayZ` tab, changes the plugin language (English/Czech/Russian), the "Paths" box with DayZ Tools and the PBO
  output path, and the module toggles (clothing, weapons, vehicles, buildings). It adds no constants, selection names or
  templates. Citation: `dayz_model_tools/docs/en/panel.html`.
- **Buldozer start via menu message `WM_COMMAND 33321`** `[UPSTREAM-CODE]`: opens Object Builder with the P3D, finds its
  window by PID (with menu and visible), waits 0.5 s for the model to load and sends `WM_COMMAND` with `33321` =
  `View > Viewers > Buldozer > Start/Restart`; aborts at 90 s if no window appears. On close it sends `WM_CLOSE` then
  `taskkill /T` to Object Builder and its `dayz*` children. Citations: `dayz_model_tools/modules/buldozer.py:21-23`,
  `dayz_model_tools/modules/buldozer.py:181-192`, `dayz_model_tools/modules/buldozer.py:199-236`,
  `dayz_model_tools/modules/buldozer.py:254-269`.
- **What is sent to Buldozer: freshly built P3D, LODs, or raw mesh as LOD1** `[UPSTREAM-CODE]`: `prepare_p3d` prioritises
  the last "CREATE" P3D for that kind (`dmt_last_p3d_<KIND>`), then a P3D from the active/selected object's collection,
  then the DayZ LODs of the selected objects, and otherwise exports a combined copy of the visible meshes as
  `RESOLUTION` 1.0 (`export_raw`), triangulating n-gons. Citations: `dayz_model_tools/modules/buldozer.py:74-107`,
  `dayz_model_tools/modules/buldozer.py:115-174`.
- **Create/build errors go to a persistent "Last result" field, not only the status bar** `[UPSTREAM-CLAIM]`: errors from
  VYTVOŘIT/SESTAVIT (create/build) for weapons, cars and buildings are written to the **"Last result"** field
  (`CHYBA: ...`), not only momentarily in the status bar. Citation: `dayz_model_tools/CHANGELOG.md:152`.
- **Tool and preview path discovery** `[UPSTREAM-CLAIM]`: DayZ Tools via its registry, common folders and all drives;
  DayZ (game) via the Steam registry, `libraryfolders.vdf` of all Steam libraries and common folders; Buldozer via
  `DayZ_x64.exe -buldozer`, configured only in Object Builder. The preview folder is conditional in code:
  `preview_dir()` uses `P:\DMT_Buldozer` when `P:\` is mounted and otherwise
  `os.path.join(tempfile.gettempdir(), 'DMT_Buldozer')`, creating the folder if needed; the changelog's
  `P:\DMT_Buldozer` is the workdrive example for the mounted case. Citations:
  `dayz_model_tools/CHANGELOG.md:42`, `dayz_model_tools/CHANGELOG.md:160`,
  `dayz_model_tools/modules/buldozer.py:67-69`.

## Materials, texture maps and normal convention

- **Source PBR maps → DayZ suffixes** `[UPSTREAM-CLAIM]`:

| PBR input | DayZ output | Note |
|---|---|---|
| Metallic + Roughness (or packed ORM / metallicRoughness) | `_smdi` | metal shines, matte plastic does not |
| Ambient Occlusion | `_as` | shading in folds |
| Base color (BaseColor) | `_co` (implicit) | the source does not name it explicitly |
| Alpha of transparent materials | `_ca` with transparency | mesh, foliage, cut-out patches |
| (per material) | `_damage`, `_destruct` | taken from vanilla damage textures |

  Citation: `dayz_model_tools/CHANGELOG.md:17-20`, `dayz_model_tools/CHANGELOG.md:22`.
- **Surface and rvmat references cited by the changelog** `[UPSTREAM-CLAIM]` (pairing of surfaces to references is
  `[INFERRED]` from the list in the cited line):

| Surface | Vanilla reference cited |
|---|---|
| Metal | M4 |
| Lacquer | M4 |
| Plastic | M4 / cartridge box |
| Rubber | (not named) |
| Wood | Mosin (stock) |
| Leather | (not named) |
| Fabric | BDU jacket |
| Stone / concrete | (not named) |
| Glass | Niva glass |

  Citation: `dayz_model_tools/CHANGELOG.md:15`, `dayz_model_tools/CHANGELOG.md:23`.
- **Normal map green is always inverted** `[UPSTREAM-CODE]`: the add-on calls `_save_png(normal, png, True, calm=calm)` where the third argument is `flip_green`, so it
  **always** inverts the green channel, without looking at the source convention. See "Conflicts with this skill" for
  the divergence from this pack's convention. Citations:
  `dayz_model_tools/modules/rvmat_builder.py:298`, `dayz_model_tools/modules/clothing_package.py:296` (the inversion is at
  `dayz_model_tools/modules/clothing_package.py:306`).

## Assorted literal thresholds and test figures

All rows are `[UPSTREAM-CLAIM]` from the add-on's changelog unless noted. They are kept so no tuning value is lost;
most are the author's own test statistics, not rules this pack has verified.

| Value | Meaning | Citation |
|---|---|---|
| 65535 | binarize vertex limit | `dayz_model_tools/CHANGELOG.md:146` |
| 60000 | LOD-simplification threshold (vertex × UV × normal) | `dayz_model_tools/CHANGELOG.md:146` |
| 10 cm | building collision voxel size | `dayz_model_tools/CHANGELOG.md:169` |
| 45 cm | maximum stair/plate height without collision | `dayz_model_tools/CHANGELOG.md:169` |
| 1.8 m | free space above a face to be Roadway | `dayz_model_tools/CHANGELOG.md:170` |
| 10 cm / 1.5 % | deviation that triggers a gentler simplification ratio | `dayz_model_tools/CHANGELOG.md:102` |
| 8 % | LOD3 ratio that produced spiky triangles | `dayz_model_tools/CHANGELOG.md:102` |
| 1.6–2.8 × 0.5–2.0 m, ≤20 cm | unnamed door (vertical plate) | `dayz_model_tools/CHANGELOG.md:108` |
| 30 cm | radius to assign handles/hinges to the leaf | `dayz_model_tools/CHANGELOG.md:107` |
| 50 % | hand-marked doors = whole-building warning | `dayz_model_tools/CHANGELOG.md:92` |
| 9 cm | inventory size per cell | `dayz_model_tools/CHANGELOG.md:53` |
| 10 / 100 | max container width and height (cells) | `dayz_model_tools/CHANGELOG.md:71` |
| 88 l → 46 | box volume and resulting cells (vanilla 50) | `dayz_model_tools/CHANGELOG.md:70` |
| 45 days | container lifetime in `types.xml` | `dayz_model_tools/CHANGELOG.md:55` |
| 24 mm | helmet outer shell over the skull | `dayz_model_tools/CHANGELOG.md:203` |
| 2–5 mm | glove palm/fist clearance | `dayz_model_tools/CHANGELOG.md:207` |
| 9 mm | typical jacket clearance | `dayz_model_tools/CHANGELOG.md:222` |
| 1.06 | clothing size margin (was 1.02) | `dayz_model_tools/CHANGELOG.md:478` |
| 0.35 | shoulder/armpit softness | `dayz_model_tools/CHANGELOG.md:485` |
| 10–46 % | upper-arm span for the shoulder/armpit blend | `dayz_model_tools/CHANGELOG.md:351` |
| 0–10 % | rigid transition span at the shoulder seam | `dayz_model_tools/CHANGELOG.md:469` |
| 0.2 / 0.5 mm | wheel-centre error (Dodge / Olga) | `dayz_model_tools/CHANGELOG.md:129` |
| 3 mm / 6 mm | melee orientation tolerance (normal / round bat) | `dayz_model_tools/CHANGELOG.md:156` |
| 0.7° | maximum pistol deviation after fit | `dayz_model_tools/CHANGELOG.md:164` |
| 1 mm / 2 mm | Glock-on-Glock length/height error | `dayz_model_tools/CHANGELOG.md:165` |
| 2 cm | model below this → scale ×100 | `dayz_model_tools/CHANGELOG.md:163` |
| 2.5–15 m | range a shrunken car is enlarged to | `dayz_model_tools/CHANGELOG.md:151` |
| 2 m | isolated triangles that broke the AK templates | `dayz_model_tools/CHANGELOG.md:155` |
| 24 | rotations tried in the item grip fit | `dayz_model_tools/CHANGELOG.md:59` |
| 48 | vanilla comparison items for grip (46/48 exact) | `dayz_model_tools/CHANGELOG.md:59`, `dayz_model_tools/CHANGELOG.md:87` |
| 74/75 | vanilla weapons with correct orientation | `dayz_model_tools/CHANGELOG.md:155` |
| 14 × 64 | vanilla pistols × test rotations | `dayz_model_tools/CHANGELOG.md:164` |
| 12 × 40 | melee weapons × test rotations | `dayz_model_tools/CHANGELOG.md:156` |
| 87 | vanilla weapon templates | `dayz_model_tools/CHANGELOG.md:189` |
| 30 | melee templates | `dayz_model_tools/CHANGELOG.md:179` |
| 4 | maximum skin influences per vertex | `dayz_model_tools/CHANGELOG.md:255` |
| 28 | Dodge materials used in the texture test | `dayz_model_tools/CHANGELOG.md:145` |
| 95 000 | faces of the NFS Dodge Challenger tested in game | `dayz_model_tools/CHANGELOG.md:148` |
| 1:100 | export scale that is corrected | `dayz_model_tools/CHANGELOG.md:151` |

## Templates

> **Warning carried from the source.** P1–P5 are reconstructed from the code's f-strings; the concrete values are
> substituted and field names/order are literal. In runtime `model_cfg_text`, `config_cpp_text` and
> `clothing_config_cpp_text` are reassigned to versions in `modules/config_generator.py`
> (`dayz_model_tools/addon.py:986-989`); that module **is** present in this tree, and the `addon.py` copies were
> compared with it (the GLOVES preset addon differs; see the clothing preset bullet).

[DESIGN] `dayz_model_tools/addon.py:895-922` — general `model.cfg` (CfgSkeletons + CfgModels + Animations):

```
class CfgSkeletons
{
    class Default
    {
        isDiscrete = 1;
        skeletonInherit = "";
        skeletonBones[] = {};
    };
    class <skeleton_name>: Default
    {
        skeletonInherit = "Default";
        skeletonBones[] =
        {
            "<bone1>","",
            "<bone2>",""
        };
    };
}

class CfgModels
{
    class Default
    {
        sectionsInherit = "";
        sections[] = {};
        skeletonName = "";
    };

    class <model_name>: Default
    {
        skeletonName = "<skeleton_name>";
        sections[] =
        {
            "<section1>",
            "<section2>"
        };
        class Animations
        {
            class <anim_name>
            {
                type = "rotation";              // or "translation"
                selection = "<selection>";
                source = "<source>";
                // if rotation:
                axis = "<axis>";
                memory = 1;                     // 1 if a.memory, else 0
                minValue = 0;
                maxValue = 1;
                angle0 = 0;
                angle1 = 1.5708;
                // if translation (instead of angle0/angle1):
                // offset0 = 0;
                // offset1 = 1;
            };
        };
    };
};
```

[DESIGN] `dayz_model_tools/addon.py:884-893` — clothing `model.cfg`, skeleton `DayzTemporarySkeleton` (literal hierarchy
also at `dayz_model_tools/addon.py:869-875`):

```
class CfgSkeletons
{
    class Default
    {
        isDiscrete = 0;
        skeletonInherit = "";
        skeletonBones[] = {};
    };
    class DayzTemporarySkeleton: Default
    {
        skeletonInherit = "";
        skeletonBones[] =
        {
            "pelvis","",
            "spine","pelvis",
            "spine1","spine",
            "spine2","spine1",
            "spine3","spine2",
            "neck","spine3",
            "neck1","neck",
            "head","neck1",
            "leftshoulder","spine3",
            "leftarm","leftshoulder",
            "leftarmextra","leftarm",
            "leftarmroll","leftarm",
            "leftelbowextra","leftarmroll",
            "leftforearm","leftarmroll",
            "leftforearmextra","leftforearm",
            "leftforearmroll","leftforearm",
            "leftwristextra","leftforearmroll",
            "lefthand","leftforearmroll",
            "rightshoulder","spine3",
            "rightarm","rightshoulder",
            "rightarmextra","rightarm",
            "rightarmroll","rightarm",
            "rightelbowextra","rightarmroll",
            "rightforearm","rightarmroll",
            "rightforearmextra","rightforearm",
            "rightforearmroll","rightforearm",
            "rightwristextra","rightforearmroll",
            "righthand","rightforearmroll",
            "lefthipextra","pelvis",
            "leftupleg","pelvis",
            "leftuplegroll","leftupleg",
            "leftkneeextra","leftupleg",
            "leftleg","leftupleg",
            "leftlegroll","leftleg",
            "leftfoot","leftlegroll",
            "lefttoebase","leftfoot",
            "righthipextra","pelvis",
            "rightupleg","pelvis",
            "rightuplegroll","rightupleg",
            "rightkneeextra","rightupleg",
            "rightleg","rightupleg",
            "rightlegroll","rightleg",
            "rightfoot","rightlegroll",
            "righttoebase","rightfoot"
        };
    };
};

class CfgModels
{
    class Default
    {
        sectionsInherit = "";
        sections[] = {};
        skeletonName = "";
    };
    class <name>: Default
    {
        skeletonName = "DayzTemporarySkeleton";
        sections[] =
        {
            "<section1>",
            "<section2>"
        };
    };
    class <name>_g: Default
    {
        sections[] =
        {
            "<section1>",
            "<section2>"
        };
    };
};
```

[DESIGN] `dayz_model_tools/addon.py:924-948` — general `config.cpp`, `STATIC_ITEM` example:

```
class CfgPatches
{
    class <model_cls>
    {
        units[] = {"<game_cls>"};
        weapons[] = {};
        requiredVersion = 0.1;
        requiredAddons[] = {"DZ_Data"};
    };
};

class CfgVehicles
{
    class Inventory_Base;
    class <game_cls>: Inventory_Base
    {
        scope = 2;
        displayName = "<display_name>";
        descriptionShort = "<description_short>";   // only if non-empty
        model = "\<model_cls>\<model_cls>.p3d";
        weight = 1000;
        itemSize[] = {2,2};
        inventorySlot = "<slot>";                   // only if non-empty
        hiddenSelections[] = {"<sel1>","<sel2>"};    // only if present
        hiddenSelectionsTextures[] = {"<path1>"};    // only if present
        hiddenSelectionsMaterials[] = {"<path1>"};   // only if present
    };
};
```

Variants by type (same function, `dayz_model_tools/addon.py:927-948`):
- `BUILDING` / `LADDER_BUILDING`: `game_cls = land_<model_cls>` if not already starting with `land_`; default parent
  `HouseNoDestruct`; `scope = 1`; `units[] = {"<game_cls>"}`.
- `BUILDING_DOORS`: same as building + the `class Doors`/`DamageSystem` block of P4; `scope = 1`.
- `CONTAINER`: default parent `Container_Base`; adds `itemsCargoSize[] = {5,5}`; `scope = 2`.
- `CLOTHING`: not handled by this function; it returns early to `clothing_config_cpp_text` (template P5), where
  `units[] = {}` as well.
- `CUSTOM`: `units[] = {}`; default parent `Inventory_Base`; `scope = 2`.

[DESIGN] `dayz_model_tools/addon.py:949-962` — `BUILDING_DOORS` `class Doors` + `DamageSystem` block:

```
class Doors
{
    class <source>
    {
        displayName = "<source>";
        component = "<source>";
        soundPos = "<selection>_action";
        animPeriod = 1.0;
        initPhase = 0.0;
        initOpened = 0.0;
        soundOpen = "<prefix>Open";          // prefix: doorMetalSmall | doorMetalTwinBig
        soundClose = "<prefix>Close";
        soundLocked = "<prefix>Rattle";
        soundOpenABit = "<prefix>OpenABit";
    };
};

class DamageSystem
{
    class GlobalHealth
    {
        class Health { hitpoints = 1000; };
    };
    class GlobalArmor
    {
        class Projectile
        {
            class Health { damage = 0; };
            class Blood { damage = 0; };
            class Shock { damage = 0; };
        };
        class Melee
        {
            class Health { damage = 0; };
            class Blood { damage = 0; };
            class Shock { damage = 0; };
        };
    };
    class DamageZones
    {
        class <source>
        {
            class Health
            {
                hitpoints = 1000;
                transferToGlobalCoef = 0;
            };
            componentNames[] = {"<source>"};
            fatalInjuryCoef = -1;
            class ArmorType
            {
                class Projectile
                {
                    class Health { damage = 2; };
                    class Blood { damage = 0; };
                    class Shock { damage = 0; };
                };
                class Melee
                {
                    class Health { damage = 2.5; };
                    class Blood { damage = 0; };
                    class Shock { damage = 0; };
                };
            };
        };
    };
};
```

Door sound prefixes (citation `dayz_model_tools/addon.py:956`):

| `door_sound_set` | `prefix` | Generated sounds |
|---|---|---|
| `SMALL_METAL` | `doorMetalSmall` | `Open`, `Close`, `Rattle`, `OpenABit` |
| `BIG_METAL` | `doorMetalTwinBig` | `Open`, `Close`, `Rattle`, `OpenABit` |

[DESIGN] `dayz_model_tools/addon.py:966-982` — clothing `config.cpp`:

```
class CfgPatches
{
    class <name>
    {
        units[] = {};
        weapons[] = {};
        requiredVersion = 0.1;
        requiredAddons[] = {"DZ_Data","DZ_Characters","<addon>"};
    };
};

class CfgVehicles
{
    class Clothing_Base;
    class Clothing: Clothing_Base {};
    class <name>_Base: Clothing
    {
        scope = 0;
        displayName = "<title>";
        descriptionShort = "<desc>";                 // only if non-empty
        model = "\<name>\<name>_g.p3d";
        inventorySlot[] = {"<slot>"};
        simulation = "clothing";
        itemInfo[] = {"Clothing","<slot>"};
        itemSize[] = {2,2};
        itemsCargoSize[] = {5,5};
        weight = 1000;
        quickBarBonus = 0;
        absorbency = 0.1;
        heatIsolation = 0.3;
        visibilityModifier = 0.95;
        repairableWithKits[] = {2};
        repairCosts[] = {10};
        hiddenSelections[] = {"camo","zbytek"};
        hiddenSelectionsTextures[] = {"<tex>"};       // only if present
        hiddenSelectionsMaterials[] = {"<mat>"};      // only if present
        class ClothingTypes
        {
            male = "<worn_p3d>";
            female = "<worn_p3d>";
        };
        class DamageSystem
        {
            class GlobalHealth
            {
                class Health { hitpoints = 400; };
            };
        };
    };
    class <name>: <name>_Base
    {
        scope = 2;
    };
};
```

`<addon>`/`<slot>` by clothing type (citation `dayz_model_tools/addon.py:877-882`): `JACKET`/`SHIRT` → `Body`,
`DZ_Characters_Tops`; `VEST` → `Vest`, `DZ_Characters_Vests`; `PANTS` → `Legs`, `DZ_Characters_Pants`; `BOOTS` → `Feet`,
`DZ_Characters_Footwear`; `GLOVES` → `Gloves`, `DZ_Characters_Gloves`. The `_Base` is `scope=0` and the public class
`<name>` is `scope=2`.

[DESIGN] `.rvmat` — the builder is present in this tree: `rvmat_text(p)` in
`dayz_model_tools/modules/rvmat_builder.py` emits the `.rvmat` text from a parameter dict; no full literal template is
reproduced here. The penetration-path convention (table above) and `unique_material(tex, rvmat)` are in
`dayz_model_tools/addon.py:300-306`.

[DESIGN] `dayz_model_tools/modules/item_fit.py:342-360` — item `config.cpp` template (body per field at
`dayz_model_tools/modules/item_fit.py:315-340`):

```
class CfgPatches
{
	class <name>
	{
		units[] = {"<name>"};
		weapons[] = {};
		requiredVersion = 0.1;
		requiredAddons[] = {"DZ_Data","<addon>"};
	};
};
class CfgVehicles
{
	class <base>;
	class <name>: <base>
	{
		scope = 2;
		displayName = "<display>";
		descriptionShort = "<description o display>";
		model = "\<game_prefix>\<name>.p3d";
		itemSize[] = {<w>, <h>};
		weight = <g>;                      // only if computed
		rotationFlags = 17;                // only GENERIC
		hiddenSelections[] = {"camo"};
		hiddenSelectionsTextures[] = {"<texture>"};
		hiddenSelectionsMaterials[] = {"<rvmat>"};
		itemsCargoSize[] = {<w>, <h>};     // cargo 'flat'
		class Cargo                       // cargo 'class'
		{
			itemsCargoSize[] = {<w>, <h>};
			openable = 0;
			allowOwnedCargoManipulation = 1;
		};
		class DamageSystem
		{
			class GlobalHealth
			{
				class Health
				{
					hitpoints = <600 container | 100 item>;
					healthLevels[] = {<levels>};   // normally from rvmat_builder.health_levels(slots); the repeated single-rvmat form {{1.0,{"<rvmat>"}},...,{0.0,{"<rvmat>"}}} is only the fallback when that returns empty
				};
			};
		};
	};
};
```

[DESIGN] `dayz_model_tools/modules/item_fit.py:367-381` — item `model.cfg`:

```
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
		Sections[] = {"camo"};
	};
};
```

[DESIGN] `dayz_model_tools/modules/building_fit.py:628-661` — building-with-doors `model.cfg`:

```
class CfgSkeletons
{
	class <name>_skeleton
	{
		IsDiscrete = 1;
		SkeletonInherit = "";
		SkeletonBones[] =
		{
			"doors1", "", ...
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
			"doors1", ...
		};
		class Animations
		{
			class Doors1
			{
				type = "rotation";
				source = "doors1";
				selection = "doors1";
				axis = "doors1_axis";
				minValue = 0;
				maxValue = 1;
				angle0 = 0;
				angle1 = 1.5707964;
			};
		};
	};
};
```

[DESIGN] `dayz_model_tools/modules/building_fit.py:692-728` — building-with-doors `config.cpp` and `class Doors`:

```
class CfgPatches
{
	class <name>
	{
		units[] = {"Land_<name>"};
		weapons[] = {};
		requiredVersion = 0.1;
		requiredAddons[] = {"DZ_Data","DZ_Structures","DZ_Structures_Residential"};
	};
};
class CfgVehicles
{
	class HouseNoDestruct;
	class Land_<name>: HouseNoDestruct
	{
		scope = 2;
		displayName = "<display>";
		model = "\<game_prefix>\<name>.p3d";
		class Doors
		{
			class Doors1
			{
				displayName = "door 1";
				component = "Doors1";
				soundPos = "doors1_action";
				animPeriod = 1;
				initPhase = 0;
				initOpened = 0;
				soundOpen = "doorWoodFrontOpen";
				soundClose = "doorWoodFrontClose";
				soundLocked = "doorWoodFrontRattle";
				soundOpenABit = "doorWoodFrontOpenABit";
			};
		};
		class DamageSystem
		{
			class GlobalHealth
			{
				class Health
				{
					hitpoints = 1000;
				};
			};
			class DamageZones
			{
				class Doors1
				{
					class Health
					{
						hitpoints = 1000;
						transferToGlobalCoef = 0;
					};
					componentNames[] = {"Doors1"};
					fatalInjuryCoef = -1;
				};
			};
		};
	};
};
```

[DESIGN] `dayz_model_tools/modules/item_fit.py:167-202` — grip script (`<mod>_grips.c`) and `CfgMods`:

```
// DayZ Model Tools: hand pose for mod items (vanilla item of most similar shape)
modded class ModItemRegisterCallbacks
{
	override void RegisterOneHanded(DayZPlayerType pType, DayzPlayerItemBehaviorCfg pBehavior)
	{
		super.RegisterOneHanded(pType, pBehavior);
		pType.AddItemInHandsProfileIK("<cls>", "<asi>", pBehavior, "<anm>"); // grip as <src>
	}
}
```

```
class CfgPatches
{
	class <mod>_scripts
	{
		units[] = {};
		weapons[] = {};
		requiredVersion = 0.1;
		requiredAddons[] = {"DZ_Data","DZ_Scripts"};
	};
};
class CfgMods
{
	class <mod>_items
	{
		dir = "<mod>";
		name = "<mod>";
		type = "mod";
		dependencies[] = {"World"};
		class defs
		{
			class worldScriptModule
			{
				value = "";
				files[] = {"<mod>/<mod>_scripts/scripts/4_World"};
			};
		};
	};
};
```

[DESIGN] `dayz_model_tools/modules/item_fit.py:409-413` — economy file `cfgeconomycore_radek.xml`:

```
<ce folder="<mod>_ce">
	<file name="types.xml" type="types"/>
</ce>
```

[DESIGN] `dayz_model_tools/modules/item_fit.py:390-393` — `types.xml` entry per item:

```
	<type name="<name>">
		<nominal>4|10</nominal>
		<lifetime>3888000|14400</lifetime>
		<restock>0</restock>
		<min>max(1,nominal//2)</min>
		<quantmin>-1</quantmin>
		<quantmax>-1</quantmax>
		<cost>100</cost>
		<flags count_in_cargo="0" count_in_hoarder="0" count_in_map="1" count_in_player="0" crafted="0" deloot="0"/>
		<category name="<cat>"/>
		<usage name="<usage>"/>
	</type>
```

[DESIGN] `dayz_model_tools/modules/config_generator.py:102-108` — clothing `config.cpp`:

```
class CfgVehicles
{
	class Clothing_Base;
	class Clothing: Clothing_Base {};
	class <name>_Base: Clothing
	{
		scope = 0;
		displayName = "<title>";
		model = "<ground>";                 // by default \<name>\<name>_g.p3d
		inventorySlot[] = {"<slot>"};
		simulation = "clothing";
		itemInfo[] = {"Clothing","<slot>"};
		itemSize[] = {<x>,<y>};
		itemsCargoSize[] = {<x>,<y>};
		weight = <weight>;
		quickBarBonus = <n>;
		absorbency = <n>;
		heatIsolation = <n>;
		visibilityModifier = <n>;
		repairableWithKits[] = {2};
		repairCosts[] = {10};
		hiddenSelections[] = {"camo","zbytek"};
		class ClothingTypes
		{
			male = "<worn>";
			female = "<worn>";
		};
		class DamageSystem
		{
			class GlobalHealth
			{
				class Health { hitpoints = <n>; };
			};
		};
	};
	class <name>: <name>_Base
	{
		scope = 2;
	};
};
```

[DESIGN] literal tokens from `dayz_model_tools/CHANGELOG.md` (no full `config.cpp`/`model.cfg`/`.rvmat` blocks exist in
that file; only loose tokens):

- Injected LOD property: `author = SAPlugin` (on the Geometry LOD, or the first LOD if there is no Geometry); after
  binarizing it appears as `saplugin` (`dayz_model_tools/CHANGELOG.md:75-77`).
- Preview flag and folder: `DayZ_x64.exe -buldozer`; preview folder `P:\DMT_Buldozer` when `P:\` is mounted,
  otherwise `<temp dir>\DMT_Buldozer` (`dayz_model_tools/CHANGELOG.md:42`, `dayz_model_tools/CHANGELOG.md:41`,
  `dayz_model_tools/modules/buldozer.py:67-69`).
- Player rig: `P:\DZ\characters\bodies\player_testing.xob` (`dayz_model_tools/CHANGELOG.md:369`).
- Economy output: `<mod folder>_server\types.xml` + a line for `cfgeconomycore.xml` (`dayz_model_tools/CHANGELOG.md:55`).
- Mod output: `<DayZ>\@mod\addons` (`dayz_model_tools/CHANGELOG.md:56`).
- MLOD tags cited: `#UVSet#` (4-byte UV-set id when 0 faces), `#Selected#` (= `points + faces`)
  (`dayz_model_tools/CHANGELOG.md:247-248`, `dayz_model_tools/CHANGELOG.md:280-282`).
- Collections/copies: `DayZ Sleeve Fit Backup`, working copy `_DAYZ` (`dayz_model_tools/CHANGELOG.md:260`,
  `dayz_model_tools/CHANGELOG.md:271-272`).
- Accessory reference classes: `M4_Suppressor`, `ACOGOptic`, `M4_OEBttstck`, `M4_PlasticHndgrd`, `UniversalLight`
  (`dayz_model_tools/CHANGELOG.md:120`).
- Car part classes: `HatchbackDoors`, `Hood`, `Trunk` (`dayz_model_tools/CHANGELOG.md:139`).
- Item base classes: `BoxCerealCrunchin`, `WaterBottle`, `BandageDressing`, `PainkillerTablets`, `SmallProtectorCase`,
  `WoodenCrate`, `SeaChest` (`dayz_model_tools/CHANGELOG.md:48`).
- Vanilla building templates: `House_1W01`, `House_2W01` (`dayz_model_tools/CHANGELOG.md:168`); car templates:
  `OffroadHatchback`/Niva and `CivilianSedan`/Olga (`dayz_model_tools/CHANGELOG.md:174`,
  `dayz_model_tools/CHANGELOG.md:128`).
- Infected selections: `1a–34a`, `1c–8c`, `component01`, `component03`, `class=man`
  (`dayz_model_tools/CHANGELOG.md:320`).
- Animal selections: `1a–34a`, `Component01` (`dayz_model_tools/CHANGELOG.md:312`).
- Animal Memory: `aimpoint`, `camera`, `head`, `pilot`, `spine2` (`dayz_model_tools/CHANGELOG.md:313`).
- Weapon Memory (what it preserves): barrel muzzle/end, casings, `bolt`/`trigger` axis, `eye`, `bbox`, `invview`,
  `magazine` (`dayz_model_tools/CHANGELOG.md:307`).
- Item Memory: `boundingbox`, `ce_center`, inventory preview camera, throw point
  (`dayz_model_tools/CHANGELOG.md:51`).
- Memory points per asset (changelog): item/crate `boundingbox`, `ce_center`, inventory preview camera, throw point;
  weapon barrel muzzle/end, casings, `bolt`/`trigger` axis, `eye`, `bbox`, `invview`, `magazine`; animal `aimpoint`,
  `camera`, `head`, `pilot`, `spine2`; car wheel axes, suspension, steering, wheel, lights, mount points, template
  points per section; building door Memory (leaf, hinge) + template ones (`dayz_model_tools/CHANGELOG.md:51`,
  `dayz_model_tools/CHANGELOG.md:307`, `dayz_model_tools/CHANGELOG.md:313`, `dayz_model_tools/CHANGELOG.md:174`).

## Porting candidates

Algorithms worth lifting into a headless script. "Deps" is what the port would need; the add-on's own copy often uses
`bpy` only for convenience around a pure-geometry core.

- **`components_from_mesh` + `rebuild_components`** `[UPSTREAM-CODE]`
  - Solves: split a mesh into topologically connected pieces and emit one `componentNN` selection per piece, which
    Geometry/View/Fire need.
  - Input: vertex list and edge list (or a triangle list from which edges are derived).
  - Output: a list of vertex-index lists per component; optional per-vertex group id.
  - Deps: none (pure Python adjacency + DFS). Citations: `dayz_model_tools/modules/dayz_lod.py:59`,
    `dayz_model_tools/modules/dayz_lod.py:61-78`, `dayz_model_tools/addon.py:653-665`,
    `dayz_model_tools/addon.py:761-775`.

- **`box_mesh_from_points`** `[UPSTREAM-CODE]`
  - Solves: build a closed AABB box from a point cloud (collision/View/Fire box, or a template box).
  - Input: point cloud; per-axis min/max.
  - Output: 8 vertices + 6 quads in the literal order quoted above, face winding already inward for MLOD.
  - Deps: none. Citations: `dayz_model_tools/modules/dayz_lod.py:81`, `dayz_model_tools/modules/dayz_lod.py:83`,
    `dayz_model_tools/modules/dayz_lod.py:84`, `dayz_model_tools/modules/dayz_lod.py:86-93`.

- **Flat frame + unit detection** `[UPSTREAM-CODE]`
  - Solves: orient an imported weapon/melee model to the barrel and choose its scale without manual units.
  - Input: vertices, face normals/areas, a template length.
  - Output: a frame (axes) and a scale factor; falls back to PCA with >0.97 axis snapping.
  - Deps: numpy (vectorised normals/areas). Citations: `dayz_model_tools/modules/weapon_fit.py:114-143`,
    `dayz_model_tools/modules/weapon_fit.py:182-194`, `dayz_model_tools/modules/melee_fit.py:60-64`,
    `dayz_model_tools/modules/weapon_fit.py:257`, `dayz_model_tools/modules/weapon_fit.py:260-267`.

- **Animal memory-point recipe** `[UPSTREAM-CODE]` fractions / `[INFERRED]` positions
  - Solves: place the five animal Memory points from the bbox and a head direction.
  - Input: bbox min/max, `forward_axis` ∈ `X+`, `X-`, `Y+`, `Y-`.
  - Output: five named points with the fractions quoted in the Memory section.
  - Deps: none. Citations: `dayz_model_tools/modules/dayz_lod.py:96`, `dayz_model_tools/modules/dayz_lod.py:98`,
    `dayz_model_tools/modules/dayz_lod.py:100-108`, `dayz_model_tools/modules/dayz_lod.py:110-115`,
    `dayz_model_tools/modules/dayz_lod.py:117-123`.

- **`mesh_closed_info` / boundary-edge count** `[UPSTREAM-CODE]`
  - Solves: decide whether a View/Fire mesh is closed (non-manifold edge count == 0).
  - Input: edges with their face references.
  - Output: boundary/loose/non-manifold counts and a boolean `closed`.
  - Deps: none (or bmesh if reading a `.blend`). Citations: `dayz_model_tools/addon.py:235-247`,
    `dayz_model_tools/addon.py:991-997`.

- **Weight byte codec + selection map** `[UPSTREAM-CODE]`
  - Solves: round-trip Object Builder named-selection weights between an 8-bit byte and a float, and serialise the
    selection map.
  - Input: byte per vertex / float per vertex; selection names.
  - Output: float weights / bytes; JSON `[{name,w,f}]`.
  - Deps: none (JSON in stdlib). Citations: `dayz_model_tools/addon.py:261-275`,
    `dayz_model_tools/addon.py:365-374`.

- **Proxy strip and remap** `[UPSTREAM-CODE]`
  - Solves: remove `proxy:` geometry from a generated Memory/Fire LOD while keeping every parallel array consistent.
  - Input: points, faces, point flags, mass, UV sets, selection map, sharp edges.
  - Output: cleaned points/faces/UVs/weights/selections with new indices.
  - Deps: none for a pure index remap; bmesh only if operating inside Blender. Citation:
    `dayz_model_tools/addon.py:431-493`.

- **Voxel collision + greedy boxes** `[UPSTREAM-CODE]`
  - Solves: turn a building mesh into 10 cm collision voxels and merge them into boxes, excluding walkable steps.
  - Input: triangles, voxel size (0.1/0.2 m), walkable rule (height ≤0.45 m, footprint ≥0.2 m).
  - Output: a list of inclusive boxes for Geometry; separate top-face set for Roadway.
  - Deps: numpy (recommended for the voxel fill); pure Python possible but slow. Citations:
    `dayz_model_tools/modules/building_fit.py:261-297`, `dayz_model_tools/modules/building_fit.py:300-314`,
    `dayz_model_tools/modules/building_fit.py:523-527`, `dayz_model_tools/modules/building_fit.py:556-560`;
    Roadway top faces `dayz_model_tools/modules/building_fit.py:360-367`, default voxel size
    `dayz_model_tools/modules/building_fit.py:495`.

- **Roadway + stair-to-ramp** `[UPSTREAM-CODE]`
  - Solves: emit walkable floor faces with 1.8 m clearance and convert stair chains into a ramp so characters climb.
  - Input: occupied voxels, material/surface tags.
  - Output: Roadway faces with UV 0..1 at `3.0e15`, plus ramp faces textured `concrete_stairs_int`.
  - Deps: numpy (voxel/rectangle grouping). Citations: `dayz_model_tools/modules/building_fit.py:21`,
    `dayz_model_tools/modules/building_fit.py:360-389`, `dayz_model_tools/modules/building_fit.py:392-422`,
    `dayz_model_tools/modules/building_fit.py:425-442`.

- **Item grip matching** `[UPSTREAM-CODE]` values / `[INFERRED]` portability
  - Solves: pick the closest vanilla holding pose/transform for a new item.
  - Input: item point cloud + triangles, `resources/item_grips.json` references.
  - Output: template name, P→P′ transform, error in metres.
  - Deps: numpy + `weapon_fit.surface_points` + `melee_fit._rotations` (both present in this tree).
    Citations: `dayz_model_tools/modules/item_fit.py:92-101`, `dayz_model_tools/modules/item_fit.py:116-149`.

- **Sleeve selection (boundary loop + geodesic Dijkstra + corridor)** `[UPSTREAM-CODE]`
  - Solves: isolate the sleeve region of a clothing mesh for auto-fit, without hand-painting it.
  - Input: mesh vertices/edges/faces, shoulder-elbow-wrist marker polyline, connected components.
  - Output: a vertex set for the sleeve.
  - Deps: bpy/numpy for a Blender port; the graph part is pure Python + `heapq`. Citations:
    `dayz_model_tools/addon.py:1288-1327`, `dayz_model_tools/addon.py:1330-1354`,
    `dayz_model_tools/addon.py:1807-1869`, `dayz_model_tools/addon.py:1871-1991`.

- **Clothing uniform-fit scale** `[UPSTREAM-CODE]`
  - Solves: rescale a garment to a body with the height-dominant 82/18 blend and type-specific Z alignment.
  - Input: bounding-box ratios `rx,ry,rz`, strength, margin.
  - Output: a uniform factor and a Z alignment rule.
  - Deps: none. Citation: `dayz_model_tools/addon.py:1213-1261`.

- **`config.cpp` / `model.cfg` text builders** `[UPSTREAM-CODE]`
  - Solves: emit the templates above from a settings object (asset type, slots, sections, animations).
  - Input: settings dict + section/animation lists.
  - Output: text.
  - Deps: none. Citations: `dayz_model_tools/addon.py:852-864`, `dayz_model_tools/addon.py:884-922`,
    `dayz_model_tools/addon.py:924-982`, `dayz_model_tools/addon.py:966-982`.

- **FBX 6/ASCII → FBX 7.4 binary converter** `[UPSTREAM-CODE]`
  - Solves: let a modern importer read old FBX 6 / ASCII files (Noesis/XNALara/3ds Max 2009).
  - Input: an `.fbx` file.
  - Output: a binary 7400 `.fbx`.
  - Deps: none beyond stdlib binary parsing (large surface: node graph, `Properties60`→`Properties70`, connections,
    `UnitScaleFactor`). Citations: `dayz_model_tools/modules/fbx_compat.py:1-8`,
    `dayz_model_tools/modules/fbx_compat.py:260-374`, `dayz_model_tools/modules/fbx_compat.py:417-436`.

- **Blender→MLOD export writer (reference)** `[UPSTREAM-CODE]`
  - Solves: the per-object transform stack a bespoke exporter needs: reflected winding, inverse-transpose negated
    normals, 7-decimal dedupe, V-flipped UVs, 8 layers.
  - Input: evaluated mesh, world matrices, material custom props.
  - Output: MLOD points/faces/normals/UVs/materials.
  - Deps: bpy on the input side; the math is portable. This pack already has `py3d` for the file codec, so the add-on is a
    reference for the transform rules, not a reason to write another codec. Citations:
    `dayz_model_tools/modules/p3d_blender.py:16-50`.

## Conflicts with this skill

- **Per-LOD vertex budget: the pack's measured ceiling governs, not the add-on's 65535.** The add-on uses a fixed
  `65535` limit with a `60000` simplification target, counting `vertex × UV × normal` triplets
  `[UPSTREAM-CLAIM]` (`dayz_model_tools/CHANGELOG.md:146`; also `dayz_model_tools/CHANGELOG.md:146` in the threshold table).
  This pack has a **measured** ceiling of **46.133** resolved vertices on one model, and it is model-dependent (×1.4205 on
  one helicopter, ×1.46 on another), so a hardcoded `RESOLVED_LIMIT = 65535` is wrong and non-portable. Where the add-on's
  number and this pack's measurement disagree, **use the pack's** and gate on `binarize`'s `Too many vertices` verdict.
  Citation for the pack measurement: [`dayz-vehicles/SKILL.md`](../../dayz-vehicles/SKILL.md) (line 546 and the
  `binarize-vertex-budget` section).
- **Normal-map green channel: the add-on always flips, this pack flips only when needed.** The add-on calls
  `_save_png(normal, png, True, calm=calm)` unconditionally (`dayz_model_tools/modules/rvmat_builder.py:298`,
  `dayz_model_tools/modules/clothing_package.py:306`), while this pack's host skill states the DayZ OpenGL (Y-up)
  convention and "flip green channel if needed", and the texture skill governs its `_nohq` output by measuring the
  source convention first. Decide per map by the texture skill's criterion, not by the add-on's unconditional flip.
- **View/Fire box LODs carry no `autocenter=0`, against this pack's rule for every collision LOD.** The add-on's
  box emitters call `_box_lod(..., 'VIEW_GEOMETRY', 6.0e15)` and `_box(..., 'FIRE_GEOMETRY', 7.0e15)` with no
  properties argument (default `props=()`), while their Geometry boxes do receive `autocenter=0`
  (`dayz_model_tools/modules/weapon_fit.py:765-768`, `dayz_model_tools/modules/clothing_package.py:251-254`).
  This pack requires `autocenter=0` on **every** collision LOD, View and Fire included
  ([`dayz-model-pipeline/SKILL.md`](../../dayz-model-pipeline/SKILL.md) Rule 16). When building View/Fire from
  these emitters, add the property per that rule instead of copying the add-on's empty property set.
- **Not a conflict, recorded so it is not mistaken for one:** the add-on's six-LOD visual profile
  `[1.00, 0.80, 0.60, 0.40, 0.25, 0.12]` differs from this pack's three-LOD `0.50, 0.25, 0.12` recipe; it is a different
  scheme, not a contradiction. Pick one per asset and gate the result.

## Not verified

- **Vertex budget** — see Conflicts. The pack's 46.133 measurement must be re-checked per model with `binarize` before
  trusting any count derived from this add-on's 65535/60000.
- **Ladder implementation** — the `dayz.prepare_asset` operation in
  `dayz_model_tools/modules/asset_workflow_blender.py:77-86` creates the empty ladder named groups in View
  Geometry and Memory (and `class=house` in Geometry); what remains unverified is the placement, since the user
  must assign the memory-point positions by hand.
- **Which config template actually runs** — `model_cfg_text`, `config_cpp_text` and `clothing_config_cpp_text` are
  reassigned to `modules/config_generator.py` at `dayz_model_tools/addon.py:986-989`; that module is present in this
  tree and was compared with the `addon.py` copies (see the GLOVES preset difference), but which copy Blender loads at
  runtime was not executed here.
- **Internal `scope` contradiction for buildings** — `building_fit` uses `scope=2` (`dayz_model_tools/modules/building_fit.py:707`)
  while `config_generator` uses `scope=1` (`dayz_model_tools/modules/config_generator.py:124`). This is an internal
  inconsistency of the add-on, not a conflict with this skill; the pack's `HouseNoDestruct`/`scope` guidance in
  `dayz-doors` should decide.
- **Special LODs ignore "export visible only"** — stated in the changelog (`dayz_model_tools/CHANGELOG.md:292-293`); confirm
  on a real weapon export before relying on it.
- **`#UVSet#` = 4-byte UV-set id for 0-face LODs** — changelog claim (`dayz_model_tools/CHANGELOG.md:247`,
  `dayz_model_tools/CHANGELOG.md:275`); read back a binarized P3D to confirm before encoding it.
- **Normal-map green channel** — the add-on always flips green when it writes `_nohq`
  (`dayz_model_tools/modules/rvmat_builder.py:298`, `dayz_model_tools/modules/clothing_package.py:306`), whatever the
  source convention. Measure the source convention before porting the flip.
- **`camo1` single-selection simplification** — where the add-on writes a single `camo1` selection over the whole
  mesh, treat it as its own simplification, not as a replacement for the vanilla `camoMale`/`camoFemale` scheme.
- **Packaged JSON/P3D resources** — `resources/weapon_templates.json`, `vehicle_templates.json`, `optics_vanilla.json`,
  `item_grips.json`, `DayzSkeleton.p3d`, `WeaponSpecialLODs.p3d`, `InfectedSpecialLODs.p3d` derive from Bohemia assets.
  Only their schema is described here (at most five example rows per table); do not treat their contents
  as redistributable.
- **Docs claims** — the automatic texture search, unit conversion, centring and "inward faces flipped on export" are the
  add-on's documentation (`dayz_model_tools/docs/en/import.html`), not observations by this pack.
- **Test statistics** — the numbers in "Assorted literal thresholds" (74/75, 14×64, 0.7°, etc.) are the author's own test
  results, unverified here.
- **Documentation citations without line numbers** — claims taken from the `.html` docs are cited by file only, since
  those files have no stable line numbering.



