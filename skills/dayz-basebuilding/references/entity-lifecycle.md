# Entity lifecycle — deploy → build → sync → persist → load

Authored 2026-07-07 (F4) from vanilla P:\scripts — see citations.

The exact call chain from crafting a kit to a base surviving a server restart, hop by hop. Roots:
`P:\scripts\` = `<dayz-projects>\scripts\`. Server-authoritative: every
mutating hop runs through a `*Server` method gated by `g_Game.IsServer()`; the client only previews.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## 1. Deploy (hologram)

1. `RecipeBase` (`craftfencekit.c:1`) consumes materials → a `KitBase: ItemBase` (`kitbase.c:1`;
   `IsBasebuildingKit()→true` `:5`).
2. Kit `SetActions()` adds `ActionTogglePlaceObject` + `ActionDeployObject` (`kitbase.c:146-152`).
3. `ActionDeployObject` (`actiondeployobject.c:7`) is hologram-driven (`ActionUsesHologram()→true` `:15`).
   Placement validity is checked against `player.GetHologramLocal()/GetHologramServer()` — `IsColliding()`,
   `item.CanBePlaced(...)` (`actiondeployobject.c:42-75`). Kits declare `DoPlacingHeightCheck()→true` and a
   `HeightCheckOverride()` (FenceKit 2.54 `fencekit.c:36-44`; WatchtowerKit 2.83 `watchtowerkit.c:32-40`).
4. On finish the client calls `entity.OnPlacementComplete(...)` (`actiondeployobject.c:164`). The SERVER-only
   `FenceKit.OnPlacementComplete` (`fencekit.c:19-34`) does `g_Game.CreateObjectEx("Fence", …)` with
   `ECE_PLACE_ON_SURFACE`, sets pos/orient, `HideAllSelections()`.
5. The kit self-deletes on `OnEndServer` if it was placed (`actiondeployobject.c:230-234`).

### The ghost is its own `<Kit>Placing` class with its own model, not the placed object

Vanilla builds the ghost from a separate class. For a base-building kit `GetProjectionName` returns
`item.GetType() + "Placing"` (`4_World/classes/hologram.c:236-239`), and `FenceKitPlacing: FenceKit` points to
`fence_kit_placing.p3d` with `hiddenSelections[] = {"placing"}` (`DZ/gear/camping/config.cpp:3095-3121`). Copy that
pattern. `projectionTypename` set to the placed object skips it, and the ghost then takes that object's origin and
materials.

What went wrong with a vanilla workbench (`workbench_DZ.p3d`) used as the ghost, and what fixed it (DayZDiag
1.30.164484, 2026-12-23):

| Symptom | Cause | Fix in the `Placing` model or config |
|---|---|---|
| The ghost is sunk to half its height | The model is auto-centred: its origin is 0.475 m above the legs, and `SetProjectionPosition` puts the origin on the ground (`hologram.c:1396-1404`) | Origin at the base, `autocenter = 0` on the Geometry LOD |
| It never becomes placeable | Consistent with `IsInTerrain`, which casts up from the bottom corners plus 0.3 m (`:940-1026`); the failing check was not logged. An absent `slopeTolerance` also refuses everything: it stays 0 and `IsBaseFlat` needs a difference below it (`:837-855`) | The same origin fix, and `slopeTolerance = 0.3` as in `FenceKitPlacing` |
| It keeps its normal colours | The model exposes no hidden selection, so the swap in `RefreshVisual` has nothing to act on | Every face in the selection `placing`, listed in `sections[]` of `model.cfg` and in `hiddenSelections[]` |

- **Colour is automatic.** `RefreshVisual` picks `_deployable.rvmat` or `_undeployable.rvmat` from `IsColliding()` and
  `IsFloating()` each frame (`:1546-1596`). `hologramMaterial = "tent_medium"` with
  `hologramMaterialPath = "dz\gear\camping\data"` gives opaque white when it can be placed and see-through when it
  cannot. It is not green and red. No script is needed.
- **Collision box.** `IsCollidingBBox` assumes the origin is at the bottom (`:549-558`). Add the memory points
  `box_placing_min` and `box_placing_max`: `GetProjectionCollisionBox` reads them when the model has no collision box
  (`:1067-1076`).
- **The placed object keeps its own origin.** The position in `OnPlacementComplete` is the ground. For an auto-centred
  model add `GetBoundingCenter()[1]` to its height, or the object ends up half buried.
- **Prefer this to a modded `Hologram`.** The correct model removes the need for height offsets in script.

In-game check: aim at clear ground (opaque, the place prompt shows), then put a barrel inside the ghost (see-through,
no prompt, `is_colliding_bbox`), remove it, place it, and compare the legs with the ground. Wait for textures before
judging the colour: a white object can be one whose texture has not loaded, so spawn a vanilla object beside it.

### A kit that deploys a different classname overrides six `Hologram` hops

`ProjectionBasedOnParent()` (the classname the ghost is built from) and `GetProjectionName(item)` are the two that
decide what the ghost *is*; @Moon's kit ships four more, because every other hop still answers for the kit
(Moon: core/scripts/4_World/classes/Hologram.c:3-31).

- `GetProjectionName(item)` → the kit's deployed classname, or the ghost keeps the kit's name wherever the projection
  name is displayed (Moon: core/scripts/4_World/classes/Hologram.c:13-21).
- `PlaceEntity(entity_for_placing)` → returns the entity as given for the kit, instead of letting the default swap it
  for a fresh object of the projection's type (Moon: core/scripts/4_World/classes/Hologram.c:23-31).
- `EvaluateCollision()` → `SetIsColliding(false)` while the parent `IsInherited(...)`, which lets the ghost overlap the
  frame it is being placed into (Moon: core/scripts/4_World/classes/Hologram.c:33-42). This disables the collision
  check on the server too: the deploy action re-runs it through the server's hologram,
  `GetHologramServer().EvaluateCollision(...)` (`4_world/classes/useractionscomponent/actions/continuous/deployactions/actiondeploybase.c:93`),
  which is the same overridden method. The mod's own guard is elsewhere: the kit only creates the object when
  the position is inside the habitat's main section (Moon: core/scripts/4_World/entities/itembase/cultivation_moduleKit.c:39-44).
  If placement must still respect collisions, add an independent server-side check like that one. This is the one hop keyed on `IsInherited`, not on a `Cast`, so it
  covers any kit derived from the same class.
- `GetDefaultOrientation()` → `super` plus the kit's `GetDeployOrientationOffset()` (`"180 0 0"` here), or the ghost
  faces the wrong way and only the placed object is right (Moon: core/scripts/4_World/classes/Hologram.c:44-52).
- `SetProjectionPosition(position)` → the incoming position plus `GetDeployPositionOffset()`, with a `SetOnGround(...)`
  pass when `IsFloating()`, so the ghost follows the terrain instead of the cursor's height (Moon:
  core/scripts/4_World/classes/Hologram.c:54-69).

Both offsets are kit methods, so a second deployable reuses the same six overrides by returning different numbers —
the offset belongs on the kit, not on the shared `Hologram`.

### Validate the zone in the ghost and again on the server

**The ghost's `CanBePlaced` is a preview; the server repeats the test.** The kit asks
`land_hab_online_single.MoonHabAt(position, section)` and accepts only `MOON_SECTION_MAIN` (Moon:
core/scripts/4_World/entities/itembase/cultivation_moduleKit.c:18-26). `OnPlacementComplete` is server-only, repeats
the same test and returns without spawning when it fails; then it creates the deployed class at
`pb.GetLocalProjectionPosition()`, applies the final `position`/`orientation` from the RPC, sets
`SetIsDeploySound(true)` and `DeleteSafe()`s the kit (Moon:
core/scripts/4_World/entities/itembase/cultivation_moduleKit.c:28-52). Between the hologram and the completion RPC the
cursor can have moved, and a client that never ran the ghost can send any position at all: the ghost's check is a
preview, the server's is the gate. Skipping the second test leaves the zone enforced by the client alone.

## 2. Construction init

`BaseBuildingBase` owns one `ref Construction m_Construction` (1.29 `basebuildingbase.c:8`), created in
`ConstructionInit()` (`:965-973`) — called from the constructor (`:52`) and again in `OnCreatePhysics()`
(`:489-494`). `GetConstruction()` (`:975`). `Construction.UpdateConstructionParts()` (1.29 `construction.c:235-270`)
reads the `Construction{}` config block and populates `map<string, ref ConstructionPart> m_ConstructionParts`
(1.29 `construction.c:15`), keyed by part config-class name.
(until 1.29: that field type and those line numbers). (since 1.30: `protected ref ConstructionBasic
m_Construction` (`basebuildingbase.c:15`). `ConstructionInit()` is on `EntityAI` (`EntityAI.c:3464-3471`)
and calls `CreateConstructionComponent()` (`:3474`). `BaseBuildingBase` overrides that to
`m_Construction = new Construction(this)` (`basebuildingbase.c:874-878`). `UpdateConstructionParts` is on
`ConstructionBase.c:584-616` and fills parts from `ConstructionDataTypeHolder`, not by walking config on the
instance. `GetConstruction()` is `Construction.Cast(m_Construction)` (`basebuildingbase.c:886-889`).)

### A container whose inventory is part of its open state

**`OpenableBehaviour` is the door, and the sync var goes on the member path.** `cultivation_module : GardenBase`
builds `new OpenableBehaviour(false)` in its constructor and registers the flag as
`RegisterNetSyncVariableBool("m_Openable.m_IsOpened")` — the member path, so the open state travels without a second
bool on the class — plus a second bool for the sound latch (Moon:
core/scripts/4_World/entities/itembase/cultivation_module.c:19-28). The cargo follows the door:
`GetInventory().LockInventory(HIDE_INV_FROM_SCRIPT)` in `EEInit()` and in `Close()`, `UnlockInventory(...)` in `Open()`,
and `CanReceiveItemIntoCargo()` / `CanReleaseCargo()` returning `IsOpen()` (Moon:
core/scripts/4_World/entities/itembase/cultivation_module.c:30-40, :190-226, :310-318). The visual is one pair of
`SetAnimationPhase("door1"|"door2", 0|1)` calls inside a single `UpdateVisualState()` invoked from `Open()`, `Close()`
and `OnVariablesSynchronized()`, so the client that receives the sync runs the same code path as the server that sent
it (Moon: core/scripts/4_World/entities/itembase/cultivation_module.c:240-288). The flag is persisted in the entity's
own stream after `super`, guarded by `version >= 110` on read, and re-applied through `OpenLoad()`/`CloseLoad()` rather
than `Open()`/`Close()` — the load path skips `SoundSynchRemote()`, so a restart does not play the door (Moon:
core/scripts/4_World/entities/itembase/cultivation_module.c:156-183).

## 3. Base part

The freshly-spawned entity has NO parts built. The player attaches the base material (e.g. WoodenLogs) then
builds the `base` part (`is_base=1`). Building the base sets `HasBase()=true`, spawns a construction kit back
(`OnPartBuiltServer` `basebuildingbase.c:553-559`), and toggles the `"Deployed"` animation/proxy
(`InitVisuals` `:680-694`).

## 4. Build a part

1. `ActionBuildPart` (`actionbuildpart.c:33`) with a tool in hand. Collision is re-checked server-side in
   `ActionConditionContinue` / `OnFinishProgressServer` via `IsCollidingEx` (`actionbuildpart.c:123-148, 150-167`).
2. On 1.29, `OnFinishProgressServer` (`actionbuildpart.c:112-130`) re-validates `CanBuildPart` (the "redundant at this point" comment
   at `:123`) then calls `construction.BuildPartServer(player, part_name, AT_BUILD_PART)` (1.29 `construction.c:75-95`).
   (until 1.29: `BuildPartServer`). (since 1.30: `construction.BuildPartServerEx(action_data.m_Player, partName, AT_BUILD_PART)`
   after `IsCollidingEx(checkData)` (`actionbuildpart.c:157-170`). `Construction.BuildPartServerEx` still
   resets the damage zone and calls `OnPartBuiltServer` (`Construction.c:52-68`).)
3. `BuildPartServer`: reset the part's damage-zone health, `TakeMaterialsServer` (1.29 `construction.c:671-723` —
   `lockable=1` locks the slot; else subtract `quantity`, or delete on `quantity==-1`), destroy the build
   collision trigger, call `GetParent().OnPartBuiltServer` (`basebuildingbase.c:548-579`).
   (until 1.29: `BuildPartServer` destroyed a construction-box trigger). (since 1.30: `ConstructionBase.BuildPartServerEx`
   only `TakeMaterialsServer(part_name)` (`ConstructionBase.c:223-228`); `CreateCollisionTrigger` /
   `DestroyCollisionTrigger` / `IsTriggerColliding` remain as `[Obsolete("no replacement")]`
   (`ConstructionBase.c:2481-2526`). Do not write new trigger calls.)
4. `OnPartBuiltServer` → `RegisterPartForSync` (sets the part's `id` bit in `m_SyncParts01/02/03`
   `basebuildingbase.c:136-163`), sync, show part physics + visual, regen navmesh.

### CanBuildPart / CanDismantlePart / CanDestroyPart gates

- `CanBuildPart` (1.29 `construction.c:296-304`): `!IsPartConstructed && HasRequiredPart && !HasConflictPart &&
  HasMaterials && (!use_tool || CanUseToolToBuildPart) && !MaterialIsRuined`.
  (since 1.30: `CanBuildPart` / `CanBuildPartEx` on `ConstructionBase.c:651-681`; since 1.30.164423 `CanBuildPartEx` takes a `ConstructionPartBuildData` (tool, failure mask, `m_IgnoreMaterialCondition`) instead of `(partName, tool, out failureReasonsMask)` and also fails on a ruined tool; failure bits in
  `EConstructionInfoCategories` (`ConstructionConstants.c:1-12`; `TOOL_CONDITION = 128` is new in 1.30.164423).)
- `CanDismantlePart` (1.29 `construction.c:468-476`): `IsPartConstructed && !HasDependentPart && CanUseToolToDismantlePart`;
  since 1.30 it also requires `SupportRemovalCheck` (`ConstructionBase.c:862-892`).
- `CanDestroyPart` (1.29 `construction.c:566-574`; since 1.30 also `SupportRemovalCheck`,
  `ConstructionBase.c:1193-1199`): `IsPartConstructed && !HasDependentPart` (no tool/material gate — triggered
  by damage, 1.29 `basebuildingbase.c:510-518`; 1.30 `ConstructionBase.c:419-435`).

## 5. Upgrade

Just building further parts whose `required_parts[]` are satisfied (`HasRequiredPart` `ConstructionBase.c:805-818`)
and whose `conflicted_parts[]` are not built (`HasConflictPart` `:827-849`). E.g. `wall_wood_down` requires
`wall_base_down` and conflicts with `wall_metal_down`. Radial variants: multiple buildable parts under one
selection produce N action variants — `ActionBuildPart` uses `m_VariantID`; `ConstructionActionData.OnUpdateActions`
sets the variant count (`constructionactiondata.c:187`), and its `OnUpdateActions` (`:163-199`) calls
`Construction.GetConstructionPartsToBuild(...)` each cursor update.

## 6. Dismantle / destroy / fold

- `ActionDismantlePart` (`actiondismantlepart.c:23`) → `DismantlePartServer` (1.29 `construction.c:98-118`):
  refunds materials (`ReceiveMaterialsServer` → `StaticConstructionMethods.SpawnConstructionMaterialPiles`),
  drops non-usable materials, calls `OnPartDismantledServer`. Blocked if the part `HasDependentPart`
  (`ConstructionBase.c:895-906`). Dismantling the **base** destroys the whole construction (`basebuildingbase.c:614-618`).
  (since 1.30: `DismantlePartServerEx` (`ConstructionBase.c:234-250`, override `Construction.c:77-90`).
  `HasDependentPart` is `ConstructionBase.c:895`.)
- Destroy on ruin: `EEHealthLevelChanged` (1.29 `basebuildingbase.c:496-528`; 1.30 `ConstructionBase.OnHealthLevelChanged`, `ConstructionBase.c:419-435`) — when a zone hits `STATE_RUINED`,
  `DestroyPartServer` that part + `DestroyConnectedParts` (1.29 `construction.c:141-154`, dependents, with a gate
  exception `ExceptionCheck` `:157-167`).
- Fold: with no base and no attachments (`CanFoldBaseBuildingObject` `basebuildingbase.c:978-986`),
  `ActionFoldBaseBuildingObject` → `FoldBaseBuildingObject` (`:988-994`) converts back to a kit in hands.

## 7. Persist → load reconciliation

- `OnStoreSave` (`basebuildingbase.c:419-429`): writes `m_SyncParts01`, `02`, `03`, then `m_HasBase`.
  A subclass appends its extra fields AFTER `super` (Fence adds `m_GateState`, `m_IsOpened` — `fence.c:255-263`).
- `OnStoreLoad` (`basebuildingbase.c:431-463`): reads the three ints then `m_HasBase`, each with a `return false` on read
  failure (default-then-abort). Subclass reads AFTER `super` in the same order (`fence.c:265-298`, with a
  `version<110` legacy branch).
- `AfterStoreLoad` (`basebuildingbase.c:465-473`) → `SetPartsAfterStoreLoad()` (`:475-486`) → `SetPartsFromSyncData()`: rebuilds
  each part's built flag from the bitmask, sets base state from the base part, re-syncs. Guarded by
  `m_FixDamageSystemInit` (the damage-system migration path uses `EEOnAfterLoad` + a 500ms deferred call
  instead, `:504-512`).
- `SetPartFromSyncData` (`basebuildingbase.c:264-303`) — the reconciliation core: per part, compares "built in sync bitmask"
  vs "built flag", adds/removes constructed parts, shows/hides physics, toggles the `Deployed` proxy for the
  base, and **failsafe-relocks attached materials** (`:302`, "failsafe for corrupted sync/storage data").

## 8. Action-type ints and the action set

`_constants.c:6-8`: `AT_BUILD_PART=193`, `AT_DISMANTLE_PART=195`, `AT_DESTROY_PART=209`. Also
`m_InteractedPartId` / `m_PerformedActionId` (`basebuildingbase.c:13-14`, registered `:46-47`) sync the last
action so clients play the right SFX (`SetActionFromSyncData` `:247-261`).

Action classes (`scripts\4_world\classes\useractionscomponent\actions\`): `continuous\actionbuildpart.c`,
`continuous\actiondismantlepart.c`, `continuous\actiondestroypart.c`, `continuous\deployactions\actiondeployobject.c`,
`continuous\actionfoldbasebuildingobject.c`, `interact\actionbuildshelter.c` (no-tool build),
`interact\actionopenfence.c`, `interact\actionclosefence.c`, `singleuse\actionattachtoconstruction.c`,
`singleuse\actionplugintofence.c` (DEPRECATED — do not build on it).

`[UNVERIFIED]` The no-tool shelter path (`ActionBuildShelter` / `ActionActionBuildPartNoTool`,
`UseMainItem()→false`, 1.29 `actionbuildpart.c:224-245` + `interact\actionbuildshelter.c`) exists but its
shelter-specific config was not fully traced in this pass.

## 9. DayZ 1.30 — hop notes

- `CreateConstructionComponent` / `GetConstructionBasic` are the hooks; see
  `references/dayz-1-30-construction-rebuilding.md` §1 for EXACT getters.
- `BuildingBase` uses the same hooks to install `Rebuilding` (`Building.c:47-87`). That path does **not**
  go through `FenceKit.OnPlacementComplete`.
- `SetRequestBuiltState` is obsolete (`ConstructionPart.c:614-622`); use `SetBuiltState`.
- Fence `OnStoreSave` in 1.30 is `fence.c:255-263` (still `super` then `m_GateState`, `m_IsOpened`).
