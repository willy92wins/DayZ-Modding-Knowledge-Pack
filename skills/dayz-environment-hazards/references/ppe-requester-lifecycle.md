# PPE requesters: registration and lifetime

How a screen effect reaches the client and, more importantly, how it stops. Two failure modes cost a screen
that is either missing or permanently tinted: an effect class the manager never builds, and a requester that
survives the transition that should have stopped it. All of this is `source_verified` from the mod's scripts;
no tick was measured in game.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## An effect class the map does not build

The `PPEManager` builds its map of post-process material classes in `InitPPEManagerClassMap` (material ID →
`PPEClassBase`), and a requester addresses its commands by material ID: a type with no class in that map is
never applied, because the manager looks the class up there and has no fallback. The vanilla snowfall effect
(`PPESnowfall : PPEClassBase`, `ppesnowfall.c:2`) is the useful example: the mod adds it to the map itself,
after the base call (Moon: moonfall/scripts/3_Game/MoonfallPPE.c:1-9). Check your build's map for the effect
class before copying, but the hook is the same for any effect you want available to the whole mission:

```c
modded class PPEManager
{
    override protected void InitPPEManagerClassMap()
    {
        super.InitPPEManagerClassMap();
        RegisterPPEClass(new PPE_HabDust());   // the mod passes new PPESnowfall() on the same line
    }
}
```

The size of the snowflake is data on the map class, not a parameter of the effect: overriding
`ComputeSnowflakeScale(Weather)` in the world's `*Data` class to return a constant fixes it and removes any
dependence on the current weather (Moon: moonfall/scripts/4_World/MoonfallScale.c:1-9). The mod does it on
`ChernarusPlusData`, so on a custom map the same override belongs on that map's data class, or the vanilla
value keeps scaling the flakes.

A requester of your own is the other route, and it is four lines of registration: `modded class
PPERequesterRegistrations` overrides `RegisterAdditionalRequesters`, calls `super` and hands the class to
`PPERequesterBank.RegisterRequester` (Moon: moonfall/scripts/3_Game/MoonfallPPE.c:63-69). The requester is then
an ordinary `PPERequester_GameplayBase` whose `OnStart` applies its parameters — one `SetTargetValueFloat` per
parameter, each with a layer and an operator — to the `Rain` post-process effect in the mod's case, with every
value it cares about pinned so the vanilla weather cannot leak through
(Moon: moonfall/scripts/3_Game/MoonfallPPE.c:11-61). The trade-off is explicit: a bank requester gives you
arbitrary parameters, and you become responsible for starting and stopping it.

## The requester is a session singleton

Every `PPERequester_*` lives in `PPERequesterBank` and outlives the mission, while vanilla starts the sandstorm
requester from `ScriptedSandstormController.OnStart` only when the local player already exists, and stops it only
from `OnStop`. That leaves two holes, and the mod closes both outside the vanilla code.

**Join-in-progress.** A client that connects while the storm runs gets `OnStart(continuedSession)` before its
player is spawned, so the effect never starts and the player sees raw dust. The fix is a level check on every
storm tick in `modded ScriptedSandstormController.OnUpdate`: if there is a local player and
`!req.IsRequesterRunning()`, set the target intensity from `GetIntensityForPlayer(player)` and `Start()` the
requester (Moon: moondust/scripts/4_World/MoonDustJoinFix.c:12-31). It returns immediately on a dedicated server
(Moon: moondust/scripts/4_World/MoonDustJoinFix.c:16-17).

**A stale effect.** A client that misses `OnStop` — logout at that moment, loading screen — carries the effect
into the next session, and `LoadingHide.StopAllEffects()` does not help because its mask is 0 and stops nothing.
So the mod stops the requester by hand on `OnInit` (mission load) and on `OnMissionFinish`, and once per second
while it is running with no active storm, but only after two consecutive checks — a single transition is exactly
what generated the bug (Moon: moondust/scripts/5_Mission/MoonDustClientGuard.c:9-65). Stopping means
`SetTargetIntensity(0)` and then `Stop()`, in that order.

The rule to take away: drive a shared screen effect from a periodic check of the *level* (storm active or not,
player present or not), not from the transition events alone. An effect whose only stop condition is a callback
will eventually be started with no matching callback.

Layer numbers and operators: `dayz-enforce-script-reference/references/ppe-layers.md`.
