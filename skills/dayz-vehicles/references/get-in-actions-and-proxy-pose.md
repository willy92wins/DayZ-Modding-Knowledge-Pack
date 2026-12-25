# Get-in actions and proxied-submodel pose

This reference isolates three commonly conflated layers: resolving a seat under
the cursor, registering a custom world action, and preserving the authored pose
of a `.p3d` instantiated by proxy.

## Get-in prompt: four ordered gates

[EXACT][CLAIM-R21-VEHICLE-GETIN-CHAIN] `ActionGetInTransport.ActionCondition`
accepts a seat only when all four links pass:

1. The cursor-hit ViewGeometry component maps through
   `Transport.CrewPositionIndex(componentIndex)` to a crew index. A single
   envelope component in front of the seat components can therefore make the
   mapping fail even when the seat cubes themselves are valid.
2. `CrewCanGetThrough(crewIndex)` returns true. The base `Transport`
   implementation returns false outside `CFGMODS_DEFINE_TEST`, so a custom car
   must provide the correct runtime override through its script class.
3. `IsAreaAtDoorFree(crewIndex)` passes its collision-box check around the
   `CrewEntry` transform.
4. At least one action selection passes `CanReachSeatFromDoors`. `CarScript`
   maps `seat_driver`, `seat_codriver`, `seat_cargo1` and `seat_cargo2` to
   `seat_con_1_1`, `seat_con_2_1`, `seat_con_1_2` and `seat_con_2_2`
   respectively, requires that memory point to exist, ignores vertical
   distance and applies a default 1 m horizontal limit.

(hasta 1.29: the four gates above, with door clearance via `IsAreaAtDoorFree`.)
(desde 1.30: `ActionGetInTransport.ActionCondition` first rejects when `!transport.CanGetIn()` (`ActionGetInTransport.c:36`; default `true` on `Transport` at `exp\scripts\scripts\3_Game\Vehicles\Transport.c:898-901`). Gate 3 in this build is `IsAreaAtDoorFreeDiag(crewIndex)` combined with `CrewCanGetThrough` (`ActionGetInTransport.c:54`). Gate 4 **is called from script** — see the block after the 1.29 anchors. Motorbikes that inherit `Motorbike_01_ColorBase` additionally require `GetAnimationPhase("SeatDriver") == 0.0` inside `CanGetIn()` (`Motorbike_01.c:89-95`).)

Inspect and fix them in that order. Rebuilding `seat_con_*` cannot help while
the cursor resolves an envelope component, and script changes cannot help while
the model lacks the final memory point.

Source anchors (1.30.164200 line numbers; on 1.29.0.163451 the condition was 1.29 `actiongetintransport.c:26-80`):

- `scripts/4_world/classes/useractionscomponent/actions/interact/actiongetintransport.c:26-69`
- `scripts/3_game/vehicles/transport.c:195-197,958-965,1084-1126`
- `scripts/4_world/entities/vehicles/carscript.c:2037-2056,2073-2095`

(desde 1.30, re-opened 2026-09-17:)

- `exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\Interact\ActionGetInTransport.c:26-69`
- `CanGetIn` default: `exp\scripts\scripts\3_Game\Vehicles\Transport.c:898-901`

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\Interact\ActionGetInTransport.c:36-37
		if (!transport.CanGetIn())
			return false;
```

The envelope-component failure was cross-checked in a custom vehicle; vanilla
source establishes the component-to-seat and subsequent condition order.

## Which seat the cursor gives: ViewGeometry component, then crew position (added 2026-12-24)

[EXACT][CLAIM-VEH-SEAT-PICK-VIEWGEO-130] `ActionGetInTransport` goes from what the cursor
touches to a seat in three steps, read in the 1.30.164423 scripts: the hit component of the View
geometry, that component's crew position, and the door distance.

- The target is `CCTCursorNoRuinCheck`, whose reach defaults to `UAMaxDistances.DEFAULT`, `2.0`
  m (`4_world/classes/useractionscomponent/actions/interact/actiongetintransport.c:13`;
  `4_world/classes/useractionscomponent/actions/actionconstants.c:114`). On the client it accepts
  a cursor hit within 2.0 m of the player's position or of the player's head
  (`4_world/classes/useractionscomponent/targetconditionscomponents/cctcursornoruincheck.c:11-15,40-43`);
  on the server it compares the object's position plus its collision radius (`:29-33`). The
  cursor's raycast reads the View geometry (`3_game/global/dayzphysics.c:88`); the caller
  leaves it at that default, building its `RaycastRVParams` from begin, end and ignore and
  setting only `flags`
  (`4_world/classes/useractionscomponent/actiontargets.c:250-257`).
- `target.GetComponentIndex()` is the component of that View geometry where the cursor hit. The
  action asks the transport for the crew index of that component and refuses the seat when it is
  negative: `int componentIndex = target.GetComponentIndex(); int crewIndex =
  transport.CrewPositionIndex(componentIndex); if (crewIndex < 0) return false;`
  (`4_world/classes/useractionscomponent/actions/interact/actiongetintransport.c:45-48`).
  `CrewPositionIndex` is native; its comment says it returns `-1` when no crew position
  corresponds to the component index (`3_game/vehicles/transport.c:195-197`). A component that
  no seat's selection covers, such as an envelope box in front of the seats, ends the action here.
- The action then takes the selection names of that component
  (`transport.GetActionComponentNameList(componentIndex, selections)`,
  `4_world/classes/useractionscomponent/actions/interact/actiongetintransport.c:57-58`; native
  `3_game/entities/object.c:192`) and accepts the seat when one of them passes
  `transport.CanReachSeatFromDoors(selections[i], playerPosition, 1.0)`
  (`4_world/classes/useractionscomponent/actions/interact/actiongetintransport.c:62-66`).
  `CarScript` maps `seat_driver`, `seat_codriver`, `seat_cargo1` and `seat_cargo2` to the memory
  points `seat_con_1_1`, `seat_con_2_1`, `seat_con_1_2` and `seat_con_2_2`, ignores the height and
  compares the horizontal distance with the `1.0` m it was given
  (`4_world/entities/vehicles/carscript.c:2037-2056,2073-2095`).

Two distances apply: 2.0 m from the cursor hit to the player's position or head, and 1.0 m from
the player to the door memory point of the seat selection found on that component.

[EXACT][CLAIM-VEH-SEAT-REACH-WRAP-130] The cursor target condition refuses a hit further than
2.0 m from both the player's position and the player's head
(`4_world/classes/useractionscomponent/targetconditionscomponents/cctcursornoruincheck.c:40-43`:
`distanceRoot <= m_MaximalActionDistanceSq || distanceHead <= m_MaximalActionDistanceSq`). What
worked, on a helicopter with 13 seats (seen in the game on 2026-12-25): in
`CreateConditionComponents` of a `modded class ActionGetInTransport`, wrap `m_ConditionTarget`
in a condition of your own that asks the usual one first and, only for those seats of that
vehicle, accepts a longer distance from the head to the cursor's hit (2.7 m there). Those seats
are chosen by the crew index of the hit component, not by its ViewGeometry component index: the
condition refuses when `CrewPositionIndex(target.GetComponentIndex()) < 10`; the rear row of
that cabin is crew seats 10 to 12. Seen on 2026-12-25: the middle seat of the rear row, which
had never been offered the day before, was entered from both doors.

### A seat selection can hold several blocks, each in its own `ComponentNN`

Checked offline on the installed 1.30 game's models (`Addons/vehicles_wheeled.pbo`, ODOL v56, read
2026-12-24; computed offline, not seen in the game): a `seat_*` selection of the View geometry may
hold more than one block, each one a connected piece of faces in its own `ComponentNN`.

| Model | Seat selection | Blocks |
|---|---|---|
| `Van_01` | `seat_driver` | 2: `component01` (28 faces), `component02` (16 faces) |
| `Truck_02` | `seat_driver` | 2: `component04` (60 faces), `component05` (60 faces) |
| `Truck_01_Chassis` | `seat_driver`, `seat_codriver` | 2 each: one 12-face block per component, in `component25`+`component26` and `component27`+`component28` |
| `Truck_01_Covered` | `seat_driver`, `seat_codriver` | 2 each: one 12-face block per component, in `component22`+`component23` and `component24`+`component25` |
| `TransitBus`, `TransitBus_big` | `seat_driver` | 2: 12 faces in `component20`, 12 in `component25` |

`Van_01` holds two blocks for `seat_codriver` too (`component03`, `component04`) and for
`seat_cargo1` to `seat_cargo3`. Other models give each seat one block of 8 points and 12 faces in
one component (`CivilianSedan` `seat_driver` = `component31`, and the same for `Hatchback_02`,
`Offroad_02`, `Sedan_02` and `OffroadHatchback`), and `OffroadHatchback` adds separate
`seatback_driver` and `seatback_codriver` blocks. Vanilla cars do both.

### What was measured on one hull

The author reports (2026-12-24, one hull, computed offline, not seen in the game):

- With one tall block per seat, 12 % of the looks from outside gave the seat looked at and 75 %
  gave another one.
- With cushion and backrest as two blocks per seat and a zone of its own for each seat, 54 % gave
  the seat looked at and 9 % another one; the rest were farther than 2 m, where the action does
  not reach.

Recipe, short enough to repeat (the author's offline ray program; a second one of his aims the same
rays at random points inside each seat's box): stand the player at eye height 1.60 m beside the
hull — 1.75, 2.05 and 2.4 m to the left and right of the centre line, at 25 stations along the
hull every 0.2 m from z = -3.5 m to z = 1.3 m, minus the places with no room to stand (114
standing places). From each, 153 rays in a fan towards the hull (17 azimuths from -56 to 56
degrees, 9 elevations from -38 to 10 degrees): 17,442 rays. The first visible front face of the
interior is the seat the player sees; the seat the game gives is the first View geometry block
along the same ray, counted only when its hit point is within 2.0 m of the head or of the feet,
as `CCTCursorNoRuinCheck` does. The second program uses 126 standing places (three distances on
each side, every 0.235 m from z = -3.4 m to z = 1.3 m), 5 random points inside each seat's box per
place, and drops a ray when a hull triangle is hit before its target.

## Cursor-targeted world action: two registrations, not the entity list

[EXACT][CLAIM-R21-VEHICLE-WORLD-ACTION] A custom `ActionInteractBase` offered
while the player looks at a vehicle needs both:

1. insertion of its typename from a `modded class ActionConstructor` override
   of `RegisterActions(TTypenameArray actions)`, after `super`;
2. addition from the existing `modded class PlayerBase` override of
   `SetActions(out TInputActionMap InputActionMap)`, after `super`.

Adding the action only to the vehicle/entity action list does not make the
player cursor evaluate it. In a measured failure, constructor registration was
present but `ActionCondition` was never called until the PlayerBase map also
registered the action.

Probe one boot with rate-limited log markers at: registration, action
construction, and `ActionCondition` after a successful target cast. Absence at
each marker identifies the dead link without changing the condition blindly.

Source anchors:

- `scripts/4_world/classes/useractionscomponent/actionconstructor.c:27-34,297-303`
- `scripts/4_world/entities/manbase/playerbase.c:1694-1741`

## Multi-LOD submodel instantiated by proxy

[EXACT][CLAIM-R21-VEHICLE-PROXY-AUTOCENTER] In the measured multi-LOD proxy
case, a visual-only submodel with no Geometry LOD was recentered during
binarization: the offset moved into ODOL `model_info.bounding_center` while the
shell proxy matrix remained authored, so the rendered part shifted.

The robust authoring gate is:

- add a Geometry LOD to the submodel, even an empty one;
- set its named property `autocenter=0`;
- after binarize, read the deployed ODOL and require
  `model_info.bounding_center == (0,0,0)` within the chosen numeric tolerance;
- compare the submodel MLOD/ODOL centroid and shell proxy transform against the
  expected world pose.

Treat a non-zero deployed bounding center as pose risk, not as proof of the
exact visual displacement. The evidence is cross-checked against one custom
vehicle plus working vanilla/community multi-LOD proxy controls; it is not a
claim that every single-LOD engine proxy follows the same path.

## Two caveats from the measured case (restored 2026-07-26)

- only ONE `modded class PlayerBase` per mod — put SetActions inside the existing one.
- prompt shown + hand animation playing + server state flipping (`[LFHELI-DBG] door open=true`) with NO visible door motion = the SCRIPT chain is fine; suspect the baked-anim side (selection content in the binarized ODOL, skeleton bone, axis) — the script/anim boundary is exactly SetAnimationPhase.

## The 1 m limit is a signature default, not what the caller passes (added 2026-09-07)

Gate 4 above says `CanReachSeatFromDoors` "applies a default 1 m horizontal limit". That number
is the **default in the signature** (`carscript.c:2073`), and it is not evidence about what runs:
**no vanilla script calls that method**. The engine invokes it natively, so neither `pDistance`
nor `pFromPos` are observable from script.

(hasta 1.29: the two sentences above — "no vanilla script calls that method"; native-only.)
(desde 1.30: **false**. `ActionGetInTransport.ActionCondition` loops selections and calls `transport.CanReachSeatFromDoors(selections[i], playerPosition, 1.0)` at `exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\Interact\ActionGetInTransport.c:62-66`. The third argument vanilla passes is `1.0`. The LFQuad2 measurement below remains a valid warning against guessing `pFromPos` from memory-point choice; instrument the 1.30 call if you change `GetDoorConditionPointFromSelection`.)

```c
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\Interact\ActionGetInTransport.c:62-66
		for (int i = 0; i < selectionCount; ++i)
		{
			if (transport.CanReachSeatFromDoors(selections[i], playerPosition, 1.0))
				return true;
		}
```

Measured cost of taking it at face value (LFQuad2, 2026-09-07): a quad whose
`GetDoorConditionPointFromSelection` returned the approach points `pos_driver`/`pos_codriver`
instead of centred ones was "corrected" to return the centred crew points. The change had three
true supports — two vanilla vehicles return centred points (`van_01.c:274`,
`offroadhatchback.c:371`), the sibling mod does the same, and the offline arithmetic gave 0.85 m
and 0.83 m against the 1 m limit. In game it broke two things at once: the driver entering from
the right ended up yawed 15-20 degrees, and the codriver became unreachable from **both** sides.
Reverted.

Before changing which memory point this method returns, **instrument it**: a logging override
that prints `pSeatSelection`, `pFromPos` and `pDistance` on every call costs one cycle and
settles what the engine actually passes. If it cannot be instrumented, the change is a bet:
ship it **alone**, never bundled with other changes, so the outcome is attributable.

## The occupant's pose comes from the ViewGeometry crew proxy, not the Memory point (added 2026-09-07)

Moving `crewdriver` in the **Memory LOD** does not move the occupant. Measured on LFQuad2 across
two runs differing only in that point (40 mm forward), with a probe printing player bone
positions in the vehicle frame:

    PEL   dX  -4.0   dY  -0.7   dZ  +1.4 mm      (143 and 1293 settled samples)
    LH    dX  +2.9   dY  +0.4   dZ  -0.9 mm
    RH    dX  -4.8   dY  +0.6   dZ  +3.3 mm

Nothing, and inside the noise (sd 0.05-0.08). The pelvis stayed at Z +0.2928 while the
ViewGeometry `crewdriver` proxy sat at +0.2948: 2 mm apart. Seventy millimetres of seat edits
applied before this was known moved the rider by nothing at all, across two review rounds.

**The anchors live in THREE places and must move together:**

    Memory LOD     crewdriver / crewcodriver                                   1 point
    ViewGeometry   crewdriver + proxy:\dz\vehicles\wheeled\proxies\crew_driver.001   3 points
    Geometry       only the proxy:\... name, NOT the crewdriver alias                3 points

Two traps when editing them. The two ViewGeometry names **share the same Point objects**, so a
script that iterates both selections shifts them twice unless it deduplicates by identity. And
the Geometry LOD carries only the `proxy:\...` names, so a verifier that looks up `crewdriver`
there raises `KeyError` instead of reporting a difference.

**Cheap offline check that catches a half-moved anchor**: compare each crew position's Memory
point with its ViewGeometry anchor. Two seats with different offsets mean somebody moved one copy
and not the others. On LFQuad2 that showed up as 18.9 mm of X disagreement on the codriver after
a centring edit, and the user reported it as the camera jumping for an instant on mounting: the
engine seats you with one anchor and corrects to the other.

**The healthy offset is zero, not merely equal across seats**
(claim: CLAIM-R21-VEHICLE-CREW-ANCHOR-OFFSET). LFQuad shipped 0.0 / 100.7 / 200.3 mm for driver and
codriver alike, and this check used to cite it as a healthy model. In game (DayZ 1.30.164200,
server and client, Survivor Animations) its rear seat showed the same one-frame camera jump. An
A/B on 2026-11-03 that moved only the six ViewGeometry anchor points onto the Memory points
removed it, and so did LFQuad v1.0.2 (2026-11-19), which moved the two Memory points onto their
anchors instead and the driver anchor 20 mm forward. The ViewGeometry anchor sets where the body
sits (section above): moving the anchors onto the Memory points dropped the rider 100 mm and
moved them 200 mm forward, so to keep a seat where it is, move the Memory point. A zero offset
does not rule the jump out: Arma2Quad has its anchors within 2 mm of its Memory points and its
user still reported a jump there (2026-11-02).

## A model proxy is a HOLE the engine fills from the attached item's `model=` (added 2026-09-07)

The section above is about preserving the authored pose of a `.p3d` instantiated by proxy. This
one is about a prior question that is easy to get backwards: **the proxy baked into the vehicle
does not fix which mesh appears there.** It reserves the slot and the transform; the mesh comes
from the `model=` of whatever item is attached, exactly the way fitting a ruined wheel changes
the wheel you see.

Vanilla states it plainly — same proxy on the car, different `model=` per item:

    class Hatchback_02_Wheel: CarWheel
        model = "\DZ\vehicles\wheeled\Hatchback_02\proxy\Hatchback_02_Wheel.p3d";
    class Hatchback_02_Wheel_Ruined: Hatchback_02_Wheel
        model = "\DZ\vehicles\wheeled\Hatchback_02\proxy\Hatchback_02_Wheel_ruined.p3d";

and every door is its own file, one per side, in a directory literally called `proxy\`:
`Hatchback_02_Door_1_1.p3d` (driver), `Hatchback_02_Door_2_1.p3d` (codriver),
`Hatchback_02_Door_1_2.p3d`. Source anchors: `DZ/vehicles/wheeled/config.cpp:8965,8987,9001,9123,9134`;
the same pattern holds for the Niva (`:858,883,905,1026`) and the CivilianSedan (`:4760,4781,4793,4916`).

**The consequence that costs a deployment.** That one `model=` governs BOTH the fitted part and
the loose inventory item, because they are the same entity in two states. So it cannot be used to
fix an inventory preview, a loose-item icon or a mounted mesh in isolation: change it and both
move together. Pointing a codriver door item at the driver door's `.p3d` puts a left-hand door on
the right-hand side of the car — measured in a deployed build of a custom vehicle (SUB_BRZ s79,
reverted in s80 with a negative gate; the failing case was reported by the user as the door on the
wrong side, not as a config error).

**Before changing a part's `model=`, name both consumers.** Write down what the fitted part should
look like and what the loose item should look like. If the answer differs, `model=` is the wrong
lever and the fix belongs in the part's own `.p3d`, in a separate item class, or in the
`hiddenSelections` of the host — not in a path swap.

Origin: cross-checked against vanilla config here; the deployed regression and its revert are
recorded in the SUB_BRZ project ledger, entry `S79-DOOR-MODEL-SWAP`.
