# Static objects baked into the wrp: what the engine calls and what it does not

Behaviour of map objects that are baked into the terrain `.wrp` instead of spawned from script: which hooks the mod
reports do not fire on them, what their model space means, why a placed object arrives with no class, and the two
failures a script-spawned map object has in production. Source-verified from the @Moon map mod's scripts, read offline.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Everything here is
`source_verified` from that mod's scripts and comments; nothing of it is `runtime_verified`.

## Start the tick in the constructor, not in `DeferredInit`

A `land_portalgate` drives its own `Timer` at 20 Hz (`TICK = 0.05`), started from the **constructor** rather than
from `DeferredInit`. The reason is the mod's: its comment says `DeferredInit` never runs on statics baked into the
wrp, and that neither `EOnPostSimulate` nor `EOnFrame` is called on them (Moon: moonsdc/scripts/4_World/MoonPortalGate.c:21-37).
That is an author's diagnosis of why the constructor was the place the timer worked from, not something the scripts
can show — re-test it on your map before you build on it. The same comment names
Namalsk's `land_a3_flaxbt` as working around it the same way, and the timer is the client-only part of the class.

`Timer.Run(TICK, this, "RingTick", null, true)` dispatches by method name, and a `null` params argument means a
zero-argument call — so the tick handler cannot take parameters
(Moon: moonsdc/scripts/4_World/MoonPortalGate.c:31). Vanilla agrees: `3_game/tools/tools.c:595-614` defaults `params`
to `NULL` and then calls the function with no arguments, so this is the documented call shape, not a quirk of the
mod. Stop the timer in the destructor, and wrap the whole visual block in `#ifndef SERVER`: on the server the same
class would spin nothing.

Anything per-frame on a map static is therefore either a `Timer` callback on the client or a script-spawned entity.
An animation on a wrp object that "never starts" is usually a `DeferredInit` that was never called.

## Model space of a `House` is centred on its bounds

Without `autocenter=0`, the model frame of a `House` is centred on the object's bounds: the mod's gate has no
`autocenter=0`, and its author measured the visible platform about 2 m below the origin. The trigger box therefore
has to reach down to `ZONE_FLOOR = -3.5` while its ceiling stays at `+1.0`, inside `|x| <= 2.1` and `z` in
`[0, 12]` in model space (Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:1-6, :17-22, :42-52). Front is model
`+z` — the author's in-game finding: with the zone placed on `-z` the gate fired from behind.

Same root cause as the `autocenter=0` rule for collision LODs, different consequence — the offset lands in your
`WorldToModel` arithmetic, and two metres of it is exactly what makes an activation zone never fire, with no error
anywhere. Measure it before hard-coding a zone or a memory-point offset on a `House`: put a probe at
`ModelToWorld("0 0 0")` and compare it with the floor you can see.

## A wrp-placed object comes through classless

The mod's own note says that an object placed in Terrain Builder arrives as a classless `Object` with an empty
`GetType()`, so `SetAnimationPhase` has no `AnimationSources` to drive and the ring cannot turn; spawning
`land_portalgate` from script sidesteps that entirely (Moon: moonsdc/scripts/4_World/MoonPortalSpawner.c:1-8). One
mod's report, not a vanilla check: print `GetType()` on a sampled map object before you build on it. Positions are six
floats per object read off Terrain Builder — x, y, z, yaw, pitch, roll — and the TB object is deleted afterwards
(:11-16, spawn at :120-140).

Consequence, if that holds: `GetType()`, `IsKindOf`, `SetAnimationPhase`, `modded` overrides and per-class script
state all need the object to have been created from config. If it came with the wrp, treat it as scenery.

## Script-spawned map objects: no CE lifetime, and a reconcile pass

`CreateObjectEx(class, pos, ECE_CREATEPHYSICS)` alone gave the gates a CE lifetime: the mod's bug note says
`land_portalgate` is not in `types.xml`, so the CE applied `CleanupLifetimeDefault` (45 s in that globals.xml) and
deleted every gate with no player within `CleanupAvoidance` (100 m) — both figures come from the mod's own server
config, which is not in what was read. The fix is
`ECE_CREATEPHYSICS | ECE_NOLIFETIME | ECE_NOPERSISTENCY_WORLD` (Moon: moonsdc/scripts/4_World/MoonPortalSpawner.c:44-48):
the no-lifetime flag is the one vanilla's own `ObjectSpawner` passes unless the item asks for CE persistency
(`3_game/objectspawner.c:48`), and `ECE_NOPERSISTENCY_WORLD` keeps the spawn out of the world storage, which vanilla's
set does not. Delete a stale copy standing at the spot before spawning, too: a world storage copy saved under looser
flags comes back every restart and stacks on the fresh one.

Second half: `EnsureGates()` respawns every null slot. It runs once from the spawner and again from the gate tick's
resync pass, every 10 ticks (10 s), so an object removed by an admin tool or by the CE comes back on its own
(Moon: moonsdc/scripts/4_World/MoonPortalSpawner.c:105-118; moonsdc/scripts/5_Mission/MoonDustGatesServer.c:8, :34-44).
The slot array is the authority; the tick only reconciles it against the world.
