# Dust agents, PPE, and symptoms

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. The paragraphs that cite it are `source_verified`; none of them is `runtime_verified`.

## Enums

```c
// [EXACT] exp\scripts\scripts\3_Game\Enums\EAgents.c:14
	SILICOSIS 		= 512,
	EYES_IRRITATION	= 1024,
```

```c
// [EXACT] exp\scripts\scripts\3_Game\constants.c:545
const int AGT_AIRBOURNE_SOLID	= 15;

const int DEF_BIOLOGICAL			= 1;
const int DEF_CHEMICAL				= 2;
const int DEF_DUST_PARTICLE_BREATH	= 3;
const int DEF_DUST_PARTICLE_EYES	= 4;
```

Modifiers (`eModifiers.c:62-69`): `MDF_SANDSTORM_EXPOSURE_STATIC`, `_DYNAMIC`, `MDF_PARTICLES_BREATH`, `MDF_PARTICLES_EYES`, `MDF_HEAT_STROKE1..4`. Enum starts at `MDF_TEMPERATURE = 1`; do not use integers 59–66 from digest I (they are shifted: STATIC falls on 60 if counting from 1).

## Transmission

`SandstormExposureMdfrBase.TransmitAgents` uses `AGT_AIRBOURNE_SOLID` and does not transmit if unconscious (`SandstormExposure.c:45-50`). Base dose 1.0 agent/s (`:16-17`). Dynamic: dose × `GetIntensityForPlayer` (`:111-121`). Static (test zone): 1/s without intensity (`:76-80`).

`SandstormExposureDynamicMdfr.ActivateCondition`: storm activo e intensidad > 0 (`:101-104`).

PPE channel (digest I cited `:377`; the real case is `:414`):

```c
// [EXACT] exp\scripts\scripts\4_World\Plugins\PluginBase\PluginTransmissionAgents.c:414
			case AGT_AIRBOURNE_SOLID:
				switch (sourceAgents)
				{
					float protectionLevel = 0.0;
					Man man = Man.Cast(target);

					case eAgents.SILICOSIS:
						protectionLevel = GetProtectionLevelCachedEquipment(
							DEF_DUST_PARTICLE_BREATH,
							ECachedEquipmentItemCategory.MASK,
							man,
						);
						break;				
					case eAgents.EYES_IRRITATION:
						protectionLevel = GetProtectionLevelCachedEquipment(
							DEF_DUST_PARTICLE_EYES,
							ECachedEquipmentItemCategory.EYEWEAR|ECachedEquipmentItemCategory.MASK|ECachedEquipmentItemCategory.NVG,
							man,
						);
						break;
				}
```

`GetProtectionLevelCachedEquipment` (`:577-592`): query ATTACHMENT, `m_MaximumDepth = 2`, **sums** `GetProtectionLevel(type)` of each attachment.

## Agentes

`SilicosisAgent` (`SilicosisAgent.c:5-15`): `m_MaxCount = 1000`, `m_TransferabilityIn = 3.5`, `m_DieOffSpeed = 0.9`. `EyesIrritationAgent` (`EyesIrritation.c:5-15`): max 100, transfer 1.0, die-off 0.30. Ambos `GetDieOffSpeedEx` → 0 si inconsciente (`:18-23`).

### Draining an agent from a modifier that already ticks

An effect that "cures" intoxication needs no modifier of its own: `modded class CharcoalMdfr` overrides `OnTick`,
calls `super` and, behind a flag on `PlayerBase`, adds a negative amount to the agent pool — a negative `AddAgent`
subtracts (Moon: moongear/scripts/4_World/moongear_injectors.c:267-281, :122). The flag is set only when the mod
starts the charcoal effect itself and cleared in `OnDeactivate`, so the drain window is exactly that effect.

Two properties worth knowing. It burns the vanilla agent down instead of resetting it, so the rest of the disease
system keeps working. And the flag lives on `PlayerBase` without being persisted, so after a reconnect only the
vanilla part of the effect continues; the mod notes this on the flag itself
(Moon: moongear/scripts/4_World/moongear_injectors.c:261-265). That is the accepted trade of the design, not a bug
to repair.

## SilicosisMdfr (`MDF_PARTICLES_BREATH`)

Activa con count > 0 (`Silicosis.c:36-38`). Tick 5 s (`:33`).

| Threshold | Effect |
|---|---|
| remap from 200 | `HEAVY_BREATHING` (`:15, 88-106`) |
| ≥ 600 | stamina `DISEASE_PNEUMONIA` (`:3, 112-116`) |
| > 700 and count rising | `AddHealth(-HEALTH_LOSS * remap)` with `HEALTH_LOSS = 2.0` (`:13, 133-136`) |
| > 800 | `SYMPTOM_FAINT` fade + cyclic uncon 60–120 s, shock 25 (`:4, 193-218`) |

`OnActivate` ya encola `SYMPTOM_FAINT` (`:46-70`).

## IrritatedEyesMdfr (`MDF_PARTICLES_EYES`)

Activates with count > 0 (`IrritatedEyes.c:19-21`). Sync `MODIFIER_SYNC_PARTICLE_EYES`. Widget starting at 15 agents (`:79-88`).

## Squint and exposure

`SandstormExposureMdfrBase.OnActivate` encola `SYMPTOM_SQUINT` (`SandstormExposure.c:32-34`). `SquintSymptom.OnUpdateClient` resta protection `DEF_DUST_PARTICLE_EYES` en EYEWEAR|MASK (`SquintState.c:25-39`).

Cough: `HandleCoughing` checks `DEF_DUST_PARTICLE_BREATH` in EYEWEAR|MASK (not NVG) (`SandstormExposure.c:124-158`). Interval 25→3 s. Digest I said "mask cancels cough" — correct if `protectionLevel` covers intensity (`coughIntensity = Clamp(intensity - protection, 0, 1)`).

## Making the vanilla storm inert: seven overrides

If the players are suited and the storm should be visual only, every entry point can be neutralised with a
`modded class` rather than by editing the vanilla:

- `SandstormExposureDynamicMdfr`: `ActivateCondition` returns false, `DeactivateCondition` returns true, `OnTick`
  empty — that kills silicosis, eye irritation and cough in one place
  (Moon: moondust/scripts/4_World/MoonDustNoEffects.c:5-20).
- `SquintSymptom.OnUpdateClient` empty, in case anything else queues the symptom
  (Moon: moondust/scripts/4_World/MoonDustNoEffects.c:23-28).
- `Environment.CollectAndSetEnvironmentData`: `super`, then `m_Wind = 0.0` — the wind feeds wind chill and wetness
  (Moon: moondust/scripts/4_World/MoonDustNoEffects.c:32-39).
- `FireplaceBase.IsWindy()` returns false, so fires neither go out nor refuse to light
  (Moon: moondust/scripts/4_World/MoonDustNoEffects.c:42-48).
- `MiscGameplayFunctions.GetCombinedSnowfallWindValue()` returns only the snowfall, which also removes a division
  by a wind limit that is 0 when the map has no wind
  (Moon: moondust/scripts/4_World/MoonDustNoEffects.c:52-58).
- `ConstructionBase.GetCurrentDecayCoef()` returns the default coefficient, against vanilla's ×1.5 during a storm
  (Moon: moondust/scripts/4_World/MoonDustNoEffects.c:61-66).
- `WorldData.WindEffectTemperatureValue(...)` returns 0.0, removing the wind-chill term from world temperature
  (Moon: moondust/scripts/3_Game/MoonDustPPE.c:127-132).

The activation rule and the squint behaviour above are still how vanilla works; these overrides are what disconnect
them. Note that the sixth one is a global change: base-building decay stays at the default for every weather, not
only during a storm.

## Test zone

`SandstormZoneSmall_TESTONLY` activates/deactivates `MDF_SANDSTORM_EXPOSURE_STATIC` on enter/exit (`SandstormExposure.c:1-11`). Do not use this class in production.

## PPE item authoring [DESIGN]

In clothing `config.cpp`, declare `protection` / `Deflectors` equivalent to `DEF_DUST_PARTICLE_BREATH` and/or `_EYES` like the rest of `DEF_*`. The numeric value is consumed by `ItemBase.GetProtectionLevel`. Worn mesh is `dayz-clothing`. Do not copy protection values from digest: a vanilla mask `config.cpp` with those keys was not reopened in this lane.
