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

- **Two literal tool invocations**, with working-directory and timeout: `binarize.exe -silent
  -maxProcesses=4 -textures=<work>\tex <work>\src <out>` and `FileBank.exe -property product=dayz ugc
  -property prefix=<mod> -dst <work>\stage <stage>`. The add-on stages into `%TEMP%`, which matches this
  skill's rule to build outside `P:\`.
- **A build gate by counting models**: one output `.p3d` per source `.p3d`, plus a stdout/stderr filter and a
  "FileBank produced no PBO" failure — a check this skill does not enumerate today.
- **`binarize` on a bare source tree has no vanilla class context**, so the add-on flattens `config.cpp` with
  no inheritance. On this skill's AddonBuilder path the class context comes from `-addon`, so the flattening
  is a workaround for a direct call, not an engine requirement.
- **Round budget numbers for the add-on's own fitter**: `ODOL_VERTEX_BUDGET = 45000`, a `60000` target, a
  hard `65535`, and counting of `(vertex, uv, normal)` triplets. The 65535 is a conflict: this pack measured a
  lower, non-portable ceiling (see `## Conflicts with this skill`).
- **An item LOD contract**: face budgets `8000`/`20000`, `lodnoshadow=1` per visual LOD, numeric
  Geometry/View/Fire resolutions (`1.0e13`, `6.0e15`, `7.0e15`), a mass formula, and the full memory-point set
  with its `invview` and `throwingimpulseposition` formulas.
- **A building LOD recipe** with ratios `1.0 / 0.35 / 0.08` and a measured deviation gate that rejects an
  over-decimated LOD rather than shipping it.
- **Economy files live outside the PBO**: per-item `types.xml` in `<mod>_server\` next to a
  `cfgeconomycore.xml` line, with container lifetime 45 days.
- **Tool discovery and a binarize side effect**: registry/Steam/all-drive search for DayZ and DayZ Tools, and
  a fixed `author = SAPlugin` LOD property that binarize writes lowercased to `saplugin`.

## Binarize's vertex ceiling and how the add-on counts vertices

- **Hard ceiling `65535`, working budget `ODOL_VERTEX_BUDGET = 45000`.** The code comment says `binarize`
  refuses a LOD above 65535 vertices (`"Too many vertices"`). `fit_vertex_budget` / `protect_and_fit` shrink
  down to `limit = 60000`; the `build_weapon` loop retries up to **6** times with
  `ratio *= 60000/count*0.92`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:475`,
  `dayz_model_tools/modules/weapon_fit.py:513-518`, `dayz_model_tools/modules/weapon_fit.py:757-761`
  (Conflict with this pack: `## Conflicts with this skill`.)
- **What it counts is resolved triplets, not source vertices.** `render_vertices` deduplicates
  `(v, round(u, 5), round(v_, 5))`; `odol_vertices` deduplicates
  `(vertex_index, round(normal, 3), round(uv, 5))`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:478-492`
- **Budget allocation.** `budget_scale` reserves the vertices of fixed pieces (proxies) and distributes the
  rest. `protect_and_fit` leaves intact the vertices of groups matching `proxy*` and pieces below **200**
  vertices. `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:495-546`
- **Why it matters here.** These two counters are the add-on's pre-binarize estimate of what the LOD will cost
  once resolved; they are what its budget gate compares against. `[INFERRED]` same citations.

## Running binarize and FileBank by hand

- **Literal binarize call.** `binarize.exe -silent -maxProcesses=4 -textures=<work>\tex <work>\src <out>`,
  timeout **1200 s**. The add-on first copies the mod to `%TEMP%\dmt_build_*\src\<mod>`, excluding
  `*.png,*.blend,*.blend1,__pycache__`, then binarizes and collects the output `.p3d` files.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:453-467`
  The literal `-textures=` and `-maxProcesses=4` flags are the new part; the requirement to stage outside
  `P:\` is already in this skill (`SKILL.md`, AddonBuilder workflow).
- **Literal FileBank call and PBO destination.**
  `FileBank.exe -property product=dayz ugc -property prefix=<mod> -dst <work>\stage <stage>`, timeout
  **300 s**; the resulting `.pbo` is copied to `<game>\@<mod>\addons\<mod>.pbo`, and `addons` is created if it
  is missing. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:468-472`
  This is the same packer the skill already names for header properties
  (`references/dayz-1-30-pbo-build.md`, `FileBank -property prefix=gui -property fsShadowing=1`).
- **Build gate: one output `.p3d` per source `.p3d`.** It counts `.p3d` in the source mod (`expected`) and in
  the binarized output (`built`); if `built < expected` it raises
  `RuntimeError('Binarize vytvoril jen {built} z {expected} modelu: ...')`. Output is scanned with
  `error|cannot|invalid|out of bounds`, ignoring `No entry`. It also fails if FileBank does not create the
  PBO. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:458-470`

## A config.cpp binarize can consume

- **`to_cpp` re-emits the config with no inheritance**, because a bare `binarize` call does not know the
  vanilla classes. It writes `class ... { valores = ...; }` recursively; the source comment says
  "back to config text, **without inheritance (binarize does not know the vanilla classes)**". Floats are
  formatted to 6 decimals with trailing zeros trimmed, lists as `{a, b}`, strings quoted. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/vehicle_templates.py:98-109`
  This skill's AddonBuilder path does provide class context (`-addon`; `SKILL.md`, AddonBuilder workflow
  and direct-call notes), so read the flattening as a workaround for a tool invoked without vanilla context,
  not as an engine requirement. `[INFERRED]`
- **`CfgMods` with a forward-slash `worldScriptModule` path.** It emits `CfgMods` with `dir`, `name`,
  `type = "mod"`, `dependencies[] = { "World" }`, and
  `class worldScriptModule { value = ""; files[] = { "<prefix>/scripts/4_World" }; }`, where `<prefix>` is the
  mod prefix with `\` replaced by `/`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/vehicle_fit.py:1127-1144`
  (see `dayz_model_tools/modules/vehicle_fit.py:1140`). This is the correct form for the failure this pack
  already records: a module path written with backslashes can load none of the mod's scripts, silently, on
  1.30 (`skills/dayz-vehicles/SKILL.md:65`).

## Item LOD budgets, resolutions and memory points

- **Face budget per LOD.** `LOD_FACE_BUDGET = {False: 8000, True: 20000}` (keyed by "is container"). The
  first visual LOD's target reduction is `min(1, budget/faces)`, then it walks the steps
  `(1.0, 0.5, 0.25, 0.1)` for containers and `(1.0, 0.5, 0.25)` for the rest; if a LOD would fall below
  **12** faces the chain stops. `[UPSTREAM-CODE]` `dayz_model_tools/modules/item_fit.py:43`,
  `dayz_model_tools/modules/item_fit.py:267-276`
  This is a face budget and a step policy; `SKILL.md` check 5 only gives vertex ranges.
- **Visual LOD properties.** Each visual LOD is marked `RESOLUTION` with value `i+1` and the property
  `lodnoshadow=1`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/item_fit.py:276`
- **Collision and special LOD resolutions.** It adds `GEOMETRY` boxes with resolution `1.0e13`, properties
  `autocenter=0` and a computed mass, plus `VIEW_GEOMETRY` at `6.0e15` and `FIRE_GEOMETRY` at `7.0e15` with
  an rvmat. Mass is `mass_ref * clamp(vol_l/vol_ref, 0.25, 4.0)`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/item_fit.py:278-282`
  The numeric resolutions agree with the parser contract in `references/validation-scripts.md`
  (`geometry 1e13`, `memory 1e15`, `view 6e15`, `fire 7e15`).
- **Full memory-point set of an item.** It generates `boundingbox_min`, `boundingbox_max`, `ce_center`,
  `ce_radius`, `invview` and `throwingimpulseposition`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/item_fit.py:283-289`
- **`invview` and `throwingimpulseposition` formulas.**
  `invview = center + normalized_direction * max(0.25, 1.9*max(radius))`; the source comment compares the
  vanilla box at **1.8×** and cereal at **2.4×** the radius.
  `throwingimpulseposition = center` with `y + 0.1*radius_y`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/item_fit.py:283-289`
  This skill currently requires only `ce_center`; `invview`, `boundingbox_*`, `ce_radius` and
  `throwingimpulseposition` are new here.

## Building LOD ratios and decimation

- **Ratios `(1.0, 1.0)`, `(2.0, 0.35)`, `(3.0, 0.08)`.** `LOD_RATIOS` produces Resolution LODs 1, 2 and 3 at
  those ratios. `[UPSTREAM-CODE]` `dayz_model_tools/modules/building_fit.py:18`
- **`_lod_decimate`: coplanar dissolve first, then collapse; then a deviation gate.**
  It first merges coplanar faces (`DECIMATE DISSOLVE`, angle **2°**, delimiting by `MATERIAL`/`UV`), then
  collapses to the target. It measures the maximum deviation against the original with a BVH and, if the
  result exceeds `max(0.1, 0.015*size)`, retries with a gentler ratio; if it still cannot meet the target it
  keeps only the dissolved faces and triangulates the n-gons. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/building_fit.py:446-478`
  This is geometric decimation with a measured acceptance bound, not the vertex-range guidance in `SKILL.md`
  check 5.

## `model.cfg` generation

- **Skeleton and section sources.** It writes `CfgSkeletons Default { isDiscrete=1 }`, an optional skeleton
  from `(bone, "")` pairs, and `CfgModels` with `sections[]`. `collect_sections` takes `sections` plus
  `hidden_selections`; if both are empty it uses the vertex-groups that are not named `componentN`.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/config_generator.py:30-39`,
  `dayz_model_tools/modules/config_generator.py:62-89`
- **`rotation` versus `translation` emissions.** For `rotation`: `type`, `selection`, `source`, `axis`,
  `memory`, `minValue`, `maxValue`, `angle0`, `angle1`. For `translation`: the same prefix but `offset0` and
  `offset1`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/config_generator.py:62-89`
  `SKILL.md` check 3 already requires `selection`/`axis`/`source`/`speed`/`memory`; the new detail is the
  separate `translation` shape with `offset0`/`offset1`.

## `config_generator` class and `scope` rules

- **The generator is bpy-independent.** The module states it does not depend on `bpy` and accepts only a
  scene-like object, so it can be tested outside Blender. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/config_generator.py:1-6`
- **Class and `scope` mapping.** For `BUILDING`, `BUILDING_DOORS` and `LADDER_BUILDING` the class is forced
  to `land_<model>` if it is not already, inherits `HouseNoDestruct`, and uses `scope=1`; `CONTAINER`
  inherits `Container_Base`; everything else inherits `Inventory_Base` with `scope=2`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/config_generator.py:111-125`
  `HouseNoDestruct` is already in `skills/dayz-doors/SKILL.md`; `scope=1` for buildings and the headless
  separation are new.

## Packaging order and server-side economy files

- **`package_item` writes artifacts in this order.** It creates `<mod_root>\<name>`: (1) `data\` with PAA
  textures, rvmat files and `_damage`/`_destruct`; (2) exports the dressed `p3d` as `<name>.p3d` and the
  ground `p3d` as `<name>_g.p3d` via `_export_p3d_objects(..., 'CUSTOM')`; (3) `model.cfg`; (4)
  `config.cpp`. Files are written in ASCII with `newline='\n'`. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/clothing_package.py:429-444`,
  `dayz_model_tools/modules/clothing_package.py:317-332`
  The module layout is already in `skills/dayz-clothing/SKILL.md`; the exact order and the ASCII/`\n` choice
  are new.
- **`types.xml` and `cfgeconomycore.xml` live outside the mod.** Each item is written to
  `<mod_folder>_server\types.xml` with its category, spawn locations, map quantity and lifetime; containers
  use **45 days**. A line for `cfgeconomycore.xml` sits beside it. That folder is outside the mod and is not
  packed into the PBO. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:55`
  The skill has no `cfgeconomycore` coverage today.

## A binarize side effect: `author = SAPlugin`

- **Every P3D carries a fixed `author = SAPlugin` LOD property.** It is written on the **Geometry LOD**; a
  model without a Geometry LOD carries it on the first LOD. Any other `author` value is overwritten and the
  injection cannot be disabled. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:75-77`
- **Binarize normalises the value to lowercase `saplugin`.** After binarization the property has moved into
  the ODOL and reads `saplugin`, not `SAPlugin`. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:75-77`
  Useful as a general binarize behaviour: a named LOD property may not survive with its original case.

## Locating the game, DayZ Tools and Object Builder

- **What counts as a valid install.** The game is a folder containing `DayZ_x64.exe` or
  `DayZDiag_x64.exe`; DayZ Tools is a folder containing `Bin\Binarize\binarize.exe`. FileBank is expected at
  `Bin\PboUtils\FileBank.exe`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:26-37`,
  `dayz_model_tools/modules/clothing_package.py:140`
- **Search sources.** It checks the saved setting, the Steam registry (`App 221100` for DayZ, `App 830640`
  for DayZ Tools under the Bohemia key `Dayz Tools`), every Steam library (`libraryfolders.vdf`), the usual
  install paths and every disk. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:103-123`
- **Deep search fallback.** `deep_search` walks all drives to depth **6**, skipping system folders
  (`windows`, `$recycle.bin`, `appdata`, `node_modules`, `winsys`, ...), looking for
  `dayz_x64.exe`/`dayzdiag_x64.exe` and for `binarize.exe` inside a `binarize` folder; timeout **120 s**;
  the UI button is "Hledat na všech discích". Results are cached for **20 s** so a panel repaint does not
  re-scan the drives. `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_package.py:480-518`,
  `dayz_model_tools/modules/clothing_package.py:89-100`
- **The changelog states the same discovery contract for another PC.** "SESTAVIT MOD" searches the DayZ
  Tools and Steam registries, all Steam libraries (`libraryfolders.vdf`) and common folders on all drives,
  not only the author's disks. A **Paths** box shows what was found, allows a manual folder or a direct
  `binarize.exe`, and the search error is shown in the panel with what is missing and what to do.
  `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:160`, `dayz_model_tools/CHANGELOG.md:157`,
  `dayz_model_tools/CHANGELOG.md:42`
- **Buldozer registry key and command line.** Object Builder stores the external viewer in
  `HKCU\Software\Bohemia Interactive\Dayz Tools\Object Builder\CConfig`, value `%External Viewer`, as
  `<game>\DayZ_x64.exe -buldozer -noland -profiles=P:\Buldozer -window -nopause`. Object Builder lives at
  `<DayZ Tools>\Bin\ObjectBuilder\ObjectBuilder.exe`. If the stored path does not exist, it rewrites it
  pointing at the game install. `[UPSTREAM-CODE]` `dayz_model_tools/modules/buldozer.py:21-26`,
  `dayz_model_tools/modules/buldozer.py:24`, `dayz_model_tools/modules/buldozer.py:30-64`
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
  **36**) and `ATTACK` (spine2 plus arms/forearms); keyframes at **1**, **12** and the final frame.
  `[UPSTREAM-CODE]` `dayz_model_tools/modules/clothing_blender.py:924-947`
  Minimum poses to see deformation without loading a vanilla animation.

## Templates

Each block below is a `[DESIGN]` reconstruction of what the add-on emits or calls, with the source citation
for its fields. Placeholders are in `<>`.

`[DESIGN]` CfgMods / `worldScriptModule`, from `dayz_model_tools/modules/vehicle_fit.py:1127-1144`
(see `dayz_model_tools/modules/vehicle_fit.py:1140`). The finding lists the fields but does not state a
`defs` wrapper, so this is a field sketch, not a complete valid class.
```cpp
class CfgMods
{
    class <mod>
    {
        dir = "<mod>";
        name = "<mod>";
        type = "mod";
        dependencies[] = { "World" };

        class worldScriptModule
        {
            value = "";
            files[] = { "<prefix-with-forward-slashes>/scripts/4_World" };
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
FileBank.exe -property product=dayz ugc -property prefix=<mod> -dst <work>\stage <stage>
```

`[DESIGN]` generic `model.cfg` for a `rotation` and a `translation` animation, from
`dayz_model_tools/modules/config_generator.py:30-39` and `dayz_model_tools/modules/config_generator.py:62-89`.
```cfg
class CfgSkeletons
{
    class Default
    {
        isDiscrete = 1;
    };
};

class CfgModels
{
    class <model>
    {
        sections[] = { "<selection>", "<selection>" };
        class Animations
        {
            class <rotation_anim>
            {
                type = "rotation";
                selection = "<selection>";
                source = "<source>";
                axis = "<axis>";
                memory = "<memory>";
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
                memory = "<memory>";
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
The `CONTAINER` branch names `Container_Base` but the finding does not state its `scope`.
```cpp
class land_<model> : HouseNoDestruct
{
    scope = 1;
};

class <model> : Container_Base
{
};

class <model> : Inventory_Base
{
    scope = 2;
};
```

`[DESIGN]` `to_cpp` emission shape, from `dayz_model_tools/modules/vehicle_templates.py:98-109`: recursive
classes, floats at 6 decimals with trailing zeros trimmed, lists as `{a, b}`, strings quoted.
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

`[DESIGN]` Buldozer external-viewer command line, from `dayz_model_tools/modules/buldozer.py:21-26`,
`dayz_model_tools/modules/buldozer.py:24` and `dayz_model_tools/modules/buldozer.py:30-64`. Stored at
`HKCU\Software\Bohemia Interactive\Dayz Tools\Object Builder\CConfig`, value `%External Viewer`.
```
<game>\DayZ_x64.exe -buldozer -noland -profiles=P:\Buldozer -window -nopause
```

## Porting candidates

Algorithms worth reimplementing headless. "Input" is what the routine consumes; "output" what it returns.

| Candidate | What it solves | Input | Output | Dependencies |
|---|---|---|---|---|
| Resolved-vertex counter (`weapon_fit.py:478-492`) | Pre-binarize cost of a LOD | Mesh vertices, UVs, normals | Unique `(v, uv, normal)` triplets | none (stdlib) or numpy |
| Vertex fitter (`weapon_fit.py:475`, `:513-546`, `:757-761`) | Shrink an over-budget LOD | Mesh, budget, protected groups | Fitted mesh | bpy + numpy |
| Config flattener / `to_cpp` (`vehicle_templates.py:98-109`) | Config a bare binarize accepts | Parsed class tree | Inheritance-free `config.cpp` text | none |
| Build orchestrator (`clothing_package.py:453-472`) | Copy, binarize, count, pack, verify | Mod tree, tool paths | PBO + pass/fail | none (stdlib `subprocess`) |
| Item face-budget ladder (`item_fit.py:43`, `:267-276`) | Choose decimation steps per LOD | Face counts, container flag | Ratio sequence | none |
| Item memory-point derivation (`item_fit.py:283-289`) | `invview`, throwing impulse, bbox | Centre, radius, direction | Named points | none or numpy |
| Building LOD decimation + deviation gate (`building_fit.py:446-478`) | LODs 1/2/3 that stay within a bound | Mesh, target ratio | Decimated LOD + accept/reject | bpy + numpy/BVH |
| Generic `model.cfg` generator (`config_generator.py:30-89`) | Sections and animation blocks | Sections, hidden selections, vertex groups, animation defs | `model.cfg` text | none |
| `config_generator` (`config_generator.py:1-6`, `:111-125`) | Class/`scope` mapping without Blender | Scene-like object | `config.cpp` text | none |
| Tool discovery (`clothing_package.py:103-123`, `:480-518`) | Find DayZ / DayZ Tools on another PC | Registry, Steam libraries, drives | Game/tools paths | none (stdlib `os`, `winreg`) |

## Conflicts with this skill

- **Vertex budget: the add-on hardcodes a number this pack measured lower and non-portable.** The add-on's
  comment says "binarize rejects a LOD above 65535 vertices (`Too many vertices`)", the working constant is
  `ODOL_VERTEX_BUDGET = 45000`, it targets `60000` (`ratio *= 60000/count*0.92`, up to 6 attempts), and it
  counts **vertex × UV × normal triplets**. `[UPSTREAM-CODE]`
  `dayz_model_tools/modules/weapon_fit.py:475`, `dayz_model_tools/modules/weapon_fit.py:513-518`,
  `dayz_model_tools/modules/weapon_fit.py:757-761`
  This pack measures the resolved-vertex ceiling at **46.133** on the HH-60G (×1.4205) and ×1.46 on the OH-1;
  the 65535 figure is a false friend and the cap is model-dependent. See
  `skills/dayz-vehicles/SKILL.md` invariants 24 and 27 and
  `skills/dayz-vehicles/references/binarize-vertex-budget.md`. `[INFERRED]`
  A model that passes the add-on's `45000`/`60000` gate can still be refused by `binarize` with
  `Too many vertices`. **The pack's measurement wins**: re-measure per model and let the three-state
  `binarize` verdict be the gate, not the add-on's constant.
- Nothing else in this harvest contradicts the skill. The `to_cpp` flattening (no inheritance) is a
  difference of invocation, not a conflict: this skill's AddonBuilder path supplies vanilla class context via
  `-addon`, while the add-on calls `binarize` on a bare tree. `[INFERRED]`

## Not verified

- Nothing here was checked against vanilla data or in game. In particular, the **vertex budgets** (`45000`
  working, `60000` target, `65535` hard) and the triplet counter have not been run against this pack's models;
  the conflict above must be settled by re-measuring per model, not by adopting the constant.
- The literal **`binarize` flags** (`-silent -maxProcesses=4 -textures=`) have not been reproduced with the
  Binarize revision this pack uses. This skill's own direct-call notes say a direct `binarize.exe` needs a
  dedicated `-addon` folder and that the working directory decides where cited files are found; verify both
  before copying a bare call.
- The **`FileBank` property string** `product=dayz ugc` is transcribed as the finding gives it; confirm the
  header it writes rather than inferring the argument split.
- The **face budgets** `8000`/`20000`, the `12`-face floor, and the `(1.0, 0.5, 0.25, 0.1)` ladder are
  untested on this pack's items; they are a lead for check 5, not a replacement for it.
- The **item memory-point formulas** (`invview` with `1.9*max(radius)`, `max(0.25, ...)`; throwing impulse at
  `y + 0.1*radius_y`) have not been compared with the values in a vanilla item of the same size.
- The **building decimation gate** (`max(0.1, 0.015*size)`, 2° dissolve) has not been measured on a building
  here; the BVH deviation metric and its acceptance bound are upstream design only.
- The **`author = SAPlugin` → `saplugin`** lowercase normalisation has not been reproduced with this pack's
  Binarize; treat "a named LOD property may change case on binarize" as the lead to test.
- The **`types.xml` / `cfgeconomycore.xml`** schema, the `<mod>_server` location and the **45-day** container
  lifetime are changelog statements only; confirm against a server that loads the map.
- The **`CfgMods` / `worldScriptModule`** template is a field sketch: the `defs` wrapper is not stated by the
  finding, so it has not been compiled or binarized as written.
- The **`scope=1` for buildings** and `Container_Base` mapping have not been compared with this pack's doors
  guidance; only the template shape is recorded, not a verified class hierarchy.
- The **preview clip paths** under `P:\DZ\anims\anm\player\` assume that mount exists on the machine; they
  were not opened. The **test poses** were not applied to a skeleton here.
- These preview findings (clips and poses) were kept in this harvest for completeness even though their
  suggested home is an in-game test bench, not the PBO build.

