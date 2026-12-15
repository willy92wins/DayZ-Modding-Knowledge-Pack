---
name: dayz-environment-hazards
description: >
  Use when: sandstorm, sandstormFrequency, ScriptedSandstormController, shelter
  fade, ThermalBias, heat stroke, HeatStroke, IsInShadow, oil pit, OilPitArea,
  silicosis, irritated eyes, DEF_DUST_PARTICLE, AGT_AIRBOURNE_SOLID, Nasdara,
  Badlands, WashHead, solar exposure, environmental hazard. Not particle .ptc/.emat
  authoring: dayz-particles. Not worn-model clothing: dayz-clothing. Not character
  import: dayz-characters. Not player stream layout: dayz-persistence. Not AI noise
  multipliers: dayz-ai-patterns. Not vehicle VFX components: dayz-vehicles.
---

# DayZ Environment Hazards (1.30)

DayZ 1.30 (written on Experimental build 1.30.164014, re-checked on stable 1.30.164200, 1.30.164289 and 1.30.164423) adds native environmental hazards: hybrid engine+script sandstorm (`Weather.GetSandstorm()`, `exp\scripts\scripts\3_Game\Weather.c:210` and `exp\scripts\scripts\3_Game\Sandstorm.c:6-135`), exposure with shelter fade in `ScriptedSandstormController`, heatstroke via `ThermalBiasHandler` accumulator (high heat no longer kills from `HeatComfortMdfr`), eye irritation and silicosis via `AGT_AIRBOURNE_SOLID`, `OilPitArea` oil pits, dust via `SurfaceInfo`, and sunstroke with `IsInShadow`. The Nasdara world (DLC Badlands, `appId = 3816030`) brings sand weather and solar tables, but on 1.30.164014 `data_nasdara.pbo` was a 6-file stub (what 1.30.164200 installs: "Status in 1.30 stable", item 1).

All evidence is `source_verified` against extracted text. No behavior is declared `runtime_verified`.

## Family selector

| Case | Skill / reference | Files |
|---|---|---|
| Activate or balance sandstorm in custom world | **This skill** | [references/sandstorm-shelter.md](references/sandstorm-shelter.md) |
| Heatstroke, shadow, WashHead, motorbike/boat in wind | **This skill** | [references/thermal-heatstroke.md](references/thermal-heatstroke.md) |
| Masks, glasses, silicosis, eye irritation | **This skill** + `dayz-clothing` for item | [references/ppe-agents.md](references/ppe-agents.md) |
| Ceiling dust, kickup, wheel `.ptc` | `dayz-particles` (VFX detail) + link here | [references/dust-oilpit-nasdara.md](references/dust-oilpit-nasdara.md) |
| Oil pit / `EffectArea` 1.30 | **This skill** | [references/dust-oilpit-nasdara.md](references/dust-oilpit-nasdara.md) |
| Nasdara / Badlands / mouflon-dog-lizard | **This skill** (map stub) | [references/dust-oilpit-nasdara.md](references/dust-oilpit-nasdara.md) |
| `PlayerBase` + `ThermalBiasHandler` stream | `dayz-persistence` | `ThermalBiasHandler.c:67-78` |
| `AIParams.sandstormToNoiseMultiplier` | `dayz-ai-patterns` | `exp\dz\DZ\data\aiconfigs\config.cpp:19-27` |
| PPE requester registration and lifetime (missing or stuck screen effect) | **This skill** | [references/ppe-requester-lifecycle.md](references/ppe-requester-lifecycle.md) |

Recommendation: a new environmental hazard inherits the vanilla pattern (`EffectArea` + synced trigger, or `Weather.GetSandstorm().Start` in `WorldData`). Do not reuse direct damage from `HeatComfortMdfr` for extreme heat: that path no longer exists in 1.30. When there is no vanilla pattern to inherit, the three shapes under [Recipes for a hazard with no vanilla pattern](#recipes-for-a-hazard-with-no-vanilla-pattern) cover most cases.

## Day-0 critical path for sandstorm + heat in a custom world

1. [EXACT] **Access to phenomenon**: controller is not instantiated in script. On server: `GetGame().GetWeather().GetSandstorm().Start(duration, false)` / `.Stop(duration, false)` (`Sandstorm.c:12-27`, `Weather.c:210`).
   ```c
   // [EXACT] exp\scripts\scripts\3_Game\Weather.c:210
   	proto native Sandstorm GetSandstorm();
   ```
2. [EXACT] **World config**: `class Sandstorm` block with SoundSets and `particlePath` in `cfgWorlds` (`exp\dz\DZ\data\config.cpp:968-972`).
3. [EXACT] **JSON frequency**: `"SandstormData": { "sandstormFrequency": 1.0 }` (`CfgGameplayDataJson.c:442-460`). `0` disables weather-triggered storms; `2` doubles probability on Nasdara (`WorldData.c:427-442`, `Nasdara.c:563-575`).
4. [DESIGN] **WorldData**: if you want automatic storms like Nasdara, copy the `CalculateWind` + `StartSandstorm` pattern (`Nasdara.c:318-322, 561-575`). ChernarusPlus does not start sandstorm in its `WeatherOnBeforeChange`.
5. [EXACT] **Shelter**: intensity per player is `GetIntensity(head)` attenuated over 1.5 s if underground, interior (roof **and** `IsSoundInsideBuilding`) or `Car` (`ScriptedSandstormController.c:15, 142-178, 213-248, 250-282`). Motorbike and boat do **not** count as shelter.
6. [EXACT] **PPE**: mask `DEF_DUST_PARTICLE_BREATH` against silicosis; eyewear/mask/NVG `DEF_DUST_PARTICLE_EYES` against irritation (`constants.c:545-550`, `PluginTransmissionAgents.c:414-437`).
7. [EXACT] **Heat**: `HeatComfortMdfr` feeds `ThermalBiasHandler.Add` above comfort thresholds (`HeatComfortMdfr.c:74-112`). The 4 phases of `HeatStroke` read `GetThermalBiasHandler().Get()` (`HeatStroke.c:4, 59-62`).
8. [DESIGN] **Shadow and sunstroke**: `CheckShadowPresence` every `ENVIRO_TICK_SHADOW_RC_CHECK` (30 s, not 5) (`constants.c:760`, `Environment.c:413-422, 672-727`). The +2/+6/+8 °C table is in `NasdaraData.Init`, not ChernarusPlus.
9. [DESIGN] **Economy / CE**: register `OilPitArea` zones via `cfgeffectarea.json` like any `EffectArea`. Detail in [references/dust-oilpit-nasdara.md](references/dust-oilpit-nasdara.md).

## The eleven invariants that break an environmental hazard

### 1. Only `Car` (closed) cancels sandstorm; motorbike and boat do not
- **Symptom**: motorbike rider keeps squinting and accumulating silicosis inside storm.
- **Cause**: `ApplyVehicleModifier` requires `transport.IsAnyInherited({Car})` (`ScriptedSandstormController.c:265`).
- **Remedy**: do not assume generic vehicular shelter. For a custom closed vehicle, inherit from `Car` or override `GetIntensityForPlayer`.

### 2. Interior = roof **and** building sound
- **Symptom**: being under an eave or a `CrashBase` does not turn off the storm.
- **Cause**: `isCurrentlyInside = (isUnderRoof && isInInterior)` and `EXCLUDED_SHELTER_TYPES = {CrashBase, Plant}` (`ScriptedSandstormController.c:20, 222-228`).
- **Remedy**: modded buildings must trigger `IsSoundInsideBuilding()` and have `ObjIntersectIFire` geometry for `IsUnder`.

### 3. Lethal heat no longer lives in `HeatComfortMdfr`
- **Symptom**: a 1.29 mod trimming heat damage in `HeatComfortMdfr` stops doing anything (player still dies from `HeatStrokePhase4`).
- **Cause**: high heat tick calls `thermalBiasHandler.Add(...)` (`HeatComfortMdfr.c:74-112`). Health damage is in `HeatStrokePhase4Mdfr.OnTick` (`HeatStroke.c:314-316`).
- **Remedy**: balance `PlayerConstants.THERMAL_BIAS_*` (`PlayerConstants.c:206-213`) or `HeatStroke` phases. Cold still subtracts health in same modifier (`HeatComfortMdfr.c:62-71`).

### 4. `HeatStrokePhase1` breaks sickness badge (until 1.30.164200)
- **Symptom** [CHANGELOG / confirmed in script]: sickness icons do not reappear.
- **Cause** (1.30.164078 and 1.30.164200): empty `OnActivate` and `OnDeactivate` calls `DecreaseDiseaseCount()` (1.30.164200 `HeatStroke.c:68-75`). The only increment is phase 2's `OnActivate` and phase 2's `OnDeactivate` does not decrement (1.30.164200 `HeatStroke.c:110-123`), so the counter balances only when phase 2 activates once per phase 1 episode: phase 1 alone nets −1 and each further phase 2 activation nets +1. `ImmuneSystemMdfr` only refreshes `NTF_SICK` when `HasDisease()` changes (`ImmuneSystem.c:44-55`, `PlayerBase.c:1119-1122`).
- **Fixed in 1.30.164289**: phase 1's `OnDeactivate` is empty (`HeatStroke.c:73-75`) and phase 2's decrements (`HeatStroke.c:124-130`). On an older build, or if modding the phases, keep each `IncreaseDiseaseCount` and its `DecreaseDiseaseCount` in the same phase.

### 5. Respiratory PPE ≠ Eye PPE
- **Symptom**: eyewear prevents silicosis, or a mask without `DEF_DUST_PARTICLE_EYES` does not prevent squinting.
- **Cause**: `AGT_AIRBOURNE_SOLID` uses MASK for `SILICOSIS` and EYEWEAR|MASK|NVG for `EYES_IRRITATION` (`PluginTransmissionAgents.c:414-437`). Squint checks `DEF_DUST_PARTICLE_EYES` (`SquintState.c:25-39`).
- **Remedy**: declare both defenses in item config. Cache depth = 2 (`GetProtectionLevelCachedEquipment` `PluginTransmissionAgents.c:577-582`).

### 6. `OnCEUpdate` is no longer the `EffectArea` tick
- **Symptom**: custom area does not resize particles / does not iterate.
- **Cause**: `EffectArea` overrides `OnCEIterate(float currentTime, float elapsedTime)` (`EffectArea.c:191-195`). Changelog: `OnCEUpdate` obsolete.
- **Remedy**: override `OnCEIterate`. `SpawnParticles` anchors to `SurfaceRoadY` (`EffectArea.c:414-417`).

### 7. `Surface.GetStepsParticleID` / `EffWheelSmoke.SetSurface` are obsolete
- **Cause**: `Surface.c:64-73`, `WheelSmoke.c:32-35`. The 1.30 pipeline passes `SurfaceInfo` (`VehicleVFXComponent.c:177-186`, `VehicleDust.c:25-35`).
- **Remedy**: `SurfaceInfo.GetByName(...).GetStepParticleId()` and `SelectFromSurface`. VFX detail in `dayz-particles`.

### 8. Oil pit only deals damage in `BURNING` state
- **Cause**: random delay 3–10 s (`OilPitArea.c:10-11, 52-60`). `HeatDamage` 20.0 damage every 1 s (`OilPitTrigger.c:7-8, 53-70`).
- **Remedy**: wait for `AddState(EOilPitState.BURNING)` or trigger seems inert.

### 9. Shadow is not a raycast every 5 s
- **Cause**: `ENVIRO_TICK_SHADOW_RC_CHECK = 30` (`constants.c:760`). Capsule 50 m × 0.05 m towards `-GetSunOrMoonDirection()` (`Environment.c:686-726`). Interior, roof or `Car` force shadow true (`:674-683`).
- **Remedy**: do not copy "5 seconds" from digests; measure with 30 s timer.

### 10. `Weather.GetNoiseReductionByWeather()` does not govern AI
- **Causa**: marcado `[Obsolete]`; el nativo usa `AIParams` incluyendo `sandstormToNoiseMultiplier = 10.0` (`Weather.c:407-467`, `aiconfigs\config.cpp:19-27`).
- **Remedio**: HUD/mods → `GetNoiseReductionByWeatherEx(object)`. Infectados → config `AIParams`. Skill hermana: `dayz-ai-patterns`.

### 11. A pulsing hazard clamps a pool to a floor; it never subtracts
- **Symptom**: an "atmospheric pressure" pulse knocks someone out, or kills the weakest player, and the event cannot be balanced: the same pulse is harmless at full health and lethal at 30.
- **Cause**: subtracting shock from every player on every pulse compounds with whatever else is running, so the event's danger depends on the order of the day rather than on its intensity.
- **Remedy**: compute a floor that follows intensity and clamp to it: while `floor < pb.GetHealth("", "Shock")`, set the pool to the floor, and do nothing otherwise. The mod runs 95 at idle and 27 at peak, and its own comment puts the unconsciousness threshold at 25 (Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:25-27, :241-261). Read that threshold as the mod author's figure, not a vanilla constant, and measure it on your build before leaning on it. Keep the floor a few points above the threshold so the event can never be what puts a player under, skip players in the arrival area (`:253-254`), and let shock recover on its own afterwards.

## Recipes for a hazard with no vanilla pattern

The vanilla hazards above are `EffectArea` + trigger or a `WorldData` weather path. When the hazard has no vanilla
counterpart, one of these three shapes covers most of it.

### A timer and a synced bool: the out-of-bounds box

No trigger and no volume: a gameplay category `Timer` on the player runs every 1.0 s, compares the X/Z position
against four fixed limits (300..9700 on the mod's world, 1.5 damage per tick) and calls `SetSynchDirty()` **only**
when the boolean flips; the damage is a flat `AddHealth("", "Health", ...)` on the health route while outside, not
`ProcessDirectDamage` (Moon: core/scripts/4_World/entities/player/lifesupport.c:150-167, :213-224). The client does
the visual half in `OnVariablesSynchronized`, starting and stopping a dedicated requester from the synced bool
(Moon: core/scripts/4_World/entities/player/lifesupport.c:226-246). Copy it for any "forbidden area" that needs a
warning and a slow bleed rather than an instant consequence.

### A surface-gated action with environmental wear

`player.GetSurfaceType()` returns the name of the `CfgSurfaces` entry under the player, so comparing that name to a
custom surface turns a vanilla action into a terrain-specific one with no trigger and no target class: the mod
re-aims the vanilla dig action at a regolith surface (Moon: core/scripts/4_World/actions/actiondigregolith.c:8-24).
On completion it spawns the tool's yield at `GetCursorHitPos()`, falling back to 0.8 m in front of the player when
the hit position is `vector.Zero`, places it on the surface, and charges the tool through
`MiscGameplayFunctions.DealEvinronmentAdjustedDmg(tool, player, 4)` instead of a flat `AddHealth`, so clothing and
environment buffs apply to the wear (Moon: core/scripts/4_World/actions/actiondigregolith.c:26-48).

### Periodic weather damage, server-side

A hazard that damages on a cadence ticks on a random timer, never per frame: schedule the first tick with
`CallLater` at `RandomIntInclusive(15000, 25000)`, and let the tick re-schedule itself while the event is active
(Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:277-305). Per living, unsheltered player it takes 3.27 health,
queues one heavy-pain symptom through `GetSymptomManager().QueueUpPrimarySymptom`, then walks
`AttachmentCount()`/`GetAttachmentFromIndex(i)`, casts each to `Clothing` and takes 2.36 from it
(Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:321-343, :172-176). Server only, no RPC: the client just sees
health and symptoms replicate. Queueing the symptom is the cheap way to add pain without touching the damage
system, and the `IsAlive()` guard comes first — otherwise corpses in the players array keep taking ticks.

## How to verify

1. **Offline linter**: `python <KNOWLEDGE_PACK>/tools/dayz-script-validator/scripts/script_validator.py <addon_root>`. Gate `len(errors) == 0`.
2. **In-game ladder** (DayZ-MCP or Diag `-filePatching`):
   - **Weather spawn**: on server, `GetGame().GetWeather().GetSandstorm().Start(5, false)`. Client must receive PPE `REQ_SANDSTORMEFFECT` (`ScriptedSandstormController.c:310-327`).
   - **Shelter**: enter a building with `IsSoundInsideBuilding`; intensity → 0 in 1.5 s. Mount a motorbike: intensity must NOT go to 0. Enter a `Car`: yes.
   - **PPE**: with dust mask, no cough or silicosis; with glasses, no squint.
   - **Heat**: sustained high heatcomfort must raise `ThermalBias` and activate `MDF_HEAT_STROKE1..4`.
   - **WashHead**: reduces 10 `EYES_IRRITATION` (16 from a bottle; 1.6 on 1.30.164289) and applies resistance for 30 s (`ActionWashHeadWettingClothesBase.c:46-63`, `ActionWashHeadItemContinuous.c:41`); since 1.30.164289 a wash while the resistance runs no longer lowers the bias or restarts the 30 s, but it still reduces the irritation and wets the clothes (`ActionWashHeadWettingClothesBase.c:53-62`).
   - **Oil pit**: wait 3–10 s; then 20 HeatDamage/s and `OIL_FIRE1`/`OIL_FIRE2` particles.
3. **RPT** [UNVERIFIED texts]: search for `ThermalBiasHandler`, `Sandstorm`, `Could not get players sandstorm data`.

## Status in 1.30 stable (re-checked on 1.30.164200)

Work-in-progress aspects first seen in the Experimental code (1.30.164014), re-checked on stable 1.30.164200 on 2026-10-28:

1. **Nasdara map files** (changed on 1.30.164200): on 1.30.164014 `data_nasdara.pbo` had 6 files (`work\pbo-listing-diff.txt:487`) and there was no `.wrp` or navmesh for the map. 1.30.164200 installs `nasdara\addons\` with 24 PBOs and `worlds_nasdara.ebo`: `worlds_nasdara_nav.pbo` holds `navmesh.nm`, `worlds_nasdara_ce.pbo` the CE files (34 `.xml`, 4 `.json`, `areaflags.map`), and `data_nasdara.pbo` has 8 files (the same 6 plus `mud_brick_impenetrable.bisurf` and `.rvmat`). No PBO lists a `.wrp`; as with Sakhal (`sakhal\Addons\worlds_sakhal.ebo`), the world is presumably in the encrypted `.ebo`, which was not opened. The 1.30.164200 dedicated server ships the mission `mpmissions\dayzOffline.nasdara`. The map was not loaded in game.
2. **Wash Head with frozen bottle** (unchanged on 1.30.164200): `ActionWashHeadItemContinuous` only rejects gasoline (`:32-38`). Matches KNOWN ISSUES from changelog.
3. **Sickness icons** (changed on 1.30.164078, still wrong on 1.30.164200, fixed on 1.30.164289): bug in `HeatStrokePhase1` + `HasDisease` (invariant 4).
4. **ChernarusPlus** (unchanged on 1.30.164200) does not populate `m_TemperatureUnderSunModifier` in `Init` (`ChernarusPlus.c:31-80`); +2/+6/+8 solar table belongs to `NasdaraData` (`Nasdara.c:67-73`). Solar effect in Chernarus stays 0 if map lacks key [DESIGN: empty map lookup].
5. **Fire particles in OilPitTrigger.UpdateState** (unchanged on 1.30.164200) are `PlayInWorld` without headless guard on ignition branch (`OilPitTrigger.c:105-116`); stop does use `IsHeadlessOrDedicatedServer` in `DeferredInit`.

## Cite-then-verify

Paths relative to `E:\DayZ-Exp-Extract\1.30.164014\` (the `exp\` prefix). Since 2026-12-05 the line numbers are those of stable 1.30.164423; the `exp\` paths stay (`_shared/dayz-conventions.md` §Vanilla line numbers: which build). Open file at the line. Digests I/M shifted dozens of citations (e.g. "5 s" shadow, `PluginTransmissionAgents.c:377`, `PlayerBase.c:941`). NEVER copy an `[EXACT]` block from a digest: open it in `exp\`.

## References index

- [references/sandstorm-shelter.md](references/sandstorm-shelter.md): native API, `ScriptedSandstormController`, cfgWorlds, JSON, Nasdara `CalculateWind`.
- [references/thermal-heatstroke.md](references/thermal-heatstroke.md): `ThermalBiasHandler`, `HeatComfortMdfr`, 4 phases, WashHead, shadow, motorbike/boat.
- [references/ppe-agents.md](references/ppe-agents.md): agents, modifiers, symptoms, PPE, cough.
- [references/dust-oilpit-nasdara.md](references/dust-oilpit-nasdara.md): `SurfaceInfo`, roofs, oil pit, Nasdara stub, animals.
- [references/ppe-requester-lifecycle.md](references/ppe-requester-lifecycle.md): registering `PPESnowfall` and own requesters, join-in-progress start, stopping a requester that outlives the mission.
- [references/sources.md](references/sources.md): inventory of reopened files and digest line errors.

## WHAT THIS DRAFT COULD NOT VERIFY

1. **`SandstormController` C++**: progression, magnitude, and `GetPointOnEdge` live in exe.
2. **Nasdara terrain**: no listed PBO of 1.30.164014 or 1.30.164200 has a `.wrp`; on 1.30.164200 it is presumably inside the encrypted `worlds_nasdara.ebo`, which was not opened.
3. **`.p3d` / `.ptc` / `.edds` binaries**: existence via listings; emitter curves [UNVERIFIED].
4. **`PlayerBase.OnStoreSave` caller of `m_ThermalBiasHandler`**: handler writes `m_TemporaryResistanceTime` (`ThermalBiasHandler.c:67-78`) and is constructed in `PlayerBase.c:426`; digest citation `PlayerBase.c:941-950` is volcanic `OnUpdateEffectAreaServer`, not stream. Did not locate player's `OnStoreSave` in open ranges.
5. **Runtime**: no tick was measured in-game.

FIN-SKILL-DRAFT

## Building, testing and publishing the mod

When this work has to end in a mod that builds, loads and ships (`config.cpp`/`CfgMods`, `requiredAddons`, the PBO and its signature, a boot on a local server, the Workshop), follow the loop and the rules every mod task needs in [`dayz-mod-dev`](../dayz-mod-dev/SKILL.md), the Pack's entry point for mod development.

### A spawned area without a running zone

For a scripted fixture, check the trigger and an actual enter event separately from object creation. `ContaminatedArea_Dynamic` schedules startup in `EEOnCECreate`, while `ContaminatedArea_Local` calls `InitZone` during its own setup. Use the local variant as a positive control for a small scripted zone. Check its radius and effects independently. To exercise the dynamic lifecycle, use the economy creation path. A valid object handle alone proves neither activation nor coverage. <!-- claim: CLAIM-QUEUE-533-DAYZ-ENVIRONMENT-HAZARDS -->
