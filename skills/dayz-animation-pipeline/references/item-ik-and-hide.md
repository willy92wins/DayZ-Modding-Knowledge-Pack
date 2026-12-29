# Item carry-IK and hide-on-attach (Layer 1)

Two production-proven patterns, both Layer 1 (Claude produces in-sandbox), both sourced from working mods in this vault (`AI/10_Projects/DayZ_Vehicle_Skill/patterns/` — specifically `vanilla-ik-anim-reuse.md` and `slot-attached-item-hide-animation.md`). They reuse the vanilla animation system instead of authoring new clips — zero animator work, accepted visual debt.

## Pattern A — carry IK by reusing vanilla `.anm`

When the player picks up a large item (wheel, door, barrel), DayZ needs an IK animation describing how to hold it across poses. Authoring custom `.anm` is animator work; instead point the item at a similar vanilla `.anm`.

```c
modded class ModItemRegisterCallbacks
{
    override void RegisterHeavy(DayZPlayerType pType, DayzPlayerItemBehaviorCfg pBehavior)
    {
        super.RegisterHeavy(pType, pBehavior);
        pType.AddItemInHandsProfileIK(
            "my_Wheel",                                                       // my item class
            "dz/anims/workspaces/player/player_main/player_main_heavy.asi",   // workspace
            pBehavior,
            "dz/anims/anm/player/ik/vehicles/hatchback_02/Hatchback_02_Wheel.anm" // vanilla anm
        );
    }
};
```

Vanilla `.anm` catalog (observed in kt_roadkill — [TBD-verify] against `P:\dz\anims\anm\player\ik\vehicles\` before relying):

| item type | anm path |
|---|---|
| wheel (medium) | `dz/anims/anm/player/ik/vehicles/hatchback_02/Hatchback_02_Wheel.anm` |
| wheel (large/truck) | `dz/anims/anm/player/ik/vehicles/sedan_02/Sedan_02_Wheel.anm` |
| door | `.../hatchback_02/Hatchback_02_Door_PassengerL.anm` (L/R, Driver/Passenger variants) |
| hood / trunk | `.../hatchback_02/Hatchback_02_Hood.anm` / `..._Trunk.anm` |

Gotchas: the workspace (`player_main_heavy.asi`) is fixed per item weight class — pick the vanilla item closest to yours. IK can clip through the player if your item's proportions differ a lot from the vanilla reference — Layer 3 in-game test required. Using `PassengerL` for both door sides looks mirrored/odd; accepted compromise.

When to use: early-stage mod, no animator, item proportions close to a vanilla equivalent. When not: strong visual identity, or a wildly different shape (a 1.5 m tractor wheel on Hatchback IK looks wrong).

### Turn the model, not the ikpose (CocaLab, added 2026-10-03)

[EXACT][CLAIM-ANIM-ITEM-TURN-MODEL] When a vanilla ikpose already gives a natural pose and only the direction the item points in the hands is wrong, turn the item's geometry about its vertical, keeping its origin, instead of editing the ikpose. Confirmed in game by the user (DayZDiag 1.29, 2026-09-27, CocaLab commit `0569fea`): the tray `clab_tray.p3d`, turned 90° at assembly (`assemble_p3d.py --yaw 90`; `--yaw 0` rebuilds the previous p3d byte for byte) so that its 43 cm length lies along X, registered in `RegisterTwoHanded` with no ikpose of its own:

```c
pType.AddItemInHandsProfileIK("CLab_CocaTray", "dz/anims/workspaces/player/player_main/props/player_main_2h_pot.asi", pBehavior, "dz/anims/anm/player/ik/vehicles/BatteryTruck.anm");
```

That is the truck battery's ikpose (vanilla `TruckBattery`, `dayzplayercfgbase.c:867` in the unpacked `P:\scripts`, `:866` in 1.30.164014 Exp; wrists at +29.4 and −28.0 cm from the origin on X) with the pot's animation set, a pairing vanilla also makes for `GiftBox_Small` (`:1042`, `:1040` in 1.30 Exp: the pot's `.asi` with the cauldron's ikpose). The hands took the tray by its short ends in the battery's natural pose, and the pot's pour stayed. Before that, the pot's own ikpose put the hands through the tray, and an own ikpose with `RightHand_Dummy` turned about the wrong SEAnim axis broke the pose (frames and axes: `player-skeleton.md` §The frame an ikpose keys its helpers in). The grip was chosen in game among six vanilla ikposes, one test subclass of the item per grip, the method `weapon-in-hands.md` §Testing ikpose / grip variants uses for weapons. To shortlist candidates by size, the wrist's distance from the item's origin (`|t|` of the `RightHand_Dummy` key, measured offline 2026-10-03): pot 16.9 cm, cauldron 16.3, car battery 18.4, truck battery 31.0, car radiator 36.9.

### A pose of your own for a small item held in one hand (SR2M compensator, added 2026-12-29)

[EXACT][CLAIM-ANIM-SMALL-ITEM-GRIP-130] An item with no hand profile in its class or in any ancestor below `Inventory_Base` is held with that base's, the apple's ikpose (`dayzplayercfgbase.c:373`), and a small one can float. It happened to a compensator that inherits `ItemSuppressor`: vanilla registers its muzzle parts one by one (`:638-643`) and not that base, so the part hung 7 cm from the thumb. A weapon part cannot be turned to fit the hand, because the weapon places it by the same origin and axes. Make its ikpose from a vanilla one instead:

1. Copy the `.anm` of a vanilla one-handed item of about the same size, the donor. For a compensator of 51 × 26 × 20 mm it was the 9 V battery's, 46 × 27 × 16 mm (`dz/anims/anm/player/ik/gear/9v_battery.anm`, `:955`).
2. Leave the fingers as they are and change only `RightHand_Dummy`, whose key `(R, t)` takes the object to the hand (`player-skeleton.md` §The frame an ikpose keys its helpers in). To put your item where the donor was: `R' = R·Q` and `t' = t + R·(F(c) − Q·F(c'))`. Here `c` and `c'` are the centres of the donor's bounding box and of yours, each in the axes of its model; `F(x, y, z) = (x, −z, y)` takes model axes to file axes (explained below); and `Q` is the turn, in file axes, that lays your item the way the donor lies.
3. Write that position and that rotation in every key of the bone. The battery's file has one position key and two rotation keys, and the two rotations have to be the same so that the item stays still.
4. Register the file, calling `super` first:

```c
modded class ModItemRegisterCallbacks
{
    override void RegisterOneHanded(DayZPlayerType pType, DayzPlayerItemBehaviorCfg pBehavior)
    {
        super.RegisterOneHanded(pType, pBehavior);
        pType.AddItemInHandsProfileIK("MyMod_Compensator", "dz/anims/workspaces/player/player_main/player_main_1h.asi", pBehavior, "MyMod/animations/compensator.anm");
    }
};
```

The battery's file is `ANIMSET5` and was edited in place, in Python: the bias and multiplier of the bone's position and rotation in the table, then its keys. The v5 layout of `dayz-model-tools-harvest.md` §`.anm` binary format read it to the last byte. DayZATool's SEAnim (`skeletal-anm-enfusion.md`) has the same axes, in centimetres, but that route was not used here.

Before opening the game, measure the distance from the finger bones to the item's bounding box. For thumb, index and middle finger the new pose gives 13, 2 and 6 mm, and the same model in the apple's pose 12, 38 and 49. Vanilla has 14, 4 and 8 for the battery and 9, 1 and 3 for `MP5_Compensator`, each in its own ikpose. Seen in game on 2026-12-28 (DayZDiag 1.30.164484, a local server and one client) in third person, from behind and from the front: the part sits inside the fist, as the battery does. Another player has not seen it over the network. Two-handed items were not tried: their left hand is keyed in the object's frame too.

[EXACT][CLAIM-ANIM-ITEM-ANM-AXES-130] **The item's axes in an ikpose are not its model's: file (x, y, z) = model (x, −z, y)**, in metres. It is a quarter turn about X, not a mirror. Two checks fix the signs. On a photograph of a part held with the apple's ikpose, the finger joints were carried through the 48 ways of swapping and flipping axes: this one left them 15 mm from the fingers in the picture, the same one with the vertical flipped 20 mm, and the rest 52 mm or more. Over 209 vanilla pairs of one-handed ikpose and model, read offline, this one came first again, and flipping its vertical left the fingers further from the item in 55 pairs and closer in 6.

## Pattern B — hide-on-attach (animation source of type `hide`)

An item that lives in the `.p3d` (geometry + texture already there) appears/disappears based on whether it is attached to its slot. Visibility is a `hide` animation driven by a `user` source, toggled in the attach/detach lifecycle events.

`config.cpp`:
```cpp
class AnimationSources
{
    class hide_barrel1 { source="user"; animPeriod=0.1; initPhase=1; }; // start HIDDEN
};
```

`model.cfg` `class Animations`:
```cpp
class hide_barrel1 { type="hide"; source="hide_barrel1"; selection="barrel_1"; minValue=0; maxValue=1; hideValue=0.5; }; // hidden when phase >= hideValue
```

> **`hideValue`:** the selection is hidden when the phase is at or above it, so with limits 0..1 and `0.5`, phase 1 hides and phase 0 shows. `initPhase = 1` counts here because the `AnimationSources` class is named after the animation's `source` and is itself `source = "user"`. Do not swap `minValue` and `maxValue` to invert it: the part then stops reacting. Full rules, the working inversion and the evidence: `config-driven-animation.md`, "When a part is hidden, and how it starts". *(Was `[TBD-verify]` until 2026-12-24.)*

script `4_World/MyVehicle.c`:
```c
override void EEItemAttached(EntityAI item, string slot_name)
{
    super.EEItemAttached(item, slot_name);
    if (slot_name == "my_barrel1") SetAnimationPhase("hide_barrel1", 0); // phase 0 = VISIBLE
}
override void EEItemDetached(EntityAI item, string slot_name)
{
    super.EEItemDetached(item, slot_name);
    if (slot_name == "my_barrel1") SetAnimationPhase("hide_barrel1", 1); // phase 1 = HIDDEN
}
```

Key points: `initPhase=1` starts hidden (object spawns without the attachment); `_attached` sets phase 0 (visible), `_detached` sets phase 1 (hidden). DayZ fires `EEItemAttached` during `CreateInInventory`, so OnDebugSpawn-created items update automatically. The attached item is still a real inventory item — the hide only affects its representation on the host.
When to use: vehicles/objects with visible exterior cargo (jerry cans, barrels, spare wheels), modular elements where you do not want N `.p3d` variants. When not: if the item affects the collision (Geometry LOD) — then you need real `.p3d` variants, not a hide.

## Pattern C -- model swap by attach-state (two selections, item-side)

A cousin of Pattern B. Instead of hiding one selection, the item carries TWO full
selections -- a detailed `not_attached` model and a lighter `attached` model -- and swaps
which one renders when the item is attached to its slot (performance: show the cheap model
while attached/proxied). Driven from the ITEM's attach hooks, not the parent's.

Difference vs Pattern B:
- Pattern B: one selection, hidden/shown via a `hide` animation, toggled on the PARENT
  (`EEItemAttached`/`EEItemDetached`).
- Pattern C: two selections (two models), toggled on the ITEM
  (`OnWasAttached`/`OnWasDetached`) with `Show/HideSelection`.

`model.cfg` (own skeleton, both selections as bones; mirrors the vanilla flag's
folded/opened selections):
```cpp
class CfgSkeletons { class MyItemSkeleton { skeletonInherit=""; isDiscrete=0;
    SkeletonBones[]={ "attached","", "not_attached","" }; }; };
// class Animations: a hide-type anim per selection, source-driven; initPhase sets default.
```
`config.cpp`: an `AnimationSources` entry drives the swap; `hiddenSelections` still lists
only the texture selections.

script (item side) -- APIs verified vs vanilla (see `dayz-enforce-script-reference` ->
`verified-api-catalog.md`; entityai.c:3355/3364, inventoryitem.c OnWasAttached):
```c
void MyItem()  // constructor: default to the ground model
{
    ShowSelection("not_attached");
    HideSelection("attached");
}
override void OnWasAttached(EntityAI parent, int slot_id)
{
    super.OnWasAttached(parent, slot_id);
    HideSelection("not_attached");
    ShowSelection("attached");
}
override void OnWasDetached(EntityAI parent, int slot_id)
{
    super.OnWasDetached(parent, slot_id);
    ShowSelection("not_attached");
    HideSelection("attached");
}
```
Source: community technique (YouTube "How to change the model of a proxy attachment",
RXIFoFo5stY, 2026); author credits the vanilla flag (folded/opened) as the reference. The
script APIs are verified. For the `AnimationSource`/`initPhase` wiring apply the start value rule of
`config-driven-animation.md`; the vanilla flag's own config was not read for this. Selections must exist in Resolution + View
Geometry (and Geometry if the attached model needs collision).

## Pattern D — Dynamic Animation Instance Switching (DayZ 1.30) [EXACT]

In DayZ 1.30, Bohemia introduced native Enforce Script methods to dynamically switch the player character's animation instance (`.asi`) at runtime without needing to swap physical items in hands.

### Native `Human.SetAnimationInstanceByName`
```c
// [EXACT] exp\scripts\scripts\3_Game\human.c:1383-1384
	//! sets the animation instance of the player character - careful when using, could create desync if not used properly
	proto native	void		SetAnimationInstanceByName(string animationInstanceName, float blendingTime);
```

### Decoupling Hand Item Changes from Animation Instances
`HumanItemAccessor` allows mods to decouple item-in-hands changes from automatic animation instance transitions:
```c
// [EXACT] exp\scripts\scripts\3_Game\humanitems.c:111-118
	//! signalization from script to engine that item in hands changed
	proto native void	OnItemInHandsChanged(bool pInstant = false, bool pChangeAnimationInstance = true);
	
	//! enable whether the animation instance should change when switching the item in hand
	proto native void	EnableAutoAnimInstUpdateOnHandsChange(bool pNewValue);
	
	//! get whether the animation instance should change when switching the item in hand
	proto native bool	IsAutoAnimInstUpdateOnHandsChangeEnabled();
```

### Resetting to Unarmed Hands via "Empty" Profile
To return the player character cleanly to the default unarmed state, DayZ 1.30 registers an `"Empty"` hands profile in `DayZPlayerCfgBase.c`:
```c
// [EXACT] exp\scripts\scripts\4_World\Entities\ManBase\DayZPlayer\DayZPlayerCfgBase.c:1546-1549
	//! Empty profile to be able to switch back to this using SetAnimationInstanceByName
	{
		pType.AddItemInHandsProfileIK("Empty", "dz/anims/workspaces/player/player_main/player_main.asi", emptyHanded, "");
	}
```
The profile only makes that instance loaded: vanilla switches back by the `.asi` path, `SetAnimationInstanceByName("dz/anims/workspaces/player/player_main/player_main.asi", 1)` (`4_World/Entities/ManBase/PlayerBase.c:2112`), and a mod's child `.asi` registered the same way was switched to by its path (2026-09-28, `vehicle-rider-ik-pose.md` §Per-vehicle pose without a graph change). [UNVERIFIED] Passing the profile name `"Empty"` instead of a path has not been tried.

### Native Surrender System (No Dummy Item)
In 1.29 and earlier, the surrender emote (`HandsUp`) required spawning an invisible `SurrenderDummyItem` in hands. In 1.30 nothing goes into the hands any more, but the dummy item's profile is still registered so that `player_main_surrender.asi` is preloaded (`DayZPlayerCfgBase.c:1541-1544`, preload at `:1653`), and `PlayerBase` switches to it with `SetAnimationInstanceByName`:
```c
// [EXACT] exp\scripts\scripts\4_World\Entities\ManBase\PlayerBase.c:2086-2095
	protected void OnStartTransitionToSurrender()
	{		
		m_StartedSurrenderTransition = true;
		HumanInputController hic = GetInputController();
		hic.DisableProneCameraHorizontalRotation(true);
		g_Game.GetMission().AddActiveInputRestriction(EInputRestrictors.SURRENDER_TRANSITION);
		GetItemAccessor().EnableAutoAnimInstUpdateOnHandsChange(false);
		SetAnimationInstanceByName("dz/anims/workspaces/player/player_main/player_main_surrender.asi", 1);	
		m_SurrenderTransitionTimer = m_SurrenderAnimationTransitionTime;
	}
```
State is controlled via `player.SetSurrenderState(bool)` (`PlayerBase.c:2121`) and queried via `player.IsSurrendered()` (`Man.c:67`), completely eliminating dummy item desyncs.

## Syncing an object's pose to a continuous action (SP-442, added 2026-09-28)

(pot-emptying, 7 measured runs, client-server deltas within ±3 ms; measured in game, DayZ 1.30.164014 Exp) [EXACT]: probe first — a test `modded class` of the action logging the `OnStart*`/loop events, every `HumanCommandActionCallback.GetState()` change (`3_game/human.c:369-380`) and one sample per 0.1 s from `OnUpdateClient`/`OnUpdateServer` (both run every frame, `actionbase.c:1356` and `:1372`), each sample carrying the object's `GetAnimationPhase`. A `user` source has ONE `animPeriod` for both directions: if out and back take different times, drive the return with per-frame client targets. Two writers (the owning client locally and the server replicated) coexist only if they write the same target: the server writes start and end, the owning client carries intermediate states. State timings alone do not suffice: the engine starts the final segment 0.03-0.05 s after the loop and plays it 5-10% faster than at 30 fps, and the curve inside a segment is not linear — moving the object inside the animation removes the problem instead of softening it. Even with states matched to the millisecond, the non-anchor hand follows the vanilla graph curve.

### Unregistered carried items and animation switches

[DESIGN] Before moving the mesh, trace the item's class and ancestors through the hand profile registrations. A large object may inherit the generic one-handed fruit pose. Compare it with a stock object using the intended profile and measure both wrist targets in the same item frame. Confirm the result in game. During a command or animation instance switch, test empty hands and a carried item separately. Record the active instance, the pose after the transition and whether the correct pose returns on exit. <!-- claim: CLAIM-QUEUE-465-DAYZ-ANIMATION-PIPELINE -->

## A clip of your own right after an item's draw, with no pause

[EXACT][CLAIM-ANIM-DRAW-CHAIN-SOUND-EVENT-130] A flourish or a check that follows an item's draw leaves a visible pause if the script waits until the hands are idle. Start it from inside the draw clip:

1. In a child `.asi` registered as the item's hands profile, point the show line at your own clip (for a knife, `WeaponChange.ErcCro.KnifeSlotShow` and `WeaponChange.ErcCro.InventorySlotShow`) and the action line at the clip that follows (`ActionOnce.BatonExtendErc.Once` and its `Cro` twin).
2. In the show clip, add a `Sound` event with a user string of your own at the frame of `Weapon_Change_Show`, when the item is out.
3. In a modded player class, override `OnSoundEvent(string pEventType, string pUserString, int pUserInt)` (`4_World/Entities/DayZPlayerImplement.c:3484`). When the string is yours, set a flag and return; otherwise call `super`.
4. In `OnCommandHandlerTick` (`4_World/Entities/ManBase/PlayerBase.c:3038`), once the flag is set, call `AddCommandModifier_Action(DayZPlayerConstants.CMD_ACTIONMOD_BATONEXTEND, MyCallback)` (`3_Game/human.c:1597`, `3_Game/dayzplayer.c:781`) on the server and on the owning client.

The action cuts what is left of the show clip, since `ActionMaster` has `InterruptOthers 1` in the player graph (`player_main/Locomotion.agf:3617-3623`). The item change still finishes by itself.

Measured on DayZDiag 1.30.164484 on 2026-12-24, one server and one client, in five draws: from a belt standing (twice), crouched and jogging, and from a jacket standing. The event arrived on both sides every time. The action started 0.37 s into the draw (0.1 s from the jacket) with the hands still busy, the hands were idle 0.3 s later and the 1.4 s clip played to its end. The previous build, which waited for idle hands, showed the pause.

The clips are vanilla `.anm` files rewritten in Python by the mod's own generator, with the event added to their `EVNT` chunk. The DayZ Animation Studio writer refuses clips with events (`anm-direct-set6.md`).

**Not measured.** What other players see, prone, vehicles, firearms and other hands profiles.
