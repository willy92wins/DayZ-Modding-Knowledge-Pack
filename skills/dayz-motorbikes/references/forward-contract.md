# Forward Contract for a New Motorbike

This document establishes the complete specification for creating a new motorbike in DayZ 1.30. Each element is cataloged as `[EXACT]` (verified with citation in vanilla code), `[DESIGN]` (mandatory architectural proposal for modding), or `[UNVERIFIED]` (not directly observable in text sources), and indicates who consumes it.

---

## 1. Configuration Contract (config.cpp)

### Patch Declaration
- [DESIGN] `class CfgPatches { class MiMoto { requiredAddons[] = {"DZ_Data", "DZ_Vehicles_Wheeled", "DZ_Vehicles_Singletrack"}; }; };`
  - *Consumer*: Engine (class load order).

### Main Entity in CfgVehicles
- [EXACT] `class MiMoto: MotorbikeScript` (`exp\vehicles_singletrack\DZ\vehicles\singletrack\config.cpp:215`, in-game `DZ\vehicles\singletrack\config.cpp`).
  - `scope = 2;`
  - `simulation = "motorbike";` (inherited from `Motorbike`, `exp\bin\bin\config.cpp:1059`).
  - `attachments[] = {"SparkPlug", "Reflector_1_1", "MiMoto_Wheel_1", "MiMoto_Wheel_2"};` (`config.cpp:220`).
  - `hiddenSelections[] = {"camo1", "camo_fender", "lights_brake", "lights_front", "lights_rear"};` (`config.cpp:221`).
  - `speedGeomActivation = 0.29;` and `speedGeoms[] = {"geotohide"};` (`config.cpp:230-231`).
  - *Consumer*: Enfusion engine and `VehicleLightsComponent.c`.

### `class Crew` Block
- [EXACT] `Driver` and `CoDriver: Driver` (`config.cpp:67-85`), each with `actionSel`, `proxyPos`, `getInPos`, `getInDir` and `isDriver = 1`. The values, and what each one names in the model, are in [config-contract.md](config-contract.md) §1.
  - *Consumer*: `ActionGetInTransport.c:81-100` and `Transport.CrewMember()`.

### `class SimulationModule` Block
- [EXACT] 2-wheel structure without `Axles` (`config.cpp:232-347`):
  - `class Steering`: `tipoverAngle = 50.0;`, curves `maxSteeringAngle[]`, `maxLeanAngle[]`, `steerIncreaseSpeed[]`, `directControl[]`.
  - `class Throttle`: `reactionTime = 0.15;`, `defaultThrust = 0.82;`, `slopeCoef = 0.75;`.
  - `class Brakes`:
    - `class Front { input = 1; pressureBySpeed[] = {0,0.85, ...}; };` (front brake lever).
    - `class Rear { input = 0; pressureBySpeed[] = {0,0.95, ...}; };` (rear brake pedal).
  - `class Aerodynamics`: `frontalArea = 0.8;`, `dragCoefficient = 0.85;`.
  - `class Engine`: `torqueCurve[]`, `rpmIdle = 1200;`, `rpmMin = 1400;`, `rpmRedline = 6000;`.
  - `class Clutch`: `maxTorqueTransfer = 30;`, `uncoupleTime = 0.2;`, `coupleTime = 0.6;`.
  - `class Gearbox`: `type = "GEARBOX_MANUAL";`, `ratios[] = {3.93, 2.43, 0.83};`, `reverse = 2.94;`.
  - `class Wheels: Wheels`:
    - `class Front: Front`: `maxBrakeTorque = 800;`, `wheelHubMass = 10;`, `casterAngle = 25.0;`, `animDamper = "damperfront";`, `inventorySlot = "MiMoto_Wheel_1";`, `class Suspension { stiffness = 5500; compression = 600; damping = 1150; travelMaxUp = 0.066; travelMaxDown = 0.066; };`.
    - `class Rear: Rear`: `maxBrakeTorque = 1200;`, `wheelHubMass = 10;`, `driveRatio = 10.2789;`, `animDamper = "damperback";`, `inventorySlot = "MiMoto_Wheel_2";`, `class Suspension { stiffness = 7000; compression = 750; damping = 1350; travelMaxUp = 0.058; travelMaxDown = 0.043; };`.

### Animation Sources (`AnimationSources`)
- [EXACT] The wheels, the steering and the suspension are not declared here: the engine drives the sources that `class Wheels` names (`config.cpp:88-106`), and the model needs an animation for each one it uses (§3.A).
- [DESIGN] Declare only the sources that your script moves. With a flip-up seat that is `SeatDriver` (`source = "user"; initPhase = 0; animPeriod = 1;`, `config.cpp:362`).
- [EXACT] The vanilla bikes also declare `damper_1` and `damper_2`, and inherit `HideDestroyed_*` and `AnimHitWheel_*` from the base class (`config.cpp:112-148, 348-368`). No animation of their models uses any of them ([config-contract.md](config-contract.md) §3).

### Damage System (`DamageSystem`)
- [EXACT] Define `GlobalHealth` (1000 HP) and DamageZones of `Motorbike_01` (on 1.30.164484 `config.cpp:369-495`), and `GUIInventoryAttachmentsProps` next to `DamageSystem`, not inside it (`:496-519`; [config-contract.md](config-contract.md) §4):
  - `Chassis`: 1000 HP, `componentNames[] = {"dmgZone_chassis"}`.
  - `Fender`: 200 HP, `componentNames[] = {"dmgZone_fender"}` (transfer target for `Front`).
  - `Engine`: 1000 HP, `transferToGlobalCoef = 1;`, `inventorySlots[] = {"SparkPlug"}`.
  - `Front`: 700 HP, transfers to Engine, Fender, and Chassis.
  - `Back`: 1000 HP, transfers to Engine and FuelTank.
  - `Reflector_1_1`: 10 HP, transfers to Front.
  - `FuelTank`: 400 HP, `componentNames[] = {"dmgZone_fuelTank"}`.

### Horn Noise
- [EXACT] `class NoiseCarHorn { strength = 30.0; type = "sound"; };` (`config.cpp:149-153`).
  - *Consumer*: `VehicleHornComponent.c:86` (`LoadFromPath`).

### Wheel Classes in CfgVehicles and Proxies in CfgNonAIVehicles
- [EXACT] Front and rear wheels derived from `MotorbikeWheel` (`config.cpp:155-214`):
  - Define `radius`, `width`, `tyreRollResistance`, `tyreRoughness`, `tyreLongitudinalFriction`, `tyreLateralFriction`.
  - Create ruined wheel classes `_Ruined`.
- [EXACT] Proxies in `CfgNonAIVehicles` (`config.cpp:1068-1090`):
  - `class ProxyMiMoto_wheel_1: ProxyVehiclePart { model = "MiMod\data\proxy\mimoto_wheel_1.p3d"; inventorySlot[] = {"MiMoto_Wheel_1"}; };`, following the vanilla pattern of `config.cpp:1071-1075`.

---

## 2. Script Contract (4_World)

The Enforce Script class in `scripts/4_World/Entities/Vehicles/MiMoto.c`:

```c
class MiMoto extends MotorbikeScript
{
    void MiMoto()
    {
        // [EXACT] Collision coefficients calibrated not to instantly kill the player
        m_VehicleContactDamageCoef = 0.03;   // exp\scripts\scripts\4_World\Entities\Vehicles\InheritedMotorbikes\Motorbike_01.c:5
        m_CrewContactDamageCoef    = 0.01;   // Motorbike_01.c:6 (0.018 on 1.30.164289)

        // [EXACT] Engine SoundSet string binding (from exp\sounds_hpp\DZ\sounds\hpp\config.cpp:99196-99221)
        m_EngineStartOK   = "Motorbike_01_engine_start_SoundSet";
        m_EngineStartFuel = "Motorbike_01_engine_failed_start_fuel_SoundSet";
        m_EngineStop      = "Motorbike_01_engine_stop_SoundSet";
        m_EngineStopFuel  = "Motorbike_01_engine_stop_fuel_SoundSet";

        // [EXACT] Lights and horn registration in modular components
        m_LightsComponent.RegisterLight("Front", new VehicleLightData(new Motorbike_01LightProfileFront()));
        m_LightsComponent.RegisterLight("Rear",  new VehicleLightData(new Motorbike_01LightProfileRear()));
        m_HornComponent.RegisterSound(VehicleHornMode.SHORT, "Motorbike_01_Horn_Short_SoundSet");
        m_HornComponent.RegisterSound(VehicleHornMode.LONG,  "Motorbike_01_Horn_SoundSet");

        // [EXACT] Engine block position in model space
        SetEnginePos("0 0.3 -0.06"); // Motorbike_01.c:27
    }

    // [EXACT] Rider animation profile in Vehicles.agf (10 = MOTO1, 11 = MOTO2)
    override int GetAnimInstance()
    {
        return VehicleAnimInstances.MOTO1; // Motorbike_01.c:47
    }

    // [EXACT] Subida y bajada direccional (izquierda / derecha)
    override bool HasDirectionalInOutAction()
    {
        return true; // Motorbike_01.c:52
    }

    // [EXACT] Motorbike_01.c:55-66: conductor (posIdx 0) -> 0 = GetIn_L, 1 = GetIn_R; resto de plazas -> 0
    override int GetSeatAnimationTypeDirectional(int posIdx, int directionIndex)
    {
        if (posIdx == 0)
        {
            if (directionIndex == 0)
                return 0;
            else
                return 1;
        }

        return 0;
    }

    // [EXACT] 3rd person camera parameters (ID 32)
    override float GetTransportCameraDistance()
    {
        return 2.5; // Motorbike_01.c:37
    }

    override vector GetTransportCameraOffset()
    {
        return "0 1.3 -0.25"; // Motorbike_01.c:42
    }

    // [EXACT] Magneto / kick-start bike: needs no battery to start
    override bool NeedElectricitySourceDevice()
    {
        return false; // Motorbike_01.c:32
    }
}
```

---

## 3. WHAT NEEDS TO BE MEASURED IN THE P3D

The modder **must measure** the following elements on their 3D model before compiling the addon, using `dayz-p3d-audit` or `py3d` tools. What the two vanilla models have in each place is in [vanilla-p3d-anatomy.md](vanilla-p3d-anatomy.md).

### A. Skeleton Bones in `model.cfg`
1. **`drivewheel` [MANDATORY]**: The front fork and handlebars must have this exact name. `MotorbikeScript.c:1125` executes `GetBoneIndex("drivewheel")` to attach the headlight cone. If the bone is named differently, the headlight will not rotate with steering.
2. **`damperfront` and `damperback`**: names passed by config in `animDamper` (`config.cpp:95, 103`). They are animation sources, so `model.cfg` needs an animation that uses each: in the vanilla models `damperfront` slides the bone `damper_1` and `damperback` turns `damper_2`, the swingarm (`vanilla-p3d-anatomy.md` §2).
3. **`wheelfront`/`wheelback` and `turnfront`**: the sources of the wheel's spin (`animRotation`) and of the steering (`animTurn`), on `wheel_1`, `wheel_2` and `drivewheel`. For the rear wheel the config also names `turnback` (`config.cpp:101`), which no vanilla animation uses.

### B. Required Memory Points in LOD Memory
Names verified in script: lights `MotorbikeScript.c:69-71`, `engine` `:139-140` (1.30.164289 `:181`), `ptcExhaust_end`/`ptcExhaust_start` `:184, 188`, `ptcDustPos`/`ptcEnginePos` `:200-201`, `refill` `Transport.c:121-122` and `ActionFillFuel.c:13`; crew points come from `class Crew` (`config.cpp:67-85`).
1. **Lights**:
   - `light_1_1` (headlight origin) and `light_1_1_dir` (normal vector where headlight focuses).
   - `light_1_2_reverse` (origin for rear tail and brake light).
2. **Crew and Mounting**:
   - `seat_driver`: the script wants the player within 1 m of it (`MotorbikeScript.c:492-512`). It is also the View Geometry selection for the cursor.
   - `pos_driver` and `pos_driver_dir` (position and orientation where player walks to get on).
   - `pos_codriver` and `pos_codriver_dir`.
   - `crewDriver` and `crewCoDriver` are not Memory points: they are the bones of the two crew proxies, in the visual LODs and in View and Fire Geometry.
3. **Particle Effects (VFX)**:
   - `engine` (position for water drowning detection).
   - `ptcExhaust_start` and `ptcExhaust_end` (exhaust smoke emission vector).
   - `ptcEnginePos` (smoke from overheated or ruined engine). Neither vanilla bike has it, so theirs starts at the model's origin (`VehicleVFXComponent.c:115-121`).
   - `ptcDustPos` (dust cloud kicked up behind vehicle).
4. **Refueling**:
   - `refill` (fuel cap position consumed by `ActionFillFuel`), and a View Geometry selection with the same name, which is what the player has to look at (`ActionFillFuel.c:54-62`).

### C. Geometric LODs
1. **LOD Geometry**:
   - Main chassis collision boxes.
   - `wheel_1_damper_land` and `wheel_2_damper_land`, one box each: the `wheelHub` of each wheel (`config.cpp:96, 104`).
   - Selection `geotohide` with the lower boxes of the body, toggled at speed by `speedGeomActivation`. It is not the kickstand, which has no box in either vanilla model (`vanilla-p3d-anatomy.md` §4).
2. **LOD View Geometry**:
   - Convex for occlusion calculation and proxy positioning on server.
3. **LOD Fire Geometry**:
   - Components named `dmgZone_chassis`, `dmgZone_fender`, `dmgZone_engine`, `dmgZone_front`, `dmgZone_back`, `dmgZone_fuelTank`, `dmgZone_lights_1_1` paired with `DamageSystem` damage zones.
4. **LOD ViewPilot (res 1100, a visual LOD)**, optional:
   - None on the vanilla motorbikes (`vanilla-p3d-anatomy.md`, parsed from their ODOLs, not checked in game).
   - Add one only for geometry meant for the seat alone, such as closures over the gaps the rider sees through the fairing (`dayz-vehicles` `references/proxies-and-get-in.md`, SP-469).
