# Config contract — declaring a buildable BaseBuildingBase entity

Authored 2026-07-07 (F4) from vanilla P:\scripts — see citations.

Every field below is read live at runtime by `construction.c` / `basebuildingbase.c` via `g_Game.ConfigGet*`
— nothing is precomputed. Roots: `P:\scripts\` = `<dayz-projects>\scripts\`;
config root `DZ\gear\camping\config.cpp`. Line numbers are for the Fence entity unless noted.
(until 1.29: that live-on-instance read). (since 1.30: `ConstructionPartTypeData.InitPartTypeData` caches
the same `g_Game.ConfigGet*` keys once per `EntityType` (`ConstructionPartTyped.c:47-73`); instances only
hold `m_PartTypeData` + built/sync state. Field names in the `Construction{}` block did not change.)

## 1. The entity class

Base class (`config.cpp:39`):

```cpp
class BaseBuildingBase: Inventory_Base { weight=100000; itemSize[]={50,50}; disallowSwapCollisions="true"; };
```

A concrete entity, e.g. `class Fence: BaseBuildingBase` (`config.cpp:2062-2079`):

- `scope=2; model="\DZ\gear\camping\fence.p3d"; carveNavmesh=1; physLayer="item_large";`
- `createProxyPhysicsOnInit="false";` + `createdProxiesOnInit[]={"Deployed"};` — the `Deployed` proxy is
  the base collision, toggled by animation (see §5 of the SKILL and `entity-lifecycle.md`).

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

### Re-parent onto a vanilla class to inherit its behaviour

**Then replace only the model.** `land_moon_watertank: Land_Misc_Well_Pump_Blue` adds nothing but `scope = 1`,
`displayName` and its own `model`, and gets the well pump's drink action and water state for free (Moon:
core/config.cpp:296-302). The same file re-declares the vanilla `DuctTape` class under the same name to rename it and
swap its texture through `hiddenSelections[]` / `hiddenSelectionsTextures[]` (Moon: core/config.cpp:283-289) — note
the two tricks differ in reach: a new classname is a new type, while re-opening `DuctTape` patches every vanilla spawn
of it. The water tank's behaviour is script, but not selection-free: `Land_Misc_Well_Pump_Blue extends Well`, which
supplies the drink and wash actions and the water type (`4_world/entities/building/well.c:8-31`), and those actions
restrict themselves to the model's `liquid_source` selection whenever the model has one — no such selection means they
accept any component, silently, which is not an error but also not a restriction
(`4_world/classes/useractionscomponent/actions/continuous/actiondrinkwellcontinuous.c:53-57`). Before copying either
trick, check what the inherited class asks of the model by name.

### A `scope = 0` class is the config-level abstract class

**Declare the flags once in the parent and let every child add `scope = 2` plus its `model`.** `plantbed_base` and
`oxygentrigger_base` carry `weight`, `itemSize[]`, `physLayer = "none"`, `carveNavmesh = 0`, `disableInventory = 1`
and `hiddenSelections[] = {}` and are themselves never spawned; `land_plantbed` and the two `land_oxygentrigger*`
children add only `scope = 2`, a display name and a model (Moon: core/config.cpp:383-399; Moon:
core/structures/oxygentriggers/config.cpp:21-31). `carveNavmesh = 0` is the one that earns its keep: no script reads
the key — it is engine-side — and its reading is "do not cut the navmesh around this model", which is what a structure
with holes in it, or one placed where the bake is already done, wants; check the bake in game, because the scripts show
nothing of it.
`weight` and `itemSize[]` are inert on a class that is never instantiated — keep them only if the template you copy
already does.

## 2. Attachment / material slots on the entity class

| Field | Meaning | Reader |
|---|---|---|
| `attachments[]` | every material and attachment slot the entity accepts | `GetAttachmentSlots()` reads `CfgVehicles <type> attachments` — `basebuildingbase.c:850-857`; declared `config.cpp:2683` |
| `hybridAttachments[]` | attachments whose health mirrors a damage zone of the same name | `CheckForHybridAttachments` `basebuildingbase.c:1137-1147`; read in ctor `:53-57`; declared `config.cpp:2077` |
| `mountables[]` | attachments that get proxy physics toggled (barbed wire) | read in ctor `basebuildingbase.c:58-62`; `UpdateAttachmentPhysics` early-returns if a slot is NOT in `mountables` `:788-789`; declared `config.cpp:2078` |

One rendering-only field sits beside those slots: **`InventorySlotsOffsets` places an attached item in model space.**
Inside it, one class per slot name gives `position[]` and `orientation[]` for the attached object — the vanilla
cooking slots are `DirectCookingA/B/C` (`config.cpp:706-723`), and a canteen that hangs off them declares all three,
one per slot its base already names (Moon: core/items/mooncanteen/config.cpp:118-135). No vanilla class in these
scripts uses the field, so where an attachment renders without it is not stated anywhere: the working assumption is
"at the item's pivot", which reads in game as "the attachment is broken" rather than as a misplaced model — measure it
before you promise a pose.

## 3. The `Construction{}` block field-by-field

Two-level nesting: `Construction { class <main_part> { class <part> {...} } }`. Example
`Construction > wall > base` (`config.cpp:2776-2797`) and `wall > wall_base_down` (`:2798-2823`).

| Field | Type / meaning | Reader `path:line` |
|---|---|---|
| `name` | localized display name (`$STR_...`) | `UpdateConstructionParts` 1.29 `construction.c:256-264` |
| `id` | UNIQUE sync/persistence bit index, 1..93 | same reader; used by `RegisterPartForSync` `basebuildingbase.c:136-163` |
| `is_base` | 1 = foundation part; dismantling it destroys the whole entity | 1.29 `construction.c:256-264`; destroy path `basebuildingbase.c:614-618` |
| `is_gate` | 1 = this part is a gate (Fence) | 1.29 `construction.c:256-264` |
| `show_on_init` | read by the reader, but `[UNVERIFIED]` — no runtime effect was observed in the traced show/hide paths (parts show via sync) | 1.29 `construction.c:256-264` |
| `required_parts[]` | parts that must be built first | `HasRequiredPart` 1.29 `construction.c:415-418, 546-553` |
| `conflicted_parts[]` | parts that block this one if already built | `HasConflictPart` 1.29 `construction.c:441-443` |
| `collision_data[]` | two memory-point names `{min, max}` for the build collision box | 1.29 `construction.c:1128-1141` |
| `build_action_type` | bitmask AND-matched against the tool's own `build_action_type` | 1.29 `construction.c:959, 966-1003` |
| `dismantle_action_type` | same, for dismantle | 1.29 `construction.c:989` |
| `material_type` | `ConstructionMaterialType` enum — drives build/dismantle SFX | 1.29 `construction.c:1005-1015`; enum 1.29 `construction.c:1-9` |

### `ConstructionMaterialType` enum (1.29 `construction.c:1-9`)

`NONE=0`, `LOG=1`, `WOOD=2`, `STAIRS=3`, `METAL=4`, `WIRE=5`. Selects the build/dismantle sound set.
(until 1.29: enum on `construction.c:1-9` with those five values). (since 1.30: enum moved to
`ConstructionBase.c:2-12` as `MATERIAL_NONE`..`MATERIAL_WIRE` plus `MATERIAL_BRICK = 6` and
`MATERIAL_RUBBLE = 7`. SFX switch on `BaseBuildingBase` still only handles log/wood/stairs/metal/wire
(`basebuildingbase.c:1105-1117`).)

### `Materials` sub-block

Each `Material1..N` child under a part (1.29 `construction.c:632-693, 758-766`):

| Field | Meaning |
|---|---|
| `type` | item classname — used when refunding piles on dismantle |
| `slot_name` | attachment slot the material sits in; `HasMaterials` requires the attachment here with `GetQuantity() >= quantity` (1.29 `construction.c:617-655`) |
| `quantity` | amount consumed; `-1` = delete the whole object; `0` = ignore quantity |
| `lockable` | `1` = lock the material in its slot (stays attached, visually part of the wall) instead of consuming it (`TakeMaterialsServer` 1.29 `construction.c:671-723`) |

If the `Materials` block is absent, `HasMaterials` returns true (no material required).

## 4. `GUIInventoryAttachmentsProps` (`config.cpp:2684-2710`)

Groups attachment slots into inventory categories (Base / Attachments / Material). Each child has
`attachmentSlots[]`, `selection` (the model selection the category maps to), `icon`, `name`. Read by
`GetAttachmentSlotFromSelection` / `GetAttachmentsFromSelection` (1.29 `constructionactiondata.c:250-336`) to
resolve which slot an attach action targets, and by `DropNonUsableMaterialsServer` via `platform_support`
(1.29 `construction.c:788-908`).

### Emptying an inherited tab instead of deleting it

**To strip a tab you inherited, re-declare it empty: `name = ""`, `attachmentSlots[] = {}`, `icon = ""`.**
`FireplaceIndoor: FireplaceBase` keeps the vanilla model and re-declares `Smoking` and `CookingEquipment` that way,
while renaming `Fuel` to "Chamber" and `Kindling` to "Cradle Frame" so the two surviving tabs describe an electrolyzer
instead of a cooking fire (Moon: core/structures/test_fireplace/config.cpp:40-70). The slots those tabs point at are
re-declared in `CfgSlots` next to the class: `Slot_Bark` gets `stackMax = 1` and both get
`ghostIcon = "set:dayz_inventory image:missing"`, which is what a slot with no artwork should carry
(Moon: core/structures/test_fireplace/config.cpp:74-86). One more literal from that class: `overrideDrawArea = "8.0"`
is a quoted string there, not a float (Moon: core/structures/test_fireplace/config.cpp:33). That emptying the tab is
what hides it is inferred from the shipped class and the absence of a cooking UI — it was not measured in game.

## 5. Tool contract

A tool participates by declaring `build_action_type` / `dismantle_action_type` in its own CfgVehicles
entry (1.29 `construction.c:966, 989`). Build is allowed when `(part_type & tool_type) > 0`. Shovel / Pickaxe /
Pliers / SledgeHammer also switch the player animation command (1.29 `actionbuildpart.c:161-181`).
(since 1.30: part masks are `EConstructionTools` including `TOOL_BRICKLAYING = 256`
(`ConstructionConstants.c:14-27`). `BrickTrowel` uses `CMD_ACTIONFB_BRICKTROWEL` (`actionbuildpart.c:260-262`).
Readers: `ConstructionPartTypeData.InitActionMasks` (`ConstructionPartTyped.c:129-141`) and
`ConstructionBase` tool cfg path `cfgVehicles <type> build_action_type` (`ConstructionBase.c:1587-1592`).)

## 6. DamageZones ↔ part mapping

The entity's `class DamageSystem { class GlobalHealth ...; class DamageZones {...} }` (`config.cpp:2080+`).
**Damage-zone names MUST match part names lowercased** — `EEHealthLevelChanged` lowercases the zone name and
looks up the part by it (`ConstructionBase.c:419-435`; 1.29 `basebuildingbase.c:507-517`). A zone whose name does not match a part will not
trigger that part's destruction on ruin.

## 7. What the readers verify (cross-check before shipping)

- Base uses the `"Deployed"` proxy; every other part uses a per-part proxy via `AddProxyPhysics(part_name)`
  (1.29 `construction.c:591-599`). Missing memory point / selection → no collision on that part.
- `show/hide` a part = `SetAnimationPhase(part_name, 0/1)` (`constructionpart.c:584-593`, phase 0 = visible).
  Every `part_name` must be an AnimationSource in config AND a selection in the `.p3d`.

## 8. DayZ 1.30 — type cache, `IsCollidingEx`, obsolete trigger API

Digest J §3 told this file to "purge" `CreateCollisionTrigger` / `DestroyCollisionTrigger` / `IsTriggerColliding`.
Those names were **not** in this 1.29 reference. In 1.30 they still exist on `ConstructionBase`, tagged
`[Obsolete("no replacement")]` (`ConstructionBase.c:2481-2526`). Do not call them from new code.

Collision for a build now goes through `IsCollidingEx(CollisionCheckData)` (`ConstructionBase.c:1657`).
Fill `m_PartName` and optional `m_AdditionalExcludes` (vanilla inserts the player — `actionbuildpart.c:157-160`).

Config field readers moved:

| Field | 1.29 reader (kept as map) | 1.30 reader (verified) |
|---|---|---|
| `name` / `id` / `is_base` / `is_gate` | `UpdateConstructionParts` `construction.c:256-264` | `ConstructionPartTypeData.InitBasicStrings` `ConstructionPartTyped.c:109-120` |
| `required_parts[]` | `HasRequiredPart` `construction.c:415-418` | still `HasRequiredPart` but on `ConstructionBase.c:805`; data from `InitRequiredParts` `ConstructionPartTyped.c:122-127` |
| `conflicted_parts[]` | `HasConflictPart` `construction.c:441-443` | `ConstructionBase.c:827`; data from `InitConflictedParts` |
| `build_action_type` | `construction.c:959, 966-1003` | `InitActionMasks` `ConstructionPartTyped.c:129-141` |
| `Materials` | `construction.c:632-693` | `InitPartMaterials` `ConstructionPartTyped.c:143+` |

`UpdateConstructionParts` on `ConstructionBase.c:584-616` no longer walks config children; it iterates
`ConstructionDataTypeHolder.GetConstructionPartTypeDataArray()` (`ConstructionPartTypedHolder.c:115`, filled by `InitPartsTypeDataHolder` at `:10-63`).

New optional config keys consumed by type data (rebuild-oriented, unused by vanilla Fence), each with its reader:
`custom_part_type` on the part (`InitPartsTypeDataHolder`, `ConstructionPartTypedHolder.c:35-36`),
`StaticsSupportData` on the part (`ConstructionStatics.c:13`, from `InitStaticsSupportPartData`
`ConstructionPartTyped.c:362-366`), `can_part_decay` on the part (`InitPartDecayData`
`ConstructionPartTyped.c:253-255`; the field comment at `:21` calls it `can_decay`, but the code reads
`can_part_decay`) and `can_decay_general` on the `Construction` class, read after each part's own data so it
wins when present (`ConstructionPartTypedHolder.c:51-55`). [DESIGN] A player
`BaseBuildingBase` can ignore those unless you are authoring a rebuildable `BuildingBase`.
