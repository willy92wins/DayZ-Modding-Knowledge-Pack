# DayZ 1.30 — ragdoll data-driven and fall damage

Lane P04 overflow for `dayz-physics-engine`. SKILL.md keeps the 90% working set; this file holds
1.30 physics-engine detail that would blow the 500-line cap. Character bind path (`ragdoll =` on
`SurvivorBase`) is `dayz-characters`. Animation-graph / surrender ASI is `dayz-animation-pipeline`.

Citations are under `exp/` unless marked `stable-1.29/`. Since 2026-12-05 the line numbers are those of stable 1.30.164423; the `exp/` paths stay (`_shared/dayz-conventions.md` §Vanilla line numbers: which build). `[EXACT]` blocks were copied from the
opened file. `[UNVERIFIED]` = no script call-site or no in-game test.

`Moon:` is the @Moon map mod (read offline 2026-12-08), cited by PBO path and line. Everything
drawn from it below is source-read, never runtime-verified.

## 1. `.ragdoll` / `RagdollDef`

(hasta 1.29: player ragdoll collision/mass lived in native code; scripts only saw `PhysicsSetRagdoll`.)
(desde 1.30: vanilla ships a text `RagdollDef` next to the body.)

Workbench added a ragdoll editor for `.ragdoll` files. [CHANGELOG] `work/changelog-1.30-exp-modding.md:47`.

There is **no** `LoadRagdollFile` (or similar) in extracted 1.30 scripts. [UNVERIFIED] whether a
custom creature auto-loads a same-named `.ragdoll` via the `.xob` GUID. `dayz-characters` documents
the `SurvivorBase` config bind.

### Infected do not ragdoll (in-game test reported by the contributor, 2026-10-16, 1.30.164078)

[EXACT][CLAIM-PHYS-RAGDOLL-API-HUMAN-ONLY-130] The ragdoll API is on `Human` only: `PhysicsSetSimpleDeath` /
`PhysicsSetRagdoll` / `PhysicsIsRagdoll` are declared in `scripts/3_Game/human.c:1449-1452`, inside
`class Human : Man` (`human.c:1359`). Infected inherit `DayZInfected` -> `DayZCreatureAI` ->
`DayZCreature` -> `EntityAI` (`3_Game/Entities/DayZInfected.c:104`, `3_Game/Entities/DayZAnimal.c:24,191`), so
none of those calls exist on an infected and a script call will not compile. The lines are the same in
1.30.164014, 1.30.164078 and 1.30.164200.

Config and clips did not work around it in the contributor's test. [TESTED by the contributor] claim: CLAIM-PHYS-INFECTED-NO-RAGDOLL-130. A custom infected (`z_hermit_m.xob`, own
1.30 graph) was given `ragdoll = "DZ/characters/bodies/human.ragdoll";` in both `enfanimsys`
blocks, and its death states were pointed at vanilla player death `.anm` clips that embed the
`Ragdoll` event (`p_erc_death01_F` etc.). Both test kills ran `DayZInfectedCommandDeathModdable`,
played the full clip and froze in the last pose. There was no limp body and no RPT error.

- RPT logs no `Initializing ragdoll` line at default verbosity, not even for a player death. The
  absence of that line proves nothing either way; only the in-game result does.
- A custom `.ragdoll` for the infected `.xob` is untested. [INFERRED] It may not help: in the test
  the infected death command played clips that carry the `Ragdoll` event and no ragdoll started, so
  a working definition might never be activated either.
- [DESIGN] The remaining route is a corpse swap. On server death, delete the infected, spawn a
  `PlayerBase` survivor at the same transform, move the clothing, gear and weapon onto it, then
  kill it so the player death path ragdolls it. The head and hands become a vanilla survivor's.
  Untested.

```c
// [EXACT] exp/characters_bodies/DZ/characters/bodies/human.ragdoll:1
RagdollDef {
 Object "{D470A4E7581CCE23}DZ/anims/workspaces/player/Models/player_m_editorpreview.xob"
 {
  RagdollBone pelvis {
   Mass 17
   Offset -0.008 -0.011 0
   Geometries {
    PhysicsCapsuleGeometry Spine1 {
     SurfaceProperties "DZ/data/data/penetration/flesh.bisurf"
     Offset 0 0.914 0.015
     Orientation 0 0 90
     Radius 0.1
     Height 0.2
    }
    PhysicsCapsuleGeometry Spine2 {
     Offset 0 1.061 0
     Radius 0.1
     Height 0.1
    }
   }
   {
```

Head is a sphere, not a capsule:

```c
// [EXACT] exp/characters_bodies/DZ/characters/bodies/human.ragdoll:38
      RagdollBone head {
       Mass 6.1
       Offset 0.094 0 0
       Geometries {
        PhysicsSphereGeometry Head {
         SurfaceProperties "DZ/data/data/penetration/flesh.bisurf"
         Offset 0 1.672 -0.009
         Radius 0.1
        }
       }
       JointMinLimits -70 -35 -40
       JointMaxLimits 70 35 45
       JointStiffness 0.8
       JointDamper 0.3
      }
```

[DESIGN] Author a custom humanoid ragdoll by copying this tree, matching `RagdollBone` names to
the skeleton, and keeping `SurfaceProperties` on a penetration `.bisurf`. Joint limits are degrees
relative to the parent. Masses in vanilla `human.ragdoll` (kg): pelvis 17 (`:5`), spine3 15 (`:23`),
head 6.1 (`:39`), leftarm 2.1 (`:54`), leftforearm 1.7 (`:69`), rightarm 2.1 (`:85`),
rightforearm 1.7 (`:100`), leftupleg 7.5 (`:118`), leftleg 6.6 (`:134`), rightupleg 7.5 (`:159`),
rightleg 6.6 (`:175`). Sum = 73.9 kg. (The 2026-06-11 live-player `dBodyGetMass` reading of 87.5 kg
is a different body — the CCT/player body, not this ragdoll def.)

## 2. `PhysicsSetSimpleDeath` vs `PhysicsSetRagdoll`

(hasta 1.29: `PhysicsSetRagdoll` comment was at `stable-1.29/scripts/scripts/3_Game/human.c:1417-1418`.
Death used `PhysicsSetRagdoll(true)` at `stable-1.29/scripts/scripts/4_World/Entities/DayZPlayerImplement.c:736`.)

```c
// [EXACT] exp/scripts/scripts/3_Game/human.c:1448
	//! Old system for handling player death state, was previously handled by PhysicsSetRagdoll
	proto native	void		PhysicsSetSimpleDeath(bool pEnable);
	
	proto native	void		PhysicsSetRagdoll(bool pEnable);
	proto native	bool		PhysicsIsRagdoll();
```

`PhysicsIsFalling` also documents ragdoll motion:

```c
// [EXACT] exp/scripts/scripts/3_Game/human.c:1426
	//! returns true if physics controller is falling 
	//! returns true if the ragdoll is moving greater than 1m/s
	proto native 	bool		PhysicsIsFalling(bool pValidate);
```

[DESIGN] **Freezing a ragdoll only once it has settled.** A corpse that has stopped moving does not have
to keep costing physics. Run a timer only while the current command ID is `COMMANDID_DEATH`, the entity is
`PhysicsIsRagdoll()` and its simulation is not already disabled; `PhysicsIsFalling(true)` — the call
above, also true while the ragdoll moves faster than 1 m/s — resets the rest counter, and the body gets
`DisableSimulation(true)` when the rest time passes its limit or the total ragdoll time passes a hard 60 s
cap. Scale the rest limit with gravity, `3.0 * sqrt(9.8 / |g|)` with both gravities as magnitudes (the mod
takes `Math.AbsFloat` of each), clamped to 3-15 s (7.4 s at 1.62 m/s²): in low gravity a body needs longer
to come to rest, and a fixed 3 s would freeze it halfway down its slow
fall. (Moon: moonrd/scripts/4_World/MoonRagdoll.c:40-57, :74-83)

Non-command death branch (desde 1.30):

```c
// [EXACT] exp/scripts/scripts/4_World/Entities/DayZPlayerImplement.c:743
			else
			{
				PhysicsSetSimpleDeath(true);
			}
```

[DESIGN] **A script `PhysicsSetRagdoll(true)` from the death flow needs its counterweight.** The death
command ends by asking its callback `ShouldSimulationBeDisabled()` — `OnSimulationEnd` runs first, then the
question (`3_game/human.c:620-623`) — and vanilla's answer is `m_pPlayer.m_WasInVehicle == false`
(`4_world/entities/dayzplayerimplement.c:20-23`), so a corpse that died in the open has its simulation
switched off when the death command ends. A `modded class DayZPlayerCommandDeathCallback` that returns
`false` while `m_pPlayer.PhysicsIsRagdoll()` — and `super` otherwise — is what keeps a ragdoll started from
script alive past that moment. That a script ragdoll would be frozen right there, and how the body looks
when it happens, is read from the callback and its default value; it was not measured in game. The mod
starts its ragdoll from its own `HandleDeath`, on the non-remote instance only, when the death begins and
the player is not in a vehicle or swimming. This is a script path alongside the vanilla non-command branch
above, not a replacement for it.
(Moon: moonrd/scripts/4_World/MoonRagdoll.c:100-108, :26-35)

Unconscious ragdoll query lives on the command, not only on `Human`:

```c
// [EXACT] exp/scripts/scripts/3_Game/human.c:644
	proto native void 	WakeUp(int targetStance = -1);
	proto native bool	IsWakingUp();

	proto native bool   IsRagdoll();
```

Vanilla clears vehicle re-attach while that ragdoll is active:

```c
// [EXACT] exp/scripts/scripts/4_World/Entities/ManBase/PlayerBase.c:3351
			if (hcu && hcu.IsRagdoll())
			{
				// Don't attach us back to the vehicle once we wake up
				m_TransportCache = null;
			}
```

## 3. Wake-up while falling

(hasta 1.29: only `m_UnconsciousTime > 2` at `stable-1.29/scripts/scripts/4_World/Entities/ManBase/PlayerBase.c:3184`, then `hcu.WakeUp`.
The 2026-06-11 0.5 s wake test buried the player 40 m under terrain.)

```c
// [EXACT] exp/scripts/scripts/4_World/Entities/ManBase/PlayerBase.c:3424
						//! protection for a player being broken when attempting to wake them up too early into unconsciousness
						if (m_UnconsciousTime > 2)
						{
							// If the player is falling then prevent waking up
							if (false == PhysicsIsFalling(false))
							{
								int wakeUpStance = DayZPlayerConstants.STANCEIDX_PRONE;
	
								//! Don't set the stance if we are swimming or in a vehicle, stance change animation could play
								if (m_Swimming.m_bWasSwimming || m_LastCommandBeforeUnconscious == DayZPlayerConstants.COMMANDID_VEHICLE)
									wakeUpStance = -1;
	
								hcu.WakeUp(wakeUpStance);
```

[DESIGN] Custom uncon/ragdoll get-up MUST keep both guards. `PhysicsIsFalling(false)` is true while
the ragdoll moves greater than 1 m/s (`exp/scripts/scripts/3_Game/human.c:1426-1428`), so a still-tumbling ragdoll will not wake.

## 4. Fall damage `CurveExp`

(hasta 1.29: linear `Math.InverseLerp`. `HEALTH_HEIGHT_LOW = 5`, `HEALTH_HEIGHT_HIGH = 14`,
`SHOCK_HEIGHT_LOW = 3`, `SHOCK_HEIGHT_HIGH = 12`, `BROKENLEGS_HEIGHT_LOW = 5`,
`BROKENLEGS_HEIGHT_HIGH = 9` — `stable-1.29/scripts/scripts/4_World/Entities/DayZPlayerImplementFallDamage.c:26-32`.
`HandleFallDamage` used `Math.InverseLerp` at `:97`.)

```c
// [EXACT] exp/scripts/scripts/4_World/Entities/DayZPlayerImplementFallDamage.c:26
	const float		HEALTH_HEIGHT_LOW 		= 2;
	const float		HEALTH_HEIGHT_HIGH 		= 12;

	private const float		SHOCK_HEIGHT_LOW 		= 0;
	private const float		SHOCK_HEIGHT_HIGH 		= 8;
	private const float		BROKENLEGS_HEIGHT_LOW 	= 3;
	private const float		BROKENLEGS_HEIGHT_HIGH 	= 8;
```

```c
// [EXACT] exp/scripts/scripts/4_World/Entities/DayZPlayerImplementFallDamage.c:92
	float CurveExp(float low, float high, float value, float power)
	{
	    float t = Math.InverseLerp(low, high, value);
	    t = Math.Clamp(t, 0, 1);
	    return Math.Pow(t, power);
	}
```

Powers used in `HandleFallDamage` (`exp/scripts/scripts/4_World/Entities/DayZPlayerImplementFallDamage.c:104-139`): health 2.0, shock 2.0, broken legs 2.5, bleeding
hands/feet 1.8, bleeding legs 2.0, gloves 2.0, shoes 2.2, pants 2.0, bleeding chance 2.0.

```c
// [EXACT] exp/scripts/scripts/4_World/Entities/DayZPlayerImplementFallDamage.c:160
	private float Randomize(int pType, float pValue)
	{
		if (pValue == 1)
			return pValue;
```

Ammo names unchanged: `FallDamageHealth` / `FallDamageShock` (`:20-21`), applied via
`ProcessDirectDamage` at `:155-156`.

[DESIGN] A 1.29 `modded` class that re-lists `HEALTH_HEIGHT_LOW = 5` and `InverseLerp` will compile
and then silently restore the old (weaker) curve. Replace the body with `CurveExp` or do not
override the constants.

[DESIGN] **Re-scaling the damage without touching the curve: mutate `m_Height` around `super`.** Save
`pData.m_Height`, set it to 0 while the fall is no higher than the jump apex of the current gravity and to
`HEALTH_HEIGHT_LOW + (height - apex) * scale` above it, call `super.HandleFallDamage(pData)` and restore
the original height afterwards so nothing downstream sees a mutated struct. Adding `HEALTH_HEIGHT_LOW` is
what makes the scaled part start exactly at vanilla's health threshold, and because that constant is 2 on
1.30 and 5 on 1.29 the mod inherits the threshold of the build it compiles against instead of hard-coding
one. (Moon: moongrav/scripts/4_World/MoonGravityFallDamage.c:13-22)

[DESIGN] **A fall is recognised by its ammo, not by the physics.** `EEOnDamageCalculated(...)` receives the
CfgAmmo name of the hit, so comparing `ammo` against
`DayZPlayerImplementFallDamage.FALL_DAMAGE_AMMO_HEALTH` — the script constant that holds
`FallDamageHealth`, the name in the block above — is enough to tell a fall from any other damage, on the
server, with no velocity or height bookkeeping. The mod uses it to cap fall health damage at 90 only when
its `No_Fall_Death` option is on. (Moon: moongrav/scripts/4_World/PlayerBase.c:58-77)

[DESIGN] **Capping damage from inside `EEOnDamageCalculated` has three leaks.** `DecreaseHealth("",
"Health", cap)` plus `return false` applies the cap itself and stops vanilla from applying its own amount,
but (a) writing health from inside the damage calculation re-enters the damage chain — the mod logs the cap
value and nothing more, so treat the re-entry as a hypothesis to measure in game; (b) the cap only touches
the `FallDamageHealth` ammo, while the same fall also sends `FallDamageShock`
(`4_world/entities/dayzplayerimplementfalldamage.c:21`), which the cap never sees: the shock part lands in
full and can still knock the player out, since vanilla goes unconscious under a Shock of 25
(`3_game/playerconstants.c:158`); (c) damage is split per zone, so the global zone can read 0 while a zone
holds the damage — that is why the mod takes `Math.Max(damageResult.GetDamage("", "Health"),
damageResult.GetHighestDamage("Health"))` before deciding. Mutating `FallDamageData.m_Height` before `super`
and letting vanilla apply is the cleaner route.
(Moon: moongrav/scripts/4_World/PlayerBase.c:67-75)

## 5. Action cursor (View Geometry) + liquid surfaces

Truth #2 is still true. Line drift only:

- `RaycastRVProxy` (desde 1.30): `exp/scripts/scripts/4_World/Classes/UserActionsComponent/ActionTargets.c:257` (`RaycastRVParams` still defaults
  `ObjIntersectView` at `exp/scripts/scripts/3_Game/global/dayzphysics.c:88`).
- Ground fallback `RayCastBullet` + `ROADWAY|TERRAIN|WATERLAYER`: `ActionTargets.c:385-386`.
- Liquid surface with no object: utility 0.01 at `:537-539`. `ActionTarget` ctor
  `surfaceName` / `GetSurfaceLiquidType()` at `:125-138` and `:184-187`.

```c
// [EXACT] exp/scripts/scripts/4_World/Classes/UserActionsComponent/ActionTargets.c:257
		if (DayZPhysics.RaycastRVProxy(rayInput, results))
```

```c
// [EXACT] exp/scripts/scripts/4_World/Classes/UserActionsComponent/ActionTargets.c:385
			PhxInteractionLayers collisionLayerMask = PhxInteractionLayers.ROADWAY|PhxInteractionLayers.TERRAIN|PhxInteractionLayers.WATERLAYER;
			DayZPhysics.RayCastBullet(m_RayStart,m_RayEnd,collisionLayerMask,null,hitObject,contact_pos,hitNormal,hitFraction);
```

```c
// [EXACT] exp/scripts/scripts/4_World/Classes/UserActionsComponent/ActionTargets.c:537
		//! surfaces with liquid source
		if (m_SurfaceInfo && m_SurfaceInfo.GetLiquidType() != LIQUID_NONE)
			return 0.01;
```

## 6. Related 1.30 notes (physics-adjacent, not this skill's job)

- `disableSimulation` on house-based entities + `Entity.DisableSimulation` /
  `GetIsSimulationDisabled` — `dayz-model-pipeline`. [CHANGELOG] `work/changelog-1.30-exp-modding.md:13`.
  Script API: `exp/scripts/scripts/3_Game/Entities/Entity.c:3-6`.
- `SurfaceInfo.GetSoundHitType` / `SoundHitType` — listed in the official changelog
  (`work/changelog-1.30-exp-modding.md:9`) but **not present** in extracted `exp/scripts/scripts/3_Game/surfaceinfo.c`. [CHANGELOG]
  [UNVERIFIED] in this extract.
- Motorbike branch inside `RegisterTransportHit` (`exp/scripts/scripts/3_Game/Entities/EntityAI.c:4166-4190`) — see
  `dano-transporthit.md`. Vehicle authoring is `dayz-vehicles` / `dayz-motorbikes`.
- `DayZPlayer.IsFirstRenderFrame` (`exp/scripts/scripts/3_Game/dayzplayer.c:1186-1189`) — catchup skip, not rigid-body API.
