---
name: dayz-basebuilding
description: >
  Author, extend and debug DayZ buildable structures on BaseBuildingBase:
  fences, watchtowers, gates, walls, shelters, tents, flag poles and barbed
  wire. Covers kit recipe/deploy/hologram flow, Construction{} fields,
  BaseBuildingBase/Construction/ConstructionPart/ConstructionActionData,
  required/conflicted parts, build/dismantle/destroy actions, synced-bitmask
  persistence, damage-zone mapping and the Fence gate state machine. Use for
  "base won't save", parts reset/disappear after restart, construction part or
  action missing, CanBuild/CanBuildPart, RegisterPartForSync, blocked
  dismantle, missing collision or hologram placement. Always invoke before
  authoring/debugging a buildable structure or its persistence. Delegate
  geometry to dayz-model-pipeline, script APIs to dayz-enforce-script-reference,
  persistence audit to dayz-rigorous-data-audit and packaging to dayz-pbo-build.
  Also 1.30: ConstructionBase/Rebuilding, BuildPartServerEx, bricks/mortar, fence code lock.
  Not terrain holes: dayz-underground.
---

# DayZ Base Building

Buildable player structures in DayZ — fences, watchtowers, gates, shelters, flag poles — are built by
**extending the vanilla `BaseBuildingBase` chain**, not from `EntityAI`. Inheriting `BaseBuildingBase`
gives you the whole system for free: the per-part build/dismantle/destroy action set, the synced-bitmask
persistence, the hologram deploy flow, and the damage-driven part destruction. The only things you author
are a `.p3d` with the right selections + memory points and a config `Construction{}` block that declares
each buildable part.

This skill owns the base-building-specific layer. Generic geometry, config-script mechanics, packaging and
data-critical audit are delegated to the skills in the table below.

The whole system is ~6 script files + 1 config block. All `path:line` citations here point at real vanilla
source under `P:\scripts\` (= `<dayz-projects>\scripts\`) and
`DZ\gear\camping\config.cpp`. Verify against those before writing any class name or field.
(until 1.29: that ~6-file count). (since 1.30: `ConstructionBasic` in `3_Game`, `ConstructionBase` /
`Construction` / `Rebuilding` in `4_World`, plus `ConstructionPartTypeData` on `EntityType`. Full map in
`references/dayz-1-30-construction-rebuilding.md`.)

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## THE MODEL — kit → deploy → build → upgrade → dismantle

The four-class quartet and who owns what:

| Class | Role | Where |
|---|---|---|
| `BaseBuildingBase: ItemBase` | the persisted world entity; owns one `ref Construction`, the sync ints, events, physics, area damage | `basebuildingbase.c:2` |
| `Construction` | (until 1.29:) per-instance controller; holds `map<string, ref ConstructionPart>` keyed by part config-class name; does ALL config lookups live | 1.29 `construction.c:11` |
| `ConstructionPart` | runtime record of one part (name, `m_Id` bit index, built/base/gate flags, required parts) | `constructionpart.c:3` |
| `ConstructionActionData` | per-player scratch state on `PlayerBase`; caches which parts are buildable under the cursor, drives radial action variants | `constructionactiondata.c:1` |
| `ConstructionBasic` | (since 1.30:) 3_Game stub + `EntityAI` hooks `CreateConstructionComponent()` / `GetConstructionBasic()` | `Construction_Basic.c:2`; `EntityAI.c:3464-3502` |
| `ConstructionBase : ConstructionBasic` | (since 1.30:) shared 4_World controller; `BuildPartServerEx` / `DismantlePartServerEx` / `IsCollidingEx` | `ConstructionBase.c:30,223,234,1657` |
| `Rebuilding : ConstructionBase` | (since 1.30:) map-building restoration on `BuildingBase`; ten `m_SyncParts*` ints | `Rebuilding.c:1`; `Building.c:47-50` |
| `ConstructionPartTypeData` | (since 1.30:) type-level cached `Construction{}` fields; instance `ConstructionPart` holds mutable state | `ConstructionPartTyped.c:2` |

`Construction` is NOT itself persisted — it is rebuilt from config on every load and its part states are
restored from the sync bitmask (see PERSISTENCE). End-to-end flow:
(until 1.29: `BaseBuildingBase` owned `ref Construction m_Construction` and `ConstructionPart` stored config
fields per instance). (since 1.30: the field is `protected ref ConstructionBasic m_Construction`
(`basebuildingbase.c:15`); `CreateConstructionComponent()` does `new Construction(this)` (`:874-878`);
`GetConstruction()` is `Construction.Cast(m_Construction)` (`:886-889`). Config is cached once per
`EntityType` in `ConstructionPartTypeData` and attached via `SetPartTypeData` (`ConstructionPart.c:450-456`;
`ConstructionBase.UpdateConstructionParts` `ConstructionBase.c:584-616`).)

1. **Craft the kit.** A `RecipeBase` (`craftfencekit.c:1`) consumes materials → a `KitBase: ItemBase`
   (`kitbase.c:1`, `IsBasebuildingKit()→true` `:5`).
2. **Deploy (hologram).** Kit `SetActions()` adds `ActionTogglePlaceObject` + `ActionDeployObject`
   (`kitbase.c:146-152`); `ActionDeployObject.ActionUsesHologram()→true` (`actiondeployobject.c:15`). On
   finish the SERVER spawns the real entity — `FenceKit.OnPlacementComplete` (`fencekit.c:19-34`)
   `CreateObjectEx("Fence", …)` + `HideAllSelections()` — and the kit self-deletes on `OnEndServer`
   (`actiondeployobject.c:230-234`).
3. **Base part.** The spawned entity has NO parts built. Player attaches the base material then builds the
   `base` part (`is_base=1`). Building it sets `HasBase()=true`, spawns a construction kit back, and toggles
   the `"Deployed"` proxy/animation (`OnPartBuiltServer` `basebuildingbase.c:553-559`; `InitVisuals` `:680-694`).
4. **Build part.** `ActionBuildPart` (`actionbuildpart.c:33`) with a tool in hand → `OnFinishProgressServer`
   (`:150-204`) re-checks collision + `CanBuildPart` → `construction.BuildPartServer(...)` (1.29 `construction.c:75-95`):
   reset damage-zone health, `TakeMaterialsServer`, register the part in the sync bitmask, show physics+visual,
   regen navmesh.
   (until 1.29: `BuildPartServer(player, part_name, action_id)`). (since 1.30: `ActionBuildPart` calls
   `BuildPartServerEx` (`actionbuildpart.c:170`); the old method is `[Obsolete("call BuildPartServerEx instead")]`
   and forwards (`ConstructionBase.c:2427-2433`). Override `BuildPartServerEx`, not the obsolete wrapper.)
5. **Upgrade** = building further parts whose `required_parts[]` are satisfied (`HasRequiredPart`
   `ConstructionBase.c:805-818`) and whose `conflicted_parts[]` are not built (`HasConflictPart` `:834-849`).
6. **Dismantle.** `ActionDismantlePart` (`actiondismantlepart.c:23`) → `DismantlePartServer` (1.29 `construction.c:98-118`)
   refunds materials. Blocked if the part `HasDependentPart` (`ConstructionBase.c:895-906`). Dismantling the
   **base** part destroys the whole construction (`basebuildingbase.c:614-618`).
   (until 1.29: `DismantlePartServer`). (since 1.30: `DismantlePartServerEx` (`ConstructionBase.c:234`);
   obsolete wrapper `:2435-2441`. `HasDependentPart` now lives on `ConstructionBase` `:895`.)
7. **Fold.** With no base and no attachments (`CanFoldBaseBuildingObject` `basebuildingbase.c:978-986`),
   `ActionFoldBaseBuildingObject` converts back to a kit in hands (`FoldBaseBuildingObject` `:988-994`).

## THE Construction{} CONFIG BLOCK (the single most-reused artifact)

Two-level nesting: `Construction { class <main_part> { class <part> {...} } }`. Annotated from the Fence
block (`config.cpp:4527-4585`). Full field-by-field in `references/config-contract.md`.

```cpp
class Construction {
  class wall {                          // main_part_name (m_MainPartName)
    class base {                        // part_name — config class == m_PartName AND the p3d selection
      name="$STR_..._Part_Base";        // localized display name
      is_base=1;                        // foundation part; dismantling it destroys the whole entity
      id=1;                             // UNIQUE sync/persistence bit index, 1..93 (see PERSISTENCE)
      required_parts[]={};              // parts that must be built first
      conflicted_parts[]={};            // parts that block this one if already built
      collision_data[]={};              // {min_memorypoint, max_memorypoint} for the build collision box
      build_action_type=4;             // bitmask AND-matched against the tool's build_action_type
      dismantle_action_type=4;
      material_type=1;                  // ConstructionMaterialType — drives build/dismantle SFX
      class Materials {
        class Material1 {
          type="WoodenLog";             // item classname (used when refunding piles)
          slot_name="Material_WoodenLogs"; // attachment slot the material sits in
          quantity=2;                   // consumed; -1 = delete whole object; 0 = ignore qty
          lockable=1;                   // 1 = lock material in slot instead of consuming it
        };
      };
    };
  }
}
```

Every field's reader lives in `construction.c` — cited in `references/config-contract.md`. The entity class
itself declares `attachments[]` (material/attachment slots), `hybridAttachments[]` (health mirrors a damage
zone), `mountables[]` (proxy-physics toggled, e.g. barbed wire), and a `DamageSystem { class DamageZones }`.

## PREFLIGHT — the hard invariants

Gate real build work on `/dayz-preflight` (P:\ mounted, AddonBuilder, P:\Mods junction) per
`_shared/dayz-conventions.md`. Authoring config offline does not need it; packing does. Before declaring a
base-building entity done, verify ALL of these — each is a silent-corruption source:

- **`id` MUST be unique and in 1..93** across the whole `Construction{}` block. The id is a bit index into
  three 31-bit sync ints; a duplicate or out-of-range id collides in the bitmask and corrupts part state
  (`RegisterPartForSync` `basebuildingbase.c:136-163`). This caps a single entity at 93 distinct parts.
  (until 1.29: that 93-part cap was the only packing). (since 1.30: it still holds for every
  `BaseBuildingBase` — `RegisterPartForSync` is unchanged (`basebuildingbase.c:136-163`) and `OnStoreSave`
  still writes `m_SyncParts01/02/03` then `m_HasBase` (`:419-429`). `Rebuilding` on `BuildingBase` is a
  different stream: ten ints `m_SyncParts1`..`10`, 2 bits per part, `REBUILDING_STORAGE_VERSION = 1`
  (`Rebuilding.c:3,7-16,501-514`). Do not mix the two caps.)
- **Damage-zone name MUST equal the part name, lowercased.** `EEHealthLevelChanged` lowercases the zone and
  looks up the part by that name (`ConstructionBase.c:419-435`; 1.29 `basebuildingbase.c:507-517`); a mismatch means damage never destroys the part.
- **`Fence.OpenFence()` does not consult the combination lock.** `CanOpenFence()` requires `HasHinges() && !IsOpened() && !IsLocked()` (`fence.c:486-491`). `IsLocked()` is a closed `CombinationLock` or, since 1.30, a locked `DigitalCodeLock` (`fence.c:127-142`). `OpenFence()` skips that check, plays the gate animations and calls `SetOpenedState(true)` (`fence.c:502-520`). A script that calls `OpenFence()` directly opens a locked fence. Test `!IsLocked()` or call `CanOpenFence()` first. `CanCloseFence()` does not require the lock to be open (`fence.c:494-500`). Source-verified 2026-09-28 against `P:\scripts\4_world\entities\itembase\basebuildingbase\fence.c`.
- **`OnStoreSave`/`OnStoreLoad` order is strict.** Save writes `m_SyncParts01`, `02`, `03`, then `m_HasBase`
  (`basebuildingbase.c:419-429`); load reads them in the same order (`:431-463`). A subclass writes/reads its
  extra fields AFTER calling `super`, in the exact same order both ways (Fence appends gate state after the
  three ints — `fence.c:255-263` / `:265-298`). Reordering silently corrupts every saved base.
- **Every `part_name` MUST be both an AnimationSource in config AND a selection in the `.p3d`.** Show/hide is
  `SetAnimationPhase(part_name, 0/1)` (`constructionpart.c:584-593`, phase 0 = visible); the base uses the
  `"Deployed"` proxy instead. A missing selection/memory point → the part builds but has no visual or no collision.
- **A fixed set of interchangeable slots is a selection each plus ONE `user` AnimationSource — not a clip each.**
  `attachments[]` and `hiddenSelections[]` both list `SeedBase_1..12`; `AnimationSources` then declares one
  `slotVisible` source with `source = "user"; animPeriod = 0.01; initPhase = 0`, a `slotHidden: slotVisible`
  variant with `initPhase = 1`, and an empty child per slot name inheriting `slotVisible`, so all twelve are
  addressed by name and carry no geometry of their own (Moon: core/structures/cultivation_module/config.cpp:42-91).
  Script only sets the phase of a named selection — the mod hides all twelve with `HideSelection("SeedBase_n")`
  (Moon: core/scripts/4_World/entities/itembase/cultivation_module.c:340-354) — so adding a slot costs one config
  class and one texture swap, no bone and no animation clip. The same class carries the placement keys worth
  copying verbatim: `useEntityHierarchy = "true"`, `slopeTolerance = 0.3`, `alignHologramToTerain = 1` (one "r" in
  the engine's key — copy the literal) and `yawPitchRollLimit[] = {10,10,10}`, with `GlobalArmor` at `damage = 0`
  for every projectile/melee/grenade class when the piece must be indestructible (Moon:
  core/structures/cultivation_module/config.cpp:48-53, :92-120).
- **Action-type ints** (`_constants.c:6-8`): `AT_BUILD_PART=193`, `AT_DISMANTLE_PART=195`, `AT_DESTROY_PART=209`.
  Passed into `BuildPartServer`/`DismantlePartServer`/`DestroyPartServer` and synced so clients play the right SFX.
  (since 1.30: pass them into `BuildPartServerEx` / `DismantlePartServerEx`. Tool masks now include
  `EConstructionTools.TOOL_BRICKLAYING = 256` (`ConstructionConstants.c:26`).)
- **How much of a material fits in one slot is decided by the SLOT's `stackMax`, NOT by the item's
  `varQuantityMax`.** For a splitable item, `GetTargetQuantityMax` asks `InventorySlots.GetStackMaxForSlotId`
  first and only falls back to `varStackMax`, then to `varQuantityMax` (`itembase.c:3453-3472`). Vanilla
  declares the cap per slot in `scripts\config.cpp`: `Material_WoodenPlanks` and `Material_MetalSheets` are
  `stackMax=20` (`:2285-2300`), `Material_Nails` is `99` (`:2279-2283`). A NON-splitable item skips that
  branch entirely and lands on `varQuantityMax` — `MetalWire` declares no quantity and neither of its slots
  declares `stackMax` (`:2309-2315`, `:2508-2514`), so it is one wire per slot. Reading the item class instead
  overstates plank capacity 5× (100 vs 20) and makes any recipe above the slot cap silently unbuildable: the
  player fills the slot and never reaches the threshold, so the build action simply never appears. Derive
  slots per material as `ceil(default_qty / slot stackMax)` and get that number from `CfgSlots`, not from the
  item. Any design promising a uniform configurable range ("1..100 of each material") is broken before it is
  written. Origin: caught by an independent plan review after the item-class reading had already been written
  into a spec — the item's ceiling exists, it just is not the one that governs.

- **A one-off part can hang off a vanilla slot instead of getting its own `CfgSlots` class.** The cradle is a
  `Bark_Oak` child that lives in the fire's bark slot: `inventorySlot[] = {"Bark"}` with
  `varQuantityInit/Min/Max = 1`, `stackedUnit = ""` and `canBeSplit = 0` (Moon: core/items/electro/config.cpp:77-92);
  the lattice is a `WoodenStick` child with `inventorySlot[] = {}` (it accepts no slot of its own), `varStackMax = 1`
  and `varQuantityDestroyOnMin = 1` (Moon: core/items/electro/config.cpp:23-39). "One piece only" is quantity 1 plus
  no stacked unit, not a flag; nothing here is splitable, so the rules above reduce to the quantity being the cap.
  The cost of borrowing a vanilla slot is that the part also fits every other object that declares `Bark`, and it
  inherits that slot's icon and ghost — declare `CfgSlots` only when the part needs its own slot identity.

- **The same fallback sets a crop's harvest yield: raising its `varStackMax` changes the vanilla yield** (DayZ 1.30.164014 Exp) [EXACT][CLAIM-HARVEST-YIELD-STACKMAX-130]: `PlantBase.Harvest` creates each crop pile with `SetQuantity(GetQuantityMax())` (`4_World/Entities/GardenBase/PlantBase.c:575-576`), and for a splitable item `GetQuantityMax` resolves to `varStackMax` when the slot declares no stack max (`4_World/Entities/ItemBase.c:3439-3472`). `SetQuantity` clamps to `[min, max]` (`4_World/Entities/ItemBase.c:3356`), so a scripted yield above the stack size was silently clipped until the mod replaced the harvest quantity.

- **A green/red placement hologram needs TWO declarations, and neither is the one the name
  suggests.** `Hologram.RefreshVisual` tints by calling `SetObjectTexture`/`SetObjectMaterial` on a
  **hidden-selection index** (`hologram.c:1546-1565`). That index comes from `GetHiddenSelection`,
  which **falls back to 0 when the name is absent** (`:1523-1531`) — so a model with no
  `hiddenSelections[]` in config silently renders the ghost in its normal material, with no error
  anywhere. And the config entry alone is not enough: the model must expose that selection as
  retexturable via `sections[]` in `model.cfg`, or the swap has nothing to bind to. Declare
  `hiddenSelections[]` + `hiddenSelectionsTextures[]` + `hiddenSelectionsMaterials[]` with the values
  the model **already uses** (so normal rendering is unchanged), and put the same selection in
  `sections[]`. Note the hologram never looks the name up: it asks for `placing`/`inventory`
  (`:40-43,178-194`) and lands on index 0 regardless, so the name only maps index 0 to a real
  section. Also declare `hologramMaterial` + `hologramMaterialPath`; the engine appends
  `_deployable.rvmat` / `_undeployable.rvmat` (`:14-16`). Cost of learning this the hard way: one
  in-game cycle, plus a review finding that was raised, retired as a likely false positive, and
  turned out to be true.
- **`itemBehaviour` does NOT choose the in-hands carry pose.** The int drives behaviour rules and the
  deploy command (`itembasetype.c:33`: `0 = heavy, 1 = onehanded, 2 = twohanded`), but the pose comes
  from **class registration in the anim graph**. Vanilla registers every heavy object explicitly —
  barrel at `dayzplayercfgbase.c:841`, wooden crate at `:854` — through
  `ModItemRegisterCallbacks.RegisterHeavy` (`:305,:317`) calling `AddItemInHandsProfileIK(class, …
  player_main_heavy.asi, pBehavior, … .anm)`. With no registration the item falls back to the
  `Inventory_Base` one-handed default and is carried in one hand no matter what `itemBehaviour` says.
  The `.anm` is an IK pose, not a class binding, so reusing a vanilla one for a different class is
  fine and needs no new animation. Pick the value from the object family you are imitating, not from
  a mod that ships a different shape: a cabinet is `0` like the barrel, not `2` like a small kit box. `SetActions` adds
  `ActionTogglePlaceObject` + `ActionPlaceObject` only in the deployable subclass (`container_base.c:32,48-54`),
  which is what `Barrel_ColorBase` inherits from (`barrel_colorbase.c:1`). A storage entity extending
  `Container_Base` gets no placement at all, and `IsDeployable()` is `false` by default (`itembase.c:4352-4355`).
  Adding the two actions to the single class that needs them is cheaper than reparenting a shared base and
  cannot regress its siblings. The ghost material comes from `hologramMaterial` + `hologramMaterialPath`
  (`hologram.c:1554-1557`) plus the suffixes `_deployable.rvmat` / `_undeployable.rvmat` (`:14-16`); declare
  both keys or the hologram renders untextured.
- **A custom wall-placement hologram (modded `Hologram.UpdateHologram`) needs four things vanilla does not
  hand you.** (1) The wall normal: neither `RaycastRVProxy.dir` nor `RaycastRV.contactDir` is a face normal for
  object hits — both are the ray direction, so a yaw taken from them faces the camera and the ghost's box
  collides with the wall at any angle. Take it from `DayZPhysics.RayCastBullet` on
  `PhxInteractionLayers.BUILDING` and keep the fire-geometry ray for identity (`dayz-enforce-script-reference`
  SP-LFS-2). (2) The ground: pick the nearest support at or BELOW the aimed point (Y ≤ aimY + 2 mm); a ray
  started 2 m above the point selects sills, ledges and the floor above. (3) The collision box: lift its
  bottom 5 cm like `IsCollidingBBox` (`hologram.c:547,556`) or every building floor blocks placement, and trim
  the back so the support wall does not count. (4) One diagnostic line per cause bit (wall/ground/spacing/
  player/water/box), emitted on change and rate-limited, each line under 255 chars, with the unlifted box
  queried only when logging — that is what turned "the hologram is grey" into a named cause in one cycle.
  Origin: LFSecure, 2026-09-09, three in-game cycles and two Codex rounds
  (`LFSecure_dev/plans/2026-09-09-colocacion-fix-diag.md`); (1) shipped but not yet exercised in-game.

## SCRIPT-DRIVEN STRUCTURES — volumes, air, power and deferred wiring

Not every placed structure is a `Construction{}`. A hab, a greenhouse and a planter can be plain `BuildingBase` /
`GardenBase` subclasses whose whole behaviour is script — no parts, no bitmask, no `Construction{}` block. The five
patterns below are what makes that cheap, and none of them constrains the `id` space.

- **A room volume can be four memory points and a component-wise compare — no trigger, no entity.**
  `land_hab_online_single` (`BuildingBase`) reads `pz_main_min`/`pz_main_max`/`pz_airlock_min`/`pz_airlock_max` once,
  behind a `MemoryPointExists()` test over all four that answers "none" instead of throwing when the model lacks them,
  converts the world point with `WorldToModel()` and compares each axis against its min/max pair, returning
  NONE / MAIN / AIRLOCK (Moon: core/scripts/4_World/hab_online_single.c:100-133). The public query is static: it walks
  a registry of habs their constructors filled and their destructors prune, skips any hab whose origin is farther
  than `MOON_HAB_RANGE_SQ = 900.0` (30 m) so the squared distance runs before any box test, and hands the section back
  through an `out int` (Moon: core/scripts/4_World/hab_online_single.c:77-98). Nothing is spawned and no physics is
  touched; the volume lives in the `.p3d` as memory points, so it resizes with the model instead of with a script
  constant.
- **Air in that volume is a synced bool plus the same section test — there is no engine primitive for a sealed room.**
  The hab registers `m_MoonHabPressurized` and `m_MoonAirlockAir` with `RegisterNetSyncVariableBool` and answers "does
  this section have air" from the section the boxes returned plus door state: the airlock returns its own bool, the
  main room returns false only while an outer and an inner door are open at once, and both return false while
  `m_MoonHabPressurized` is false (Moon: core/scripts/4_World/hab_online_single.c:135-147). Pressurisation itself is
  derived, never declared: a 1 s server tick (Moon: core/scripts/4_World/hab_online_single.c:59-60) asks
  `IsBurning()` of the electrolyzer it finds inside the main room's box (Moon:
  core/scripts/4_World/hab_online_single.c:149-176, :186-214). Nothing in config marks a room as sealed — the building
  classes carry only `scope`, `model` and `class Doors` (Moon: moonrooms/config.cpp:24-41) — so air, airlock charge and
  the open-door exception are all state you sync, and state you have to save yourself if it must survive a restart.
- **Wire two objects by proximity, and retry on a ladder instead of polling.** The greenhouse and the plant bed have
  no link in config: each asks for the nearest `FireplaceIndoor` within 15 m (`OWNER_SEARCH_RADIUS = 15.0`) and
  treats `IsIgnited()` as its power source (Moon: core/scripts/4_World/entities/itembase/cultivation_module.c:14-17,
  :110-114). The first attempt is deferred 1000 ms after `EEInit` (Moon:
  core/scripts/4_World/entities/itembase/cultivation_module.c:36-39) — the world is not populated while init runs — and
  every failure re-arms a single-shot callback: 1000 ms for the first 30 tries, 30000 ms after that
  (`OWNER_RETRY_FAST_MS/SLOW_MS/FAST_MAX`) (Moon:
  core/scripts/4_World/entities/itembase/cultivation_module.c:55-81). Re-arming needs no `Remove`, because each call
  schedules once (`CallLater(..., false)`); the ladder does stop for good while the object still has a hierarchy
  parent, which keeps a greenhouse sitting in a crate from binding to whatever fire is nearby, and the ground-move path
  below is what restarts it (Moon:
  core/scripts/4_World/entities/itembase/cultivation_module.c:66-68). The path that does need `Remove` is the move to
  ground: it removes the pending callback, resets the counter and searches immediately, which turns "pick it up and
  put it down by the fire" into one retry instead of a wait for the slow phase (Moon:
  core/scripts/4_World/entities/itembase/cultivation_module.c:83-96).
- **A power-gated crop is binary: it grows, or it is deleted slot by slot.** `PollPowerAndPlants` runs every 1000 ms
  and asks only `!m_Owner.IsIgnited()`; when that is true it walks `GetGardenSlotsCount()` (hard-overridden to 12),
  casts each `slot.GetPlant()` to `PlantBase`, calls `RemovePlantEx(GetPosition())` and refreshes the slots (Moon:
  core/scripts/4_World/entities/itembase/cultivation_module.c:116-154, :335-338). There is no withering state between
  the two outcomes and no per-plant timer: the crop is gone, not stunted. The repeating callback is removed in
  `EEDelete` along with the two retry callbacks, so a deleted greenhouse leaves nothing queued (Moon:
  core/scripts/4_World/entities/itembase/cultivation_module.c:365-375).
- **A planter can be its own five-state machine instead of a vanilla `GardenBase`.** `land_plantbed : BuildingBase`
  declares `enum SquatPlanterState { EMPTY, SEEDED, GROWING, READY, DEAD }`, syncs `m_State` with
  `RegisterNetSyncVariableInt` and gates every action on a state plus `OwnerPowered()` (Moon:
  core/scripts/4_World/plantbed.c:1-8, :44). Seed consumes one unit of a known seed pack and sets SEEDED; water of
  `LIQUID_WATER` takes up to 50 units and sets `m_GrowTimeLeft = 60.0`; a 1 s `ServerTick` decrements it and flips to
  READY; harvest creates the item **in hands** (`GetHumanInventory().CreateInHands`) and only drops it to the ground
  when the hands are already full (Moon: core/scripts/4_World/plantbed.c:250-331, :354-377). The client's action
  conditions ignore power on purpose (`CLIENT_IGNORE_POWER_FOR_ACTIONS`) so the radial does not blink with the fire;
  the server re-checks and, for water and harvest, kills the plant instead of acting (Moon:
  core/scripts/4_World/plantbed.c:115-122, :282-286, :309-313). Save writes `m_State/m_SeedType/m_ResultType/m_GrowTimeLeft` in
  that order and load reads them with no version gate (Moon: core/scripts/4_World/plantbed.c:379-401) — add the gate
  before you change the layout.

## PERSISTENCE — one synced bitmask is BOTH netsync AND save (data-critical)

Part-built state is NOT stored per part; it is packed into three 31-bit ints `m_SyncParts01/02/03`
(`basebuildingbase.c:10-12`), which serve as both the netsync representation and the persistence format.
Part `id` 1..31 → SyncParts01, 32..62 → SyncParts02, 63..93 → SyncParts03. On load,
`SetPartsFromSyncData` rebuilds each part's built flag from the bitmask and reconciles physics/visuals
(`SetPartFromSyncData` `:264-303`, which also failsafe-relocks attached materials against corrupted data).

**R9 gate:** any mod that adds parts, changes the bitmask packing or the `id` ranges, or touches
`OnStoreSave`/`OnStoreLoad` ordering is modifying player progression — a bug means lost bases after a
restart. Delegate to `dayz-rigorous-data-audit` (R9) BEFORE declaring release-safe. Full detail, the 93-part
cap, the version bumps (`GetDamageSystemVersionChange()→111`; Fence gate persistence bumped at v110) and
the hand-off checklist are in `references/persistence-audit.md`.
(since 1.30: `BaseBuildingBase` packing is unchanged. `Rebuilding` is a second, versioned stream on
map buildings — see `references/persistence-audit.md` §8 and `references/dayz-1-30-construction-rebuilding.md`.
`CombinationLock` on a Fence now also writes `m_CombinationInside` at vanilla stream **v143**
(`CombinationLock.c:128-136,169-177`) — a subclass `OnStoreLoad` that skips that branch desyncs the item.)

## QUICK TRIAGE

| Symptom | Likely cause | Where |
|---|---|---|
| **Base won't save / parts reset on server restart** | `OnStoreSave`/`OnStoreLoad` order broke, or a subclass wrote fields before `super` / in a different order | PERSISTENCE; `references/persistence-audit.md` |
| **A built part doesn't show (visual missing)** | `part_name` is not an AnimationSource in config or not a selection in the `.p3d` | PREFLIGHT show/hide; `dayz-animation-pipeline`, `dayz-model-pipeline` |
| **A built part has no collision** | missing per-part proxy memory/selection, or (base) missing `"Deployed"` proxy | `dayz-model-pipeline` (+ `dayz-p3d-audit`) |
| **Part state corrupts / two parts toggle together** | duplicate or out-of-range `id` in `Construction{}` (bitmask collision) | PREFLIGHT id≤93; `RegisterPartForSync` `basebuildingbase.c:136-163` |
| **Damage never destroys a part** | damage-zone name ≠ part name lowercased | PREFLIGHT zone==part; `ConstructionBase.c:419-435` |
| **The build action never appears** | tool's `build_action_type` doesn't AND-match the part's, or `CanBuildPart` fails (missing/ruined material, required part, conflict; since 1.30.164423 also a ruined tool) | `ConstructionBase.c:651-681, 1572-1609` |
| **Dismantle is blocked** | the part `HasDependentPart` (something built depends on it) | `ConstructionBase.c:895-906` |
| **"built but not shown until sync" in single-player** | `ConstructionPart.SetRequestBuiltState` skips the local set in SP and waits for sync | `constructionpart.c:615-622` |
| **Placement / hologram won't confirm** | height check or collision fails on the hologram | `actiondeployobject.c:42-75`; `references/entity-lifecycle.md` |
| **Greenhouse plants disappear, or a planter jumps to DEAD instead of growing** | the structure's power gate: `IsIgnited()` of the bound `FireplaceIndoor` — the greenhouse deletes the crop, the planter sets `DEAD` on water, harvest and in its tick | SCRIPT-DRIVEN STRUCTURES (greenhouse vs planter) |
| **Perf hitch when building** | `UpdatePhysics()` is a "massive performance hit" per the code's own warning | `basebuildingbase.c:748` — avoid frequent calls |
| **Override of `BuildPartServer` never runs (1.30)** | vanilla actions now call `BuildPartServerEx` | `actionbuildpart.c:170`; `ConstructionBase.c:2427-2433` |
| **Compile error on `CreateCollisionTrigger` (1.30)** | methods still exist but are `[Obsolete("no replacement")]`; collision is `IsCollidingEx(CollisionCheckData)` | `ConstructionBase.c:1657,2481-2526` |
| **Rebuilt house / well part resets** | mixed up `BaseBuildingBase` 3-int save with `Rebuilding` 10-int `HandleStoreSave` | `Rebuilding.c:473-514`; `Building.c:47-82` |
| **Fence code lock ignored** | slot is `Att_CodeLock`; getter is `Fence.GetCodeLock()` | `fence.c:20,26,161-165` |
| **Powered opener opens a locked fence** | caller used `OpenFence()` and skipped `CanOpenFence()` / `IsLocked()` | `fence.c:127-142,486-542` |

Do NOT build new features on `ActionPlugIntoFence` — it is DEPRECATED (`actionplugintofence.c:1`).

## DELEGATIONS

| Concern | Skill |
|---|---|
| `.p3d` selections / memory points / the `Deployed` proxy / LODs / missing-collision or action-target bugs | `dayz-model-pipeline` (+ `dayz-p3d-audit`) |
| config.cpp + Enforce script — RPC, sync vars, `OnStoreSave/Load`, `modded class`, side checks | `dayz-enforce-script-reference` |
| Persistence / bitmask packing / recovery paths (data-critical, id ranges, save ordering) | `dayz-rigorous-data-audit` (R9) |
| Show/hide a part (`SetAnimationPhase`), gate open/close, AnimationSources | `dayz-animation-pipeline` |
| Build / deploy / launch to test; smoke it in-game | `dayz-pbo-build` + `dayz-test-ingame` (+ `dayz-mcp-verify`) |
| Terrain holes, underground triggers, `disallowedTypesInUnderground`, bunkers under the terrain | `dayz-underground` |

## CITE-THEN-VERIFY

Base-building class and field names are easy to half-remember. Before writing a class name, base, config
field or named selection, grep vanilla (`P:\scripts\4_world\`, `DZ\gear\camping\config.cpp`) or the cited
reference. The `id`/damage-zone/selection invariants above corrupt data silently when wrong — verify them
against the real `.c` and `.p3d`, never from memory.

## REFERENCES

- `references/config-contract.md` — the `Construction{}` block, `Materials`, `GUIInventoryAttachmentsProps`,
  `attachments[]`/`hybridAttachments[]`/`mountables[]`, tool `build_action_type`, DamageZones↔part mapping,
  every field with its reader `path:line`.
- `references/entity-lifecycle.md` — the deploy→build→sync→persist→load call chain hop by hop with `path:line`
  (hologram, `OnPlacementComplete`, `OnPartBuiltServer`, `SetPartFromSyncData`, `AfterStoreLoad`), plus the
  action set and `AT_*` ints.
- `references/fence-gate-case.md` — the Fence worked example: gate state machine, open/close animation,
  combolock, barbed-wire area damage, and the v110 gate-persistence version bump.
- `references/persistence-audit.md` — the three-int bitmask packing, the 93-part cap, `OnStoreSave/Load`
  ordering, the version bumps, and the R9 hand-off checklist.
- `references/dayz-1-30-construction-rebuilding.md` — 1.30 hierarchy (`ConstructionBasic` /
  `ConstructionBase` / `Rebuilding`), `ConstructionPartTypeData`, `*ServerEx` / `IsCollidingEx`,
  obsolete collision-trigger wrappers, brick/mortar/trowel loop, Fence `DigitalCodeLock`.

## Rules promoted from lessons learned corpus (added 2026-07-27)

Promoted from `AI/20_Knowledge/lessons-learned.md` so they trigger automatically rather
than depending on someone remembering to look them up. Each rule cites its originating `LL-NNN`;
the full entry (symptom, origin, evidence) lives there. Do not remove citation: the index
`lessons-index.md` detects promotion by searching for that reference inside the skills.

- **LL-042** — Create an eponymous script class for each placeable config class and inherit from kit/static base providing `SetActions`, `IsDeployable`, and the kit↔static link. Verify both halves before diagnosing hologram or textures.

## DayZ 1.30

Digest J (`work/out2/digest-J-construction-locks-bunker.md` §§1,3–5). Every class/method below was re-opened under `exp\scripts\scripts\`. Digest line numbers were often wrong; citations here are from the files.

### What changes

- **Hierarchy.** `EntityAI.CreateConstructionComponent()` (`EntityAI.c:3474`) returns null by default. `BaseBuildingBase` overrides it to `new Construction(this)` (`basebuildingbase.c:874-878`). `BuildingBase` overrides it to `new Rebuilding(this)` (`Building.c:47-50`). Field type on both is `protected ref ConstructionBasic m_Construction`.
- **Static vs instance.** `ConstructionPartTypeData` caches `Construction{}` on `EntityType` (`ConstructionPartTyped.c:2-73`). `ConstructionPart` keeps `m_PartTypeData`, `m_LocalSyncBitMask`, `m_IsBuilt` (`ConstructionPart.c:9-11`). The old multi-arg constructor is empty (`:15-17`); instances are `ToType().Spawn()` then `SetPartTypeData` (`ConstructionBase.c:598-605`).
- **`*ServerEx`.** `BuildPartServer` / `DismantlePartServer` / `IsColliding` are `[Obsolete]` wrappers on `ConstructionBase` (`ConstructionBase.c:2427-2479`). Live path: `BuildPartServerEx` / `DismantlePartServerEx` / `IsCollidingEx(CollisionCheckData)` (`:223,234,1657`). Digest J's `IsCollidingEx(string, Object, bool, bool)` signature is **not** in the file.
- **Collision triggers.** `CreateCollisionTrigger` / `DestroyCollisionTrigger` / `IsTriggerColliding` are **not deleted**. They are `[Obsolete("no replacement")]` (`ConstructionBase.c:2481-2526`). Calling them still compiles; do not build new code on them.
- **`ConstructionActionData.SetSlotId` / `GetSlotId`.** Not deleted. `[Obsolete("1.30: Unsafe, overridden ActionData used in-system instead")]` (`constructionactiondata.c:620-630`).
- **Rebuilding (map buildings, not player fences).** `BuildingBase` registers `m_Construction.m_SyncParts1`..`10` (`Building.c:66-82`). Packing: `BIT_INT_SIZE = 32` (`BitArray.c:4`) × 10 ints / `BITWISE_SYNCINFO_SIZE_BASE = 2` (`ConstructionPart.c:6`) = **160 part ids**. Persist via `HandleStoreSave` → `SerializeConstructionData` (`Rebuilding.c:473-514`). Default build mask sets bit 0; `ConstructionPartRebuild` also stores facing in bit 1 (`ConstructionPart.c:1209-1215`). Digest J's 00/01/10 "ruined" table was **not** found in those methods.
- **Masonry loop.** `PileOfBricks` + `ActionPickUpBricks.YIELD = 3` (`ActionPickUpBricks.c:16-18`). `MortarMix` mixes at water/well (`MortarMix.c:6-7`) into `MortarMix_Opened`. `BrickTrowel` adds `ActionBuildPart` (`BrickTrowel.c:1-7`); build anim `CMD_ACTIONFB_BRICKTROWEL` (`actionbuildpart.c:260-262`). Tool mask enum `TOOL_BRICKLAYING = 256` (`ConstructionConstants.c:26`). `[UNVERIFIED]` `CfgVehicles BrickTrowel build_action_type` — class not in extracted configs.
- **Fence locks.** `Fence` has `ATTACHMENT_CODE_LOCK = "Att_CodeLock"` and `GetCodeLock()` (`fence.c:20,26,161-165`) beside the existing combination lock. Dialing a combo lock no longer unlocks it: `ActionCombinationLockUnlock` (`CombinationLock.c:686`).
- **Material enum moved.** `ConstructionMaterialType` now lives on `ConstructionBase.c:2-12` and adds `MATERIAL_BRICK = 6`, `MATERIAL_RUBBLE = 7`.
- **`disableSimulation`.** `[CHANGELOG]` house entities may set `disableSimulation` to skip ticking (`changelog-1.30-exp-modding.md:13`; native `Entity.c:3-6`). Not a `BaseBuildingBase` field.
- **Activation.** Any `CfgVehicles` class with a `Construction` subclass gets the component at init (`EntityAI.c:248-249`). Rebuilding parts read new keys: per-part decay (`can_part_decay`, `part_decay_threshold`, `part_decay_rate`, global `disableBaseDecay`), `StaticsSupportData`, `EffectsData`, `custom_part_type`, `skipOnRepair`/`skipOnDismantle`. Table with readers: `references/dayz-1-30-construction-rebuilding.md` §9.2.
- **Rebuildable map buildings were scripts only on 1.30.164014.** The Nasdara houses and `Land_IrrigationTunnel_Entrance_01` had script classes but no configs or models in that install (§9.4). Terrain holes and underground areas: `dayz-underground`.
- **Rebuildable houses carry attachment slots on the building itself (DayZDiag 1.30.164200)** [EXACT][CLAIM-BB-130-HOUSE-SLOTS]: in that build the configs are there (the line above describes 1.30.164014). A server-side scan of `CfgVehicles` (classes that `IsKindOf "House"`, `scope` ≥ 1, non-empty `attachments[]`) found 32 classes: 22 houses from `Land_House_1M1` to `Land_House_3S2_Dam2`, whose rebuild slots are `RB_LvL<n>_{Log,Plank,Nail,MetalSheet,MetalWire}` plus `RB_LvL<n>_{Brick,MortarMix}` on all but `Land_House_1M1`, `Land_House_1M2` and `Land_House_1S1`, with `<n>` up to 1 on the `1*` houses, 2 on the `2*` and 3 on the `3*`, and lock slots `Att_CombinationLock<n>_{Wood,Metal}` / `Att_CodeLock<n>_{Wood,Metal}` in a number that varies per house; `Land_Bunker_Basement_*` / `Land_Bunker_Shelter_*` with `Att_CodeLock`, `Land_WaterWell_Brick`, `Land_IrrigationTunnel_Entrance_01` (`RB_LvL1/2_{Rope,Stick}`) and `Land_Radio_PanelBig` / `Land_Radio_PanelPAS` (`LargeBattery`). `world_spawn(Land_House_1M1)` on Chernarus answered `declared_slots` with the nine level-1 slots, and `inventory_attach(WoodenPlank, slot RB_LvL1_Plank)` filled one. Moves into and out of those slots reach `ItemBase.EEItemLocationChanged` with the house as the hierarchy root (`dayz-enforce-script-reference`, `references/dayz-1-30-enforce-script.md` §3.2). Script class: `Land_House_1M1 : BuildingSuper` (`4_World/Entities/Building/Rebuildable/House_1M1.c:1`); slot rules in `BuildingBase.CanReceiveAttachment` / `CanReleaseAttachment` (`4_World/Entities/Game/Super/Building.c:310`, `:385`). Not measured: the Nasdara map itself, models and rebuild actions on these slots.

### What breaks (1.29 mods)

1. Override of `BuildPartServer` / `DismantlePartServer` is skipped if vanilla calls `*Ex`. Migrate the override.
2. New code that called `CreateCollisionTrigger` still compiles but is obsolete with **no replacement** — use `IsCollidingEx(CollisionCheckData)` (`ConstructionBase.c:1657,2641-2655`).
3. Direct typed access to `m_Construction` as `Construction` fails: field is `ConstructionBasic` and `protected`. Use `GetConstruction()` or `GetConstructionBasic()`.
4. Instantiating `ConstructionPart` with the old constructor does not fill type data. Spawn + `SetPartTypeData`.
5. Fence combo-lock automation that assumed "last dial = unlocked" needs `ActionCombinationLockUnlock`.
6. Custom `CombinationLock.OnStoreLoad` must read `m_CombinationInside` when `version >= 143`.

### Migration checklist

- [ ] Replace overrides of `BuildPartServer` / `DismantlePartServer` / `IsColliding` with `*Ex`.
- [ ] Stop using construction-box triggers; build `CollisionCheckData` and call `IsCollidingEx`.
- [ ] Access construction via `GetConstruction()` / `GetConstructionBasic()`, never the raw field from outside.
- [ ] Keep `BaseBuildingBase` `id` in 1..93 and the `OnStoreSave` order `01,02,03,m_HasBase`.
- [ ] Do not write Rebuilding's 10-int stream into a `BaseBuildingBase` subclass.
- [ ] If attaching a code lock to a Fence, use slot `Att_CodeLock` and `DigitalCodeLock`.
- [ ] If subclassing `CombinationLock`, handle stream v143.
- [ ] R9-audit any bitmask / `OnStoreSave` change (`references/persistence-audit.md`).

### Detail

`references/dayz-1-30-construction-rebuilding.md` (EXACT blocks), `references/persistence-audit.md` §8, `references/config-contract.md` §8, `references/entity-lifecycle.md` §2/§4, `references/fence-gate-case.md` §6.

## Building, testing and publishing the mod

When this work has to end in a mod that builds, loads and ships (`config.cpp`/`CfgMods`, `requiredAddons`, the PBO and its signature, a boot on a local server, the Workshop), follow the loop and the rules every mod task needs in [`dayz-mod-dev`](../dayz-mod-dev/SKILL.md), the Pack's entry point for mod development.
