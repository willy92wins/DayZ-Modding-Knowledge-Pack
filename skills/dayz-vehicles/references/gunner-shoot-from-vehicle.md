# Gunner / shoot-from-vehicle — the attached-rider pattern (SIBNIC)

> How to let a player **fire their own handheld weapon while riding a moving vehicle**. The player is
> **rooted to an anchor point** (standing/crouch in the vehicle bed or boat deck) — they aim and fire but
> do NOT walk around (the freeze is the whole point, piece #3). Distilled from reverse-engineering
> **Gunner_SIB_NIC v2.61** (author SIBNIC, JAPM-obfuscated, recovered 2026-07-07). Study source only — not
> forkable (obfuscated + signed + license-gated heli half). Evidence paths below are under
> `C:\Users\<you>\GunnerSIBExtraction\recovered\Scripts`. Obfuscated identifiers are named by role.
>
> This is the **handheld attached-gunner** family. For a **fixed vehicle turret** (its own `CfgMagazines`/
> `CfgAmmo`, `ProcessDirectDamage`), that is a different recipe — see the BRDM vehicle-weapon pattern in
> the vault (`10_Projects/DayZ_Vehicle_Skill/patterns/vehicle-weapon-system.md`). They compose: one
> technical can carry both.

## The one trick that makes it work

**`PlayerBase.IsInVehicle()` overridden to return `false` while the gunner state is active.**
`unknown_16371.c:218-226`. DayZ gates weapon raise/fire on the player NOT being in a vehicle. A player who
is physically riding the vehicle but reports `IsInVehicle()==false` is treated as on-foot → can raise and
fire normally. Everything else is scaffolding around this lie.

## The seven pieces

1. **Attach without a crew seat** — `LinkToLocalSpaceOf(trans, localMatrix)`. `unknown_16371.c:80-90`.
   Compute the local matrix from the model-space anchor:
   ```
   GetTransform(playerWorld);
   playerWorld[3] = trans.ModelToWorld(modelSpaceAnchor);
   trans.GetTransform(vehWorld);
   Math3D.MatrixInvMultiply4(vehWorld, playerWorld, local);
   SetTransform(local);
   LinkToLocalSpaceOf(trans, local);      // rider now moves WITH the vehicle
   ```
   `UnlinkFromLocalSpace()` on exit (`:66`). Same primitive DayZ uses for ladders/attached entities.

2. **Freeze rider physics** — `dBodyEnableGravity(this,false)` + `dBodyActive(this, ActiveState.INACTIVE)`.
   `unknown_16371.c:70-73`, re-asserted in `CommandHandler` (`:165-169`) because the engine re-activates
   the body. Without it the rider falls or gets punted by the moving collider.

3. **The freeze — `HumanGunnerCommand` (this is why the player can't walk)** —
   `StartCommand_Script(new HumanGunnerCommand(this, stanceParam))`, `unknown_16371.c:55-59`, re-issued
   from `CommandHandler` every tick (`:148-185`). The class (recovered by brute-force decompress; the
   extractor's size filter had dropped it):
   ```c
   class HumanGunnerCommand extends HumanCommandScript {
       PlayerBase m_user; int m_stance;
       void HumanGunnerCommand(PlayerBase p, int stance) { m_user = p; m_stance = stance; }
       override void OnActivate() {
           HumanAnimInterface hai = m_user.GetAnimInterface();
           int v = hai.BindVariableInt("Stance");
           if (m_stance >= threshold) PreAnim_SetInt(v, m_stance);   // force the pose — that is ALL
       }
   };
   ```
   `StartCommand_Script` puts the player into a **fully scripted human command that replaces normal
   locomotion**. This subclass overrides only `OnActivate` (bind + force the `Stance` anim var) with **no
   `OnUpdate`/`PrePhysUpdate`/`PostPhysUpdate`** → the engine runs no walk logic → the player is
   **animation-locked in the stance**: free to rotate/aim and fire, but cannot translate. This is the
   anti-movement mechanism. Reimplementing is easy — a tiny `HumanCommandScript` that only sets stance.

4. **Self-transport damage immunity** — `EEOnDamageCalculated` returns `false` when
   `source == m_gunner_transport`. `unknown_16371.c:42-53`. Riding your own vehicle otherwise logs
   collision damage.

5. **Input controller — locks movement (client), does NOT enable walking** — `MissionGameplay.OnUpdate`
   → per-frame, `unknown_18413.c:225-711`. Every movement key is `UAInput.ForceDisable(true)` while gunner
   (belt-and-suspenders on top of the #3 command freeze). `UATempRaiseWeapon` enabled only when a `Weapon`
   is in hands (`:315-339`). **Do not mistake the W/S raycast block (`:475-701`) for live walk logic:** it
   raycasts floor/obstacle and re-enables the Forward/Back key, but the actual movement — a teleport
   between the `//tp start`/`//tp end` markers (`:617-621`, `:687-691`) — is **commented out**, and a
   `HumanCommandScript` ignores locomotion input anyway. It is dead code from a reposition feature SIBNIC
   pulled. Net: the player is stationary.

6. **Leash / tether** — each frame measure `vector.Distance(player, trans.ModelToWorld(anchor))`; if it
   exceeds the slot's `distance`, fire a server RPC (`Gunner_FixPos_Server`) to snap the player home.
   `unknown_18413.c:381-415,593-609`. Catches the rider when physics drift moves them off the anchor even
   though input is locked.

7. **Camera + stance control** — `CameraHandler` forces `m_Camera3rdPerson` per slot camera mode;
   `HandleView` toggles on `CameraViewChanged()` but suppresses the flip while the weapon is raised
   (`unknown_16371.c:259-308`). `CanChangeStance` blocks prone/crouch transitions that would clip the
   rider through the vehicle (`:187-217`).

## Two flavors, one config

- **Seated gunner** (`custom_seat=true`): a *real* crew seat via `StartCommand_Vehicle(transport, seat,
  GetSeatAnimationType(seat))`, weapon unlocked. Classic turret seat.
- **Attached gunner** (`custom_seat=false`): `LinkToLocalSpace` attach + `HumanGunnerCommand` freeze at an
  anchor. Rooted in place (not seated, not walking). The innovative one.

Both flow through `PlayerBase.ModCommandHandlerBefore` as a queued-transition state machine
(`unknown_9224.c:12-213`): board seat / exit / board-gunner-from-seat / board-gunner-standalone /
exit-gunner. **Exit restores position from the vehicle's own crew memory point**, not a hardcoded spot:
`ConfigGetChildName(CfgVehicles <type> Crew, seatIdx, seatClass)` → `ConfigGetText(... Crew <seat>
getInPos)` → `GetMemoryPointPos` → `ModelToWorld` → `SetPosition` (`unknown_9224.c:181-192`).

Sync vars: `m_gunner_current_to_seat_costom` (`RegisterNetSyncVariableBool`, `unknown_16371.c:14`);
per-seat permission bitmasks `m_lock_in_out` / `m_lock_in_out_gunner` on Car/Boat
(`RegisterNetSyncVariableInt`, `unknown_10583.c:9-10`), one bit per seat, set from JSON in `EEInit`.

## Per-vehicle JSON (`Json_gunner_sib`)

`unknown_11478.c:8-224`. A `$profile:` JSON keyed by vehicle **type**, up to **10 slots**
(`gunner1..gunner10`). Per slot: `type` (0=off), `collision`/`intersect`/`script_collision` (checks for the
disabled reposition), `camera` (force-1st/toggle/force-3rd), `distance` (leash), `stance`, `move` (gated the
disabled forward/back reposition; player is fixed in v2.61), `pos`/`pos_auto`/`dir` (model-space anchor +
facing). `CarScript.EEInit` loads the slot config for
`GetType()` from a global map and sets the seat lock bits; the map is synced to clients via an
`UpdateGunnerMass_Client` RPC.

## Scope + requirements

`CfgPatches.requiredAddons = DZ_Data, DZ_Vehicles_Wheeled, DZ_Vehicles_Water` (`unknown_952.c:61`) —
**cars + boats**. Both `CarScript` and `BoatScript` are modded identically (`Transport` sibling
contract). Config is script-side (`CfgMods` + `CfgPatches`), no `config.bin`.

## Known weaknesses (fix these if you reimplement)

- **Player is fixed — no reposition.** The gunner is rooted to the anchor; SIBNIC's forward/back shuffle is
  commented out (teleport-on-a-moving-platform desyncs). A real "step along the bed" ability is net-new work
  (a `HumanCommandMove`-style command that respects the vehicle-local frame + leash), not a config toggle.
- **Client-side safety net.** The freeze is engine-enforced (scripted command), but the input suppression +
  leash monitor run client-side; the only server correction is the `Gunner_FixPos_Server` radius snap. If
  you add repositioning, validate it server-side on a **throttled** raycast (200-300 ms, budget scheduler —
  not per frame; N gunners would tank server FPS).
- **No fire noise at vehicle level.** Firing is vanilla per-weapon; a technical full of shooters is as
  loud as one rifle. Add `NoiseSystem.AddNoiseTarget` (BRDM pattern) if you want infected to respond.
- **No move-speed aim penalty.** You aim identically at 80 km/h and parked. A velocity-informed sway
  (read the `Transport` speed) adds tactical depth.
- **`LinkToLocalSpace` + `dBodyActive(INACTIVE)` fragility.** Fought every frame; a hard collision can pop
  the rider off — that's why the leash exists. Consider a defensive re-link on `EOnContact`, or turn it
  into a feature (thrown-off ragdoll above an impact-speed threshold).

## A real crew seat with a gun of the vehicle: the view, the body, the gun's angles and a seat out of reach (added 2026-12-25)

[EXACT][CLAIM-VEH-SEATED-GUNNER-130] This section is for a gunner in a **real crew seat** who
fires a gun that belongs to the vehicle (one measured case: a helicopter `CarScript`, 13 seats,
two window guns). It is not the attached rider with a rifle of his own that the rest of this
file describes. Each point says what happens, why, and what worked.

1. **The view goes to one end and stays there.** `DayZPlayerCameraBase.UpdateUDAngleUnlocked`
   (`4_world/entities/manbase/dayzplayer/dayzplayercamera_base.c:152-196`) takes
   `GetBaseAimingAngleUD()` (`:158`), the aim of the player on foot, as its target and sets
   `pAngle` to it when the camera is tracking or `pAngleAdd` is non-zero
   (`Math.AbsFloat(pAngleAdd) > 0.001`, `:160-173`), before limiting it to the look limits
   (`:192`). Once `pAngleAdd` is non-zero and that aim lies outside the look limits (there:
   the gun's travel was from -30 to 12 degrees, with an aim below -30), that reset happens on
   every frame, the view climbs to the other limit and the mouse no longer moves it. What
   worked: in the first-person vehicle camera, override `UpdateUDAngleUnlocked` and
   `UpdateLRAngleUnlocked` for that seat only: the angle of the frame before plus `GetAimDelta`,
   limited to the travel of the gun, with `pAngleAdd` at 0; `super` for every player who is not
   in that seat.
2. **The body looks with an angle of its own.** The engine turns head and arms of a seated
   player with a look angle that is not the camera's; it started 21.6 degrees below the look
   on foot (measured, origin unknown), and only `SetLookLimits` moves it. What worked: close
   those limits around the angle of the gun on every tick, from `CommandHandler`, while the
   seat is taken, and give the usual ones back (`-85, 85, -160, 160`) when it is left. On
   every tick because the game sets its own again when an action that limits the view starts
   or ends (`4_world/classes/useractionscomponent/actionmanagerbase.c:144,155`). Measured on
   2026-12-25: hands 5 mm from the grips with the gun still, 11 at most; 19 at most while it
   turned at up to 60 degrees per second.
3. **The server must not animate the gun that the gunner moves.** A `SetAnimationPhase` made
   on the server reaches the gunner's client late and fights the phases that his own view
   sets. What worked: synchronize the angles as variables and set the phases on each client.
   A synchronized variable needs the mod on both sides.
4. **What the gun shows is one frame late.** Measured 0.98 frames at 20 frames per second,
   with the window in the background: the game draws the model with the phase that was set in
   the frame before. A view that uses the angle of this frame sees its sight trail on every
   turn. The cure, the view taking the angle that is drawn, was written and not tried in the
   game.
5. **A seat deeper than 2 m is never offered**, because `ActionGetInTransport` uses
   `CCTCursorNoRuinCheck` with `UAMaxDistances.DEFAULT` (that is in
   `get-in-actions-and-proxy-pose.md`). What worked: in `CreateConditionComponents`, wrap
   `m_ConditionTarget` in a condition of your own that asks the usual one first and, only for
   those seats of that vehicle, accepts a longer distance from the head to the cursor's hit
   (2.7 m there). Seen on 2026-12-25: the middle seat of the rear row, which was never
   offered the day before, was entered from both doors.

With these the gun followed the view from end to end (-30 to 12 degrees up and down; 29 and 26
degrees across) in both guns on 2026-12-25, server and client on one PC. Not tried there: how
the others see the gunner on a second client.

[DESIGN] Code for points 1 and 2, written from the working mod with generic names (the travel
constants are those of the tested build; `LOOK_AT_*` are the body's look angles at the ends
of that travel; `GunSeatOf` and `GunAngles` stand for your own lookup of the seat and of the
gun's angles, and as they are here they do nothing):

```c
// Not compiled in this form: it only passed this pack's offline script checker.
const float GUN_PITCH_LOW = -30.0;   // degrees, gun pointing down
const float GUN_PITCH_HIGH = 12.0;   // degrees, gun pointing up
const float GUN_YAW = 29.0;          // degrees to either side
const float LOOK_AT_LOW = 85.0;      // body look pitch with the gun at GUN_PITCH_LOW is -85
const float LOOK_AT_HIGH = 85.0;     // body look pitch with the gun at GUN_PITCH_HIGH is +85
const float LOOK_AT_END = 90.0;      // body look yaw with the gun at GUN_YAW
const float PLAY = 0.05;             // degrees either side of the gun left to the body

int GunSeatOf(PlayerBase player)            // yours: gun's seat while the player is in it, else -1
{
    return -1;
}

void GunAngles(PlayerBase player, out float yaw, out float pitch)   // yours: that gun, in degrees
{
    yaw = 0;
    pitch = 0;
}

float LookUp(float pitch)
{
    if (pitch < 0)
        return LOOK_AT_LOW * pitch / -GUN_PITCH_LOW;
    return LOOK_AT_HIGH * pitch / GUN_PITCH_HIGH;
}

float LookAcross(float yaw)
{
    return LOOK_AT_END * yaw / GUN_YAW;
}

#ifndef SERVER
modded class DayZPlayerCamera1stPersonVehicle
{
    protected int m_GunSeat = -1;

    override void OnActivate(DayZPlayerCamera pPrevCamera, DayZPlayerCameraResult pPrevCameraResult)
    {
        super.OnActivate(pPrevCamera, pPrevCameraResult);
        m_GunSeat = -1;
    }

    override void OnUpdate(float pDt, out DayZPlayerCameraResult pOutResult)
    {
        m_GunSeat = GunSeatOf(PlayerBase.Cast(m_pPlayer));
        super.OnUpdate(pDt, pOutResult);
    }

    override float UpdateUDAngleUnlocked(out float pAngle, out float pAngleAdd, float pMin, float pMax, float pDt)
    {
        if (m_GunSeat < 0)
            return super.UpdateUDAngleUnlocked(pAngle, pAngleAdd, pMin, pMax, pDt);
        vector aim = m_pInput.GetAimDelta(pDt);
        pAngle = Math.Clamp(pAngle + pAngleAdd + aim[1] * Math.RAD2DEG, GUN_PITCH_LOW, GUN_PITCH_HIGH);
        pAngleAdd = 0;
        return pAngle;
    }

    override float UpdateLRAngleUnlocked(out float pAngle, out float pAngleAdd, float pMin, float pMax, float pDt)
    {
        if (m_GunSeat < 0)
            return super.UpdateLRAngleUnlocked(pAngle, pAngleAdd, pMin, pMax, pDt);
        vector aim = m_pInput.GetAimDelta(pDt);
        pAngle = Math.Clamp(pAngle + pAngleAdd + aim[0] * Math.RAD2DEG, -GUN_YAW, GUN_YAW);
        pAngleAdd = 0;
        return pAngle;
    }
}
#endif

modded class PlayerBase
{
    protected bool m_LookHeld;

    override void CommandHandler(float pDt, int pCurrentCommandID, bool pCurrentCommandFinished)
    {
        super.CommandHandler(pDt, pCurrentCommandID, pCurrentCommandFinished);
        if (pCurrentCommandID != DayZPlayerConstants.COMMANDID_VEHICLE || pCurrentCommandFinished)
            return;
        HumanCommandVehicle ride = GetCommand_Vehicle();
        if (ride && GunSeatOf(this) >= 0 && !ride.IsTransitioning())
        {
            float yaw, pitch;
            GunAngles(this, yaw, pitch);
            m_LookHeld = true;
            SetLookLimits(LookUp(pitch) - PLAY, LookUp(pitch) + PLAY, LookAcross(yaw) - PLAY, LookAcross(yaw) + PLAY);
        }
        else
            FreeGunLook();
    }

    override void OnCommandVehicleFinish()
    {
        FreeGunLook();
        super.OnCommandVehicleFinish();
    }

    protected void FreeGunLook()
    {
        if (!m_LookHeld)
            return;
        m_LookHeld = false;
        SetLookLimits(-85, 85, -160, 160);
    }
}
```

## A mounted gun's travel: measure the clear view around the sight first (added 2026-12-24)

Before fixing the travel of a mounted gun, compute the clear view around the sight at every yaw
and pitch against the hull, not only straight ahead. [EXACT][CLAIM-VEH-GUNNER-CLEAR-VIEW-130] In
one measured case (a helicopter `CarScript`, 13 seats, two window guns; computed offline on one
hull, 2026-12-24, not seen in the game):

- A window post came between the eye and the sight beyond 27 degrees towards the tail. A drawing of
  the gun pointing straight ahead did not show it: the obstacle was not in front, it was at the
  side of the arc.
- The travel was cut to what is clear: 33 degrees towards the nose and 27 degrees towards the tail
  for each gun (before: 36 degrees each side), 12 degrees up and 30 degrees down.
- The author reports the sight clear with an 8-degree margin at 420 positions of the two guns: 21
  yaws every 3 degrees, from -27 to +33 for the left gun and from -33 to +27 for the right one, by
  10 pitches from 12 down to -30 degrees (the author's programs walk that grid, give the free
  degrees to each side of the sight at one angle, and take the margin in degrees).
- The eye also slides forward along the sight line: up to 0.20 m with the gun pointing 30 degrees
  down, and up to 0.30 m as `|yaw|` rises from 9 to 27 degrees, the larger of the two.

How to check it: from the eye position, cast a ray along the sight line and 6 more around it — m
degrees left and right, m up, `0.6 * m` down (0.6 times the margin, in degrees), and m/2 to each
side — against the hull triangles, and keep a (yaw, pitch) direction only when all 7 rays hit
nothing within 3 m. Do that at every yaw and pitch of the intended
arc, for each gun, in the hull frame.

## Cross-references

- `vehicle-weapon-system.md` (vault `DayZ_Vehicle_Skill/patterns`) — the fixed-turret sibling pattern.
- RPC dispatch bus used here (single fixed id + string function name) → `dayz-enforce-script-reference`
  ("Single-ID string-dispatch RPC bus (RPCManager)").
- Pose command work → `dayz-animation-pipeline` (`HumanCommandScript`, rider IK).
- Vehicle recovery of another SIBNIC mod → vault `30_Research/sibnic-gunner/INDEX.md`.

<!-- gunner-sib-extraction: findings f_002..f_015 | pbo: Gunner_SIB_NIC v2.61 | recovered 2026-07-07 -->
