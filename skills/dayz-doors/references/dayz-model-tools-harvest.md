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
- A **multilingual door-name detector**: `door,dver,dveř,tür,tuer,porte,puerta,porta,двер,gate,vrata`, with excluded substrings such as `frame`, `jamb`, `trim`, `lintel`, `sill`, `threshold`, `bell`, `sign`, `zarub`, `rahmen`, `marco` (`dayz_model_tools/modules/building_fit.py:19,111-127`).
- **Shape-based** fallback for unnamed doors and the leaf-splitting thresholds (`dayz_model_tools/modules/building_fit.py:168-170,213-243`).
- A **manual mark** (`dmt_door = 1 / -1 / 0`) plus an over-selection warning at `door_share > 0.5` (`dayz_model_tools/modules/building_fit.py:173-186,202-209,255-257`, `dayz_model_tools/modules/building_ui.py:61-63`).
- Door **memory points** computed from geometry: `doorsN_axis` at both ends, `doorsN_action` at `lo.y + 1.0`, `doorsN` at centre, and an opening angle of `±1.5707964` rad (`dayz_model_tools/modules/building_fit.py:589-610`).
- Full building **`Geometry` / `View` / `Fire`** constants: resolutions `1.0e13`, `6.0e15`, `7.0e15`, total mass `50000`, `map=house`, `damage=no`, `class=house`, `autocenter=0` (`dayz_model_tools/modules/building_fit.py:332-356,531-565`).
- The **`CfgSkeletons` + `CfgModels > Animations`** template for a building with several door leaves (`dayz_model_tools/modules/building_fit.py:613-661`).

## Building-door config: generated `class Doors` and `DamageSystem`

`[UPSTREAM-CODE]` This is the `BUILDING_DOORS` path shared by `addon.py` and `modules/config_generator.py`; the two sources describe the same generated block, so they are merged here with both citations. Rotation animations are grouped by `source` (or `selection`) and one Doors subclass is emitted per group.

| Field | Generated value |
|---|---|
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

The finding calls out the literal explicitly: it is **`doorMetalTwinBig`**, not `doorMetalBig` (`dayz_model_tools/addon.py:956`).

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
| Entity class | `Land_<name>`, unless `<name>` already starts with `land_` |
| Base | `HouseNoDestruct` |
| `scope` | `2` |
| `model` | generated model path |
| Doors `component` | `"DoorsN"` |
| Doors `soundPos` | `"doorsN_action"` |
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

`[UPSTREAM-CODE]` `DOOR_WORDS` is a multilingual token list, plus a gate/gate-like word:

```
door, dver, dveř, tür, tuer, porte, puerta, porta, двер, gate, vrata
```

`[UPSTREAM-CODE]` `door_name` splits the name at camelCase boundaries and requires a **whole token** to be a door word after digits are stripped. It excludes names containing any of these substrings:

```
frame, jamb, trim, lintel, sill, threshold, bell, sign, zarub, rahmen, marco, ...
```

It also removes the tokens `outdoor`, `indoors`, `indoor` before deciding. Consequently, `Door_01`, `DoorLeft` and `dvere` count as doors; `Outdoor_Wall`, `Indoor`, `DoorFrame` and `zarubne` do not.

Citations: `dayz_model_tools/modules/building_fit.py:19`, `dayz_model_tools/modules/building_fit.py:111-127`. The exclusion list in the finding ends in `...`; only the names quoted above are literal.

`[INFERRED]` This is new as automatic detection. This skill documents the manual door contract and its checklist asks for names to be verified by hand; it has no heuristic.

### By shape: thin vertical components and leaf splitting

`[UPSTREAM-CODE]` With no name and no manual mark, the add-on searches mesh components that are thin and vertical:

| Test | Threshold |
|---|---|
| Thin horizontal dimension | `min(dx, dz) < 0.2` |
| Not too tall | `dy < 2.8` |
| Not too wide | `max(dx, dz) < 2.0` |
| Component merge gap | `0.01` |
| Leaf shape: height | `1.6 < dy < 2.8` |
| Leaf shape: width | `0.5 < w < 2.0` |
| Leaf shape: thickness | `< 0.2` |

`[UPSTREAM-CODE]` When names exist, it splits leaves by connected components (`_face_groups`), groups them by contact with a gap of `0.02`, discards small pieces, and decides "several leaves" when a group contains more than one tall piece (`>= 1.2 m`) and is wide (`> 2.0`). A group is accepted as a door when `dy < 3.2` and `max(dx, dz) < 2.6`.

Citations: `dayz_model_tools/modules/building_fit.py:168-170`, `dayz_model_tools/modules/building_fit.py:213-243`.

`[INFERRED]` New for the same reason as the name detector: this skill states the final naming contract, not how to find candidate doors on an arbitrary building mesh.

### Manual marking and over-selection warning

`[UPSTREAM-CODE]` A face attribute `dmt_door` (or an object property) takes three values:

| Value | Meaning |
|---|---|
| `1` | door |
| `-1` | not a door |
| `0` | leave it to the plugin |

When forced marks are present, the door is "everything except small pieces (`< 0.3 m`)". The generator records `doors_marked` and `door_share` (the fraction of door faces); the UI warns when `door_share > 0.5` ("you probably marked the whole building").

Citations: `dayz_model_tools/modules/building_fit.py:173-186`, `dayz_model_tools/modules/building_fit.py:202-209,255-257`, `dayz_model_tools/modules/building_ui.py:61-63`.

`[INFERRED]` Neither the `0.5` threshold nor the marking flow appears in this skill; its checklist only asks to verify names visually. Treat `door_share > 0.5` as a cheap pre-build validation, not as proof that the marks are right.

## Building LODs, Memory points and model.cfg

### Geometry, View and Fire properties

`[UPSTREAM-CODE]` The building generator writes these LOD constants:

| LOD / property | Literal value |
|---|---|
| Shared geo props | `('map','house')`, `('damage','no')`, `('class','house')`, `('autocenter','0')` |
| Geometry resolution | `1.0e13` |
| Geometry total mass | `50000` |
| View resolution | `6.0e15` |
| Fire resolution | `7.0e15` |
| Fire material | one penetration RVMAT per material |
| Box selection | `componentNN`, plus door selections `doorsN` or the glass selection |
| Penetration material choice | nearest face by KDTree, using the `FIRE` material map |

Citations: `dayz_model_tools/modules/building_fit.py:332-356`, `dayz_model_tools/modules/building_fit.py:531-565`.

`[INFERRED]` The LOD contract (what belongs in Geometry, View and Fire) is already in [lods-and-object-builder.md](lods-and-object-builder.md). New here: the literal resolution and mass values, and the nearest-face KDTree rule that picks each box's penetration material.

### Memory points: hinge, axis, action and opening direction

`[UPSTREAM-CODE]` For each leaf the add-on computes the long axis (`along`) and emits:

| Memory point / output | Value |
|---|---|
| `doorsN_axis` | two points, low and high, at the hinge |
| `doorsN_action` | midpoint at `lo.y + 1.0` (handle height) |
| `doorsN` | centre of the leaf |
| Returned door `DoorsN` | selection `doorsN` |
| Opening angle | `±1.5707964` rad |
| Opening direction | `+90°` or `-90°`, whichever sends the free edge toward the building centre |
| Also returned | leaf width |

`[UPSTREAM-CLAIM]` The code comment says the hinge is "the edge nearest the wall; with no information, the left edge" (`dayz_model_tools/modules/building_fit.py:598`). The finding adds an honest caveat: the implementation does **not** compute that proximity. It always takes `lo` along the axis (`dayz_model_tools/modules/building_fit.py:599-600`), so the hinge lands on the edge with the smaller coordinate.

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

## Adjacent item-side findings

These two findings come from the same review but are about item families and hand grips, not about the building-door contract. They are kept because they were part of the dayz-doors input; route future work on them to the item/basebuilding skills rather than duplicating them here.

### Item family table `KINDS`

`[UPSTREAM-CODE]` `KINDS` maps nine item families to a vanilla parent class, a PBO `requiredAddons`, whether it is a container, whether it rests on the ground (`ground`), a `cargo` type, a fire RVMAT, a reference mass and volume, an economy category/`usage` and an `invview` vector. The finding quotes these examples:

| Kind | Vanilla parent | `requiredAddons` | `cargo` | Fire RVMAT | Mass / volume | Economy `usage` |
|---|---|---|---|---|---|---|
| `GENERIC` | `Inventory_Base` | `DZ_Data` | — | — | `0.3` / `1.0` | `tools` |
| `FOOD` | `BoxCerealCrunchin` | `DZ_Gear_Food` | — | — | `4.7` (label not quoted) | — |
| `DRINK` | `WaterBottle` | `DZ_Gear_Drinks` | — | — | `1.5` (label not quoted) | — |
| `BANDAGE` | `BandageDressing` | `DZ_Gear_Medical` | — | `cloth` | — | — |
| `PILLS` | `PainkillerTablets` | — | — | — | — | — |
| `CASE` | `SmallProtectorCase` | — | `flat` | — | `10.0` / `6.9` | — |
| `CRATE` | `WoodenCrate` | — | `class` | — | `40.0` / `88.0` | — |
| `CABINET` | `SeaChest` | — | — | — | `25.0` / `191.0` | — |
| `TENT` | `SeaChest` | — | — | `cloth` | — | — |

A dash means the finding does not quote a literal value for that cell; do not fill it from memory. The finding names `container`, `ground` and `invview` as columns of the table but gives no per-family literal values for them.

Citation: `dayz_model_tools/modules/item_fit.py:19-38`.

`[INFERRED]` New for this pack: no existing skill carries this class/value table (a grep for `nominal|lifetime|itemSize|usage name` only finds a generic `types.xml ... lifetime` mention in `dayz-pbo-build.md`). It belongs to an item/container or basebuilding skill, not to the door contract.

### Hand grip registered by script

`[UPSTREAM-CODE]` The generator writes `<mod>_scripts/scripts/4_World/<mod>_grips.c` containing a `modded class ModItemRegisterCallbacks` with an `override void RegisterOneHanded(...)`; per item it calls:

```c
pType.AddItemInHandsProfileIK("<cls>", "<asi>", pBehavior, "<anm>");
```

It also writes a `config.cpp` with `CfgPatches` (`requiredAddons[]={"DZ_Data","DZ_Scripts"}`) and `CfgMods` / `worldScriptModule` (`files[]={"<mod>/<mod>_scripts/scripts/4_World"}`), and keeps a `grips.json` holding `[template, asi, anm]` per class.

Citation: `dayz_model_tools/modules/item_fit.py:152-203` (template at `:167`, override at `:171`, `CfgMods` at `:184-202`).

`[INFERRED]` The concept is already covered elsewhere in the pack: `dayz-basebuilding` explains that the pose comes from the anim-graph registration through `ModItemRegisterCallbacks` + `AddItemInHandsProfileIK`, and `dayz-test-ingame` warns that `binarize` drops `.asi`/`.anm` without `-include`. New here is the concrete `RegisterOneHanded` override and the `CfgMods` layout. The door skill only needs this if a door-like prop is also carriable.

## Templates

`[DESIGN]` Generated `BUILDING_DOORS` block for metal doors. Reconstructed from the literal field names and values in `dayz_model_tools/addon.py:957-962` and `dayz_model_tools/modules/config_generator.py:135-148`; placeholders in angle brackets are the finding's own.

```cpp
class Doors
{
    class <source>
    {
        displayName = "<displayName>";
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
        class <door>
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
                };
                class Melee
                {
                    class Health { damage = 2.5; };
                };
            };
        };
    };
};
```

`[DESIGN]` Building `config.cpp` for wooden doors, reduced to the properties the finding quotes. Source: `dayz_model_tools/modules/building_fit.py:664-728` (sounds at `:675-678`, damage zone at `:681-691`, `requiredAddons` at `:699`, `scope` at `:707`). The `class HouseNoDestruct;` forward declaration is standard DayZ syntax, not a quoted value.

```cpp
class CfgPatches
{
    class <mod>
    {
        requiredAddons[] = {"DZ_Data","DZ_Structures","DZ_Structures_Residential"};
    };
};

class CfgVehicles
{
    class HouseNoDestruct;
    class Land_<name> : HouseNoDestruct
    {
        scope = 2;
        model = "<path>";
        class Doors
        {
            class DoorsN
            {
                displayName = "<displayName>";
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
    class Default {};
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
                angle1 = 1.5707964;
            };
        };
    };
};
```

`[DESIGN]` Generated grip registration script. Reconstructed from `dayz_model_tools/modules/item_fit.py:152-203` (template at `:167`, override at `:171`). The method body is reduced to the one call the finding quotes.

```c
modded class ModItemRegisterCallbacks
{
    override void RegisterOneHanded(...)
    {
        pType.AddItemInHandsProfileIK("<cls>", "<asi>", pBehavior, "<anm>");
    }
}
```

`[DESIGN]` Generated `config.cpp` that mounts the grip script. `CfgPatches` values and the `worldScriptModule` file list are literal from `dayz_model_tools/modules/item_fit.py:184-202`; the surrounding class nesting is reconstructed.

```cpp
class CfgPatches
{
    class <mod>
    {
        requiredAddons[] = {"DZ_Data","DZ_Scripts"};
    };
};

class CfgMods
{
    class <mod>
    {
        class worldScriptModule
        {
            files[] = {"<mod>/<mod>_scripts/scripts/4_World"};
        };
    };
};
```

This harvest carries no literal `.rvmat` file and no command-line invocation; the add-on only names fire materials and a `FIRE` material map (`dayz_model_tools/modules/building_fit.py:531-565`). Do not invent an RVMAT template from that.

## Porting candidates

The add-on is a Blender add-on, so every mesh-touching function is assumed to use `bpy`; that is `[INFERRED]` from the package type, not from the cited lines. The template and data functions need no Blender.

| Candidate | What it solves | Inputs | Outputs | Dependencies |
|---|---|---|---|---|
| Multilingual door-name detector | Finds doors by component name without geometry analysis | Name strings or a list of mesh-part names | Boolean/named door candidates | none |
| Door-shape detector and leaf splitter | Finds doors when names are absent; separates multiple leaves | Mesh component bounds and connected face groups | Door leaves, multi-leaf flag | `bpy` `[INFERRED]` |
| Manual mark plus over-selection check | Lets a human override detection and flags an over-marked building | Face attribute `dmt_door` (`1`/`-1`/`0`), component sizes | Door face set, `doors_marked`, `door_share`, warning | `bpy` `[INFERRED]` |
| Door Memory-point and direction builder | Produces hinge axis, action point, centre and opening sign | Leaf geometry, building centre | `doorsN_axis`, `doorsN_action`, `doorsN`, `angle` `±1.5707964`, width | `bpy`/math `[INFERRED]` |
| Building LOD box builder | Emits `componentNN` and door/glass selections with penetration materials | Box list, material names, `FIRE` map | Geometry/View/Fire LOD selections | `bpy` + KDTree `[INFERRED]` |
| `model.cfg` emitter | Writes a discrete skeleton and one rotation per leaf | Door list, skeleton name, angles | `model.cfg` text | none |
| `config.cpp` emitter | Writes `class Doors`, sounds and `DamageSystem` | Door list, sound prefix, required add-ons | `config.cpp` text | none |
| `KINDS` table | Resolves parent class, add-ons, mass/volume and economy defaults per item family | Item family name | Parent class and default fields | none |
| Grip script emitter | Writes the `ModItemRegisterCallbacks` override and `CfgMods` mount | `grips.json` rows `[template, asi, anm]` | `.c` script and `config.cpp` text | none |

`[INFERRED]` A headless port of the shape detector should replace `bpy` mesh objects with plain bounds/face-group data; the thresholds are the portable part and the Blender API is not.

## Not verified

None of the following was checked against the vanilla game data or in game by this pack:

- **Sound classes.** Confirm `doorMetalTwinBig`, `doorMetalSmall`, `doorWoodFrontOpen`, `doorWoodFrontClose`, `doorWoodFrontRattle` and `doorWoodFrontOpenABit` in `DZ\sounds\hpp\config.cpp`. The existing skill's checklist requires that lookup but ships no names, so a missing name here is a lead, not a fact.
- **`requiredAddons`.** Confirm `DZ_Structures` and `DZ_Structures_Residential` exist and are sufficient for a custom building with doors.
- **Detection thresholds.** The name list, exclusion list, `0.2` / `2.8` / `2.0` / `0.01` / `0.02` / `1.2` / `3.2` / `2.6` / `0.3` thresholds were read from code, not measured on vanilla houses; false positives and false negatives are unknown.
- **Over-selection warning.** `door_share > 0.5` is a heuristic; no test shows that a correct building stays below it.
- **Hinge and action point.** The action point at `lo.y + 1.0` and the `±1.5707964` rad direction were not played in game. The hinge is computed as the lower-coordinate edge, despite the comment about the nearest wall (`dayz_model_tools/modules/building_fit.py:598-600`); check whether that matches the intended wall side in a real building.
- **`scope` choice.** The generated building uses `scope = 2` (`dayz_model_tools/modules/building_fit.py:707`), while this skill's tutorial examples and its note on vanilla buildings use `scope = 1`. Both are valid DayZ scope values, but decide which one the building should ship before copying the template.
- **LOD constants.** `Geometry` resolution `1.0e13`, mass `50000`, `View` `6.0e15`, `Fire` `7.0e15` and the geo props were not compared with a shipped vanilla building model.
- **Damage numbers.** `GlobalHealth/Health hitpoints = 1000`, `transferToGlobalCoef = 0`, `fatalInjuryCoef = -1` and `ArmorType` Health damage `2 / 2.5` were not compared with vanilla `DamageSystem` blocks.
- **`KINDS` accuracy.** The parent classes and economy values are the add-on's defaults, not verified vanilla economy definitions; the missing cells in the table are deliberately not filled.
- **Generated output.** No generated `class Doors`, `model.cfg` or `config.cpp` from this add-on was built and spawned. The templates above are reconstructions from the cited code, not a tested mod.
- **Grip registration.** The `RegisterOneHanded` override and the `CfgMods` layout were not compiled; the pack's existing grip material lives in `dayz-basebuilding` and `dayz-test-ingame`.
