# DayZ Model Tools 1.37.2 harvest for dayz-doors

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

- A complete generated **`class Doors`** for building doors: fields, `soundPos = "<selection>_action"`, `animPeriod = 1.0`, and all four sounds; the values are literal, not paraphrased (`dayz_model_tools/addon.py:949-962`).
- The sound-prefix rule for metal doors: **`doorMetalTwinBig`** when `door_sound_set == 'BIG_METAL'`, otherwise **`doorMetalSmall`**; the literal is `doorMetalTwinBig`, not `doorMetalBig` (`dayz_model_tools/addon.py:956`).
- The wood-door set **`doorWoodFrontOpen` / `doorWoodFrontClose` / `doorWoodFrontRattle` / `doorWoodFrontOpenABit`** and the extra `requiredAddons` entry **`DZ_Structures_Residential`** (`dayz_model_tools/modules/building_fit.py:675-678,699`).
- Full **`DamageSystem`** numbers: global `hitpoints = 1000`, zeroed `GlobalArmor`, per-door `transferToGlobalCoef = 0`, `fatalInjuryCoef = -1`, and `ArmorType` Projectile/Melee Health damage **2 / 2.5** (`dayz_model_tools/addon.py:959-962`, `dayz_model_tools/modules/config_generator.py:135-148`).
- A **multilingual door-name detector**: `door_name` matches a whole token (after stripping trailing digits) against the anchored regex `DOOR_TOKEN`; the separate tuple `DOOR_WORDS` at line 19 is not used by `door_name`, with excluded substrings `frame`, `jamb`, `zarub`, `zárub`, `trim`, `casing`, `rahmen`, `cadre`, `marco`, `рам`, `lintel`, `sill`, `prah`, `threshold`, `bell`, `sign` (`dayz_model_tools/modules/building_fit.py:19,111-127`).
- **Shape-based** fallback used only when no valid leaves were produced and no forced marks exist, plus the leaf-splitting thresholds (`dayz_model_tools/modules/building_fit.py:168-170,213-243`).
- A **manual mark** (`dmt_door = 1 / -1 / 0`) plus an over-selection warning at `door_share > 0.5` (`dayz_model_tools/modules/building_fit.py:173-186,202-209,255-257`, `dayz_model_tools/modules/building_ui.py:61-63`).
- Door **memory points** computed from geometry: `doorsN_axis` at both ends, `doorsN_action` at the leaf midpoint in the horizontal axes with `y = lo.y + 1.0`, `doorsN` at the leaf midpoint, and an opening angle of `±1.5707964` rad (`dayz_model_tools/modules/building_fit.py:589-610`).
- Full building **`Geometry` / `View` / `Fire`** constants: resolutions `1.0e13`, `6.0e15`, `7.0e15`, total mass `50000` on Geometry only, `map=house`, `damage=no`, `class=house`, `autocenter=0` on Geometry only (`dayz_model_tools/modules/building_fit.py:332-356,531-565`).
- The **`CfgSkeletons` + `CfgModels > Animations`** template for a building with several door leaves (`dayz_model_tools/modules/building_fit.py:613-661`).

## Building-door config: generated `class Doors` and `DamageSystem`

`[UPSTREAM-CODE]` This is the `BUILDING_DOORS` path shared by `addon.py` and `modules/config_generator.py`; the two sources describe the same generated block, so they are merged here with both citations. Rotation animations are grouped by `source` (or `selection` when `source` is empty), keeping the first animation per group (`setdefault`), and one Doors subclass is emitted per group.

| Field | Generated value |
|---|---|
| `displayName` | `"<source>"` |
| `component` | `"<source>"` |
| `soundPos` | `"<selection>_action"` |
| `animPeriod` | `1.0` |
| `initPhase` | `0.0` |
| `initOpened` | `0.0` |
| `soundOpen` | `"<prefix>Open"` |
| `soundClose` | `"<prefix>Close"` |
| `soundLocked` | `"<prefix>Rattle"` |
| `soundOpenABit` | `"<prefix>OpenABit"` |

`[UPSTREAM-CODE]` Sound-prefix selection:

| Condition | `prefix` |
|---|---|
| `door_sound_set == 'BIG_METAL'` | `doorMetalTwinBig` |
| otherwise | `doorMetalSmall` |

The literal is **`doorMetalTwinBig`**, not `doorMetalBig` (`dayz_model_tools/addon.py:956`).

`[UPSTREAM-CODE]` Generated **`DamageSystem`**:

| Path | Values |
|---|---|
| `GlobalHealth > Health` | `hitpoints = 1000` |
| `GlobalArmor` | `Projectile` and `Melee` health damage `= 0` |
| `DamageZones` (one per door) | `Health { hitpoints = 1000; transferToGlobalCoef = 0; }` |
| Damage zone component | `componentNames[] = {"<source>"}` |
| Damage zone fatality | `fatalInjuryCoef = -1` |
| Damage zone armor | `ArmorType`: `Projectile` Health damage `= 2`; `Melee` Health damage `= 2.5` |

Citations: `dayz_model_tools/addon.py:949-962` (prefix at `:956`, Door block at `:957`, DamageSystem at `:959-962`) and `dayz_model_tools/modules/config_generator.py:135-148`.

`[INFERRED]` Relative to this skill, `class Doors`, `component`, `initOpened`, `soundPos` and the need for a `DamageSystem` are already covered in [door-model-cfg-and-config.md](door-model-cfg-and-config.md). What is new here is the complete literal block, the two metal sound prefixes, and the concrete armor coefficients; the existing skill only requires `GlobalArmor` without values.

### Full building `config.cpp` from `building_fit`

`[UPSTREAM-CODE]` The building generator writes a different literal set for a house with wooden doors:

| Property | Literal value |
|---|---|
| Entity class | `Land_<name>`, unless `<name>` already starts with `land_` (checked case-insensitively) |
| Base | `HouseNoDestruct` |
| `scope` | `2` |
| `model` | generated model path |
| Doors `displayName` | `"door <i+1>"` (1-based leaf index) |
| Doors `component` | `"DoorsN"` (from `d["name"]`) |
| Doors `soundPos` | `"doorsN_action"` (from `d["selection"]`) |
| Doors `animPeriod` | `1` |
| Doors `initPhase` | `0` |
| Doors `initOpened` | `0` |
| `soundOpen` | `doorWoodFrontOpen` |
| `soundClose` | `doorWoodFrontClose` |
| `soundLocked` | `doorWoodFrontRattle` |
| `soundOpenABit` | `doorWoodFrontOpenABit` |
| `requiredAddons[]` | `{"DZ_Data","DZ_Structures","DZ_Structures_Residential"}` |
| `DamageSystem/GlobalHealth` | `hitpoints = 1000` |
| Per-door `DamageZone` | `hitpoints = 1000`, `transferToGlobalCoef = 0`, `componentNames[]`, `fatalInjuryCoef = -1` |

Citation: `dayz_model_tools/modules/building_fit.py:664-728` (sounds at `:675-678`, damage zone at `:681-691`, `requiredAddons` at `:699`, `scope` at `:707`).

`[INFERRED]` The `HouseNoDestruct` base, `scope`/`model` and the `class Doors` contract are already in [door-model-cfg-and-config.md](door-model-cfg-and-config.md). New for this skill: the literal wooden sound names and `DZ_Structures_Residential` as a required add-on. The existing checklist only says to verify sound names in `DZ\sounds\hpp\config.cpp`, without listing any.

## Detecting doors on an imported building

The add-on treats door detection as a three-stage fallback: names first, then shape, then manual face marks. The three stages share the same output, a list of door leaves that later becomes `class Doors`, `model.cfg` animations and Memory points.

### By name: multilingual tokens with exclusions

`[UPSTREAM-CODE]` The tuple `DOOR_WORDS` at line 19 is defined but not used by the building detector; `door_name` instead uses the anchored regex `DOOR_TOKEN`:

```
(door|doors|dver[eií]?|dveř[eí]?|dvířka|tür|tuer|türe|porte|puerta|porta|двер\w*|gate|vrata|branka)$
```

`[UPSTREAM-CODE]` `door_name` splits the name at camelCase boundaries and on non-alphanumeric separators, lowercases the tokens, removes tokens in `NOT_DOOR_TOKENS` (`outdoor`, `indoor`, `outdoors`, `indoors`), and requires a token to match `DOOR_TOKEN` as a whole after stripping **trailing** digits only (`re.sub(r'\d+$','',t)`). It then rejects the name if any remaining non-door token contains one of these substrings (`NOT_DOOR`):

```
frame, jamb, zarub, zárub, trim, casing, rahmen, cadre, marco, рам, lintel, sill, prah, threshold, bell, sign
```

`classify` applies `door_name` to both the per-face object name and the material name, and only when no forced marks exist and the face mark is `0`. Consequently, `Door_01`, `DoorLeft` and `dvere` count as doors; `Outdoor_Wall`, `Indoor`, `DoorFrame` and `zarubne` do not.

Citations: `dayz_model_tools/modules/building_fit.py:19`, `dayz_model_tools/modules/building_fit.py:111-127`, `dayz_model_tools/modules/building_fit.py:202-209`.

`[INFERRED]` This is new as automatic detection. This skill documents the manual door contract and its checklist asks for names to be verified by hand; it has no heuristic.

### By shape: thin vertical components and leaf splitting

`[UPSTREAM-CODE]` When the name/mark stage produced no valid leaves and no forced marks exist (`if not leaves and not forced`), the add-on searches mesh components that are thin and vertical — this fallback can therefore run even when names were present but rejected or produced no accepted leaf:

| Test | Threshold |
|---|---|
| Thin horizontal dimension | `min(dx, dz) < 0.2` |
| Not too tall | `dy < 2.8` |
| Not too wide | `max(dx, dz) < 2.0` |
| Component merge gap | `0.01` |
| Leaf shape: height | `1.6 < dy < 2.8` |
| Leaf shape: width | `0.5 < w < 2.0` |
| Leaf shape: thickness | `< 0.2` |

The first three rows are the per-component prefilter; the leaf-shape rows are the `_leaf_shape` test applied to each merged group afterwards.

`[UPSTREAM-CODE]` When named faces exist, it splits them by connected components (`_face_groups`), groups the pieces by contact with a gap of `0.02`, and classifies each cluster: a cluster is "small" when `max(s) < 0.3` under forced marks, otherwise when `s[1] < 1.2`. Small clusters are not discarded: each is merged into the nearest accepted leaf when its distance to that leaf is `< 0.3`, and is otherwise left static. "Several leaves" is decided only when the cluster is wide (`max(dx, dz) > 2.0`), not forced, and contains more than one tall piece (`>= 1.2 m`); the tall pieces become separate leaves and the rest become small pieces. A cluster is otherwise accepted as a door when forced, or when `dy < 3.2` and `max(dx, dz) < 2.6`. In the shape fallback, components containing a face marked `-1` are banned, glass faces are excluded from the leaf face lists, and glass fully inside a leaf's bounds (with `0.03` tolerance) is reclassified as part of that leaf.

Citations: `dayz_model_tools/modules/building_fit.py:168-170`, `dayz_model_tools/modules/building_fit.py:213-243`.

`[INFERRED]` New for the same reason as the name detector: this skill states the final naming contract, not how to find candidate doors on an arbitrary building mesh.

### Manual marking and over-selection warning

`[UPSTREAM-CODE]` A face attribute `dmt_door` (or an object property) takes three values:

| Value | Meaning |
|---|---|
| `1` | door |
| `-1` | not a door |
| `0` | leave it to the plugin |

A face attribute takes precedence over the object property when the face value is non-zero. When forced marks are present (`forced`), name detection is disabled, marked faces are collected directly, and a cluster counts as small only when `max(s) < 0.3`; small clusters within `< 0.3` of an accepted leaf are merged back into it, so the result is not simply "everything except small pieces". Faces marked `-1` are excluded from name detection and ban their whole component in the shape fallback, but a `-1` face whose material or object name matches a glass word is still classified as glass (the glass test runs before the name test). The generator records `doors_marked` and `door_share` (the fraction of faces whose kind starts with `door`); the UI warns when `door_share > 0.5` ("you probably marked the whole building").

Citations: `dayz_model_tools/modules/building_fit.py:173-186`, `dayz_model_tools/modules/building_fit.py:202-209,255-257`, `dayz_model_tools/modules/building_ui.py:61-63`.

`[INFERRED]` Neither the `0.5` threshold nor the marking flow appears in this skill; its checklist only asks to verify names visually. Treat `door_share > 0.5` as a cheap pre-build validation, not as proof that the marks are right.

## Building LODs, Memory points and model.cfg

### Geometry, View and Fire properties

`[UPSTREAM-CODE]` The building generator writes these LOD constants:

| LOD / property | Literal value |
|---|---|
| Geometry props (Geometry LOD only) | `('map','house')`, `('damage','no')`, `('class','house')`, `('autocenter','0')` |
| Geometry resolution | `1.0e13` |
| Geometry total mass | `50000` (Geometry only; View and Fire pass no mass) |
| View resolution | `6.0e15` |
| Fire resolution | `7.0e15` |
| Fire material (world boxes) | one penetration RVMAT per box, from the box centre via the `FIRE` material map (fallback `concrete`) |
| Box selection | `componentNN` for every box, plus the door selection `doorsN` on door boxes in Geometry, View and Fire; glass boxes carry no extra selection in Fire (empty selection tuple) and do not appear as extras in Geometry or View |
| Penetration material choice | KDTree over per-polygon centroids (`P[vertices].mean(0)`), not nearest face surface: the material of the polygon whose centroid is nearest the box centre, mapped through `FIRE`; door boxes in Fire always use `dz\data\data\penetration\wood.rvmat` and glass boxes always `dz\data\data\penetration\glass_house.rvmat`, bypassing the KDTree choice |

Citations: `dayz_model_tools/modules/building_fit.py:332-356`, `dayz_model_tools/modules/building_fit.py:531-565`.

`[INFERRED]` The LOD contract (what belongs in Geometry, View and Fire) is already in [lods-and-object-builder.md](lods-and-object-builder.md). New here: the literal resolution and mass values, and the nearest-centroid KDTree rule that picks each world box's penetration material.

### Memory points: hinge, axis, action and opening direction

`[UPSTREAM-CODE]` For each leaf the add-on computes the long axis (`along`) and emits:

| Memory point / output | Value |
|---|---|
| `doorsN_axis` | two points, low and high (`lo.y` to `hi.y`), at the hinge |
| `doorsN_action` | leaf midpoint in the horizontal axes, with `y = lo.y + 1.0` (handle height) |
| `doorsN` | midpoint of the leaf bounds |
| Returned door `DoorsN` | selection `doorsN` |
| Opening angle | `±1.5707964` rad |
| Opening direction | `+90°` or `-90°`, whichever moves the rotated free edge closest to `P.mean(0)`, the mean of all building vertices (not the bounding-box centre) |
| Also returned | leaf width (`s[along]`) |

`[UPSTREAM-CLAIM]` The code comment says the hinge is "the edge nearest the wall; with no information, the left edge" (`dayz_model_tools/modules/building_fit.py:598`). The implementation does **not** compute that proximity. It always takes `lo` along the long axis, centred across the thickness (`dayz_model_tools/modules/building_fit.py:599-600`), so the hinge lands on the edge with the smaller coordinate along that axis.

Citation: `dayz_model_tools/modules/building_fit.py:589-610`.

`[INFERRED]` The axis/action Memory contract is already in this skill; the new parts are the geometric construction, the fixed `1.0 m` action height and the `±1.5707964` rad opening decision. The hinge caveat is a real limitation to carry into any port: do not trust the comment, trust the lower-coordinate behaviour.

### Building `model.cfg` with door leaves

`[UPSTREAM-CODE]` The generated skeleton is discrete and inherits nothing; each animated selection is a bone, and each rotation has its own `CfgModels` animation:

| Block | Generated content |
|---|---|
| `CfgSkeletons <name>_skeleton` | `IsDiscrete=1; SkeletonInherit=""; SkeletonBones[]={ "doorsN","" ... }` |
| `CfgModels <name>: Default` | `SkeletonName="<name>_skeleton"; Sections[]={doorsN...};` |
| `class Animations` | one `class DoorsN` per leaf |
| Animation `type` | `"rotation"` |
| Animation `source` / `selection` | `"doorsN"` |
| Animation `axis` | `"doorsN_axis"` |
| Animation range | `minValue=0`, `maxValue=1` |
| Animation angles | `angle0=0`, `angle1=±1.5707964` |

Citation: `dayz_model_tools/modules/building_fit.py:613-661`.

`[INFERRED]` The `CfgSkeletons` / `CfgModels` contract is already in [door-model-cfg-and-config.md](door-model-cfg-and-config.md), and `dayz-pbo-build` covers the packaging side. What is new is the concrete multi-leaf template, including the `±1.5707964` rad angle and the naming pattern `DoorsN` / `doorsN` / `doorsN_axis`.

## Adjacent item-side items

These two items are about item families and hand grips, not about the building-door contract. Route future work on them to the item/basebuilding skills rather than duplicating them here.

### Item family table `KINDS`

`[UPSTREAM-CODE]` `KINDS` maps nine item families (`GENERIC`, `FOOD`, `DRINK`, `BANDAGE`, `PILLS`, `CASE`, `CRATE`, `CABINET`, `TENT`) to a schema with these fields: `cls` (vanilla parent class), `addon` (PBO `requiredAddons` entry), `container`, `ground`, `cargo`, `fire` (fire RVMAT key), `mass` (Geometry mass), `vol` (template volume), `cat` (economy category), `usage` (economy usage tuple), `weight` and `invview` (vector). `cat` and `usage` are separate fields: for example `GENERIC` has `cat='tools'` with `usage=('Town', 'Village')`, `CASE` has `cargo='flat'`, and `TENT` has `fire='cloth'`. Per-family values beyond these examples are in the source; they are not reproduced here.

Citation: `dayz_model_tools/modules/item_fit.py:19-38`.

`[INFERRED]` New for this pack: no existing skill carries this family schema. It belongs to an item/container or basebuilding skill, not to the door contract.

### Hand grip registered by script

`[UPSTREAM-CODE]` The generator writes `<mod>_scripts/scripts/4_World/<mod>_grips.c` containing a `modded class ModItemRegisterCallbacks` with `override void RegisterOneHanded(DayZPlayerType pType, DayzPlayerItemBehaviorCfg pBehavior)`, a `super.RegisterOneHanded(pType, pBehavior);` call, and then per item (sorted by class):

```c
pType.AddItemInHandsProfileIK("<cls>", "<asi>", pBehavior, "<anm>");
```

It also writes a `config.cpp` with `CfgPatches` class `<mod>_scripts` (`requiredAddons[]={"DZ_Data","DZ_Scripts"}`) and `CfgMods` class `<mod>_items` with `dir`, `name`, `type = "mod"`, `dependencies[] = {"World"}` and a nested `class defs` / `class worldScriptModule` (`value = ""`, `files[]={"<mod>/<mod>_scripts/scripts/4_World"}`), and keeps a `grips.json` holding `[grip, asi, anm]` per class, where `grip` is the key into the grip library.

Citation: `dayz_model_tools/modules/item_fit.py:152-203` (per-item call at `:167-168`, override at `:171-172`, `config.cpp` at `:173-202`).

`[INFERRED]` The concept is already covered elsewhere in the pack: `dayz-basebuilding` explains that the pose comes from the anim-graph registration through `ModItemRegisterCallbacks` + `AddItemInHandsProfileIK`, and `dayz-test-ingame` warns that `binarize` drops `.asi`/`.anm` without `-include`. New here is the concrete `RegisterOneHanded` override and the `CfgMods` layout. The door skill only needs this if a door-like prop is also carriable.

## Templates

`[DESIGN]` Generated `BUILDING_DOORS` block for metal doors. Reconstructed from the literal field names and values in `dayz_model_tools/addon.py:957-962` and `dayz_model_tools/modules/config_generator.py:135-148`.

```cpp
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
        soundOpen = "<prefix>Open";
        soundClose = "<prefix>Close";
        soundLocked = "<prefix>Rattle";
        soundOpenABit = "<prefix>OpenABit";
    };
};
```

`[DESIGN]` Generated `DamageSystem` for the same block. Values from `dayz_model_tools/addon.py:959-962` and `dayz_model_tools/modules/config_generator.py:135-148`.

```cpp
class DamageSystem
{
    class GlobalHealth
    {
        class Health
        {
            hitpoints = 1000;
        };
    };
    class GlobalArmor
    {
        class Projectile
        {
            class Health { damage = 0; };
            class Blood  { damage = 0; };
            class Shock  { damage = 0; };
        };
        class Melee
        {
            class Health { damage = 0; };
            class Blood  { damage = 0; };
            class Shock  { damage = 0; };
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

`[DESIGN]` Building `config.cpp` for wooden doors, reduced to the door and damage properties. Source: `dayz_model_tools/modules/building_fit.py:664-728` (sounds at `:675-678`, damage zone at `:681-691`, `requiredAddons` at `:699`, `scope` at `:707`).

```cpp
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
    class Land_<name> : HouseNoDestruct
    {
        scope = 2;
        displayName = "<display>";
        model = "\<game_prefix>\<name>.p3d";
        class Doors
        {
            class DoorsN
            {
                displayName = "door 1";
                component = "DoorsN";
                soundPos = "doorsN_action";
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
                class DoorsN
                {
                    class Health
                    {
                        hitpoints = 1000;
                        transferToGlobalCoef = 0;
                    };
                    componentNames[] = {"DoorsN"};
                    fatalInjuryCoef = -1;
                };
            };
        };
    };
};
```

`[DESIGN]` Building `model.cfg` with one rotation per leaf. Reconstructed from `dayz_model_tools/modules/building_fit.py:613-661`.

```cpp
class CfgSkeletons
{
    class <name>_skeleton
    {
        IsDiscrete = 1;
        SkeletonInherit = "";
        SkeletonBones[] =
        {
            "doorsN","",
            ...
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
    class <name> : Default
    {
        SkeletonName = "<name>_skeleton";
        Sections[] = {"doorsN", ...};
        class Animations
        {
            class DoorsN
            {
                type = "rotation";
                source = "doorsN";
                selection = "doorsN";
                axis = "doorsN_axis";
                minValue = 0;
                maxValue = 1;
                angle0 = 0;
                angle1 = <angle formatted to 7 decimals: 1.5707964 or -1.5707964>;
            };
        };
    };
};
```

`[DESIGN]` Generated grip registration script. Reconstructed from `dayz_model_tools/modules/item_fit.py:152-203` (per-item call at `:167`, override at `:171-172`).

```c
modded class ModItemRegisterCallbacks
{
    override void RegisterOneHanded(DayZPlayerType pType, DayzPlayerItemBehaviorCfg pBehavior)
    {
        super.RegisterOneHanded(pType, pBehavior);
        pType.AddItemInHandsProfileIK("<cls>", "<asi>", pBehavior, "<anm>");
    }
}
```

`[DESIGN]` Generated `config.cpp` that mounts the grip script, with the emitter's hierarchy from `dayz_model_tools/modules/item_fit.py:173-202`.

```cpp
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

This harvest carries no literal `.rvmat` file and no command-line invocation; the building generator only assigns penetration RVMAT paths chosen through the `FIRE` material map and the two fixed door/glass paths (`dayz_model_tools/modules/building_fit.py:531-565`). Do not invent an RVMAT template from that.

## Porting candidates

The add-on is a Blender add-on, so every mesh-touching function is assumed to use `bpy`; that is `[INFERRED]` from the package type, not from the cited lines. The template and data functions need no Blender.

| Candidate | What it solves | Inputs | Outputs | Dependencies |
|---|---|---|---|---|
| Multilingual door-name detector | Finds doors by name without geometry analysis | Object-name and material-name strings | Boolean/named door candidates | none |
| Door-shape detector and leaf splitter | Finds doors when the name/mark stage produced no leaves and no forced marks exist; separates multiple leaves | Mesh component bounds and connected face groups | Door leaves, multi-leaf flag | `bpy` `[INFERRED]` |
| Manual mark plus over-selection check | Lets a human override detection and flags an over-marked building | Face attribute `dmt_door` (`1`/`-1`/`0`), component sizes | Door face set, `doors_marked`, `door_share`, warning | `bpy` `[INFERRED]` |
| Door Memory-point and direction builder | Produces hinge axis, action point, centre and opening sign | Leaf geometry, mean of all building vertices | `doorsN_axis`, `doorsN_action`, `doorsN`, `angle` `±1.5707964`, width | `bpy`/math `[INFERRED]` |
| Building LOD box builder | Emits `componentNN` boxes and door selections with penetration materials (glass boxes carry no extra selection in Fire) | Box list, material names, `FIRE` map | Geometry/View/Fire LOD selections | `bpy` + KDTree `[INFERRED]` |
| `model.cfg` emitter | Writes a discrete skeleton and one rotation per leaf | Door list, skeleton name, angles | `model.cfg` text | none |
| `config.cpp` emitter | Writes `class Doors`, sounds and `DamageSystem` | Door list, sound prefix, required add-ons | `config.cpp` text | none |
| `KINDS` table | Resolves parent class, add-ons, mass/volume, `cat` and `usage` defaults per item family | Item family name | Parent class and default fields | none |
| Grip script emitter | Writes the `ModItemRegisterCallbacks` override and `CfgMods` mount | `grips.json` rows `[grip, asi, anm]` | `.c` script and `config.cpp` text | none |

`[INFERRED]` A headless port of the shape detector should replace `bpy` mesh objects with plain bounds/face-group data; the thresholds are the portable part and the Blender API is not.

## Conflicts with this skill

- **`component` case vs `source` case.** The building generator emits `component = "<d[\"name\"]>"` (`DoorsN`, capitalised) in `config.cpp` while `model.cfg` emits `source = "<d[\"selection\"]>"` and `selection = "<d[\"selection\"]>"` (`doorsN`, lower-case) (`dayz_model_tools/modules/building_fit.py:667-671,617-622,608-609`). This skill's contract treats `component` as the exact model.cfg interaction source and requires exact spelling and case across LODs, skeleton, animation and Doors fields ([door-model-cfg-and-config.md](door-model-cfg-and-config.md), `component` row). Whether the game matches these names case-insensitively was not checked. Keep the exact-match contract until that is verified; do not copy the case divergence as a pattern.
- **`scope` divergence between emitters.** The building generator emits `scope = 2` (`dayz_model_tools/modules/building_fit.py:707`), while the `BUILDING_DOORS` path in `addon.py` and `modules/config_generator.py` emits `scope = 1` for building types (`dayz_model_tools/addon.py:938`, `dayz_model_tools/modules/config_generator.py:124`). This skill's linked contract states that buildings ship `scope = 1` ([door-model-cfg-and-config.md](door-model-cfg-and-config.md), `scope` row). Decide which value a given building should ship before copying either template; the two upstream emitters do not agree.

## Not verified

None of the following was checked against the vanilla game data or in game by this pack:

- **Sound classes.** Confirm `doorMetalTwinBig`, `doorMetalSmall`, `doorWoodFrontOpen`, `doorWoodFrontClose`, `doorWoodFrontRattle` and `doorWoodFrontOpenABit` in `DZ\sounds\hpp\config.cpp`. The existing skill's checklist requires that lookup but ships no names, so a missing name here is a lead, not a fact.
- **`requiredAddons`.** Confirm `DZ_Structures` and `DZ_Structures_Residential` exist and are sufficient for a custom building with doors.
- **Detection thresholds.** The name list, exclusion list, `0.2` / `2.8` / `2.0` / `0.01` / `0.02` / `1.2` / `3.2` / `2.6` / `0.3` thresholds were read from code, not measured on vanilla houses; false positives and false negatives are unknown.
- **Over-selection warning.** `door_share > 0.5` is a heuristic; no test shows that a correct building stays below it.
- **Hinge and action point.** The action point at `lo.y + 1.0` and the `±1.5707964` rad direction were not played in game. The hinge is computed as the lower-coordinate edge along the long axis, despite the comment about the nearest wall (`dayz_model_tools/modules/building_fit.py:598-600`); check whether that matches the intended wall side in a real building.
- **LOD constants.** `Geometry` resolution `1.0e13`, mass `50000`, `View` `6.0e15`, `Fire` `7.0e15` and the Geometry props were not compared with a shipped vanilla building model.
- **Damage numbers.** `GlobalHealth/Health hitpoints = 1000`, `transferToGlobalCoef = 0`, `fatalInjuryCoef = -1` and `ArmorType` Health damage `2 / 2.5` were not compared with vanilla `DamageSystem` blocks.
- **`KINDS` accuracy.** The parent classes and economy values are the add-on's defaults, not verified vanilla economy definitions.
- **Generated output.** No generated `class Doors`, `model.cfg` or `config.cpp` from this add-on was built and spawned. The templates above are reconstructions from the cited code, not a tested mod.
- **Grip registration.** The `RegisterOneHanded` override and the `CfgMods` layout were not compiled; the pack's existing grip material lives in `dayz-basebuilding` and `dayz-test-ingame`.
