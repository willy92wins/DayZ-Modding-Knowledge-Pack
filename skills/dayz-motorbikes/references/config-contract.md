# Motorbike Configuration Contract (`vehicles_singletrack`)

What the vanilla `config.cpp` of the motorbikes declares: each field, the value both bikes give it, its line and who reads it. The configuration itself is Bohemia's game data and is not copied here; read it in your own copy of the game.

> **Lines**: a bare `:N` is a line of `DZ\vehicles\singletrack\config.cpp` on 1.30.164484 (1,106 lines). On stable 1.30.164200 only `:495-517` differ (§4). The lines are those that Mikero's DeRap writes; another converter puts classes on other lines, so look for the class or key name.
> **"native"** under *Read by*: no script of the game reads the field, so only the engine can. Its unit and exact effect cannot be checked in the files.

**Read the source**: `dayzmake cat vehicles_singletrack.pbo config.bin | dayzmake derapify` (`pbo_cat` and `config_derapify` in its [MCP server](../../_shared/dayzmake-mcp.md)), or unpack the PBO and run `DeRap.exe -P config.bin`. This file was made with DeRap; the dayzmake route was not run for it.

**Shape of a bike**: a `CfgVehicles` class that inherits `MotorbikeScript` (§1) and holds, at its own level, `SimulationModule: SimulationModule` (§2), `AnimationSources: AnimationSources` (§3), `DamageSystem` and `GUIInventoryAttachmentsProps` (§4). The wheels are `CfgVehicles` classes of their own, each with a proxy class in `CfgNonAIVehicles` (§5).

---

### 1. `MotorbikeScript`, the base class

[EXACT] `class MotorbikeScript: Motorbike` (`:38-154`). `class Motorbike: Transport`, with `simulation = "motorbike"`, is in the game's `bin\config.cpp` (`:1054`, `:1059`). Both bikes inherit what follows.

| Field | Value | Line | Read by |
|---|---|---|---|
| `brakeFluidCapacity`, `oilCapacity`, `coolantCapacity` | 1, 4, 6 | `:46-48` | native |
| `brakeFluidLeakDebit[]`, `oilLeakDebit[]`, `coolantLeakDebit[]` | all 0 | `:49-51` | native |
| `brakeFluidForceCoef[]`, `damageFromOil[]`, `damageFromCoolant[]` | four numbers each | `:52-54` | native |
| `engineBeltSlot`, `batterySlot` | `EngineBelt`, `CarBattery` | `:55-56` | native |
| `electricPowerResName` | `power` | `:57` | native |
| `electricConsumptionIgnition`, `electricConsumptionEngine`, `electricConsumptionLights`, `electricOutputEngine` | 3001, 0, 0, 5 | `:58-61` | native |
| `selectionDashboard`, `selectionLightFrontL`, `selectionLightFrontR`, `selectionBrakeLights` | `light_dashboard`, `light_left`, `light_right`, `light_break` | `:62-65` | native. Neither vanilla model has a selection with one of these names: the lights go through `hiddenSelections[]` (next table) |
| `attachments[]` | `CarBattery`, `Reflector_1_1`, `Reflector_2_1` | `:108` | engine and script; each bike replaces it |
| `hiddenSelections[]`, `hiddenSelectionsTextures[]`, `hiddenSelectionsMaterials[]` | one empty string each | `:109-111` | `hiddenselectionsdata.c:9-13`; each bike replaces them |
| `NoiseCarHorn` | §6 | `:149-153` | `VehicleHornComponent.c:86` |
| `rotationFlags`, `storageCategory`, `insideSoundCoef`, `hasHistory` | 64, 4, 0.9, 1 | `:40`, `:41`, `:44`, `:66` | native |
| `displayWeight`, `debug_ItemCategory` | 0, 8 | `:43`, `:42` | `entityaitype.c:50`, `plugindeveloper.c:101` |

**What each bike sets at its own level** (`:215-520`, `:721-1047`):

| Field | `Motorbike_01` | `Motorbike_02` | Lines | Read by |
|---|---|---|---|---|
| `scope` | 1 | 1 | `:217`, `:723` | engine and script. The colours are subclasses with `scope = 2` and their own textures: Blue, Yellow, Red (`:521-534`) and Red, Yellow, Blue, Green (`:1048-1066`) |
| `attachments[]` | `SparkPlug`, `Reflector_1_1`, `Motorbike_01_Wheel_1`, `Motorbike_01_Wheel_2` | `SparkPlug`, `Reflector_1_1`, `Motorbike_02_Wheel_1`, `Motorbike_02_Wheel_2`, `Motorbike_02_ShieldFront`, `Motorbike_02_ShieldLeft`, `Motorbike_02_ShieldRight` | `:220`, `:726` | engine and script |
| `hiddenSelections[]` | `camo1`, `camo_fender`, `lights_brake`, `lights_front`, `lights_rear` | `camo`, `camo_exhaust`, `camo_fenderfront`, `camo_fenderrear`, `lights_front`, `lights_rear`, `lights_brake` | `:221`, `:727` | `hiddenselectionsdata.c:9-13`; the script lights `lights_front` and `lights_brake` by their index in this list (`Motorbike_01.c:19-22`, `Motorbike_02.c:20-23`), so a new order needs new numbers there |
| `hiddenSelectionsTextures[]`, `hiddenSelectionsMaterials[]` | one per selection | one per selection | `:222`, `:729`, `:223`, `:728` | `hiddenselectionsdata.c:9-13` |
| `frontReflectorMatOn`, `frontReflectorMatOff`, `brakeReflectorMatOn`, `brakeReflectorMatOff` | an rvmat each | an rvmat each | `:224-227`, `:730-733` | `VehicleLightsComponent.c:77`; the tail light and dashboard materials that `MotorbikeScript.c:117-121` also registers are not declared |
| `fuelCapacity` | 3.5 | 13.5 | `:228`, `:734` (base 50, `:45`) | native; a bike spawned by the economy gets up to 35 % of it (`MotorbikeScript.c:441-448`) |
| `fuelConsumption` | 1.8 | 3.5 | `:229`, `:735` | native |
| `speedGeomActivation`, `speedGeoms[]` | §6 | §6 | `:230`, `:736`, `:231`, `:737` | native |

**`Crew`** (`:67-85`). One rider and two ways on: `pos_driver` and `pos_codriver` are on opposite sides of the bike. For a bike with only `Driver`, see §One-seat motorbikes in `SKILL.md`.

| Field | `Driver` | `CoDriver: Driver` | What it names in the model | Read by |
|---|---|---|---|---|
| `actionSel` | `seat_driver` `:71` | `seat_driver` `:79` | a View Geometry selection, and a Memory point with the same name | native (`CrewPositionIndex`, `Transport.c:197`); `ActionGetInTransport.c:45-66`; `MotorbikeScript.c:492-512` wants the player within 1 m of the Memory point, height ignored |
| `proxyPos` | `crewDriver` `:72` | `crewCoDriver` `:80` | the bone with the crew proxy | native (`CrewTransform`, `Transport.c:218`) |
| `getInPos` | `pos_driver` `:73` | `pos_codriver` `:81` | a Memory point | native (`CrewEntry`, `Transport.c:212`) |
| `getInDir` | `pos_driver_dir` `:74` | `pos_codriver_dir` `:82` | a Memory point | the same |
| `isDriver` | 1 `:75` | 1 `:83` | – | native |

**`SimulationModule.Wheels`** (`:88-106`): the names that `Front` and `Rear` of both bikes inherit.

| Field | `Front` | `Rear` | What it names in the model |
|---|---|---|---|
| `animTurn` | `turnfront` `:93` | `turnback` `:101` | the animation source of the steering; no animation of either vanilla model uses `turnback` |
| `animRotation` | `wheelfront` `:94` | `wheelback` `:102` | the source of the wheel's spin |
| `animDamper` | `damperfront` `:95` | `damperback` `:103` | the source of the suspension |
| `wheelHub` | `wheel_1_damper_land` `:96` | `wheel_2_damper_land` `:104` | a Geometry selection: one box per wheel |
| `inventorySlot` | empty `:92` | empty `:100` | nothing; each bike sets its wheel slot (§2) |

### 2. `SimulationModule`

[EXACT] `:232-347` and `:738-853`. There is no `Axles`: the wheels are in `Wheels: Wheels`, as `Front: Front` and `Rear: Rear`. Both bikes declare the same fields, all native (no script names `SimulationModule`), so this is the whole list. A curve is pairs of x and value; here only its first and last pair, so read the source before you copy one. What the names shared with cars mean is in `dayz-vehicles` `references/vehicle-config-and-modelcfg.md` §3.

| Field | `Motorbike_01` | `Motorbike_02` | Lines |
|---|---|---|---|
| `neutralGearMaxSpeed` | 1.3 | 0.8 | `:234`, `:740` |
| `Steering.tipoverAngle` | §6 | §6 | `:237`, `:743` |
| `Steering.maxSteeringAngle[]` | §6 | §6 | `:238`, `:744` |
| `Steering.maxLeanAngle[]` | §6 | §6 | `:239`, `:745` |
| `Steering.steerIncreaseSpeed[]` | 80 at 0 → 20 at 120 (4 points) | 80 at 0 → 1 at 120 (4 points) | `:240`, `:746` |
| `Steering.steerDecreaseSpeed[]` | 80 at 0 → 20 at 120 (4 points) | 80 at 0 → 35 at 120 (4 points) | `:241`, `:747` |
| `Steering.steerCenteringSpeed[]` | 40 at 0 → 10 at 120 (4 points) | 60 at 0 → 15 at 120 (4 points) | `:242`, `:748` |
| `Steering.leanAngleMultiplier[]` | 1 throughout | 1.5 throughout | `:243`, `:749` |
| `Steering.leanTargetResponsiveness[]` | 2 throughout | 2 throughout | `:244`, `:750` |
| `Steering.leanVelocityResponsiveness[]` | 8 throughout | 8 throughout | `:245`, `:751` |
| `Steering.directControl[]` | §6 | §6 | `:246`, `:752` |
| `Throttle.reactionTime` | 0.15 | 0.15 | `:250`, `:756` |
| `Throttle.defaultThrust` | 0.82 | 0.82 | `:251`, `:757` |
| `Throttle.gentleThrust` | 0.3 | 0.3 | `:252`, `:758` |
| `Throttle.turboCoef` | 1.5 | 2 | `:253`, `:759` |
| `Throttle.gentleCoef` | 0.8 | 0.8 | `:254`, `:760` |
| `Throttle.slopeCoef` | 0.75 | 0.75 | `:255`, `:761` |
| `Brakes.Front.input` | §6 | §6 | `:261`, `:767` |
| `Brakes.Front.pressureBySpeed[]` | 0.85 at 0 → 0.5 at 80 (5 points) | 0.53 at 0 → 0.78 at 120 (6 points) | `:262`, `:768` |
| `Brakes.Front.gentleCoef` | 0.5 | 0.6 | `:263`, `:769` |
| `Brakes.Front.minPressure` | 0.15 | 0.2 | `:264`, `:770` |
| `Brakes.Front.reactionTime` | 0.25 | 0.25 | `:265`, `:771` |
| `Brakes.Front.driverless` | 0.2 | 0.1 | `:266`, `:772` |
| `Brakes.Rear.input` | §6 | §6 | `:270`, `:776` |
| `Brakes.Rear.pressureBySpeed[]` | 0.95 at 0 → 0.1 at 50 (5 points) | 0.63 at 0 → 0.1 at 120 (6 points) | `:271`, `:777` |
| `Brakes.Rear.gentleCoef` | 0.5 | 0.6 | `:272`, `:778` |
| `Brakes.Rear.minPressure` | 0.05 | 0.05 | `:273`, `:779` |
| `Brakes.Rear.reactionTime` | 0.25 | 0.25 | `:274`, `:780` |
| `Brakes.Rear.driverless` | 0.2 | 0.1 | `:275`, `:781` |
| `Aerodynamics.frontalArea` | 0.8 | 1.25 | `:280`, `:786` |
| `Aerodynamics.dragCoefficient` | 0.85 | 0.25 | `:281`, `:787` |
| `Aerodynamics.downforceCoefficient` | 0 | 0 | `:282`, `:788` |
| `Aerodynamics.downforceOffset[]` | 0, 0.2, 0.5 | 0, 0.4, 0.5 | `:283`, `:789` |
| `Engine.torqueCurve[]` | §6 | §6 | `:287`, `:793` |
| `Engine.inertia` | 0.03 | 0.05 | `:288`, `:794` |
| `Engine.frictionTorque` | 1 | 1 | `:289`, `:795` |
| `Engine.rollingFriction` | 0.1 | 0.1 | `:290`, `:796` |
| `Engine.viscousFriction` | 0.5 | 0.5 | `:291`, `:797` |
| `Engine.rpmIdle` | §6 | §6 | `:292`, `:798` |
| `Engine.rpmMin` | 1400 | 1400 | `:293`, `:799` |
| `Engine.rpmClutch` | 1500 | 1700 | `:294`, `:800` |
| `Engine.rpmRedline` | §6 | §6 | `:295`, `:801` |
| `Clutch.maxTorqueTransfer` | 30 | 100 | `:299`, `:805` |
| `Clutch.uncoupleTime` | 0.2 | 0.3 | `:300`, `:806` |
| `Clutch.coupleTime` | 0.6 | 0.2 | `:301`, `:807` |
| `Gearbox.type` | `GEARBOX_MANUAL` | `GEARBOX_MANUAL` | `:305`, `:811` |
| `Gearbox.reverse` | 2.94 | 2.94 | `:306`, `:812` |
| `Gearbox.ratios[]` | §6 | §6 | `:307`, `:813` |
| `Wheels.Front.maxBrakeTorque` | 800 | 2800 | `:313`, `:819` |
| `Wheels.Front.wheelHubMass` | 10 | 10 | `:314`, `:820` |
| `Wheels.Front.wheelHubRadius` | 0.15 | 0.15 | `:315`, `:821` |
| `Wheels.Front.casterOffset` | 0 | 0.038 | `:316`, `:822` |
| `Wheels.Front.casterAngle` | §6 | §6 | `:317`, `:823` |
| `Wheels.Front.Suspension.stiffness` | 5500 | 5150 | `:320`, `:826` |
| `Wheels.Front.Suspension.compression` | 600 | 900 | `:321`, `:827` |
| `Wheels.Front.Suspension.damping` | 1150 | 1900 | `:322`, `:828` |
| `Wheels.Front.Suspension.travelMaxUp` | 0.066 | 0.25 | `:323`, `:829` |
| `Wheels.Front.Suspension.travelMaxDown` | 0.066 | 0.01 | `:324`, `:830` |
| `Wheels.Front.animDamper` | §6 | §6 | `:326`, `:832` |
| `Wheels.Front.inventorySlot` | `Motorbike_01_Wheel_1` | `Motorbike_02_Wheel_1` | `:327`, `:833` |
| `Wheels.Rear.maxBrakeTorque` | 1200 | 3800 | `:331`, `:837` |
| `Wheels.Rear.wheelHubMass` | 10 | 10 | `:332`, `:838` |
| `Wheels.Rear.wheelHubRadius` | 0.15 | 0.15 | `:333`, `:839` |
| `Wheels.Rear.driveRatio` | 10.2789 | 10.2789 | `:334`, `:840` |
| `Wheels.Rear.Suspension.stiffness` | 7000 | 1650 | `:337`, `:843` |
| `Wheels.Rear.Suspension.compression` | 750 | 600 | `:338`, `:844` |
| `Wheels.Rear.Suspension.damping` | 1350 | 800 | `:339`, `:845` |
| `Wheels.Rear.Suspension.travelMaxUp` | 0.058 | 0.313 | `:340`, `:846` |
| `Wheels.Rear.Suspension.travelMaxDown` | 0.043 | 0.187 | `:341`, `:847` |
| `Wheels.Rear.animDamper` | §6 | §6 | `:343`, `:849` |
| `Wheels.Rear.inventorySlot` | `Motorbike_01_Wheel_2` | `Motorbike_02_Wheel_2` | `:344`, `:850` |

- **`Brakes`**: `input` 0 is what `SetBrake` drives, the rear brake, and 1 what `SetHandbrake` drives, the front one (`Motorbike.c:129-139`).
- **Suspension travel has to match the model**: in both vanilla models the damper animations run from −`travelMaxDown` to +`travelMaxUp`, in metres ([vanilla-p3d-anatomy.md](vanilla-p3d-anatomy.md) §2). Change one and the other has to follow.

### 3. `AnimationSources`

[EXACT] Values are `source`, `initPhase`, `animPeriod`. The third column is measured in the vanilla models.

| Source | Declared | Used by an animation of the model | Driven by |
|---|---|---|---|
| `HideDestroyed_1_1`, `_1_2`, `_2_1`, `_2_2` | base class, `:114-137`: `user`, 0, 0.001 | no | nothing in script |
| `AnimHitWheel_1`, `AnimHitWheel_2` | base class, `:138-147`: `Hit` on hitpoints `HitWheel_1` and `HitWheel_2`, `raw = 1` | no | native |
| `damper_1` | both bikes, `:350`, `:856`: `user`, 0.64, 1 | no | nothing in script |
| `damper_2` | both bikes, `:356`, `:862`: `user`, 0.607, 1 | no | nothing in script |
| `SeatDriver` | `Motorbike_01`, `:362`: `user`, 0, 1 | yes, the seat that flips up | `Motorbike_01.c:73, 94, 112`, `ActionAnimateMotorbikeSeat.c:34` |
| `coolant` | `Motorbike_02`, `:868`: `user`, 0, 1 | yes, the temperature needle | nothing in script |

What moves a new bike is not in this block: the engine drives the sources named in `animTurn`, `animRotation` and `animDamper` (§1), and the model needs an animation for each one it uses: neither vanilla model has one for `turnback`.

### 4. `DamageSystem` and `GUIInventoryAttachmentsProps`

[EXACT] `Motorbike_01`, `:369-495`. A number after a name is its coefficient.

| Zone | HP | Passes damage to | Attachments it damages | Lines |
|---|---|---|---|---|
| `GlobalHealth` | 1000 | | | `:371-378` |
| `Chassis` | 1000 | none | none | `:381-394` |
| `Fender` | 200 | none | none | `:395-409` |
| `Engine` | 1000 | none | `SparkPlug` 0.03 | `:410-425` |
| `Front` | 700 | `Engine` 0.75, `Fender` 0.6, `Chassis` 0.8 | `Motorbike_01_Wheel_1` 0.5 | `:426-443` |
| `Reflector_1_1` | 10 | `Front` 1 | `Reflector_1_1` 1 | `:444-461` |
| `Back` | 1000 | `Engine` 0.05, `FuelTank` 0.3 | `Motorbike_01_Wheel_2` 0.1 | `:462-479` |
| `FuelTank` | 400 | none | none | `:480-493` |

[EXACT] `Motorbike_02`, `:875-1022`:

| Zone | HP | Passes damage to | Attachments it damages | Lines |
|---|---|---|---|---|
| `GlobalHealth` | 1000 | | | `:877-884` |
| `Chassis` | 1000 | none | none | `:887-900` |
| `Front` | 1000 | `Engine` 0.8, `FenderFront` 0.1 | `Motorbike_02_Wheel_1` 0.15, `Motorbike_02_ShieldFront` 0.15 | `:901-918` |
| `FenderFront` | 100 | `Engine` 0.5 | none | `:919-936` |
| `Reflector_1_1` | 10 | `Front` 1 | `Reflector_1_1` 1 | `:937-954` |
| `Back` | 1000 | none | `Motorbike_02_Wheel_2` 0.15, `Motorbike_02_ShieldLeft` 0.15, `Motorbike_02_ShieldRight` 0.15 | `:955-972` |
| `FenderRear` | 100 | none | none | `:973-990` |
| `Engine` | 1500 | none | `SparkPlug` 0.03 | `:991-1005` |
| `FuelTank` | 400 | none | none | `:1006-1020` |

- **Whole vehicle**: only `Engine` passes damage to it (`transferToGlobalCoef` 1, `fatalInjuryCoef` 0.001: `:419`, `:1000`, `:413`, `:994`). Every other zone has 0 and −1.
- **`componentNames[]`**: one selection per zone, which both vanilla models have in LOD 1, Memory, View and Fire Geometry: `dmgZone_chassis`, `dmgZone_fender`, `dmgZone_engine`, `dmgZone_front`, `dmgZone_lights_1_1`, `dmgZone_back`, `dmgZone_fuelTank` and `dmgZone_chassis`, `dmgZone_front`, `dmgzone_fenderfront`, `dmgZone_lights_1_1`, `dmgZone_back`, `dmgzone_fenderrear`, `dmgZone_engine`, `dmgZone_fuelTank`. The script lower-cases the config name before it compares (`damagesystem.c:91-92`).
- **Zone names in script**: `Engine` and `FuelTank` (`MotorbikeScript.c:1263-1267`, `MotorBikeHud.c:113-114`, `Transport.c:163`) and `Reflector_1_1`, which takes the health of the headlight fitted in the slot of that name (`MotorbikeScript.c:542-546`). Keep those three names in a new bike.
- **Materials**: `healthLevels[]` has the steps 1.0, 0.7, 0.5, 0.3 and 0.0. The base material stays until 0.7, the `_damage` one is at 0.5 and 0.3 and the `_destruct` one at 0.0. The glass goes to `"hidden"` at 0.0: `Reflector_1_1` of `Motorbike_01` (`:455`), and `Front`, `Reflector_1_1` and `FuelTank` of `Motorbike_02` (`:912`, `:948`, `:1016`). `Engine` of `Motorbike_02` lists materials (`:1001`) but has no `RefTexsMats[]`.

**`GUIInventoryAttachmentsProps`** (`:496-519`, `:1023-1046`): the groups of the inventory screen.

| Group | `Motorbike_01` | `Motorbike_02` | Lines |
|---|---|---|---|
| `Engine` | `SparkPlug` | `SparkPlug` | `:503`, `:1030` |
| `Body` | `Reflector_1_1` | `Reflector_1_1`, `Motorbike_02_ShieldFront`, `Motorbike_02_ShieldLeft`, `Motorbike_02_ShieldRight` | `:510`, `:1037` |
| `Chassis` | `Motorbike_01_Wheel_1`, `Motorbike_01_Wheel_2` | `Motorbike_02_Wheel_1`, `Motorbike_02_Wheel_2` | `:517`, `:1044` |

- Declare it at the level of the vehicle class, next to `DamageSystem`: the script only looks there (`typeattachmentgroupdataholders.c:39-41`). On 1.30.164014 and 1.30.164200 `Motorbike_01` had it inside `DamageSystem`, where that path does not find it. Do not copy that older form.
- A group without `attachmentSlots[]` is dropped (`typeattachmentgroupdata.c:33-37`); `name`, `icon` and `selection` are optional (`:42-55`).

### 5. Wheels, shields and proxies

[EXACT] The four whole wheels inherit `MotorbikeWheel` (`:37`, an empty child of `CarWheel`) and each ruined one inherits its whole wheel. All have `tyreType = 1`, and the slot has the name of the whole wheel's class.

| Class | `radius` | `width` | `tyreOffroadResistance` | `tyreRollResistance` | `tyreGrip` | `tyreRoughness` | `tyreLongitudinalFriction` | `tyreLateralFriction` | Lines |
|---|---|---|---|---|---|---|---|---|---|
| `Motorbike_01_Wheel_1` | 0.29 | 0.06 | 0.7 | 0.01 | 0.85 | 1 | 0.85 | 3 | `:155-172` |
| `Motorbike_01_Wheel_1_Ruined` | 0.22 | 0.2 | 0.02 | 0.7 | 0.25 | 1 | 0.5 | 0.5 | `:173-184` |
| `Motorbike_01_Wheel_2` | 0.29 | 0.14 | 0.7 | 0.008 | 0.85 | 1 | 0.85 | 6 | `:185-202` |
| `Motorbike_01_Wheel_2_Ruined` | 0.22 | 0.2 | 0.02 | 0.8 | 0.35 | 0.5 | 0.5 | 0.5 | `:203-214` |
| `Motorbike_02_Wheel_1` | 0.315 | 0.046 | 0.85 | 0.008 | 0.95 | – | 1.8 | 3.5 | `:535-552` |
| `Motorbike_02_Wheel_1_Ruined` | 0.27 | 0.074 | 0.02 | 0.7 | 0.25 | – | 0.5 | 0.5 | `:553-563` |
| `Motorbike_02_Wheel_2` | 0.315 | 0.068 | 0.85 | 0.008 | 0.95 | – | 1.8 | 7 | `:564-581` |
| `Motorbike_02_Wheel_2_Ruined` | 0.27 | 0.092 | 0.02 | 0.7 | 0.25 | – | 0.5 | 0.5 | `:582-592` |

- `Motorbike_02` also gives its whole wheels a `radiusByDamage[]` curve, 0.34 at 0 → 0.2 at 0.9999 (4 points) (`:543`, `:572`); `Motorbike_01` has none.
- **A new wheel needs its `_Ruined` twin**: the script builds the name `<class>_Ruined`, logs `No config class entry for wheel entity` if there is no such class (`4_World` `inventoryitemtype.c:17-46`) and swaps the wheel for it at 0 health (`inventoryitem.c:215-248`).
- **It also needs two script classes**, as vanilla has: one that extends `MotorbikeWheel` and one that extends `MotorbikeWheel_Ruined` (`inventoryitem.c:476-484`). The burst sound is only for the vanilla names (`inventoryitem.c:301-318`).

`Motorbike_02` has three shields as attachments, `Inventory_Base` items of 500 HP and weight 500: `Motorbike_02_ShieldFront_ColorBase` (`:593-619`), which is the windscreen, and `_ShieldLeft_` (`:639-660`) and `_ShieldRight_` (`:680-701`), which inherit it.

Proxies in `CfgNonAIVehicles` (`:1068-1106`), each `ProxyVehiclePart` with the `model` of the attachment:

| Proxy class | `inventorySlot[]` | Lines |
|---|---|---|
| `ProxyMotorbike_01_wheel_1` | `Motorbike_01_Wheel_1` | `:1071-1075` |
| `ProxyMotorbike_01_wheel_2` | `Motorbike_01_Wheel_2` | `:1076-1080` |
| `ProxyMotorbike_02_wheel_1` | `Motorbike_02_Wheel_1` | `:1081-1085` |
| `ProxyMotorbike_02_wheel_2` | `Motorbike_02_Wheel_2` | `:1086-1090` |
| `ProxyMotorbike_02_windshield` | `Motorbike_02_ShieldFront` | `:1091-1095` |
| `ProxyMotorbike_02_shieldleft` | `Motorbike_02_ShieldLeft` | `:1096-1100` |
| `ProxyMotorbike_02_shieldright` | `Motorbike_02_ShieldRight` | `:1101-1105` |

The ruined wheels have no proxy class of their own here.

### 6. Complete Parameter Table: Motorbike_01 vs Motorbike_02

| Parameter / Block | Physical / functional meaning | Motorbike_01 value | Motorbike_02 value | Who reads / consumes it (Citation) |
|---|---|---|---|---|
| `simulation` | Enfusion physical simulation model | `"motorbike"` | `"motorbike"` | Native engine (`exp\bin\bin\config.cpp:1059`) |
| `speedGeomActivation` | Distance / threshold to toggle hidden geometry | `0.29` | `0.27` | C++ engine (`config.cpp:230, 736`) |
| `speedGeoms[]` | Component array to disable while moving | `{"geotohide"}` | `{"geotohide"}` | C++ engine (`config.cpp:231, 737`) |
| `tipoverAngle` | Critical tipover lean angle | `50.0` | `60.0` | C++ engine / Steering (`config.cpp:237, 743`) |
| `maxLeanAngle[]` | Maximum lean curve by speed (km/h, degrees) | `{1,0,5,8,15,10,30,17,40,22,80,30}` | `{1,0.0,5,8.0,10,12.0,30,20.0,60,30.0,120,40.0}` | C++ engine / Steering (`config.cpp:239, 745`) |
| `maxSteeringAngle[]` | Maximum handlebar steering angle by speed | `{1,40,5,40,15,20,30,5,40,3,80,1}` | `{1,40.0,5,40.0,10,35.0,30,12.0,60,3.0,120,1.0}` | C++ engine / Steering (`config.cpp:238, 744`) |
| `directControl[]` | Rider direct control factor vs auto-balance | `{0.0,1.0, ..., 80.0,0.0}` | `{0.0,1.0, ..., 80.0,0.0}` | C++ engine / Steering (`config.cpp:246, 752`) |
| `Brakes.Front.input` | Input channel assigned to front brake | `1` (handbrake / lever) | `1` (handbrake / lever) | C++ engine / Brakes (`config.cpp:261, 767`) |
| `Brakes.Rear.input` | Input channel assigned to rear brake | `0` (brake / pedal) | `0` (brake / pedal) | C++ engine / Brakes (`config.cpp:270, 776`) |
| `Engine.torqueCurve[]` | Engine torque curve [RPM, Nm] | `{400,0, ..., 7000,0}` (peak 8 Nm at 4500 RPM) | `{400,4, ..., 7000,0}` (peak 36 Nm, plateau 3830-5142 RPM) | C++ engine (`config.cpp:287, 793`) |
| `Engine.rpmIdle` | Revolutions per minute at idle | `1200` | `1300` | `EngineGetRPMIdle()` (`Motorbike.c:151`); value in `config.cpp:292, 798` |
| `Engine.rpmRedline` | Over-rev threshold with mechanical damage | `6000` | `6000` | `EngineGetRPMRedline()` (`MotorbikeScript.c:814`); value in `config.cpp:295, 801` |
| `Gearbox.ratios[]` | Transmission ratios per gear | `{3.93, 2.43, 0.83}` (3 gears) | `{2.5, 1.3, 0.95, 0.55}` (4 gears) | C++ engine / Gearbox (`config.cpp:307, 813`) |
| `Wheels.Front.casterAngle` | Fork forward rake angle (caster in degrees) | `25.0` | `27.0` | C++ engine (`config.cpp:317, 823`) |
| `Wheels.Front.animDamper` | Front suspension animation name | `"damperfront"` | `"damperfront"` | C++ engine / AnimationSources (`config.cpp:326, 832`) |
| `Wheels.Rear.animDamper` | Rear suspension animation name | `"damperback"` | `"damperback"` | C++ engine / AnimationSources (`config.cpp:343, 849`) |
| `NoiseCarHorn.strength` | Acoustic loudness for AI detection when sounding horn | `30.0` | `30.0` | `VehicleHornComponent.c:86` |
| `m_VehicleContactDamageCoef` | Collision damage multiplier to vehicle | `0.03` | `0.035` | `Transport.c:701-704, 760` (1.30.164289 `MotorbikeScript.c:1278`) (`Motorbike_01.c:5`, `Motorbike_02.c:5`) |
| `m_CrewContactDamageCoef` | Collision damage multiplier to occupants | `0.01` (`0.018` on 1.30.164289) | `0.012` | `Transport.c:707-710, 761` (1.30.164289 `MotorbikeScript.c:1279`) (`Motorbike_01.c:6`, `Motorbike_02.c:6`) |
| `GetAnimInstance()` | Animation profile ID in Enfusion graph | `10` (`VehicleAnimInstances.MOTO1`) | `11` (`VehicleAnimInstances.MOTO2`) | `Vehicles.agf:1570`, `VehicleAnimInstances.c:13-14`, `Motorbike_01.c:47` and `Motorbike_02.c:48` |
| `GetTransportCameraDistance()` | 3rd person camera distance (script override, not config key) | `2.5` | `3.0` | `DayZPlayerCameraVehicles.c:279`; value in `Motorbike_01.c:37`, `Motorbike_02.c:38` |
| `GetTransportCameraOffset()` | Camera offset in model space (script override, not config key) | `"0 1.3 -0.25"` | `"0 1.4 -0.3"` | `DayZPlayerCameraVehicles.c:280`; value in `Motorbike_01.c:42`, `Motorbike_02.c:43` |

> **Verified** on 2026-12-27 against 1.30.164484: every value and line of `config.cpp` in this file, with a script, and the citations of game scripts and of `Vehicles.agf`, by reading them. Those that name 1.30.164289 keep the lines of that build. Units and meanings of native fields are not verifiable in the config, and nothing here was tested in game.
