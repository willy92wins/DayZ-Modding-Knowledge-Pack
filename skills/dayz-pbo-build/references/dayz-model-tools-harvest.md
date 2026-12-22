# DayZ Model Tools 1.37.2 harvest for dayz-pbo-build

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

- **Two literal tool invocations, with timeout and no `cwd=`**: `binarize.exe -silent
  -maxProcesses=4 -textures=<work>\tex <work>\src <out>` and `FileBank.exe -property "product=dayz ugc"
  -property prefix=<mod> -dst <work>\stage <stage>`. Neither `subprocess.run` sets a working directory; the
  directories travel in the arguments. The add-on stages into `%TEMP%`, which matches this
  skill's rule to build outside `P:\`.
- **A lax build check by counting models**: it compares the total number of `.p3d` files in the source against
  the total copied out of the binarized output and fails only on a shortfall or when FileBank leaves no PBO;
  matching stdout/stderr lines are collected as diagnostic messages, not as an acceptance condition, and
  neither tool's return code is inspected — a check this skill does not enumerate today. Equal totals alone do
  not prove that each individual path survived.
- **`binarize` on a bare source tree has no vanilla class context**, so the add-on flattens `config.cpp` with
  no inheritance. On this skill's AddonBuilder path the class context comes from `-addon`, so the flattening
  is a workaround for a direct call, not an engine requirement.
- **Round budget numbers for the add-on's own fitter**: `ODOL_VERTEX_BUDGET = 45000`, a `60000` target, a
  hard `65535`, and counting of `(vertex, uv, normal)` triplets when an active UV layer exists. The 65535 is a conflict: this pack measured a
  lower, non-portable ceiling (see `## Conflicts with this skill`).
- **An item LOD contract**: face budgets `8000`/`20000`, `lodnoshadow=1` per visual LOD, numeric
  Geometry/View/Fire resolutions (`1.0e13`, `6.0e15`, `7.0e15`), a mass formula, and the full memory-point set
  with its `invview` and `throwingimpulseposition` formulas.
- **A building LOD recipe** with ratios `1.0 / 0.35 / 0.08` and a measured deviation check that retries an
  over-decimated collapse at a gentler ratio; the dissolved mesh can be kept without that check.
- **Economy files live outside the PBO**: per-item `types.xml` in `<mod>_server\` next to a
  `cfgeconomycore_radek.xml` instruction file, with container lifetime 45 days (3888000 seconds in code).
- **Tool discovery and a binarize side effect**: registry/Steam/all-drive search for DayZ and DayZ Tools, and
  a fixed `author = SAPlugin` LOD property that binarize writes lowercased to `saplugin`.

## Binarize's vertex ceiling and how the add-on counts vertices

- **Hard ceiling `65535`, working budget `ODOL_VERTEX_BUDGET = 45000`.** The code comment says `binarize`
  refuses a LOD above 65535 vertices (`"Too many vertices"`). `fit_vertex_budget` / `protect_and_fit` try to
  reach `limit = 60000` in at most 6 attempts and then return the final count, which can still be above the
  limit; the `build_weapon` loop likewise checks up to 6 times with
  `ratio *= 60000/count*0.92` and does not re-check the object recreated on the last pass. `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:475`,
  `dayz_model_tools/modules/weapon_fit.py:513-518`, `dayz_model_tools/modules/weapon_fit.py:757-761`
  (Conflict with this pack: `## Conflicts with this skill`.)
- **What it counts is resolved triplets, not source vertices.** `render_vertices` returns the plain vertex
  count when the part has no UVs, and otherwise deduplicates
  `(vertex, round(u, 5), round(v_coord, 5))` per face loop; `odol_vertices` deduplicates
  `(vertex_index, round(normal, 3))` and appends `round(uv, 5)` only when the mesh has an active UV layer,
  so without one it counts `(vertex, normal)` pairs, not triplets. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:478-510`
- **Budget allocation.** `budget_scale` computes a single decimation scale: it sums the estimated vertices
  of fixed pieces, and if the total exceeds `ODOL_VERTEX_BUDGET` it returns
  `max(0.02, (ODOL_VERTEX_BUDGET-keep)/rest)` for the remaining pieces (1.0 when the total already fits or
  there is nothing left to scale). `protect_and_fit` protects the vertices of groups whose lowercased name
  starts with `proxy` and of labelled pieces below **200**
  vertices. `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:487-546`
- **Why it matters here.** These two counters are the add-on's pre-binarize estimate of what the LOD will cost
  once resolved; they are what its budget gate compares against. `[INFERRED]` same citations.

## Running binarize and FileBank by hand

- **Literal binarize call** (claim: CLAIM-DMT-BINARIZE-ARGV). `binarize.exe -silent -maxProcesses=4 -textures=<work>\tex <work>\src <out>`,
  timeout **1200 s**, with no `cwd=` on the `subprocess.run` call. The add-on first copies the mod to `%TEMP%\dmt_build_*\src\<mod>`, excluding
  `*.png,*.blend,*.blend1,__pycache__`, then binarizes and collects the output `.p3d` files.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:453-467`
  The literal `-textures=` and `-maxProcesses=4` flags are the new part; the requirement to stage outside
  `P:\` is already in this skill (`SKILL.md`, AddonBuilder workflow).
- **Literal FileBank call and PBO destination** (claim: CLAIM-DMT-FILEBANK-ARGV).
  `FileBank.exe -property "product=dayz ugc" -property prefix=<mod> -dst <work>\stage <stage>`, timeout
  **300 s**, with no `cwd=`; in argv terms the second element is the single string `product=dayz ugc`, so a
  hand-typed command line needs the quotes shown. The resulting `.pbo` is copied to `<base>\@<mod>\addons\<mod>.pbo`, and `addons` is created if it
  is missing; `<base>` is the panel's PBO-output override when one is set (`pbo_output()`), and only otherwise
  the passed-in or discovered game folder. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:447-472`
  This is the same packer the skill already names for header properties
  (`references/dayz-1-30-pbo-build.md`, `FileBank -property prefix=gui -property fsShadowing=1`).
- **Lax build check: output `.p3d` count against source `.p3d` count.** It counts `.p3d` in the source mod (`expected`) and in
  the binarized output (`built`); if `built < expected` it raises
  `RuntimeError('Binarize vytvoril jen {built} z {expected} modelu: ...')`. This compares totals only; it
  does not match individual paths. Stdout/stderr lines matching
  `error|cannot|invalid|out of bounds`, excluding lines containing `No entry`, are appended to a diagnostic
  message list; they do not by themselves fail the build, and neither the binarize nor the FileBank
  `subprocess.run` return code is inspected. If the counts suffice and FileBank has created the PBO, the
  function returns the final PBO path together with those messages; it also fails if FileBank does not create the
  PBO. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:457-472`

## A config.cpp binarize can consume

- **`to_cpp` re-emits the config with no inheritance**, because a bare `binarize` call does not know the
  vanilla classes. It writes `class ... { <values> = ...; }` recursively; the source comment says
  "back to config text, **without inheritance (binarize does not know the vanilla classes)**". Non-integer
  floats are formatted to 6 decimals with trailing zeros and a trailing dot trimmed, while integer-valued
  floats keep one decimal (`%.1f`); lists are emitted as `{a, b}` and strings are quoted. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:98-109`
  This skill's AddonBuilder path does provide class context (`-addon`; `SKILL.md`, AddonBuilder workflow
  and direct-call notes), so read the flattening as a workaround for a tool invoked without vanilla context,
  not as an engine requirement. `[INFERRED]`
- **`CfgMods` with a forward-slash `worldScriptModule` path.** It emits `CfgMods` with `dir` set to the
  first backslash-separated component of the game prefix, `name` set to the display name,
  `type = "mod"`, `dependencies[] = { "World" }`, and, nested inside a `class defs`,
  `class worldScriptModule { value = ""; files[] = { "<prefix>/scripts/4_World" }; }`, where `<prefix>` is the
  game prefix with `\` replaced by `/`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1127-1144`
  (see `dayz_model_tools/modules/vehicle_fit.py:1135-1140`). This is the correct form for the failure this pack
  already records: a module path written with backslashes can load none of the mod's scripts, silently, on
  1.30 (`skills/dayz-vehicles/SKILL.md:65`).

## Item LOD budgets, resolutions and memory points

- **Face budget per LOD.** `LOD_FACE_BUDGET = {False: 8000, True: 20000}` (keyed by "is container"). The
  first visual LOD's target reduction is `min(1, budget/faces)`, then it walks the steps
  `(1.0, 0.5, 0.25, 0.1)` for containers and `(1.0, 0.5, 0.25)` for the rest, with each ratio floored at
  `0.02`; from the second LOD on (`i > 0`), if a LOD would fall below
  **12** faces the chain stops, so the first LOD is always kept. `[UPSTREAM-CODE]` `dayz_model_tools/modules/item_fit.py:43`,
  `dayz_model_tools/modules/item_fit.py:267-276`
  This is a face budget and a step policy; `SKILL.md` check 5 only gives vertex ranges.
- **Visual LOD properties.** Each visual LOD is marked `RESOLUTION` with value `i+1` and the property
  `lodnoshadow=1`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/item_fit.py:276`
- **Collision and special LOD resolutions.** It adds `GEOMETRY` boxes with resolution `1.0e13`, properties
  `autocenter=0` and a computed mass, plus `VIEW_GEOMETRY` at `6.0e15` with no properties and `FIRE_GEOMETRY` at `7.0e15` with
  the penetration rvmat for the item kind (`FIRE_RVMAT[k['fire']]`). Mass is `mass_ref * clamp(vol_l/vol_ref, 0.25, 4.0)`, where `vol_l` is the
  bounding-box volume in litres computed as `prod(max(dims, 1e-3)) * 1000.0`, with each bounding-box
  dimension floored at 1 mm (`1e-3`) before the product. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/item_fit.py:278-282`
  The numeric resolutions agree with the parser contract in `references/validation-scripts.md`
  (`geometry 1e13`, `memory 1e15`, `view 6e15`, `fire 7e15`).
- **Full memory-point set of an item.** It generates `boundingbox_min`, `boundingbox_max`, `ce_center`,
  `ce_radius`, `invview` and `throwingimpulseposition`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/item_fit.py:283-289`
- **`invview` and `throwingimpulseposition` formulas.**
  `invview = center + d * max(0.25, 1.9*max(r))`, where `d` is the item kind's preset `invview` direction
  normalised, `center` is the P3D-frame box centre and `r` is the vector of half extents; the source comment compares the
  vanilla box at **1.8×** and cereal at **2.4×** the radius.
  `throwingimpulseposition = center` with the second P3D coordinate raised by `0.1*r[1]`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/item_fit.py:283-289`
  This skill currently requires only `ce_center`; `invview`, `boundingbox_*`, `ce_radius` and
  `throwingimpulseposition` are new here.

## Building LOD ratios and decimation

- **Ratios `(1.0, 1.0)`, `(2.0, 0.35)`, `(3.0, 0.08)`.** `LOD_RATIOS` produces Resolution LODs 1, 2 and 3 at
  those ratios for the `body` part; door parts are decimated at `min(1.0, ratio*3)` instead. `[UPSTREAM-CODE]` `dayz_model_tools/modules/building_fit.py:18`,
  `dayz_model_tools/modules/building_fit.py:509-519`
- **`_lod_decimate`: coplanar dissolve first, then collapse; then a deviation check on the collapsed result.**
  A ratio of `0.999` or above returns the object untouched. Otherwise it first merges coplanar faces
  (`DECIMATE DISSOLVE`, angle **2°**, delimiting by `MATERIAL`/`UV`); if the dissolved mesh is at or below
  `target*1.05` (target floored at 12 faces), or the working ratio has reached `0.999`, it keeps that dissolved
  mesh and breaks without measuring deviation. Only when the dissolved mesh is still above `target*1.05` does
  it collapse to the target and measure deviation: the maximum, over the new mesh's vertices, of the nearest
  distance to the original mesh's BVH surface (new vertices against the original, not the reverse, and no
  other points). If that maximum exceeds `max(0.1, 0.015*size)` it retries from the dissolve with a gentler
  ratio (`r *= 1.6`, capped at 1.0), whose next pass can again break at the dissolved stage; only a collapsed
  result with the measured maximum at or below the limit is accepted through the deviation check. In all
  cases n-gons (faces with more than 4 vertices) are triangulated at the end. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/building_fit.py:446-478`
  This is geometric decimation with a measured bound on the collapsed path, not the vertex-range guidance in `SKILL.md`
  check 5.

## `model.cfg` generation

- **Skeleton and section sources.** It writes `CfgSkeletons` with a `Default` class (`isDiscrete=1`), an
  optional named skeleton built from the unique animation selections in order, emitted as `(bone, "")`
  pairs, and `CfgModels` with a `Default` class followed by the model class carrying `sections[]`.
  `collect_sections` takes the union of `sections` plus
  `hidden_selections`; only if that union is empty, and only for `STATIC_ITEM`, `CONTAINER` or `CLOTHING`
  assets, does it fall back to the vertex groups of `RESOLUTION` LOD meshes whose names do not match the
  case-insensitive pattern `component` followed by digits. `[UPSTREAM-CODE]` `dayz_model_tools/modules/config_generator.py:30-39`,
  `dayz_model_tools/modules/config_generator.py:62-89`
- **`rotation` versus `translation` emissions.** Both emit `type`, `selection` and `source` first. For
  `rotation` the emitter then adds `axis`, `memory` as the number `0` or `1`, `minValue`, `maxValue`,
  `angle0` and `angle1`; for `translation` it adds the same fields but `offset0` and
  `offset1` in place of the angles. Any other animation type gets only the three common fields. `[UPSTREAM-CODE]` `dayz_model_tools/modules/config_generator.py:82-86`
  `SKILL.md` check 3 requires `selection`, `axis` and `source`, and separately says `speed` values should
  be reasonable; it does not require a `memory` field. The `memory`, `minValue`/`maxValue` and
  `angle0`/`angle1` or `offset0`/`offset1` fields above are what the generator emits, and the separate
  `translation` shape with `offset0`/`offset1` is the new detail.

## `config_generator` class and `scope` rules

- **The generator is bpy-independent.** The module states it does not depend on `bpy` and accepts only a
  scene-like object, so it can be tested outside Blender. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/config_generator.py:1-6`
- **Class and `scope` mapping.** `CLOTHING` returns early through its own clothing config generator and
  never reaches this mapping. For `BUILDING`, `BUILDING_DOORS` and `LADDER_BUILDING` the class is prefixed
  to `land_<model>` unless the model name already starts with `land_` (checked lowercased); the parent is an
  explicitly set parent class when one is given (and is not `Inventory_Base`), and `HouseNoDestruct`
  otherwise, with `scope=1`. For `CONTAINER` the parent is likewise an explicit non-`Inventory_Base` parent
  when given, else `Container_Base`, with `scope=2`; everything else falls back to `Inventory_Base` (or the
  explicit parent) with `scope=2`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/config_generator.py:111-125`
  `HouseNoDestruct` is already in `skills/dayz-doors/SKILL.md`; `scope=1` for buildings and the headless
  separation are new.

## Packaging order and server-side economy files

- **`package_item` writes artifacts in this order.** It creates `<mod_root>\<name>`: (1) `data\` with PAA
  textures, rvmat files and `_damage`/`_destruct`; (2) exports the dressed `p3d` as `<name>.p3d` and the
  ground `p3d` as `<name>_g.p3d` via `_export_p3d_objects(..., 'CUSTOM')`; (3) `model.cfg`; (4)
  `config.cpp`. The `model.cfg` and `config.cpp` files are written in ASCII with `newline='\n'`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/clothing_package.py:429-444`,
  `dayz_model_tools/modules/clothing_package.py:317-332`
  The module layout is already in `skills/dayz-clothing/SKILL.md`; the exact order and the ASCII/`\n` choice
  are new.
- **`types.xml` and the `cfgeconomycore` line live outside the mod.** Each item is merged by name into
  `<mod folder>_server\types.xml` (a sibling of the mod folder) with its category, usage entries, quantity
  (`nominal`, defaulting to 4 for containers and 10 otherwise) and lifetime; containers use **45 days**
  (3888000 seconds; other items use 14400 seconds). Beside it the code writes `cfgeconomycore_radek.xml`,
  an instruction file holding the `<ce folder="<mod>_ce">` line to paste into the mission's
  `cfgeconomycore.xml`. That folder is outside the mod and is not
  packed into the PBO. `[UPSTREAM-CODE]` `dayz_model_tools/modules/item_fit.py:384-414`
  The skill has no `cfgeconomycore` coverage today.

## A binarize side effect: `author = SAPlugin`

- **Every P3D carries a fixed `author = SAPlugin` LOD property.** The writer removes any existing `author`
  property from all LODs and writes `author = SAPlugin` on the **Geometry LOD**; a
  model without a Geometry LOD carries it on the first LOD, and a model with no LODs gets nothing. Any other `author` value is overwritten and the
  injection cannot be disabled. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:149-158`
- **Binarize normalises the value to lowercase `saplugin`.** After binarization the property has moved into
  the ODOL and reads `saplugin`, not `SAPlugin`. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:75-77`
  Useful as a general binarize behaviour: a named LOD property may not survive with its original case.

## Locating the game, DayZ Tools and Object Builder

- **What counts as a valid install.** The game is a folder containing `DayZ_x64.exe` or
  `DayZDiag_x64.exe`; DayZ Tools is a folder containing `Bin\Binarize\binarize.exe`. FileBank is expected at
  `Bin\PboUtils\FileBank.exe`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:26-37`,
  `dayz_model_tools/modules/clothing_package.py:137-143`
- **Search sources.** It checks, in order, the saved setting (a folder, a `Bin`/`Binarize` subfolder or the
  `.exe` itself, normalised upward), the cached result, then registry candidates, every Steam library
  (`libraryfolders.vdf`), the hard-coded usual install paths and per-drive guesses on every existing drive.
  The registry candidates differ by target: the game uses only the Steam uninstall entries for
  `App 221100`; DayZ Tools uses the Bohemia key `Dayz Tools` under
  `HKCU\Software\Bohemia Interactive` plus the Steam uninstall entries for `App 830640`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:89-123`
- **Deep search fallback.** `deep_search` walks all existing drives to depth **6**, skipping system folders
  (`windows`, `$recycle.bin`, `appdata`, `node_modules`, `winsxs`, ...) and dot-folders, looking for
  `dayz_x64.exe`/`dayzdiag_x64.exe` in any folder and for `binarize.exe` only inside a folder named
  `binarize` whose grandparent holds the DayZ Tools marker; timeout **120 s**;
  the UI button is "Hledat na všech discích". A successful cached result is reused while its marker still
  exists; only a failed search is cached, for **20 s**, so a panel repaint does not
  re-scan the drives after a miss. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:480-518`,
  `dayz_model_tools/modules/clothing_package.py:89-100`
- **The changelog states the same discovery contract for another PC.** "SESTAVIT MOD" searches the DayZ
  Tools and Steam registries, all Steam libraries (`libraryfolders.vdf`) and common folders on all drives,
  not only the author's disks. A **Paths** box shows what was found, allows a manual folder or a direct
  `binarize.exe`, and the search error is shown in the panel with what is missing and what to do.
  `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:160`, `dayz_model_tools/CHANGELOG.md:157`
- **Buldozer registry key and command line.** The add-on reads (and, when needed, writes) the external
  viewer stored in
  `HKCU\Software\Bohemia Interactive\Dayz Tools\Object Builder\CConfig`, value `%External Viewer`, as
  `<game>\DayZ_x64.exe -buldozer -noland -profiles=P:\Buldozer -window -nopause`. Object Builder is looked
  up at `<DayZ Tools>\Bin\ObjectBuilder\ObjectBuilder.exe` and counts only if that file exists. If the stored viewer's executable path does not exist, the add-on rewrites it
  pointing at the game install (creating `P:\Buldozer` only when a `P:\` drive exists); with no game found
  it leaves the value alone. `[UPSTREAM-CODE]` `dayz_model_tools/modules/buldozer.py:24-34`,
  `dayz_model_tools/modules/buldozer.py:46-64`
  The pack already assumes a `P:\` work drive, but the registry key and the `-buldozer -noland
  -profiles=P:\Buldozer` line are new.

## Preview clips and test poses

- **Eight vanilla player clips with their exact paths.** IDLE `p_erc_idle.anm`, WALK `p_erc_walkF.anm`,
  RUN `p_erc_runF.anm`, CROUCH_IDLE `p_cro_idle.anm`, CROUCH_WALK `p_cro_walkF.anm`,
  PUNCH_R `p_erc_attackR_01_ras.anm`, PUNCH_L `p_erc_attackL_01_ras.anm`, HEAVY_PUNCH
  `p_erc_attackR_charged_R_01.anm`, all under `P:\DZ\anims\anm\player\...`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/clothing_blender.py:976-985`
  These are preview fixtures, useful for a weight/deformation bench rather than for the PBO build itself.
- **Four test poses with per-bone Euler rotations.** `HANDS_UP` (leftarm/rightarm/forearms), `CROUCH`
  (pelvis plus upleg/leg), `WALK` (alternating arms/legs, a second keyframe inverted at frame **24**, end at
  **36**) and `ATTACK` (spine2 plus arms/forearms). Every bone in the armature is keyframed at zero rotation
  at frame **1** and back at zero at the final frame (**24**, or **36** for `WALK`); only the preset's named
  bones, when present in the armature, are keyframed at the pose at frame **12** (and, for `WALK`, inverted
  at frame **24**).
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_blender.py:933-945`
  Minimum poses to see deformation without loading a vanilla animation.

## Templates

Each block below is a `[DESIGN]` reconstruction of what the add-on emits or calls, with the source citation
for its fields. Placeholders are in `<>`.

`[DESIGN]` CfgMods / `worldScriptModule`, from `dayz_model_tools/modules/vehicle_fit.py:1127-1144`
(see `dayz_model_tools/modules/vehicle_fit.py:1135-1140`).
```cpp
class CfgMods
{
    class <mod>
    {
        dir = "<first component of the game prefix>";
        name = "<display name>";
        type = "mod";
        dependencies[] = { "World" };

        class defs
        {
            class worldScriptModule
            {
                value = "";
                files[] = { "<prefix-with-forward-slashes>/scripts/4_World" };
            };
        };
    };
};
```

`[DESIGN]` binarize invocation, from `dayz_model_tools/modules/clothing_package.py:453-467`.
```
binarize.exe -silent -maxProcesses=4 -textures=<work>\tex <work>\src <out>
```

`[DESIGN]` FileBank invocation, from `dayz_model_tools/modules/clothing_package.py:468-472`.
```
FileBank.exe -property "product=dayz ugc" -property prefix=<mod> -dst <work>\stage <stage>
```

`[DESIGN]` generic `model.cfg` for a `rotation` and a `translation` animation, from
`dayz_model_tools/modules/config_generator.py:30-39` and `dayz_model_tools/modules/config_generator.py:62-89`.
The skeleton class appears only when at least one animation names a selection; the `Default` class under
`CfgModels` is always emitted.
```cfg
class CfgSkeletons
{
    class Default
    {
        isDiscrete = 1;
        skeletonInherit = "";
        skeletonBones[] = {};
    };
    class <skeleton>: Default
    {
        skeletonInherit = "Default";
        skeletonBones[] = { "<selection>", "" };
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
    class <model>: Default
    {
        skeletonName = "<skeleton>";
        sections[] = { "<selection>", "<selection>" };
        class Animations
        {
            class <rotation_anim>
            {
                type = "rotation";
                selection = "<selection>";
                source = "<source>";
                axis = "<axis>";
                memory = <0 or 1>;
                minValue = <min>;
                maxValue = <max>;
                angle0 = <angle0>;
                angle1 = <angle1>;
            };
            class <translation_anim>
            {
                type = "translation";
                selection = "<selection>";
                source = "<source>";
                axis = "<axis>";
                memory = <0 or 1>;
                minValue = <min>;
                maxValue = <max>;
                offset0 = <offset0>;
                offset1 = <offset1>;
            };
        };
    };
};
```

`[DESIGN]` class / base / `scope` skeletons, from `dayz_model_tools/modules/config_generator.py:111-125`.
These are the default parents; an explicitly configured parent (other than `Inventory_Base`) overrides the
building and container defaults, and `CLOTHING` is emitted by a separate clothing generator instead.
```cpp
class land_<model> : HouseNoDestruct
{
    scope = 1;
};

class <model> : Container_Base
{
    scope = 2;
};

class <model> : Inventory_Base
{
    scope = 2;
};
```

`[DESIGN]` `to_cpp` emission shape, from `dayz_model_tools/modules/vehicle_templates.py:98-109`: recursive
classes, non-integer floats at 6 decimals with trailing zeros trimmed, integer-valued floats with one
decimal, lists as `{a, b}`, strings quoted.
```cpp
class <Class>
{
    <property> = <value>;
    <list>[] = { <a>, <b> };
    <string> = "<value>";
    class <Inner>
    {
        <property> = <value>;
    };
};
```

`[DESIGN]` Buldozer external-viewer command line, from `dayz_model_tools/modules/buldozer.py:24-34` and
`dayz_model_tools/modules/buldozer.py:46-64`. Stored at
`HKCU\Software\Bohemia Interactive\Dayz Tools\Object Builder\CConfig`, value `%External Viewer`.
```
<game>\DayZ_x64.exe -buldozer -noland -profiles=P:\Buldozer -window -nopause
```

## Porting candidates

Algorithms worth reimplementing headless. "Input" is what the routine consumes; "output" what it returns.

| Candidate | What it solves | Input | Output | Dependencies |
|---|---|---|---|---|
| Resolved-vertex counter (`weapon_fit.py:478-510`) | Pre-binarize cost of a LOD | Mesh vertices, UVs, normals | Unique `(v, uv, normal)` triplets, or `(v, normal)` pairs without an active UV layer | none (stdlib) or numpy |
| Vertex fitter (`weapon_fit.py:475`, `:513-546`, `:757-761`) | Shrink an over-budget LOD | Mesh, budget, protected groups | Fitted mesh and a final count that can still exceed the limit | bpy + numpy |
| Config flattener / `to_cpp` (`vehicle_templates.py:98-109`) | Config a bare binarize accepts | Parsed class tree | Inheritance-free `config.cpp` text | none |
| Build orchestrator (`clothing_package.py:447-472`) | Copy, binarize, count, pack | Mod tree, tool paths | PBO path + diagnostic messages; raises only on count shortfall or missing PBO | bpy (panel PBO-output path) + stdlib `subprocess` |
| Item face-budget ladder (`item_fit.py:43`, `:267-276`) | Choose decimation steps per LOD | Face counts, container flag | Ratio sequence | none |
| Item memory-point derivation (`item_fit.py:283-289`) | `invview`, throwing impulse, bbox | Centre, half extents, per-kind `invview` direction | Named points | none or numpy |
| Building LOD decimation + deviation check (`building_fit.py:446-478`) | LODs 1/2/3; bound checked only on the collapsed path | Mesh, target ratio | Decimated LOD (dissolved path unchecked) | bpy + numpy/BVH |
| Generic `model.cfg` generator (`config_generator.py:30-89`) | Sections and animation blocks | Sections, hidden selections, vertex groups, animation defs | `model.cfg` text | none |
| `config_generator` (`config_generator.py:1-6`, `:111-125`) | Class/`scope` mapping without Blender | Scene-like object | `config.cpp` text | none |
| Tool discovery (`clothing_package.py:89-123`, `:480-518`) | Find DayZ / DayZ Tools on another PC | Registry, Steam libraries, drives | Game/tools paths | none (stdlib `os`, `re`, `time`, `winreg`) |

## Conflicts with this skill

- **Vertex budget: the add-on hardcodes a number this pack measured lower and non-portable.** The add-on's
  comment says "binarize rejects a LOD above 65535 vertices (`Too many vertices`)", the working constant is
  `ODOL_VERTEX_BUDGET = 45000`, it aims at `60000` (`ratio *= 60000/count*0.92`, checked up to 6 times, with
  the final count not guaranteed to be at or below the target), and it
  counts **vertex × UV × normal triplets** when a UV layer is present. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:475`, `dayz_model_tools/modules/weapon_fit.py:513-518`,
  `dayz_model_tools/modules/weapon_fit.py:757-761`
  This pack measures the resolved-vertex ceiling at **46.133** on the HH-60G (×1.4205) and ×1.46 on the OH-1;
  the 65535 figure is a false friend and the cap is model-dependent. See
  `skills/dayz-vehicles/SKILL.md` invariants 24 and 27 and
  `skills/dayz-vehicles/references/binarize-vertex-budget.md`. `[INFERRED]`
  A model that passes the add-on's `45000`/`60000` gate can still be refused by `binarize` with
  `Too many vertices`. **The pack's measurement wins**: re-measure per model and let the three-state
  `binarize` verdict be the gate, not the add-on's constant.
- **Invocation: the add-on's direct `binarize.exe` call carries no `-addon`.** Its argv is `-silent`,
  `-maxProcesses=4` and `-textures=...` on a bare staged tree, while this skill's direct-call notes require
  a dedicated `-addon` folder so vanilla class context is available. Read the add-on's call as a historical
  bare-tree invocation, not as a recipe for the Pack's validated environment. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/clothing_package.py:453-457`
  The `to_cpp` flattening (no inheritance) is the matching difference of invocation, not a separate
  conflict: this skill's AddonBuilder path supplies vanilla class context via
  `-addon`, while the add-on calls `binarize` on a bare tree. `[INFERRED]`

## Not verified

- Nothing here was checked against vanilla data or in game. In particular, the **vertex budgets** (`45000`
  working, `60000` target, `65535` hard) and the triplet counter have not been run against this pack's models;
  the conflict above must be settled by re-measuring per model, not by adopting the constant.
- The literal **`binarize` flags** (`-silent -maxProcesses=4 -textures=`) have not been reproduced with the
  Binarize revision this pack uses. This skill's own direct-call notes say a direct `binarize.exe` needs a
  dedicated `-addon` folder and that the working directory decides where cited files are found; verify both
  before copying a bare call.
- The **`FileBank` argument** `product=dayz ugc` is a single argv element in the add-on; confirm the
  header it writes rather than inferring the argument split.
- The **face budgets** `8000`/`20000`, the `12`-face floor from the second LOD on, and the `(1.0, 0.5, 0.25, 0.1)` ladder are
  untested on this pack's items; they are a lead for check 5, not a replacement for it.
- The **item memory-point formulas** (`invview` with `1.9*max(r)`, `max(0.25, ...)`; throwing impulse at
  the second P3D coordinate `+ 0.1*r[1]`) have not been compared with the values in a vanilla item of the same size.
- The **building decimation check** (`max(0.1, 0.015*size)`, 2° dissolve) has not been measured on a building
  here; the BVH deviation metric and its acceptance bound are upstream design only.
- The **`author = SAPlugin` → `saplugin`** lowercase normalisation has not been reproduced with this pack's
  Binarize; treat "a named LOD property may change case on binarize" as the lead to test.
- The **`types.xml` / `cfgeconomycore_radek.xml`** schema, the `<mod>_server` location and the **45-day** container
  lifetime are read from the add-on's code and changelog; confirm against a server that loads the map.
- The **`CfgMods` / `worldScriptModule`** template has not been compiled or binarized as written here.
- The **`scope=1` for buildings** and `Container_Base` mapping have not been compared with this pack's doors
  guidance; only the template shape is recorded, not a verified class hierarchy.
- The **preview clip paths** under `P:\DZ\anims\anm\player\` assume that mount exists on the machine; they
  were not opened. The **test poses** were not applied to a skeleton here.
