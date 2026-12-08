# Deep-dive verified additions

Extracted from `dayz-enforce-script-reference/SKILL.md` on 2026-07-07 (F3 sectioning).

Source-verified vs vanilla v1.24 + real mods: recipes/crafting (PluginRecipesManager), ComponentEnergyManager, action-system additions, damage pipeline, player internals/sync.

---

## Deep-dive verified additions (added 2026-06-06)

> Source-verified vs vanilla v1.24 + real mods (digests in
> `LF_RollingStone_dev/research/deep-dive-2026-06-06/`). Line refs +-3, re-checked on 1.30.164200 (2026-10-28), 1.30.164289 (2026-11-09) and 1.30.164423 (2026-12-05).

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Everything below taken from it is `source_verified` (its scripts and config read offline); nothing of it is `runtime_verified`.

### Recipes / crafting (PluginRecipesManager)
- `MAX_NUMBER_OF_INGREDIENTS = 2` (`recipebase.c:1`) — recipes are physically limited to 2
  ingredients; `MAXIMUM_RESULTS = 10`.
- Real API: `InsertIngredient(index, classname)` — **`AddIngredient` does not exist**.
- The official typo is `RegisterRecipies()` (double i). Mod pattern verified in production:
  `modded class PluginRecipesManagerBase { override void RegisterRecipies() { super.RegisterRecipies(); RegisterRecipe(new MyRecipe); } }`.
- Base `CanDo()` rejects ingredients with attachments — override required for recipes with
  weapons/items with attachments. An override copies `ingredients[0]` and `[1]` to locals first
  and does not call `super.CanDo`: measured in game, the array read back after that call held the
  same item in both slots and the craft cancelled itself (`SKILL.md`, Override Rules, rule 42).
- `m_ResultToInventory`: only `-1` (to inventory) works; the swap branch `>= 0` is commented out in
  `SpawnItems`. `SetIsCacheable` does not exist. The array is indexed by RESULT, not by ingredient: a recipe
  with a single `AddResult` that writes `m_ResultToInventory[1] = 0` addresses a result that does not exist,
  which is a second reason the field does nothing on top of the commented-out branch
  (Moon: core/scripts/4_World/classes/recipes/Pack_Sample_Greenhouse.c:36-51). The working form is
  `m_ResultToInventory[0] = -1` (Moon: core/scripts/4_World/classes/recipes/CraftElectroCradle.c:40).
- Registering from the **derived** manager is equivalent to registering from the base: the mod reopens
  `PluginRecipesManager` (the `PluginRecipesManagerBase` subclass the game instantiates, in a file named after
  the base), calls `super.RegisterRecipies()` and then `RegisterRecipe(new MyRecipe)` per recipe
  (Moon: core/scripts/4_World/classes/recipes/pluginrecipesmanagerbase.c:1-10). Either class registers; the
  derived one is where the singleton actually lives.
- **Disabling a vanilla recipe without touching config**: `modded class RecipeBase` overriding
  `CheckRecipe(item1, item2, player)` and returning `false` before `super` removes the recipe while the config
  tree stays intact. At that level the filter sees both ingredients and the result list (`m_ItemsToCreate`), so
  one override can block by result name (prefix `armband_`, exact `splint`), by recipe classname
  (`CraftRagRope`, `CraftFireplace`) and by ingredient kind. Order matters: an `if (cls == ...) return false;`
  written *after* the result loop does not exempt a recipe that already tripped it
  (Moon: core/scripts/4_World/classes/recipes/MoonRecipeBlocks.c:30-55).
- **Changing what a vanilla recipe produces**: `modded class CraftSalineBagIV` overrides `SpawnItems(ingredients,
  player, spawned_objects)`, tests `ingredients[1]` (slots are sorted before the call, so the position is
  stable), and when the ingredient is its own item rewrites `m_ItemsToCreate[0]`, calls `super.SpawnItems(...)`
  and puts the original string back. Restoring is not optional: `m_ItemsToCreate` belongs to the shared recipe
  class, not to the instance, so a value left rewritten applies to every later craft in the session
  (Moon: moongear/scripts/4_World/moongear_recipes.c:1-18).
- (through 1.29: `TransferItemProperties` on a result with `m_ResultReplacesIngredient` could overwrite health from `m_ResultInheritsHealth`). (since 1.30: `TransferItemProperties(ingr, res, true, true, false, false)` is called — `transfer_health = false` — `RecipeBase.c:353`. Signature: `MiscGameplayFunctions.c:271`. New: `PluginRecipesManager.GetRecipeClassName(int recipe_id)` at `PluginRecipesManager.c:84`, not at `:54`.)

### ComponentEnergyManager (quick facts)
- `MAX_SOCKETS_COUNT = 4` hardcoded (`componentenergymanager.c:73`).
- `energyStorageMax` is optional: if you only define `energyAtSpawn`, that value acts as maximum.
- The energy chain is recursive: `ConsumeEnergy()`/`CanWork()` traverse sources upwards
  (safety limit 500 cycles).
- `OnSwitchOn/Off` fires on BOTH sides; `OnWorkStart/OnWork/OnWorkStop` server/SP only — real
  synchronization goes through `SetSynchDirty`.
- `compatiblePlugTypes` absent in config => the socket accepts all plugs.
- Energy per use, from a battery in a slot: the mod hard-codes `ENERGY_PER_USE = 5.0`, accepts a battery as
  charged when `GetCompEM().GetEnergy() >= ENERGY_PER_USE - 0.01` (a float margin, not `>=`), spends it with
  `ConsumeEnergy(ENERGY_PER_USE)` and forces `SetEnergy(0)` when that call returns false
  (Moon: core/scripts/4_World/moon_foodprocessor.c:31-86). What it produces is chosen by which capsules sit in
  the `"ProcessorWater"` / `"ProcessorNutrient"` attachment slots — one output per capsule, a combined pack when
  both are present (same file, :47-58).
- Lifecycle of that switch: on in `OnStartServer`, off in `OnFinishProgressServer` **and** again in
  `OnEndServer`. A cancelled action only reaches `OnEndServer`, so stopping in one place alone leaves the
  energy manager running (Moon: core/scripts/4_World/action_processration.c:41-73).
- `class EnergyManager` in config covers three shapes with no script at all: a device that drains an inserted
  battery (`hasIcon = 1; autoSwitchOff = 1; energyUsagePerSecond = 0; plugType = 1; attachmentAction = 1;`), a
  heat pack (`energyAtSpawn = 1200; energyUsagePerSecond = 1; updateInterval = 40;` — one unit per second,
  polled every 40 s), and a shipped-full variant that sets `varEnergyInit = 2000`, `varEnergyMin = 0`,
  `varEnergyMax = 5000` on the item together with `temperaturePerQuantityWeight = 6`
  (Moon: core/food/config.cpp:70-77, core/items/heatpack/config.cpp:29-40).

### Action system (additions)
- `AddAction(typename)` in `SetActions()` registers a **global singleton per input type** — there are no
  per-instance actions nor dynamic runtime registration.
- `CCTCursor` measures from the hit-pos of the `ObjIntersectView` raycast (requires View Geometry LOD);
  `CCTObject` measures from target's `GetPosition()`. If an action does not appear and the model lacks
  ViewGeo, check the LOD first (skill `dayz-physics-engine`, truth #2).
- (through 1.29: CCT distance from hit-pos / `GetPosition()`, often via Head bone). (since 1.30: `CCTCursor` and `CCTCursorInherited` also measure `MiscGameplayFunctions.GetPlayerHeadPosition` — stance height, not Head bone — `CCTCursor.c:35-36`, `CCTCursorInherited.c:28-32`, `MiscGameplayFunctions.c:778`. New `CCTLiquid` (ctor `CCTLiquid.c:45`) replaces vanilla use of `CCTWaterSurfaceEx` in fill/drink/wash. `Can()` of a custom CCT does not change signature.)
- **Borrow a vanilla action's animation instead of authoring one.** A custom item used on the player can copy an
  existing action verbatim: subclass `ActionContinuousBase`, return `new CAContinuousTime(UATimeSpent.SALINE)`
  from the callback class, set `m_CommandUID = DayZPlayerConstants.CMD_ACTIONFB_SALINEBLOODBAG`
  (`...SALINEBLOODBAGTARGET` for the target version), `m_FullBody = true`,
  `STANCEMASK_ERECT|STANCEMASK_CROUCH`, `CCINonRuined` + `CCTSelf` (or `CCTMan(UAMaxDistances.DEFAULT)`), and in
  `OnFinishProgressServer` call `action_data.m_MainItem.OnApply(player)` and then `Delete()` — the item's own
  effect runs and the item is used up, which is exactly what the vanilla inject actions do
  (Moon: moongear/scripts/4_World/moongear_injectors.c:10-50). Swap it in with
  `RemoveAction(ActionInjectMorphineSelf)` + `AddAction(ActionMoonInjectSelf)` in the item's `SetActions()`
  (same file, :86-113). The mod does it because the vanilla injection animates a stab in the thigh, which would
  puncture a suit; the borrowed action is the saline bag's, and nothing is modelled or animated for it.

### Narrowing a vanilla item to one target type
- Subclass the vanilla item and override only its gate: `CanIgniteItem(EntityAI ignite_target)` returns `false`
  unless `ignite_target.IsKindOf("FireplaceIndoor")`, and otherwise delegates to `super.CanIgniteItem(...)`, so
  the fuel and quantity logic of `PetrolLighter` is kept and the subclass invents nothing
  (Moon: moongear/scripts/4_World/moongear_initiator.c:4-12).
- A prop that is not held like its parent needs its own hand pose:
  `pType.AddItemInHandsProfileIK("my_class", ".../player_main_1h_flashlight.asi", cfg, ".../flashlight.anm")`
  from `RegisterOneHanded`, with a `DayzPlayerItemBehaviorCfg` built by `SetToolsOneHanded()`
  (Moon: moongear/scripts/4_World/moongear_initiator.c:14-24).

### Damage pipeline (quick facts)
- `ProcessDirectDamage(damageType, source, componentName, ammoName, modelPos, damageCoef, flags)`
  (`object.c:1138`) — `componentName` is the name of the **DamageZone**, not the model component.
- `damageCoef` multiplies the base damage of CfgAmmo. In vanilla TransportHit, coef = speed in m/s
  (`entityai.c:4131-4161`).
- `EEHitBy` is server-only; `EEHitByRemote` runs on the client that hit. `DecreaseHealth` bypasses
  the pipeline (no EEHitBy/animation/bleeding).
- `ProcessIndirectDamage` DOES NOT exist in script; radius damage =
  `DamageSystem.ExplosionDamage(source, null, ammo, pos, DamageType.EXPLOSION)` (`damagesystem.c:25`).
- `GetProtectionLevel` covers only DEF_BIOLOGICAL/DEF_CHEMICAL (hazmat) — ballistic absorption of
  clothing is C++/config, with no script API.
- Full TransportHit flow line by line: skill `dayz-physics-engine`,
  `references/dano-transporthit.md`.

### Player internals — sync (quick facts)
- Stamina syncs via **SyncJuncture** (`SJ_STAMINA`), not via `SetSynchDirty`
  (`staminahandler.c:797-805`). `EStaminaModifiers.PUSH_CAR` and `EStaminaConsumers.PUSH` already exist
  (`estaminamodifiers.c:13`) -> `DepleteStaminaEx` for custom costs.
- `eModifierSyncIDs`: only 7 bits used — `0x80..0x80000000` free for custom synchronized
  modifiers (`emodifiers.c:3-17`).
- `PlayerStatsPCO` uses POSITIONAL indices: a custom stat via `modded PlayerStatsPCO_current`
  needs index > 11 or it corrupts serialization: 1.30 added `THERMAL_BIAS` = 11 to `EPlayerStats_v130`
  (`playerstatspco.c:312-326`, `EPlayerStats_current` at `:356`), so a stat at 11, valid on 1.29
  (1.29 `playerstatspco.c:312`, last index 10), collides with it.
- Custom modifiers: `ModifiersManager` `Init()` hardcodes the list -> pattern
  `modded class ModifiersManager`. `CfgAgents` DOES NOT exist: agents are script classes registered
  in `PluginTransmissionAgents`.

### Trigger boxes without a trigger entity
- Poll model space and remember where each player was last time: every 200 ms, store
  `rel = gate.WorldToModel(player.GetPosition())` in a `map<string, vector>` keyed `"<playerId>:<gateIndex>"`, and
  test the box in that frame — depth `rel[2]` inside `[0, 12]`, `|rel[0]| <= 2.1`, `rel[1]` inside
  `[-3.5, 1.0]` (Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:42-64). The volume fires only when the
  current position is inside and the stored one was not, so standing still in the beam does not retrigger.
- Two more guards worth copying: reject a step that came from the back side (`last[2] * FRONT_SIGN < 0`), and hold
  a per-player pending flag from the moment the move is queued until it lands, so one player cannot be moved twice
  while the RPC travels. Unconscious, dead, identity-less and vehicle-mounted players are skipped in the same pass
  (Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:75-137).
- Model space is the win: the box follows the prop's rotation and needs no config and no collision geometry, but it
  is centred on the object's bounds unless the model sets `autocenter=0`, so measure the origin/floor offset before
  hard-coding the vertical bounds (`ZONE_FLOOR = -3.5` for a platform about 2 m below the origin,
  Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:17-22).

### Overrides by state delta (snapshot before `super`, compare after)
- The real state change is only known after the vanilla call: read the value, call `super`, compare, and fire the
  effect on a difference — not on the input that asked for it. The mod does it for weapon zeroing
  (`zeroingBefore` from `optic.GetStepZeroing()` when in optics, otherwise
  `weapon.GetStepZeroing(weapon.GetCurrentMuzzle())`, `super.HandleWeapons(...)`, then `zeroingAfter`, with the
  sound only when the two differ) (Moon: MoonOptics/TRQ_OpticSounds/scripts/4_World/Entities/dayzplayerimplement.c:10-32).
- Same shape for zoom in `HandleOptic`, plus a stay-in-optics guard: capture `wasInOptics = m_CameraOptics` before
  `super`, and return unless `wasInOptics && m_CameraOptics`, which keeps iron-sights <-> optic transitions silent
  (Moon: MoonOptics/TRQ_OpticSounds/scripts/4_World/Entities/dayzplayerimplement.c:65-90). `m_CameraOptics` is read
  straight from the `modded class`, so a subclass can see it.
- Both handlers return early on `g_Game.IsDedicatedServer()`: the sounds are client-only, and the snapshot then
  costs nothing on the server.
