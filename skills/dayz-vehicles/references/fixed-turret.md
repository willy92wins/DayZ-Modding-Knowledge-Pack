# Fixed turret: a gun of the vehicle on a car that already exists

> For a gun that belongs to the vehicle and is fired from a crew seat, without a weapon in the gunner's hands.
> The attached rider with a rifle of his own, and the view and the body of a seated gunner, are in
> `gunner-shoot-from-vehicle.md`; read its section "A real crew seat with a gun of the vehicle" together with this one.

[EXACT][CLAIM-VEH-FIXED-TURRET-130] One measured case: a two-seat `CarScript` with a roof gun fired by the front
passenger, played on DayZDiag 1.30 from 2026-12-24 to 2026-12-29, server and client on one PC. Each point says what
failed and what worked. Not tried: how a second client sees and hears the gun, and damage to another player.

1. **The gun can be an object of its own.** The car model did not have to be rebuilt: each client creates the gun with
   `CreateObjectEx(type, pos, ECE_LOCAL | ECE_KEEPHEIGHT)`, puts it at the origin of the car, hangs it with
   `AddChild(gun, -1)` and calls `Update()`. The gun has its own bones for yaw, pitch and barrel recoil. The server
   creates none. A model can load turned by 180 degrees: read a memory point that must lie at +Z and turn the object
   when it does not. The same method hung a dashboard with moving needles.
2. **One set of numbers for both sides.** The pivot, the eye and the muzzle are constants in the space of the car, in
   a class that client and server share, with one function that turns a resting point by yaw and pitch. The server
   has no gun to ask, so the shot, the camera and the flash all come from that function.
3. **The first round came more than a second late.** Two causes. The client read `LocalHold("UAFire")`, which reports
   the button only once the input system calls it a hold (`3_game/tools/input.c:75-82`); `LocalValue("UAFire") > 0`
   reports it at once. And `Timer.Run` adds up the time slices and fires when they reach the duration
   (`3_game/tools/tools.c:277-279`), so a repeating timer waits one period: call the tick once by hand when firing
   starts, and keep the time of the last round, so that quick clicks do not beat the rate of fire. With both, the
   first round left on the click (the owner's verdict; the logs do not time it).
4. **The source of the damage decides the name in the kill log.** With the car as source, `PluginAdminLog` names the
   driver (`4_world/plugins/pluginbase/pluginadminlog.c:173-186`). With the gunner as source it names the gunner, but
   as `(MeleeFist)`, because the source is a person and not a weapon (`:188-194`).
5. **Flash.** A flash model of the mod's own looked wrong twice. What was accepted: the two particles that a vanilla
   rifle plays in `OnFire` (`GUN_LONG_WINDED_SMOKE` and `GUN_MOSIN9130`) with `ParticleManager.PlayOnObject`, plus one
   of `MuzzleFlashLight`, `_1` and `_2`. Those flames leave along -X of the particle: build the angles from the axes
   of the gun, or the flash points to one side of the barrel.
6. **Sound.** One shot sound per round, not a loop. The SoundSets of a vanilla rifle, played from script, sounded
   different against a near wall and towards the horizon. SoundSets of the mod's own, with a constant volume, a tail,
   and a set without occlusion for the crew, were accepted. Why the vanilla ones changed was not measured. Rounds
   arrive from the network in groups: space them on the client at the rate of fire.
7. **The lowest pitch depends on the yaw.** With one limit the barrel went into the roof. Sweep the gun against the
   roof offline, store the lowest clear pitch every 10 degrees of yaw, interpolate, and clamp with it on the client
   and on the server. There it went from +3 degrees at one end of the travel to -22.5 ahead to the right.
8. **Recoil.** Spread each kick over a few frames (time constant 0.055 s there) on both sides, so that both end at the
   same angle; a kick added in one frame looks like a jump. Leave the aim where the recoil took it: a return to the
   starting point moved the gun by itself when the belt ran out.
9. **`OnDebugSpawn` must fill what the mod adds.** Call `super` and create the ammunition box, the rounds and the
   attachments of the new slots. Otherwise a car from the debug menu comes with an empty gun, and each test starts by
   filling it by hand. Read back in game: 0 attachments before the call and 16 after it.

[DESIGN] Points 3 and 4, with generic names:

```c
// Not compiled in this form.
// Client, every frame, while the gun is in use.
bool wantsFire = GetGame().GetInput().LocalValue("UAFire", false) > 0 && !GetGame().GetUIManager().GetMenu();

// Server.
void StartFire()
{
    if (m_FireTimer.IsRunning())
        return;
    m_FireTimer.Run(SHOT_PERIOD_MS * 0.001, this, "FireTick", null, true);
    if (GetGame().GetTime() - m_LastShotMs >= SHOT_PERIOD_MS)
        FireTick();
}

void FireTick()
{
    m_LastShotMs = GetGame().GetTime();
    // Raycast from the muzzle of point 2, then:
    // hit.ProcessDirectDamage(DamageType.FIRE_ARM, gunner, zone, bulletClass, hit.WorldToModel(hitPos));
}
```
