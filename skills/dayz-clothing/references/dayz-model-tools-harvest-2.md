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

> Part 2 of the harvest. Part 1 (`dayz-model-tools-harvest.md`) covers body landmarks, the fit pipeline, presets,
> weighting and gear.

## Character split and import

### Keyword table: material/object name → garment type

`[UPSTREAM-CODE]` `PARTS` maps a (Czech-named) collection → type → keywords in the object/material name. `IGNORE` is
`('eye','teeth','tongue','dummy')`. Citation: `dayz_model_tools/modules/clothing_split.py:14-28`.

| Collection (Czech) | Type | Keywords |
|---|---|---|
| Helma | HEADGEAR | helmet, helm, cap, hat |
| Kukla | MASK | head, mask, balaclava, face, gaiter |
| Bryle | GLASSES | glass, glus, goggle |
| Bunda | JACKET | kitel, jacket, top, shirt, coat, hoodie, tunic |
| Vesta | VEST | plate, vest, carrier, armor |
| Opasek | BELT | belt |
| Kalhoty | PANTS | pants, trouser, cargo, jeans |
| Rukavice | GLOVES | glove |
| Boty | BOOTS | boot, shoe |

### Name classification by word boundary, then by height

`[UPSTREAM-CODE]` Words shorter than 4 letters require a word boundary (`(^|[^a-z])word`) so `top` does not match
`RetopoFlow`; words ≥4 may be glued (`rusjacket`). A name with `pouch` or `bag` skips the `PARTS` keyword loop (the
earlier `helm` check still applies) and falls through to height. Then by normalised height `zc=center.z/height`:
`>0.86` → helmet (if `max_z/height>0.97` and width>0.17) or glasses; `>0.80` and `|x|<0.12` and width<0.30 → hood;
`>0.56` → vest; `>0.38` → belt; else → pants. `helm` at `z1<=0.85` is reclassified as vest (patches on a vest with a
helmet material). Citation: `dayz_model_tools/modules/clothing_split.py:58-87`.

### Skin of the figure is discarded (DayZ supplies the body)

`[UPSTREAM-CODE]` `_is_skin` samples the texture colour at the UVs (not the whole texture): skin if `r>g>b`, `r>0.25`,
saturation in (0.18, 0.7), `r-g>0.04`, and strictly more than 60 % of samples. Teeth, eyes, tongue and `dummy` are ignored. Skin patches are
not turned into a garment. Citations: `dayz_model_tools/modules/clothing_split.py:44-55`,
`dayz_model_tools/modules/clothing_split.py:28`, `dayz_model_tools/modules/clothing_split.py:64-66`.

### Splitting pieces without a recognised garment name that span knee to shoulder

`[UPSTREAM-CODE]` `_separate_spread` splits by `mesh.separate(type='LOOSE')` only meshes without a recognised
garment name whose Z range ≥35 % of height and ≥50 vertices (shared equipment texture); it tags each piece
`dmt_gear_piece` then classifies by position. "Recognised" is `_named`: the object name combined with its
material names is searched for the `PARTS` keywords (word-boundary for words shorter than 4 letters), and
`_separate_spread` skips the object when `_named(obj)` is true — so a generic name that is still a valid
Blender object/material name is split if it matches no `PARTS` keyword. Equipment pieces: `zc>0.86` helmet
(if `max_z/height>0.97` and width>0.17) or glasses, `>0.80` hood only if `|x|<0.12` and width<0.30, else
vest (`zc>0.52`) or belt. Citations: `dayz_model_tools/modules/clothing_split.py:90-108`,
`dayz_model_tools/modules/clothing_split.py:76-80`.

### Retarget an armature to the DayZ pose

`[UPSTREAM-CODE]` `retarget_to_dayz` rotates arm chains (`upperarm|upper_arm|…arm$`, `forearm|lowerarm|…`,
`hand$|wrist$`) and leg chains (`thigh|upleg|upperleg`, `calf|lowerleg|shin|…leg$|knee$`, `foot$|ankle$`) to the
`fit.ARM_JOINTS`/`LEG_JOINTS`; it scales each bone's length (children inherit), an unstretched hand follows the
forearm direction and the foot is left flat. `_find_bone` filters `twist|share|roll` and picks the candidate with the fewest ancestors;
it recognises XNALara `rght` suffixes. Citations: `dayz_model_tools/modules/clothing_split.py:128-167`,
`dayz_model_tools/modules/clothing_split.py:31-34`.

### Normalise a foreign skeleton's scale/position

`[UPSTREAM-CODE]` It first sets `pose_position='POSE'`, clears animation data and resets every pose bone, even if
no mesh move follows. It computes one scale: by shoulder width (`2*ARM_JOINTS[0][0]/width`), replaced by trunk
length (shoulders↔hips versus `ARM_JOINTS[0][2]-LEG_JOINTS[0][2]`) when both hip bones exist and the torso is
measurable; it moves the shoulder midpoint to `(0, ARM_JOINTS[0][1], ARM_JOINTS[0][2])`. If `|scale-1|<0.1` and
the centre is within 0.08 m it returns without applying that transform (the armature reset above has already
happened). Citation: `dayz_model_tools/modules/clothing_split.py:179-200`.

### Fit order inside-out (each piece sees the layers under it)

`[UPSTREAM-CODE]` `FIT_ORDER=('Boty','Rukavice','Kalhoty','Bunda','Vesta','Opasek','Kukla','Helma','Bryle')`. The
torso is aligned with a 1.1–1.4 m band and pants/belt with 0.86–1.0 m; glasses fit on their own if there is no
`Kukla` collection with objects, otherwise they are shifted by the head shift computed from the `Kukla` pieces.
Citations: `dayz_model_tools/modules/clothing_split.py:287-324`.

| # | Piece |
|---|---|
| 1 | Boty |
| 2 | Rukavice |
| 3 | Kalhoty |
| 4 | Bunda |
| 5 | Vesta |
| 6 | Opasek |
| 7 | Kukla |
| 8 | Helma |
| 9 | Bryle |

### FBX piece export: literal axes and options

`[UPSTREAM-CODE]`
`bpy.ops.export_scene.fbx(..., use_selection=True, object_types={'MESH','ARMATURE'}, add_leaf_bones=False,
bake_anim=False, path_mode='COPY', embed_textures=False, axis_forward='-Z', axis_up='Y')`. Each piece is exported to
`<folder>\<name>.fbx`. Citation: `dayz_model_tools/modules/clothing_split.py:210-223`.

### FBX type/version detection

`[UPSTREAM-CODE]` `file_kind` detects binary by the magic `Kaydara FBX Binary` and reads the version at
`head[23:27]`; ASCII by `FBX\s+(\d+)\.(\d+)\.(\d+)` (v1000*M+…) or `FBXVersion:\s*(\d+)`. `needs_conversion = ascii or ver<7100`. Citations:
`dayz_model_tools/modules/fbx_compat.py:46`, `dayz_model_tools/modules/fbx_compat.py:64-74`,
`dayz_model_tools/modules/fbx_compat.py:417-419`.

### FBX import with relative-texture resolution

`[UPSTREAM-CODE]` `import_fbx` hands the file to Blender's importer as is when `needs_conversion(path)` is false.
Otherwise it writes a copy `~dmt_<name>_binary.fbx` next to the original (so relative texture paths keep resolving;
if the folder is read-only it uses temp), imports, deletes the copy, and relocates images whose path does not exist
by searching for the filename in the model folder. Citation:
`dayz_model_tools/modules/fbx_compat.py:439-464`.

### FBX array/property schema (for the converter)

`[UPSTREAM-CODE]` Classifies arrays by node name: FLOAT (`KeyValueFloat`,`KeyAttrDataFloat`), LONG (`KeyTime`),
DOUBLE (`Vertices`,`Normals`,`UV`,`Colors`,`Weights`,`Transform*`,`Matrix`,`FullWeights`,`Points`,`KnotVector*`…),
INT (`PolygonVertexIndex`,`Edges`,`UVIndex`,`Materials`,`Smoothing`…). Scalar LONG (`LocalTime`,`ReferenceTime`,
`Node`,`RootNode`…), DOUBLE (`Link_DeformAcuracy`,`ModelUVTranslation`,`Default`,`Weight`,`DeformPercent`…).
Property70 types: `int/Integer/enum/bool`, `KTime/ULongLong/Time`, `float/Float`. Citations:
`dayz_model_tools/modules/fbx_compat.py:17-34`, `dayz_model_tools/modules/fbx_compat.py:147-195`.

### XNALara `.mesh.ascii` parser

`[UPSTREAM-CODE]` Text format: number of bones; per bone `name`, `parent`, XYZ position; number of meshes; per mesh
`name`, number of UV layers, textures (basename, flag), number of vertices, and per vertex position + normal + colour
(omitted) + UV per layer + bone indices + weights (the bone-index/weight lines are read only when bones exist);
number of faces (triangles). Coordinates XNALara→Blender `(x,-z,y)` (Y up, character toward +Z → Blender Z up,
toward −Y). Mesh winding is flipped (`flip_normals`) if the mean `cross·stored<0`; only the first UV layer is
written, with `v→1-v`. Citations: `dayz_model_tools/modules/import_xps.py:1-4`, `dayz_model_tools/modules/import_xps.py:19-44`,
`dayz_model_tools/modules/import_xps.py:99-106`.

`[UPSTREAM-CODE]` `_material` looks for the texture in `folder`, `parent`, `folder\textures`, `parent\textures`; if the
texture stem contains `alpha` it connects Alpha and sets `blend_method='HASHED'` (where that attribute exists). Short mesh names: take what follows the
last `+`, cut at `.`, strip numeric suffixes (`5_+Russian Soldier.+mask.mask_0_0_0`→`mask`). Citation:
`dayz_model_tools/modules/import_xps.py:47-72`.

`[UPSTREAM-CLAIM]` The body skin is recognised by texture colour and skipped. A piece with a **shared equipment
texture is broken into pieces** (bags, straps and protectors go to the vest or belt). **The helmet is classified by
size.** XNALara skeletons use names `shoulder/elbow/wrist`, `knee/ankle`, `"rght"`. Citation:
`dayz_model_tools/CHANGELOG.md:193`.

### Import formats and centring mode for clothing

`[UPSTREAM-CODE]` Accepts FBX (incl. ASCII and FBX 6), OBJ, glTF/GLB, DAE, 3DS, X3D, STL, PLY, ABC, USD, BLEND,
XNALara, P3D and ZIP/7Z/RAR. Centring modes: `NONE`, `GROUND`, `CENTER`; **for clothing use `NONE`** (clothing must
stay in place relative to the body). Citation: `dayz_model_tools/modules/clothing_blender.py:260-265`.

`[UPSTREAM-CODE]` `MODEL_EXTS` in preference order (`.fbx`, `.glb`, `.gltf`, `.obj`, `.dae`, `.3ds`, `.blend`, `.abc`,
`.usd*`, `.x3d`, `.wrl`, `.ply`, `.stl`, `.ascii`, `.p3d`); `pick_model` chooses the first preferred format and, at
equal format, the largest file; ignores `~dmt_`. Citations: `dayz_model_tools/modules/model_import.py:17-23`,
`dayz_model_tools/modules/model_import.py:95-107`.

### Post-import repairs: units and centring

`[UPSTREAM-CODE]` `fix_units` scales ×100 (up to 1e4) if the model measures <2 cm (mis-declared unit, e.g. a Noesis
FBX in metres declared as cm). `center_import` moves the footprint centre to the origin and the base to z=0 (or the
box centre). `relink_textures` indexes by full name and by extensionless root. Citations:
`dayz_model_tools/modules/model_import.py:183-230`, `dayz_model_tools/modules/model_import.py:233-256`.

### Sketchfab `source/` folder

`[UPSTREAM-CODE]` If the model folder is named `source`, `sources`, `model`, `models`, `mesh`, `meshes`, `fbx` or
`obj`, it goes up one level to find textures (Sketchfab puts `source/` and `textures/` side by side). Citation:
`dayz_model_tools/modules/model_import.py:272-274`.

### ZIP/7z/RAR extraction (with nesting)

`[UPSTREAM-CODE]` ZIP is extracted with anti path-traversal protection (entries outside the destination ignored) to
`<archive>_extracted` (or temp if read-only); 7z/RAR via `7z.exe`, Windows `tar.exe` (libarchive reads 7z/rar) or
WinRAR; recursive for archives inside archives. Citation: `dayz_model_tools/modules/model_import.py:38-92`.

### Idempotency marks on objects

`[UPSTREAM-CODE]` `fit_gear` marks `target['dayz_clothing_working']=True` and `dayz_clothing_type`; the split operator
excludes objects already marked (`not o.get('dayz_clothing_working')`) so already-fitted garments are not re-split.
Citations: `dayz_model_tools/modules/clothing_gear.py:1019`,
`dayz_model_tools/modules/clothing_split.py:332`.

`[UPSTREAM-CODE]` When the make-copy setting is enabled, the fit creates a fresh working copy from the original
import (batch ids `dayz_clothing_<ms>` and `dayz_working_<ms>`), so the anatomical fit never accumulates
transforms; with that setting off it works on the source parts directly. Citations:
`dayz_model_tools/modules/clothing_blender.py:281-286`,
`dayz_model_tools/modules/clothing_blender.py:393-405`,
`dayz_model_tools/modules/clothing_blender.py:530-542`.

## Packaging: LODs, selections, config and ground

### Worn-garment LOD set (resolutions + decimation ratios)

`[UPSTREAM-CODE]` `WORN_LODS=((0.0,1.0),(1.0,0.95),(2.0,0.8),(3.0,0.4),(4.0,0.2))` — LOD0..LOD4 with resolution and
decimation ratio; comment: "built from the working SFM_Loner_Jacket". Plus a separate `_VIEW` LOD at resolution 1100.0
and an empty `_GEOM` LOD at `1.0e13`. Citations: `dayz_model_tools/modules/clothing_package.py:16`,
`dayz_model_tools/modules/clothing_package.py:206-215`.

`[UPSTREAM-CLAIM]` The README documents a polygon LOD profile of 100 / 80 / 60 / 40 / 25 / 12 % for LOD 0..5 and
View Geometry ≈70 % of polygons removed. Citations: `dayz_model_tools/README.md:34`,
`dayz_model_tools/README.md:48`, `dayz_model_tools/README.md:36`.

### Injury selections created by the generator on worn clothing

`[UPSTREAM-CODE]` `INJURY_SELECTIONS=('body_injury','head_injury','l_arm_injury','r_arm_injury','personality')`; the
generator ensures each exists as a vertex group (an existing group is kept, a missing one is created empty) on the
copied visual LODs and the `_VIEW` LOD, not on the empty `_GEOM` LOD. Whether the game requires them is not shown
by this code. Citations:
`dayz_model_tools/modules/clothing_package.py:17`, `dayz_model_tools/modules/clothing_package.py:172-174`,
`dayz_model_tools/modules/clothing_package.py:210`.

### Vanilla parent classes and addons per garment type

`[UPSTREAM-CODE]` `VANILLA_PARENT` map (class / addon). Citation:
`dayz_model_tools/modules/clothing_package.py:19-25`.

| Type | Parent class | Addon |
|---|---|---|
| HEADGEAR | Mich2001Helmet | DZ_Characters_Headgear |
| MASK | Balaclava3Holes_Black | DZ_Characters_Masks |
| GLASSES | ThickFramesGlasses | DZ_Characters_Glasses |
| BELT | MilitaryBelt | DZ_Characters_Belts |
| GLOVES | TacticalGloves_Black | DZ_Characters_Gloves |
| BOOTS | MilitaryBoots_Black | DZ_Characters_Shoes |
| JACKET / SHIRT | GorkaEJacket_Flat | DZ_Characters_Tops |
| VEST | PlateCarrierVest | DZ_Characters_Vests |
| PANTS | GorkaPants_Summer | DZ_Characters_Pants |

### Infected/humanoid LOD template

`[UPSTREAM-CLAIM]` In the LOD panel, the `Infected / humanoid` type uses the humanoid template
`resources/InfectedSpecialLODs.p3d` and adapts its size to the model; Memory is generated with the infected-specific
memory points and named selections when Geometry/View/Fire are set to "Podle modelu" (per model). Citation:
`dayz_model_tools/README.md:81-82`. (The packaged `InfectedSpecialLODs.p3d` derives from Bohemia assets; only its
purpose is described here, not its contents.)

### Complete `config.cpp` template

`[UPSTREAM-CODE]` The generator emits `CfgPatches` + `CfgVehicles` + `ClothingTypes` + `DamageSystem`
(`requiredAddons[] = {"DZ_Data","DZ_Characters","{addon}"}`, `requiredVersion = 0.1`, `hitpoints = 150`). The
complete reconstructed block — the single-material case, with the usual `healthLevels[]` ramp expanded — is
in [## Templates](#templates); it is a reconstruction of the emitted template, not a literal excerpt.
Citations: `dayz_model_tools/modules/clothing_package.py:369-418`.

### `hiddenSelections`: `camo1` for a single material, empty for several

`[UPSTREAM-CODE]` With a single material slot it writes `hiddenSelections[]={"camo1"};
hiddenSelectionsTextures[]={"<texture>"}; hiddenSelectionsMaterials[]={"<rvmat>"};`. With several materials it leaves the
arrays empty because the textures are set by the model's faces. Citations:
`dayz_model_tools/modules/clothing_package.py:369-377`, `dayz_model_tools/modules/clothing_package.py:166-169`.

**Simplification, not a vanilla scheme.** The add-on uses one selection `camo1` over
the whole mesh as its own simplification; it does **not** contradict the vanilla `camoMale`/`camoFemale` (+ `zbytek`)
convention that this skill documents for tops/vests and the 4 armband variants.

### Export of clothing: corner normals and new `hiddenSelections` faces

`[UPSTREAM-CLAIM]` Fixed bug: the export **did not compute corner normals** and **did not fill the faces** of the new
selections (`hiddenSelections`). Citation: `dayz_model_tools/CHANGELOG.md:224`. The skill already warns that Decimate
COLLAPSE can zero/invert `corner_normals` and that `hiddenSelections[]` is per section; the specific "empty faces of a
new selection" failure is new.

### Texture/rvmat assignment per LOD material

`[UPSTREAM-CODE]` `_assign_paths` copies the material per object and reads `slots[min(i,len(slots)-1)]` (reuses the
last slot if there are more materials than slots), storing `dayz_texture`/`dayz_rvmat` as custom properties.
Citation: `dayz_model_tools/modules/clothing_package.py:336-342`.

### Ground model folded from the real garment (algorithm)

`[UPSTREAM-CODE]` `create_ground_model` **copies the garment's real geometry** and folds it into a 3-layer pile:
`width=max(dims.x*0.70,0.08)`, `length=max(dims.z*0.42,0.08)`,
`height=max(min(dims.z*0.13,width*0.30),0.025)`; sleeves (outer third, `abs_side>0.46`) are pushed inward and up one
layer. It keeps UVs and materials, so the ground looks like the same garment. Citations:
`dayz_model_tools/modules/clothing_blender.py:852-916` (constants at `:870-872`, folding at `:886-907`). This is an
alternative to the skill's rule that the `_g` be a normal item p3d.

### Ground pose: arms folded and flattened

`[UPSTREAM-CODE]` `ground_pose(target, kind)` has three paths. If `kind == 'rigid'` it only centres the mesh on
its bounding-box centre, shifts it so its minimum Z is 0 and returns early — no sleeve rotation and no
flattening. If `kind` is `'top'` or `'vest'` it rotates the sleeves (attributes `dz_limb_l`/`dz_limb_r`) about
pivots `(±0.16, 0, 1.43)` toward `(±0.05, 0, -1)` normalised; any other non-rigid kind skips that rotation.
The non-rigid paths then flatten `(x,z,-y*0.28)` about the bounding-box centre and rest on z=0. The ground
base deletes all vertex groups except `camo1`. Citations:
`dayz_model_tools/modules/clothing_package.py:218-256`.

`[UPSTREAM-CODE]` The packager does not pass the garment type's own kind unchanged: `package_item` passes
`_kind_of(clothing_type)`, which returns the `fit.GARMENTS` kind only when the type is in `GARMENTS` and is
not `VEST`, and `'rigid'` otherwise. In a packaged ground model a vest — and any type outside `GARMENTS` —
therefore gets only the rigid centring and rest on z=0 above; `JACKET`/`SHIRT` map to `'top'` (sleeve
rotation plus flattening) and `PANTS` maps to `'pants'` (flattening only). The generic `'vest'` sleeve branch
of `ground_pose` is not reached through this packager call. Citations:
`dayz_model_tools/modules/clothing_package.py:425-426`, `dayz_model_tools/modules/clothing_package.py:438-439`,
`dayz_model_tools/modules/clothing_fit.py:44-51`.

### Ground selections and memory points

`[UPSTREAM-CODE]` Ground selections: `component01` weight 1.0 on the geometry box; `boundingbox_min`,
`boundingbox_max`, `invview` on the MEMORY LOD. `invview` is `((lo.x+hi.x)/2, lo.y-0.3, (lo.z+hi.z)/2)`. Citations:
`dayz_model_tools/modules/clothing_package.py:183`, `dayz_model_tools/modules/clothing_package.py:198-201`.

| Point | Coordinates |
|---|---|
| boundingbox_min | `lo` (mesh min) |
| boundingbox_max | `hi` (mesh max) |
| invview | `((lo.x+hi.x)/2, lo.y-0.3, (lo.z+hi.z)/2)` |

## UI and workflow

### Three-block UI and main buttons

`[UPSTREAM-CODE]` Panel `1. Zdrojový model` (import, piece type, model), `2. Jeden kus na postavu`
(`NAPASOVAT + VÁHY` with looseness in mm + "rotated model"), `3. Do hry` (mod folder, class name, in-game name,
`SESTAVIT MOD`). There are also buttons to split the model into pieces, export pieces to FBX, "fit all" and "build
mod". Citations: `dayz_model_tools/modules/clothing_ui.py:15-18`.

### `fit2`: garment vs "gear" dispatch and hanging-arm check

`[UPSTREAM-CODE]` If the type is neither in `fit.GARMENTS` nor in `gear.GEAR` → error "not auto-fitted". Gear types
go straight to `fit_gear`. For the remaining garment types except `VEST`, if the model brings a skeleton it is
normalised/retargeted to DayZ, the pose is baked and it fits with `posed=True`; if not (and for `VEST`), for
`JACKET/SHIRT` it checks `hanging_arms` before fitting. Citation:
`dayz_model_tools/modules/clothing_oneclick.py:31-54`.

### Whole-model flow (EN doc)

`[UPSTREAM-CLAIM]` Steps: import model (FBX/OBJ/glTF/XNALara), SPLIT INTO PARTS → collections `DayZ Kus – Bunda,
Kalhoty…`; drag misclassified pieces; FIT ALL (takes minutes, Blender does not respond, that is normal); write a `P:`
folder in "Mod folder" (e.g. `P:\MyMod`) and BUILD MOD → `@MyMod` in the DayZ folder. Result: items `MyMod_Bunda`,
`MyMod_Kalhoty…`. Citation: `dayz_model_tools/docs/en/obleceni-cely.html`.

### Provenance of the measurements

`[UPSTREAM-CLAIM]` The `clothing_gear` docstring attributes its measurements to "SFM MLOD items"; `clothing_package`
attributes the LOD set to "the SFM_Loner_Jacket"; the EN text of `obleceni-cely` ends with a link to a separate
"Test in game" page. Citations:
`dayz_model_tools/modules/clothing_gear.py:1-5`, `dayz_model_tools/modules/clothing_package.py:15`,
`dayz_model_tools/docs/en/obleceni-cely.html`.

### Preview clips (vanilla `.anm` paths)

`[UPSTREAM-CODE]` The weight preview loads vanilla player clips by key/label/path: `IDLE`→
`P:\DZ\anims\anm\player\moves\unarmed\p_erc_idle.anm`, `WALK`→`p_erc_walkF.anm`, `RUN`→`p_erc_runF.anm`,
`CROUCH_IDLE`→`p_cro_idle.anm`, `CROUCH_WALK`→`p_cro_walkF.anm`, `PUNCH_R`→`attacks\unarmed\p_erc_attackR_01_ras.anm`,
`PUNCH_L`→`p_erc_attackL_01_ras.anm`, `HEAVY_PUNCH`→`p_erc_attackR_charged_R_01.anm`. Citations:
`dayz_model_tools/modules/clothing_blender.py:976-985`.

## Templates

### `CfgSkeletons / DayzTemporarySkeleton` (schema and sample pairs only; full body in the resource)

`[DESIGN]` Schema from `dayz_model_tools/resources/clothing_skeleton.cfg:1-9`; the two thigh pairs below are
at `dayz_model_tools/resources/clothing_skeleton.cfg:152` and
`dayz_model_tools/resources/clothing_skeleton.cfg:154`. They are sample pairs, not a contiguous extract.

```cpp
class CfgSkeletons
{
	class DayzTemporarySkeleton
	{
		IsDiscrete = 0;
		SkeletonInherit = "";
		SkeletonBones[] =
		{
			"pelvis", "",
			"propthighleft", "leftupleg",
			"leftleg", "propthighleft"
		};
	};
};
```

The resource holds 159 `"bone", "parent"` pairs in total at
`dayz_model_tools/resources/clothing_skeleton.cfg:9-167`; only the three pairs above are shown here. The two
thigh pairs show the chain that a shorter direct pairing would miss: `leftleg` has parent `propthighleft`,
and `propthighleft` itself has parent `leftupleg`.

### `config.cpp` (complete reconstruction, single-material case; lines 380–418; `{...}` are Python interpolations)

`[DESIGN]` Citation: `dayz_model_tools/modules/clothing_package.py:380-418`. This is a complete reconstruction
of the template the generator emits for one material, not a literal excerpt: the single-material
`hiddenSelections` block and the usual `healthLevels[]` ramp are expanded inline. With several materials,
`hiddenSelections[]` and its two arrays are left empty (`:375-377`). The usual `healthLevels[]` ramp comes from
`rvmat_builder.health_levels(slots)`: base rvmat at 1.0/0.7, its `_damage` variant at 0.5/0.3 and `_destruct` at
0.0, for every valid rvmat slot (`dayz_model_tools/modules/rvmat_builder.py:381-390`). Repeating the single
`{rvmat}` at every level is only the fallback when no valid rvmat slot exists
(`dayz_model_tools/modules/clothing_package.py:378-379`); the block below shows the usual ramp.

```cpp
class CfgPatches
{
	class {mod}_{name}
	{
		units[] = {"{name}"};
		weapons[] = {};
		requiredVersion = 0.1;
		requiredAddons[] = {"DZ_Data","DZ_Characters","{addon}"};
	};
};
class CfgVehicles
{
	class {parent};
	class {name}: {parent}
	{
		scope = 2;
		displayName = "{display}";
		descriptionShort = "{display}";
		model = "{game_prefix}\{name}_g.p3d";
		hiddenSelections[] = {"camo1"};
		hiddenSelectionsTextures[] = {"{texture}"};
		hiddenSelectionsMaterials[] = {"{rvmat}"};
		class ClothingTypes
		{
			male = "{game_prefix}\{name}.p3d";
			female = "{game_prefix}\{name}.p3d";
		};
		class DamageSystem
		{
			class GlobalHealth
			{
				class Health
				{
					hitpoints = 150;
					healthLevels[] = {{1.0,{"{rvmat}"}},{0.7,{"{rvmat}"}},{0.5,{"{rvmat_damage}"}},{0.3,{"{rvmat_damage}"}},{0.0,{"{rvmat_destruct}"}}};
				};
			};
		};
	};
};
```

### `model.cfg` (on top of the base skeleton in `resources/clothing_skeleton.cfg`)

`[DESIGN]` Citation: `dayz_model_tools/modules/clothing_package.py:350-365`.

```cpp
class CfgModels
{
	class Default
	{
		Sections[] = {};
		SectionsInherit = "";
		SkeletonName = "";
	};
	class {name}: Default
	{
		SkeletonName = "DayzTemporarySkeleton";
	};
	class {name}_g: Default
	{
	};
};
```

### Worn-garment LODs (`worn_lods`)

`[DESIGN]` Citation: `dayz_model_tools/modules/clothing_package.py:16`, `dayz_model_tools/modules/clothing_package.py:206-215`.

```
resolution : decimation ratio
0.0        : 1.0
1.0        : 0.95
2.0        : 0.8
3.0        : 0.4
4.0        : 0.2
1100.0 (_VIEW)
1.0e13 (_GEOM, empty GEOMETRY, autocenter=0)
```

### Ground-model LODs (`ground_lods`)

`[DESIGN]` Citation: `dayz_model_tools/modules/clothing_package.py:18`, `dayz_model_tools/modules/clothing_package.py:241-256`.
The GEOMETRY box is created with `mass=1.0`; `_box` writes that total divided by its eight points into the
`p3d_mass` point attribute, i.e. 0.125 per point (`dayz_model_tools/modules/clothing_package.py:177-186`,
`dayz_model_tools/modules/clothing_package.py:250-254`).

```
resolution : ratio
0.0        : 1.0     (lodnoshadow=1, autocenter=0)
1.0        : 0.55
2.0        : 0.3
3.0        : 0.12
GEOMETRY        1.0e13  (mass=1.0 total; p3d_mass=0.125 per point, autocenter=0)
MEMORY          1.0e15  (boundingbox_min/max/invview)
VIEW_GEOMETRY   6.0e15
FIRE_GEOMETRY   7.0e15
```

### FBX piece export call

`[DESIGN]` Citation: `dayz_model_tools/modules/clothing_split.py:210-223`. Pseudocode: export the selected
meshes and armature to FBX with leaf bones off, animation baking off, texture paths copied (not embedded) and
the `-Z` forward / `Y` up axes already listed in the FBX export section above.

## Porting candidates

Algorithms worth porting to a headless script. Inputs/outputs are as the add-on uses them; dependencies are noted.

- **Slowness field / `Grid` volumetric smoothing** — smooths arbitrary per-vertex or per-point fields
  (normals×displacement, weights) on a uniform grid with a separable Gaussian and trilinear sampling. In: point
  positions + values, grid bounds, sigma. Out: field evaluated at arbitrary points, clamped at the border. Deps:
  `numpy` (no `bpy`). Citation: `dayz_model_tools/modules/clothing_fit.py:60-102`.
- **Nearest-face inverse-distance weight transfer** — `stage_weights`. In: garment mesh, body mesh with weights,
  bone mask. Out: per-vertex DayZ bone weights (top-4 normalised), rigid-part count, component count. Deps: `numpy`,
  BVH (Blender's `BVHTree` in the add-on; `trimesh`/`py3d` could replace it). Citation:
  `dayz_model_tools/modules/clothing_fit.py:532-553`.
- **Bone mask** — `_bone_mask`. In: vertex position, bone names, garment kind. Out: allowed-bone set. Deps: none
  (pure geometry/rule table). Citation: `dayz_model_tools/modules/clothing_fit.py:481-511`.
- **Collision / poke expulsion** — signed distance to body, raycast pokes; for non-pants kinds only, a per-point
  poke-attempt cap, a 0.02 m per-step field cap and a 0.03 m total displacement cap. In: garment + body meshes,
  `min_gap`. Out: displaced garment field. Deps: `numpy` + BVH. Citation:
  `dayz_model_tools/modules/clothing_fit.py:414-468`.
- **Slow conform** — `rounds` rounds (default 8), sigma from the garment config (0.024 for tops, 0.055 for pants,
  0.03 fallback), `push_only` bones. In: garment + body field. Out: conformed garment. Deps: `numpy`. Citations:
  `dayz_model_tools/modules/clothing_fit.py:390-411`, `dayz_model_tools/modules/clothing_fit.py:44-52`.
- **Torso/limb detection and limb axes** — `detect_top`, `detect_pants`, `_limb_axis` (SVD of slice centres). In:
  garment mesh. Out: torso box, arm/leg axes and tips, crotch Z. Deps: `numpy`. Citations:
  `dayz_model_tools/modules/clothing_fit.py:257-293`, `dayz_model_tools/modules/clothing_fit.py:178-195`.
- **Rigid small-part attachment (SVD)** — connected components of at most 25 % of the vertices and at most 0.40 m
  bbox (and at least 3 vertices, not the main component) are moved as rigid bodies by an SVD rotation with a
  `sign(det)` reflection fix; the attach variant also averages the shift of the nearest main-cloth face. In:
  garment mesh + components. Out: transformed components. Deps: `numpy`. Citation:
  `dayz_model_tools/modules/clothing_fit.py:704-747`.
- **Folded ground mesh** — copies real geometry into a 3-layer pile with the width/length/height formulas and sleeve
  tuck. In: garment mesh + dims. Out: ground mesh with original UVs/materials. Deps: `numpy`/`bpy`. Citations:
  `dayz_model_tools/modules/clothing_blender.py:852-916`; `dayz_model_tools/modules/clothing_package.py:218-256`.
- **Glove geodesic fit** — component separation, border loop, Dijkstra from cuff, finger fusion points, thumb by
  knuckle row, tube deformation over `hand_rig.json`, radius table 22×24. In: glove mesh + DayZ hand rig. Out: fitted
  glove + finger weights. Deps: `numpy` + graph shortest-path (could replace Dijkstra with `scipy.sparse.csgraph`).
  Citations: `dayz_model_tools/modules/clothing_gear.py:209-318`,
  `dayz_model_tools/modules/clothing_gear.py:440-503`.
- **Helmet cavity fit** — raycast cavity from a 42 %-height origin, `ratio_x/ratio_y`, open-face detection, outer
  size 0.205–0.34 m, shell trimming. In: helmet mesh + head. Out: scaled/placed helmet. Deps: `numpy` + BVH.
  Citations: `dayz_model_tools/modules/clothing_gear.py:938-988`,
  `dayz_model_tools/modules/clothing_gear.py:917-935`.
- **Character split classifier** — `PARTS` keywords, word-boundary rules, height bands, skin-by-texture-colour,
  loose-part separation, retarget and scale normalisation. In: arbitrary character mesh + skeleton. Out: per-garment
  pieces retargeted to DayZ. Deps: `numpy`/`bpy`; DLib not needed. Citations:
  `dayz_model_tools/modules/clothing_split.py:14-28`, `dayz_model_tools/modules/clothing_split.py:58-87`,
  `dayz_model_tools/modules/clothing_split.py:128-200`.
- **Fit diagnostic gate** — `inside_pct`, `pokes`, `min_mm`, `median_mm`, `gap_mm` per region, `through_layers`,
  `rigid_moved`. In: fitted garment + body + under-layers. Out: numeric report. Deps: `numpy` + BVH. Citations:
  `dayz_model_tools/modules/clothing_fit.py:1008-1013`, `dayz_model_tools/modules/clothing_fit.py:929-938`,
  `dayz_model_tools/modules/clothing_fit.py:993-994`.
- **FBX 6.x → 7.4 binary converter** — schema/array classification and reconstruct. In: FBX ASCII/FBX 6. Out: FBX
  7400 binary. Deps: stdlib only. Citations: `dayz_model_tools/modules/fbx_compat.py:17-34`,
  `dayz_model_tools/modules/fbx_compat.py:64-74`, `dayz_model_tools/modules/fbx_compat.py:147-195`. The sibling
  `dayz-model-pipeline` harvest covers this converter in depth; see
  [dayz-model-tools-harvest.md](../../dayz-model-pipeline/references/dayz-model-tools-harvest.md).

## Conflicts with this skill

Only one candidate is flagged, and it is a simplification rather than a conflict:

- **`camo1` vs `camoMale`/`camoFemale`.** The add-on emits a single `camo1` selection over the whole mesh
  (`dayz_model_tools/modules/clothing_package.py:369-377`). This skill documents vanilla tops/vests as
  `camoMale`/`camoFemale` (+ `zbytek`) and only armbands with 4 variants. The single selection is the add-on's
  **own simplification**, not a contradiction of the vanilla scheme; treat it as such.

## Not verified

- None of the fit numbers (gaps, sigmas, caps, bone masks, stage order) have been run against vanilla or in game by
  this pack. They are leads to test, not verified recipe values.
- Only the **44** and **159** bone counts in this harvest come from the add-on: 44 skin groups in
  `dayz_model_tools/README_AUTOFIT_1_9.md:19-20` and 159 `"bone", "parent"` pairs in
  `dayz_model_tools/resources/clothing_skeleton.cfg:9-167`. The **172 / 114 / 95** counts are not add-on
  counts here: they are the counts stated in the `dayz-characters` skill — 114 bones in the armature FBX and
  172 in `player_testing.xob` / 95 in `hermit_newbindpose.xob` by counting `<bone>` entries
  (`skills/dayz-characters/SKILL.md:68`, `skills/dayz-characters/SKILL.md:119-126`). The pack's own measured
  counts should be re-checked against the actual `DayzSkeleton.p3d`, `clothing_skeleton.cfg`,
  `player_testing.xob` and `hermit_newbindpose.xob` before repeating any of them as fact.
- Whether the add-on's `clothing_skeleton.cfg` pair **order/tree** is identical to `references/model.cfg.template`
  was not compared.
- The **`camo1` simplification** must be replaced with the vanilla `camoMale`/`camoFemale` scheme for any garment that
  needs per-gender or per-complexion hiding; verify in game that a single `camo1` still works where it is used.
- **Weight transfer vs bone heat**: the add-on's inverse-distance transfer and the pack's rig-based fit
  (`autofit-from-official-rig.md`) both claim to resolve the shoulder seam. Which one survives a real garment, and
  whether the temporary Preserve-Volume armature can be reproduced headlessly, must be tested in Blender and in game.
- **Fit diagnostics thresholds**: no pass/fail values are stated; `inside_pct`, `pokes`, `min_mm`, `median_mm` must be
  calibrated against vanilla clothing before they gate anything.
- **Ground model**: the folded real-geometry approach is an alternative to a normal item p3d; it has not been checked
  in game for Fire Geometry, mass or per-face materials, nor for the `_g` penetration behaviour.
- **Gear targets** (boot 12–23 mm, glove 2 mm, mask 7–14 mm, helmet 20–30 mm, helmet shell 24 mm) come from SFM MLODs
  as read by the add-on; verify against the vanilla items named in `VANILLA_PARENT`.
- **XNALara import** coordinates/normals and the `rght` suffix handling are read from code only; no imported model was
  checked in this pack.
- **Scope note**: the import/format items are included here for completeness; their deeper treatment lives in the
  sibling `dayz-model-pipeline` harvest.
