# Modular weapons — test the assembled item

Start here when the content looks correct on disk but parts float, magazines take the wrong action, or a shot leaves its flash behind. Record the DayZ build, loaded package hashes, weapon, attachment tree and actual client or server role with each result. A test of a stripped receiver only covers the stripped receiver.

## Fit and inventory

[DESIGN] For each offered slot, compare the catalogue, effective config after inheritance, physical parent, native slot, model proxy and actual inventory. Walk the installed tree when reading an occupied slot. The preferred host for a new attachment can differ from the host of an existing item. Test the workbench, direct inventory and a preassembled parent. Reject duplicate occupants across parent and child. Retain a path to load, inspect and remove unsupported legacy fittings.

[DESIGN] When a kit and a world spawn disagree, read every script that supplies a debug kit, including weapon-specific overrides. Compare expanded trees, preserving class, parent and multiplicity. A global entry for a shared attachment can imply an unwanted extra child for just one weapon. Treat expansion of the XML as a prediction until an actual economy spawn is observed. Include the same parent spawned loose as a control.

[DESIGN] Register the part in its host frame. Compare contact rings, orientation, support, intersections, texture assignments, UVs and the assembled silhouette across all served visual LODs, the pilot view where present and the packed model. Check for baked copies under a removable part. Before changing a shared frame, test a second owner and the detached part. For a coordinated rebase, compare transformed vertices on a previously correct assembly. Matching the proxy origin alone cannot detect an inverted part or an offset child.

## Separate load, feed and fire

[source_verified] On 1.30.164484, `TestAttachMagazine` accepts separate occupancy and script checks. `CanChamberFromMag` asks about a cartridge entering the chamber. See `VANILLA/4_world/entities/core/inherited/weapon.c:218-226,249-255`. `MagazineStorage` derives from `Magazine` and registers load and empty actions in `VANILLA/4_world/entities/itembase/magazine/magazine.c:463-470`. `WeaponManager` routes the storage list through `TestAttachMagazine` and the pile list through `CanChamberFromMag` in `VANILLA/4_world/classes/weapons/weaponmanager.c:1277-1304`. Verify effective script type in the running build as well as config ancestry. <!-- claim: CLAIM-WPN-INVENTORY-ROUTE-130 -->

[runtime_verified] In a dedicated diagnostic trial, a set of items chambered successfully even though a separate inventory probe later found unexpected storage types. Pair a known detachable magazine with loose cartridges of the same calibre and a wrong-feed negative. Keep internal feeds separate. Record the storage type, native attach result, chamber state, rounds before and after, authoritative fired event and next-chamber state. A ready flag alone proves none of the last three. <!-- claim: CLAIM-WPN-ROUTE-CONTROL-130 -->

## Particle ownership and orientation

[source_verified] In `VANILLA/4_world/entities/weaponparticles.c:184-202` the local selection and position offset belong to the muzzle owner passed to the particle call. In `327-350` an explicit direction point uses a different branch from the direction vector. The latter adds a 270-degree rotation in the third component for an owner inheriting `ItemSuppressor`. This is an engine convention for that branch. Check the packed mesh axis and the proxy transform before adding any compensation. <!-- claim: CLAIM-WPN-EFFECT-OWNER-130 -->

[DESIGN] Compare a known native effect with bare, fitted and ruined variants of the modded item. Identify which event creates flash, smoke and light. Log owner, selected point, offset, orientation and world location per effect, with synchronized client and server shot counters. Measure the visual tip separately from the launch axis. When adjusting a reused descriptor, restore it after the call and test a different weapon immediately afterwards. Leave unrelated owners and explicit direction points untouched.

## A delayed error can outlive a passing shot

[source_verified] In `VANILLA/4_world/entities/firearms/flaresimulation.c:31-56` the main fire emitter is created outside multiplayer servers. `Simulate` and `FlareParticleUpdate` at lines 70–85 and 89–103 contain accesses to that emitter. Check which path actually runs on each peer before proposing a workaround. Keep the original behaviour where the emitter exists. <!-- claim: CLAIM-WPN-FLARE-PEER-130 -->

[runtime_verified] A 1.30.164484 dedicated run produced its expected firing events, then repeated null-reference exceptions during a flare update. The process survived. Capture raw diagnostic counts before filtering, the first stack and its time relative to the shot. Use a native flare and a modded launcher as controls. Observe the full configured effect lifetime with a live actor and evidence of simulation progress. Report firing and runtime health separately. A short wait after the final trigger can miss the failure entirely. <!-- claim: CLAIM-WPN-FLARE-RUNTIME-130 -->

## Internal magazine capacity and player input

[source_verified] The native R12 declares `chamberSize=7` and an empty external magazine list in `DZ/weapons/shotguns/remington_r12/config.cpp:27-43`. Its script inherits the chamber-first semiautomatic behaviour in `VANILLA/4_world/entities/firearms/shotgun/remington12.c:1-2`. Inspect the chambering loop and fire transition in that base class separately from the configuration. <!-- claim: CLAIM-WPN-INNER-REFERENCE-130 -->

[runtime_verified] A DayZDiag 1.30.164484 dedicated test of the native R12 held six cartridges in the internal magazine and one in the chamber. A further insertion failed. Treat this as a reference for that class and build. Confirm each derivative independently. <!-- claim: CLAIM-WPN-INNER-CAPACITY-130 -->

[DESIGN] Start empty. Track the pile, internal count and chamber after each insertion. Reject incompatible boxes and overfill without consuming ammunition. Fire once, wait for the next round, top up one, eject into a pile and reconcile the final count. Test the player action and its interruption with a connected client. A scripted chamber transfer cannot prove automatic cycling. Copying weapon state in memory cannot prove recovery after a server restart. When changing feed types, test a previously saved item with its old contents before switching existing classes.
