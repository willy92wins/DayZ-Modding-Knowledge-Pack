# Sandstorm: architecture and shelter

Source 1.30 Exp `1.30.164014`. Citations reopened in `exp\`. Native controller is not inspected (exe).

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. What comes from it below is `source_verified`; none of it is `runtime_verified`.

## How to obtain and trigger the phenomenon

`SandstormController` has private constructors (`exp\scripts\scripts\3_Game\Sandstorm.c:12-13`). Alias: `typedef SandstormController Sandstorm` (`:135`). Engine instantiates scripted type:

```c
// [EXACT] exp\scripts\scripts\3_Game\Sandstorm.c:124
	private static event typename GetScriptedType()
	{
		//
		// The following class is present in module 4_World and
		// hence its typename cannot be used directly in 3_Game.
		//
		string className = "ScriptedSandstormController";
		return className.ToType();
	}
```

`Start` / `Stop` are server-only (`Sandstorm.c:20-27`). Server `OnStart`/`OnStop` callbacks forward to `WorldData.WeatherSandstormStart/Stop` (`Sandstorm.c:90-116`). `WorldData.StartSandstorm` sets `m_IsSandstormStartedByWeather` flag and calls `GetSandstorm().Start(timeToGather, true)` (`WorldData.c:477-489`).

Useful native API (all require active storm except `IsActive`/`GetMagnitude` per comments): `GetDirection`, `IsPositionAtEnd`, `GetPosition`, `GetSpeed`, `GetRemainingMovementDuration`, `GetPointOnEdge` (negative distance = interior, per the vanilla comment — see the sign caveat below), `GetIntensity(worldPosition)`, `GetMagnitude` (`Sandstorm.c:32-83`). `GetIntensityForPlayer` is script, not proto (`:78`).

### `GetPointOnEdge`: negative means "the front has not arrived", not "you are inside"

The vanilla comment says `negative distance = interior`, and that holds while the front is still approaching: the
value is the gap left before the edge reaches that point, so it goes negative once the edge is there. When the
front is overhead and moving away it comes back **positive**: the mod's author measured +232 m and +2965 m while
standing in the storm at intensity 1 (tests 2026-12-07) and noted it next to the code
(Moon: moondust/scripts/3_Game/MoonDustPPE.c:44-46).

So use the distance for the approach ramp only, and decide "inside" from the raw intensity at the camera: the mod
tests `GetIntensity(cam) > 0.0005` and the same value drives its grey level
(Moon: moondust/scripts/3_Game/MoonDustPPE.c:56-62). Both the sign rule and that threshold come from
measurements written in a comment, not from a recomputation in the script tree: treat them as a hypothesis and
re-test the logic with the front already past.

### The storm is also a gameplay trigger

An object can key its own sequence to the physical arrival of the front instead of a timer: `GetPointOnEdge`
returning `<= 0` means the front has reached that point, so a one-second server tick can start the sequence
right then (Moon: moonsdc/scripts/5_Mission/MoonDustGatesServer.c:72-101). The mod's cycle per object is
IDLE → SPINUP 60 s → ACTIVE 120 s → IDLE, and the server never calls `GetIntensity`
(Moon: moonsdc/scripts/4_World/MoonDustGates.c:18-22). Latch it per object so each one cycles once per storm,
and clear the latch whenever the storm is no longer active
(Moon: moonsdc/scripts/5_Mission/MoonDustGatesServer.c:74-89). The storm is read straight from
`GetGame().GetWeather().GetSandstorm()`, so the trigger works whatever schedules the storm.

## Intensidad percibida (cobijo)

`GetIntensityForPlayer` (`ScriptedSandstormController.c:142-178`):

1. Head position → `GetIntensity`. If ≤ 0, return 0.
2. `ApplyUndergroundModifier`: `EUndergroundPresence.TRANSITIONING` or `FULL`, fade 1.5 s; also if `playerPos[1] < SurfaceY` attenuates by depth (`MAX_SURFACE_DISTANCE = 2.0`) (`:180-210`). If `HumanCommandVehicle` is present, underground returns early (`:182-184`).
3. If still > 0: `ApplyBuildingCheckModifier` — `MiscGameplayFunctions.IsUnder(..., ObjIntersectIFire)` **and** `IsSoundInsideBuilding()` (`:222-228`).
4. If still > 0: `ApplyVehicleModifier` only if transport `IsAnyInherited({Car})` (`:265`).

Fade:

```c
// [EXACT] exp\scripts\scripts\4_World\Systems\Sandstorm\ScriptedSandstormController.c:15
	private static const float INTERIOR_TRANSITION_DURATION = 1.5; // 1.5 seconds transition
```

```c
// [EXACT] exp\scripts\scripts\4_World\Systems\Sandstorm\ScriptedSandstormController.c:129
	protected void ApplyShelterFade(inout float intensity, bool isCurrentlySheltered, float transitionProgress)
	{
		if (isCurrentlySheltered)
		{
			intensity = Math.Lerp(intensity, 0.0, transitionProgress);
		}
		else
		{
			intensity = Math.Lerp(0.0, intensity, transitionProgress);
		}
	}
```

State per player: `PlayerSandstormData` (`4_World\Systems\Sandstorm\PlayerSandstormData.c`). In MP key is UID; in SP `"-1"` (`ScriptedSandstormController.c:49-58`).

## Cliente: PPE

Client `OnStart` requests `PPERequesterBank.REQ_SANDSTORMEFFECT` and `SetTargetIntensity` (`:310-327`). Postprocess: `PPERequester_SandstormEffect` (`PPERSandstorm.c:1-36`, amber color, saturation, godrays). Material `exp\graphics\graphics\Materials\postprocess\sandstorm.emat:1` shader `SnowEffect`, `ParticlesColor 0.69 0.49 0.29 1` at `:29`.

That near-camera dust layer is drawn by the engine from `Graphics/Materials/postprocess/sandstorm` with the sand
colour built in, and it cannot be repainted from script: setting `ParticlesColor` on the loaded material
(parameter index 36) is accepted and changes nothing on screen — tried mid-storm and at mission load before any
storm (Moon: moondust/scripts/3_Game/MoonDustPPE.c:8-12). The storm wall is yours (its `.ptc` and its
`smoke_fluid_2_color` texture); the dust glued to the camera is not. The only lever left for a grey storm is the
screen: drive `PPEGlow.PARAM_SATURATION` down with the storm, at the price of desaturating everything in view,
props and teleporters included (Moon: moondust/scripts/3_Game/MoonDustPPE.c:19-28, :83-90). The `ParticlesColor`
value above is what the engine draws with, not an input you can set.

## cfgWorlds

```cpp
// [EXACT] exp\dz\DZ\data\config.cpp:968
			class Sandstorm
			{
				soundSets[] = {"SandStorm_Debris_SoundSet","SandStorm_Close_SoundSet","SandStorm_Dist_SoundSet"};
				particlePath = "Graphics/Particles/sandstorm/sandstorm";
			};
```

`particlePath` is not the only key. The block also takes `startPosition[]` and `endPosition[]` in `[x, z]` — no
Y — and the engine walks the front from one to the other. A mod's map class adds exactly those two keys on top of
the vanilla block (Moon: moondust/config.cpp:70-75):

```cpp
class Moon: CAWorld { class Weather: Weather { class Sandstorm: Sandstorm {
    particlePath    = "Moon/moondust/graphics/particles/moondust_storm";
    startPosition[] = {11240, 5120};
    endPosition[]   = {-1000, 5120};
}; }; };
```

Two test runs by the mod's author showed the front does **not** follow the wind — the wind only sets its speed
(Moon: moondust/scripts/5_Mission/MoonDustStorm.c:300-306). To make the dust drift with the front, align the wind
with the direction the engine reports for the storm, `Weather.WindDirectionToAngle(storm.GetDirection())`, and
feed that angle to the wind direction as it is set (`:304-306`). Setting `startPosition` equal to `endPosition`
parks the storm on that spot: that is how to get a local, stationary storm.

## cfggameplay.json

```c
// [EXACT] exp\scripts\scripts\3_Game\CfgGameplayDataJson.c:442
class ITEM_SandstormData : ITEM_DataBase
{
	override void InitServer()
	{
	}
	
	override bool ValidateServer()
	{
		return true;
	}
	
	//-------------------------------------------------------------------------------------------------
	//!!! all member variables must correspond with the cfggameplay.json file contents !!!!
	
	/*!
	* \brief Rate at which the sandstorm should occur.
	* \note Example values: 0 => never occur, 1 => occur at normal rate, 2 => occur twice as frequently.
	*/ 
	float sandstormFrequency = 1.0;
};
```

`CfgGameplayHandler.GetSandstormFrequency()` (`CfgGameplayHandler.c:543-546`) is copied to `WorldDataWeatherSettings.m_sandstormFrequency` in `SetupWeatherSettings` (`WorldData.c:427-442`).

## Wind: capture once, open per storm, restore after

A map whose `cfgweather.xml` pins the wind to 0–0 has to open it for the storm and close it afterwards, and the
trap is capturing the limits at the wrong moment. Capture them **once, at mission start**, never per storm: the
current maximum speed plus the min/max limits of the magnitude and direction phenomena
(Moon: moondust/scripts/5_Mission/MoonDustStorm.c:231-235). Capturing inside a storm stores already-open values,
and a restore that is lost then looks "normal" forever.

- Open: maximum speed first, then the magnitude limits to `0..speed + 10`, then the direction limits to
  `-Math.PI..Math.PI` (Moon: moondust/scripts/5_Mission/MoonDustStorm.c:294-297).
- Apply with the three-argument `Set(value, fadeIn, minDuration)`. The mod parks the magnitude at 0 with a long
  `minDuration` (32768) meaning "stay there until told otherwise"
  (Moon: moondust/scripts/5_Mission/MoonDustStorm.c:346).
- Restore 5 s after the fade-out ends, in this order: magnitude to 0, magnitude limits, direction limits,
  maximum speed (Moon: moondust/scripts/5_Mission/MoonDustStorm.c:353-372).

The restore is scheduled once behind a "pending" flag, so both the scheduled stop and a watchdog can call stop
without restoring twice and interleaving
(Moon: moondust/scripts/5_Mission/MoonDustStorm.c:353-359). `GetWindMagnitude()` is not in the Pack's API
catalogue: it is a `WeatherPhenomenon`, the type that offers `SetLimits` and `Set`
(`skills/dayz-enforce-script-reference/references/verified-api-catalog.md:544-547`).

## Nasdara: weather trigger

In `CalculateWind` bad weather, `sandstormChance = Clamp(8 * m_sandstormFrequency, 0, 100)` (`Nasdara.c:561-575`). If sandstorm results: `m_IsSandstorm = true`, and in OVERCAST `StartSandstorm(phmnTime * WIND_MAGNITUDE_TIME_MULTIPLIER)` (`:318-322`). ChernarusPlus does not call `StartSandstorm`.

[DESIGN] On a custom map without `NasdaraData.CalculateWind`, `sandstormFrequency` does nothing until someone calls `Start` (mission or custom WorldData).

## A moving shelter: the van's cabin inside `IsInPressurizedZone`

Everything above is intensity attenuation inside `ScriptedSandstormController`. "I am inside a sealed habitat" —
`PlayerBase.IsInPressurizedZone()` — is a different question, and a vehicle can answer it, which is how a moving
craft gets breathing, heating and hab-only actions for free. Keep a static registry of your vehicles: insert in the constructor,
remove in the destructor (Moon: moonltv1/scripts/4_World/LTV1.c:78-92), and expose one static query that
distance-culls on squared distances (9 m in the mod) before it asks the craft whether it shelters that player:
doors sealed (both door animation phases below 0.01), engine running, not destroyed, and the player either a crew
member or inside the cabin box (Moon: moonltv1/scripts/4_World/LTV1.c:343-385).

Then a single override puts the vehicle into every vanilla shelter chain at once:

```c
override bool IsInPressurizedZone()
{
    if (super.IsInPressurizedZone()) return true;
    return LTV1.ShelterAt(this);
}
```

(Moon: moonltv1/scripts/4_World/LTV1.c:1643-1649). The client does not run the geometry test: the server
recomputes the answer once a second and pushes it as a synced bool, dirtying the sync only on change
(Moon: moonltv1/scripts/4_World/LTV1.c:82, :217-224), so on a client `IsPressurized()` returns the replicated value
while the server computes it live (Moon: moonltv1/scripts/4_World/LTV1.c:353-359). With that in place the cabin
inherits breathing, the temperature floor (see [life-support-eva.md](life-support-eva.md)) and hab-only actions
without a line of new hazard logic.

One caution: `IsInPressurizedZone()` is called every second per player and again from the temperature and mask
checks, so keep the squared-distance cull ahead of the per-craft test rather than iterating the full registry
blind.
