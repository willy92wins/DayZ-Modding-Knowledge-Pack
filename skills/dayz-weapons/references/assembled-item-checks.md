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

## Check a loose round all the way through

[source_verified] The magazine reads its configured ammoItems and checks the incoming item's type against that list. Check the exact pile class, including case. An inherited projectile, a matching calibre label and a chamberable weapon alone cannot establish magazine compatibility. <!-- claim: CLAIM-WPN-PILES-BY-ITEM-130 -->

[DESIGN] Verify every declared pile against the resolved magazine configuration, including inherited and explicitly empty arrays. In a separate controlled session, keep track of the source stack, a different stack, an empty magazine and the weapon. Record the class of each actual projectile at the server, the remaining rounds and a refusal of incompatible input. Distinguish inventory eligibility from an action the player completed.

## Check the container and the life of a computed row

[source_verified] Child accessibility in an inventory can depend on the location of an ancestor. Inspect the complete path, especially cargo and proxy cargo, when an apparently valid subassembly refuses a new child. <!-- claim: CLAIM-WPN-ANCESTOR-LOCATION-130 -->

[runtime_verified] In a dedicated diagnostic session, a set of refused operations succeeded after the same supports were placed on the ground. Existing children remained attached when the completed supports moved. Compare the same part and owner across locations before changing slot filters. <!-- claim: CLAIM-WPN-SUPPORT-LOCATIONS-130 -->

[runtime_verified] An assembly calculation lost temporary rows for ruined parts between collection and use. Keeping a strong reference for each collected position through the evaluation restored the physical mass and let nested branches complete without granting the ruined parts their ordinary bonuses. The trial covered a fixed-size scratch buffer. Its results do not establish that global scratch data is safe for recursive or overlapping callers. <!-- claim: CLAIM-WPN-TEMPORARY-ROWS-130 -->

[DESIGN] Exercise intact, ruined and mixed children on both a reused view and a fresh calculation. Check mass independently of modifiers. Replace one item with another of the same class and verify identity, damage and children. Fill the final buffer slot, reject overflow and make sure a following calculation cannot reuse a stale row. Keep entity references out of any retained scratch data.

## Rehearse a change of feed system

[source_verified] A saved weapon state can carry a numeric identifier interpreted by the weapon's finite state machine. A different machine can reuse a number for another state, or lack that number. The same displayed name and mesh offer no compatibility guarantee. <!-- claim: CLAIM-WPN-SAVED-STATE-IDS-130 -->

[DESIGN] Compare the old and new stable state identifiers, the detachable magazine, chamber, internal count, attachments and stored rounds. Retain the old class for recovery when an in-place change cannot preserve saved states. Test a real save and restart on a disposable profile with fixtures for both versions. A memory copy exercises only part of that path.

[source_verified] The internal-magazine reload loop can temporarily attach the source stack to the character's left hand. A rule requiring the source to stay in cargo on every frame can report a valid load as a loss. Check the current inventory location, owner and slot while the weapon manager is active. <!-- claim: CLAIM-WPN-LOAD-STACK-LOCATIONS-130 -->

[runtime_verified] With a chamber-first loop, the first accepted load filled the chamber. The internal count then rose one at a time. Both peers observed the same stack back in cargo between loads. The configured capacity included the chamber on the tested path. Treat that result as a property of the tested firing state machine. <!-- claim: CLAIM-WPN-CHAMBER-FIRST-CYCLE-130 -->

[DESIGN] Bind the actor, gun and stack identities before the first load. Accept a transient hand attachment only while the matching operation is running, on the same actor, with the expected event and stack. At rest require the expected location again. Compare chamber, internal count, loose rounds, ejected rounds and fired events on both peers. Reject the first excess round and test firing, feeding and unloading independently.

## Verify the actual economy tree

[runtime_verified] Defining a separate top-level entry for a loose parent did not install its child when the parent was created as a weapon attachment. Keeping that rule and nesting an attachments group inside the parent item in the weapon entry restored the missing children in a dedicated diagnostic test. <!-- claim: CLAIM-WPN-INLINE-CHILD-RECIPE-130 -->

[DESIGN] Check each occurrence, including the parent, the physical slot, the child and its multiplicity. A global parent-to-child map can leak attachments from one loadout into another. Preserve different loadouts for the same parent and define the loose parent's behavior separately. Reject cycles, missing paths, undeclared classes, extra attachments and accidental probability changes.

[DESIGN] Compare economy creation, a freshly populated debug object and normal inventory insertion under the same compiled configuration. A scripted spawn can choose a specific slot that the economy resolves differently. Test a host with multiple matching slots and inspect the occupied slot even when the expected child is present. Change one list at a time and log the effective order seen by the engine before interpreting a negative result.

[DESIGN] Register both XML files on a disposable mission. Verify the selected storage directory and a startup marker after economy initialization. Keep a negative control without the mission registration. Separate an explicit economy creation request from natural placement, persistence after restart and placement costs. A slow search warning alone cannot establish that an item never spawns.

## Compare the inventory with the custom screen

[runtime_verified] A shared inventory slot allowed parts on unrelated hosts even though the custom assembly screen rejected the same pairs. Confirm both the permission result and a real insertion attempt. <!-- claim: CLAIM-WPN-NATIVE-SHARED-SLOTS-130 -->

[DESIGN] Test matching and foreign profiles, a wrong caliber on a shared slot, and unmodified third-party items. Restrict changes to new operations in the intended class family. Before release, load an existing save with a formerly allowed combination, remove the part, verify recovery, and reject reinsertion where the updated rules require it. A simulated load flag cannot establish that a real save will survive.

## Check a restart without disturbing a live world

[runtime_verified] In a disposable world with no players, a running script and a successful economy initialization did not guarantee a later item save. The economy was idle and the dynamic sectors predated the operation. In a separate non-idle test the save and reload of those identities could be observed. <!-- claim: CLAIM-WPN-ECONOMY-IDLE-SAVE-130 -->

[DESIGN] Read the actual idle state after startup and again after the configured countdown. Use a disposable mission, controlled player activity or a test-only idle setting. Keep production settings and existing player files untouched. A script tick does not prove a save tick.

[runtime_verified] A test restart recovered an older sector after finding an empty newer file. The items under test reappeared after the earlier shutdown left an incomplete generation. In a later run, waiting for stable, populated sector generations before closing avoided that recovery message. <!-- claim: CLAIM-WPN-SECTOR-RECOVERY-130 -->

[DESIGN] Identify the storage path selected by the process. Watch the relevant generations, including numbered files. Check sizes, generation headers, timestamps and hashes across a quiet interval. Include related sector groups. Verify an independent backup after shutdown and before restarting. A restored item does not establish a clean shutdown or validate inventories of absent players.

## Trace host and child through creation

[runtime_verified] Inventory callbacks for some automatic attachments occurred during economy initialization before the mission's test marker. Other automatic creation paths used the same attachment sequence. A time window or a class name alone could not distinguish natural loot from a scripted delivery using the same recipe. <!-- claim: CLAIM-WPN-ATTACHMENT-BIRTH-130 -->

[DESIGN] Mark entry and exit around initialization. Bind a source, host identity, child identity and exact slot to each measured event. Test repeated queries, a refusal followed by an ordinary insertion on another host, a late failure, and a reload with an alternative already fitted. A repair must preserve the instance, its health, quantity and legal player choices. Measure potentially affected creation paths separately.

[runtime_verified] The server script compiler rejected a declaration that tried to modify an engine-defined optics class directly. A script-visible type name or a cast does not establish that the class can be extended with a modded declaration. <!-- claim: CLAIM-WPN-ENGINE-CLASS-OVERRIDE-130 -->

[DESIGN] Check the native declaration, script aliases and actual inheritance before choosing a hook. Compile both sides. If the nearest script class is shared, account for the field cost on unrelated instances, call the inherited method once, and close temporary state on failed requests, deletion and storage load.

## Read the evidence as the engine emits it

[runtime_verified] Passing a named string variable to Print produced a typed wrapper around the marker in a diagnostic log. A reader expecting a literal prefix missed the terminal record even though the script completed. <!-- claim: CLAIM-WPN-LOG-WRAPPER-130 -->

[DESIGN] Check one raw message first. Bind the run, channel, full timestamp, actor and sequence before removing an exact known wrapper. Reject mixed forms, extra suffixes, duplicated records and new channel names. Check the original file hash and pre-shutdown marker count before interpreting a normalized copy.

[DESIGN] Preserve state and equipment evidence even if the script reports no failures. Test the recipe against an independent list of visible components. A perfect match to a recipe that omits an entire subassembly can still produce an unusable or incomplete item.

## Check fit across levels of detail

[offline_tested] A magazine could fit the detailed receiver and still be visible through a simplified side wall. Body and magazine levels changed independently. A different assembly included a full copy of the removable stock in the receiver at several resolutions. <!-- claim: CLAIM-WPN-LODS-SEPARATE-130 -->

[DESIGN] Test each body level against each insert level, including the first-person model. In the detailed pair, intersect the actual surfaces with several cross-sections through the well. Check both edges of the insert and the notch against the release. In lower levels, inspect both side walls, the depth order and the visible silhouette. A coarse closed shell can intersect an internal component with no visible defect. Keep interior intersections separate from missing walls and protrusions.

[DESIGN] Before replacing a simplified section, verify that it shares no vertices or faces with animated parts or proxy triangles. Preserve the material paths, all UV sets, smooth normals, flags, selections and their weights. Compare every untouched level and all accessory frames after writing, then inspect the compiled model. A smaller triangle count is useful only while the result still covers the part it is supposed to hide.

## Repeat permission checks safely

[runtime_verified] A diagnostic layer that repeated an affirmative attachment query on the same pair during creation changed the resulting kit. A negative query was never turned into a positive one. The final inventory revealed the difference even when an earlier permission check returned true. <!-- claim: CLAIM-WPN-PERMISSION-REPEATS-130 -->

[DESIGN] Treat permission checks as observations. Probe repeated calls, re-entry while a parent implementation is running, a peer change, a later denial and an already occupied destination. Verify the resulting attachment, its original identity and parent, removal and a saved-world restart. A transient state that records an attempted call alone cannot certify that another layer subsequently accepted it.

[DESIGN] Preserve both an in-progress capture and the terminal capture of a diagnostic log. A writer may finish a line between reads. Treat a mismatch as inconclusive unless both original hashes, their exact byte prefix and every relevant marker can be verified. Never trim away an error, a repair or a partial test marker to obtain a pass.

## Check the support in the scene and in saved data

[offline_tested] A detachable assembly coincided with faces that were also embedded in the body. Comparing the complete triangles, texture coordinates and materials in the child's frame identified the duplicate. Several other touching components shared a plane with the opposite winding. A position-only match could have removed a legitimate contact surface. <!-- claim: CLAIM-WPN-SHARED-MESH-SEATS-130 -->

[DESIGN] Distinguish an embedded mesh, an always-drawn proxy, a detachable child and an empty mount. Check a bare scene and a populated scene in the client before enabling another part. When a duplicate is proved, preserve selection membership, animation pivots, collision, memory points and references in each level. Verify the empty state, then fit, remove and refit the same item. A shared mesh change affects every existing use of that model.

[DESIGN] For a restart test, compare the complete graph by persistent identity. Record each root, child, class, exact parent and physical slot in addition to counts. Check two identical parts exchanged across hosts, an empty alternative, and an intentionally different legal fit. Reject a result that silently restores all examples to a default position. A server-only world test cannot establish continuity of personal equipment.

## Verify the order of mixed loads

[runtime_verified] A dedicated server accepted two different compatible loads in one magazine. The later one fed first. Chamber observations and firing events agreed on the order. The incompatible source kept its original count. A separate direct-load check established admission only. <!-- claim: CLAIM-WEAPONS-MIXED-LOAD-ORDER-130 -->

[DESIGN] Resolve each incoming pile to its projectile. Inspect the magazine list, the allowed piles and the receiver chamber separately. Start with an empty chamber and known stack counts. Use two visibly distinct compatible types and an incompatible control. Record item counts, ordered contents, chamber class and real or simulated firing callbacks after each action. Preserve restrictions on unrelated magazines and shared base classes.

## Follow detachable parts through a factory kit

[runtime_verified] A factory kit contained three detachable levels below its root. The economy path and the debug path both produced the expected attachment chain. Removing a parent and placing it back preserved its fitted children in a separate inventory trial. <!-- claim: CLAIM-WEAPONS-THREE-LEVEL-KIT-130 -->

[DESIGN] Record the path from the root as pairs of physical slot and item type. Recheck the path in each construction mode. Try the retired parent, the new parent alone, an incompatible child, a full destination and a move with the child still attached. A hidden depth in a custom menu can remain accessible through an inventory operation. Test both interfaces before advertising a control.

[runtime_verified] In a controlled inventory test the difference between the measured loaded mass and the sum of dry component weights matched the contents of the magazine plus a single chambered round. <!-- claim: CLAIM-WEAPONS-CHAMBER-MASS-130 -->

[DESIGN] Measure the bare root, each loose component, the assembled dry kit, the loaded magazine and the chambered kit. Count a nested part once. State whether a displayed figure covers dry equipment or the entire carried load. Retain the unit and use an independent sum of measured components.

## Compare two loot distributions

[runtime_verified] In two paired economy trials, changing the allowed locations for loose attachments reduced slow placement reports on fresh worlds. The nominal quantities stayed fixed. Difficult placements remained, and the number of objects placed on the map differed. <!-- claim: CLAIM-WEAPONS-LOOT-DISTRIBUTION-130 -->

[DESIGN] Change only the selected location rules. Check each combination against the map's actual placed groups, containers, categories and available points. Preserve quantities, minimums, lifetimes, flags, other classes and kit recipes. Require exactly one active copy of each entry. Record the mission input set and the startup interval for each fresh world.

[DESIGN] Compare separate counts for slow searches, difficult placements and unrelated classes, together with the total number of objects and initialization time. Keep warning counts distinct from missing classes or failed assemblies. Test persistence after an upgrade in a different trial.

## Keep behavioral evidence when logs need review

[runtime_verified] A server compiler rejected a local variable called `owned`. Renaming only that variable and its references allowed the same diagnostic mission to compile. <!-- claim: CLAIM-WEAPONS-RESERVED-LOCAL-130 -->

[DESIGN] Preserve the original log verdict. When diagnostics appear before the first test event, compare their exact messages, channels and timing with a control. Report the observed behavior and the remaining diagnostics separately. Do not waive new errors or attribute a warning to the base game solely because it preceded the test.

## Weigh ammunition in its current location

[source_verified] The item type reads `weight` as an integer. A loose pile multiplies its count by the modified item weight, which includes the wetness factor. A detachable magazine adds its count times the floating-point `weightPerQuantityUnit` to its own modified weight. <!-- claim: CLAIM-WEAPONS-PILE-MAGAZINE-WEIGHT-130 -->

[source_verified] The weapon script visits each muzzle. A nonempty chamber uses the floating-point weight of the magazine class returned by `GetChamberAmmoTypeName`. An internal magazine visits its cartridges individually. Each bullet type leads through `CfgAmmo` and `spawnPileType` to a weight in `CfgMagazines`. <!-- claim: CLAIM-WEAPONS-CHAMBER-INTERNAL-WEIGHT-130 -->

[runtime_verified] Moving one cartridge from a detachable magazine into the chamber changed the measured total weight of an otherwise unchanged assembly. In a separate case, a fired chamber still contributed weight until extraction. These observations concern inventory accounting. They give no measure of projectile mass. <!-- claim: CLAIM-WEAPONS-LOAD-POSITION-MASS-130 -->

[DESIGN] Start with a dry weapon and its empty magazine. Keep the same physical items for each measurement. Record the change from the empty total for a loose stack, a filled magazine, one round transferred to the chamber, a spent case and extraction. Test each chamber and include a mixed internal load. Count a shared detachable magazine only once. Compare the calculated contribution with an independent, forced inventory weight reading. Keep full precision until display.

[DESIGN] Mark a missing class, an unreadable cartridge or an unsynchronized count as unknown. Keep the dry value available. Check which calculations consume the loaded value before deciding which rows to hide.

## Check the slot order and the physical tree separately

[offline_tested] Two nested attachments had different physical slots but shared one category in a calculation. The calculation treated the second entry as a duplicate. The predicted total fell short by one component's mass. <!-- claim: CLAIM-WEAPONS-ATTACHMENT-WEIGHT-KEY-130 -->

[DESIGN] Map each occupied position to the actual object. Compare the ordered list of numerical slot indices with a previously shipped version whenever the message format uses indices. Test that an old attachment loads into its original slot after an upgrade. For a new branch, verify both the assembly and a detached parent with its children still installed. Distinguish menu positions, physical attachments and components counted by the statistics.

[runtime_verified] A diagnostic mission failed to compile with a local variable named `reference`. After renaming only that variable and its uses, the mission compiled and reached its final test event. <!-- claim: CLAIM-WEAPONS-LOCAL-REFERENCE-130 -->

[DESIGN] Record the failing declaration and compiler output. When checking a suspected identifier conflict, change the name in isolation, compile through the game and confirm that the original test reaches the intended observation.

## Diagnose a visible slot that refuses an existing item

[source_verified] In the inspected scripts, `GameInventory.AreChildrenAccessible` delegates to the inventory owner. `EntityAI.AreChildrenAccessible` starts with the receiving object and walks up the hierarchy. For valid locations, `CARGO` or `PROXYCARGO` blocks access. Both `ATTACHMENT` and `HANDS` add one level. The check accepts a depth at or below `GameConstants.INVENTORY_MAX_REACHABLE_DEPTH_ATT`, which was 2 in this build. <!-- claim: CLAIM-WEAPONS-ATTACHMENT-DEPTH-131 -->

[source_verified] `ItemBase.CanReceiveAttachment` applies this check when the incoming object has a valid current location. `ItemBase.CanReleaseAttachment` checks access after the inherited release check succeeds. Other conditions can still reject the operation. <!-- claim: CLAIM-WEAPONS-ATTACHMENT-ORIGIN-131 -->

[runtime_verified] On a dedicated server, an existing battery could be fitted to a lamp at depth 2 with its support on the ground. With the support installed on another object, the battery slot remained visible but access failed at depth 3 on the ground and depth 4 in hands. <!-- claim: CLAIM-WEAPONS-BATTERY-REACH-131 -->

[DESIGN] Log the receiving object, each ancestor, location validity and type, slot visibility, and the actual move result. Count from the lamp when fitting the battery. A successful spawn directly in the slot does not prove that the player can move an existing battery into it. Test insertion and removal separately. Repeat with the parent on the ground, held and in cargo.

[runtime_verified] After a server restart, the installed battery kept its identity and partial charge. It was still connected and the light was off. <!-- claim: CLAIM-WEAPONS-BATTERY-RESTORE-131 -->

[DESIGN] For an upgrade, save one earlier assembly unchanged and one with the new child. After loading, compare identities, parent slots, condition, stored charge and switch state. Test changing the consumable with the support detached before changing access rules.

## Isolate a missing receiver or magazine in the preview

[runtime_verified] An assembled item displayed its attachments while the body and inserted magazine were invisible. A fresh preview showed the same fault. In separate client runs we changed only the parent model's `sections[]` list. Removing the entry covering the body brought back the body alone. Removing the entry covering the magazine proxy brought back the magazine alone. Removing a third entry that covered part of the body restored neither. An empty list restored both. A separate, unchanged object stayed visible across those runs. <!-- claim: CLAIM-WEAPONS-RENDER-SECTIONS-132 -->

[offline_tested] The compiled variant with the empty list retained named selections, animation definitions, bone weights, oriented faces, proxy transforms and bounding boxes. We aligned each screenshot using unaffected attachments. This kept the features under test out of the alignment step. <!-- claim: CLAIM-WEAPONS-RENDER-GEOMETRY-132 -->

[DESIGN] Start from a complete inventory tree and verify the actual loaded model. Separate membership of a named selection from its use as a render section. Change one declaration per experiment. Keep an untreated object in each run, include a real empty slot, and review insertion, removal, damage, material overrides and animations in hands before adopting the change. These observations apply to one asset. Clearing every model's sections could break intended visibility or retexturing.

## Check whether a proxy responds to inventory changes

[runtime_verified] In a controlled client comparison, some attachments stayed visible when their slots were empty, occupied and then empty again. In a second set of runs, each affected asset used an underscore in place of a hyphen in its filename. We updated the matching references. The visible geometry followed the slot contents throughout that cycle. <!-- claim: CLAIM-WEAPONS-PROXY-FILENAME-132 -->

[DESIGN] Compare the model path, proxy selection, configuration and compiled entry together. Test one name change at a time with an unchanged item as a control. Photograph both sides if another part may hide the detail. Include an intentionally fixed detail in the control set. Changing its path can turn a permanent part into an empty slot on existing items. Check a save from before the change with occupied and empty slots.

[DESIGN] If an exporter reorders faces, pair them by oriented geometry, UV coordinates, material and selection. Check tangents, section order and transparent surfaces independently. Mark results for geometry and appearance separately. Matching bounds support a framing comparison. Verify the lens material, sight picture and alignment in the client before accepting an optic.

## Test the held item separately

[runtime_verified] In the first run, the receiver was invisible both in the preview and in the character's hands. A magazine visible in the character's hands disappeared in the preview. In the second run, with revised render sections, the receiver appeared in all four pictures of the held item. We saw one magazine after each insertion and none after removal. These two views alone do not identify the cause. <!-- claim: CLAIM-WEAPONS-HELD-SECTIONS-133 -->

[runtime_verified] In each run, the same empty magazine moved from a bag to the item, back to the bag and onto the item again. The client reported a busy action and animation wait each time. The sampled animation channel for the magazine stayed at zero in both runs. The pictures and inventory log agree at the end of each transfer. We could not verify the motion between pictures. <!-- claim: CLAIM-WEAPONS-HELD-TRANSFER-133 -->

[DESIGN] Link the picture to a server and client observation of the same item and child. Record the parent, inventory slot, magazine well and cargo contents before and after each action. Let the player settle before reading the silhouette. Check for an arm, a strap and the background at the expected location of a removed object. A high count of edges there can come from an empty slot. Keep an unmodified comparison from the same camera angle.

## Compare sockets in the appropriate coordinate frame

[offline_tested] We compared a measured muzzle point with the prediction from the compiled model. Applying the child orientation and parent transform in order brought the prediction within one millimetre of the measured point. A reflected axis also passed the check at the tip but missed another point by 28 millimetres. <!-- claim: CLAIM-WEAPONS-HELD-FRAMES-133 -->

[DESIGN] Write down the local origin, axes and units for the parent and child. Derive the transform from their actual attachment in the client. Check the same point on the compiled mesh and on several independent views. Repeat at a lower level of detail. Keep the measurement specific to this part and pose.

## Check the names of test helpers

[source_verified] The game declares a generic class named `Link` and a class named `Slot`. The latter has a constructor with a floating point argument. <!-- claim: CLAIM-WEAPONS-TEST-HELPER-NAMES-133 -->

[runtime_verified] Two mission scripts used unqualified calls to helpers with those names. Each passed its offline checks and then failed during game compilation. In one case the compiler complained about converting a string to a number. After giving the helpers distinct names and updating their call sites, both missions advanced past compilation. <!-- claim: CLAIM-WEAPONS-TEST-HELPER-CALLS-133 -->

[DESIGN] When the compiler reports the wrong argument type, compare the error with the intended declaration and the declarations that the game loads. Search for constructors as well as methods. Use a project specific verb for the helper and leave unrelated, qualified calls alone. Compile the isolated test before changing a product class or rewriting its parameters.

## Include saved attachments in the upgrade test

[runtime_verified] An old save loaded after six attachment slots were added across four item types. The updated build could save and reload the new combinations. A separate copy of the newer save failed to load with the previous build. The first inventory error named an item that held the new attachments. The failure occurred before the custom wear data could be read. In a control using the same previous build with just those six slots restored, all 34 original object identities were present again. The server still reported separate diagnostics during shutdown. <!-- claim: CLAIM-WEAPONS-SAVED-SLOTS-133 -->

[DESIGN] Back up the entire world, mission configuration and matching package set together before an upgrade. Test with disposable copies. Record the first object the engine rejects and how far the inherited loader gets before looking at custom data. For each item compare its persistent identity, parent, attachment slot, condition and contents. Count cartridges in the chamber separately. Test the old save on the new version and restart after creating the new combinations. Keep the original backup intact. To roll back a live server, restore the matching older save and software together. Progress made since that backup will be absent.

## Check the battery connection on both machines

[runtime_verified] The server and client agreed on all seven items and their parents in a weapon assembly. The server showed the battery as the power source. The client saw a charged battery in the correct slot, but no power source. In a separate run, both sides identified the loose items before the server assembled them on the ground and moved the weapon to the player's hands. The two sides then reported the same power source through an off, on and off cycle. Charge fell while the light was on. These observations do not identify which step corrected the discrepancy. <!-- claim: CLAIM-WEAPONS-POWER-SOURCE-133 -->

[DESIGN] Record the battery's network identity, the source reported by the energy manager, the connection state, charge and work status on the client and server. Compare them before and after each move. Read the emitter state on the client. A daytime picture of grass can look the same with a working light. For a visual check, raise the item and compare a dark surface at the same distance and angle with the light off and on. Repeat with a previously saved assembly.

## Diagnose an invisible optic without changing its aim

[runtime_verified] A magnified optic was missing from an item preview in both a side view and an oblique view. The same item also disappeared when a second widget showed the same attached item in isolation. The inventory still reported it on the weapon. The hide animation was at phase zero. Switching only `useModelOptics` off did not restore it. <!-- claim: CLAIM-WEAPONS-OPTIC-PREVIEW-CONTROL-133 -->

[offline_tested] In the compiled model the `camo` selection covered both the glass and the housing. The two surfaces had different textures. The item configuration named `camo` in `hiddenSelections` and provided no replacement texture. <!-- claim: CLAIM-WEAPONS-SECTION-SURFACES-133 -->

[runtime_verified] Clearing only the `hiddenSelections` array on one optic restored its silhouette in both angles, both on the weapon and in the individual preview. A second optic with the original settings remained invisible. The original zoom and the hide animation were unchanged. <!-- claim: CLAIM-WEAPONS-OPTIC-PREVIEW-MATERIAL-133 -->

[DESIGN] Check which surfaces each selection addresses in the compiled visual levels. Compare textures and materials against the effective item configuration. Try one reversible change on one class and retain a matched control. Avoid painting all selected surfaces with the body texture. If the preview returns, check first person, the sight picture and the transition out of aiming separately.

## Check the full lens and the sight picture

[offline_tested] A reticle close to the centre of a sight coexisted with a dark crescent across the viewing area. The projected opaque part of the glass texture matched the dark pixels in two captures. Reversing the projection horizontally removed the match. <!-- claim: CLAIM-WEAPONS-GLASS-PROJECTION-133 -->

[DESIGN] Locate the eye point and facing direction on the compiled item. Project the texture coordinates of each camera-facing glass surface into the captured view. Check the full opening, especially its edges. Compare with an alternative projection that should miss the defect. Repeat after changing magnification and after leaving and re-entering the sight. Retain the original UVs of the metal housing.
