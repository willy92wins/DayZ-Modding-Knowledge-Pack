# Config.cpp & Addon Structure

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## Addon Folder Structure

```
@MyMod/
└── addons/
    └── my_addon.pbo          ← Packed from:

my_addon/                      ← Source folder
├── $PBOPREFIX$                ← Contains: my_addon (path prefix for the PBO)
├── config.cpp                 ← Game configuration
├── model.cfg                  ← Skeleton & animation definitions
├── data/
│   ├── my_object.p3d          ← The model
│   ├── textures/
│   │   ├── my_texture_co.paa  ← Diffuse/color texture
│   │   ├── my_texture_nohq.paa ← Normal map
│   │   └── my_texture_smdi.paa ← Specular map
│   └── materials/
│       └── my_material.rvmat  ← Material definition
```

## $PBOPREFIX$

A text file (no extension) containing a single line with the PBO prefix path:
```
my_addon
```
This determines how paths resolve inside the PBO. If prefix is `my_addon`, then
`my_addon\data\my_object.p3d` is the in-game path to the model.

## config.cpp — Basic Structure

```cpp
class CfgPatches
{
    class my_addon
    {
        units[] = {"MyObject"};           // Classes defined in this addon
        weapons[] = {};
        requiredVersion = 0.1;
        requiredAddons[] = {"DZ_Data"};   // Dependencies
    };
};

class CfgVehicles
{
    // Parent class — almost all DayZ placeable objects inherit from one of these:
    // - HouseNoDestruct — buildings, static structures
    // - Inventory_Base — items, placeable objects
    // - ItemBase — smaller items
    
    class HouseNoDestruct;  // External class declaration
    
    class MyObject: HouseNoDestruct
    {
        scope = 2;                                    // 2 = public, visible in-game
        displayName = "My Electrical Panel";
        descriptionShort = "An electrical panel for LF_PowerGrid";
        model = "my_addon\data\my_object.p3d";       // Path to model
        
        // Animation sources for script-controlled animations
        class AnimationSources
        {
            class switch_source
            {
                source = "user";
                initPhase = 0;
                animPeriod = 0.5;
            };
            class indicator_source
            {
                source = "user";
                initPhase = 0;
                animPeriod = 0.3;
            };
        };
        
        // For buildings with doors
        class Doors
        {
            class Door1
            {
                displayName = "Panel Door";
                component = "door1";                  // Fire Geometry component name
                soundPos = "door1_soundPos";          // Memory LOD point
                initPhase = 0;
                initOpened = 0.3;
                soundOpen = "DoorWoodThinOpen_SoundSet";
                soundClose = "DoorWoodThinClose_SoundSet";
            };
        };
        
        // Damage system (if destructible)
        class DamageSystem
        {
            class DamageZones
            {
                class Zone_Door1
                {
                    class Health
                    {
                        hitpoints = 200;
                        healthLevels[] =
                        {
                            {1.0, {}},    // Pristine
                            {0.7, {}},    // Worn
                            {0.5, {}},    // Damaged
                            {0.3, {}},    // Badly damaged
                            {0.0, {}}     // Ruined
                        };
                    };
                    componentNames[] = {"door1"};     // Fire Geometry component
                    fatalInjuryCoef = -1;
                };
            };
        };
        
        // Bounding override (if animated parts extend beyond default sphere)
        bounding = "bounding_box";   // Named selection in Memory LOD
    };
};
```

(since 1.30 [CHANGELOG]) House-based classes may set `disableSimulation = 1;` so the building does not tick. Engine API: `Entity.DisableSimulation` / `GetIsSimulationDisabled` in `exp\scripts\scripts\1_Core\proto\EnEntity.c:3-6`. The config key itself was not found in extracted 1.30 configs (`[UNVERIFIED]`). See `dayz-1-30-model-pipeline.md`.

## config.cpp for DayZ Buildings

All buildings inherit from `HouseNoDestruct`. The class name MUST follow the pattern
`land_modelname` for the engine to automatically link config to model:

```cpp
class land_my_building: HouseNoDestruct
{
    scope = 2;
    model = "my_addon\data\my_building.p3d";
    // ... rest of config
};
```

The `land_` prefix + model name (without .p3d) creates the automatic link.

### Renaming a published class without orphaning anyone: an empty alias subclass

`class Land_Moon_Terminal: Land_land_moon_terminal { scope = 2; };` gives the same object a second
classname — sold, saved and placed under either — and both names are listed in `units[]` beside
`Land_Moon_Cable` (Moon: moonprops/config.cpp:14-34). The `Land_land_` prefix in the parent is the scar of
a generator that prefixed `Land_` to a model already named `land_*`; the pack's building generator checks
for that first (`dayz-doors` `references/dayz-model-tools-harvest.md:74`), and four classes in that one PBO
carry the doubled prefix. Grep your config for `Land_land_` before release: it works, because
`land_` + `land_moon_terminal.p3d` is exactly the pair the naming rule above expects, but every later rename
has to preserve the doubling.

## config.cpp for Inventory Items / Placeable Objects

```cpp
class CfgVehicles
{
    class Inventory_Base;
    
    class LFPG_SolarPanel: Inventory_Base
    {
        scope = 2;
        displayName = "Solar Panel";
        descriptionShort = "A solar panel for electrical generation";
        model = "my_addon\data\solar_panel.p3d";
        weight = 5000;                    // Weight in grams
        itemSize[] = {5, 5};             // Inventory slot size
        rotationFlags = 16;               // Placement rotation options
        
        class AnimationSources
        {
            // ...
        };
    };
};
```

## CfgNonAIVehicles — Proxy Attachments and World Statics

Required for items to render visually when attached to another object.
Without this, the attachment is logically present but invisible on the 3D model.

The container is not only for attachments: it is also where a PBO declares decorative world statics that are
not inventory items. The @Moon core PBO puts 14 `Static_*: StaticObject` classes there — `scope = 2`, a
`model` and nothing else — for rocks, catwalks, a fueltank, the crane and the pipe pieces
(Moon: core/config.cpp:49-122); its crash-site PBO does the same with the 12 lifepod panels
(Moon: mooncrash/config.cpp:20-82). The `scope = 1` pieces are not in this container: the same PBO's
`CfgVehicles` is where `scope = 1` sits beside `scope = 2` — terrain masks, the water tank and the airlock
stay loadable but out of the editor — and its `units[]` is empty, so nothing in that PBO is listed for
spawning (Moon: core/config.cpp:14, core/config.cpp:296-330, core/config.cpp:597-604). The damaged lifepod
shapes are separate classes (`_bent`, `_warped`), not damage states of one class; picking one is up to
whoever places the object (Moon: mooncrash/config.cpp:43-82).

This works together with the proxy system:
1. Parent p3d has proxy face + selection in visual LODs (see `memory-and-selections.md`)
2. A proxy .p3d exists at the referenced path (see `py3d-direct-generation.md`)
3. **This config entry** maps inventory slots to the proxy model

```cpp
class CfgNonAIVehicles
{
    class ProxyAttachment;    // External class — MUST be declared or causes
                              // "Undefined base class" build error

    class ProxyMySlot : ProxyAttachment
    {
        scope = 2;
        inventorySlot[] = {"CarBattery", "TruckBattery"};   // Vanilla slot names
        model = "\MyAddon\data\MySlot.p3d";                  // Proxy p3d: "Proxy" + this basename = the class name
    };
};
```

**Key rules:**
- `class ProxyAttachment;` forward declaration is MANDATORY — without it AddonBuilder fails
- `inventorySlot[]` must match the slot names used in `attachments[]` of the parent CfgVehicles class
- `model` path must point to the proxy .p3d file that exists in the addon
- Class name must be `Proxy` followed by the basename of `model`, compared case-insensitively
  (`MySlot.p3d` -> `ProxyMySlot`). A class named otherwise draws nothing and logs nothing, also
  for an inventory slot: `dayz-rip-vehicle-import` `cookbooks/family-b/attach-invisible.md`, rule (d),
  measured in game on LFQuad3, whose three inventory slots drew nothing until its proxy classes
  were renamed. Check it in `config.cpp` before measuring any proxy frame
- Class name (`ProxyMySlot`) must be unique across all loaded addons, so the proxy basename must be too
- Multiple slots can point to the same proxy .p3d
- For vanilla slots (CarBattery, TruckBattery, SparkPlug, etc.), no CfgSlots entry needed

**Common pattern for LFPowerGrid Battery Adapter:**
```cpp
class CfgNonAIVehicles
{
    class ProxyAttachment;
    class ProxyLFPG_BatterySlot : ProxyAttachment
    {
        scope = 2;
        inventorySlot[] = {"CarBattery", "TruckBattery"};
        model = "\LFPowerGrid\data\battery_adapter\LFPG_BatterySlot.p3d";
    };
};
```

**On an item, a slot added to the vanilla `ProxyBattery_Car` drew nothing** (measured in game
2026-10-04 on one item, slot and battery, pipeline inbox fb-20261004-211658-ce25). On an
`ItemBase`-derived flag whose slot `LFPG_FlagBattery` held a `CarBattery`, the slot was added with
`inventorySlot[] +=` to `ProxyBattery_Car`, the class of the vanilla proxy
`\dz\vehicles\parts\battery_car.001`. That class derives from `ProxyPart`, a vehicle-part class
(`DZ\vehicles\parts\config.cpp:1114`; `ProxyPart`, with `simulation = "ProxyInventory"` and
`reversed = 1`, at `:1094-1104`), and it never drew the battery,
in three layouts, each adding to the one before: the proxy in LOD 0; the proxy inside a named
selection called like the slot, which the slot's `CfgSlots` `selection` names, as `civiliansedan`
holds `battery_car.001` inside its `battery` selection; and copies of the proxy in the Geometry,
View and Fire LODs, the only LODs where `battery_charger.p3d` carries it. A class of the item's own
drew it: `class ProxyLFPG_FlagBattery : ProxyAttachment` with `inventorySlot[] = {"LFPG_FlagBattery"}`,
its own minimal proxy p3d `LFPG_FlagBattery.p3d` at `model`, and the proxy face in LOD 0, the
mechanism of the vanilla flag's `ProxyDZ_Flag : ProxyAttachment` on that item. In one build with
both proxies 0.35 m apart, the battery appeared at the item's own. For an item, write a
`ProxyAttachment` class of your own, as above, rather than adding the slot to a vanilla vehicle
part's. Not measured: whether a `ProxyAttachment` proxy orients the item as a vehicle part's
`reversed = 1` does (claim: CLAIM-ITEM-PROXY-OWN-ATTACHMENT-CLASS).

## Texture & Material Configuration

### .rvmat (Material) File Format
```cpp
ambient[] = {1.0, 1.0, 1.0, 1.0};
diffuse[] = {1.0, 1.0, 1.0, 1.0};
forcedDiffuse[] = {0.0, 0.0, 0.0, 0.0};
emmisive[] = {0.0, 0.0, 0.0, 1.0};    // For glowing parts (LEDs etc)
specular[] = {0.3, 0.3, 0.3, 1.0};
specularPower = 80;
PixelShaderID = "Super";
VertexShaderID = "Super";

class Stage1
{
    texture = "my_addon\data\textures\my_texture_nohq.paa";   // Normal map
    uvSource = "tex";
    class uvTransform
    {
        aside[] = {1.0, 0.0, 0.0};
        up[] = {0.0, 1.0, 0.0};
        dir[] = {0.0, 0.0, 0.0};
        pos[] = {0.0, 0.0, 0.0};
    };
};

class Stage2
{
    texture = "#(argb,8,8,3)color(0.5,0.5,0.5,1.0,dt)";      // Detail texture
    uvSource = "tex";
    class uvTransform
    {
        aside[] = {10.0, 0.0, 0.0};
        up[] = {0.0, 10.0, 0.0};
        dir[] = {0.0, 0.0, 0.0};
        pos[] = {0.0, 0.0, 0.0};
    };
};

class Stage3
{
    texture = "my_addon\data\textures\my_texture_smdi.paa";   // Specular/gloss map
    uvSource = "tex";
    class uvTransform
    {
        aside[] = {1.0, 0.0, 0.0};
        up[] = {0.0, 1.0, 0.0};
        dir[] = {0.0, 0.0, 0.0};
        pos[] = {0.0, 0.0, 0.0};
    };
};
```

### Texture Naming Convention
| Suffix | Purpose |
|--------|---------|
| `_co.paa` | Color / diffuse texture |
| `_nohq.paa` | Normal map |
| `_smdi.paa` | Specular / metallic / gloss |
| `_as.paa` | Ambient shadow |
| `_mc.paa` | Macro color (overall tint overlay) |

### Emissive Materials (for LEDs, indicators)
Set `emmisive[]` to non-zero values for parts that should glow.
Can be controlled per-selection using hiddenSelections and hiddenSelectionsMaterials
in config.cpp to swap materials at runtime (e.g., LED on vs LED off).

## Packing into PBO

### What ends up in the PBO: `model.cfg` does not

`model.cfg` is a build-time file. In the @Moon extract not one of the 33 PBOs holds a single `.cfg`; a PBO
carries `$PBOPREFIX$.txt`, `config.bin` (or the `config.cpp` DeRap writes back), the `.p3d` files, `.paa`,
`.rvmat` and `texHeaders.bin` — and the mod still ships swinging doors and working ladders, which fits
binarize compiling `CfgSkeletons`/`CfgModels` into the ODOL. That last step is inference from the missing
files, not from a build log; what the extract does show is the doors declared config-side
(Moon: moonrooms/config.cpp:27-41). Consequence when debugging a binarized model: a door's swing direction,
its `angle1` or a selection's name are no longer reachable from config — disassemble the `.p3d`, edit the
model config and recompile. Dropping a `model.cfg` beside the packed model changes nothing, for the same
reason.

### Before binarizing: measure each collision LOD (SP-458, added 2026-10-03)

A collision LOD with many pieces can make `binarize` write no ODOL and print no capacity line, so
a three-state bench reads `OTHER_FAIL` (`dayz-vehicles` `references/binarize-vertex-budget.md`,
item 3). Before AddonBuilder or `binarize`, read the points, faces, named selections and
selection bytes of each Geometry, View and Fire LOD with a header reader, and check that every
LOD walks to its `#EndOfFile#` tagg: a truncated MLOD gives the same `OTHER_FAIL`. The values
known to pass, the boundary and the fix (pieces moved to a second model, none merged or
decimated): `lods-and-geometry.md`, "Collision of a large building with an interior".

### Using Addon Builder (Official)
1. Open Addon Builder (from DayZ Tools / Arma 3 Tools on Steam)
2. Set source directory to your addon folder
3. Set destination to `@MyMod\addons\`
4. Check "Binarize" to binarize .p3d and .wrp files
5. Build

### Using Mikero's Tools (Community)
```bash
# pboProject binarizes and packs in one step
pboProject -P my_addon
```

### Using BinPBO
```bash
BinPBO.exe -SIGN my_addon @MyMod\addons\my_addon.pbo
```

## Testing

1. Place the `@MyMod` folder in your DayZ game directory
2. Add `-mod=@MyMod` to launch parameters
3. Use the in-game admin tools or script to spawn the object
4. Verify: visual appearance, collision, bullet interaction, animations, sounds

(since 1.30 [CHANGELOG]) `-mod` also accepts an unpacked source folder (not only a packed `@Mod` with PBOs). Pair with `-cacheP3D=0` / `-cacheP3D=1` and `-resolveFilePatchingUsingEnfusion=0` / `-resolveFilePatchingUsingEnfusion=1`. See `dayz-1-30-pbo-build.md` and `dayz-1-30-test-ingame.md`.
