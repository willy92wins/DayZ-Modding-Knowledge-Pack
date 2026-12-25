# config.cpp Patterns for DayZ Mods

## Structure Overview

Every DayZ mod needs a `config.cpp` defining its classes and dependencies.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. What is taken from it
here is `source_verified` (config read offline); nothing of it is `runtime_verified`.

```
class CfgPatches
{
    class LFPowerGrid
    {
        units[] = { "LF_MyDevice", "LF_MyDevice_Kit" };
        weapons[] = {};
        requiredVersion = 0.1;
        requiredAddons[] = { "DZ_Data", "DZ_Scripts" };
    };
};

class CfgMods
{
    class LFPowerGrid
    {
        type = "mod";
        dependencies[] = { "World", "Mission" };

        class defs
        {
            class worldScriptModule
            {
                value = "";
                files[] = { "LFPowerGrid/scripts/4_World" };
            };
            class missionScriptModule
            {
                value = "";
                files[] = { "LFPowerGrid/scripts/5_Mission" };
            };
            class gameScriptModule
            {
                value = "";
                files[] = { "LFPowerGrid/scripts/3_Game" };
            };
        };
    };
};
```

## CfgVehicles — Entity Definitions

### Basic Item (Inventory_Base)

```
class CfgVehicles
{
    class Inventory_Base;

    class LF_MyDevice: Inventory_Base
    {
        scope = 2;                    // 2 = visible in-game, 0 = hidden
        displayName = "$STR_LF_MYDEVICE";
        descriptionShort = "$STR_LF_MYDEVICE_DESC";
        model = "\LFPowerGrid\data\mydevice\lf_mydevice.p3d";
        weight = 500;                 // grams
        itemSize[] = { 3, 3 };        // inventory slots (width, height)
        rotationFlags = 17;           // rotation in inventory
        storageCategory = 1;          // enables persistence
        hiddenSelections[] = { "camo", "light_led" };
        hiddenSelectionsTextures[] = { "\LFPowerGrid\data\mydevice\texture.paa" };
        hiddenSelectionsMaterials[] = { "\LFPowerGrid\data\mydevice\material.rvmat" };

        class AnimationSources
        {
            class led_state
            {
                source = "user";
                animPeriod = 0.01;
                initPhase = 0;
            };
        };
    };
};
```

### Kit Item (Deployable)

```
class CfgVehicles
{
    class Inventory_Base;

    // CRITICAL: Kits MUST inherit from Inventory_Base in config.
    // Using DeployableContainer_Base breaks kits (item doesn't appear).
    // Tested twice — both times the item was invisible in-game.
    // Use DeployableContainer_Base ONLY in script class inheritance.
    class LF_MyDevice_Kit: Inventory_Base
    {
        scope = 2;
        displayName = "$STR_LF_MYDEVICE_KIT";
        descriptionShort = "$STR_LF_MYDEVICE_KIT_DESC";
        model = "\LFPowerGrid\data\kits\lf_kit_box.p3d";
        weight = 800;
        itemSize[] = { 2, 2 };
        rotationFlags = 17;

        // Kit placement configuration
        class Placement
        {
            // If kit and deployed model are different:
            deployableModel = "\LFPowerGrid\data\mydevice\lf_mydevice.p3d";
            // If same model (camera/door controller pattern): omit deployableModel
        };

        // hiddenSelections for kit appearance
        hiddenSelections[] = { "camo" };
        hiddenSelectionsTextures[] = { "\LFPowerGrid\data\kits\kitboxtexture.paa" };
        hiddenSelectionsMaterials[] = { "\LFPowerGrid\data\kits\lf_kit_box.rvmat" };
    };
};
```

### Important config.cpp Rules

1. **`scope`** — Creation by script works with `scope = 1`: [EXACT][CLAIM-SCOPE1-SCRIPT-CREATE] vanilla gives `LargeTentClutterCutter` `scope = 1` (`data/gear_camping/DZ/gear/camping/config.cpp:914-916`) and creates it from script with `CreateObjectEx` (`4_world/entities/itembase/tentbase/largetent.c:140`). Exposure in public lists/tools that filter by scope 2 needs `scope = 2`. `scope = 0` hides them.
2. **`units[]`** — The addon's own vehicles/objects, listed for tooling and public class lists. It is **not** the load gate: classes defined under `CfgVehicles` / `CfgNonAIVehicles` load whether or not they are named here. Evidence: the published Moon mod declares 41 classes in `moonrooms` (43 class lines, two of them forward declarations) with `units[] = {}` (Moon: moonrooms/config.cpp:10-19). Whether a listed name that matches nothing is harmless is a separate, open question: `moonprops` lists `Land_Moon_Cable`, which no config in the mod defines, while the real object is `Static_mooncable` under `CfgNonAIVehicles` (Moon: moonprops/config.cpp:14, :294) — the objects still load, but the mod says nothing about what the engine or a binarizer reports for the orphan entry, so do not read it as proof that a dead name costs nothing. Keep the list tidy, but do not treat it as required for loading and do not trust it as an inventory of what the addon defines.
3. **`requiredAddons[]`** — Must include addons your classes inherit from.
4. **Forward declare parent classes** — `class Inventory_Base;` before using as parent.
4a. **Repeat the base when you change an existing class** — The last definition decides the base class, also when it names
   none. A mod that writes `class Hatchback_02 { ... };` without `: CarScript` cuts the car off from everything it
   inherited; the game only logs `Updating base class`.

   ```cpp
   class CfgVehicles
   {
       class CarScript;                    // forward declaration: creates and changes nothing
       class Hatchback_02: CarScript       // the SAME base as before
       {
           fuelCapacity = 60;
       };
   };
   ```

   Find the right base and the culprit with dayzmake (>= 3.1.0): `api_config` with `CfgVehicles/Hatchback_02` and the
   mods selected prints the chain, `Base changed: CarScript -> (none) by [<mod>] <pbo>` and the warning
   `api-config-base-changed`. The warning `api-config-order` means that `requiredAddons` of some addons form a cycle, so
   no load order satisfies them. (Source: dayzmake v3.3.1, `reference/api.md`, "Load order and merging".)
5. **Semicolons after closing braces** — Every `};` needs the semicolon.
6. **No trailing comma in arrays** — Last element must NOT have comma.
7. **Case sensitivity** — Class names are case-sensitive in config lookups, and match vanilla's casing in new code either way: that is what the tools compare. One piece of counter-evidence to test before relying on the rule — a shipped sound mod defines `Moon_bodyfall_asphalt_ext_Zmb_SoundShader` (Moon: core2/audio/overrides/infected_movement/config.cpp:959) and 75 of its sound sets reference their bodyfall shader as `Moon_Bodyfall_...`, the same string one capital letter apart (first at Moon: core2/audio/overrides/infected_movement/config.cpp:4714-4716). Either the sound-config lookup ignores case, or those 75 sets are silently shader-less; the mod does not prove which. Test it with one set whose case is deliberately wrong (log plus ears) before trusting either outcome, and keep the rule for class paths until then.

8. **`ItemBaseType` keys (1.30)** — script reads these from the item's `CfgVehicles` class at type construction (`ItemBaseType.c:55-138`): `headSelectionsToHide`, `hideSelectionsByinventorySlot`, `varWetMax` / `varWetInit` / `varWetMin`, `quickBarBonus`, `itemModelLength`, `itemAttachOffset`, `temperaturePerQuantityWeight`, `EnvironmentWetnessIncrements` (Soaking `parentWithLiquid`/`wetParent`, Drying `player`/`ground`/`playerHeatSource`/`groundHeatSource`), `compatibleLocks`, `lockType`. Instance fields that 1.29 mods stored on the item may now be type-cached — put the values in config, not only on the script instance.
8a. **More item flags read by script (1.30.164289).** `canBeSplit` (stack can be split and combined;
   `ItemBaseType.c:58-59`, used in `ItemBase.c:183`), `quantityBar` (show a quantity bar instead of a count;
   `ItemBaseType.c:74`), `canBeDigged` (can be buried; `ItemBaseType.c:94`, `ItemBase.CanBeDigged()`
   `ItemBase.c:924-927`) and `heavyItem` (taking it to hands plays the full-body heavy pick-up,
   `CMD_ACTIONFB_PICKUP_HEAVY`; `ActionTakeMaterialToHands.c:114-122`). All paths under `scripts/4_World/`.
   Vanilla gear also sets `absorbency` and `lootTag[]`, which no script reads; their engine meaning is not
   documented here.
9. **`GUIInventoryAttachmentsProps`** — resolved by `TypeAttachmentGroupsDataHolder` (`TypeAttachmentGroupDataHolders.c:39`) under weapons / magazines / vehicles. Vicinity category reach is a 1.5 m dome (`AttachmentCategoriesRow.c:764`); the category's `selection` is optional, and a category without it is reachable from outside and from a seat. One entity has one `class Cargo` grid: a second group with cargo of its own is an item attached in a fixed slot, with its own `class Cargo`. Script lines and the reading behind both: `dayz-1-30-enforce-script.md` §6.
10. **Rebuilding slots `RB_LvL*`** — `CfgSlots` in `exp\scripts\scripts\config.cpp:2915` (`Slot_RB_LvL1_Log`, `name = "RB_LvL1_Log"`, `stackMax = 15`) plus LvL1/2/3 plank/nail/sheet/brick/wire/mortar and LvL1/2 rope/stick. Also new: `Slot_Att_CodeLock*`, `Slot_Att_CombinationLock*_Wood/Metal`, `Slot_NBC*`, motorbike wheel/shield slots. Duplicate members inside one class now fail the binarizer (`[CHANGELOG]` — skill `dayz-pbo-build`).

### hiddenSelections System

hiddenSelections allow runtime texture/material swaps:

```
// In config.cpp — declare selections
hiddenSelections[] = { "camo", "light_led", "screen" };
hiddenSelectionsTextures[] = {
    "\LFPowerGrid\data\mydevice\texture.paa",   // [0] camo
    "",                                           // [1] light_led (set by script)
    "\LFPowerGrid\data\mydevice\screen.paa"      // [2] screen
};
hiddenSelectionsMaterials[] = {
    "\LFPowerGrid\data\mydevice\material.rvmat",
    "\LFPowerGrid\data\mydevice\led_off.rvmat",
    "\LFPowerGrid\data\mydevice\screen.rvmat"
};
```

```
// In script — swap material at runtime
string rvmatOn = "\LFPowerGrid\data\mydevice\led_on.rvmat";
int selIndex = 1;  // light_led
SetObjectMaterial(selIndex, rvmatOn);

// Swap texture at runtime
string texAlt = "\LFPowerGrid\data\mydevice\texture_alt.paa";
int texIndex = 0;  // camo
SetObjectTexture(texIndex, texAlt);
```

**CRITICAL**: The index in `SetObjectMaterial`/`SetObjectTexture` corresponds
to the position in the `hiddenSelections[]` array. The selection name in the
p3d model must match exactly.

### model.cfg for Animations

```
class CfgModels
{
    class LF_MyDevice
    {
        sectionsInherit = "";
        sections[] = { "camo", "light_led", "screen" };

        class Animations
        {
            class led_state
            {
                type = "rotation";
                source = "led_state";
                selection = "light_led";
                axis = "led_axis";
                memory = 1;
                minValue = 0;
                maxValue = 1;
                angle0 = 0;
                angle1 = 0.01;  // minimal rotation for state change
            };
        };
    };
};
```

## $PBOPREFIX$ File

Required at mod root for DayZ to resolve baked p3d paths to correct PBO namespace:

```
// File: $PBOPREFIX$
// Content (single line, no trailing newline):
LFPowerGrid
```

Without this file, all model/texture/material paths that reference
`\LFPowerGrid\...` will fail to resolve at runtime.

## Script Module Organization

```
LFPowerGrid/
├── config.cpp
├── $PBOPREFIX$
├── scripts/
│   ├── 3_Game/       ← Shared utilities, settings, data classes
│   ├── 4_World/      ← Entity scripts, device logic, actions
│   └── 5_Mission/    ← UI code, menus, HUD overlays
├── data/             ← Models, textures, materials
└── gui/
    └── layouts/      ← .layout UI files
```

**Loading order matters**: 3_Game loads first, then 4_World, then 5_Mission.
Classes in 4_World can use 3_Game classes but not vice versa.
