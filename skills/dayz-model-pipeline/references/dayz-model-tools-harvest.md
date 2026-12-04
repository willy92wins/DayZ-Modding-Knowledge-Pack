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

## What is worth taking

- A complete, working reference exporter from a Blender scene to MLOD: per-object reflected winding (determinant < 0),
  inverse-transpose normals negated and deduplicated to 7 decimals, V-flipped UVs, up to 8 UV layers, materials carried
  by custom properties (`dayz_texture`, `dayz_rvmat`).
- LOD typing driven by object **name** before the custom property, and a special-resolution table that extends the
  pack's: it adds the names `GEOMETRY_BUOYANCY`, `GEOMETRY_PHYSX` and `PATHS`.
- Auto-generation recipes for Geometry / Memory / LandContact, and per-asset LOD templates for animal, infected and
  weapon — including the naming and memory-point catalogues the pack lacks.
- A selection model stored in vertex groups (a face belongs when **all** its vertices carry weight) with a documented
  byte-inverted weight encoding, plus proxy stripping that remaps every per-vertex and per-face array.
- Building collision built from **10 cm voxels merged into greedy boxes**, with a Roadway pass (1.8 m clearance) and a
  stair-to-ramp detector — all three new to this pack.
- Clothing auto-fit (sleeve boundary loops + geodesic Dijkstra) and item grip matching against vanilla references
  (24 rotations, symmetric near-ties) — geometry algorithms that can be ported to a headless script.
- `config.cpp` / `model.cfg` generators for static items, containers, buildings with doors, clothing and items, with
  literal templates and parent/scope rules per asset type.
- Several Blender 4.2+/5.x stability lessons (clear modifiers, unparent keeping `matrix_world`, `slot.link='DATA'`) that
  avoid a depsgraph `EXCEPTION_ACCESS_VIOLATION`.

## Import: formats, units, centering, troubleshooting

- **Formats the add-on documents as importable** `[UPSTREAM-CLAIM]`: binary and ASCII FBX (new and old FBX 6), OBJ,
  glTF/GLB, DAE (Collada), 3DS, X3D/WRL, STL, PLY, Alembic, USD, `.blend`; XNALara `.mesh.ascii`, DayZ P3D; ZIP/7Z/RAR
  archives even nested (7-Zip or WinRAR for 7Z/RAR). Citation: `dayz_model_tools/docs/en/import.html`.
- **Automatic import behaviour** `[UPSTREAM-CLAIM]`: textures are searched by material/object name in the model folder,
  its subfolders and `textures`; cm/mm/1:100 units are converted to metres; buildings and vehicles are centred on the
  ground, weapons and knives at the centre, clothing stays where it is; inward faces are flipped on export and an
  over-detailed LOD is simplified under the binarize limit; with several buildings the one chosen in the Model field is
  used. Citation: `dayz_model_tools/docs/en/import.html`.
- **FBX 6.x reconstruction to FBX 7.4 binary** `[UPSTREAM-CODE]`: Blender's importer rejects ASCII 7.x and FBX 6.x;
  `fbx_compat` converts them to binary 7400 — FBX 6 `Model` becomes `Model` + `Geometry` + `NodeAttribute`, numeric ids,
  `Properties60` → `Properties70`, connections by id; textures hanging off the model become the material's
  `DiffuseColor`; video → texture via `Media`; default `UnitScaleFactor` 1.0 (cm). FBX 5 (version < 6000) is rejected.
  Citations: `dayz_model_tools/modules/fbx_compat.py:1-8`, `dayz_model_tools/modules/fbx_compat.py:260-374`,
  `dayz_model_tools/modules/fbx_compat.py:417-436`.
- **Flat frame before PCA** `[UPSTREAM-CODE]`: when faces are supplied, the fitter first tries to derive axes from the
  large **flat faces**. In a pistol the mass (the grip) drags the PCA off by 6–14°, while the sides and the top edge of
  the slide keep the barrel direction. `_flat_frame` scores normals by area and requires ≥0.2 of aligned area; otherwise
  it returns `None` and the caller falls back to PCA (SVD) with snapping of near-straight axes (>0.97). Citations:
  `dayz_model_tools/modules/weapon_fit.py:114-143`, `dayz_model_tools/modules/weapon_fit.py:186-194`.
- **Model unit detection — melee and firearm paths differ** `[UPSTREAM-CODE]`: in the melee path
  (`melee_fit.orient`) the factor minimising `|log(length*factor/template_length)|` over
  `(1.0, 0.1, 0.01, 0.001, 0.0254, 0.3048)` is tried first; if the scaled length then lies outside
  `0.4×…2.5×` the template length, the scale is forced to `template_length/length`. In the firearm path
  (`weapon_fit._place`) no factor is tried while the length ratio is in range: only if
  `length/template_length` lies outside `0.4…2.5` is a discrete factor chosen from
  `(1.0, 0.01, 0.001, 0.0254, 0.1, 0.3048, 10.0, 100.0)` by the same log-distance rule, so size differences from the
  template are preserved. Citations: `dayz_model_tools/modules/melee_fit.py:60-64`,
  `dayz_model_tools/modules/weapon_fit.py:257`, `dayz_model_tools/modules/weapon_fit.py:260-267`.
- **Very small model scaled up** `[UPSTREAM-CLAIM]`: a model received at 1:100 (a 5 cm car) is enlarged to **2.5–15 m**;
  before this change the wheels were not found. Citation: `dayz_model_tools/CHANGELOG.md:151`.
- **Model below 2 cm scaled ×100; textures on another drive by name** `[UPSTREAM-CLAIM]`: a model below 2 cm (wrong
  units) is enlarged ×100; textures on another drive are searched by name in the model folder (also Sketchfab
  `source/` + `textures/`). Citation: `dayz_model_tools/CHANGELOG.md:163`.
- **Auto-centering on import by asset type** `[UPSTREAM-CLAIM]`: buildings and cars get their footprint centre at the
  origin and their base on the ground; weapons and knives centre at the origin; clothing does not move (it must stay in
  place relative to the body). Downloaded models are often metres from the centre; the import report states how far it
  moved. Tested on a house offset 30×20×5 m. Citation: `dayz_model_tools/CHANGELOG.md:111`.
- **Building orientation/normalisation** `[UPSTREAM-CODE]`: `orient()` detects units by extent (`>2000` → mm ×0.001,
  `>150` → cm ×0.01), estimates the dominant angle of the vertical faces (area-weighted histogram, 90 bins) and rotates
  to align walls to the axes; then centres the footprint in x/z and puts the floor at y=0. It stores the forward
  source→output transform in `log['_to_output']`; the build code inverts that matrix to return the finished LODs to
  the source model's position in Blender. Citations:
  `dayz_model_tools/modules/building_fit.py:86-107`, `dayz_model_tools/modules/building_fit.py:575-583`.
- **Installation requirements** `[UPSTREAM-CLAIM]`: the add-on requires Blender 3.6, DayZ Tools (Steam → Library →
  Tools), the `P:` drive mounted from DayZ Tools → Workdrive → Mount, and DayZ; it installs as a zip without unpacking;
  it locates DayZ and DayZ Tools via the registry, all Steam libraries and all drives, with a manual "Search all
  drives". Citation: `dayz_model_tools/docs/en/instalace.html`.
- **Import / build troubleshooting** `[UPSTREAM-CLAIM]`: from the add-on's own problem list — FBX "Version 6100
  unsupported" → try an XNALara `.mesh.ascii` in the same folder; "Model has no texture" → put textures next to the
  model or in `textures/` named albedo/basecolor/diffuse/normal; an unrigged jacket with arms down comes out inflated →
  use a rigged model or a T-pose; a helmet rotated 90° → straighten it; a 180° turn is fixed with "Model faces
  backwards"; "Build: Permission denied" → DayZ has the mod open, close it; car wheels not found → they must be separate
  meshes; doors not found or a wall that rotates → mark them by hand; Geometry beside the building → update (it is
  centred on import since 1.32.2); invisible weapon → fixed in 1.32.0; too many vertices → the plugin simplifies the
  LOD. Citation: `dayz_model_tools/docs/en/problemy.html`.

## LOD inventory, typing, resolution and decimation

- **LOD type inferred from the object name, with priority over the property** `[UPSTREAM-CODE]`: normalise
  `name.lower().replace('_',' ')` and test in order `'fire geometry'` → FIRE_GEOMETRY, `'view geometry'` →
  VIEW_GEOMETRY, regex `(^|\s)memory($|\s|\[)` → MEMORY, `'landcontact'`/`'land contact'` → LANDCONTACT, regex
  `(^|\s)geometry($|\s|\[)` → GEOMETRY; otherwise use `obj.dayz.lod_type`, else `RESOLUTION`. Fire/View are tested
  before Geometry deliberately. Citations: `dayz_model_tools/modules/dayz_lod.py:28`,
  `dayz_model_tools/modules/dayz_lod.py:30-45`, `dayz_model_tools/addon.py:100-124`,
  `dayz_model_tools/CHANGELOG.md:286-287` (name recovery added to the exporter).
- **Minimal set of "exportable" LODs by name** `[UPSTREAM-CODE]`: accept any mesh marked `is_lod` (including a
  `RESOLUTION` LOD so marked); for unmarked meshes, accept only an inferred name in
  `{GEOMETRY, MEMORY, VIEW_GEOMETRY, FIRE_GEOMETRY, LANDCONTACT}` — the name-inferred set never yields `RESOLUTION`.
  Citations: `dayz_model_tools/modules/dayz_lod.py:48-56`, `dayz_model_tools/addon.py:126-135`.
- **Which objects are exportable** `[UPSTREAM-CODE]`: `lod_objects_from_candidates` takes only `MESH` objects that are
  marked `obj.dayz.is_lod` or whose name infers a type in `special_res`. Citation:
  `dayz_model_tools/modules/p3d_blender.py:89-97`.
- **A special LOD's resolution is set by the name, not the object property** `[UPSTREAM-CODE]`: on export, if
  `infer_lod_type(obj)` is in `special_res`, force `resolution = special_res[name]`, overriding
  `obj.dayz.lod_resolution`; the same applies when sorting objects by resolution. Citations:
  `dayz_model_tools/modules/p3d_blender.py:53-56`, `dayz_model_tools/modules/p3d_blender.py:106-110`.
- **Special LOD resolution table (`SPECIAL_RES`)** `[UPSTREAM-CODE]`, citation `dayz_model_tools/addon.py:40-44`
  (reassigned at `dayz_model_tools/addon.py:140` in runtime). Seven values match this pack's table; the bold names are
  new here:

| LOD | Resolution |
|---|---|
| GEOMETRY | 1.0e13 |
| `GEOMETRY_BUOYANCY` | 2.0e13 |
| `GEOMETRY_PHYSX` | 4.0e13 |
| MEMORY | 1.0e15 |
| LANDCONTACT | 2.0e15 |
| ROADWAY | 3.0e15 |
| `PATHS` | 4.0e15 |
| HITPOINTS | 5.0e15 |
| VIEW_GEOMETRY | 6.0e15 |
| FIRE_GEOMETRY | 7.0e15 |

- **LOD type recomputed from the resolution** `[UPSTREAM-CODE]`: `set_lod_props` sets `obj.dayz.is_lod=True`,
  `obj.dayz.lod_resolution=float(res)`, `obj.dayz.lod_type=lod_type(float(res))` — the type comes from the number, not
  the name. Citation: `dayz_model_tools/addon.py:318-319`.
- **Canonical special resolutions on export** `[UPSTREAM-CLAIM]`: Geometry, Memory, View Geometry and Fire Geometry
  always receive the canonical DayZ resolution on export (not whatever the object carries). In weapon export the special
  LODs are exported **even with "Export only visible LODs"** enabled. Citation: `dayz_model_tools/CHANGELOG.md:292-293`.
- **Find an existing LOD by level, type or resolution (±1e-6)** `[UPSTREAM-CODE]`: `find_existing_lod` walks meshes with
  `dayz.is_lod` and returns the first matching `obj.get('dayz_lod_level')==level`, `obj.dayz.lod_type==lod_type_name`,
  or `abs(resolution_obj - resolution) < 1e-6`. Citations: `dayz_model_tools/modules/dayz_lod.py:15-25`,
  `dayz_model_tools/addon.py:84-94`, `dayz_model_tools/modules/ui_panels_blender.py:71` (UI states "an existing LOD is
  never duplicated").
- **Generators never duplicate LODs; the validator warns about duplicates** `[UPSTREAM-CLAIM]`: the README states
  that if a Geometry, Memory, LandContact, View Geometry, Fire Geometry or a visual LOD 0–5 already exists, the
  plugin leaves it and creates only what is missing. In the code this holds for the visual-LOD and Memory/LandContact
  generators, but the View/Fire operator replaces an existing LOD and the Geometry operator removes and recreates an
  existing one for infected/animal assets. Citation: `dayz_model_tools/README.md:5`,
  `dayz_model_tools/README.md:48`; code: `dayz_model_tools/modules/dayz_lod_blender.py:67-69`,
  `dayz_model_tools/modules/dayz_lod_blender.py:92-94`.
- **Visual LOD generation 0–5** `[UPSTREAM-CODE]`: `dayz.generate_res_lods` copies the mesh and applies Decimate with
  ratios `[1.00, 0.80, 0.60, 0.40, 0.25, 0.12]`; each checkbox `lod_generate_0..5` enables one; it skips and reports any
  LOD that already exists by level or resolution. Citations: `dayz_model_tools/modules/dayz_lod_blender.py:22-25`,
  `dayz_model_tools/modules/dayz_lod_blender.py:28`, `dayz_model_tools/modules/dayz_lod_blender.py:29`,
  `dayz_model_tools/modules/dayz_lod_blender.py:32-36`.
- **Visual LOD profile by percentage** `[UPSTREAM-CLAIM]`: visual LOD 0–5 = **100 %, 80 %, 60 %, 40 %, 25 %, 12 %**; the
  generator creates only the marked, missing LODs and never duplicates. View Geometry ≈ 70 % of polygons removed; Fire
  Geometry the same simplification plus an optional penetration RVMat. Citations: `dayz_model_tools/README.md:34`,
  `dayz_model_tools/README.md:48`, `dayz_model_tools/README.md:36-37`.
- **UI label vs settings ratios** `[UPSTREAM-CODE]`: the panel labels LOD0..5 as 100/80/60/40/25/12 % and the
  generator in this tree applies exactly the hard-coded list `[1.00, 0.80, 0.60, 0.40, 0.25, 0.12]` as
  `modifier.ratio`; the separate settings `lod2_ratio=0.55`, `lod3_ratio=0.25`, `lod4_ratio=0.08` are defined in
  `__init__.py` but are not read by that generator. Citations: `dayz_model_tools/__init__.py:204-212`,
  `dayz_model_tools/modules/ui_panels_blender.py:61-70`, `dayz_model_tools/modules/dayz_lod_blender.py:28-36`,
  `dayz_model_tools/modules/dayz_lod_blender.py:48-52`.
- **Copying a visual LOD: clear modifiers, unparent keeping matrix, force `slot.link='DATA'`** `[UPSTREAM-CODE]`: on
  copying, the operator clears `obj.modifiers` (especially an `Armature` inherited from clothing), sets
  `obj.parent=None` keeping `matrix_world`, and for each material slot tries `slot.link='DATA'`; a Decimate modifier
  is then applied only when the LOD's ratio is below 0.999. The comment warns that otherwise the Blender 4.2+/5.x
  depsgraph can fall over (`EXCEPTION_ACCESS_VIOLATION`). Citation:
  `dayz_model_tools/modules/dayz_lod_blender.py:37-52`.
- **View/Fire Geometry as a 30 % decimated copy** `[UPSTREAM-CODE]`: `simplified_copy_from_source` copies the source
  mesh, sets the requested LOD resolution, clears modifiers (mainly Armature), nulls `parent` keeping `matrix_world`,
  forces `material_slot.link='DATA'` and deletes the `p3d_mass` attribute; if it has >12 polygons it adds a `DECIMATE`
  `COLLAPSE` modifier with `ratio=0.30` and `use_collapse_triangulate=False`, applies it, then calls
  `rebuild_components`. Removing the rig and unifying slots avoids a Blender 4.2+/5.x depsgraph
  `EXCEPTION_ACCESS_VIOLATION`. Citation: `dayz_model_tools/addon.py:777-812`.
- **Weapon LOD ratios and moving-part decimation ×2.5** `[UPSTREAM-CODE]`:
  `LOD_RATIOS=((1.0,1.0),(2.0,0.5),(3.0,0.25),(4.0,0.12),(5.0,0.06))`; each listed ratio is first multiplied by the
  vertex-budget scale `cap` from `budget_scale(parts)`, and the written resolution is `resolution−1.0`
  (the 1.0 entry writes 0.0, the 2.0 entry writes 1.0, and so on). Inside `_lod_from_parts`, parts other than the
  static body (`part != 'zbytek'`) are decimated with `ratio*2.5` (capped at 1.0) so small moving parts do not
  disappear; the static body uses the ratio as passed. Citations: `dayz_model_tools/modules/weapon_fit.py:20`,
  `dayz_model_tools/modules/weapon_fit.py:561-572`, `dayz_model_tools/modules/weapon_fit.py:753-763`.
- **Box LODs for weapons: magic resolutions** `[UPSTREAM-CODE]`: GEOMETRY `1.0e13`, VIEW_GEOMETRY `6.0e15`,
  FIRE_GEOMETRY `7.0e15`. GEOMETRY copies the properties of the template's first GEOMETRY LOD, falling back to
  `[('autocenter','0')]` only when the template has no such LOD, and carries per-vertex mass `mass/8`; FIRE uses
  `rvmat='dz\data\data\penetration\metalplate.rvmat'`. MEMORY is emitted at resolution `1.0e15` with `autocenter=0`.
  The VIEW_GEOMETRY and FIRE_GEOMETRY boxes are emitted with no properties, so they carry no `autocenter` — that
  diverges from this pack's host-skill rule (Rule 16) requiring `autocenter=0` on every collision LOD; add the property when
  building View/Fire from this recipe. Citations: `dayz_model_tools/modules/weapon_fit.py:587-609`, `dayz_model_tools/modules/weapon_fit.py:765-768`,
  `dayz_model_tools/modules/weapon_fit.py:800-805`.
- **Melee LODs derived from the template's face count** `[UPSTREAM-CODE]`: only the template's `RESOLUTION` LODs are
  used. Per LOD, by list index (index 0 → target ratio 1.0; later indices → `min(1.0, max(0.02, faces/top))` where
  `top` is the first template LOD's face count), and if the model's own face count times that ratio falls below half
  the template LOD's face count the ratio is raised to `min(1.0, faces/max(own,1))`. That target ratio is then passed
  to `_lod_from_parts` as `ratio/2.5`; because the melee body is the single static part `zbytek`, the ×2.5 moving-part
  compensation inside `_lod_from_parts` does not apply to it, so the static body is decimated at `ratio/2.5` (0.4 for
  the index-0 LOD). The written resolution and the object name come from each template LOD's own `resolution` value,
  independently of the list index. Citation: `dayz_model_tools/modules/melee_fit.py:104-110`;
  `_lod_from_parts` compensation at `dayz_model_tools/modules/weapon_fit.py:561-572`.
- **Building check thresholds** `[UPSTREAM-CODE]`: warn if `size.max()>80` (building >80 m), `size.max()<2` (units),
  `len(polygons)>300000` (lower LODs will be simplified a lot), `door_share>0.5` (doors cover >50 % → probably the whole
  building was marked), or if a door is not a vertical plate: `s[1]<0.5` (height <0.5 m) or `min(s[0],s[2])>0.4`.
  Citations: `dayz_model_tools/modules/model_check.py:71`, `dayz_model_tools/modules/model_check.py:72`,
  `dayz_model_tools/modules/model_check.py:76`, `dayz_model_tools/modules/model_check.py:77`,
  `dayz_model_tools/modules/model_check.py:79`, `dayz_model_tools/modules/model_check.py:80`,
  `dayz_model_tools/modules/model_check.py:81`.
- **Closed-mesh validation for View/Fire** `[UPSTREAM-CODE]`: `mesh_closed_info` uses bmesh with `boundary` = edges with
  1 face, `loose` = edges with 0 faces, `nonmanifold` = edges with !=2 faces, and declares `closed = (nonmanifold==0)`.
  `_geometry_boundary_edge_count` (for the validator) counts `len(edge.link_faces)!=2`. The option
  `special_geometry_check_closed` (default True) runs this after creating View/Fire. Citations:
  `dayz_model_tools/addon.py:235-247`, `dayz_model_tools/addon.py:991-997`, `dayz_model_tools/__init__.py:195-199`.
- **Ground-model LOD set for clothing (`_g`)** `[UPSTREAM-CODE]`: `GROUND_LODS=((0.0,1.0),(1.0,0.55),(2.0,0.3),(3.0,0.12))`;
  the ground model also carries `GEOMETRY` at `1.0e13` built with `_box(..., mass=1.0)` (the mass argument is spread
  as `mass/8` per vertex in the `p3d_mass` attribute), a `MEMORY`, `VIEW_GEOMETRY` at `6.0e15`
  and `FIRE_GEOMETRY` at `7.0e15`. Citations: `dayz_model_tools/modules/clothing_package.py:18`,
  `dayz_model_tools/modules/clothing_package.py:177-188`, `dayz_model_tools/modules/clothing_package.py:241-256`.
- **LOD properties: `lodnoshadow`, `autocenter`** `[UPSTREAM-CODE]`: the worn LOD0 and the ground LOD0 carry
  `lodnoshadow=1` and `autocenter=0`; the other visual (`RESOLUTION`) LODs — the worn LOD1–4, the ground LOD1–3
  and the worn pilot at resolution `1100.0` — carry no properties. Among the special LODs, the worn `_GEOM`
  (`GEOMETRY`), the ground `_g_geo` (`GEOMETRY`) and the ground Memory (`_g_mem`, built by `_memory`) each carry
  `autocenter=0`, while the ground `_g_view` (`VIEW_GEOMETRY`) and `_g_fire` (`FIRE_GEOMETRY`) boxes carry no
  properties. Those two boxes therefore carry no `autocenter`, which diverges from this pack's host-skill rule
  (Rule 16) requiring `autocenter=0` on every collision LOD; add the property when building View/Fire from this recipe.
  `_set_lod` sets `dayz.is_lod`, `lod_type`, `lod_resolution` and clears/fills `properties`. Citations:
  `dayz_model_tools/modules/clothing_package.py:159-163`, `dayz_model_tools/modules/clothing_package.py:197-203`,
  `dayz_model_tools/modules/clothing_package.py:206-215`, `dayz_model_tools/modules/clothing_package.py:248-254`.

## Writing the P3D: axes, winding, normals, UVs, materials, tags

- **Closed-piece normal repair happens only on the temporary mesh** `[UPSTREAM-CODE]`: if the mesh lacks the
  `p3d_corner_normal` attribute and has at least one polygon, a `bmesh` is built from the evaluated mesh,
  `weapon_fit.fix_closed_normals(bm)` is called (flips closed pieces outward) and, if it changed anything, it is
  written to the temporary mesh; the user's object is not modified (closed pieces with inward faces would appear
  inside-out in game). Citation: `dayz_model_tools/modules/p3d_blender.py:16-24`.
- **Mirrored object (determinant < 0) reverses face order on export** `[UPSTREAM-CODE]`: `order = reversed` if
  `world.determinant()<0`, otherwise `rev` (the identity reorder in `addon.py`); applied to the loops and vertices of
  each polygon (mirrored object: without flipping, faces would be inside-out). Citations:
  `dayz_model_tools/modules/p3d_blender.py:27`, `dayz_model_tools/modules/p3d_blender.py:39`,
  `dayz_model_tools/addon.py:253-257`.
- **Exported normals: inverse-transpose, negated sign, deduplicated to 7 decimals** `[UPSTREAM-CODE]`:
  `normal_matrix = world.to_3x3().inverted_safe().transposed()`; if no preserved normals,
  `from_bl((normal_matrix @ -loop.normal).normalized())` (the negative sign is the code comment's convention: P3D
  stores normals reversed/inward, as in vanilla models). Normals are deduplicated by key
  `tuple(round(float(v),7) for v in normal)` and indexed per loop. When there is no preserved-normal attribute and
  the mesh object exposes `calc_normals_split`, that method is called first. Citations:
  `dayz_model_tools/modules/p3d_blender.py:27-35`.
- **Exported UVs with inverted V (`1.0 - uv.y`) and up to 8 UV layers** `[UPSTREAM-CODE]`: at most
  `list(mesh.uv_layers)[:8]`; for each layer the V is written as `1.0 - layer.data[...].uv.y`. Citations:
  `dayz_model_tools/modules/p3d_blender.py:37`, `dayz_model_tools/modules/p3d_blender.py:40`,
  `dayz_model_tools/modules/p3d_blender.py:41`.
- **Texture and rvmat come from material custom properties** `[UPSTREAM-CODE]`:
  `texture=material.get('dayz_texture','')`, `rvmat=material.get('dayz_rvmat','')`; when either value is empty and
  the polygon's material index exists on the source object, both values are re-read from that source slot with the
  same index, to preserve the authored body/coat PAA and RVMat paths that evaluated meshes can drop. Citations:
  `dayz_model_tools/modules/p3d_blender.py:42-50`.
- **Material dedupe by `(texture, rvmat)`** `[UPSTREAM-CODE]`: `unique_material(tex, rvmat)` deduplicates by key
  `(tex+'|'+rvmat).lower()` stored in `material['dayz_key']`, and stores `dayz_texture`/`dayz_rvmat` as custom props to
  rebuild the P3D. Citation: `dayz_model_tools/addon.py:300-306`.
- **Importing a P3D LOD into Blender: UV, corner normals, sharp edges, mass** `[UPSTREAM-CODE]`:
  `create_lod_object` builds the mesh with `from_pydata`, assigns materials by deduplicated `(face.texture,
  face.material)`, stores `p3d_point_flags` (POINT), `p3d_face_flags` (FACE), `p3d_mass` (POINT) and one `UVn` layer per
  UV set with **V inverted** (`uv=(uv[0], 1.0-uv[1])`); stores per-corner normals in `p3d_corner_normal`
  (FLOAT_VECTOR, CORNER) and marks `use_edge_sharp` on the LOD's edges. Citation: `dayz_model_tools/addon.py:321-360`.
- **Blender ↔ P3D axis convention and origin placement** `[UPSTREAM-CODE]`: `_p3d(V)` reorders to `(x, z, y)` — P3D uses
  **Y up**. `place()` centres the model; containers with `ground=True` leave the bottom at `z=0` (Blender) so they rest on
  the ground in P3D. Citations: `dayz_model_tools/modules/item_fit.py:46-47`,
  `dayz_model_tools/modules/item_fit.py:206-211`.
- **`#UVSet#` in point-only LODs is 4 bytes of UV-set id** `[UPSTREAM-CLAIM]`: BI's MLOD uses `#UVSet#` also in
  point-only LODs; for **0 faces a 4-byte UV-set id is written**, as in DayZ reference P3Ds. (The earlier bug was not
  writing the tag at all; 1.9.15 overshot by never writing it.) Citations: `dayz_model_tools/CHANGELOG.md:247`,
  `dayz_model_tools/CHANGELOG.md:275`.
- **Weapon and melee bounding boxes are recomputed from the new model** `[UPSTREAM-CODE]`: for a firearm the
  `lo`/`hi` of the body mesh (`np.vstack` of all pieces) set the Memory `boundingbox_min/max` (with the Blender→P3D
  swap) and also the GEOMETRY box; for melee the same holds with the oriented cloud. The magazine and each accessory
  carry their own Memory `boundingbox_*`, `ce_center`/`ce_radius` and `invview` entries. Citations:
  `dayz_model_tools/modules/weapon_fit.py:764-781`, `dayz_model_tools/modules/weapon_fit.py:803-805`,
  `dayz_model_tools/modules/melee_fit.py:111-126`, `dayz_model_tools/modules/weapon_fit.py:844-849`.
- **Export operator is `dayz.export_p3d`** `[UPSTREAM-CODE]`: `bl_idname='dayz.export_p3d'`,
  `filename_ext='.p3d'`, `filter_glob='*.p3d'`; on error it reports and returns `CANCELLED`; on success it reports
  "Exported N LODs: …". Citations: `dayz_model_tools/modules/p3d_blender.py:142-150`.
- **Unknown P3D tags are only partly preserved** `[UPSTREAM-CODE]`: on import, tags the reader does not handle
  as `#UVSet#`, `#Property#`, `#Mass#`, `#SharpEdges#`, `#EndOfFile#` or a named selection are stored in
  `lod.unknown_tags` and serialised into `obj['dayz_unknown_tags']` as JSON
  `[{"name","active","data":<base64>}]`. On write, only stored tags outside
  `regenerated={'#Selected#','#SharpEdges#','#Property#','#Mass#','#UVSet#','#EndOfFile#'}` are copied back
  with their stored name, `active` flag and data; tags in that set are rebuilt from the current LOD instead, and
  `#Selected#`, when it was among the stored tags, is recreated as zero bytes sized `points+faces`, not as its
  original payload. Citations: `dayz_model_tools/addon.py:375`, `dayz_model_tools/p3d.py:120-135`,
  `dayz_model_tools/p3d.py:196-198`, `dayz_model_tools/p3d.py:215-219`,
  `dayz_model_tools/modules/p3d_blender.py:82`.
- **Template fit to the source mesh by per-axis bbox normalisation** `[UPSTREAM-CODE]`: `_fit_template_object_to_source` /
  `_fit_weapon_template_to_source` map each template vertex from `[tmin,tmax]` to `[smin,smax]` per axis:
  `u=(co-tmin)/td; out=smin+u*sd`; if `|td|<1e-8` use the centre `(smin+smax)/2`; then copy the source's `matrix_world`.
  It is a per-axis non-uniform rescale (fits the template to the imported model's bbox). Citations:
  `dayz_model_tools/addon.py:394-415`, `dayz_model_tools/addon.py:513-532`.
- **Batch-export metadata per collection** `[UPSTREAM-CODE]`: `_rv_asset_collection` marks the collection with
  `sa_dayz_lod_collection=True`, `sa_dayz_asset_name`, `sa_dayz_asset_type`, `sa_dayz_asset_export_subdir`,
  `sa_dayz_asset_export_filename` (when the setting is empty, the default is `batch_export_filename(asset_name)` —
  `safe_asset_name(asset_name)+'.p3d'` — from `modules/rv_assets.py`, present in this tree). The collection name
  derives from `lod_collection_name(asset_name)` in the same module. Citations: `dayz_model_tools/addon.py:550-565`,
  `dayz_model_tools/addon.py:20`, `dayz_model_tools/modules/rv_assets.py:38-50`.

## Named selections, weight encoding and component reconstruction

- **Selections from vertex groups; a face belongs to a selection if ALL its vertices carry weight** `[UPSTREAM-CODE]`:
  for each name (mapped + vertex groups) a `point_weights` array is built — with `weight_encode(entry.weight)` when a
  vertex group with that name exists, otherwise from the mapped `w` attribute when the name comes only from the
  mapping — and a face array. With no prior mapping entry for that name:
  `if all(point_weights[index] for index in polygon.vertices): face_weights[polygon_index]=1`; with a mapping entry,
  the face array is read from its `f` attribute instead. Citations:
  `dayz_model_tools/modules/p3d_blender.py:63-81`.
- **Named-selection weight convention is byte-inverted (Object Builder)** `[UPSTREAM-CODE]`: `weight_decode(b)`:
  `0 → 0.0`, otherwise `1.0 - (b-1)/255` (byte 1 = 1.0, byte 129 ≈ 0.5, byte 255 = minimum non-zero influence).
  `weight_encode(w)`: `w<=0.0001 → 0`; `w>=0.995 → 1`; otherwise `max(2, min(255, round((1-w)*255)+1))`. Comment: the old
  branch multiplied by 2.5555 and discarded almost all blending below 0.4, so animal skinning lost bind-pose weights and
  regions stretched at spikes. Citation: `dayz_model_tools/addon.py:261-275`; used at
  `dayz_model_tools/addon.py:371-372` (import, via `weight_decode`) and
  `dayz_model_tools/modules/p3d_blender.py:69-73` (export, via `weight_encode`).

| Byte | Decoded weight |
|---|---|
| 0 | 0.0 |
| 1 | 1.0 |
| 129 | ≈0.5 |
| 255 | ≈0.00392 (minimum non-zero) |

- **Selection map schema in the `.blend` (`dayz_selection_map`)** `[UPSTREAM-CODE]`: for each LOD selection two mesh
  attributes are created, `dzw_NNN` (INT, POINT domain = per-vertex weights) and `dzf_NNN` (INT, FACE domain = selected
  faces), via `safe_attr(prefix, idx)=f'{prefix}{idx:03d}'`; a vertex group with the selection name and decoded weights is
  also created. The object stores a JSON `[{"name","w","f"}, ...]` in `obj['dayz_selection_map']`. Citations:
  `dayz_model_tools/addon.py:259`, `dayz_model_tools/addon.py:365-374`, `dayz_model_tools/addon.py:575-582`.
- **Other per-object data stored by the importer/exporter** `[UPSTREAM-CODE]`: `p3d_point_flags` (INT, POINT),
  `p3d_face_flags` (INT, FACE), `p3d_mass` (FLOAT, POINT), `p3d_corner_normal` (FLOAT_VECTOR, CORNER),
  `dayz_unknown_tags` (JSON base64), and the boolean object flags `dayz_animal_template`, `dayz_weapon_template`,
  `dayz_infected_template`, `dayz_generated_source`, `dayz_ignore_proxies`, `dayz_do_not_export`. Citations:
  `dayz_model_tools/addon.py:334-375` (attributes and unknown tags), `dayz_model_tools/addon.py:423-424`,
  `dayz_model_tools/addon.py:540-542`, `dayz_model_tools/addon.py:737-738`, `dayz_model_tools/addon.py:756-757`
  (template/source flags).
- **RV-asset proxies: Memory LOD and per-face selection attributes** `[UPSTREAM-CODE]`: `_rv_memory_lod` finds a
  Memory LOD in the collection and creates one only when called with `create=True`; `_rv_selection_face_attr` keeps
  the selection map and returns/creates the FACE attribute `dzf_NNN`; `_rv_proxy_group_indices` returns vertices with
  weight >0.0001 of the group; `_rv_remove_proxy_geometry` deletes the group's vertices with bmesh and cleans the
  map. Citation: `dayz_model_tools/addon.py:568-607`.
- **`ComponentNN` rebuilt from connected components** `[UPSTREAM-CODE]`: `rebuild_components` deletes vertex groups
  matching `(?i)^component\d+$` and creates `component{i:02d}` (from 1) with each topologically connected component of
  the mesh (`components_from_mesh`), weight 1.0, then rewrites the `dayz_selection_map`. Comment: Geometry/View/Fire of a
  P3D use `ComponentXX` selections. Citations: `dayz_model_tools/addon.py:653-665`, `dayz_model_tools/addon.py:761-775`,
  `dayz_model_tools/addon.py:546-547`.
- **Proxy selections removed with their geometry and data remapped** `[UPSTREAM-CODE]`:
  `_strip_proxy_geometry_from_lod` collects the points/faces of selections whose name starts with `proxy:`
  (case-insensitive), removes faces that are proxy or use proxy vertices, reindexes points (`pmap`), filters
  `point_flags`/`mass`, rewrites `uv_sets` (flattened per face-loop), remaps the remaining selections to the new indices
  and filters `sharp_edges`. Motivation: leaving only the name was not enough; proxy triangles stayed in Memory/Fire and
  grew the bbox, pushing the LOD off the weapon. Citation: `dayz_model_tools/addon.py:431-493`; `proxy:` names also at
  `dayz_model_tools/addon.py:439`, `dayz_model_tools/addon.py:484`.
- **Critical weapon lesson: do NOT strip proxies from the template** `[UPSTREAM-CODE]`: the current
  `_weapon_template_lod` does **not** delete proxies; it returns the template as-is. Comment: earlier versions physically
  removed proxy points/faces and Memory went from 27 points/5 faces to 12 points/0 faces, after which Object Builder
  stopped showing the special LODs after Geometry. Now proxies are neither generated nor modified: the reference
  template is kept. The object carries `obj['dayz_ignore_proxies']=True`. Citations: `dayz_model_tools/addon.py:496-510`,
  `dayz_model_tools/addon.py:535-543`.
- **Box with mass: `p3d_mass` attribute and `component01` group** `[UPSTREAM-CODE]`: `_box` builds an 8-vertex box,
  groups `component01` (weight 1.0) and a mesh attribute `p3d_mass` (FLOAT, POINT domain) distributing `mass/8` per
  vertex; the ground geo uses `mass=1.0`. Citations: `dayz_model_tools/modules/clothing_package.py:177-188`,
  `dayz_model_tools/modules/clothing_package.py:250-251`.
- **Mass spread per vertex (`p3d_mass`)** `[UPSTREAM-CODE]`: `apply_mass_attribute` deletes any previous `p3d_mass` and
  writes `total_mass / max(1, len(vertices))` at each vertex as FLOAT, POINT domain. `add_component01` sets
  `component01` on all vertices and `dzf_...=1` on all faces. Citations: `dayz_model_tools/addon.py:225-233`,
  `dayz_model_tools/addon.py:697-702`.
- **`csv_values`/`cpp_array` for config lists** `[UPSTREAM-CODE]`: `csv_values` splits on commas and trims; `cpp_array`
  emits `{"a","b"}` stripping internal quotes of each value. Used for `units`, `requiredAddons`, `hiddenSelections*`.
  Citation: `dayz_model_tools/addon.py:199-203`.

## Memory points, animation axes and reference bounds

- **Animal memory points computed as bbox fractions** `[UPSTREAM-CODE]`: `animal_memory_points(min,max,forward_axis)`
  computes centre, dimensions and, with `axis` from X/Y and `sign` from `+/-`, returns fractions (forward, height):
  `pilot (0.48,0.48)`, `spine2 (0.58,0.58)`, `head (0.84,0.64)`, `aimpoint (0.96,0.62)`, `camera (0.42,0.76)`. It
  adjusts the lateral component with `side_fraction=0` by default and the height with `min_z + height*fraction`.
  Citations: `dayz_model_tools/modules/dayz_lod.py:96`, `dayz_model_tools/modules/dayz_lod.py:98`,
  `dayz_model_tools/modules/dayz_lod.py:100-108`, `dayz_model_tools/modules/dayz_lod.py:110-115`,
  `dayz_model_tools/modules/dayz_lod.py:117-123`.
- **Animal memory-point catalogue** `[UPSTREAM-CODE]`: `aimpoint, camera, head, pilot, spine2` (the same set
  `validation.py` checks for ANIMAL). Citations: `dayz_model_tools/modules/dayz_lod_blender.py:129`,
  `dayz_model_tools/modules/validation.py:70`.
- **Generic memory: 6 points at bbox-derived positions** `[UPSTREAM-CODE]`: names
  `['boundingbox_min','boundingbox_max','ce_center','ce_radius','throwingimpulseposition','invview']` and positions
  `[minimum, maximum, center, center+Vector((radius,0,0)), center, center]`, with `radius = max(dist(point,center))`.
  Each point is a vertex with a weight-1 vertex group and its entry in `dayz_selection_map`. Citation:
  `dayz_model_tools/modules/dayz_lod_blender.py:132-137`.
- **LandContact: 4 vertices at the bbox corners at minimum Z** `[UPSTREAM-CODE]`:
  `create_lod('LOD LandContact', special_res['LANDCONTACT'], [(min_x,min_y,zmin),(max_x,min_y,zmin),(max_x,max_y,zmin),(min_x,max_y,zmin)], [])`
  with `special_res['LANDCONTACT']=2.0e15`. Citations: `dayz_model_tools/modules/dayz_lod_blender.py:139-147`,
  `dayz_model_tools/modules/dayz_lod.py:8-12`.
- **Animation axis: exactly 2 points separated ±0.5 in X from the 3D cursor** `[UPSTREAM-CODE]`: `dayz.add_axis`
  finds/creates the Memory LOD and adds two vertices `cursor + (-0.5,0,0)` and `cursor + (0.5,0,0)` assigned to the axis
  vertex group (`door1_axis` by default); if the group already exists it does nothing. Citations:
  `dayz_model_tools/modules/dayz_lod_blender.py:149`, `dayz_model_tools/modules/dayz_lod_blender.py:150`,
  `dayz_model_tools/modules/dayz_lod_blender.py:152-155`.
- **Infected reference bounds, shared by all special LODs** `[UPSTREAM-CODE]`:
  `INFECTED_REFERENCE_MIN=(-1.2506721, -0.3355940, -0.0037667)`,
  `INFECTED_REFERENCE_MAX=(1.2524371, 1.3609496, 1.7371697)` in Blender axes (X, Z, Y). Comment: all infected special LODs
  are fitted to the same bounds so Memory/Geometry/View/Fire stay mutually aligned. Citations:
  `dayz_model_tools/addon.py:60-64`, `dayz_model_tools/addon.py:399-401`.
- **Weapon reference bounds exclude proxy geometry** `[UPSTREAM-CODE]`:
  `WEAPON_REFERENCE_MIN=(-0.5521069, -0.0271925, -0.0559846)`,
  `WEAPON_REFERENCE_MAX=(0.4207562, 0.0493031, 0.1709383)`. Comment: the original values included proxy points (optic,
  suppressor, magazine…), so weapon LODs were scaled to a huge range and ended up outside the model. These are the bounds
  "of the real AK12 body without proxy triangles". Citation: `dayz_model_tools/addon.py:66-72`.
- **Animal memory generated as named points** `[UPSTREAM-CODE]`:
  `create_animal_memory` builds a `Memory [Animal]` LOD (`res=1.0e15`) with exactly `aimpoint`, `camera`, `head`,
  `pilot`, `spine2`, each in its weight-1.0 vertex group; the positions come from
  `animal_memory_points(mn,mx,forward_axis)` in `modules/dayz_lod.py` (present in this tree and imported as
  `_module_animal_memory_points`), i.e. the bbox-fraction recipe above. `forward_axis` ∈ `X+`, `X-`, `Y+`, `Y-`
  (indicates where the head is). Citations: `dayz_model_tools/addon.py:742-758`,
  `dayz_model_tools/modules/dayz_lod.py:96-123`; enum `dayz_model_tools/__init__.py:137-146`; UI
  `dayz_model_tools/modules/ui_panels_blender.py:82`.
- **Weapon memory-point catalogue from the UI** `[UPSTREAM-CODE]`: the `WEAPON` mode UI enumerates Memory:
  "ústí/konec hlavně, bolt/trigger axis, eye, bbox, invview, magazine" (barrel muzzle/end, bolt/trigger axes, eye, bbox,
  invview, magazine) and states "Proxy selections are deliberately not created nor checked". Citations:
  `dayz_model_tools/modules/ui_panels_blender.py:84-86`, `dayz_model_tools/modules/ui_panels_blender.py:100-104`.
- **Clothing MEMORY LOD: points and resolution** `[UPSTREAM-CODE]`: `_memory` creates 3 points `lo`, `hi` and
  `((lo.x+hi.x)/2, lo.y-0.3, (lo.z+hi.z)/2)` with vertex groups `boundingbox_min`, `boundingbox_max`, `invview`; a
  `MEMORY`-type LOD at `1.0e15` with `autocenter=0`. The `invview` point is displaced 0.3 m in −Y. Citations:
  `dayz_model_tools/modules/clothing_package.py:197-203`.
- **Animal memory points, quick table** `[UPSTREAM-CODE]` (positions from the bbox-fraction recipe above, not
  inferred):

| Name | Origin |
|---|---|
| `aimpoint` | `animal_memory_points(mn,mx,forward_axis)` |
| `camera` | same |
| `head` | same |
| `pilot` | same |
| `spine2` | same |

  Citations: `dayz_model_tools/addon.py:742-758`, `dayz_model_tools/modules/dayz_lod.py:96-123`; `forward_axis` ∈
  `X+`, `X-`, `Y+`, `Y-` (`dayz_model_tools/__init__.py:137-146`).
- **Weapon memory-point names** `[UPSTREAM-CODE]`: the UI panel summarises the set in words, and the literal
  selection names are the ones the generator and validator look up:

| Concept (UI wording) | Literal selection name |
|---|---|
| Barrel muzzle | `usti hlavne` |
| Barrel end | `konec hlavne` |
| Cartridge start / end (generator list only) | `nabojnicestart`, `nabojniceend` |
| Bolt axis | `bolt_axis` |
| Trigger axis | `trigger_axis` |
| Eye point | `eye` |
| Bounding box | `boundingbox_min`, `boundingbox_max` |
| Inverted view | `invview` |
| Magazine | `magazine` |

  Citations: `dayz_model_tools/modules/ui_panels_blender.py:85`,
  `dayz_model_tools/modules/dayz_lod_blender.py:128`, `dayz_model_tools/modules/validation.py:81`. The UI text
  itself says only "bbox" for the bounding box; the literal names above are the code's lookup names, not the UI
  label.

---

Continued in [`dayz-model-tools-harvest-2.md`](dayz-model-tools-harvest-2.md): collision/View/Fire geometry, weapons,
clothing, buildings, items, animals/infected, config generation, build/tooling, templates, porting candidates,
conflicts and what remains unverified.
