# Life support on EVA: oxygen, airlocks, pressure zones and the suit

A working EVA loop for a map with no air: the tank is an item quantity on a backpack, pressure zones are map
objects that register themselves, the airlock is driven from the door callbacks, the suit is validated per
slot, any bleeding counts as a breach, and a pressurized room gets a temperature floor. Everything here is
`source_verified` from the mod's scripts and configs; nothing was run in game.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## Oxygen: the tank is an item quantity, not a new variable

The EMSP backpack is the air supply, expressed with the item's own quantity: the config sets
`varQuantityInit` and `varQuantityMax` to 1200 and leaves `varQuantityDestroyOnMin` at 0
(Moon: core/clothing/bag_emsp/config.cpp:43-46). The player's scheduled tick accumulates time and, once per
second, applies a single negative `AddQuantity` to an equipped backpack of a whitelisted type — drain 1.0 per
second, multiplied by 2.0 while the suit reports a pressure leak, and only outside a pressurized or breathable
zone (Moon: core/scripts/4_World/entities/player/lifesupport.c:419-454, :159-164). That is 20 minutes of EVA
per full pack and 10 with a hole in the suit.

Nothing else is needed: "has air" is `GetQuantity() > 0`, which is exactly what the suit check reads
(Moon: core/scripts/4_World/entities/player/lifesupport.c:338-341), and the item survives reaching zero because
of `varQuantityDestroyOnMin = 0`. A cartridge tops it up instead of a dedicated action: `o2_cart` holds 600
(Moon: core/items/o2cartridge/config.cpp:32-35) and the refill action transfers `Min(missing, canister)` into
the backpack, so one full cartridge is half a tank (Moon: core/scripts/4_World/entities/actions/o2refill.c:216-239).

The pattern is worth copying because the quantity bar, the persistence and the network sync are all the item's
own; a timer that reads one equipped item needs no new saved variable and no RPC.

## Pressure zones: map objects that register themselves

A pressure zone is a `BuildingSuper` that inserts itself into a static array in its constructor and removes
itself in its destructor, so an object placed in the editor is a zone with no manager, no trigger and no
registration step (Moon: core/scripts/4_World/zones/land_pressurezone.c:1-34). The radius is per instance: 10 m
by default, and the airlock subclass sets 4 m (Moon: core/scripts/4_World/zones/land_moon_airlock.c:6-9).

The query walks the array and compares squared distances, no square root
(Moon: core/scripts/4_World/entities/player/lifesupport.c:48-65). Mind the short circuit: if **any** zone is
registered, the loop returns and the fallback that looks for a `moon_airlock` volume near the player never runs
(Moon: core/scripts/4_World/entities/player/lifesupport.c:51-72). Either the zones are complete for the map, or
they are all absent; a half-populated array silently disables the shape-based path. The cost is linear in zones
and the check is called from the 1 s life-support tick, from the mask check and from the temperature override
below, so keep the count small or spatial-partition it.

## The airlock: interlock, re-entry guard and air as a state machine

Two layers. The simple one is a two-door airlock whose `CanDoorBeOpened` returns false unless the opposite door
is closed, on top of the base check (Moon: core/scripts/4_World/zones/land_moon_airlock.c:11-26). The four-door
hab needs more, because its doors come in pairs: `DOOR_OUT_A`, `DOOR_IN_A`, `DOOR_OUT_B`, `DOOR_IN_B`
(Moon: core/scripts/4_World/hab_online_single.c:16-19). Asking to open a door while the opposite pair is open
does not simply fail — it closes that pair, queues the requested pair to open two seconds later and returns
false for the current request (Moon: core/scripts/4_World/hab_online_single.c:408-440).

The mirroring lives in `OnDoorOpenStart`: opening an outer door closes the inner pair and opens both outer
doors, opening an inner door does the reverse (Moon: core/scripts/4_World/hab_online_single.c:467-503). Those
nested `OpenDoor`/`CloseDoor` calls re-enter the same callback, so the body is guarded by a boolean that is set
before the nested calls and cleared after them; without it the first nested open recurses (the `Queued`
variants carry a second, per-pair flag so a pending open is not queued twice,
Moon: core/scripts/4_World/hab_online_single.c:328-344).

Air is a small state machine ticked on the server: the hab is pressurized while the electrolyzer inside is
burning; opening any outer door clears a `charged` flag; being pressurized with an inner door open sets it
again; and the airlock holds air only while pressurized, with no outer door open and charged
(Moon: core/scripts/4_World/hab_online_single.c:168-183). The main room is a separate question: it keeps air
unless one outer and one inner door are open at the same time
(Moon: core/scripts/4_World/hab_online_single.c:143-144). Both branches are guarded by the hab being
pressurized, so an unlit electrolyzer loses the air of the whole building with no door involved.

## "Dressed for the vacuum": whitelist by slot, and a grace period

Validation is per slot and by type, not "the player wears a suit". The helmet in `HEADGEAR` must be on the
helmet list; the suit is accepted in **any** of `BODY`, `VEST`, `ARMBAND` or `LEGS` — the first slot that holds
a whitelisted type is enough, so one garment covers the requirement; the backpack in `BACK` must be a
whitelisted type **and** have quantity left; boots and gloves are checked last. Any piece that `IsRuined()`
invalidates the whole set, and anyone inside a pressurized or breathable zone passes without wearing anything
(Moon: core/scripts/4_World/entities/player/lifesupport.c:317-354). The lists are static and filled lazily on
first use (Moon: core/scripts/4_World/entities/player/lifesupport.c:248-305).

The second half is what stops the suit from killing a player who is doing the right thing. Damage is not
applied on the first bad tick: there is a 2 s grace (`GRACE_MS = 2000`), which becomes 8 s
(`AFTER_REPAIR_MS = 8000`) counted from the last tick of an `ActionWorldCraft` running on a whitelisted item, so
swapping a filter or repairing a piece does not cost health. The grace tick checks every second and only starts
the damage loop once the player has been uncovered for the whole window
(Moon: core/scripts/4_World/entities/player/lifesupport.c:356-417).

## A suit breach rides the bleeding manager

Every wound that bleeds already goes through `BleedingSourcesManagerBase`, so the breach flag is hung there
instead of duplicating the damage table: both `AddBleedingSource` and `AddBleedingSourceEx` call `super` and
then, on the server only, set the player's breached flag (Moon: core2/scripts/4_World/MoonSuitRepair.c:3-25).
Whatever caused the bleeding, it lands in the same place, and the flag is replicated as a synced bool
(Moon: core/scripts/4_World/entities/player/lifesupport.c:461-470).

Repair needs no new action for the common case: the bandage action is modded so that an item inheriting from a
one-line `breach_dressing extends BandageDressing` class also clears the breach
(Moon: core2/scripts/4_World/MoonSuitRepair.c:1, :27-39). A duct-tape action exists as well and is gated on
`HasPressureLeak()` (Moon: core2/scripts/4_World/MoonSuitRepair.c:49-95, :106-112). Because the leak only
multiplies the oxygen drain, a breached suit is a timer, not an immediate death.

## A warm floor inside a pressurized zone

Heating a habitat by overriding the environment temperature is cheaper than heaters and heat triggers:
`modded class Environment` overrides the `protected` `GetEnvironmentTemperature()`, calls `super`, and — on the
server only, after casting `m_Player` — raises the result to a 20 °C floor when the player is in a pressurized
zone, so a 25 °C environment stays at 25 (Moon: core/scripts/4_World/moon_environment.c:1-31). Keep the
`protected` visibility and the server guard: the client's chain is left untouched, and the temperature the
client sees still comes from the replicated environment.

## Helmet fog with vanilla PPE

The visor fogs using the sandstorm's own effect widget instead of a custom shader: add
`EffectWidgetsTypes.HELMET_BREATH` to the active effects and trigger each breath by calling
`OnVoiceEvent(1.0)` on the widget list yourself (Moon: core2/scripts/5_Mission/MoonHelmetFog.c:22-53). The
period is `Math.Lerp(1.5, 3.6, stamina / staminaCap)`, so an exhausted player fogs more often
(Moon: core2/scripts/5_Mission/MoonHelmetFog.c:101-119).

Two practical points: the active-effects list is shared with every other system, so the mod re-adds its entry
every 2 s while the helmet is worn and removes it on unequip, and the check is pumped from
`MissionGameplay.OnUpdate` with a 0.25 s accumulator rather than per frame
(Moon: core2/scripts/5_Mission/MoonHelmetFog.c:74-99, :8-9; core2/scripts/5_Mission/mission/missiongameplay.c:11-16).
The helmet is identified by type in `HEADGEAR`, i.e. it is an explicit list, not a tag on the item
(Moon: core2/scripts/5_Mission/MoonHelmetFog.c:55-72).

## Hab-only actions: offer on the client, decide on the server

Pills, saline and blood, splints, sewing, disinfectants and every hand or head wash are gated on being inside a
hab, because that is where the helmet and gloves come off. The gate is one helper with two answers: a
pressurized zone counts on both machines, then the server asks the electrolyzer's ambient zone (what really
counts) and the client asks a looser pressurizable zone, so the action is offered wherever it plausibly works
and the server makes the call (Moon: moongear/scripts/4_World/moongear_habonly.c:9-18).

With that helper, 22 vanilla action classes return false in `ActionCondition` before their own logic runs, two
more gate the same way but only for one item each (hab-only pills, the hydroponics bottle), and three
wet-clothing actions are removed outright (Moon: moongear/scripts/4_World/moongear_habonly.c:32-297). Item
reskins that inherit the vanilla classes get the rule for free, which is the reason to hang it on the actions and
not on the items (Moon: moongear/scripts/4_World/moongear_habonly.c:1-8).
