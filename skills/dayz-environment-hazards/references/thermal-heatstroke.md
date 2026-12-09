# ThermalBias, heat stroke, shadow, and cooling

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. The paragraphs that cite it are `source_verified`; none of them is `runtime_verified`.

## ThermalBiasHandler

Server instance in `PlayerBase` (`exp\scripts\scripts\4_World\Entities\ManBase\PlayerBase.c:339, 426`). Stat `EPlayerStats_current.THERMAL_BIAS`. `Add` does nothing while `m_TemporaryResistanceTime > 0` (`ThermalBiasHandler.c:21-47`). Handler persistence:

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\ThermalBiasHandler.c:67
    void OnStoreSave(ParamsWriteContext ctx)
    {
        ctx.Write(m_TemporaryResistanceTime);
    }

    bool OnStoreLoad(ParamsReadContext ctx, int version)
    {
        if (!ctx.Read(m_TemporaryResistanceTime))
            return false;

        return true;
    }
```

If a `modded class PlayerBase` touches the native stream, it MUST invoke `super.OnStoreSave` / `super.OnStoreLoad` in the same order. Exact caller in `PlayerBase.OnStoreSave` was not located (digest I cited `:941-950`, which is volcano). Contract skill: `dayz-persistence`.

## HeatComfortMdfr → bias (1.30)

Until 1.29 extreme heat could damage health from this modifier. Since 1.30 the **high** heat tick feeds bias; **cold** continues deducting health:

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\PlayerModifiers\Modifiers\HeatComfortMdfr.c:74
		//! Thermal Bias value feeding (based on HeatStroke stages)	
		if (heatComfortValue > PlayerConstants.THRESHOLD_HEAT_COMFORT_PLUS_EMPTY)
		{
			thermalBiasHandler.Add(PlayerConstants.THERMAL_BIAS_POSITIVE_HC_HIGH_INCREMENT * deltaT);
		}
		else if (heatComfortValue > PlayerConstants.THRESHOLD_HEAT_COMFORT_PLUS_CRITICAL)
		{
			thermalBiasHandler.Add(PlayerConstants.THERMAL_BIAS_POSITIVE_HC_MEDIUM_INCREMENT * deltaT);
		}
```

Since 1.30.164289, above `THRESHOLD_HEAT_COMFORT_PLUS_WARNING` a player with water at or above `SL_WATER_HIGH`
and heat comfort at or below `THRESHOLD_HEAT_COMFORT_PLUS_CRITICAL` loses bias through the new `RecoverThermalBias`
(`HeatComfortMdfr.c:104-107, 115-120`), and a conscious player with water between `SL_WATER_NORMAL` and
`SL_WATER_HIGH` gains bias below `0.4 - STAGE_DEACTIVATION_BUFFER` (0.38; 0.4 on 1.30.164200) and loses it at or above
(`:95-103`). That holds the bias near 0.38 only while heat comfort stays at or below
`THRESHOLD_HEAT_COMFORT_PLUS_CRITICAL`: above it the separate feed of `:75-82` adds 0.00032 or 0.0005 × deltaT,
more than the 0.0002 × deltaT taken off, so the bias still rises.

Constantes (`exp\scripts\scripts\3_Game\PlayerConstants.c:206-213`):

| Symbol | Value |
|---|---|
| `THERMAL_BIAS_WASH_HEAD_DECREMENT` | 0.175 |
| `THERMAL_BIAS_WASH_HEAD_TEMPORARY_RESISTANCE_TIME` | 30.0 s |
| `THERMAL_BIAS_POSITIVE_HC_DECREMENT` | 0.0002 (0.0001 until 1.30.164200) |
| `THERMAL_BIAS_POSITIVE_HC_LOW_INCREMENT` | 0.0002 (0.00022 until 1.30.164200) |
| `THERMAL_BIAS_POSITIVE_HC_MEDIUM_INCREMENT` | 0.00032 |
| `THERMAL_BIAS_POSITIVE_HC_HIGH_INCREMENT` | 0.00050 |

## HeatStroke — 4 simultaneous phases per threshold

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\PlayerModifiers\Modifiers\diseases\HeatStroke.c:3
	const int NUMBER_OF_STAGES = 4;
	const float STAGE_THRESHOLDS[NUMBER_OF_STAGES] = {0.0, 0.4, 0.6, 0.85};
```

Since 1.30.164289 the class also declares `STAGE_DEACTIVATION_BUFFER = 0.02` (`HeatStroke.c:5`), used by phase 2 and
by `HeatComfortMdfr`.

IDs: `MDF_HEAT_STROKE1..4` (`eModifiers.c:66-69`). Sync: `MODIFIER_SYNC_HEAT_STROKE` (`ModifiersManager.c:12`).

| Phase | Active if bias | Verified effects |
|---|---|---|
| 1 | `> 0.0` | Drains water 0.35/tick (`HeatStroke.c:77-81`). `OnActivate` empty, and since 1.30.164289 `OnDeactivate` too (`:69-75`); until 1.30.164200 its `OnDeactivate` called `DecreaseDiseaseCount()`. |
| 2 | `> 0.4` | `SYMPTOM_FEVERBLUR`, stamina `DISEASE_PNEUMONIA`, `IncreaseDiseaseCount`, water 0.5, complaints `SYMPTOM_HOT` (`HeatStroke.c:111-143`). Since 1.30.164289 it deactivates below `0.4 - STAGE_DEACTIVATION_BUFFER` = 0.38 (`:87`, `:106-109`), where it deactivated at `<= 0.4`; `OnReconnect` re-runs `OnActivate` (`:119-122`); and its `OnDeactivate` calls `DecreaseDiseaseCount()` (`:124-130`), the only heat-stroke decrement. 1.30.164078 and 1.30.164200 decremented in phase 1's `OnDeactivate` instead (1.30.164014 in both). |
| 3 | `> 0.6` | Vanilla comment: stays active alongside phase 4 (`HeatStroke.c:146`). Water 0.75, cyclic vomiting 70 water / 55 energy, `VOMIT_EXHAUSTION` (`:193-236`). Deactivate uses `<` not `<=` (`:171-173`). |
| 4 | `> 0.85` | Health damage remap 0.01–0.15/tick (0.01–0.35 until 1.30.164200) (`HeatStroke.c:27-29, 314-316`), `SYMPTOM_FAINT`, uncon 5–10 s every 60–120 s, shock 25 (`:19-23, 272-393`). Extra uncon if `thermalBias > 0.75` (`:377`). |

## WashHead and wet clothing

`ActionWashHeadWettingClothesBase.OnFinishProgressServer` (`ActionWashHeadWettingClothesBase.c:49-63`):

- `ReduceAgent(EYES_IRRITATION, 10)` (bottle override 16 in `ActionWashHeadItemContinuous.c:41`; it was 1.6 on 1.30.164289).
- `ThermalBiasHandler.Add(-THERMAL_BIAS_WASH_HEAD_DECREMENT)`.
- `SetTemporaryResistance(30 s)`. Since 1.30.164289 the bias drop and the resistance only happen when no resistance
  is left (`GetTemporaryResistance() <= 0.0`, `ActionWashHeadWettingClothesBase.c:55-60`), so washing again within
  the 30 s neither lowers the bias nor restarts the 30 s, while the irritation drop (`:53`) and the wetting (`:62`)
  still happen; 1.30.164200 restarted the 30 s on every wash (its `Add` was already ignored while the
  resistance ran, `ThermalBiasHandler.c:40-48`).
- Wets slots according to container vs surface map (`ActionWashHeadWettingClothesBase.c:10-43`).

`ActionWashHeadItemContinuous.ActionCondition` accepts any liquid ≠ gasoline (`:32-38`). No `IsFrozen()`. [CHANGELOG] KNOWN ISSUES: frozen bottles.

`ActionWetClothingInHandsBase` wets item in hands and subtracts bias proportional to wet gain (`:44-45`).

## Shadow and sunstroke

Timer: `GameConstants.ENVIRO_TICK_SHADOW_RC_CHECK = 30` (`constants.c:760`). **No** 5 s.

`IsInShadow()` → `m_ShadowPresence` (`Environment.c:526-529`). Update (`:413-422`): if `IsInsideBuilding()` → true; otherwise, `CheckShadowPresence`.

`CheckShadowPresence` (`:665-720`): interior/roof/`Car` → true. Otherwise, capsule 50 m × radius 0.05 toward `-g_Game.GetWorld().GetSunOrMoonDirection()`, layers ITEM_LARGE|BUILDING|VEHICLE|TERRAIN|ROADWAY, `DayZPhysics.CapsuleOverlapBullet`.

### Which mask for "am I covered?" (it is not the shadow mask)

The same `DayZPhysics.RayCastBullet(from, to, mask, ...)` answers different questions depending on the mask, and
its `bool` return means "something was hit" — that is, "covered":

- **Sun on the clothes**: the 50 m capsule towards the sun above, with `ITEM_LARGE|BUILDING|VEHICLE|TERRAIN|ROADWAY`.
  The terrain belongs there because the ray points at the sun and the check is about light, not about roofs.
- **Something overhead** (rain, meteorites, ash): a 30 m ray straight up with `ITEM_LARGE|BUILDING|VEHICLE`
  (Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:307-319). The mod leaves `TERRAIN|ROADWAY` out, so in that
  mod open ground is not cover; that is one mod's choice, not a general rule — without `TERRAIN` the ray stops
  only on objects that carry one of the layers in the mask.
- `ITEM_LARGE` is not only buildings. Any object carrying that layer overhead — a shed, a vehicle, a large crate —
  covers the player.

Cadence matters as much as the mask: the mod's client re-runs the upward ray every 0.5 s (`ROOF_CHECK_SECONDS`),
once from the local player for the damage check and once from each of its five dust emitters around that player,
muting the emitters that are covered (Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:164-165, :461-489). A
30 m ray per frame per player is wasted CPU.

If `!IsInShadow()`, temperature += `GetSunEffectOnTemperature(m_DayTime) * SunProtectionCoef()` (`Environment.c:875-879`; `HeadGearProtectionAgainstSun()` on 1.30.164289). `GetSunEffectOnTemperature` scales by overcast (`WorldData.c:355-360`).

Tabla solar **Nasdara** (`Nasdara.c:67-73`): DAWN 2, MORNING 6, NOON 8, AFTERNOON 4, EVENING 2, DUSK 0, NIGHT 0. ChernarusPlus `Init` no escribe el mapa (`ChernarusPlus.c:31-80`).

`SunProtectionCoef` (`Environment.c:2044-2060`; on 1.30.164289 `HeadGearProtectionAgainstSun`): sums the heat isolation of the clothing in the slots of `m_SunProtectionSlots` (vanilla: `HEADGEAR` only, `:256-259`); if that is above 0, isolation * `HC_EXPOSED_HEAD_TO_SUN` + 0.4, otherwise exposed. On 1.30.164289 the loop returned exposed at the first clothing attachment that was not headgear (1.30.164289 `Environment.c:2037-2065`), so headgear counted only when no other clothing was worn; 1.30.164423 reads the listed slots only.

### World base temperature without a player

`GetGame().GetMission().GetWorldData().GetBaseEnvTemperatureExact(month, day, hour, minute)` gives the world's
reference temperature for a date and time, with the date from
`GetGame().GetWorld().GetDate(year, month, day, hour, minute)`; a HUD rounds it to whole degrees
(Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:3215-3231). That is the value to use when
there is no living body to ask `Environment.GetTemperature()` — a HUD, a zone warning, map balance.

The same HUD avoids asking the world for the clock: it anchors hour and minute once, adds the accumulated
timeslice and wraps at 86400 s before splitting hours, minutes and seconds
(Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:3125-3140, :2546). Its date line is
separate and does call the world: a format string from config with `YYYY`/`MM`/`DD` replaced by the values
`GetWorld().GetDate(...)` returns that frame (`:3157-3185`).

## Motorbike and boat (wind)

`DetermineHeatcomfortBehavior` (`Environment.c:582-634`): `Car` with engine on → comfort 0; `Motorbike` if speed > 20; `Boat` if speed > 15 (`constants.c:792-798`). `SetHeatcomfortDirectly` subtracts comfort with `Easing.EaseInCubic` (`Environment.c:1376-1451`). `BoatScript.GetHeatComfortOverride` exists (digest M); full file was not reopened here — [UNVERIFIED] default value 0.0 cited by digest M `BoatScript.c:100`.

Digest I cited `Environment.c:378-409` and `:891-949` for this wind: those lines are cargo cache and `GetWetDelta`, not motorbike behavior.
