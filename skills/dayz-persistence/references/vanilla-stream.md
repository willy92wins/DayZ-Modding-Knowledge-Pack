# Vanilla Entity Stream Contract

## Scope

Use this contract only when the mod owns both the data and the entity, the data
is naturally part of that entity's save stream, uninstall survival is not
required, and outside-game inspection is not required. Otherwise return to the
router in `../SKILL.md`.

The engine hooks are `EntityAI.OnStoreSave(ParamsWriteContext)` and
`EntityAI.OnStoreLoad(ParamsReadContext, int)` returning `bool`
(`VANILLA/3_game/entities/entityai.c:2910`; `VANILLA/3_game/entities/entityai.c:2978`). The stream has no field names or
random access: correctness is the exact sequence of typed writes and reads.

## Normative write/load order

A subclass writes in this order:

1. Call `super.OnStoreSave(ctx)` so the base class owns the prefix.
2. Write every subclass field in one declared order and with one declared type.
3. If the subclass has an independent mod schema, write its own header inside
   its portion of the stream; do not reinterpret the hook's build version.

A subclass loads in this order:

1. Call `super.OnStoreLoad(ctx, version)` and return `false` if it returns
   `false`.
2. Read subclass fields sequentially in the exact save order and types.
3. Check the boolean result of every `ctx.Read` and return `false` on the first
   failure.
4. Stage values separately. Commit them to entity state only after every read
   and validation succeeds.

This propagation and fail-closed read behavior follows the vanilla contract at
`VANILLA/3_game/entities/entityai.c:2958-2974`. A load that consumed some bytes
before failure is still a failed load; byte consumption does not authorize
partial state.

## Version unit

The `version` argument is the DayZ save/build version produced by
`g_Game.SaveVersion()` (`VANILLA/3_game/global/game.c:435`). Vanilla subsystems
use storage-version gates at
`VANILLA/4_world/classes/playerstomach.c:255` and
`VANILLA/4_world/classes/playermodifiers/modifiersmanager.c:178`. These build
checks describe engine compatibility; they do not version a mod release.
(hasta 1.29: `GAME_STORAGE_VERSION` was 142 at
`stable-1.29\scripts\scripts\3_Game\Global\Game.c:5`; `SaveVersion()` was the
native at the 1.29 `game.c:434` cite.)
(desde 1.30: `GAME_STORAGE_VERSION` is 144 at
`exp\scripts\scripts\3_Game\Global\Game.c:5`; `SaveVersion()` is at `:435`.
`PlayerStomach.OnStoreLoad` is at
`exp\scripts\scripts\4_World\Classes\PlayerStomach.c:471` with a `version >= 140`
temperature read at `:492`. `ModifiersManager.OnStoreLoad` is at
`exp\scripts\scripts\4_World\Classes\PlayerModifiers\ModifiersManager.c:273`.)

## Variable-width super trap

`EntityAI.OnStoreSave` conditionally writes eight energy-component fields when
`m_EM` exists and writes none when it does not
(`VANILLA/3_game/entities/entityai.c:2917-2948`). Therefore the base prefix width
is a runtime property.

A reader that seeks to a remembered offset, skips a fixed number of fields, or
assumes that `super` always consumed the energy fields is wrong. With the
component absent it reads the subclass's first value as a base value and then
fails or misinterprets later bytes. Let the real `super.OnStoreLoad` advance the
context by the width that the matching base save wrote; begin subclass reads at
the resulting sequential position.

This trap applies even when a fixture with the component present passes. Test
both component-present and component-absent streams against the same reader.

(desde 1.30: energy is no longer the only optional prefix. `EntityAI.OnStoreSave`
calls `GetConstructionBasic().HandleStoreSave` **before** the `m_EM` block
(`exp\scripts\scripts\3_Game\Entities\EntityAI.c:2910-2914`); `OnStoreLoad`
consumes it only when `version >= 143` (`:2978-2984`). `ConstructionBasic`
writes nothing (`HandleStorageEvents` returns `false` at
`exp\scripts\scripts\3_Game\Systems\Construction_Basic.c:34-40`). `Rebuilding`
writes eleven ints when present. `PlayerBase` then appends
`ThermalBiasHandler` after the arrow manager with no version gate — a second
width that 1.29 did not have. Bodies:
[dayz-1-30-persistence.md](dayz-1-30-persistence.md).)

## Failure and ownership boundaries

- A wrong type, truncated field, failed base load, failed subclass `ctx.Read`, or
  trailing-layout mismatch rejects the load and preserves the pre-load state.
- Never convert a failed read into defaults and then report success. Defaults
  are valid only for an explicitly classified fresh or legacy case.
- Saving and loading must call `super` in the same relative position. Reordering
  the subclass prefix changes the wire contract.
- The stream belongs to the entity. If the mod that appended bytes disappears,
  no remaining handler understands or re-emits those bytes. Use CF ModStorage
  when uninstall/reinstall survival is a requirement. If the mod wrote in a base
  class, the vanilla values after its bytes break too: next section.

## Removing a mod that appends to a base class

[EXACT][CLAIM-PERS-MOD-REMOVAL-SHIFT] A mod that writes from a `modded class` of
`ItemBase`, `CarScript` or `BoatScript` leaves its bytes between what the base
class writes and what each subclass writes. Without the mod, the subclass reads its
first value from the mod's bytes, its second from the place of the first, and so on
to the end. The shift stays inside each object, because the file stores where its
script data ends. The engine keeps the objects and prints one
`Scripted variables corrupted upon` line for each. The next save then stores the
wrong values. After that, a restart brings back only what the game works out again
when it loads the object.

Measured on a live retail server, 1.30.164.484 (2026-12-24), after removing a
server-side addon that wrote one empty string, four zero bytes, in every object:

- 20,936 of those lines at the next start, and 0 in the four starts before it.
- In the save made 2.5 minutes later, 18,688 of 18,688 paired objects were exactly
  four bytes shorter.
- 691 of 691 weapons had `m_isJammed` true, 135 of 135 grenades had `m_Pinned`
  false, and a `DigitalCodeLock` had lost its code and its owner.

What each value does afterwards, read in the code and not seen in the game:

- `m_isJammed` is set again on the next clean load, when the weapon enters its saved
  state (`VANILLA/4_world/entities/firearms/weaponfsm.c:342-359`;
  `VANILLA/4_world/entities/firearms/fsm/states/weaponstablestate.c:72-83`).
- `m_Pinned` stays false, and the grenade is activated as soon as it moves anywhere
  but the hands (`VANILLA/4_world/entities/itembase/grenade_base.c:273-282`). `Pin()`
  puts the pin back only in a pinnable grenade (`:44-50`), and smoke grenades are not
  (`VANILLA/4_world/entities/grenade_base/smokegrenadebase.c:279`).
- A code, an owner or a quantity does not come back.

To remove such a mod:

1. Find out first whether it writes in `OnStoreSave`. A text search in a compressed
   PBO finds nothing. If it is someone else's mod, look in its documentation for an
   uninstall mode, or ask its author.
2. Start the server once with the mod in its uninstall mode, in which it reads and no longer writes,
   and let a full save finish. Remove it after that. If it has no such mode, a small
   addon that does the same can take its place for that start.
3. Look for mods that keep items in their own files, such as garages and virtual storages. What is put away
   there is not saved again:
   [items kept outside storage_1/data](world-save-files.md#items-kept-outside-storage_1data).
4. Remember the characters. Each one is rewritten in `players.db` only when its player
   joins, so those who stay away keep the old format.
5. Restore the save and the mod list together. An old save needs the mods it was
   written with.
6. Count the `Scripted variables corrupted upon` lines of the first start without the
   mod before letting anyone in, and compare them with the start before.

If the mod is already gone and the items loaded wrong, copy `storage_1` before the
server saves again. A save from before the removal can be converted to load without
the mod: [world-save-files.md](world-save-files.md#take-a-removed-mods-data-out-of-a-good-save).
To compare two saves, pair the objects by the 16-byte id
([where it is](world-save-files.md#layout-of-dynamic_nnn-and-vehicles)). The class is stored as a number: `hash = hash * 37 + lower-case byte`.

## Verification checklist

- Save and load order and types are identical.
- `super` is propagated before subclass fields.
- Every `ctx.Read` result is checked.
- State mutation happens only after the complete read succeeds.
- Both optional-component widths are exercised.
- The hook build version is not presented as the mod's format version.
- Uninstall behavior is declared rather than implied. A mod that writes in a base
  class ships an uninstall mode that reads and stops writing.
- (desde 1.30) Construction-present and construction-absent EntityAI
  prefixes are both exercised; PlayerBase thermal float is present on 1.30 MP
  saves; CombinationLock `version >= 143` is exercised against a 142 fixture.

## Vanilla stream version gates that 1.30 added

The 1.29 skill had no chronological table of item-stream bumps. 1.30 adds
these engine `version` cuts (the hook argument from `g_Game.SaveVersion()`,
not a mod `storageVersion`):

| Engine `version` | Writer | Extra field | Load gate |
|---|---|---|---|
| `< 105` (legacy remnant) | `CombinationLock` (until removed) | attached-bool | still skipped when `version < 105` (`CombinationLock.c:160-167`) |
| `>= 140` | `EntityAI` variables / `PlayerStomach` temperature | existing 1.29 gates | `EntityAI.c:3030-3035`; `PlayerStomach.c:492` |
| `>= 143` | `CombinationLock` | `int m_CombinationInside` | `CombinationLock.c:169-177` |
| `>= 143` | `EntityAI` construction handle | `Rebuilding` payload or nothing | `EntityAI.c:2981-2984` |
| (ungated on 1.30 MP load) | `PlayerBase` | `float m_TemporaryResistanceTime` | `PlayerBase.c:7525-7529`; `ThermalBiasHandler.c:72-77` |

`BaseBuildingBase` subclass suffix is unchanged: `super`, three sync ints,
`m_HasBase` (`exp\scripts\scripts\4_World\Entities\ItemBase\BaseBuildingBase.c:419-428`).

New 1.30 entity (no 1.29 fixture): `DigitalCodeLock` writes
`m_LockPIN` (string), `m_IsLocked` (bool), `m_DoorIndex` (int) after `super`
(`CodeLock.c:509-522`; `CodeLockComponent.c:271-291`).

Full `[EXACT]` copies:
[dayz-1-30-persistence.md](dayz-1-30-persistence.md).
