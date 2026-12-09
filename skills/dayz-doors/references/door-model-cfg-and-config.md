# Door model.cfg and config.cpp contract

## Contents

- [Evidence convention](#evidence-convention)
- [Name flow](#name-flow)
- [model.cfg contract](#modelcfg-contract)
- [config.cpp contract](#configcpp-contract)
- [DamageSystem contract](#damagesystem-contract)
- [Verified mappings](#verified-mappings)
- [Unverified or conflicting details](#unverified-or-conflicting-details)
- [Door open conditions and locks (DayZ 1.30)](#door-open-conditions-and-locks-dayz-130)
- [Sources](#sources)

## Evidence convention

- **Verified** means the class/property appears in one of the example files of novoGOD's door tutorial *Doors_Buttons_Lesson*, or the stated behavior is explicitly taught by one of its four texts. The tutorial carries no license, so the Pack does not ship it: citations name its files by path and line, for example **Doors_Buttons_Lesson/Door/Simple_Door.cfg:1-14**.
- A leading **?** means the supplied files do not independently confirm the claim, or the sources conflict.
- [worked-examples.md](worked-examples.md) describes the three examples in tables; neither page copies their code. This document describes the contract without silently normalizing those examples.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Facts attributed to it are `source_verified` — read from its files, not run in game.

## Name flow

Normal mapping:

**P3D View Geometry interaction selection -> model.cfg source -> config.cpp class Doors component**

Moving geometry mapping:

**P3D moving named selection -> CfgSkeletons bone -> CfgModels animation selection**

The two chains can share a name (**door1**) or diverge (**selection = "door1"**, **source = "door1_open"**). See **WELCOME TO novoGODS Shit Door Tutorial.txt:17-22** and **Doors_Buttons_Lesson/Door_w_Button/Door_w_Button.cfg:27-38**.

## model.cfg contract

### CfgSkeletons

The tutorial's files spell the root class **cfgSkeletons**; the tutorial/common convention calls it **CfgSkeletons**. Preserve the working syntax when following an example.

| Class/property | Contract | Verification |
|---|---|---|
| **class CfgSkeletons / cfgSkeletons** | Root skeleton declaration. | Simple **Doors_Buttons_Lesson/Door/Simple_Door.cfg:1-14**; button **:1-12**; expert **:1-14**. |
| Custom skeleton class | Referenced by the model's **skeletonName**. | **Simple_DoorSkeleton** at Simple **:3-13**; equivalents in other CFGs. |
| **skeletonInherit** | Parent skeleton; all examples use **""**. | Simple **:5**; button **:5**; expert **:5**. |
| **isDiscrete** | All three real examples use **0**. | Simple **:6**; button **:6**; expert **:6**. |
| **SkeletonBones[]** | Flat (child,parent) string pairs. | Simple **:7-12**; button **:7-10**; expert **:7-12**. |
| Parent **""** | Bone follows no animated parent. | Fundamentals **:11-14**; real **door1** roots and expert **lever**. |
| Parent bone name | Child follows that parent's transform. | Simple **handle,door1** at **:10-11**; expert **:9-11**. |

Prefer a model-unique skeleton name derived from the P3D basename, such as **<p3dname>_skeleton**. Real files use **Simple_DoorSkeleton**, **Door_w_ButtonSkeleton**, and **Expert_ModeSkeleton**; separator/suffix spelling is a convention, not proven as an engine requirement.

? The fundamentals tutorial says duplicate skeleton names can cause server crashes (**WELCOME TO novoGODS Shit Door Tutorial.txt:11**), but the supplied files cannot reproduce that outcome. Treat uniqueness as a preventive convention.

### CfgModels and class Animations

| Class/property | Contract | Verification |
|---|---|---|
| **class CfgModels** | Root model declaration. | Simple **Doors_Buttons_Lesson/Door/Simple_Door.cfg:15-55**; button **:13-41**; expert **:15-67**. |
| **class Default** | Empty base with sections and skeleton fields. | Simple **:17-22**; button **:15-20**; expert **:17-22**. |
| **sections[]** | Named material sections; empty here. | Simple **:19,26**; button **:17,24**; expert **:19,26**. |
| **sectionsInherit** | Inherited sections; empty here. | Simple **:20**; button **:18**; expert **:20**. |
| **skeletonName** | Exact custom skeleton class name. | Simple **:25**; button **:23**; expert **:25**. |
| Model class | Matches P3D basename in all examples. | **Simple_Door :23**; **Door_w_Button :21**; **Expert_Mode :23**. |
| **class Animations** | One class per animated selection, not per source. | Simple **:27-53**; expert has three at **:27-65**. |
| **type = "rotation"** | Rotates the named selection. | Every real animation class. |
| **selection** | Moving named selection in the LODs where it exists. | Fundamentals **:17**; Simple **:32,44**. |
| **source** | Controller/interaction name; may differ from selection. | Fundamentals **:18**; button **:30-32**; expert **:32-33,44-45,56-57**. |
| **axis** | Named Memory LOD axis selection. | Simple **:34,46**; button **:32**; expert **:34,46,58**. |
| **memory = 1** | All real rotations use Memory axes. | Simple **:35,47**; button **:33**; expert **:35,47,59**. |
| **minValue** | Source phase where motion starts. | Simple door **0.15 :36**; handle **0 :48**. |
| **maxValue** | Source phase where angle1 is reached. | Simple handle **0.15 :49**; expert lever **0.5 :61**. |
| **angle0** | Rotation at minValue; all examples use **0**. | Simple **:38,50**; button **:36**; expert **:38,50,62**. |
| **angle1** | Rotation at maxValue; sign sets direction in these files. | Simple **1.9/-1.4 :39,51**; expert **1.9/-1.7/-0.88 :39,51,63**. |

**Verified: `angle0/angle1` are in RADIANS.** BI Model Config wiki: angle values are specified in radians (= degrees x pi/180); a bare number is radians, or write `"rad 90"` to give degrees. Independently confirmed in the user's `dayz-animation-pipeline/references/config-driven-animation.md:40`. The tutorial's values fit: Simple Door `angle1 = 1.9` rad ~= 109 deg of swing. (Verified 2026-07-14 vs BI wiki + local skill.)

### Source aggregation

A single source can drive several animation classes:

- Simple Door: **Door1** and **handle** both use **source = "door1"** (**Doors_Buttons_Lesson/Door/Simple_Door.cfg:29-52**).
- Button: only **Door1** animates, using **source = "door1_open"** (**Doors_Buttons_Lesson/Door_w_Button/Door_w_Button.cfg:27-38**).
- Expert: **Door1**, **Handle**, and **Lever** all use **source = "door1_open"** (**Doors_Buttons_Lesson/Expert_Mode/Expert_Mode.cfg:29-64**).

The button is absent from its skeleton because it does not animate (**Door_w_Button Readme.txt:65**).

## config.cpp contract

### Outer classes and object declaration

| Class/property | Contract | Verification |
|---|---|---|
| **class CfgPatches** | Addon patch root. | Every real **config.cpp:1-7**. |
| Patch subclass | Example-specific patch name. | Each real **config.cpp:3**. |
| **requiredAddons[] = {"DZ_Data"}** | Required in all working examples. | Every real **config.cpp:5**; fundamentals **:101-107,228**. |
| **class CfgVehicles** | Entity declaration root. | Every real **config.cpp:9**. |
| **class HouseNoDestruct;** | Base forward declaration. | Every real **config.cpp:11**. |
| **class land_*: HouseNoDestruct** | Entity class pattern used here. | Every real **config.cpp:12**. |
| **scope** | All real examples use **scope = 1**. | Every real **config.cpp:14**. |
| **model** | Addon-relative P3D path. | Every real **config.cpp:15**. |
| **class Doors** | Door subsystem under the entity. | Every real **config.cpp:16**. |

**Verified: `scope` = 0 private / 1 protected / 2 public.** BI CfgVehicles Config Reference. In DayZ practice, 1 = protected (placed via Terrain Builder, inherited, or created by script, but not exposed in public lists/tools that filter by scope 2: vanilla's own `LargeTentClutterCutter` is created from script with `CreateObjectEx`, `4_world/entities/itembase/tentbase/largetent.c:140`) and 2 = exposed in those public lists/tools (user's `dayz-enforce-script-reference/references/config-cpp.md:123`). The tutorial's buildings ship `scope = 1`, matching its intent — but `scope = 2` on a building is not an error, and it is what puts the class in the editor and tool lists. Counting the `scope =` assignments of a shipped map mod, PBO by PBO: 25/25 in `mooncomplex`, 12/12 in `mooncrash`, 2/2 in `moonpartments`, 97/97 in `moonprops` and 41/41 in `moonrooms` are `2`; only the 18 Terrain-Builder road pieces of `moonmud` are `1`. Both values load in the same shipped mod; `2` additionally exposes the class in public lists, which is why `dayz-model-pipeline/references/config-and-packing.md` already writes `scope = 2` in its building example. The tutorial ships 1; a hand-made mod that wants the class listable ships 2; neither breaks the other. (Verified 2026-07-14; counter-count 2026-12-08.) (Moon: moonrooms/config.cpp:24-26, moonmud/config.cpp:23-26)

### The same class declared twice: config decides creation, script decides behaviour

`config.cpp` and a script file can declare the same class name with different parents, and each takes effect on its own layer: the config says `class land_portalgate: HouseNoDestruct { scope = 2; displayName = "…"; model = "…"; class AnimationSources { … }; };`, while the script says `class land_portalgate extends House`. The config is what makes the engine create the object and give it its model and animation sources; the script base decides the behaviour — constructor, destructor, `Timer`, `SetAnimationPhase`. A script base that differs from the config parent is legal, and for code the script one wins. NOT verified: which CE category / `IsBuilding` answer the finished object has when the two disagree (`HouseNoDestruct` in config, `House` in script) — test it before relying on either for CE filters or loot lists (Moon: moonsdc/config.cpp:50-66, moonsdc/scripts/4_World/MoonPortalGate.c:1).

### Per-door entry

| Property | Contract in supplied examples | Verification |
|---|---|---|
| Doors subclass | Same name as the model.cfg **source** and **component** in every supplied example; keep them equal. Which name the engine compares is not measured. | Simple **Doors_Buttons_Lesson/Door/config.cpp:18-21**; button **Doors_Buttons_Lesson/Door_w_Button/config.cpp:18-21**. |
| **displayName** | Player-facing door/controller label. | Simple/button/expert main **:20**; expert secondary **:33**. |
| **component** | Names the door's interaction selection; the engine resolves the door from the View Geometry component that was hit (`3_game/entities/building.c:27-28`). In every supplied example it equals the model.cfg **source** name. | Simple **:21**; button **:21**; expert **:21,34**. |
| **soundPos** | Memory point where door sound originates. | Simple **:22**; button **:22**; expert main **:22**; real Expert Lever omits it. |
| **animPeriod** | Duration in seconds per tutorial. | Simple **1.3 :23**; button/expert main **1.0**; expert secondary **0.50 :35**. |
| **initPhase** | All real entries use **0.0**. | Simple **:24**; button **:24**; expert **:24,36**. |
| **initOpened** | World-spawn behavior per tutorial. | Simple/button **0.0**; expert **0.5/0.0 :25,37**. |
| **soundOpen** | Opening sound name. | Full door entries Simple/button/expert **:26**. |
| **soundClose** | Closing sound name. | Full door entries Simple/button/expert **:27**. |
| **soundLocked** | Locked/rattle sound. | Full door entries Simple/button/expert **:28**. |
| **soundOpenABit** | Partial-opening sound. | Full door entries Simple/button/expert **:29**. |
| **relatedInventorySlots[]** (since 1.30) | Names of inventory slots tied to this door (locks). Parsed into `AdditionalDoorInfo.m_RelatedInventorySlotNames`. Absent from the tutorial's examples. | `exp/scripts/scripts/3_Game/Entities/AdditionalDoorsInfo.c:23-26`. **[UNVERIFIED]** no extracted vanilla `config.cpp` **class Doors** entry in this dump actually sets the property. |
| **lockCompatibilityBitMask** (since 1.30) | Integer already in bitwise form. If omitted, script default is `1 << EBuildingLockType.LOCKPICK`. | `exp/scripts/scripts/3_Game/Entities/AdditionalDoorsInfo.c:29-32`, `exp/scripts/scripts/3_Game/Enums/EBuildingLockTypes.c:7-16`. |
| **interactPositionPoint** / **interactDirPoint** (since 1.30) | Memory point names for one-sided open/close. Config keys are these two strings; members are `m_InteractLimitingPositionPoint` / `m_InteractLimitingDirPoint`. | `exp/scripts/scripts/3_Game/Entities/AdditionalDoorsInfo.c:34-38`, `exp/scripts/scripts/4_World/Entities/Game/Super/Building.c:453-460`. |
| **doorConstructionPart** / **doorConstructionPhysicsSource** (since 1.30) | Rebuildable-house door: construction part name and AnimationSource that toggles door physics. | `exp/scripts/scripts/3_Game/Entities/AdditionalDoorsInfo.c:40-44`, `exp/scripts/scripts/4_World/Classes/Rebuilding/Rebuilding.c:439-463`. |

Tutorial sound list: **DZ\sounds\hpp\config.cpp** (**WELCOME TO novoGODS Shit Door Tutorial.txt:255-256**). Verify a sound there before adding it.

**Verified: `initPhase` is the initial animation phase value (0..1) at spawn, NOT a start delay.** BI Doors_on_buildings wiki ("initial value for the animation"). The tutorial's "time it takes to start" phrasing is WRONG; real files use `0.0` = spawn closed. (Verified 2026-07-14 vs BI wiki.)

**Verified: `initOpened` is a spawn probability.** BI Doors_on_buildings wiki: when `rand < initOpened` the door spawns opened, so `0` never spawns open and `0.5` spawns open ~half the time. The tutorial's description is correct. (Verified 2026-07-14 vs BI wiki.)

### One source to one Doors entry

Preferred starting rule: create one **class Doors** subclass per unique **source**, with **component** equal to that source. Animated selections sharing the source do not get separate normal door entries. Simple and Button follow this.

? Expert contradicts a universal rule: its model has only **source = "door1_open"** (**Doors_Buttons_Lesson/Expert_Mode/Expert_Mode.cfg:33,45,57**), but config declares **Door1_Open** and **Lever**, both with **component = "door1_open"** (**Doors_Buttons_Lesson/Expert_Mode/config.cpp:18-38**). Ask before copying the second entry.

## DamageSystem contract

| Class/property | Role in supplied examples | Verification |
|---|---|---|
| **class DamageSystem** | Root damage definition. | Simple/button **config.cpp:32-84**; expert **:40-92**. |
| **GlobalHealth > Health** | Global **hitpoints = 1000**. | Simple/button **:34-40**; expert **:42-48**. |
| **GlobalArmor** | Projectile/Melee Health, Blood, Shock damage all **0**. | Simple/button **:41-55**; expert **:49-63**. |
| **DamageZones** | Per-component zones. | Simple/button **:56-83**; expert **:64-91**. |
| Zone **class Door1** | Zone name used in all examples. | Simple/button **:58**; expert **:66**. |
| Zone **class Health** | **hitpoints = 1000**, **transferToGlobalCoef = 0**. | Simple/button **:60-64**; expert **:68-72**. |
| **componentNames[]** | Moving geometry **{"door1"}**, even when source is **door1_open**. | Simple/button **:65**; expert **:73**. |
| **fatalInjuryCoef** | **-1** in every zone. | Simple/button **:66**; expert **:74**. |
| **class ArmorType** | Projectile Health **2**; Melee Health **2.5**; Blood/Shock **0**. | Simple/button **:67-81**; expert **:75-89**. |

Do not replace **DamageZones.componentNames[]** automatically with the Doors component: Button and Expert prove the two can differ.

## Verified mappings

| Pattern | Bones | Animation selections | Unique source(s) | Real Doors component(s) |
|---|---|---|---|---|
| Simple Door | door1 -> ""; handle -> door1 | door1, handle | door1 | door1 |
| Door with Button | door1 -> "" | door1 | door1_open | door1_open |
| Expert Mode | door1 -> ""; handle -> door1; lever -> "" | door1, handle, lever | door1_open | door1_open twice |

## Unverified or conflicting details

Resolved 2026-07-14 (details in the per-property sections above): `angle0/angle1` = radians, `initPhase` = initial phase not a delay, `initOpened` = spawn probability, `scope` 0/1/2 = private/protected/public. All confirmed against the BI wiki + the user's verified skills.

Remaining:

- ? Duplicate skeleton names causing a server crash: tutorial warning, not independently reproduced. Treat skeleton-name uniqueness as a cheap preventive convention.
- Counter-example from a shipped mod (measured, not a ?): five published door models share ONE skeleton name. The four `keycard_door*.p3d` and `button_door.p3d` declared at `moonrooms/config.cpp` each carry `Skeleton_keycard_door` inside the ODOL — read from the binary, since no `model.cfg` ships beside those models — while the other door models of the same PBO name theirs after the file (`Skeleton_mrs1`, `Skeleton_seg14`, …). The mod ships and those doors animate, so the duplicate-skeleton crash was not reproduced here either. Keep uniqueness as the cheap convention, but do not treat a shared name as the cause of a door bug before ruling out `component` / `axis` / `action` mismatches (Moon: moonrooms/config.cpp:846-917, :1022-1043).
- Conflict (resolved by authority, not a ?): the one-source/one-Doors rule is contradicted by Expert -- two Doors entries share component `door1_open`. A real quirk of the tutorial's example.
- Conflict (resolved by authority): Expert prose has `soundOpen = "switchOpen"` / `soundClose = "switchClose"`, but the tutorial's real `Doors_Buttons_Lesson/Expert_Mode/config.cpp:31-38` omits both. The real file wins.
- ? (1.30.164014) No extracted vanilla `config.cpp` **class Doors** child in this dump sets `relatedInventorySlots[]`, `lockCompatibilityBitMask`, `interactPositionPoint`, or `doorConstructionPart`. The parser and script consumers are verified; a copy-paste vanilla Doors block with those keys is **[UNVERIFIED]**. Fence uses entity-level `attachments[] = {..., "Att_CombinationLock", "Att_CodeLock", ...}` (`exp/gear_camping/DZ/gear/camping/config.cpp:2683`) rather than per-door `relatedInventorySlots[]`.

## Door open conditions and locks (DayZ 1.30)

(until 1.29: `Building.CanDoorBeOpened(int doorIndex, bool checkIfLocked = false)` was the only script signature, and vanilla `ActionOpenDoors` called it directly — `stable-1.29/scripts/scripts/4_World/Classes/UserActionsComponent/Actions/Interact/ActionOpenDoors.c:45,63`. `GetLockCompatibilityType` always returned `1 << EBuildingLockType.LOCKPICK`.)

(since 1.30: both signatures exist. The `int` form is a wrapper that builds `DoorManipulationParams` and does **not** set `m_Caller`. Vanilla Open uses the params form plus a directional check.)

```c
// [EXACT] exp/scripts/scripts/3_Game/Entities/Building.c:5
class DoorManipulationParams
{
	int m_DoorIndex;
	bool m_CheckIfLocked;
	Object m_Caller;
}
```

```c
// [EXACT] exp/scripts/scripts/3_Game/Entities/Building.c:141
	bool CanDoorBeOpened(notnull DoorManipulationParams params)
	{
		if (IsDoorOpen(params.m_DoorIndex))
			return false;

		if (params.m_CheckIfLocked)
		{
			if (IsDoorLocked(params.m_DoorIndex))
				return false;
		}
		else
		{
			if (!IsDoorLocked(params.m_DoorIndex))
				return false;
		}

		return true;
	}
```

```c
// [EXACT] exp/scripts/scripts/3_Game/Entities/Building.c:160
	bool CanDoorBeOpened(int doorIndex, bool checkIfLocked = false)
	{
		DoorManipulationParams doorParams = new DoorManipulationParams();
		doorParams.m_DoorIndex = doorIndex;
		doorParams.m_CheckIfLocked = checkIfLocked;

		return CanDoorBeOpened(doorParams);
	}
```

`ActionOpenDoors` (1.30) fills `m_DoorIndex`, `m_CheckIfLocked`, `m_Caller`, and requires `DoorsDirectionalCheck` before Open:

```c
// [EXACT] exp/scripts/scripts/4_World/Classes/UserActionsComponent/Actions/Interact/ActionOpenDoors.c:36
		BuildingBase building;
		if (Class.CastTo(building, target.GetObject()))
		{
			DoorManipulationParams doorParams = new DoorManipulationParams();
			doorParams.m_DoorIndex = building.GetDoorIndex(target.GetComponentIndex());
			if (doorParams.m_DoorIndex != -1)
			{
				if (!IsInReach(player, target, UAMaxDistances.DEFAULT)) 
					return false;
				
				if (!building.DoorsDirectionalCheck(player,target.GetComponentIndex()))
					return false;
				
				doorParams.m_CheckIfLocked = CheckIfDoorIsLocked();
				doorParams.m_Caller = player;

				return building.CanDoorBeOpened(doorParams);
			}
		}
```

`BuildingBase` then rejects Open when a related `DigitalCodeLock` or `CombinationLock` is locked:

```c
// [EXACT] exp/scripts/scripts/4_World/Entities/Game/Super/Building.c:430
		int doorIndex = params.m_DoorIndex;
		AdditionalDoorInfo doorInfo = GetDoorInfo(doorIndex);
		if (doorInfo && doorInfo.m_RelatedInventorySlotNames)
		{
			foreach(string relatedSlotName: doorInfo.m_RelatedInventorySlotNames)
			{
				EntityAI slotEntity = FindAttachmentBySlotName(relatedSlotName);
				if (!slotEntity)
					continue;
				
				DigitalCodeLock codeLock;
				if (Class.CastTo(codeLock, slotEntity) && codeLock.IsLocked())
					return false;
				
				CombinationLock combinationLock;
				if (Class.CastTo(combinationLock, slotEntity) && combinationLock.IsLocked())
					return false;
			}
		}
		
		return true;
```

Directional check (missing/empty memory points pass — the helper returns true):

```c
// [EXACT] exp/scripts/scripts/4_World/Entities/Game/Super/Building.c:453
	//! checks against player relative to defined door direction, some doors can only be operated from one side
	bool DoorsDirectionalCheck(PlayerBase player, int componentIdx)
	{
		string memPointPos = GetDoorInfo(GetDoorIndex(componentIdx)).m_InteractLimitingPositionPoint;
		string memPointDir = GetDoorInfo(GetDoorIndex(componentIdx)).m_InteractLimitingDirPoint;
		
		return MiscGameplayFunctions.MemPointDirectionalCheck(player, this, memPointPos, memPointDir);
	}
```

```c
// [EXACT] exp/scripts/scripts/4_World/Static/MiscGameplayFunctions.c:944
	static bool MemPointDirectionalCheck(PlayerBase player, EntityAI targetEnt, string memPointStartName, string memPointEndName, float toleranceAngle = Math.PI_HALF)
	{
		if (player && targetEnt && memPointEndName != "" && targetEnt.MemoryPointExists(memPointEndName) && memPointStartName != "" && targetEnt.MemoryPointExists(memPointStartName))
		{
			vector memPointEndPos = targetEnt.ModelToWorld(targetEnt.GetMemoryPointPos(memPointEndName));
			vector memPointStartPos = targetEnt.ModelToWorld(targetEnt.GetMemoryPointPos(memPointStartName));
			vector playerPosition = player.GetPosition();
			vector playerHeadPos = MiscGameplayFunctions.GetPlayerHeadPosition(player);
			vector playerDir = vector.Direction(playerHeadPos, memPointStartPos);
			playerDir.Normalize();
			vector memDir = vector.Direction(memPointStartPos, memPointEndPos);
			memDir.Normalize();
```

If that `if` fails (empty names or missing Memory points), the function returns `true` (`MiscGameplayFunctions.c:969`).

### `EBuildingLockType` (not attachment locks)

```c
// [EXACT] exp/scripts/scripts/3_Game/Enums/EBuildingLockTypes.c:7
enum EBuildingLockType
{
	NONE = 0, //unlockable only via script
	LOCKPICK,
	SHIP_CONTAINER_0,
	SHIP_CONTAINER_1,
	SHIP_CONTAINER_2,
	SHIP_CONTAINER_3,
	SHIP_CONTAINER_4
}
```

**[DESIGN]** Combination locks and code locks are `IsExternalLockType()` inventory items (`DigitalCodeLock` / `CombinationLock` override, `CodeLock.c:567`, `CombinationLock.c:779`), not extra `EBuildingLockType` values. Digest J's `COMBINATION_LOCK = 2` / `CODE_LOCK = 4` is false against this file.

`GetLockCompatibilityType` now returns `GetDoorInfo(doorIdx).m_LockCompatibilityBitMask` (`Building.c:193-196`). `ActionLockDoors` / `ActionUnlockDoors` still use that mask against `tool.GetKeyCompatibilityType()`, but they return false first if any related slot already holds an `IsExternalLockType()` item (`ActionLockDoors.c:40-57`).

**A door that opens only by script: return 0 from that getter** (source_verified). `override int GetLockCompatibilityType(int doorIdx) { return 0; }` leaves no compatible lock type, so `ActionLockDoors` / `ActionUnlockDoors` can never match — on a building door that would otherwise always accept a lockpick, because a config without `lockCompatibilityBitMask` falls back to `1 << EBuildingLockType.LOCKPICK` (see the table above). It is the same state `EBuildingLockType.NONE = 0` describes as "unlockable only via script". The door itself stays the engine's own: unlock is `UnlockDoor(0, false); OpenDoor(0);`, relock is `LockDoor(0, true)`, and anything that has to show the state reads `IsDoorLocked(0)` (Moon: moonsdc/scripts/4_World/MoonKeycardDoor.c:86-89, :109-127).

Native engine locks are unchanged: `LockDoor`, `UnlockDoor`, `IsDoorLocked` (`Building.c:54-70`).

## Sources

novoGOD's tutorial *Doors_Buttons_Lesson* (files dated 2025-04-23; no license, not shipped with the Pack). Texts read in full:

- **WELCOME TO novoGODS Shit Door Tutorial.txt**
- **Simple_Door Readme.txt**
- **Door_w_Button Readme.txt**
- **Welcome to novoGODs Expert_Mode Door mod.txt**

Example files:

- **Doors_Buttons_Lesson/Door/Simple_Door.cfg** and **Doors_Buttons_Lesson/Door/config.cpp**
- **Doors_Buttons_Lesson/Door_w_Button/Door_w_Button.cfg** and **Doors_Buttons_Lesson/Door_w_Button/config.cpp**
- **Doors_Buttons_Lesson/Expert_Mode/Expert_Mode.cfg** and **Doors_Buttons_Lesson/Expert_Mode/config.cpp**

Official references cited by tutorials, not fetched during authoring:

- https://community.bistudio.com/wiki/DayZ:Doors_on_buildings
- https://github.com/BohemiaInteractive/DayZ-Samples
- https://community.bistudio.com/wiki/LOD
