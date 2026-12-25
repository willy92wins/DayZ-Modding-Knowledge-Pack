# DayZ 1.30 — Enforce Script contract

Consultation reference for `dayz-enforce-script-reference`. Facts re-opened under `exp\` (digests E / F / O as a map). Since 2026-12-05 the line numbers are those of stable 1.30.164423; the `exp\` paths stay (`_shared/dayz-conventions.md` §Vanilla line numbers: which build). `[EXACT]` copied from those files. `[DESIGN]` = migration advice.

Until 1.29: CE tick `OnCEUpdate()`, inventory hooked `ProcessInputData`, fill-bottle `ActionFillBottleBase`, 3rd-person `World.Is3rdPersonDisabled()`, storage `142`. Since 1.30: replacements below.

## 1. Central Economy tick: `OnCEUpdate` → `OnCEIterate`

Until 1.29: `EntityAI.OnCEUpdate()` had no time args (`stable-1.29\scripts\scripts\3_Game\Entities\EntityAI.c:3860`). Since 1.30 it is empty `[Obsolete]`; the live tick is `OnCEIterate(float currentTime, float elapsedTime)`.

```c
// [EXACT] exp\scripts\scripts\3_Game\Entities\EntityAI.c:3904
	void OnCEIterate(float currentTime, float elapsedTime)
	{
		ProcessVariables(elapsedTime);
		
		ConstructionBasic constructionComponent = GetConstructionBasic();
		if (constructionComponent && ConstructionBasic.CanConstructionDecay() && GetAllowDamage()) //checks if server allows damage AND decay
			constructionComponent.ProcessConstructionDecay(elapsedTime);
	}
```

```c
// [EXACT] exp\scripts\scripts\3_Game\Entities\EntityAI.c:4931
	[Obsolete("1.30: Use OnCEIterate(float currentTime, float elapsedTime) instead")]
	void OnCEUpdate();
```

`[DESIGN]` Rename `override void OnCEUpdate()` to `OnCEIterate(float currentTime, float elapsedTime)` and `super.OnCEIterate(currentTime, elapsedTime)`.

## 2. `GAME_STORAGE_VERSION = 144`

Until 1.29: `static int GAME_STORAGE_VERSION = 142;` (`stable-1.29\scripts\scripts\3_Game\Global\Game.c:5`). Since 1.30:

```c
// [EXACT] exp\scripts\scripts\3_Game\Global\Game.c:5
static int GAME_STORAGE_VERSION = 144;
```

`CGame` still calls `StorageVersion(GAME_STORAGE_VERSION)` (`Game.c:50`). Stream layout = skill `dayz-persistence`. Do not hardcode `142` against `g_Game.SaveVersion()`.

## 3. Inventory command pipeline (retail no longer calls `ProcessInputData`)

Until 1.29: one `ProcessInputData(ParamsReadContext ctx, bool is_juncture, bool is_remote)`. Since 1.30 that method still exists (`DayZPlayerInventory.c:3358`) but call sites are `#ifdef DIAG_DEVELOPER` **and** `PluginInventoryDebug.IsOldProcessInputDataEnable()`. Retail uses Validate / Execute*.

```c
// [EXACT] exp\scripts\scripts\4_World\Systems\Inventory\DayZPlayerInventory.c:669
#ifdef DIAG_DEVELOPER
		if (PluginInventoryDebug.Cast(GetPlugin(PluginInventoryDebug)).IsOldProcessInputDataEnable())
		{
			ProcessInputData(ctx, true, false);
		}
		else
		{
#endif
			if(g_Game.IsServer())
			{
				ExecuteInventoryCommandServer(ctx);
			}
			else
			{
				ExecuteInventoryCommandClient(ctx);
			}
#ifdef DIAG_DEVELOPER
		}
#endif
```

| Method | Cite | Role |
|---|---|---|
| `bool ValidateInventoryCommandServer(ParamsReadContext ctx)` | `DayZPlayerInventory.c:3452` | Server juncture validation |
| `bool ExecuteInventoryCommandServer(ParamsReadContext ctx)` | `:3501` | Server execute |
| `bool ExecuteInventoryCommandClient(ParamsReadContext ctx)` | `:3569` | Owner-client after juncture |
| `bool ExecuteInventoryCommandRemote(ParamsReadContext ctx)` | `:3633` | Remote-client execute |

Input-user-data uses the same DIAG gate (`:734-744`) then `ValidateInventoryCommandServer` on server. `[DESIGN]` A `modded DayZPlayerInventory` that only overrode `ProcessInputData` is silent in retail.

### 3.1 `INPUT_UDT_INVENTORY_CHECK` / `OnInventoryCheck`

```c
// [EXACT] exp\scripts\scripts\3_Game\tools\Component\_constants.c:19
const int INPUT_UDT_INVENTORY_CHECK					= 16;
```

Caps: `INVENTORY_REPAIR_MAX_DISTANCE = 500.0`, `INVENTORY_REPAIR_MAX_ITEMS = 5` (`DayZPlayerInventory.c:163-164`, comments misspelled in vanilla).

```c
// [EXACT] exp\scripts\scripts\4_World\Systems\Inventory\DayZPlayerInventory.c:5083
	override bool OnInventoryCheck(int userDataType, ParamsReadContext ctx)
	{
		if (userDataType == INPUT_UDT_INVENTORY_CHECK)
```

Mismatch → `InventoryInputUserData.SendServerInventoryCheck` (`:5052`), DIAG-gated by `IsDesyncRepairEnable` (`:5048-5055`).


### 3.2 Hooking inventory moves from a mod (measured on 1.30.164200)

[EXACT][CLAIM-ENFORCE-130-INVENTORY-NOT-MODDABLE] The table above is the vanilla path, not a hook point:
on DayZDiag 1.30.164200 `modded class DayZPlayerInventory` (scripts/4_World) does not compile. The server
script log reads `Engine class 'DayZPlayerInventory' cannot be modded.` and `Can't compile "World" script
module!`, and the server process died before the managed launcher saw it ready. `modded class Magazine`
fails the same way (`Engine class 'Magazine' cannot be modded.`); `modded class Ammunition_Base`
(`4_World/Entities/ItemBase/Magazine/AmmunitionPiles.c:2`) compiled in the same build. The validator rule
`ES-MODDED-ENGINE-CLASS` lists the classes whose refusal is on record.

[EXACT][CLAIM-ENFORCE-130-ITEM-LOCATION-AUDIT] Measured in game on the same build (StorageLogger test
runs, 2026-10-24, one server and one client on one machine): a `modded class ItemBase` overriding
`EEItemLocationChanged(notnull InventoryLocation oldLoc, notnull InventoryLocation newLoc)` (`3_Game/Entities/EntityAI.c:976`,
ItemBase override `4_World/Entities/ItemBase.c:987`) printed one line per tested transfer, for each of these,
driven by the client's own inventory calls (`PredictiveTakeEntityToHands`, `PredictiveTakeEntityToTargetCargo`,
`PredictiveTakeEntityToTargetAttachment`) or by an action:

| Move | oldLoc → newLoc |
|---|---|
| crate cargo → hands, hands → crate cargo, crate → second crate | CARGO ↔ HANDS, CARGO → CARGO |
| SparkPlug out of / into a PowerGenerator lying on the ground | ATTACHMENT ↔ HANDS |
| WoodenPlank out of and into a `Land_House_1M1` slot `RB_LvL1_Plank` | ATTACHMENT ↔ HANDS |
| WoodenCrate picked up from the ground, then dropped | GROUND → HANDS, HANDS → GROUND |

- A take into hands that already held an item of the same type (a swap) printed two lines with the same
  script-log timestamp, one per item: the slot item to the hands and the hand item to the slot.
- The logger drops a callback before printing when both ends share a hierarchy root or neither end is a
  world object, so these lines bound what was printed, not how many callbacks the engine made.
- Items the server created in a container (`CreateInInventory`, `CreateAttachmentEx`) printed no line.
  For an item that is not itself a container, the logger prints nothing when `oldLoc` has no parent, the
  expected shape of a creation; a container picked up from the ground also has a parentless `oldLoc` and
  is printed as a pick-up. `oldLoc` itself was not printed.
- The player of a world-to-world move is not in either location. `g_Game.HasInventoryJuncture(Man player, EntityAI item)`
  (`3_Game/Global/Game.c:758`), called from inside `EEItemLocationChanged`, returned true for the player
  who made the crate-to-crate move (1 move measured). A move made without a juncture (server scripts) and
  two players near the crate were not measured.

[EXACT][CLAIM-ENFORCE-130-STACK-NOT-A-MOVE] Stacking moves quantity, not an item, and a split creates a
new item, so neither is a move from one parent to another (read in the source; in the two combines below
the logger printed no move line):
- The quantity of a combine moves in `ItemBase.CombineItems` (`4_World/Entities/ItemBase.c:2247-2270`).
  `Magazine.CombineItems` (`4_World/Entities/ItemBase/Magazine/Magazine.c:317`) overrides it without
  calling super, so ammo piles take another path.
- A split creates the new stack at its destination (read in the source, not measured for every path).
  The `ItemBase` split functions (`4_World/Entities/ItemBase.c:1584-1953`) mark the new item with
  `SetResultOfSplit(true)` (ten calls, `:1604` to `:1937`; definition `:2213`), except `SplitItem`
  (`:1953`): it creates the copy through
  `PlayerBase.CreateCopyOfItemInInventoryOrGroundEx` (`4_World/Entities/ManBase/PlayerBase.c:6893-6904`),
  which marks it only when the copy lands on the ground, not when the player's cargo takes it
  (`CreateCopyOfItemInInventory`, `:6861`). `Magazine`'s own `SplitItemToInventoryLocation` and
  `SplitItem` (`Magazine.c:231`, `:256`) do not call `SetResultOfSplit`. The server's item-manipulation
  handler calls them from `PlayerBase` (`PlayerBase.c:6645-6730`).
- Measured with a `modded class ItemBase` that wraps `CombineItems`, a `modded class Ammunition_Base`
  that wraps `CombineItems` (`Magazine` itself cannot be modded) and both reading the receiver's quantity
  before and after super: 10 rounds of `Ammo_762x39` stacked from the hands onto a pile in a crate, and 5
  `WoodenPlank` stacked from the hands onto the plank in the `RB_LvL1_Plank` slot of a `Land_House_1M1`,
  each gave one line with the moved quantity. The server read the hands after each (`weapon_state`): the
  remaining rounds after the first, empty after the second.
- `SplitIntoStackMaxHands` (`ItemBase.c:1889`) does nothing when the whole stack fits in the hands
  (`ShouldSplitQuantity`): through that function, a split from a container to the hands only happens for
  a stack larger than the hand stack (1 observation: after a hand split of a whole `Ammo_762x39` pile the server read the hands empty).
  `SplitItemToInventoryLocation` (`:1917`) splits half towards an explicit destination instead.
- `[DESIGN]` For `SplitItem`, an audit compares the source quantity before and after super: the copy into
  the player's cargo carries no split mark. Not measured in game.

---

## 4. `[Obsolete]` takes → Target* variants

Until 1.29: `TakeEntityToCargo` / `ToCargoEx` / `AsAttachment` / `AsAttachmentEx`. Since 1.30 they are `[Obsolete]` wrappers (digest E said `:1388-1430`; real block is `:1345-1386`).

```c
// [EXACT] exp\scripts\scripts\3_Game\Systems\Inventory\Inventory.c:1346
	[Obsolete("1.30: Use TakeEntityToTargetCargo instead")]
	bool TakeEntityToCargo(InventoryMode mode, notnull EntityAI item)
```

Same file: `TakeEntityToCargoEx` `[Obsolete]` `:1357`; `TakeEntityAsAttachmentEx` `[Obsolete]` `:1374` (attribute line is extra-indented in vanilla); `TakeEntityAsAttachment` `[Obsolete]` `:1382`.

Replacements: `TakeEntityToTargetCargo(mode, target, item)` `:1077`; `TakeEntityToTargetCargoEx(mode, cargo, item, row, col)` `:1084`; `TakeEntityAsTargetAttachmentEx(mode, target, item, slot)` `:1100`; `TakeEntityAsTargetAttachment(mode, target, item)` `:1142`. SP-184 identity-gate (`FindAttachment(slot) == item`) still applies.

---

## 5. Hand FSM guards

Until 1.29: `HandGuardCanMove` / `CanSwap` / `CanForceSwap` auto-passed `e.m_IsJuncture || e.m_IsRemote` (`stable-1.29\scripts\scripts\3_Game\Systems\Inventory\Hand_Guards.c:299,325,351`). Since 1.30 only `e.m_IsRemote`; else `LocationCanMoveEntity` / `CanSwapEntitiesEx` / `CanForceSwapEntitiesEx`.

```c
// [EXACT] exp\scripts\scripts\3_Game\Systems\Inventory\Hand_Guards.c:299
		bool result = e.m_IsRemote;
		if (result == false)
		{
			result = GameInventory.LocationCanMoveEntity(es.GetSrc(), es.GetDst());
		}
```

Same `m_IsRemote` test at `:325` and `:351`. New guard `HandGuardIsNotSurrendered` (`:405`) returns `!m_Player.IsSurrendered()` (`:412`). `[DESIGN]` Hand events on a surrendered player fail the FSM.

---

## 6. `GUIInventoryAttachmentsProps`, `TypeAttachmentGroupData`, `ItemBaseType`

```c
// [EXACT] exp\scripts\scripts\3_Game\Entities\TypeAttachmentGroupDataHolders.c:39
		m_PropsPath = "" + pathBase + " GUIInventoryAttachmentsProps";
		if (!g_Game.ConfigIsExisting(m_PropsPath) || m_AttachmentGroupMap != null)
			return;
```

Category reach is a 1.5 m dome, vertical leeway `-range/5` (`AttachmentCategoriesRow.c:764`, default `range = 1.5` → −0.3 m).

[EXACT][CLAIM-INV-CARGO-GROUPS-130] **One cargo grid per entity; a group with its own cargo is an
attachment in a fixed slot.** Read in the 1.30.164423 scripts, not measured in the game:

- An entity's own cargo is one grid: `CanDisplayCargo()` asks `GetInventory().GetCargo() != null`
  (`3_game/entities/entityai.c:1825-1828`), a single `CargoBase` per inventory
  (`3_game/systems/inventory/inventory.c:139`), and the config declares it once, as `class Cargo
  { itemsCargoSize[] = {w, h}; }`. A second group with cargo of its own is an attached item in a
  fixed slot: that item is a separate entity with its own `class Cargo` and its own `GetCargo()`.
  `CanDisplayAttachmentCargo(EntityAI attachment)` (`3_game/entities/entityai.c:1834-1837`) is asked
  per attachment (`5_mission/gui/inventorynew/inherited/containerwithcargoandattachments.c:151`),
  and an attachment whose inventory has cargo is drawn with a container of its own
  (`5_mission/gui/inventorynew/inherited/attachmentcategoriesrow.c:704-716`).
- The `selection` key of a `GUIInventoryAttachmentsProps` category is optional. Only
  `attachmentSlots` is required for the group to be valid
  (`3_game/entities/typeattachmentgroupdata.c:33-39`); `selection` is read when the key exists and
  left as `""` when it does not (`:46,53-54`).
- For each attachment icon the inventory panel asks whether the player can reach it:
  `in_vicinity_condition = IsCategoryReachable(m_Entity, GetCategoryIdentifier()) ||
  AttachmentsOutOfReach.IsAttachmentReachable(m_Entity, slotName, -1, UAMaxDistances.DEFAULT)`
  (`5_mission/gui/inventorynew/inherited/attachmentcategoriesrow.c:727`). `IsCategoryReachable`
  takes the category's `selection` name and, only when the entity has a memory point of that name,
  tests the player's position against a 1.5 m dome around it (1.5 m horizontally, from `-0.3 m` to
  `+1.5 m` vertically); with no such memory point it returns `true`, and it never asks whether the
  player is in a vehicle (`:764-786`). `IsAttachmentReachable` returns `false` while the player is
  in a vehicle (`4_world/systems/inventory/attachmentsoutofreach.c:7-13`); a walking player passes
  it only inside the range of the slot's own position (`:34-45`). The `||` means a `true` from
  `IsCategoryReachable` is enough on its own and `IsAttachmentReachable` is not asked.

So a category **without** `selection` has no memory point of that name, and `IsCategoryReachable`
returns `true` before any distance test: it is reachable from outside and also from a seat. A
category **with** `selection` is not shut to a seated player by that alone: `IsCategoryReachable`
never checks whether the player is in a vehicle, so a seated player is offered the category
whenever the player's position lies inside the dome around that memory point (a seat inside it
is), and whenever the entity has no memory point of that name (`IsCategoryReachable` returns
`true` at `:785`). Only when the memory point exists and the player's position lies outside its
dome does a seated player lose it: then `IsCategoryReachable` is false, and
`IsAttachmentReachable` refuses the seated player. A `selection` without a memory point of that
name in the model blocks nobody. This is a reading of the scripts, not a measurement in the game.

`ItemBaseType` (`typedef ItemBaseType Inventory_BaseType`, `ItemBaseType.c:1-4`) caches type config. Keys re-opened: `varWetMax` `:71`, `headSelectionsToHide` `:105-108`, `hideSelectionsByinventorySlot` `:111-113`, `quickBarBonus` `:115`, `itemModelLength` / `itemAttachOffset` `:86-92`, `temperaturePerQuantityWeight` `:117-119`, `EnvironmentWetnessIncrements` Soaking/Drying `:121-137`, `compatibleLocks` / `lockType` `:96-99`. Rebuilding slots `Slot_RB_LvL*` from `exp\scripts\scripts\config.cpp:2915` (`Slot_RB_LvL1_Log`, `stackMax = 15`).

---

## 7. Action system 1.30

### 7.1 `CanBeStarted`, `IsTargetInfoAction`, `SortActions`, `InitInfoData`

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\ActionBase.c:276
	//! Should we display additional info panel on ActionTargetsCursor
	bool IsTargetInfoAction()
	{
		return m_InfoData != null;
	}
```

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\ActionBase.c:287
	//! If for some reason we want a non-performable action (like pure info ones)
	bool CanBeStarted()
	{
		return true;
	}
```

`InitInfoData()` is the empty hook (`ActionBase.c:159-161`). Info-only construction: `ActionPartInfo.c:18-21` `override bool CanBeStarted() { return false; }`. Client does not `ActionStart` unless `CanBeStarted()` (`ActionManagerClient.c:333-334`).

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\ActionInput.c:464
	//! sorts in order: performable -> non-performable (usually info). Extend/override as needed
	protected void SortActions(array<ActionBase> allActions)
```

### 7.2 Line drift: `PerformAction` / `Can()` / `UA_AM_*`

Until 1.29: SKILL.md cited `PerformAction` `:756` inside `#ifdef BOT` `:754-760`, `PerformActionStart` `:762`, `ActionBase.Can` `:912`. Since 1.30:

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\ActionManagerClient.c:803
#ifdef BOT
	/// used for bots
	void PerformAction(int user_action_id, ActionTarget target, ItemBase item, Param extraData = NULL)
	{
		ActionStart(GetAction(user_action_id), target, item, extraData);
	}
#endif
	
	void PerformActionStart(ActionBase action, ActionTarget target, ItemBase item, Param extra_data = NULL)
```

SP `PerformActionStart` no-ops if pending/current (`:806-814`). `GetActionState()` returns `UA_AM_INIT` while pending (`:822-825`). `Can(PlayerBase, ActionTarget, ItemBase)` is at `ActionBase.c:968`. Using public `Can` not protected `ActionCondition` is still the rule.

```c
// [EXACT] exp\scripts\scripts\3_Game\constants.c:508
const int		UA_AM_INIT = 14;
const int		UA_AM_PENDING = 15;
const int		UA_AM_ACCEPTED = 16;
const int		UA_AM_REJECTED = 17;
```

Do not hardcode those integers (1.30 inserted `UA_AM_INIT`).

### 7.3 `ActionFillBottleBase` → `ActionObtainLiquidBase`

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\Continuous\ActionFillBottleBase.c:28
[Obsolete("1.30: replaced by class ActionObtainLiquidBase")]
class ActionFillBottleBase: ActionContinuousBase
```

`RegisterActions` inserts `ActionObtainLiquidBase` (`ActionConstructor.c:156`), not FillBottle. `Bottle_Base.c:364` `AddAction(ActionObtainLiquidBase)`. Fill CCT:

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\Continuous\ActionObtainLiquidBase.c:58
		m_ConditionItem 	= new CCINonRuined();
		m_ConditionTarget 	= new CCTLiquid(m_AllowedLiquidMask, UAMaxDistances.DEFAULT, UAMaxDistances.DEFAULT);
```

`[DESIGN]` `modded ActionFillBottleBase` never instantiates.

### 7.4 Animation overrides on `EntityAI`

`ActionOverrideData` is at `EntityAI.c:103-108`. Map:

```c
// [EXACT] exp\scripts\scripts\3_Game\Entities\EntityAI.c:117
	static ref map<typename, ref TActionAnimOverrideMap> m_EntityActionOverrides = new map<typename, ref TActionAnimOverrideMap>; 
```

`OverrideActionAnimation(typename action, int commandUID, int stanceMask = -1, int commandUIDProne = -1)` at `:4781`. `AnimatedActionBase.GetCommandOverride` looks up item type then **target object type** (`AnimatedActionBase.c:284-290`). Until 1.29 this lived on `ItemBase.m_ItemActionOverrides` — that name is gone.

### 7.5 CCT: `CCTLiquid`, `CCTCursorInherited`, head distance

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\TargetConditionsComponents\CCTLiquid.c:45
	void CCTLiquid(int allowedLiquidSource, float maximalTargetDistance = UAMaxDistances.DEFAULT, float maxVerticalReach = UAMaxDistances.DEFAULT, SurfaceDetectionType surfaceDetectionType = SurfaceDetectionType.Roadway, bool allowSeaLevelCursorFallback = false)
```

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\TargetConditionsComponents\CCTCursorInherited.c:28
				vector cursorHitPos = target.GetCursorHitPos();
				bool fromPlayerRoot = vector.DistanceSq(cursorHitPos, player.GetPosition()) <= m_MaximalActionDistanceSq;
				bool fromPlayerHead = vector.DistanceSq(cursorHitPos, MiscGameplayFunctions.GetPlayerHeadPosition(player)) <= m_MaximalActionDistanceSq;
```

`CCTCursor.c:35-36` also uses `GetPlayerHeadPosition`. Stance height, not Head bone (`MiscGameplayFunctions.c:778-786`). Since 1.30.164423 the last `CCTLiquid` parameter, `allowSeaLevelCursorFallback`, is kept for the signature only and has no effect (`CCTLiquid.c:40-44`; it was read at 1.30.164289 `CCTLiquid.c:111`); the camera-based cursor reconstruction is the subclass `CCTLiquidSyntheticCursor` (`cctliquidsyntheticcursor.c:12`).

### 7.6 New inputs in `exp\bin\bin\constants.xml`

```xml
// [EXACT] exp\bin\bin\constants.xml:90
		<input name="UAToggleHeadlight" loc="TOGGLE_LIGHT_HEAD" />
		<input name="UAToggleVehicleLights" loc="TOGGLE_LIGHT_HEAD" />
```

Also `:282-285` `UABuldLinkCamToTerrain` / `UABuldCopyTileCoord` / `UABuldMarkUnderground` / `UABuldRemoveUnderground`; `:308-311` `UAUICodeLockLeft/Right/Up/Down`. `UACarHorn` remains `:203`. `[DESIGN]` Vehicle lights bind `UAToggleVehicleLights`, not `UAToggleHeadlight`.

### 7.7 Recipes

Until 1.29, `m_ResultReplacesIngredient` + `TransferItemProperties` could overwrite health from `m_ResultInheritsHealth`. Since 1.30 5th arg is `transfer_health = false`. Signature: `MiscGameplayFunctions.c:271`.

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\Recipes\RecipeBase.c:353
						MiscGameplayFunctions.TransferItemProperties(ingr, res, true, true, false, false);
```

`GetRecipeClassName(int recipe_id)` is `PluginRecipesManager.c:84` (digest E said `:54`, a line inside the constructor at `:52`).

### 7.8 `ActionTargetsCursor.Update(bool fullUpdate = true)`

Until 1.29 the vanilla method is `Update()`. Since 1.30 it is `Update(bool fullUpdate = true)`. A 1.29 override does not compile on 1.30: `Overloaded function 'Update' not compatible` (DayZ-MCP PBO 12, `mcp_actioncursor.c(60)`, DayZDiag 1.30 Exp, 2026-10-09). Gate the override on the version define (see dayz-mod-workflow `dayz-1-30-mod-workflow.md`):

```c
#ifdef DAYZ_1_29
	override void Update()
	{
		super.Update();
#else
	override void Update(bool fullUpdate = true)
	{
		super.Update(fullUpdate);
#endif
		// shared body
	}
```

---

## 8. Engine / proto API (`1_Core`, `3_Game`)

### 8.1 Third person

Digest O cited `World.c:49-50` (`GetMoonIntensity` / `GetSunOrMoon`). Real API:

```c
// [EXACT] exp\scripts\scripts\3_Game\Global\World.c:177
	proto native ThirdPersonMode GetThirdPersonViewMode();
```

```c
// [EXACT] exp\scripts\scripts\3_Game\Global\World.c:291
	[Obsolete("1.30: replaced by World::GetThirdPersonViewMode returning current thrid person mode")]
	proto native bool Is3rdPersonDisabled();
```

```c
// [EXACT] exp\scripts\scripts\3_Game\Global\World.c:301
enum ThirdPersonMode
{
	DISABLED,
	ENABLED,
	VEHICLES_ONLY
```

`[DESIGN]` Compare to `ThirdPersonMode.ENABLED` (or `VEHICLES_ONLY`). Vanilla typo `thrid` is in the `[Obsolete]` string.

### 8.2 Weather noise — not deleted

Digest O claimed `GetNoiseReductionByWeather` was removed. Both methods exist. No-Ex is `[Obsolete]` → Ex; Ex is `[Obsolete]` "Kept for HUD and old mods" because AI damping is native AIParams. Vanilla still calls Ex (`SensesAIEvaluate.c:23`, class `NoiseAIEvaluate`).

```c
// [EXACT] exp\scripts\scripts\3_Game\Weather.c:407
	[Obsolete("1.30: AI noise dampening is now done natively via AIParams config parameters. Kept for HUD and old mods.")]
	float GetNoiseReductionByWeatherEx(notnull Object object)
```

```c
// [EXACT] exp\scripts\scripts\3_Game\Weather.c:454
	[Obsolete("Use Weather.GetNoiseReductionByWeatherEx instead!")]
	float GetNoiseReductionByWeather()
```

### 8.3 `vector.Cross`, `array.Slice`, `EnumFlagsToString`

Digest O cited `EnConvert.c:29-36` (`int.MAX`/`MIN`) and `EnScript.c:33-40` (`ClassName` docs). Real bodies:

**1.30.164200 stable removed `vector.Cross`.** The method below is in 1.30.164014 Exp and 1.30.164078 (`EnConvert.c:239-246`), and in no script file of 1.30.164200 (1.29 did not have it either). On 1.30.164200 a mod that calls `v.Cross(w)` has nothing to call: write the three lines of the body inline.

```c
// [EXACT] exp\scripts\scripts\1_Core\proto\EnConvert.c:239 (1.30.164014 and 1.30.164078 only)
	vector Cross(vector v)
	{
    	float x = value[1] * v[2] - value[2] * v[1];
    	float y = value[2] * v[0] - value[0] * v[2];
    	float z = value[0] * v[1] - value[1] * v[0];

    	return Vector(x, y, z);
	}
```

```c
// [EXACT] exp\scripts\scripts\1_Core\proto\EnScript.c:720
	array<T> Slice(int from, int to)
	{
	    array<T> result = new array<T>();
		for (int i = from; i <= to && i < Count(); ++i)
	        result.Insert(Get(i));

	    return result;
	}
```

`to` is inclusive. `typename.EnumFlagsToString` `EnConvert.c:593`; `Enum.EnumFlagsToString` `:683` forwards.

### 8.4 `DoOnce`, `IsFirstRenderFrame`, `DisableSimulation`

```c
// [EXACT] exp\scripts\scripts\3_Game\DoOnce.c:1
class DoOnce
{
    protected static ref map<string, bool> m_Done;
```

`DoOnce.Run(string key, Class target, string fnName, Param params = null)` (`:12`) calls `g_Game.GameScript.CallFunctionParams` once per key (`:21-27`).

```c
// [EXACT] exp\scripts\scripts\3_Game\dayzplayer.c:1186
	//! Returns true if this is the first tick of the render frame.
	//! If the client FPS is below 30fps, the player could tick multiple times in one render frame, some systems don't 
	//! need to be processed on the client again if it has no visible effect to the screen or server simulation.
	proto native bool IsFirstRenderFrame();
```

```c
// [EXACT] exp\scripts\scripts\3_Game\Entities\Entity.c:3
	proto native void DisableSimulation(bool disable);

	//! Returns whether simulation is disabled
	proto native bool GetIsSimulationDisabled();
```

---

## What breaks for a 1.29 mod

1. `override OnCEUpdate` — obsolete; CE work may never run → `OnCEIterate`.
2. `modded DayZPlayerInventory.ProcessInputData` — not called in retail, and on 1.30.164200 `modded class DayZPlayerInventory` does not compile at all (§3.2). To observe completed item moves, hook `ItemBase.EEItemLocationChanged`; a replacement for intercepting or rejecting inventory commands is not established.
3. `TakeEntityToCargo*` / `TakeEntityAsAttachment*` — obsolete → Target*.
4. `ActionFillBottleBase` — obsolete and **absent** from `RegisterActions` → `ActionObtainLiquidBase`.
5. `ItemBase.m_ItemActionOverrides` — compile error → `EntityAI.OverrideActionAnimation`.
6. `World.Is3rdPersonDisabled()` — obsolete; `VEHICLES_ONLY` is not a bool.
7. Hardcoded `UA_AM_*` ints — `UA_AM_INIT=14` shifted later values.
8. Hand takes on surrendered players — `HandGuardIsNotSurrendered` rejects.
9. `GetNoiseReductionByWeather()` — still compiles (obsolete). AI damping is native; HUD uses `GetNoiseReductionByWeatherEx(object)`.
10. `GAME_STORAGE_VERSION` 142 → 144. Recipe replace no longer copies ingredient health. Drink/fill CCT is `CCTLiquid`, not `CCTWaterSurfaceEx`.
11. `override void Update()` on `ActionTargetsCursor` — compile error; 1.30 takes `Update(bool fullUpdate = true)`.

## Migration checklist

- [ ] `OnCEIterate(currentTime, elapsedTime)` + `super`. Inventory: Validate + Execute* (not `ProcessInputData`).
- [ ] Target* takes. `AddAction(ActionObtainLiquidBase)`. `EntityAI.OverrideActionAnimation` (item and target).
- [ ] Info actions: `InitInfoData` + `CanBeStarted()==false`. `new CCTLiquid(mask, ...)`. `GetPlayerHeadPosition`.
- [ ] `GetThirdPersonViewMode() == ThirdPersonMode.ENABLED`. Weather HUD: `GetNoiseReductionByWeatherEx(object)`.
- [ ] No `vector.Cross` on 1.30.164200 (inline it). `array.Slice` / `EnumFlagsToString`. Client catch-up: `IsFirstRenderFrame()`. Storage `144`.
- [ ] Recipes with `m_ResultReplacesIngredient`: set `m_ResultInheritsHealth`. Bind `UAToggleVehicleLights` / `UAUICodeLock*`. Never hardcode `UA_AM_*`.
