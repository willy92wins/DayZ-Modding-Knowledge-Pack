---
name: dayz-motorbikes
description: >
  Author, import, configure and debug single-track vehicles (motorbikes /
  motorcycles) in DayZ 1.30 (stable build 1.30.164200). Covers MotorbikeScript,
  simulation = "motorbike", 2-wheel physics (Wheels block without Axles, Brakes
  split Front/Rear, lean/steering/tipover), kickstand, kickstart actions,
  dedicated 3rd person camera (ID 32), and the DayZ 1.30 modular vehicle refactor
  (VehicleLightsComponent, VehicleHornComponent, VehicleVFXComponent). Use when
  creating a new motorbike, porting two-wheel assets (Jawa, dirt bikes, scooters),
  migrating existing vehicle mods from 1.29 to 1.30, or fixing get-in/fall-over bugs.
  Do NOT use for 4-wheel cars, trucks or quads (see dayz-vehicles), aircraft
  (see dayz-aviation), raw 3D mesh processing (see dayz-model-pipeline), or
  custom player animation authoring (see dayz-animation-pipeline).
---

# DayZ Motorbikes (Single-Track Vehicles) & 1.30 Vehicle Refactor

> **Preflight: one seat (added 2026-11-18, LFH2R and LFDucati).** On DayZ 1.30.164393 Experimental or later, a bike whose `class Crew` has only `Driver` kills the client on its first frame on the bike when the player gets on from one of the two sides. Two overrides in the script class fix it and only one of them compiles on stable 1.30.164289: §One-seat motorbikes, before writing the script class.

> **Preflight: rider posture (added 2026-09-28, LFDucati T99; B1 measured on the same day) [EXACT except where marked].** Chosen solely by `GetAnimInstance()` -> `SetVehicleType` (`exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\Interact\ActionGetInTransport.c:104-107`) -> fixed state and column in `Vehicles.agf` (five nodes require literal `VehicleType == 10 || VehicleType == 11`: `:1429, 1474, 1529, 1570, 2806`). Neither the model nor the config moves the hands: they are fixed by the handlebar pose clip, and there is no foot IK. GP clip-ons with MOTO1/MOTO2 leave the hands ~40 cm above: custom clips are required. Survivor Animations MOTORCYCLE (16) = car driver body (Offroad Hatchback) with IK hands, 1.29 format graph (crashes 1.30). Corrects `references/rider-animation.md:77`: 1.29 graphs are TEXT (`$AnimGraph 7`), not binary. Approach without touching the graph: registered child `.asi` + `SetAnimationInstanceByName`, like surrendering (`PlayerBase.c:2092-2093`, `DayZPlayerCfgBase.c:1543-1548`): **works with the motorbike stopped** on dedicated server and local client (measured 2026-09-28, LFDucati B1, LL-530), **and stopped and moving with custom clips** (LFRider on the H2R, same day, LL-533..535): a DayZATool (`ANIMSET5`) clip put the stopped rider within 0.4 mm of its FK in those runs (later first-person probe runs saw the stopped head move by several cm between runs and looks: `dayz-test-ingame` `references/session-findings.md`, "H2R import (2026-10)"); steering clips are distributed across ±45° of REAL wheel angle on all motorbikes (`Vehicles.agf:50`, `:1466`), not at the limit of each one; transitions are exported as full whole-body posture (as additive differences they collapse the skeleton). With observers and in edge cases, untested. Common mod and toolchain: LFRider (not published). Recipe, pitfalls, and the pose in four pieces: `references/rider-animation.md` §Per-bike pose. Detail: LFDucati research notes (not published).

DayZ 1.30 (stable since 2026-10-15; this skill was written on Experimental build 1.30.164014 and re-checked on stable build 1.30.164200) introduces full native engine support for single-track vehicles via the engine simulation type `simulation = "motorbike"` (`exp\bin\bin\config.cpp:1059`, in-game `bin\config.cpp`). At the class architecture level, `class Motorbike: Transport` is a direct sibling of `Car` and `Boat` in native C++ (`exp\scripts\scripts\3_Game\Vehicles\Motorbike.c:30`, in-game `scripts\3_Game\Vehicles\Motorbike.c`), not a child of `Car`. In the game script layer, `MotorbikeScript` inherits directly from `Motorbike` (`exp\scripts\scripts\4_World\Entities\Vehicles\MotorbikeScript.c:53`, in-game `scripts\4_World\Entities\Vehicles\MotorbikeScript.c`), NOT from `CarScript`.

## Three-Layer Inheritance Hierarchy
1. **Engine Config Layer (`bin\config.cpp`)**:
   `Transport` -> `Motorbike` (`exp\bin\bin\config.cpp:1054-1059`, with `simulation = "motorbike"`).
2. **3_Game Script Layer (`scripts\3_Game\Vehicles\`)**:
   - `TransportType` -> `MotorbikeType` (`exp\scripts\scripts\3_Game\Vehicles\Motorbike.c:16-18`).
   - `TransportOwnerState` -> `MotorbikeOwnerState` (`Motorbike.c:20-23`).
   - `TransportMove` -> `MotorbikeMove` (`Motorbike.c:25-27`).
   - `Transport` -> `Motorbike` (`Motorbike.c:30-370`).
3. **4_World Script Layer (`scripts\4_World\Entities\Vehicles\`)**:
   - `MotorbikeOwnerState` -> `MotorbikeScriptOwnerState` (`exp\scripts\scripts\4_World\Entities\Vehicles\MotorbikeScript.c:23-25`).
   - `MotorbikeMove` -> `MotorbikeScriptMove` (`MotorbikeScript.c:27-29`).
   - `Motorbike` -> `MotorbikeScript` (`MotorbikeScript.c:53-1669`).
   - `MotorbikeScript` -> `Motorbike_01_ColorBase` (`exp\scripts\scripts\4_World\Entities\Vehicles\InheritedMotorbikes\Motorbike_01.c:1-163`).
   - `MotorbikeScript` -> `Motorbike_02_ColorBase` (`exp\scripts\scripts\4_World\Entities\Vehicles\InheritedMotorbikes\Motorbike_02.c:1-137`).

A motorcycle in DayZ 1.30 has no relationship to the traditional four-wheel subsystem: it completely lacks the `Axles` hierarchy, does not use doors (`IsAreaAtDoorFree` always returns `true`), does not require a radiator or vital coolant circuit (`IsVitalRadiator()` returns `false`, `MotorbikeScript.c:322-325`), and the two vanilla motorbikes dispense with a battery because they override `NeedElectricitySourceDevice()` to `false` (`Motorbike_01.c:30-33`, `Motorbike_02.c:31-34`); the default in `Transport` is `true` (`Transport.c:1061-1064`) and `MotorbikeScript` does not change it. In return, the Enfusion engine simulates a dynamic two-wheel balance model with gyroscopic lean (`maxLeanAngle[]`), decoupled lever and pedal brakes, kickstand (`SetKickstand`), fall and destabilization (`FallOver`), and mandatory driver ejection on tipover (`CrewShouldEject`).

All technical evidence in this skill comes from code and configuration extraction (`source_verified`) of Experimental 1.30.164014, re-checked on stable 1.30.164200 on 2026-10-28. No dynamic behavior is declared runtime tested (`runtime_verified`).

## Family Selector

| Use case | Tool and skill path | Key files |
|---|---|---|
| New vanilla-like motorbike (created from scratch or derived from Motorbike_01 / Motorbike_02) | **This skill (`dayz-motorbikes`)** | [references/forward-contract.md](references/forward-contract.md) and [references/config-contract.md](references/config-contract.md) |
| Motorbike imported from another game (ripped / asset store / Blender) | **This skill** + `dayz-model-pipeline` (mesh and LODs) | [references/forward-contract.md](references/forward-contract.md) and `dayz-model-pipeline/SKILL.md` |
| Traditional car, truck, quad, or boat | `dayz-vehicles` (sibling land vehicle skill) | `dayz-vehicles/SKILL.md` |
| Car mod migration from 1.29 to 1.30 (components, lights, horn, VFX) | [references/vehicle-1.30-refactor.md](references/vehicle-1.30-refactor.md) | [references/vehicle-1.30-refactor.md](references/vehicle-1.30-refactor.md) |
| Rider animations, handlebar poses, or .agf graph | [references/rider-animation.md](references/rider-animation.md) + `dayz-animation-pipeline` | [references/rider-animation.md](references/rider-animation.md) and `dayz-animation-pipeline/SKILL.md` |
| First-person view: a ViewPilot LOD (res 1100; none on the vanilla bikes) and closing the gaps the rider sees through the fairing | `dayz-vehicles` | `dayz-vehicles/references/proxies-and-get-in.md` §Closing first-person gaps (SP-469) |

Architecture recommendation: for a new motorbike, inherit in Enforce Script directly from `MotorbikeScript` and copy the structure of `Motorbike_01_ColorBase` in your `config.cpp` (see [references/config-contract.md](references/config-contract.md)). Do not attempt to inherit from `CarScript` or adapt 4-wheel `Axles` blocks: `simulation = "motorbike"` does not use them (invariant 1; exact failure mode is not measured [UNVERIFIED]). If inheriting directly from `MotorbikeScript`, override `NeedElectricitySourceDevice()`: without override it returns `true` and the motorbike would require a battery (`Transport.c:1061-1064`).

## Day-0 critical path for a new motorbike

Ordered checklist of minimum mandatory deliverables to have an operational motorbike:

1. [EXACT] **CfgPatches and CfgVehicles declaration**: declare the addon with mandatory dependency on `"DZ_Vehicles_Singletrack"` (`exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:22-31`, in-game `DZ\vehicles\singletrack\config.cpp`). Inherit from `MotorbikeScript` with `simulation = "motorbike"`.
   ```cpp
   class CfgPatches { class MiMoto { units[] = {}; requiredAddons[] = {"DZ_Data", "DZ_Vehicles_Singletrack"}; }; };
   ```
2. [EXACT] **`class Crew` block**: define `class Driver` and `class CoDriver: Driver` pointing to `actionSel = "seat_driver"`, `proxyPos = "crewDriver"`, `getInPos = "pos_driver"`, `getInDir = "pos_driver_dir"`, and both with `isDriver = 1;` (`config.cpp:67-85`). A bike with one seat declares only `Driver`: see §One-seat motorbikes.
3. [EXACT] **`class SimulationModule` block**: declare `class Wheels` with `class Front` and `class Rear` (without `Axles`), `class Brakes` with `Front` (`input = 1`) and `Rear` (`input = 0`), and lean curves in `class Steering` (`config.cpp:232-347`).
4. [EXACT] **Animation sources (`AnimationSources`)**: declare shock absorbers `damper_1`, `damper_2` and wheel state `AnimHitWheel_1`, `AnimHitWheel_2` (`config.cpp:112-148, 348-368`). If it has a flip-up seat, add `SeatDriver`.
5. [EXACT] **Damage system (`DamageSystem`)**: define `GlobalHealth` (1000 HP) and the zones from `Motorbike_01`: `Chassis`, `Fender` (transfer target for `Front`), `Engine` (`inventorySlots[] = {"SparkPlug"}`), `Front`, `Reflector_1_1`, `Back`, and `FuelTank`, plus `GUIInventoryAttachmentsProps` (`config.cpp:369-519`). A glass slot that should hide at 0.0, as in `Reflector_1_1`, is a config shape the Pack has not seen work in game: see `dayz-vehicles` `references/vehicle-config-and-modelcfg.md`, end of §6b (SP-483).
6. [EXACT] **Wheels and Proxies**: define classes derived from `MotorbikeWheel` for front and rear wheels with their `_Ruined` versions in `CfgVehicles` (`config.cpp:155-214`), and proxies in `CfgNonAIVehicles` (`config.cpp:1068-1090`):
   ```cpp
   class MiMoto_Wheel_1: MotorbikeWheel { scope = 2; radius = 0.29; width = 0.06; tyreLateralFriction = 3.0; };
   ```
7. [EXACT] **High-speed anti-snag geometry**: define `speedGeomActivation = 0.29;` and `speedGeoms[] = {"geotohide"};` (`config.cpp:230-231`).
8. [EXACT] **4_World Script Class**: create class derived from `MotorbikeScript` (`exp\scripts\scripts\4_World\Entities\Vehicles\InheritedMotorbikes\Motorbike_01.c:1-163`). Configure in constructor impact damages (`m_VehicleContactDamageCoef`, `m_CrewContactDamageCoef`), engine and horn SoundSets, and register lights in `m_LightsComponent`:
   ```c
   m_VehicleContactDamageCoef = 0.03;
   m_CrewContactDamageCoef = 0.018;
   ```
9. [EXACT] **Mandatory script overrides**: implement `GetAnimInstance()` returning `VehicleAnimInstances.MOTO1` (10) or `MOTO2` (11), `HasDirectionalInOutAction()` (`true`), `GetSeatAnimationTypeDirectional()`, `GetTransportCameraDistance()`, `GetTransportCameraOffset()`, and `NeedElectricitySourceDevice()` (`false` on magneto/kickstart bikes). On a one-seat bike `HasDirectionalInOutAction()` returns `false`: §One-seat motorbikes.
10. [DESIGN] **Geometry and P3D model**: ensure bone `"drivewheel"` on the front fork, light memory points (`light_1_1`, `light_1_2_reverse`), smoke (`ptcExhaust_start/end`, `ptcEnginePos`), fuel cap (`refill`), and damage selections (`dmgZone_*`). Details in [references/forward-contract.md](references/forward-contract.md).
11. [EXACT] **Sounds**: reference engine, exhaust, shock absorber, and horn SoundSets defined in `exp\sounds_hpp\DZ\sounds\hpp\config.cpp` (motorbike SoundSets `:98961-99696`, SoundShaders `:59340-60011`):
    ```c
    m_EngineStartOK = "Motorbike_01_engine_start_SoundSet";
    m_HornComponent.RegisterSound(VehicleHornMode.SHORT, "Motorbike_01_Horn_Short_SoundSet");
    ```
12. [DESIGN] **Economy and Spawn**: register in `types.xml` and `cfgspawnabletypes.xml` with spark plug (`SparkPlug`) and wheels installed.
13. [EXACT] **Decide rider posture BEFORE modeling (added 2026-09-19, LFDucati)**: no runtime hand adjustment exists. Each vanilla motorbike has its own column in the animation set (`"Jawa_05"`, `"Jawa_Bitrak"`: `exp\anims_workspaces\DZ\anims\workspaces\player\player_main\player_main.ast:1114-1121`) with its own clip set (26 and 27 distinct `.anm` clips; e.g. `Vehicle.Jawa_05.DriverSteeringMain` → `…/Jawa_05/p_motorbike_01_driver_steering_pose.anm`, `player_main.asi:5131`; `Vehicle.Jawa_Bitrak.DriverSteeringMain` → `…/Jawa_Bitrak/p_motorbike_02_driver_steering_pose.anm`, `player_main.asi:5179`), and hand IK takes its targets `LHandIKTarget`/`RHandIKTarget` from those clips (`AnimNodeIK2Target0` with child `SteeringBlend`, `Vehicles.agf:17-46`), not from the motorbike P3D. There are no Arma-style config keys (`driverLeftHandAnimName`: 0 occurrences in `vehicles_singletrack`, `vehicles_wheeled`, and `bin` `config.cpp`). Consequence: either you fit the handlebar/footpegs/seat of YOUR model to the contact points of MOTO1 or MOTO2 (measure them in-game on the vanilla bike before touching ergonomics), or you add a column with custom clips, which means modifying `player_main` (the single-animation-mod wall, see [references/rider-animation.md](references/rider-animation.md) §5). (corrected 2026-09-28) There is a third way without touching `player_main`: a child `.asi` with custom clips only on your bike class (preflight above; tested in-game stationary and moving on the H2R). A handlebar of a different width does NOT fix itself.

## The ten invariants that break a motorbike

Each rule must be strictly followed to prevent critical failures in the entity:

### 1. Flat `Wheels` in config, NEVER `Axles` block
- **Symptom** [UNVERIFIED, expected and not measured in-game]: simulation initialization failure when spawning the entity; exact failure mode (RPT error, inert entity, or process crash) has not been measured.
- **Cause**: The `simulation = "motorbike"` engine reads directly `class Wheels { class Front; class Rear; }` (`exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:88-106`). The `class Axles` hierarchy belongs exclusively to `simulation = "car"` / `"carx"`.
- **Citation**: `exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:88-106, 309-346`.
- **Remedy**: Remove any `Axles` block from `SimulationModule`. Declare `Front` and `Rear` directly inside `Wheels: Wheels`:
  ```cpp
  class Wheels: Wheels
  {
      class Front: Front { inventorySlot = "MiMoto_Wheel_1"; animDamper = "damperfront"; };
      class Rear: Rear   { inventorySlot = "MiMoto_Wheel_2"; animDamper = "damperback"; };
  };
  ```

### 2. Brakes Front input=1 / Rear input=0
- **Symptom**: The front brake lever does not respond, or the rear pedal blocks the front wheel unexpectedly.
- **Cause**: On motorbikes, the front brake is bound to the handbrake channel (`input = 1`) and the rear to the regular pedal brake (`input = 0`). The API documents it: `SetBrake` is the rear brake and `SetHandbrake` is the front brake (`exp\scripts\scripts\3_Game\Vehicles\Motorbike.c:129-139`).
- **Citation**: `exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:261, 270`.
- **Remedy**: In `SimulationModule -> Brakes`, define `class Front { input = 1; ... };` and `class Rear { input = 0; ... };`:
  ```cpp
  class Brakes
  {
      class Front { input = 1; pressureBySpeed[] = {0,0.85,10,0.7,40,0.6,60,0.5,80,0.5}; };
      class Rear  { input = 0; pressureBySpeed[] = {0,0.95,10,0.1,20,0.1,40,0.1,50,0.1}; };
  };
  ```
  The rear pressure drops from `0.95` at standstill to `0.1` from point `10` on the curve (`config.cpp:271`); whether this serves to prevent rear axle skids is an interpretation [UNVERIFIED].

### 3. `"drivewheel"` bone in P3D for headlight
- **Symptom**: The headlight light cone remains pointed rigidly forward along the chassis and does not rotate when turning the handlebars.
- **Cause**: `MotorbikeScript.c:1125-1127` looks up the `"drivewheel"` bone in a hardcoded manner via `GetBoneIndex("drivewheel")` to align the light cone with the front fork.
- **Citation**: `exp\scripts\scripts\4_World\Entities\Vehicles\MotorbikeScript.c:1125-1127`.
- **Remedy**: Name the front fork and handlebar selection `"drivewheel"` in the P3D geometry and in `skeletonBones[]` of your `model.cfg`:
  ```c
  int driveWheelIndex = GetBoneIndex("drivewheel");
  m_LightsComponent.AttachLightOnObject("Front", GetMemoryPointPos(m_HeadLightPoint), vector.Zero, VehicleLightMode.SEGREGATED, driveWheelIndex);
  ```

### 4. `SeatDriver` and `CanGetIn` entry condition
- **Symptom**: The player receives no prompt to get on the bike (`CanGetIn()` returns `false`).
- **Cause**: If inheriting from `Motorbike_01_ColorBase`, the script requires `GetAnimationPhase("SeatDriver") == 0.0` (`Motorbike_01.c:94`). If your model lacks the `"SeatDriver"` animation, the condition permanently fails.
- **Citation**: `exp\scripts\scripts\4_World\Entities\Vehicles\InheritedMotorbikes\Motorbike_01.c:89-95`.
- **Remedy**: For motorbikes without a flip-up seat, inherit directly from `MotorbikeScript` or override `CanGetIn()` without evaluating `"SeatDriver"`. If keeping the seat, declare `SeatDriver` in `AnimationSources` with initial phase `0.0`:
  ```cpp
  class AnimationSources: AnimationSources
  {
      class SeatDriver { source = "user"; initPhase = 0.0; animPeriod = 1.0; };
  };
  ```

### 5. Contact damage coefficients and instant death
- **Symptom**: The rider dies instantly upon grazing a minor obstacle at low speed.
- **Cause** (as scripted on 1.30.164289; the last sentences give 1.30.164423): Each contact produces two quantities on the server (`CheckContactCache`, 1.30.164289 `MotorbikeScript.c:1267-1372`, called inside `if (g_Game.IsServer())` at 1.30.164289 `:758-773`): vehicle damage `dmg = |impulso × m_VehicleContactDamageCoef|` (1.30.164289 `:1278`) and the crew damage base `crewDmgBase = |impulso / masa × 500 × m_CrewContactDamageCoef|` (1.30.164289 `:1279`, calculates as if the motorbike weighed 500 kg). Threshold tiers are decided with `dmg`; only the last damages the crew, and there death depends on `crewDmgBase` (`DamageCrew`, 1.30.164289 `:1375-1427`). Since 1.30.164423 the engine processes the contact natively and no script calls `CheckContactCache` or `DamageCrew`: `MotorbikeScript` returns the four tiers (`MotorbikeScript.c:1508-1526`) and its mid and big hooks call `FallOver()` with the light or heavy crash sound (`:1270-1285`); the obsolete `Transport.CheckContactCache` keeps both formulas and the 500 kg (`3_game/vehicles/transport.c:760-761`, `:713-716`), and `Transport.DamageCrew` only calls the native `ApplyCrewContactDamage` (`:851-856`, `:232-233`). The native code cannot be read and was not measured on 1.30.164423; the comment on `OnContactDamageBig` says the crew damage is applied natively before the tier hooks, independently of the tier (`transport.c:735`).
- **Citation**: 1.30.164289 `exp\scripts\scripts\4_World\Entities\Vehicles\MotorbikeScript.c:1278-1279, 1316-1365, 1384-1398` and `exp\scripts\scripts\3_Game\constants.c:898-901`; on 1.30.164423 `3_game/vehicles/transport.c:748-849` and `MotorbikeScript.c:1270-1285, 1508-1526`.
- **Tiers according to vehicle `dmg` (`constants.c:898-901`), as scripted on 1.30.164289**:
  - `dmg < 10` (`MOTORBIKES_CONTACT_DMG_MIN`): ignored (1.30.164289 `MotorbikeScript.c:1316-1317`).
  - `10 ≤ dmg < 25` (`MOTORBIKES_CONTACT_DMG_THRESHOLD_SMALL`): damage to zone without transfer (`NO_TRANSFER`) and light crash sound (1.30.164289 `:1325-1335`).
  - `25 ≤ dmg < 40` (`MOTORBIKES_CONTACT_DMG_THRESHOLD_MID`): `FallOver()` and light sound; crew takes no damage (1.30.164289 `:1336-1346`).
  - `dmg ≥ 40`: `DamageCrew(crewDmgBase)`, `FallOver()` and heavy sound (1.30.164289 `:1347-1359`).
  - From `dmg ≥ 10`, `ProcessDirectDamage` applies `dmg` to the impacted zone (1.30.164289 `:1365`).
- **Inside `DamageCrew`**: if `crewDmgBase > 80` (`MOTORBIKES_CONTACT_DMG_KILLCREW`, strictly greater) it executes `crew.SetHealth(0.0)` (1.30.164289 `:1384, 1398`); otherwise, it subtracts shock from 50 to 150 and health from 2 to 100, interpolated between 25 and 80 (1.30.164289 `:1402-1424`).
- **Remedy** (with the tiers as scripted on 1.30.164289; on 1.30.164423 a vanilla comment says the crew damage is applied natively, independently of the tier, see the Cause): `m_VehicleContactDamageCoef` decides when the motorbike falls (`dmg ≥ 25`) and when the crew is damaged (`dmg ≥ 40`); `m_CrewContactDamageCoef` decides if that damage kills (`crewDmgBase > 80`). Vanilla values: `0.03` / `0.01` (`Motorbike_01.c:5-6`, whose comment gives crew damage from about 18 km/h and death above about 58 km/h; `0.018` on 1.30.164289) and `0.035` / `0.012` (`Motorbike_02.c:5-6`).

### 6. Lean angles (`maxLeanAngle`) and tipover (`tipoverAngle`)
- **Symptom** [UNVERIFIED, expected and not measured in-game]: the motorbike falls over on its own when accelerating or stays vertical without leaning in turns.
- **Cause**: `Steering` declares lean curves and threshold `tipoverAngle = 50.0`; both are consumed by native simulation (`simulation = "motorbike"`), not script, so their exact effect above the threshold cannot be verified in text [UNVERIFIED].
- **Citation**: `exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:235-247`.
- **Remedy**: Copy the validated table from `Motorbike_01`:
  ```cpp
  class Steering
  {
      tipoverAngle = 50.0;
      maxLeanAngle[] = {1,0,5,8,15,10,30,17,40,22,80,30};
      maxSteeringAngle[] = {1,40,5,40,15,20,30,5,40,3,80,1};
      directControl[] = {0.0,1.0,5.0,1.0,30.0,0.6,60.0,0.2,80.0,0.0};
  };
  ```

### 7. Kickstand (`Kickstand`) in lifecycle
- **Symptom** [UNVERIFIED, expected and not measured in-game]: the motorbike collapses sideways upon spawning on the ground.
- **Cause**: the vanilla constructor deploys the kickstand using native method `SetKickstand(1)`; what native physics specifically does with that value is an assumption (see digest A, SUPOSICIONES 2) [UNVERIFIED].
- **Citation**: `exp\scripts\scripts\4_World\Entities\Vehicles\MotorbikeScript.c:144`.
- **Remedy**: Ensure the constructor maintains `SetKickstand(1);`. No retail script retracts the kickstand: the only `SetKickstand(0.0)` is in `OnInput` within `#ifdef DIAG_DEVELOPER` and only runs with debug mode active (`MotorbikeScript.c:867-869, 941`). If it retracts while riding, native simulation does it [UNVERIFIED].

### 8. Hidden geometry at speed (`speedGeomActivation` / `speedGeoms`)
- **Symptom**: The motorbike collides with invisible terrain micro-bumps or is flung into the air at high speed.
- **Cause**: The support stand geometry collides with ground unevenness if not disabled when moving at high speed. In `Motorbike_01` it activates at `0.29` and in `Motorbike_02` at `0.27`.
- **Citation**: `exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:230-231, 736-737`.
- **Remedy**: Define in config `speedGeomActivation = 0.29;` and `speedGeoms[] = {"geotohide"};`, isolating kickstand geometry into the `"geotohide"` component of LOD Geometry.

### 9. Mandatory modular components (Lights, Horn, VFX)
- **Symptom** [UNVERIFIED, expected and not measured in-game]: failure when accessing an uninstantiated component in the lighting code path, or horn without sound and without noise for infected.
- **Cause**: In DayZ 1.30, lights no longer reside in `m_Headlight` nor the horn in `m_CarHornState`; they operate in independent components.
- **Citation**: `exp\scripts\scripts\4_World\Entities\Vehicles\MotorbikeScript.c:112, 126, 142`.
- **Remedy**: Instantiate `VehicleLightsComponent`, `VehicleHornComponent`, and `VehicleVFXComponent` in the constructor, registering their corresponding profiles and SoundSets:
  ```c
  m_LightsComponent = VehicleLightsComponent(this);
  m_HornComponent = VehicleHornComponent(this);
  InitializeParticles(); // Instancia m_VFXComponent
  ```
- [EXACT] Vehicle lights are toggled with `UAToggleVehicleLights` via `ToggleVehicleLightsActionInput` (`exp\scripts\scripts\4_World\Classes\UserActionsComponent\ActionInput.c:849-855`); `ActionSwitchLights.GetInputType()` returns that class (`ActionSwitchLights.c:16-19`). `UAToggleHeadlight` is the headtorch (`ToggleLightsActionInput`, `ActionInput.c:776-782`). Both names exist in `exp\bin\bin\constants.xml:90-91`. Detail: [references/actions-hud-lights-sounds.md](references/actions-hud-lights-sounds.md) §5.

### 10. Blowtorch-exclusive repair actions (1.30.164014, unchanged on 1.30.164200)
- **Symptom**: The player receives no action to repair engine or chassis when aiming with a wrench or epoxy putty.
- **Cause**: In 1.30 (Experimental 1.30.164014 and stable 1.30.164200), motorbike repair actions are assigned only to the blowtorch (`Blowtorch.c`). Additionally, `ActionRepairMotorbikeEngine` was not registered in `ActionConstructor.c`.
- **Citation**: `exp\scripts\scripts\4_World\Entities\ItemBase\Blowtorch.c:109, 111, 113` (the only motorbike repair `AddAction` in all of `scripts`) and `exp\scripts\scripts\4_World\Classes\UserActionsComponent\ActionConstructor.c:252-260` (registration of motorbike actions, without `ActionRepairMotorbikeEngine`).
- **Remedy**: If your mod requires repairing with traditional hand tools, you must bind actions to items via `modded class` and insert them into `ActionConstructor`:
  ```c
  modded class ActionConstructor
  {
      override void RegisterActions(TTypenameArray actions)
      {
          super.RegisterActions(actions);
          actions.Insert(ActionRepairMotorbikeEngine);
      }
  }
  ```

## One-seat motorbikes on 1.30.164393 or later (added 2026-11-18, LFH2R and LFDucati)

For a bike whose `class Crew` has only `Driver` (the two vanilla bikes have `Driver` and `CoDriver` and are not affected). Line numbers in this section are those of `scripts.pbo` of Experimental 1.30.164393, whose scripts stable 1.30.164423 has byte for byte; they are not those of stable 1.30.164289.

- **Symptom** [runtime_verified, 2026-11-18: LFH2R, five runs of five; LFDucati, one run]: the client process dies with an access violation (`0xC0000005`, inside the native `CrewMember`) on its first frame on the bike, after getting on with the normal action from the side the game takes as direction 1. The client RPT ends at `MotorbikeScript.c:473` (`CrewShouldExit`), called from `DayZPlayerImplement.c:2460`. It is a crash of the client process, not a script exception.
- **Cause** [source_verified]: `ActionGetInTransport.Start` starts the vehicle command with the seat ANIMATION type. With `HasDirectionalInOutAction()` true that type is `GetSeatAnimationTypeDirectional(crewIndex, direction)`, and both vanilla bikes return 1 for the driver from direction 1 (`exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\Interact\ActionGetInTransport.c:81-104`, `exp\scripts\scripts\4_World\Entities\Vehicles\InheritedMotorbikes\Motorbike_02.c:51-67`). 1.30.164393 adds `Transport.CrewShouldExit(int posIdx)` (`exp\scripts\scripts\3_Game\Vehicles\Transport.c:953`). `DayZPlayerImplement.CommandHandler` calls it with `HumanCommandVehicle.GetVehicleSeat()`, which is that animation type and not the crew position (`exp\scripts\scripts\4_World\Entities\DayZPlayerImplement.c:2450-2460`), and `MotorbikeScript.CrewShouldExit` passes it to `CrewMember(posIdx)` (`exp\scripts\scripts\4_World\Entities\Vehicles\MotorbikeScript.c:470-480`). The native `CrewMember` does not check the range: with one seat, index 1 is past the table. From the other side the type is 0, the seat that exists. Getting on from both sides is not new (`HasDirectionalInOutAction` is in 1.30.164014 and in stable 1.30.164289); `CrewShouldExit` is.
- **Remedy** [EXACT: the two overrides as they run in the LFH2R kit; in game on 2026-11-18 the second alone, with seat type 1 in use, and both together passed the kit's run: get on, ride, get off]: in the bike's script class,
  ```c
  // Seat type 0 from either side. Compiles on stable 1.30.164289 and on 1.30.164393.
  override bool HasDirectionalInOutAction()
  {
      return false;
  }

  // 1.30.164393 or later only. Whatever starts the vehicle command with another seat type,
  // the index goes back to the seat that exists.
  override bool CrewShouldExit(int posIdx)
  {
      if (posIdx < 0 || posIdx >= CrewSize())
          posIdx = 0;
      return super.CrewShouldExit(posIdx);
  }
  ```
  With the first one the get-in action falls back to `GetSeatAnimationType`, which `MotorbikeScript` answers with `VEHICLESEAT_DRIVER` for every seat (`exp\scripts\scripts\4_World\Entities\Vehicles\MotorbikeScript.c:450-453`): that alone removes the crash through the normal action. With only the second, the bike is still mounted with seat type 1 from direction 1; whether the vanilla get-on animation from that side suits a custom rider pose has not been looked at.
- **Which build compiles what**: `CrewShouldExit` has no occurrence in the `scripts.pbo` of stable 1.30.164289 or in the scripts of 1.30.164014 [source_verified]. An `override` with no base function is a compile error, so a PBO carrying the second override should not load on those builds [unverified: not run on them]; the offline validator does not report an `override` without a base function (negative control on LFH2R), so the proof is the game's start-up log. A PBO that must also run on 1.30.164289 carries only the first override.
- **State on the second bike** [runtime_verified, LFDucati, 2026-11-18, dedicated server and client on 1.30.164393, one run each]: LFDucati (`Motorbike_02_ColorBase`, `class Crew` with only `Driver`, `pos_driver` on the right) has both overrides in its script class. Without them, getting on from direction 1 killed the client on its first frame on the bike with seat type 1 (`0xC0000005` at `DayZDiag_x64.exe+0x849252` with `rdx` = 1, the address the LFH2R dump gave; RPT stack `motorbikescript.c:473`), and getting on from direction 0 ran to the end with seat type 0. With them, both sides got on with seat type 0, rode and got off. With them and `HasDirectionalInOutAction()` forced back to true by a `modded class` in the test addon, the bike was mounted with seat type 1 from direction 1 and the run passed: the `CrewShouldExit` override holds on its own. The runs leave logs only; how getting on and off look was not checked.

## Measured lessons from LFDucati (1.30.164014, September 2026)

Measured in-game with a 157 kg Desmosedici GP16 inherited from `Motorbike_02_ColorBase` (DayZDiag, dedicated server and client). Each rule cites its lesson from the vault (`AI/20_Knowledge/lessons-learned.md`), which stores the narrative and numbers.

1. **Overall first gear must be short.** [EXACT] With the automatic clutch, first × `driveRatio` between 20 and 26 starts (Motorbike_02: 25.7; LFDucati settled on 20); 6.77, that of a real MotoGP, does not move the bike: 0.05-0.1 km/h wide open and rpm stuck at two values. Decide it with a session A/B using the vanilla drivetrain as control, and measure the ratio applied by the engine (rpm·π/30 ÷ ω of the drive wheel) to confirm config loaded. On 1.30 motorbikes `w0` is the front: distinguish wheels by rolling radius (ω·r = v), not by `WheelGetPositionLS` (LL-506).
2. **Suspension is sized to the load of each wheel.** [INFERRED] The model fitting measurements is F = k (u + travelMaxDown), with the wheel hanging from the modeled axle and u linear in the damper phase (phase 0 = -travelMaxDown, phase 1 = +travelMaxUp). [EXACT] With it, in the variant resting solely on the springs the sum of forces / g yielded 157.1 kg for a 157.0 kg bike; in the product red variant the springs only carried 132.7 kg and the rest rested on the Engine box against the ground. For it to rest on the axle, travelMaxDown = F / k on each wheel (or increase k and scale damping with √(k·m)). A motorbike inheriting suspension from a lighter one inherits its sag; if the sum does not match the mass, look for what else is resting on the ground (LL-512).
3. **No Geometry box can touch the ground at full suspension compression.** [EXACT] Each hit is a contact: damage deciding the tier is `Math.AbsInt(data[0].m_Impulse * GetContactDamageCoef())`, which returns `m_VehicleContactDamageCoef` (`Transport.c:760`, `:701-704`: the obsolete script copy of what 1.30.164423 does natively; 1.30.164289 `MotorbikeScript.c:1278`) and, from 25 upwards, the mid and big hooks call `FallOver()` (`MotorbikeScript.c:1275-1285`; 1.30.164289 `:1325-1357`), throwing the rider off (invariant 5). Gate before testing: lowest point of each component, minus remaining compression from rest, ≥ 5 mm; and `m_VehicleContactDamageCoef` scaled by mass (× m_vanilla / m_propia) so the same hit counts equally (LL-507).
   - (LL-507 details) [EXACT] If a `..._damper_land` box is lowered to seat the physical wheel,
     shrink it keeping the SAME centre - the physical wheel does not move; and log contacts
     server-side (`Transport.OnContact`: zone, point, impulse change) before tuning coefficients.
     (Measured in game, DayZ 1.30.164014 Exp.)
4. **The rider proxy only positions and yaws around the vertical.** [EXACT] The engine applies the crew proxy frame but keeps the player vertical: a proxy tilted 20 degrees forward resulted in yaw of about 17 degrees and zero lean; a rolled proxy produced a player standing 30 cm off the bike. Crouching or leaning the rider requires animation (preflight above and `references/rider-animation.md`) (LL-511, LL-509).
5. **A hidden selection only changes material if `model.cfg` lists it in `sections[]`.** [EXACT] Config alone is not enough and the failure is silent: check it in the ODOL (sectional selection), not in config. Lights render by index in `hiddenSelections`: headlight 0, brake 1, tail light 2, and dashboard 3 (`MotorbikeScript.c:113-121`), and the vanilla bikes register their own: Motorbike_01 front 3 and brake 2, Motorbike_02 front 4 and brake 6 (`Motorbike_01.c:19-22`, `Motorbike_02.c:20-23`; on 1.30.164014 both registered only their brake, at 2, the tail light's index); in a custom model those positions might fall onto livery sections (LL-508).

## How to verify

1. **Offline linter before opening the game**:
   Run the offline validator on your addon directory:
   `python <KNOWLEDGE_PACK>/tools/dayz-script-validator/scripts/script_validator.py <addon_root>`
   - Check `errors` and `warnings` keys at the root of output JSON.
   - Return code is 0 (PASS), 1 (FAIL), or 2 (WARN).
   - Always gate by `len(errors) == 0`; a clean tree with minor warnings returns 2 and is valid.
   - Check that no broken references exist in Enforce `.c`, layouts, `config.cpp`, or `.rvmat`.
   - Use delta comparison against the unchanged base tree to isolate errors introduced by your mod.
2. **In-game verification ladder (via DayZ-MCP or local Diag server)**:
   - **Step 1 (Spawn)**: Spawn the bike using the `world_spawn` tool on a local server run with `-filePatching`. Confirm it stays upright on the kickstand without endless oscillations or sinking into the ground.
   - **Step 2 (Render)**: Check that wheels show their correct proxies, rvmat materials respond, and there are no grey panels or invisible meshes due to incorrect selection names.
   - **Step 3 (Get-In)**: Run the get-in action itself, `action_use("ActionGetInTransport", ...)`, from the left flank and then from the right (rung R3b of the acceptance ladder in `dayz-mcp-verify`); verify that it activates directional animations `GetIn_L` and `GetIn_R`. `vehicle_enter` seats the player without the action, so it does not test them.
   - **Step 4 (Starting and Driving)**: Trigger `ActionStartEngineMotorbike`, a continuous action that has to be held (`hold=True` in `action_use`; `action_hold` in dayz-mcp 1.4 to 1.6), or use the `engine_set` tool, and drive with `vehicle_control` (both tools need a dayz-mcp build after 1.6). Listen for kickstart lever sound, verify front headlight rotates together with handlebars (`drivewheel`), and check that the 3rd person camera follows steering with spring damping.
   - **Step 5 (Driving Telemetry)**: Read the speed on the server with `players_kinematics` (the rider's `vel`): `vehicle_telemetry` fills gear, speed and position only for a `CarScript`. For RPM and gear, log them from the mod to verify `SimulationModule` response.
   - **Step 6 (Fall and Recovery)**: Cause a side collision or sharp turn to induce a forced tipover. Check that the player is ejected to the ground (`CrewShouldEject`) and that `ActionPickUpMotorbike` allows picking it up via `action_use`.
   > **State on 2026-12-26** [EXACT][CLAIM-MBIKE-MCP-DRIVE-130]: a dayz-mcp build after release 1.6 (its #481, 2026-11-28) drives a motorbike on stable 1.30; release 1.6 still answers `not_a_car`.
   > `vehicle_prepare_fixture` fits its wheels and fuels it, `ActionGetInTransport` seats the player and gives the client ownership, and `engine_set` and `vehicle_control` start and drive it: `brake` is the rear brake, `handbrake` the front one, and the kickstand goes up while it drives.
   > dayz-mcp measured it in run `1fff0da4` (DayZDiag 1.30.164289, `Motorbike_01_Blue`): 5.41 m/s within 5 s of full throttle, a 107.7° turn, braking from 7.71 m/s to under 1 m/s in 1.37 s, and the vanilla get-out. Step 6 was not measured, and there is still no verb to read player bones. The note below is how it stood before.
   >
   > **Measured correction (2026-09-19, LFDucati; citations re-read in `DayZ_MCP_dev` on that date):** this ladder CANNOT be run today with DayZ-MCP on Experimental 1.30.
   > (a) The approved launcher only starts Stable: the executable is hardcoded in `tools\native-launchers\dayz-test-v1\worker-runtime.json` (all 10 projects point to `...\common\DayZ\DayZDiag_x64.exe`) and the daemon
   > only accepts `<DAYZ_GAME_PATH>\DayZDiag_x64.exe`, a global setting (`tools\dayz_mcp\daemon.py:552-557`, `process_lifecycle.py:1782-1793`). (b) The `@DayZ_MCP` addon is unaware of `Motorbike`
   > (0 occurrences in `addon\`): control and telemetry cast to `CarScript` (`addon\scripts\5_Mission\MCPClientBridge.c:1191, 2812-2826`), so `engine_set`, `vehicle_control`, and the engine portion
   > of `vehicle_telemetry` do not see a motorbike, which in 1.30 inherits from `Transport` and not from `CarScript`. (c) There is no verb to read player bones (rider pose).
   > Approach used while 1.30 is Experimental: custom diagnostic addon with scenario in a `modded MissionServer` behind a command line parameter, `LFD_…` output in `script_*.log`,
   > two `.bat` files pointing to `DayZ Exp\DayZDiag_x64.exe` launched via `cmd /c start` and a Python driver awaiting log markers (kit: LFDucati probe kit, not published). Seating the player from the
   > server produces crew without `HumanCommandVehicle` on client (skill `dayz-test-ingame` §SP-295): serves to measure pose on server, not to validate actions or HUD.
   > (2026-10-28) 1.30 is stable now, so (a) no longer keeps a 1.30 run off the approved launcher. (b) still holds on dayz-mcp main `2e21068`: `addon\` has no `Motorbike`, and `engine_set` and `vehicle_control` refuse anything that is not a `CarScript` (`ResolveOwnedCar` in `addon\scripts\5_Mission\MCPClientBridge.c` answers `not_seated`). No longer true after dayz-mcp #481: see the state on 2026-12-26 above.
3. **What to look for in the RPT file (`server-profiles/` or `client-profiles/`)** [UNVERIFIED: message texts are illustrative, not measured; search by symbol]:
   - `Cannot load surface info` or `Undefined sound shader`: missing SoundSets or particles in `CfgSurfaces`.
   - `AnimationSource ... not found`: missing source registration in config `AnimationSources`.
   - `Bone 'drivewheel' not found`: missing bone in front fork of P3D model.
   - Spawn failure with uninitialized simulation: check if an `Axles` block was configured instead of `Wheels` (exact failure mode not measured).

## Status in 1.30 stable (re-checked on 1.30.164200)

Work-in-progress aspects first seen in the Experimental code (1.30.164014), re-checked on stable 1.30.164200 on 2026-10-28:
1. **Provisional unconsciousness ejection** (unchanged on 1.30.164200): In `exp\scripts\scripts\4_World\Entities\DayZPlayerImplement.c:2452-2458`, motorbike tipover triggers `eModifiers.MDF_UNCONSCIOUSNESS` because the native ragdoll command was not finished in time. Bohemia is expected to replace this with a dedicated ragdoll command.
2. **Orphaned engine repair action** (unchanged on 1.30.164200): `ActionRepairMotorbikeEngine.c` exists on disk, but is not inserted into `ActionConstructor.c:252-260` nor bound to hand tools. Only `ActionRepairMotorbikeEngineWithBlowtorch` operates via blowtorch.
3. **Undefined rvmat material properties** (changed on 1.30.164200): `MotorbikeScript.c:113-121` registers selections whose material is read with `ConfigGetString` (`VehicleLightsComponent.c:77`) from properties such as `frontReflectorMatOn`. On 1.30.164014 `vehicles_singletrack\config.cpp` declared none of them (cars do, e.g. `vehicles_wheeled\DZ\vehicles\wheeled\config.cpp:895`). 1.30.164200 declares the front and brake ones on both vanilla bikes (`exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:224-227`, `:730-733`), still none for the tail light or the dashboard, and renames the light `hiddenSelections` of `Motorbike_02_ColorBase` to `lights_front`, `lights_rear` and `lights_brake` (`:727`).
4. **Displaced audio definitions** (unchanged on 1.30.164200; the lines moved): `exp\sounds_vehicles\DZ\sounds\vehicles\config.cpp` contains only `CfgPatches`. All motorbike SoundSets reside in `exp\sounds_hpp\DZ\sounds\hpp\config.cpp:98961-99696`, and their SoundShaders in `:59340-60011`.
5. **Alignment with 1.29 community guides**: Many vehicle modding guides assumed methods such as `CreateFrontLight`, `CarPartsHealthCheck`, or variables such as `data[0].impulse`. In 1.30 these signatures have been completely replaced or encapsulated (see [references/vehicle-1.30-refactor.md](references/vehicle-1.30-refactor.md)).
6. **Vehicle lights input vs headtorch** (unchanged on 1.30.164200): `ActionSwitchLights` binds `UAToggleVehicleLights`, not `UAToggleHeadlight`. An `inputs.xml` declaring only `UAToggleHeadlight` will not switch off the headlight. See [references/actions-hud-lights-sounds.md](references/actions-hud-lights-sounds.md) §5.

## Cite-then-verify

Every technical claim in this skill includes the source file path and exact line range. Paths keep the `exp\` prefix of the first extraction (`<extract-root>/1.30.164014/`); the line numbers are those of stable 1.30.164423 unless the text names another build (`_shared/dayz-conventions.md` §Vanilla line numbers: which build).
- If you need to verify a citation, open the corresponding file at that exact line and check the symbol.
- Last full audit: 2026-09-19. All `file:line` citations, `[EXACT]` blocks (byte-for-byte identical), and `references/sources.md` counts were verified against the extraction; displaced citations and claims regarding contact damage, kickstand (DIAG only), default battery, `Jawa_05` clips, and sound ranges were corrected. Previous copies: `*.bak-20260919-pre-audit`. Still unverified: anything depending on native simulation (curve units, effect of `tipoverAngle`).
- Re-checked on stable 1.30.164200 on 2026-10-28: every vanilla `file:line` citation was moved with its text, and the status items above were read again on that build. `references/sources.md` keeps the 1.30.164014 line counts and lists what changed on 1.30.164200.
- When Bohemia publishes a new build of DayZ 1.30, **DO NOT overwrite** the current extraction directory. Extract the new version into a sibling directory identified by its build number (for example `<extract-root>/1.30.XXXXXX/`), run a textual diff against the build the line numbers come from (1.30.164423 today), and update shifted line numbers.

## References Index

- [references/config-contract.md](references/config-contract.md): Open to copy literal [EXACT] `config.cpp` blocks (Crew, SimulationModule, DamageSystem, Wheels, AnimationSources, speedGeoms) and view the complete motorbike parameter table.
- [references/script-api.md](references/script-api.md): Open to view `proto native` signatures from `Motorbike.c`, stability callbacks, `MotorbikeScript` lifecycle, and differences from `CarScript`.
- [references/actions-hud-lights-sounds.md](references/actions-hud-lights-sounds.md): Open to implement or fix kickstart actions, ground pickup, `MotorBikeHud` instrumentation, light/horn components, and exact `sounds_hpp` SoundSets. Includes §5: `UAToggleVehicleLights` vs `UAToggleHeadlight`.
- [references/rider-animation.md](references/rider-animation.md): Open when configuring rider poses, handlebar IK, `Vehicles.agf` graph nodes (`MotorBikeSTM`), directional animations, or 3rd person camera.
- [references/vehicle-1.30-refactor.md](references/vehicle-1.30-refactor.md): Open when migrating a car mod from 1.29 to 1.30; contains deprecated method list, component migration, and 1.29 guide myth table.
- [references/forward-contract.md](references/forward-contract.md): Open for the full production checklist before packaging a new motorbike and to know what to measure on the P3D model.
- [references/sources.md](references/sources.md): Open to audit extracted sources, verify total line count of each cited file, and understand audio PBO layout.
- [references/vanilla-p3d-anatomy.md](references/vanilla-p3d-anatomy.md) (added 2026-09-19): Open for the REAL P3D/model.cfg anatomy of `Motorbike_01` and `Motorbike_02` read from ODOL v56 binaries — mass and center of mass, LODs with resolution and faces, skeleton with parents, all 44/60 animations with their source, angles and axes, LOD Memory points with coordinates, proxies, selections, and named properties. It is the parity benchmark for a new motorbike. `parsed` state: read its header before citing any number.

## WHAT THIS SKILL COULD NOT VERIFY

1. **Binary 3D models (`.p3d`)**: Exact face selections, memory points not cited in script, and collision LODs of `motorbike_01.p3d` and `motorbike_02.p3d` cannot be inspected in text; they must be measured with `dayz-p3d-audit` or P3D analysis tools.
   - (added 2026-09-19, LFDucati) **1.30 P3Ds are ODOL v56 (1.29 = v54) and the external ODOL->MLOD converter only reads v54**: today they CANNOT be measured without patching the reader; see the §Preflight of that skill (an unpublished reader patch is in progress). Verified via binary search in `Motorbike_01.p3d`: `drivewheel`, `damper_1`, `damperfront`, `kickstand`, `geotohide`, `pos_driver`, `light_1_1`, `refill`, and 49 `proxy:` names exist.
   - (added 2026-09-19; corrected 2026-09-19) **Corrected errata**: the Motorbike_02 column in table §6 of [references/config-contract.md](references/config-contract.md) (lines 512-535) had incorrect values (tipover, steering/lean tables, torque curve, idle, redline, ratios); it now matches `exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:743-745, 793, 798, 801, 813`. Motorbike_01 values were correct, but there were shifted line citations in both columns (Steering, torque, ratios, caster, and scripts), also corrected. Previous copy: `references/config-contract.md.bak-20260919`.
2. **Vanilla motorbike model.cfg file**: Not included in plain text inside extracted Bohemia PBOs. Bone names are only known when explicitly referenced in script (`"drivewheel"`).
3. **Internal C++ physics calculations**: The gyroscopic solver, internal stability algorithm, and Enfusion dynamic balance calculation reside compiled in `DayZDiag_x64.exe` and are not accessible via Enforce Script.
4. **In-game tuning of tyre lateral friction**: Wheel friction tables (`tyreLateralFriction`, `tyreLongitudinalFriction`) are verified in config, but grip feel on wet curves or gravel requires dynamic in-game testing.

FIN-SKILL-DRAFT

## On Linux

Everything above is the Windows workflow and stays valid there. On Linux, the Proton setup, the measured tool matrix and the pitfalls are in [`_shared/linux-proton.md`](../_shared/linux-proton.md); this section only says what changes for this skill.

- Pack, sign and binarize with dayzmake >= 3.1.0, bzed's DayZ fork of armake2 (https://github.com/bzed/dayzmake), pinned to `v3.3.1`; 3.x fixes a lot of security and file-handling issues of the earlier releases, so do not use an older build. Install the release binary `dayzmake-v3.3.1-debian-trixie-x86_64.tar.gz` from https://github.com/bzed/dayzmake/releases/tag/v3.3.1 only after verifying it against the release's GPG-signed `SHA256SUMS` (key fingerprint `6624 41B3 6A57 85AD 18FB  8667 DF75 3D99 D064 EB7E`; commands and the list of fixes in `dayz-pbo-build/references/dayzmake-linux.md`, "Get the right dayzmake"), or `cargo install --locked --git https://github.com/bzed/dayzmake --tag v3.3.1`: use `dayzmake build`, `keygen`, `sign`, and `build --proton-binarize` where needed; from an agent, call them through dayzmake's MCP server (`pbo_build` with `proton_binarize`, `key_generate`, `pbo_sign`, `pbo_verify`; `skills/_shared/dayzmake-mcp.md`). Upstream armake2 is no substitute: it is built for Arma, its V3 file hash omits `*.c` files (dayzmake includes them) and lacks the DayZ-only functions dayzmake keeps adding. `skills/_shared/scripts/dayz-mod-pack.sh` wraps them (`init`, `keygen`, `build [--binarize-models]`, `check`, `publish-hint`; `dayz-pbo-build/references/dayzmake-linux.md`). The author's 2026-11-03 textured-cube comparison with BI binarize from a `P:` root matched byte for byte (fork commit `7dcb3cf`, then still named armake2; `v1.0.0` and later contain it); this is not an in-game ODOL check. See `skills/_shared/linux-proton.md` for setup and limits.
- `P:\` is a plain directory mapped by `skills/_shared/scripts/dayz-proton.sh init <dir>`; a `P:\<Mod>\...` path in this skill is `<dir>/<Mod>/...`.
- Object Builder and TexView run under Proton: `dayz-proton.sh gui ObjectBuilder <p3d>`, `gui TexView <paa>`. Object Builder opened and displayed a model; editing in it was not exercised. Offline checks (`py3d`, `dayz-model-preflight`, `dayz-3d-viewer`) are Python and run natively.
- In-game checks: the Linux notes of `dayz-test-ingame`.

## Building, testing and publishing the mod

When this work has to end in a mod that builds, loads and ships (`config.cpp`/`CfgMods`, `requiredAddons`, the PBO and its signature, a boot on a local server, the Workshop), follow the loop and the rules every mod task needs in [`dayz-mod-dev`](../dayz-mod-dev/SKILL.md), the Pack's entry point for mod development.

## Promoted Lessons (2026-11-25)

- **LL-545** — On DayZ motorbikes, neutral is index `0` and `GetGearCount()` equals neutral plus forward gears (`CarGear.FIRST` = `2` is second gear); first gear is `GetNeutralGear() + 1`. Automated gear sweeps need a pause (~0.8 s) between `ShiftUp()` calls and a sufficiently long straight for top gears.
- **LL-551** — `DayZPlayerCamera3rdPersonVehicleMotorbike` lags the pivot by `speed * 0.05` (~2.8 m at 200 km/h); on high-speed bikes, compensate in a `modded class DayZPlayerCamera3rdPersonVehicleMotorbike` `OnUpdate` override gated to the bike's `m_Transport`.
- **LL-552** — When stiffening suspension built under the rest-at-measured-phase rule (`k = load / travelMaxDown`), scale suspension travel, `model.cfg` (`offset0`/`offset1` and swingarm angles), and wheel hub positions together using one shared stiffness constant verified across generators.
