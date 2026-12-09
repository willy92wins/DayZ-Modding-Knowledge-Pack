# CfgWeapons config contract

Authored 2026-07-07 (F4). `[VERIFIED in-game]` = a real in-game test in a project handoff;
`[VERIFIED-vanilla]` = read off disk; `[UNVERIFIED]` = inferred. Owns config inheritance, chamber / mag /
muzzle / optics slots, fire modes, recoil, dispersion, and jam CONFIG. The MOTION of the mechanism
(bolt/reload/fire/jam-unjam anims) is delegated → `dayz-animation-pipeline`.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Sections
marked `[source_verified]` come from that read; none of them was run in game, so none is
`runtime_verified`.

## Inheritance chain — NOT a straight line `[VERIFIED-vanilla]`

Script-side firearm hierarchy (`scripts\4_world\entities\firearms\`). **Cite-then-verify caught a spec
error here:** `RifleBoltFree_Base` descends from `Rifle_Base`, but `BoltActionRifle_Base` and
`Pistol_Base` extend `Weapon_Base` **directly**, not `Rifle_Base`.

```
Weapon (native)
 └─ Weapon_Base            (weapon_base.c:38)
     ├─ Rifle_Base         (rifle_base.c:10  — extends Weapon_Base)
     │   └─ RifleBoltFree_Base   (rifleboltfree_base.c:92 — extends Rifle_Base)
     ├─ BoltActionRifle_Base     (boltactionrifle_base.c:5 — extends Weapon_Base DIRECTLY)
     └─ Pistol_Base              (pistol_base.c:149 — extends Weapon_Base DIRECTLY)
```
Verified: `boltactionrifle_base.c:5` `class BoltActionRifle_Base extends Weapon_Base`;
`pistol_base.c:149` `class Pistol_Base extends Weapon_Base`. Do not assume a common `Rifle_Base` parent.

(desde 1.30, still `[VERIFIED-vanilla]` on this extract — extra script branches, same `Weapon_Base`
root. Full staging warning: `dayz-1-30-weapons.md`.)

- `RifleBoltLock_Base extends Rifle_Base` — `rifleboltlock_base.c:119`. `SCARH_Base : RifleBoltLock_Base`
  (`AutomaticRifle\SCARH.c`); `SCARL_Base : SCARH_Base` (`AutomaticRifle\SCARL.c:1`). Config for SCAR-H
  is `class SCARH_Base: Rifle_Base` (`exp\weapons_firearms\DZ\weapons\firearms\SCARH\config.cpp:40`).
  There is **no** `class SCARL` in that config in this build.
- `OpenBolt_Base extends Rifle_Base` — `openbolt_base.c:122`. `MP18_Base extends OpenBolt_Base`
  (`SMG\MP18.c:1`).
- `BoltActionRifle_ExternalMagazine_Base : BoltActionRifle_Base` —
  `boltactionrifleexternalmagazine_base.c:112`. `LeeEnfield_Base : BoltActionRifle_ExternalMagazine_Base`
  (`Rifle\LeeEnfield.c:1`).
- `Luger_Base : Pistol_Base` (`Pistol\Luger.c:1`) — pistol anim IDs via `Get*PistolAnimState()`
  (`pistol_base.c:611-629`), not a second FSM.

**`Weapon_Base` owns the FSM + jam state** `[VERIFIED-vanilla]` (`weapon_base.c`): `m_fsm` (`:49`),
`m_isJammed` (`:50`), `m_Charged` (`:54`), `m_WeaponOpen` (`:55`), `m_ChanceToJam` (`:72`),
`m_abilities` (`:48`).

**`RifleBoltFree_Base` builds the state machine** `[VERIFIED-vanilla]` (`rifleboltfree_base.c`):
`InitStateMachine()` (`:106`) with stable states `C00/C10/C11/C01/JF0/JF1` (`:94-99`), regexp
`[CLJ][01][01]` = closed/locked/jammed × nobullet/bullet × nomag/mag (comment `:128-129`), and ability
records for RELOAD (`:109-113`), CHAMBERING (`:115`), MECHANISM (`:117`), UNJAMMING START/END
(`:119-120`), FIRE JAM/NORMAL/DRY (`:122-124`).

### Choosing the config base

Inherit the config base of the vanilla / pack weapon whose ammo / mags / recoil / sounds / anims you
want for free; override only what differs.

- **MK47** `[VERIFIED in-game]`: config `A6_MK47_Base : A6_AKM_Base` + script `RifleBoltFree_Base`
  (`A6_MK47_dev\research\F0-herencia-decision.md:22-30`; `A6_MK47_dev\CLAUDE.md` "Decisiones fijas").
- **SR2M** `[VERIFIED in-game]`: config `A6_SR2M_Base : A6_PP19_Base` (`A6_SR2M\config.cpp:783`) — an SMG
  inheriting the A6 PP19 base, NOT an AK base. The base you pick is per-weapon; don't copy MK47's.

## Patching a vanilla weapon in place `[source_verified]`

A vanilla weapon is patched without cloning it: re-declare its own class name inside `CfgWeapons` with the
one field you want different and nothing else. The class loot and existing items point at is the class you
overwrite, so the change lands on every instance of that weapon, not only on what your mod spawns. The Moon
mod patches a run of vanilla rifles this way — `class AK101: AK101_Base`, `AK74`, `AKM` each re-declared
with four slots (`weaponButtstockAK`, `WeaponHandguardAK`, `weaponOpticsAK`, `weaponFlashlight`), `AKS74U`
trimmed to `weaponButtstockAK`, `LeeEnfield` ending up with `attachments[] = {}` (Moon:
moonweapons/config.cpp:91-110, :303-306).

Three rules fall out of those blocks:

- Parent is the vanilla `_Base` (`AK101_Base`, `AK74_Base`, `LeeEnfield_Base`), never a sibling clone:
  the patch is meant to sit directly on the vanilla definition.
- The array is **replaced, not merged**. Name every slot you want to keep; `{weaponButtstockAK}` is a
  deliberate trim, `{}` removes them all. This is not the same operator as the additive
  `magazines[] += {…}` form used in W-MAG2.
- Only the fields you write change. Everything unnamed is still inherited from `_Base`.

The mod carries no comment about reach. "Every instance, map loot included" follows from the patched
name being the one the loot table and existing items reference; it was not exercised in game here.

## Re-skinning a clone — `hiddenSelections` and its arrays `[source_verified]`

A colour variant needs no model, no new fire mode and no new slots: subclass the vanilla weapon, set
`scope = 2`, the two name strings and the arrays you care about, and inherit the rest. `Moon_SKS` sets
`scope`, `displayName`, `descriptionShort`, `color` and two selection arrays and stops there (Moon:
core/weapons/config.cpp:147-155).

The arrays do **not** have to be the same length, and `""` is not an error: an empty string means "leave
this entry of the base class alone". `Moon_SKS` re-skins a three-selection model with a three-entry
`hiddenSelectionsTextures[]` whose second and third entries are empty strings, and the same shape in
`hiddenSelectionsMaterials[]`, so only the first section gets the white PAA and its rvmat while the other
two keep the vanilla material (Moon: core/weapons/config.cpp:153-154). The reverse also ships: an optic
declares two selections and gives only one texture (Moon: core/weapons/config.cpp:56-63).

So read a "count of `hiddenSelections[]` must equal count of `hiddenSelectionsTextures[]`" checklist rule
as "when you mean to override every section". A deliberately shorter array padded with `""` is valid, is
the cheapest way to ship a variant, and leaves the untouched sections on the parent's texture or rvmat.

## Config fields `[VERIFIED-vanilla]` — read off the des-rapificado A6 AK config

Source `A6_MK47_dev\research\a6_ak_config\config.cpp` (unRap of `A6_Weapons\...\AK\config.bin`). Line
numbers are the 762×39 AKM block (the one the MK47 inherits from):

| Field | Purpose | Line |
|---|---|---|
| `initSpeedMultiplier` | weapon's factor on muzzle velocity (effective MV = weapon × ammo) | `:364` (also `:33`) |
| `chamberableFrom[]` | ammo types the chamber accepts (`Ammo_762x39` + variants) | `:367` |
| `reloadAction` | reload action (e.g. `"ReloadAKM"`) | `:374` |
| `modes[] = {"SemiAuto","FullAuto"}` | fire modes list | `:375` |
| `weaponStateAnim` | the weapon-states `.anm` (bolt/bullet driver) — anim-side artifact, path lives in config | `:378` |
| `class SemiAuto : Mode_SemiAuto` / `class FullAuto : Mode_FullAuto` | per-mode `dispersion`, rpm, recoil, soundsets | (per-mode blocks) |
| `dispersion` | per-mode cone | `:386` (in the mode block) |
| `magazines[]` | accepted magazine classes | `F0-herencia-decision.md:14` |
| `simpleHiddenSelections[]` | script-toggled simple selections (`hide_pistolgrip`/`hide_sidemount` on A6 AK) | `F0-herencia-decision.md:17` |
| `attachments[]` | exposed slots (`weaponOptics`, `weaponMuzzleAK`, `weaponButtstockM4`, `weaponForegrip`, `weaponLight*`…) | `F0-herencia-decision.md:18` |
| `inventorySlot` (proxy/mag) | the slot an attachment/proxy occupies (e.g. `"magazine"`) | (attachment/proxy blocks) |

SR2M adds `discreteDistance[] = {100,200}` for irons (product-spec B7); `class OpticsInfoRifle` is
forward-declared before `CfgWeapons` (`A6_SR2M\config.cpp:772`). Verify a field's exact line by grep
before quoting — the table above is the AKM block; your inherited base may differ.

## W-CFG1 — `Mode_SemiAuto` / `Mode_FullAuto` live at ROOT config scope `[VERIFIED in-game]`

SR2M bug #10 (`A6_SR2M\config.cpp:773-778`, the comment IS the root-cause note):
```
class OpticsInfoRifle;
// bug #10 ROOT CAUSE: vanilla Mode_SemiAuto/Mode_FullAuto live at ROOT config
// scope (dtain.pbo config.cpp:273,307; Mode_FullAuto has autoFire=1), NOT inside
// CfgWeapons. Declaring them inside CfgWeapons shadowed the real ones with empty stubs
// -> FullAuto lost autoFire -> engine dropped it -> single mode. Keep these at ROOT.
class Mode_SemiAuto;
class Mode_FullAuto;
class CfgWeapons
{ ... }
```
Forward-declaring `Mode_FullAuto` INSIDE `CfgWeapons` makes an empty stub without `autoFire=1` → the mode
is dropped → the weapon is stuck in single. The forward declarations MUST be at ROOT scope, before
`class CfgWeapons`. `[VERIFIED in-game]` a6-sr2m memory 2026-06-28.

`[UNVERIFIED]` the exact vanilla `bin.pbo` lines `dta\bin.pbo config.cpp:273,307` for `Mode_FullAuto
autoFire=1` — that comes from the SR2M config comment, not independently read (vanilla `bin.pbo` is
binarized). `[UNVERIFIED]` the vault note `dayz-weapon-config-crossproject.md` (INV-W1, SP-031), cited by
a6-sr2m memory as the durable home of this lesson, was not located this session — read it before
extending the cross-project config record.

## Fire modes — per-mode sounds, suppressor sets, overheating `[source_verified]`

`soundSetShot[]` is three entries: shot, tail, interior tail. A suppressor does not replace that array; it
gets its own one, `soundSetShotExt[]`, an array of rows, one row per suppressor. The RD-704's row is
`{"RD704_silencer_SoundSet","RD704_silencerInteriorTail_SoundSet","SKS_silencerInteriorHomeMadeTail_SoundSet"}`
— two interior tails, the third borrowed from another weapon — and the same row is repeated in its
`SemiAuto`, `Burst` and `FullAuto` blocks (Moon: moonrd704/config.cpp:167-169, :181, :197). That is the
evidence that the three positions are filled independently, not as a fixed shot/tail/interior triple.
`envShootingDecrease` and `envShootingDecreaseExt[]` sit next to them — the outdoors loudness factor
with the bare muzzle (`0.8`) and with each suppressor (`{0.05,0.05}`) — independent of the sound sets.

The particles and the heat model are declared once per weapon, under `class Particles`, not per mode:

- `class OnFire` holds `SmokeCloud`, `MuzzleFlash` and two chamber-smoke entries. The first chamber entry
  aims its particle at the cartridge memory points through `overridePoint = "Nabojnicestart"` and
  `overrideDirectionPoint = "Nabojniceend"`; the second sets only `overridePoint`, and the flash sets
  `ignoreIfSuppressed = 1` (Moon: moonrd704/config.cpp:206-231).
- `class OnOverheating` sets `maxOverheatingValue = 30`, `shotsToStartOverheating = 10` and
  `overheatingDecayInterval = 1`, then declares three `SmokingBarrel*` classes, one per band: each picks
  its particle with `overrideParticle` and restricts itself with `onlyWithinHealthLabel[]` — `{0,1}` for
  the two healthy levels, `{2,4}` and `{3,4}` for the damaged ones (Moon: moonrd704/config.cpp:232-255).

Both blocks hang off the weapon class, so a clone inherits whatever its base already had; write only the
bands whose particle you want to change.

## The jam / unjam system — CONFIG side

- Jam is a `Weapon_Base` state: `m_isJammed` (`weapon_base.c:50`), `m_ChanceToJam[]` per health level
  (`:72`). `[VERIFIED-vanilla]`
- `RifleBoltFree_Base` inserts the `WeaponActions.UNJAMMING` START/END ability records
  (`rifleboltfree_base.c:119-120`) and the `WeaponActions.FIRE` `FIRE_JAM` action (`:122`).
  `[VERIFIED-vanilla]`
- Vanilla firearm actions live in
  `scripts\4_world\classes\useractionscomponent\actions\weapons\` (`firearmactionunjam.c`,
  `firearmactionmechanicmanipulate.c`, etc.).

**Config side = you inherit the base's abilities; you supply the jammed selection state via
`weaponStateAnim`.** The MOTION of the unjam is delegated — the unjam-loop root cause (timer-driven ~5 s
hold, needs `LoopStart`/`LoopEnd`) is documented in `dayz-animation-pipeline` (a6-sr2m memory
2026-07-02). Do not try to fix a jam-motion bug from config here.

## Muzzles — re-opening an inherited muzzle class `[source_verified]`

A muzzle is a class inside the weapon's class tree, so a clone can re-open one and change only what it
needs: `class Moon_Magnum: Magnum` declares `class SecondMuzzle: SecondMuzzle` and inside it a
`class Single: Mode_Single` with its own `reloadTime`, `dispersion` and sound set, and does the same for
the third to the sixth muzzle (Moon: moonweapons/config.cpp:566-608). The name on the right of the colon
is the inherited muzzle, which is why the left side can repeat it.

The mod also re-declares the vanilla pistol with bare stubs: `class Magnum: Magnum_Base` holding
`class Single; class SecondMuzzle;` … `class SixthMuzzle;` (Moon: moonweapons/config.cpp:307-315).
Those stubs are not what makes the clone compile. The vanilla pistol already declares
`SecondMuzzle: Muzzle_Base`, with `ThirdMuzzle` to `SixthMuzzle` as children of it, each carrying a
`Single` mode, in the class `Magnum` inherits from (`pistols/magnum/config.cpp:93-157`, read in the
extracted vanilla data). Read the stub block as inert, and the six-muzzle layout as inherited, not
created here. Untested: whether the parser needs the forward declarations; there is no comment in the
mod about them.

## Attachments / optics slots

- `attachments[]` declares the slots the weapon exposes (`weaponOptics`, `weaponMuzzleAK`,
  `weaponButtstockM4`, `weaponForegrip`, `weaponLight*`…). An attachment attaches only if its own
  `inventorySlot` matches a slot in `attachments[]`.
- SR2M `[VERIFIED in-game]` v1 2026-06-25: an optics **mount** (`A6_SR2M_RailMount`) is a child slot —
  the mount occupies the weapon's optics slot and itself exposes a slot that accepts M4 optics
  (mount-gated optics). Two side slots use A6 switchables (`A6_SR2M\CLAUDE.md` "Decisiones fijas").
- `[UNVERIFIED]` the exact switchable rail flags (`hasRailFunctionality`,
  `CanAcceptLeft/RightFlashlight`) come from the SR2M product-spec changelog citing
  `A6_Switchable_Base.c:35-40` — re-read that file before writing an attachment section that quotes them.

## Optics — two ways to toggle a selection, and the near plane `[source_verified]`

An optic can declare `simpleHiddenSelections[]` and a `class AnimationSources` block, and the ACOG in the
Moon mod does both with the same four names — `jaydeeadsscoped`, `jaydeeadsunscoped`, `hide`, `show` (Moon:
MoonOptics/Attachments/Optics/acog/config.cpp:35). Its `AnimationSources` entries are all
`source = "user"` with `animPeriod = 0.1`, `initPhase = 0` on `hide` and `1` on the other three (Moon:
MoonOptics/Attachments/Optics/acog/config.cpp:89-115).

Same names means the same geometry can be toggled two ways — the simple selection from script, or
`SetAnimationPhase(name, phase)` — not that the two index spaces are interchangeable (see the
`GetHiddenSelectionIndex` vs `simpleHiddenSelections` rule). The simple-selection call takes an **index,
not a name**: `SetSimpleHiddenSelectionState(int index, bool state)`
(`VANILLA/3_game/entities/entityai.c:2877`), and the mod resolves it by reading `simpleHiddenSelections[]`
and calling `Find` on each name, returning early when any of them gives `-1` (Moon:
MoonOptics/scripts/4_World/MoonOptics/Entities/Firearms/Optics.c:1-17). Its script drives only that call,
so its `AnimationSources` block is unused by script; driving both on one selection at once is untested.
Pick one mechanism per selection and note which.

`OpticsInfo` also accepts `nearPlaneDistanceOverride`, set to `0.54` on the 6× ACOG (Moon:
lensfix/config.cpp:256) — the only class in the mod that sets it. The same optic shows how far the
per-optic tuning goes: its `OpticsInfoWeaponOverride` narrows the range to
`distanceZoomMin/Max = 25/200` with `discreteDistance[] = {25,50,100,200}`, against 50/50 and `{200}` on
the other ACOG config (Moon: lensfix/config.cpp:265-280, MoonOptics/Attachments/Optics/acog/config.cpp:76-88).
The depth-of-field tuple goes from `{1,0.1,20,200,4,10}` to `{1,0.147,20,180,4,10}` between the two —
read as enabled, focus distance, near blur, far blur, near start, far start; that reading is this file's
gloss on a six-value tuple, not something the config states. The near plane is the field that exists to
keep a high-zoom scope body out of the camera; it is set per optic here, and whether `0.54` is right for
your mesh was not tested.

## Mandatory parts — create your own before delegating `[source_verified]`

`Moon_Magnum` re-skins the vanilla revolver, and it wants its own ejector and cylinder rather than the
vanilla ones the base would fit. It overrides `AssembleGun()`, tests `FindAttachmentBySlotName(ATT_SLOT_EJECTOR)`
and `ATT_SLOT_CYLINDER`, creates `Moon_Magnum_Ejector` / `Moon_Magnum_Cylinder` into the inventory, and only
then calls `super.AssembleGun()` (Moon: moonweapons/scripts/4_World/MoonMagnum.c:1-11). The order is the
point there: vanilla `Magnum.AssembleGun()` delegates and then runs `SetGunParts()`, which creates
`Magnum_Ejector` and `Magnum_Cylinder` whenever those slots are still empty
(`VANILLA/4_world/entities/firearms/pistol/magnum.c:175-196`), so a clone that created its parts after
`super` would find the vanilla ones already fitted.

Both SCAR clones do the same for the front sight, with the raw slot string `"Scarh_FrontSight"` — vanilla
defines no `ATT_SLOT_*` constant for it, only `ATT_SLOT_CYLINDER` and `ATT_SLOT_EJECTOR` — creating
`Moon_Scarh_Front_Sight` (Moon: moonweapons/scripts/4_World/MoonSCAR.c:1-9). There the base does not fill
that slot: vanilla `SCARH_Base.AssembleGun()` only re-initialises the folding sight
(`VANILLA/4_world/entities/firearms/automaticrifle/scarh.c:79-84`), so the order is the mod's habit, not a
requirement. These two overrides are the whole weapon script the mod ships.

## Cite-then-verify

The firearm hierarchy is not linear (above) and per-mode blocks vary by base. Grep the field in
`P:\scripts\4_world\entities\firearms\` or in the des-rapificado config before writing it; keep the
`[VERIFIED in-game]` / `[VERIFIED-vanilla]` / `[UNVERIFIED]` labels.

## DayZ 1.30 — config / script contract deltas

Entity-side only. Details and `[EXACT]` blocks: `dayz-1-30-weapons.md`.

- **Script recoil vs CfgRecoils.** `SpawnRecoilObject()` returns `SCARLRecoil` / `LugerRecoil` /
  `LeeEnfieldRecoil` / `MP18Recoil` (`RecoilBase\Recoils\*.c`). Shipped `SCARH_Base` still sets
  `recoil = "recoil_fal"` in config (`SCARH\config.cpp:73`) — that is a different channel. Matching a
  5.56 SCAR-shaped mod to SCAR-H means inheriting that config block, then swapping `chamberableFrom` /
  `magazines[]` / script recoil; you cannot unRap a SCAR-L `CfgWeapons` class from this build.
- **Magazine attach/detach.** `FirearmActionAttachMagazine` requires
  `TestAttachMagazine(GetCurrentMuzzle(), mag, false, true)`
  (`Actions\Weapons\FirearmActionAttachMagazine.c:256`). `FirearmActionDetachMagazine_Old` is
  `[Obsolete("1.30: Use class FirearmActionDetachMagazine instead")]`
  (`FirearmActionDetachMagazine.c:13`). Open-bolt bases register the new detach action in `SetActions()`
  (`OpenBolt_Base.c:388`).
- **FSM repair on mag yank.** `Weapon_Base.EEItemDetached` → `ValidateAndRepair()` if
  `item.IsMagazine()` (`weapon_base.c:1143-1149`).
- **Explosives.** Do not call `ExplosivesBase.SetParticleExplosion` / `AddExplosionEffectForSurface`
  (both `[Obsolete("1.30: Handled in AmmoTypes instead")]`, `ExplosivesBase.c:306-310` and `:433`).
  Use `CfgAmmo` `particle` + `AmmoTypesAPI.GetExplosiveEffectData`.

## Spawning a loaded weapon, and the vanilla keys and calls around it (DayZ 1.30.164289)

Script paths are relative to the extracted vanilla `scripts/` tree, config paths to `DZ/weapons/` of the same
build.

- `Weapon_Base.CreateWeaponWithAmmo(string weaponType, string magazineType = "", int flags = CHAMBER)` and
  `SpawnAmmo(string magazineType = "", int flags = CHAMBER)` load a weapon from script; an empty magazine type
  picks one (`scripts/4_World/Entities/Firearms/Weapon_Base.c:748`, `:768`). `flags` is a bit mask of
  `WeaponWithAmmoFlags` (`:11-30`): `NONE` 0 (full magazine, nothing chambered), `CHAMBER` 1, `CHAMBER_RNG` 2
  (sequential chance per chamber), `CHAMBER_RNG_SPORADIC` 4 (independent chance per chamber), `QUANTITY_RNG` 8
  (random round count in the magazine), `AMMO_MAG_RNG` 16 and `AMMO_CHAMBER_RNG` 32 (random ammo type per round
  when the type is empty), `MAX_CAPACITY_MAG` 64 (pick the largest magazine instead of a random one). Presets:
  `SAMF_DEFAULT = CHAMBER | MAX_CAPACITY_MAG`, `SAMF_RNG = CHAMBER_RNG | QUANTITY_RNG` (`:41`, `:43`).
- Script queries on `Weapon` (`scripts/4_World/Entities/Core/Inherited/Weapon.c`):
  `GetInternalMagazineCartridgeCount(int muzzleIndex)` `:111`, `GetMagazine(int muzzleIndex)` `:240`. On
  `Weapon_Base`: `IsJammed()` `:427`, `CanFire()` `:1290` (chamber loaded and not fired out, not jammed, not
  lifted, not ruined), `OnFire(int muzzle_index)` `:1048`, `EEFired(int muzzleType, int mode, string ammoType)`
  `:341`.
- Firearm action classes in `scripts/4_World/Classes/UserActionsComponent/Actions/Weapons/`:
  `FirearmActionAttachMagazine` (+`Quick`), `FirearmActionDetachMagazine`, `FirearmActionLoadBullet` (+`Quick`),
  `FirearmActionLoadMultiBullet` (+`Quick`, `Radial`), `FirearmActionMechanicManipulate`, `FirearmActionUnjam`.
- Weapon config keys seen in vanilla: `chamberSize` (rounds the chamber or internal tube holds: 1 on most
  firearms, 5 on the Mosin, 7 on the Repeater; `firearms/mosin9130/config.cpp:32`,
  `firearms/repeater/config.cpp:30`), `chamberedRound` (`firearms/B95/config.cpp:27`), `recoilModifier[] =
  {1, 1, 1}` (`:39`), and `aiRateOfFire` / `aiRateOfFireDistance` on the launchers
  (`launchers/rpg7/config.cpp:26-27`).
- Magazine keys (`attachments/magazine/config.cpp:1845-1859`, `Mag_AKM_30Rnd`): `count = 30`,
  `ammo = "Bullet_762x39"` (the `CfgAmmo` projectile), `ammoItems[]` (the loose-round items it accepts),
  `tracersEvery = 0`.

## `CfgMagazines` — weight, capacity and what the magazine takes `[source_verified]`

- **Weight.** `weight` is the empty body; a loaded magazine weighs `weight` + `weightPerQuantityUnit ×
  count`. The mod's 5.56 40-round box is `weight = 100` with `weightPerQuantityUnit = 4` and `count = 40`
  (4 g a round, 260 g full; Moon: core/weapons/config.cpp:352-365), while its 8-round 12-gauge box is
  `weight = 320` with `weightPerQuantityUnit = 40` (Moon: core/weapons/config.cpp:382-395) — that field,
  absent from the key list above, is what makes a shell weigh ten times a rifle round.
- **`ammo` vs `ammoItems[]`, on a shotgun.** The key list above already separates the `CfgAmmo` projectile
  (`ammo`) from the loose rounds the magazine accepts (`ammoItems[]`). What a shotgun adds is the case
  where the second list is the *only* distinction that matters: one `ammo`, `Bullet_12GaugePellets`, and
  four entries standing for pellets, slug, rubber slug and beanbag (Moon: core/weapons/config.cpp:393-394).
  Anything that picks a shell type by projectile alone sees all four as the same round.
- **Capacity.** A new capacity is a subclass of the closest vanilla magazine of that calibre, with
  `scope = 2` and its own skin fields; `count`, `ammo` and `ammoItems[]` come from the vanilla parent.
  The mod's four .22 magazines — the MkII ten-round box and the Ruger 10, 15 and 30 — sit on four
  different vanilla bases and redefine none of the counts (Moon: core/weapons/config.cpp:483-518).
- **The script class must exist, same name.** A `CfgMagazines` class with no script class of that name
  falls back to a generic `ItemBase` and loses its magazine storage. The RD-704 declares an abstract
  `moon_rd704_mag_base: Magazine_Base` (`scope = 0`) and a concrete `moon_rd704_mag` child
  (`scope = 2`) with the skins (Moon: moonrd704/config.cpp:277-301), and ships exactly two empty script
  classes with those names, the base extending `MagazineStorage` (Moon:
  moonrd704/Scripts/4_World/Magazines.c:1-7). Cloned weapons do not need this — they inherit the script
  class from `AKM_Base` and friends — while a brand-new magazine class does. The mod states no reason;
  the failure mode is inference from the declared inheritance, not a test with the script classes removed.

### Loose-round piles and one ammo box for every calibre

Loose rounds are `CfgMagazines` classes named **exactly like the vanilla ones** — `Ammo_45ACP`,
`Ammo_12gaPellets`, … — re-declared as `: Ammunition_Base` with one selection (`zbytek`) and one texture
(one class adds a second), and some also repoint `model` at their own `.p3d`
(Moon: moonweapons/config.cpp:1532-1619). Reusing the
vanilla name makes this a **global** reskin: every loose-round pile on the map changes look, loot you did
not place included. Clone a new name instead if you only want your own piles to change.

The 21 `Moon_AmmoBox_*` classes take the opposite route: each inherits its matching vanilla box, keeps
`rotationFlags = 17` and the selections `zbytek` and `camoground`, and repoints `model` at one of **two**
shared files — `762_20RoundBox.p3d` for the rifle and 12-gauge boxes, `556_20RoundBox.p3d` for 9×19, .45,
.380, .357 and .22 (Moon: moonweapons/config.cpp:833-851, :1137-1216). Two geometries serve 5.56, 5.45,
7.62×39 and ×54, .308, 9×39, 12ga, 9×19, .45, .380, .357 and .22 — 21 classes, 21 skins — so a new calibre
costs a texture and a class, not an export.
