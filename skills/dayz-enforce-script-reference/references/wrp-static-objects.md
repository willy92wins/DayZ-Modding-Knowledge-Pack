# Static objects baked into the wrp: what the engine calls and what it does not

Behaviour of map objects that are baked into the terrain `.wrp` instead of spawned from script: which hooks never
fire on them, what their model space means, why a placed object arrives with no class, and the two failures a
script-spawned map object has in production. Source-verified from the @Moon map mod's scripts, read offline.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Everything here is
`source_verified`; nothing of it is `runtime_verified`.

## No `DeferredInit`, no frame events

A `land_portalgate` drives its own `Timer` at 20 Hz (`TICK = 0.05`), started from the **constructor** rather than
from `DeferredInit`, because `DeferredInit` never runs on statics baked into the wrp — and neither `EOnPostSimulate`
nor `EOnFrame` is called on them (Moon: moonsdc/scripts/4_World/MoonPortalGate.c:21-37). The mod's comment names
Namalsk's `land_a3_flaxbt` as working around it the same way, and the timer is the client-only part of the class.

`Timer.Run(TICK, this, "RingTick", null, true)` dispatches by method name with the params it is given, and `null`
means a zero-argument call — so the tick handler cannot take parameters
(Moon: moonsdc/scripts/4_World/MoonPortalGate.c:31). Stop the timer in the destructor, and wrap the whole visual
block in `#ifndef SERVER`: on the server the same class would spin nothing.

Anything per-frame on a map static is therefore either a `Timer` callback on the client or a script-spawned entity.
An animation on a wrp object that "never starts" is usually a `DeferredInit` that was never called.

## Model space of a `House` is centred on its bounds

Without `autocenter=0`, the model frame of a gate is centred on the object's bounds, which puts the visible platform
about 2 m below the origin; the trigger box therefore has to reach down to `ZONE_FLOOR = -3.5` while its ceiling
stays at `+1.0`, inside `|x| <= 2.1` and `z` in `[0, 12]` in model space
(Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:1-6, :17-22, :42-52). The front is model `+z`, confirmed in
game: with the zone placed on `-z` the gate fired from behind.

Same root cause as the `autocenter=0` rule for collision LODs, different consequence — the offset lands in your
`WorldToModel` arithmetic, and two metres of it is exactly what makes an activation zone never fire, with no error
anywhere. Measure it before hard-coding a zone or a memory-point offset on a `House`: put a probe at
`ModelToWorld("0 0 0")` and compare it with the floor you can see.

## A wrp-placed object comes through classless

An object placed in Terrain Builder arrives as a classless `Object` with an empty `GetType()`, so
`SetAnimationPhase` has no `AnimationSources` to drive and the ring cannot turn; spawning `land_portalgate` from
script sidesteps that entirely (Moon: moonsdc/scripts/4_World/MoonPortalSpawner.c:1-8). Positions are six floats per
object read off Terrain Builder — x, y, z, yaw, pitch, roll — and the TB object is deleted afterwards (:11-16, spawn
at :120-140).

Consequence: `GetType()`, `IsKindOf`, `SetAnimationPhase`, `modded` overrides and per-class script state all need the
object to have been created from config. If it came with the wrp, treat it as scenery.

## Script-spawned map objects: no CE lifetime, and a reconcile pass

`CreateObjectEx(class, pos, ECE_CREATEPHYSICS)` alone gave the gates a CE lifetime: `land_portalgate` is not in
`types.xml`, so the CE applied `CleanupLifetimeDefault` (45 s in that globals.xml) and deleted every gate with no
player within `CleanupAvoidance` (100 m). The fix is
`ECE_CREATEPHYSICS | ECE_NOLIFETIME | ECE_NOPERSISTENCY_WORLD` (Moon: moonsdc/scripts/4_World/MoonPortalSpawner.c:44-48),
the flags vanilla's own `ObjectSpawner` uses. Delete a stale copy standing at the spot before spawning, too: a world
storage copy saved under looser flags comes back every restart and stacks on the fresh one.

Second half: `EnsureGates()` respawns every null slot. It runs once from the spawner and again from the gate tick's
resync pass, every 10 ticks (10 s), so an object removed by an admin tool or by the CE comes back on its own
(Moon: moonsdc/scripts/4_World/MoonPortalSpawner.c:105-118; moonsdc/scripts/5_Mission/MoonDustGatesServer.c:8, :34-44).
The slot array is the authority; the tick only reconciles it against the world.
