---
name: dayz-enforce-script-reference
description: "Use when: Enforce Script, config.cpp, ScriptRPC, SyncVars, OnStoreSave, CallLater, modded class, inputs.xml, crash/segfault. Language+config. Full UI/layout/Dabs: dayz-ui-development; persistence deep-dive: dayz-persistence. Also: does this class/method/enum exist (local API index, diff.yadz.app), Community Framework RPCs/modules, mod load order."
---

# Enforce Script Reference — Complete DayZ Modding Guide

Enforce Script is the OOP scripting language of the Enfusion engine used by DayZ.
It resembles C# but has critical differences that cause crashes if ignored.

This skill is organized as a quick-reference SKILL.md (rules, restrictions, checklist)
with detailed reference files for each domain.

---

## ENFORCE SCRIPT HARD RULES — ALWAYS APPLY

These restrictions apply to ALL Enforce Script code. Every rule has caused a real
crash, segfault, or silent failure in production.

### Cite-then-Verify Preflight (a correct `path:line` does not prove the symbol exists)

Before treating any vanilla Enforce API as callable, verify it is not trapped inside an `#ifdef` whose macro is never defined in the tree. Gate: `grep -rn "#ifdef <MACRO>\|#define <MACRO>" scripts/` — if only `#ifdef` hits appear, the code is DEAD in this build and the symbol does not exist.

Canonical case: `ActionManagerClient.PerformAction(int user_action_id, ActionTarget, ItemBase, Param)` at `actionmanagerclient.c:805` is a correct citation, but sits inside `#ifdef BOT` (opens `:803`, closes `:809`). `BOT` appears in the entire vanilla tree only as `#ifdef`, never as `#define` → the symbol does not exist in retail or diag. The real public entry point for dispatching an action by script is `PerformActionStart(ActionBase, ActionTarget, ItemBase, Param)` at `:811`, outside the block.
(hasta 1.29: `#ifdef BOT` is `ActionManagerClient.c:754-760`, `PerformAction` is `:756`, public `PerformActionStart` is `:762`.) (desde 1.30: `#ifdef BOT` is `ActionManagerClient.c:803-809`, `PerformAction` is `:805`, public `PerformActionStart` is `:811`. SP `PerformActionStart` ignores re-entry when pending/current exist; `GetActionState()` can return `UA_AM_INIT` while pending. Cite-then-verify still applies — `BOT` still has no `#define`. Bodies: `references/dayz-1-30-enforce-script.md`.)

The same gate applies to `proto native` declarations: **a correct citation does not prove the function is linked.** `GetFPS` is declared `proto native int GetFPS();` at `scripts/1_core/proto/proto.c:147` (same line in 1.29 stable and 1.30.164014 Exp), yet in DayZDiag 1.29 every call throws `Virtual Machine Exception — Function 'GetFPS' not linked` (measured 2026-09-14). A `proto native` line in the tree proves the declaration exists, not that the engine registered a native behind it: probe-call a `proto native` API once from a throwaway script before building logic on it. [EXACT]

**`CCINone` does NOT mean "hands must be empty."** `CCINone.Can()` returns `true` unconditionally (`4_world\classes\useractionscomponent\itemconditioncomponents\ccinone.c`). It means "no item condition", not "the player's hands must be empty". Reading it as "hands empty" produces dead checks and chases a fault that does not exist.

### Persistent time and player identity preflight (SP-207, added 2026-08-31)

Before persisting or ordering data across restarts, verify both the clock and the identity source:

- `CGame.GetTime()` is mission time in milliseconds (`3_game\global\game.c:1534-1535`). It resets on every boot. Use it for durations inside one session, never for a durable timestamp or cross-restart ordering.
- Build wall-clock timestamps from `GetYearMonthDayUTC` and `GetHourMinuteSecondUTC` (`1_core\proto\ensystem.c:100,76`). Store all UTC components needed by the ordering contract.
- `PlayerIdentity.GetId()` is the hashed identity intended for databases and logs (`3_game\gameplay.c:367-368`). `GetPlainId()` is explicitly not for databases or logs (`:369-370`), and `GetPlayerId()` is a reusable session ID (`:371-372`). Neither is a durable ownership key.

### Syntax Restrictions (compiler enforced or runtime crash)

1. **NO ternary operators** — `condition ? a : b` does not compile
2. **`++` / `--` WORK** — both prefix and postfix: `++i`, `i++`, `--i` (verified LBmaster production)
3. **`foreach` WORKS** — `foreach (Type var : array)` and `foreach (key, value : map)`. Avoid foreach on expressions returning temporary collections (may NPE)
4. **`+=` / `-=` WORK** — `x += y;` is equivalent to `x = x + y;` (verified LBmaster production)
5. **String literals as function params WORK** — `MyFunc("hello", "world")` is fine (verified LBmaster production)
6. **Multiline expressions — SCOPE RESTRICTED** — production compiles HAVE broken on multi-line BOOLEAN operators (`&&`/`||` split across lines: LF_VStorage F-NEW-1, HUD_Mod) and on multi-line string `+` continuation (bone-dump Print, dayz-animation-pipeline `references/weapon-in-hands.md:239`). Keep boolean conditions and string builds on ONE line, or split into single-line statements (`ln = ln + ...;`) — this is legacy ENF-R11g (see rule map below). Multi-line function ARGUMENT lists: [IN-GAME CONFIRMED, DayZDiag 1.29.163451, SP-127] a call whose argument list spans multiple physical lines kills the entire file and its module (`Can't compile "Mission" script module!` → server does not start). The error is reported on the line of the NEXT argument, not the opening line; the cascade (`Syntax error` line 1, `Unexpected scope` line 2) mimics file corruption. Vanilla contains some multi-line argument lists (`P:\scripts\3_game\worlddata.c:153-156` `Math.Lerp(`, `3_game\client\notifications\notificationsystem.c:307-311` `new NotificationData(`), so the safe scope is not fully characterized. Offline gate: any line ending in `(` or `,` (after stripping comments and trailing whitespace) is a risk — `tools/dayz-ui-lab/tests/test_probe.py::test_probe_mission_keeps_every_call_argument_list_on_one_line` (7 offenders in the failing file, 0 in the fixed). A mod that fails to compile passes any test asserting on source TEXT: the three tests covering this probe were green while the engine rejected the file entirely. The boolean case happened again in BattleRoyale PR #57 (2026-11-17): a `return a || b` split across lines with `||` at the start of each continuation line. The server log showed `Missing ';' at the end of line`, then `Expected ',' or ')', not a '||'`, then `Can't compile "World" script module!`. That code had passed `check_standalone`, the offline validator gate and three read-only LLM reviews; only booting the server caught it.
7. **NO same variable name in sibling `if`/`else` scopes** — hoist before conditionals
8. **NO `new array`/`map`/`Param` inside periodic ticks** — use `m_` fields, `.Clear()` each tick
9. **Explicit typing always; `m_` prefix on all member fields**
10. **Variables hoisted before loops and conditionals**
11. **Inline string concat WORKS** — `"Count: " + val + " items"` is valid (verified LBmaster production)
12. **Class constant read from a `static` method → `static const` (LL-478)** — plain `const`
    is fatal in retail (only the engine compiles); the "compiles" gate is a retail boot
    with `SERVER` before any review, and cascade errors are diagnosed fixing the first only
13. **`%` works only in integer context** — `float ox = (n % 4) * 0.7 - 1.05;` with `int n` fails with `Unknown operator '%'` and kills the mission init compile (measured in game, DayZ 1.30.164014 Exp; again on DayZDiag 1.30.164289 in a mod's `4_World`, `references/pitfalls-advanced.md`). [EXACT][CLAIM-ENF-MODULO-INT-ONLY] Every vanilla modulo is integer-context (`scripts/1_core/proto/enscript.c:652-661`, `scripts/3_game/cfgbunkerbroadcastjsondata.c:196`); no vanilla line applies `%` to a float. Compute the modulo into an `int` first (`int col = n % 4;`) and multiply the float afterwards.

<!-- corpus-stardz-2026-09-07 -->

### Additional Enforce absences / traps (StarDZ — historical unless noted)

Community traps **not** already covered by the hard rules above (skip ternary; IsDedicatedServer@load; sibling if/else redeclare; multiline args). Paraphrase only — do not vendor StarDZ chapter bodies.

| Trap | Rule of thumb | Claim / note |
|---|---|---|
| No do…while | Use while / `for` | CLAIM-STARDZ-ENFORCE-SYNTAX-ABSENCES |
| No `try`/`catch`/`throw` | Fail-closed returns; don’t invent exception flow | same |
| switch/case **falls through** without `break` | Always `break` unless intentional | same |
| No `nullptr` | Use `null` / `NULL` | same |
| No #include / no namespaces | Modules come from config.cpp CfgMods.defs | same |
| Default params must be literals or NULL | No call expressions as defaults | same |
| GetGame().GetPlayer() is **null on dedicated server** | Local player only; server: GetGame().GetPlayers(...) (distinct from client-preload null) | CLAIM-STARDZ-GETPLAYER-SERVER-NULL (cross_checked) |
| sealed types/methods (1.28+) | Cannot extend/override | StarDZ gotchas 31 |
| Method arity hard-cap **16** params (1.28+) | Split args into structs/helpers | StarDZ gotchas 32 |
| `array.Remove` is **unordered** (swaps with last) | Don’t assume stable order after Remove — confirm ordered API on P:\scripts if order matters | StarDZ gotchas 23 |

More one-liners (historical): string methods may mutate in-place; empty #ifdef/#ifndef blocks can crash compile (not reproduced: one holding only a comment compiled and ran on DayZDiag 1.30.164289, `references/pitfalls-advanced.md` section 5); crash_*.log filename ≠ proof of engine crash; compile errors sometimes cite the wrong file; parenthesize bitwise vs comparison tests; Obsolete (1.28+) warnings deserve cleanup; StarDZ says JsonFileLoader.JsonLoadFile returns void — reconcile with Pack SP-136 before treating as a hard rule.

Primary URL: https://github.com/StarDZ-Team/DayZ-Modding-Wiki/blob/main/en/01-enforce-script/12-gotchas.md (CC BY-SA 4.0).


### Memory Management Rules

12. **`ref` on class member fields keeps the target alive; on locals it is valid and redundant** (locals are strong by default) — never on function params or return types. DayZDiag STRICT compiler makes `ref` on a method param a FATAL compile error while retail tolerates it (see TROUBLESHOOTING, SP-047 row)
13. **Never combine `ref` and `autoptr`** on the same field — pick one
14. **Never use `delete` keyword** — GC handles everything; `delete` on live object = segfault
15. **A class field without `ref` is weak for both Managed and plain classes** and reads `NULL` once the last strong reference goes; locals are strong by default, and `ref` keeps a plain class alive too (measured on one probe; see `references/memory-management.md`)
16. **Break circular references in destructors** — refcount GC cannot collect cycles

### Networking Rules

17. **All SyncVar writes inside `#ifdef SERVER`** + `SetSynchDirty()`
18. **Every `ctx.Read()` must check return value** → `return false` on failure
19. **`GetGame().IsServer()` returns TRUE on client during load** — use `IsDedicatedServer()`
20. **`GetGame().IsClient()` is NOT reliably true on the client during load (inferred from rule 19, which is the primary-source-verified one; treat as unreliable, do not assume an exact value)** — use `!IsDedicatedServer()`
    - Scope of 19-20: LOAD/INIT time (constructors, module init, OnInit). In post-load callbacks (OnRPC, EOnContact, per-tick), `GetGame().IsServer()` / `IsClient()` are safe and are the standard vanilla pattern
(hasta 1.29: inventory net path was `DayZPlayerInventory.ProcessInputData`). (desde 1.30: retail does **not** call `ProcessInputData` — that call site is `#ifdef DIAG_DEVELOPER` plus `PluginInventoryDebug.IsOldProcessInputDataEnable()`. Live split: `ValidateInventoryCommandServer` / `ExecuteInventoryCommandServer` / `ExecuteInventoryCommandClient` / `ExecuteInventoryCommandRemote`, plus `INPUT_UDT_INVENTORY_CHECK` / `OnInventoryCheck`. See `references/dayz-1-30-enforce-script.md`.)

### Timer Rules

21. **`CallLater` loses precision after ~4.5 hours** (32-bit float overflow) — known engine bug
22. **Per-device `CallLater` repeat timers fragment heap** → crash after hours
23. **Centralize all periodic ticks** in a single manager (Register/Unregister pattern)
    - A singleton manager is not enough on its own: its `Reset()` on reconnect orphans the
      repeat timer, because the `Remove()` lives in the destructor of the instance being
      dropped - the queue keeps firing into the dead object (duplicate ticks, crash). Drive
      those ticks from the mission's `OnUpdate` with a `timeslice` accumulator and re-resolve
      the singleton via `Get()` each frame: nothing is registered, so nothing can be orphaned.
      Reset the accumulator to zero on fire (do not subtract the period) so a long hitch fires
      once, not in a burst. Do NOT gate the maintenance call on "is there anything to draw":
      retry/reconcile ticks exist to build what is not drawn yet. Measured in LFPowerGrid
      2026-09-08: 5 repeating CALL_CATEGORY_GUI chains -> 1 MaintenanceTick(timeslice) per renderer.

### Override Rules

24. **`override` parameter names MUST match base class exactly** — mismatched names cause silent runtime failure
25. **`modded class` CAN add member variables** — verified: LBmaster's modded DayZGame adds 10+ member vars in production. Safe for DayZGame. For ItemBase/PlayerBase, external static maps keyed by entity ID is safest if uncertain. STATUS: CONFIRMED for DayZGame, PROBABLE for other classes
26. **Two `modded class` declarations for the same class CAN coexist** across different files
42. **A recipe's `CanDo` copies `ingredients[0]` and `[1]` to locals first and does not call `super.CanDo`** — [EXACT][CLAIM-ENF-RECIPE-CANDO-SUPER] measured in game (DayZDiag 1.29, 2026-09-27, one world-craft recipe): a `CanDo` override that began with `if (!super.CanDo(ingredients, player)) return false;` and then cast `ingredients[1]` and `[0]` returned false on the server while every part of its condition read true, so `ActionWorldCraft.ActionConditionContinue` (server side, `actionworldcraft.c:89-107`) cancelled the craft as it started. A probe that wrapped that override and read the array after its own `super` call found the same item in both slots: the tray twice, where the sorted pair was leaves and tray. Copying both slots to locals and dropping the `super` call fixed it in game; the same commit also split the final `return tray && ...` into a null guard, so which change mattered was not isolated. Vanilla almost never makes that call: of 206 `CanDo` overrides in `4_world/classes/recipes/recipes/`, only `craftlongtorch.c:61` does, as its only statement (`return super.CanDo(ingredients, player);`). Without `super` the recipe loses `RecipeBase.CanDo`'s one check, no ingredient with attachments (`recipebase.c:551-561`); a recipe that needs it can repeat it on the locals (not tested). Not established: the mechanism, which of the commit's changes was needed, whether a `super` call made after the copy is harmless, and whether vanilla's `return super.CanDo(...)` form is affected.

### Serialization Rules

27. **`[NonSerialized()]` attribute** excludes class fields from JSON serialization — use on runtime-only fields
28. **`ScriptInvoker` subscriptions MUST be removed in destructor** — null-check the invoker first: `if (MyClass.Event_X) MyClass.Event_X.Remove(callback);`
29. **`Widget.Unlink()` destroys widget + all children** — preferred over `delete` for UI cleanup

### Action System Rules

30. **`CCINonRuined` for actions requiring item in hand** — `CCINone` means "no item needed"; with `CCINone` + tool check in ActionCondition, the action may not appear when holding the tool
31. **Use `IsKindOf()` not `GetType() ==` for tool checks** — `GetType()` exact match fails on inherited/modded variants; `IsKindOf()` checks full inheritance chain
32. **Match client-side and server-side tool checks** — if ActionCondition uses `IsKindOf`, the server RPC handler must also use `IsKindOf`, not `GetType() !=`
33. **`RemoveAction(ActionTakeItem)` + `RemoveAction(ActionTakeItemToHands)`** — prevents item pickup/drag on placed objects; combine with `IsTakeable()` returning false and `CanPutInCargo()` returning false
34. **Cursor component → selection membership goes through the engine's name list, in LOWER CASE** — `GetActionComponentNameList(idx, list, "")` (`object.c:192`) returned `component14`, `component19`, `door1` for a runtime `House` (LFSecure room, in-game 2026-09-09): names are lower-cased and the cursor index is 0-based while Object Builder auto-names are 1-based (`comp 13 → component14`, `comp 18 → component19`, `comp 8 → door1`). `IsActionComponentPartOfSelection(idx, "Component14", LOD.NAME_VIEW)` never matched, so three actions (bed, sink, exit) were dead for a whole test cycle with no error anywhere. Compare `list.Get(i)` after `ToLower()` against lower-case names in the default geometry, and while diagnosing log `idx` + the name list once per distinct index.
40. **A custom liquid container derived from `Bottle_Base` inherits the whole vanilla liquid action set — decide every one** — [EXACT][CLAIM-ENF-BOTTLE-LIQUID-ACTIONS] `SetActions` adds 14 liquid actions in 1.29 (`bottle_base.c:354-372`) and 16 in 1.30.164014 Exp (`bottle_base.c:356-376`); each is a way in or out. The fill action takes gasoline from a pump (`m_AllowedLiquidMask = LIQUID_GROUP_DRINKWATER | LIQUID_GASOLINE`, `actionfillbottlebase.c:43-46`), and with your container as TARGET, drain and pour belong to the HELD item (`actiondrainliquid.c:33-42`, `actionpourliquid.c:33-42`): removing them in the container's own `SetActions` hides nothing — close them with a `modded` action's `ActionCondition` on `target.GetObject()`, or gate the liquid itself by overriding `GetLiquidContainerMask()`, the only input of `Liquid.CanFillContainer` (`liquid.c:248`). The vanilla continuous pour can stop short of full (960 of 1000 ml measured once in a local DayZDiag game): a rule that demands exact fullness needs tolerance or completion in `OnEndServer` (`actionbase.c:1409`).
41. **`ActionEmptyBottleBase` overrides `OnStartAnimationLoop`/`OnEndAnimationLoop` without `super`** (`actionemptybottlebase.c:70-78`) — [EXACT][CLAIM-ENF-EMPTYBOTTLE-LOOP-OVERRIDE] in its subclasses the protected `OnStartAnimationLoopServer/Client` and `OnEndAnimationLoop*` variants of `ActionContinuousBase` (`actioncontinuousbase.c:272-286`, they set `m_WasActionStarted`) never run, with no error. Hook the public loop callbacks instead (called on both sides, `actioncontinuousbase.c:197-242`) and act only on the server; `OnEndServer` (`actionbase.c:1409`) also runs after an interrupt and is the safe reset point.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

43. **Client-side optimism is allowed only when the server re-checks.** [source_verified] A `static const bool CLIENT_IGNORE_POWER_FOR_ACTIONS = true` plus an `OwnerPowered()` that returns `true` early on the client keeps the action in the HUD even when the player cannot know whether the generator is burning; the real gate is the same call on the server, where `ApplySeed` returns without power and `ApplyWater` / `DoHarvest` call `KillPlant()` instead of doing the work (Moon: core/scripts/4_World/plantbed.c:29-30, :115-122, :250-299). Do not copy the early-out into an `ActionCondition` without the server-side re-check: rule 32 asks for the same check on both sides, and this is the deliberate, documented exception.

44. **Hiding a vanilla action has three shapes, and only one keeps it out of the pool.** [source_verified] (a) an `ActionCondition` that returns `false` in a `modded class` — one line, no `super`; the action still exists in the global pool but never appears (Moon: core/scripts/4_World/actions/MoonActionBlocks.c:1-25, core/scripts/4_World/fireplacebuildings.c:229-235; the worked recipe, with the parameter-list caveat, is `references/pitfalls-advanced.md` → "Deleting a vanilla action without touching config"). (b) an `ActionCondition` that narrows the target and then delegates to `super`, which keeps vanilla's logic and only restricts it — `ActionCreateIndoorFireplace` on `land_squat_building_fireplace` only (Moon: core/scripts/4_World/actions/MoonActionBlocks.c:9-16); re-implementing the condition without `super`, as `ActionLightItemOnFire` does for `FireplaceIndoor`, means you now own everything vanilla checked (:237-253). (c) `actions.RemoveItem(ActionDrinkWellContinuous)` inside a `modded class ActionConstructor.RegisterActions` — the only form that keeps the action out of the global pool, so no item can offer it at all (Moon: core/scripts/4_World/customactions.c:16-17).

### Layout & UI Path Rules

34. **Layout paths MUST match `$PBOPREFIX$`** — if prefix is `SimpleGroup`, paths must be `SimpleGroup/gui/layouts/...` not `LFPG_Territory/gui/...`; mismatch causes crash + ghost menu in UIManager
35. **Guard ScriptViewMenu construction** — check `GetLayoutRoot()` after `new`; if null, set singleton to null (don't `delete`); failed ScriptViewMenu leaves ghost entry in UIManager blocking all future menus

### Custom Input / Keybind Rules

36. **`inputs.xml` root tag must be `<modded_inputs>`** — NOT `<modinfo>` (common mistake); structure: `<actions>` declares input names, `<preset>` assigns default keys
37. **`config.cpp` must reference inputs file** — add `inputs = "ModName\\inputs.xml";` in CfgMods (backslash path)
37b. **An `<exclude>` that includes `inventory` SILENTLY KILLS MOUSE-LOOK** — `inventory` pulls in
    `aiming` (`P:/bin/specific.xml:242`->`:244`), and `aiming` IS exactly `UAAimLeft/UAAimRight/`
    `UAAimUp/UAAimDown` (`:149-154`). Any custom camera, sight or scripted view that suppresses
    `inventory` while active reads **0.0** from every look axis, with no error anywhere. The
    symptom that identifies it: the camera answers WASD (raw `KeyState` bypasses excludes) but
    ignores the mouse. Fix: expand to inventory's own contents MINUS `aiming` (`gestures`,
    `stances`, `optics`, `actions`, `UAUIGesturesOpen`), and read the axes the way the vanilla
    spectator does: `GetUApi().GetInputByID(UAAimLeft).LocalValue()` (`dayzspectator.c:39-44`).
    Measured 2026-08-19 (LFHeli FLIR): the two halves are independent, so fixing one alone
    changes nothing.
    **And there is a THIRD lock most people re-arm on purpose:** `menu` also includes
    `inventory` (`specific.xml:277`->`:278`), so keeping `menu` in the exclude set "as a safe
    fallback" restores the exact suppression you just removed from your private group. Same
    session, same mod: the private group was cleaned of `inventory` and the mouse stayed dead
    for another two build cycles because `menu` was still in the array. If a sight needs the
    look axes, NOTHING in the exclude set may transitively reach `aiming` — expand every group
    you pass and check, do not trust its name.
37c. **Taking the camera from a SEATED player destroys the `HumanCommandVehicle`** — the
    `SelectPlayer(null)` + `SelectSpectator(...)` pattern (COT/CCTV lineage) was written for a
    player on foot. From a vehicle seat, `SelectPlayer(identity, player)` on exit restores the
    pawn but NOT the vehicle command: the player is left frozen while every cleanup log line
    reports success. Rebuild it as vanilla does after unconsciousness:
    `StartCommand_Vehicle(transport, CrewMemberIndex(p), GetSeatAnimationType(idx), true)`
    (`dayzplayerimplement.c:2391-2396`; proto `human.c:1526`). Pair it with `ResetGameFocus()`
    beside the `ChangeGameFocus(-1)` (`cameratoolsmenu.c:797-800`) — `HasGameFocus` is true only
    at exactly 0 (`input.c:29-34`). And in a vehicle vanilla picks the camera from
    `m_Camera3rdPerson` whenever the server allows third person (`dayzplayerimplement.c:2896-2919`;
    1.29 `:2849-2868`), so a sight must force 1pp via `SetIsInThirdPerson(false)`
    (`:307-310`) and restore the previous value on exit, or entering in 3rd person leaves the operator
    outside the aircraft.
    **MEASURED OUTCOME 2026-08-19 — the rebuild is NECESSARY BUT NOT SUFFICIENT.** With the
    vehicle command rebuilt, the probe read `vehCmd=true seat1=true parent=true inVeh=true`
    and the operator was genuinely back in the seat — yet the CAMERA never came back: the view
    stayed anchored where the sight was, no action was offered, and mouse input moved only the
    head, as if free-look had stuck on. Repossessing the pawn does not re-create the player
    camera. Do not spend cycles hardening this path; use 37d instead.
37d. **A sight or turret on a SEATED player should never unpossess at all** — instead of
    `SelectPlayer(null)` + `SelectSpectator`, mod vanilla's own vehicle camera and write its
    transform. `CameraHandler` returns `DayZPlayerCameras.DAYZCAMERA_1ST_VEHICLE` (=30,
    `dayzplayercameras.c:18`, registered `:61`) while the sight is up, and
    `modded class DayZPlayerCamera1stPersonVehicle` (`dayzplayercameravehicles.c:4`) overrides
    `OnUpdate` to fill `pOutResult.m_CameraTM` — built world-space with
    `Math3D.DirectionAndUpMatrix(dir, hullTM[1], camWorld)`, then converted to PLAYER space
    with `Math3D.MatrixInvMultiply4(playerTM, camWorld, camLocal)`, plus `m_fUseHeading = 0`
    so the operator's head heading does not drag the view, and `StdFovUpdate`
    (`dayzplayercamera_base.c:327`) for FOV (zoom = `m_fFovMultiplier`). Working reference on
    disk: `kt_roadkill_armed/scripts/4_World/KT_TurretCamera.c:177-220`. The pawn is never
    released, so there is nothing to restore: HIC stays enabled, no focus lock, and no input
    exclude is needed at all — which also removes 37b's whole failure class. Verified
    2026-08-19 (LFHeli FLIR) after the `SelectSpectator` route cost four build cycles.
    Blocking the get-out while the sight is up is then one condition:
    `modded class ActionGetOutTransport { override bool ActionCondition(...) }`
    (`actiongetouttransport.c:70`), not an input exclude.
37e. **Never delete a player body in the logout queue (including a previously selected body left
    behind after `SelectSpectator`).**
    - **What was observed after `SelectSpectator` (BattleRoyale PR #56 observation):** vanilla
      script exposes only the native signatures `SelectPlayer` (`3_game/global/game.c:340`),
      `SelectSpectator` (`:379`), and `PlayerIdentityBase.GetPlayer` (`3_game/gameplay.c:375`) and
      does not document what body the engine retains. In BattleRoyale PR #56, after
      `SelectPlayer(identity, body)` followed by `SelectPlayer(identity, null)` + `SelectSpectator`,
      `identity.GetPlayer()` still returned that last selected body.
    - **What the disconnect does with it:** [EXACT][CLAIM-ENF-LOGOUT-QUEUE-CONDITIONS]
      `MissionServer.OnEvent` (`ClientDisconnectedEventTypeID`) unpacks
      `ClientDisconnectedEventParams` (`identity`, `player`, `logoutTime`, `authFailed`) and calls
      `OnClientDisconnectedEvent` when `player` is non-null (`missionserver.c:395-410` in
      1.30.164289; `:415-430` in 1.30.164393). Inside `OnClientDisconnectedEvent`, vanilla queues
      the body for timed logout only when `GetHive() && !authFailed && player.IsAlive()`
      (`missionserver.c:647-675` in 1.30.164289; `:667-704` in 1.30.164393); otherwise it falls
      through to instant disconnect.
      - *BattleRoyale PR #56 observation:* vanilla script does not show which body or `logoutTime`
        the engine passes into the event; in that DayZDiag 1.30 run, the event carried the
        unpossessed body with the normal `logoutTime`.
    - **Where it breaks:** in BattleRoyale PR #56, `GetPlayerIndentities` stopped listing the
      identity about 4 s after the disconnect; a cleanup that read "not listed" as "gone" deleted
      that body during the logout. [EXACT][CLAIM-ENF-LOGOUT-NULL-BODY-BREAK] In stable
      1.30.164289, when the timer ends, `UpdateLogoutPlayers` (`missionserver.c:277-307`) passes
      the now-null body to `PlayerDisconnected`, which logs
      `[Logout]: Skipping player …, already removed` and returns without calling `DisconnectPlayer`
      (`missionserver.c:690-697`, `:721`). In Experimental 1.30.164393, logic changed: while the
      timer is still running, `UpdateLogoutPlayers` (`missionserver.c:302-324`) passes the null
      `player` to `SendExitEmoteRequest(player)` before the timer expires, and
      `SendExitEmoteRequest` (`:276-280`) dereferences `player.GetEmoteManager()` with no null
      guard (`PlayerDisconnected`'s `!player` skip sits at `:719-726`).
    - **The symptom (BattleRoyale PR #56):** the UID stayed in game; rejoining failed with
      `0x00040033`, "Player with same UID is already in game", until the server restarted.
    - **Fix, first part:** [EXACT][CLAIM-ENF-LOGOUT-ISPLAYERDISCONNECTING] before deleting any
      player body, check vanilla's `IsPlayerDisconnecting(body)` (`missionserver.c:240-243`,
      1.30.164289 and 1.30.164393), which tests both `m_LogoutPlayers` and `m_NewLogoutPlayers`.
    - **Fix, second part:** [EXACT][CLAIM-ENF-LOGOUT-INSTANT-DISCONNECT] Vanilla's instant-logout
      branch in `OnClientDisconnectedEvent` (`missionserver.c:679-687` in 1.30.164289; `:708-716`
      in 1.30.164393, taken for a dead body, `!GetHive()`, or `authFailed`) calls
      `g_Game.SendLogoutTime(player, 0)` and `PlayerDisconnected(player, identity, identity.GetId())`.
      Compared with the timed-logout branch (`missionserver.c:651-665` in 1.30.164289; `:671-694`
      in 1.30.164393), it skips the wait timer and `player.StatSyncToClient()` in both builds (plus
      throw cancellation and `SendExitEmoteRequest` in 1.30.164393), while `PlayerDisconnected`
      still runs `InvokeOnDisconnect(player)`, `player.Save()` and `GetHive().CharacterExit(player)`
      when `GetHive()` is active, `ReleaseNetworkControls()`, `HandleBody(player)` (which deletes
      an alive body unless `ShouldPlayerBeKilled` kills it), and `DisconnectPlayer`
      (`missionserver.c:703-721, 748-764` in 1.30.164289; `:732-750, 777-793` in 1.30.164393).
      - [DESIGN] To skip the logout wait for a body that is nobody's character (such as a spectator
        anchor), call that instant-disconnect sequence in `OnClientDisconnectedEvent`, and account
        for `Save()`/`CharacterExit` if a Hive is enabled.
    - **Evidence:** reproduced and fixed in DayZDiag 1.30 on 2026-11-17 (BattleRoyale PR #56, runs
      fb6d1730 before the fix and fb144fcf after it; run logs outside this pack). The first
      hypothesis, "the event arrives without a body and vanilla drops it", was wrong: a test
      proved the premise false.
37f. **Blocking a family of actions on other players (a safe zone): gating `ActionBase` (`Can`,
    `CanContinue`, `OnAnimationEvent`) and its `OnEndServer` caveat.**
    - **Start:** [EXACT][CLAIM-ENF-ACTIONBASE-CAN-GATE] `modded class ActionBase` overrides the
      4-argument `Can(PlayerBase player, ActionTarget target, ItemBase item, int condition_mask)`
      (`actionbase.c:929-966`, 1.30.164289 and 1.30.164393).
      - On the client, `ActionManagerClient.Update` calls `FindContextualUserActions` only when no
        action is active (`!m_CurrentActionData`, `actionmanagerclient.c:126-143` in 1.30.164289;
        `:126-140` in 1.30.164393). `FindContextualUserActions` returns early on
        `!m_ActionPossible`, `HasHandInventoryReservation()`, or — in stable 1.30.164289 —
        `g_Game.IsInventoryOpen()` (`actionmanagerclient.c:550-559`, checking `MENU_INVENTORY` at
        `3_game/dayzgame.c:1392-1401`), whereas Experimental 1.30.164393 checks `IsAnyMenuOpen()`
        (any scripted menu, `actionmanagerclient.c:547-556, 582-590`); otherwise, if
        `!GetRunningAction()`, it iterates `m_OrederedAllActionInput` via `UpdatePossibleActions`
        (`:561-578` in 1.30.164289; `:558-575` in 1.30.164393).
      - The server asks it before accepting a start: `actionmanagerserver.c:168`, through the
        3-argument `Can` at `actionbase.c:968-973` (same lines in 1.30.164289 and 1.30.164393).
      - Returning false before `super` leaves `accepted` false, so vanilla sends a negative action
        acknowledgment (`DayZPlayerSyncJunctures.SendActionAcknowledgment(..., false)`) when
        `UseAcknowledgment()` is true, or calls `RequestInterruptAction()` otherwise
        (`actionmanagerserver.c:194-211`, 1.30.164289 and 1.30.164393).
    - **While it runs:** [EXACT][CLAIM-ENF-ACTION-CANCONTINUE-LOOP] while a continuous action is
      in its animation loop (`STATE_LOOP_LOOP`, `STATE_LOOP_LOOP2`, or `m_inLoop`) and not
      interrupted, `ActionContinuousBaseCB.CancelCondition` calls `Do`
      (`actioncontinuousbase.c:6-31`), and `AnimatedActionBase.Do` queries
      `CanContinue(ActionData action_data)` (`actionbase.c:975`, `protected`) in `UA_PROCESSING`
      and `UA_INITIALIZE` (`animatedactionbase.c:416-448`, same lines in 1.30.164289 and
      1.30.164393); it does not ask `Can` again. Vanilla overrides drop `protected`.
    - **Effects dispatched on `OnAnimationEvent`:** [EXACT][CLAIM-ENF-ACTION-ONANIMATIONEVENT]
      `AnimatedActionBase.OnAnimationEvent(ActionData action_data)` (`animatedactionbase.c:188-210`,
      1.30.164289 and 1.30.164393) dispatches `OnExecute` / `OnExecuteServer` / `OnExecuteClient`
      on `UA_ANIM_EVENT` without calling `CanContinue`. Returning before `super` drops those
      `OnAnimationEvent`-dispatched effects (such as `ActionForceConsumeSingle.OnExecuteServer`,
      `actionforceconsumesingle.c:55-69`) while the animation still ends through
      `ActionBaseCB.OnFinish` (`animatedactionbase.c:27-54`), which calls `action.End` ->
      `OnEndServer` (`:458-466`); it therefore does not stop effects applied in `OnEndServer`.
    - **Cancellation caveat (`OnEndServer`):** [EXACT][CLAIM-ENF-ACTION-ONENDSERVER-CANCEL] those
      three hooks do not block effects that an action applies in `OnEndServer` after partial
      progress. When a callback finishes cancelled, `ActionBaseCB.OnFinish` runs
      `m_ActionComponent.Interrupt` and then `action.End` -> `OnEndServer`
      (`animatedactionbase.c:42-53, 458-466`); `CABase.Interrupt` calls `Cancel`
      (`cabase.c:34-38`), `CAContinuousTime.Cancel` preserves `m_TimeElpased` in `m_SpentUnits`
      (`cacontinuoustime.c:58-71`), and when `delta > 0`, `ActionCollectBloodTarget.OnEndServer`
      initiates `ServerReplaceItemInHandsWithNew` with `ActionCollectBloodTargetLambda`, which
      subtracts blood from the target in `CopyOldPropertiesToNew` (when `new_item` is non-null) if
      `ReplaceItemWithNewLambdaBase.Execute` reaches that step without aborting
      (`actioncollectbloodtarget.c:27-47, 63-81`,
      `3_game/systems/inventory/replaceitemwithnewlambdabase.c:244-282`;
      `ActionCollectSampleTarget.OnEndServer` initiates the same lambda at
      `actioncollectsampletarget.c:27-44`; all lines identical in 1.30.164289 and 1.30.164393).
    - **Which actions:** [DESIGN] match the family with `IsInherited` on the ten vanilla bases.
      [EXACT][CLAIM-ENF-TARGET-ACTION-FAMILIES] In vanilla 1.30 (1.30.164289 and 1.30.164393),
      neither the ten family bases (`ActionForceConsume`, `ActionForceConsumeSingle`,
      `ActionRestrainTarget`, `ActionHandcuffTarget`, `ActionCoverHeadTarget`, `ActionGagTarget`,
      `ActionCollectBloodTarget`, `ActionCollectSampleTarget`, `ActionGiveBloodTarget`,
      `ActionDefibrilateTarget`) nor any of their 20 descendants overrides `Can` or `CanContinue`.
    - **Cheap filter first:** [DESIGN] check `PlayerBase.Cast(target.GetObject())` and reject self
      before heavier checks.
    - **Decide the protection by zone, not by `GetAllowDamage()`:**
      [EXACT][CLAIM-ENF-OBJECT-ALLOWDAMAGE] `Object.GetAllowDamage()` /
      `Object.SetAllowDamage(bool)` are native per-object methods querying or toggling whether the
      object can receive damage (`3_game/entities/object.c:64, 1188-1196`, 1.30.164289 and 1.30.164393).
      - [DESIGN] Decide on the server by position instead: where admin-tool godmode calls
        `SetAllowDamage(false)` on a player, a target-based `!target.GetAllowDamage()` gate blocks
        actions aimed at that godmode player (and a gate checking the actor's flag blocks a godmode
        admin from acting on a teammate).
    - **One shared file, two sides:** use separate `#ifdef SERVER` and `#ifndef SERVER` blocks:
      `ES-EMPTY-IFDEF` flags `#else` with `ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN` (`WARN`,
      `tools/dayz-script-validator/scripts/detectors/es_empty_ifdef.py:39-44, 132-139`), and
      `ES-SYNCVAR` also treats `#else` under `#ifdef SERVER` as unsupported
      (`detectors/es_syncvar.py:88-93`), whereas other detectors such as `ES-UNDEFINED-CLASS-REF`
      do analyze `#else` branches (`detectors/es_undefined_class_ref.py:641-645`). In a split
      client/server mod, if a shared file in the client addon is validated without the server
      addon, `ES-UNDEFINED-CLASS-REF` first collects unresolved class-like type references
      (`Name.Method(` including `.Cast`, `new Name`, typed declarations, and their template
      arguments) on lines not skipped by `_gated` (such as unknown-macro `#ifdef`/`#ifndef` blocks,
      unsupported `#if`/`#elif`, or the false branch of an unconditional define;
      `tools/dayz-script-validator/scripts/detectors/es_undefined_class_ref.py:612-645, 679-710,
      770-784`); if none are collected (for example, a name inside an unknown-macro `#ifdef` or
      used only as a config path), it returns no finding (`:783-784`). When a valid vanilla tree
      is available and unresolved references are collected, it reports `FAIL` if `requiredAddons[]`
      is non-empty and all required dependencies are covered by vanilla or `CfgPatches` in the
      addon or `--external-scripts`, or `SKIP` if any required dependency is uncovered (or
      unquoted) or no `requiredAddons[]` entries are declared (`:733-759, 766, 790-848`). Note
      that `ES-UNDEFINED-CLASS-REF` checks whether a type is declared in the addon, vanilla, or
      scanned `--external-scripts` dependencies
      (`tools/dayz-script-validator/README.md:62-95`) and does not verify client-side compile
      visibility. [DESIGN] Let the server push the zone into a static at init.
    - **Evidence:** BattleRoyale PR #57, DayZDiag 1.30, run b411f3d2 on 2026-11-17 (run log
      outside this pack). Outside the zone, the head sack and force-feeding on a survivor dummy
      finished. Inside it, both were rejected by the server (reported as `server_rejected` in the
      test harness within 0.06 s): the sack stayed in hand and the apple stayed at 125/125. The
      `CanContinue`, `OnAnimationEvent`, and `OnEndServer` paths were checked by reading vanilla
      source only; crossing a zone boundary while an action is already running was not tested in
      game.
38. **Three input detection patterns exist, all valid:**
    - Simple: `g_Game.GetInput().LocalPress("UAMyAction", false)` — one-line check
    - Direct: `GetUApi().GetInputByName("UAMyAction").LocalPress()` — per-frame
    - Persistent: `UAIDWrapper wrapper = input.GetPersistentWrapper()` then `wrapper.InputP().LocalPress()` — most robust for stored refs. All three verified in LBmaster production
39. **Avoid keybind conflicts** — check VPP (`kP`=CopyPosition, `kEnd`=Toggle, `kHome`=Menu), COT (`kHome`), LBGroups; choose uncommon keys like `kU`, `kO`

### ENF-R legacy rule map (old numbering cited by project docs)

Project files cite Enforce rules by an OLD numbering (`ENF-R` namespace: DayZ Projects\CLAUDE.md DZ-R5/DZ-R6; dayz-animation-pipeline `references/weapon-in-hands.md:239`) that predates the current 1-39 list. Mapping:

| Legacy ref | Meaning (as recorded at bite time) | Current equivalent |
|---|---|---|
| ENF-R8 | No `new` array/map/Param inside periodic ticks | Hard rule #8 (exact match) |
| ENF-R11b | `Print(string.Format(LOG_TAG + ...))` logging bite — build format strings in single-line statements | No numbered equivalent; nearest anchors: rule #11 + TROUBLESHOOTING row "String concatenation compiles but no output" [legacy — from production bites, see DZ-R5] |
| ENF-R11g | Multi-line boolean operators (`&&`/`||`) and multi-line string `+` continuation break the compile — keep conditions on one line | Hard rule #6 (scoped rewrite carries both evidences) |
| ENF-R10 | Definition not recoverable from any surviving file | [legacy — from production bites, see DZ-R6]; treat comment refs as bite markers, verify against rules 1-39 |
| ENF-R11f | Definition not recoverable from any surviving file | [legacy — from production bites, see DZ-R6] |
| ENF-R12 | Definition not recoverable from any surviving file (NOT the same as current rule #12) | [legacy — from production bites, see DZ-R6] |

---

## Offline linter

Offline Enforce/layout linter (pack tool): `python tools/dayz-script-validator/scripts/script_validator.py <addon_root>` (JSON on stdout; exit 0 PASS / 1 FAIL / 2 WARN). Reconcile UI names with `python tools/dayz-script-validator/scripts/ui_reconcile.py <addon_root>`. This is the OFFLINE gate; DayZ-MCP covers in-game.

⚠ **The path `tools/dayz-script-validator/...` is relative to the Knowledge Pack root.**
From a project (`P:\<Mod>\`) it does not exist and command dies with `No such file or directory`, which
reads like "not installed". Working form from anywhere:
`python <KNOWLEDGE_PACK>/tools/dayz-script-validator/scripts/script_validator.py <addon_root>`.
⚠ **And its exit code is 0 PASS / 1 FAIL / 2 WARN**: a clean tree with warnings exits with **2**,
so `if rc != 0` rejects it. Gate on `len(errors)` from JSON, or treat 2 as passed.
Companion: `ui_reconcile.py <addon_root>` reconciles `FindAnyWidget` ↔ layouts and `#STR` ↔
stringtable, which no compiler sees; `--strict` converts its WARNs into failure.


## REFERENCE FILES — Read Before Building

Pick the reference file matching your need:

| Topic | File | When to read |
|---|---|---|
| Memory management | `references/memory-management.md` | Using ref/autoptr, debugging GC, preventing leaks |
| Networking & persistence | `references/networking.md` | ScriptRPC, SyncVars, OnStoreSave/Load, RPC patterns |
| Timers & performance | `references/timers-performance.md` | CallLater, Timer, EnProfiler, centralized tick |
| Advanced pitfalls | `references/pitfalls-advanced.md` | Compiler bugs (int.MIN, switch/default return, empty #ifdef: a reported segfault not reproduced on 1.30, wrong-file compile errors), runtime segfaults (map<Widget,T>, ScriptView from RPC, compound expression to array element), operator precedence, modded class rules, variable scoping traps, debugging tools (Print, script console, RPT), string/number gotchas |
| Dabs MVC advanced | `references/dabs-mvc-advanced.md` | ObservableCollection, auto-bind failures, Relay_Command |
| config.cpp patterns | `references/config-cpp.md` | CfgVehicles, CfgPatches, CfgSlots (custom attachment slots), inputs.xml keybinds, inventorySlot overrides (string vs array bug T148506), ghostIcon values, GUIInventoryAttachmentsProps, preventing item pickup, vanilla item parent classes |
| Production UI patterns | `references/production-patterns.md` | UI state management, hover caching, view binding, animation, memory, event handlers |
| Verified API catalog | `references/verified-api-catalog.md` | Reflection/introspection, verified global functions, string/math/config-lookup patterns (consultation catalog, not rules) |
| Llama extraction patterns | `references/llama-extraction-patterns.md` | LM_Planes-derived Enforce/DayZ patterns (CfgMods, custom inputs, **CfgSoundSets parameters**, buildings, custom RPC enums, server-authoritative input, parent/child mod architecture) |
| Vanilla deep-dive additions | `references/vanilla-deep-dive.md` | Source-verified v1.24 facts: recipes/crafting, ComponentEnergyManager, action system, damage pipeline, player internals/sync |
| Weapon fire modes | `references/weapon-firemodes.md` | Fire-mode inheritance (single/burst/full-auto), `Mode_*` root-scope forward-decl trap (SP-031) |
| Static wrp objects | `references/wrp-static-objects.md` | Map objects baked into the .wrp: no `DeferredInit` or frame events, model space centred on bounds without `autocenter=0`, classless placed objects, `ECE_NOLIFETIME` + reconcile pass |
| PPE layers | `references/ppe-layers.md` | PPE values per parameter and per layer, operators (`LOWEST` above a vanilla layer), narrow overrides, the `Colors` pass caveat |
| Server-side performance | `references/server-performance.md` | Budget-per-frame scheduler, FPS-adaptive interval + rolling average, staggered/modulo-gated scan, exponential backoff, `#ifdef SERVER` vs `IsServer`/`IsDedicatedServer`, ScriptInvoker bus vs polling |
| DayZ 1.30 Enforce contract | `references/dayz-1-30-enforce-script.md` | `OnCEIterate`, inventory Validate/Execute* + `OnInventoryCheck`, obsolete `TakeEntityToCargo`/`TakeEntityAsAttachment`, hand FSM guards, `ItemBaseType` / `GUIInventoryAttachmentsProps`, `CanBeStarted` / `ActionObtainLiquidBase` / CCT liquid, `vector.Cross` (gone in 1.30.164200) / `array.Slice` / `DoOnce` / `GetThirdPersonViewMode` / `GetNoiseReductionByWeatherEx`, `GAME_STORAGE_VERSION = 144` |
| UI / layout / Dabs / widgets | skill `dayz-ui-development` (canonical, HEAD-verified) | Full UI, layout and Dabs MVC work lives there; this skill keeps only hard rules 34-35 (layout-path crash, ScriptViewMenu guard) and CfgMods `inputs` |

---

## SCRIPT LAYER ARCHITECTURE — 3_Game / 4_World / 5_Mission

<!-- corpus-stardz-2026-09-07 -->

### Five modules (1_Core → 5_Mission) — historical ladder + Pack 3/4/5

DayZ compiles script modules in order (StarDZ; treat as **historical** until matched on your P:\scripts / CfgMods.defs):

| Folder | Module key | Typical mod use |
|---|---|---|
| 1_Core | engineScriptModule | Engine utilities/enums; rarely needed by content mods |
| 2_GameLib | gameLibScriptModule | Rarely used by mods |
| 3_Game | gameScriptModule | DayZGame, RPC IDs, constants, shared data |
| 4_World | worldScriptModule | PlayerBase / ItemBase / entities / actions |
| 5_Mission | missionScriptModule | MissionServer / MissionGameplay, HUD, boot hooks |

**Critical rule:** a lower layer cannot name types that exist only in a higher layer (compile-time). Symptom: Undefined type 'PlayerBase' when referencing PlayerBase (4_World) from 3_Game. Workaround: accept a lower base (Man / Object) in the lower layer and Class.CastTo in 4_World+.

Source: CLAIM-STARDZ-FIVE-LAYER-MODULES, CLAIM-STARDZ-LOWER-LAYER-REF-BAN — https://github.com/StarDZ-Team/DayZ-Modding-Wiki/blob/main/en/02-mod-structure/01-five-layers.md (CC BY-SA 4.0 prose; Pack paraphrase; historical).


DayZ loads scripts in order: 3 → 4 → 5. Each layer can reference classes from
its own layer and ALL lower layers, but NEVER higher layers.

### Layer Rules

| Layer | Purpose | Has access to | Does NOT have |
|---|---|---|---|
| **3_Game** | Data, enums, configs, structs, utilities | Engine core, `GetGame()` basics | Entities, World, UI widgets, Mission |
| **4_World** | Entities, actions, items, world logic | Everything in 3_Game + `PlayerBase`, `ItemBase`, `EntityAI`, `Widget`, `UIManager`, `MissionBaseWorld`, Dabs MVC (ScriptView/ViewController via CF) | `MissionGameplay`, `IngameHud`, `Chat`, `InGameMenu` |
| **5_Mission** | Client presentation, HUD, menus, mission hooks | Everything in 3+4 + `MissionGameplay`, `MissionServer`, `IngameHud`, `Chat`, `ChatInputMenu`, `UIScriptedMenu`, `InGameMenu` | — (top layer) |

### What Goes Where

**3_Game** — shared data that both server and client need without world context:
- Enums, constants, defines
- Data classes (structs, configs, serialization helpers)
- Pure utility functions (string, math, file)
- RPC ID enums
- Telemetry/logging

**4_World** — anything that interacts with world entities:
- Device entities (ItemBase, Inventory_Base descendants)
- Actions (ActionBase descendants)
- Entity logic (electrical graph, networking, persistence)
- Kit classes, hologram overrides
- Device controllers (server-side logic)
- **ScriptView/ViewController** (Dabs MVC works here via CF)
- **Pure UI panels** that don't need IngameHud/MissionGameplay

**5_Mission** — client-side presentation that needs Mission-level access:
- `modded class MissionGameplay` / `modded class MissionServer`
- HUD overlays that check `IngameHud.IsHudVisible()`
- `modded class Chat` or chat integration
- Compass, GPS minimap, player list overlays
- Notification system tied to game state
- Phone/ATM HUD elements (persistent on-screen widgets)
- Any UI that needs to know if a menu is open via mission context

### The Bridge Pattern (recommended for LFPG)

Keep logic in 4_World, expose via singletons. Call from 5_Mission bridge:

```
// 4_World: singleton with static access
class LFPG_PhoneHUD {
    static ref LFPG_PhoneHUD s_Instance;
    protected Widget m_Root;
    
    static void Init() { s_Instance = new LFPG_PhoneHUD(); }
    static LFPG_PhoneHUD Get() { return s_Instance; }
    
    void Show(bool visible) { m_Root.Show(visible); }
    void UpdateFrame() { /* render logic */ }
}

// 5_Mission: bridge calls into 4_World singleton
modded class MissionGameplay {
    override void OnInit() {
        super.OnInit();
        LFPG_PhoneHUD.Init();
    }
    
    override void OnUpdate(float timeslice) {
        super.OnUpdate(timeslice);
        // HUD visibility needs IngameHud (5_Mission only):
        IngameHud hud = IngameHud.Cast(GetGame().GetMission().GetHud());
        bool hudVisible = hud && hud.LBIsHudVisible();
        LFPG_PhoneHUD.Get().Show(hudVisible && playerAlive);
        if (hudVisible)
            LFPG_PhoneHUD.Get().UpdateFrame();
    }
}
```

**Key**: The 5_Mission bridge does the `IngameHud` check and passes
the result (bool) down to 4_World. The 4_World class never references
`IngameHud` directly.

Two things a bridge of this shape should also carry. (1) An early exit, so the frame hook costs nothing while the
feature is unused: return before any work when the state that drives it is empty (`s_ZoneCount == 0` and both
fractions at zero), and put the expensive sampling behind an accumulator that runs it once per period, not every
frame (Moon: moonlight/scripts/4_World/MoonDarkness.c:137-154; the mission half is a five-line `OnUpdate` that
forwards `timeslice`, moonlight/scripts/5_Mission/MoonDarknessHook.c:1-8). (2) Clamp at load time every config value
that ends in a native setter, to the range vanilla keeps that value in — the zone `level` is clamped to 0..1 because
it becomes the `SetUserLightingLerp` argument, the lighting blend factor vanilla clamps to 0..1
(`4_world/classes/undergroundhandlerclient.c:127`) — and drop an entry whose radius is zero or less instead of
admitting it (Moon: moonlight/scripts/4_World/MoonDarkness.c:113-122).

### Anti-Patterns (DO NOT)

- **DO NOT** reference `MissionGameplay` from 4_World — won't compile or will crash
- **DO NOT** reference `IngameHud` from 4_World — class not available at that layer
- **DO NOT** put entity logic in 5_Mission — entity classes live in 4_World, and a `modded class` belongs to the module of the class it modifies (the server does load 5_Mission: `MissionServer` lives there)
- **DO NOT** put 109 files in 4_World and 1 in 5_Mission when 15 are pure UI (current LFPG state — works but limits future HUD features)
- **The `modded class` chain has no order you can rely on.** It follows `requiredAddons` compile order, not the `-mod=`/`-servermod=` string (measured on a 1.30 server). Counteract another mod from an event that runs after it (`EEInit()` after the constructor chain), never by assuming you are outermost: `dayz-mod-workflow/references/dayz-1-30-server-measured.md`, section 7. Likewise `modded class Transport` (a `3_Game` class) from `4_World` fails with `Unknown type 'Transport'`: mod a class in its own module.
- **DO NOT** declare `modded class MissionServer` / `modded class MissionGameplay` / `modded class Chat` from 4_World — these are Mission-layer classes. The compile may succeed silently (depending on parse order), but the override is **never bound** to the live instance, so hooks like `OnInit`, `OnMissionStart`, `OnMissionLoaded`, `InvokeOnConnect` never fire from your code. Symptom: no log output, no error, total no-op.

  **Detection**: if you wrote `modded class MissionServer { override void OnInit() { Print("hooked"); ... } }` and the `Print` never appears in `script_*.log` despite the server reaching mission load, check the file's layer. The `config.cpp::CfgMods::missionScriptModule` only loads `Scripts/5_Mission/` — files anywhere else cannot mod `MissionServer`.

  **Fix**: place the file in `Scripts/5_Mission/` (e.g. `Scripts/5_Mission/MyMod_MissionServer.c`). Same applies to any class only available in the Mission module.

### Migration Guide for LFPG

Files that are **fine in 4_World** (entity-coupled or don't need Mission):
SorterView, BTCAtmView, SorterController, BTCAtmController, DeviceInspector,
CameraViewport, SearchlightController, DoorController, RemoteController

Files that **should move to 5_Mission** when HUD features are added:
- `LFPG_CableHUD.c` → if it needs IngameHud visibility checks
- `LFPG_TankHUD.c` → if it needs IngameHud visibility checks  
- Future: PhoneHUD, NotificationOverlay, CompassMarkers, MinimapWidget

**Rule of thumb**: If it renders on the HUD (always visible, not a menu popup)
and needs to hide when the HUD hides → 5_Mission.

### One hidden `CfgMods` per subfolder = a script layer with no extra entry in the mod list

[source_verified] A big PBO can give one subdirectory its own module: a second `CfgMods` entry whose `dir` points at
that subfolder, with `hideName = 1`, `hidePicture = 1`, `dependencies[] = {"World"}` and a single
`worldScriptModule` whose `files[]` names that tree (Moon: core/gear/spacesuit_default/config.cpp:20-46). Because
it is registered as a mod the engine compiles the folder, but it takes no named entry in the mod list and `files[]`
names the subtree instead of the whole mod. The Pack already carries both hide flags for libraries
(`references/llama-extraction-patterns.md:19-31`); this is the per-subdirectory use, which is what lets a PBO with
thirty feature folders keep each feature's script layer separable without declaring the whole tree three times.

---

## TYPE SYSTEM QUICK REFERENCE

```
// typename — the class itself (compile-time)
typename t = MyClass;              // class reference
typename t2 = inst.Type();         // get typename from instance

// ClassName() — script class name as string
string s = inst.ClassName();       // "MyClass"
// same as:
string s2 = inst.Type().ToString(); // "MyClass"

// GetType() — config.cpp entry name (for entities)
string cfgName = entity.GetType(); // config class name (preferred over ClassName for entities)

// Cast<> — safe downcast (returns null on failure)
PlayerBase player = PlayerBase.Cast(someEntity);
if (player) { /* safe */ }

// IsKindOf — inheritance check against config class name
string kWeapon = "Weapon_Base";
if (entity.IsKindOf(kWeapon)) { /* is a weapon */ }

// StaticType — get typename without instance
typename wt = ItemBase.StaticGetType(); // class, no instance needed
```

**Key distinction**: `GetType()` returns the config.cpp class name (what the entity IS in game data), `ClassName()` returns the script class name (what the script class IS in code). For modded items, these can differ. **Prefer `GetType()` for entity identification.**

---


---

## REFLECTION & INTROSPECTION

Moved to `references/verified-api-catalog.md` — reflection/introspection API (GetClassVar, CallFunction, typename introspection, ToType/Spawn, ScriptCaller, load-time attributes).

## ENTITY LIFECYCLE QUICK REFERENCE

<!-- corpus-stardz-2026-09-07 -->

### Entity root pointer (StarDZ — historical)

World objects descend IEntity → Object → … → EntityAI, then branch to items (ItemBase), players (PlayerBase), infected, animals, buildings, transport. Prefer Pack ECE / CreateObjectEx patterns already in this skill; use StarDZ entity + quick-ref as secondary cite, not signature authority — match on P:\scripts.

Server iteration: do not assume GetGame().GetPlayer(); use GetPlayers (see gotcha table above).

Source: CLAIM-STARDZ-ENTITY-ROOT — https://github.com/StarDZ-Team/DayZ-Modding-Wiki/blob/main/en/06-engine-api/01-entity-system.md


```
Constructor      → Called on object creation (both client/server)
EEInit()         → Called after entity is fully initialized in world
SetActions()     → Register player actions (server)
OnStoreSave()    → Persistence: write SyncVars to storage (server)
OnStoreLoad()    → Persistence: read SyncVars from storage (server)
OnVariablesSynchronized() → SyncVar changed on client (client)
EEDelete()       → Entity being removed from world
Destructor       → Object being garbage collected
```

**Registration timing**: `RegisterNetSyncVariableInt/Bool/Float` MUST be called in the **constructor**, not in `EEInit`. SyncVar registration after construction is ignored.

**Storage load order and attachments at creation (SP-LFS-3, measured 2026-09-10, DayZDiag 1.29)**: persisted entities are created AFTER `MissionServer.OnMissionStart` returns (three `Print`s: the `OnMissionStart` dump came at server script log line 33, the stored entities' `EEInit`/`AfterStoreLoad` at 49-61), and `EEInit` runs BEFORE `OnStoreLoad`/`AfterStoreLoad`. Consequences: (a) a registry that reconciles persisted entities must run after `AfterStoreLoad` (self-register there, reconcile deferred), never inside `OnMissionStart`; (b) an attachment created with `GetInventory().CreateAttachmentEx(type, slotId)` inside `EEInit` — or in the same tick as `CreateObjectEx` of the parent — is counted by the server but NEVER reaches clients (invisible, absent from the vicinity panel) and on a stored entity collides with the restored one; created 1 s later via `g_Game.GetCallQueue(CALL_CATEGORY_SYSTEM).CallLater(fn, 1000, false)` it renders immediately. Stock new entities from their creator with a deferred call and a persisted "stocked" flag. Origin: LFSecure V3 armory probes (`P:/LFSecure_dev/evidence/v3/l0-proxy-probe/README.md`).

---

## MANDATORY CODE REVIEW CHECKLIST

Before delivering ANY Enforce Script code, verify:

- [ ] No ternary operators (only confirmed syntax restriction)
- [ ] foreach used on stored collections (not temporary method returns)
- [ ] All variables hoisted before loops/conditionals
- [ ] `m_` prefix on all member fields
- [ ] `ref` on owning class member fields; never on params/returns/typedefs or `new ref` (valid and redundant on locals)
- [ ] No `new` allocations inside repeated timer callbacks
- [ ] `GetGame()` null-checked in all destructors
- [ ] All `Cast()` results null-checked before use
- [ ] All `ctx.Read()` return values checked
- [ ] SyncVar writes wrapped in `#ifdef SERVER` + `SetSynchDirty()`
- [ ] `RegisterNetSyncVariable*` called in constructor, not EEInit
- [ ] Circular references broken in destructors
- [ ] `override` methods contiguous (no custom methods between overrides)
- [ ] Periodic ticks centralized (no per-instance `CallLater` repeat)
- [ ] `IsDedicatedServer()` used instead of `IsServer()`/`IsClient()` for side checks
- [ ] Action tool checks use `IsKindOf()` not `GetType() ==`
- [ ] Actions requiring tool in hand use `CCINonRuined` not `CCINone`
- [ ] Server-side RPC handlers match client-side action condition checks
- [ ] Layout paths in `GetLayoutFile()` match `$PBOPREFIX$` exactly
- [ ] ScriptViewMenu construction guarded with `GetLayoutRoot()` null check
- [ ] Placed objects have `RemoveAction(ActionTakeItem)` + `RemoveAction(ActionTakeItemToHands)`
- [ ] `inputs.xml` uses `<modded_inputs>` root tag (not `<modinfo>`)
- [ ] `config.cpp` CfgMods has `inputs = "ModName\\inputs.xml"` (backslash)
- [ ] No custom `<exclude>` includes `inventory` while a camera/sight is active (it suppresses the four `UAAim*` axes - rule 37b)
- [ ] No exclude in the set transitively reaches `aiming` — `menu` does, via `inventory` (rule 37b)
- [ ] A seated sight/turret hijacks `DayZPlayerCamera1stPersonVehicle` instead of unpossessing (rule 37d); if legacy code still unpossesses, it rebuilds `StartCommand_Vehicle` AND is known not to restore the camera (rule 37c)
- [ ] Vanilla inventorySlot overrides: use `=` for string-defined items, `+=` only for array-defined items
  - `+=` appends to the class's OWN current list, not to the parent's (measured 2026-09-10 with `ConfigGetTextArray` at the end of `OnMissionStart`: with GunRacks re-listing `Shoulder`,`Melee` and LFSecure adding `LFS_Gun_1..3`, `Rifle_Base` = `Shoulder,Melee,LFS_Gun_1..3,Shoulder,Melee,GunRack_Gun_1..6`; `Pot` patched by LFPowerGrid kept `CookingEquipment`). Add only the new values; two mods' patches stack in load order. A class that redefines the array (70 of 139 `Edible_Base` descendants do) does NOT inherit a base-class patch: generate per-class patches with the exact parent (SP-LFS-4).

---

## COMMON API PATTERNS

### `inventorySlot[]` across addons: redeclare the whole list

[source_verified] To teach an existing item a new slot from another addon, re-declare its class with its original
parent and repeat the **whole** list: an array assignment replaces, it does not append, so the slot the item already
had has to be there too. The repeated leading `"Firewood"` in `class rich_regolith: Firewood` is exactly that, added
only because the original class (in another PBO) already declared it (Moon: moonltv1/config.cpp:254-258). When the
original declared no `inventorySlot` at all, one entry is enough — and the item also needs a `CfgNonAIVehicles` proxy
with the same `inventorySlot[]`, or it does not render when fitted (Moon: moonpacks/bag_emsp_advanced/config.cpp:29-45). Same rule as the T148506 string-versus-array bug in the TROUBLESHOOTING
table, applied across addons instead of within one.

### Safe Entity Creation
```
// Always check return from CreateObjectEx
Object obj = GetGame().CreateObjectEx(typeName, pos, flags);
EntityAI entity = EntityAI.Cast(obj);
if (!entity)
{
    // Creation failed — do NOT delete kit, do NOT proceed
    return;
}
```

### AI creature spawn — ECE flags (SP-048)

Production spawn of AI creatures = `GetGame().CreateObjectEx(type, pos, ECE_PLACE_ON_SURFACE|ECE_INITAI|ECE_EQUIP_ATTACHMENTS[|ECE_NOPERSISTENCY_WORLD])`. `ECE_INITAI` (=2048, `centraleconomy.c:18`) is what initializes the AI — without it the creature spawns inert. `ECE_NOPERSISTENCY_WORLD` (=8388608, `centraleconomy.c:31`) lets a restart clean it up. Vanilla patterns: `playerbase.c:6815` (SpawnAI), `plugindayzinfecteddebug.c:367`. ANTI-TRAP: the CEApi force-spawn methods (SpawnEntity/SpawnLoot/SpawnDE/SpawnSingleEntity, `centraleconomy.c:336-472`) are DEVELOPER/DIAG ONLY — not a contract on DayZServer_x64 release (same pattern as ExecuteEnforceScript, `game.c:777`). [VERIFIED in-game PRODUCTION 2026-07-02, GameMaster H0-SPIKE-1] Cross-ref: skill `dayz-characters` (custom infected runtime spawn).


### Client-local preview entity (CLB) — ECE_LOCAL pattern (SP-181)

The client CAN create local-only entities with `CreateObjectEx(cls, pos, ECE_LOCAL|ECE_CREATEPHYSICS|ECE_TRACE)` (`ECE_LOCAL`=1073741824, `centraleconomy.c:25`). Return is non-null, `HasNetworkID()==false`, invisible to the server (`GetObjectsAtPosition` authoritative = 0 hits in 144/144 scans), deletable with `ObjectDelete` without residue. Verified for ItemBase, containers, weapons (CfgWeapons), clothing, CarScript complete, and **SurvivorM_* (Man)**. Without `ECE_LOCAL` the client returns null (control reproduced). Post-spawn neutralization: `dBodyDestroy(obj)` + `EntityAI.Cast(obj).DisableSimulation(true)` + `SetAllowDamage(false)` — NOTE: `DisableSimulation` is declared in Entity (`entity.c:3`), NOT in Object; cast first or you get compile error `Undefined function Object.DisableSimulation`. [VERIFIED IN-GAME 2026-08-06, 12+ reps, 2 map locations, spike S1 LF-COM]

**`ECE_LOCAL` is also what stops the server resetting your visuals.** A client-created object has no server-side copy, so nothing re-forwards the entity and stomps the material or texture writes the client made: the "client-only visual writes get stomped" failure in `references/networking.md` cannot happen to it (Moon: moonsdc/scripts/4_World/MoonPortalPlume.c:1-4). Use it for eye-candy that follows state the server already owns, and let the object's existence be the state: the plume is created in the client's `OnUpdate` while its gate is open, and when the gate closes it fades to zero and deletes itself through `CallLater(GetGame().ObjectDelete, 0, false, this)` (Moon: moonsdc/scripts/4_World/MoonPortalPlume.c:43 and :140-147). Nothing is synced, so there is nothing to repair.

**TRAP — creatures:** `DayZAnimal`/infected DO create with `ECE_LOCAL`, but (a) the neutralization sequence above on a freshly created creature = native client crash (RPT stack in the caller), and (b) left un-neutralized, their local simulation crashes at ~1–2 s (fault, no script stack). Consistent with the `DZ_LightAI`/`Man` exclusion from the script-console preview (`scriptconsoleitemstab.c:692`) — the `Man` half of that exclusion does NOT apply (SurvivorM works).

**TRAP — camera:** after creating and deleting a `staticcamera` script in mission (`CreateObject("staticcamera", pos, true)` + `SetActive(true/false)` + `ObjectDelete`), `Camera.GetCurrentCamera()` is POISONED: native crash with identical fault bytes both in the same tick and 1 s later (2 repros). The activate/restore/delete cycle itself is safe (`restored=1` verified); verify the restore visually (capture), never via that getter. SP-064 family.

### Client-local 3D segments (cables, ropes, beams) — scaled `SetTransform` basis (SP-441, added 2026-09-28)

[EXACT] One client-local `HouseNoDestruct` (`DZ/data/config.cpp:2464`) per segment, created with `CreateObjectEx(type, pos, ECE_LOCAL)` (`game.c:703`, `centraleconomy.c:25`), is a client-only static that is still an `EntityAI`. [EXACT] `SetTransform(m)` (`enentity.c:356`) with a NON-orthonormal basis scales the render on that axis: basis = (side*thickness, up*thickness, dir*length) and `m[3]` = segment midpoint turns a 1 m cylinder over +Z into a cable segment of the wanted length and thickness; `GetTransform` returns the scaled basis and `GetScale()` stays 1 (`enentity.c:447-448`) (measured in game, DayZDiag 1.29). [EXACT] `GetBounds` returns zeros on these objects — take the model box from `Object.ClippingInfo(minMax)` (`object.c:358`). [EXACT] `SetObjectTexture(0, "#(argb,8,8,3)color(r,g,b,1,CO)")` (`entityai.c:2881`) recolours a selection ONLY if `model.cfg` declares `sections[] = {"camo"}` for that p3d; without that entry the face texture always shows (measured in game, DayZDiag 1.29). [DESIGN] Use a purpose-built unit segment model (vanilla props have arbitrary pivots) and spread creation over frames: a four-digit burst of segments visibly stalls one frame.


### Infected alive from script — full ECE flag set (SP-287)

`GetGame().CreateObjectEx(type, pos, ECE_PLACE_ON_SURFACE|ECE_INITAI|ECE_CREATEPHYSICS)` (= 3108; `3_game/ce/centraleconomy.c:9-39`: CREATEPHYSICS 1024, INITAI 2048, PLACE_ON_SURFACE 1060). Without `ECE_INITAI` it is a statue; with all three it walks and attacks (12.7 m in ~16 s, player health 0.695→0.483 — delete as soon as measured). **Surface placement of the AI is DEFERRED**: `GetPosition()` immediately after creation returns the REQUESTED y (0), not the surface y; if you need an honest coordinate, resolve `SurfaceY` BEFORE creating.

### Placement/ground raycasts — `RaycastRVProxy` does NOT flag terrain with `entry` and `dir` is NOT a unit normal (SP-LFS-1, added 2026-09-07)

[IN-GAME MEASURED, DayZDiag 1.29.163709, LFSecure I-1] `DayZPhysics.RaycastRVProxy(params, results, excluded)` with
`params.type = ObjIntersectFire` (or Geom) against natural ground returns a `RaycastRVResult` with `obj == null`,
`entry == false`, `exit == false` and `surface` set (`cp_grass`, `cp_concrete2`); against an object it returns
`entry == true`. A loop that skips `!hit.entry` therefore drops EVERY terrain hit: the hologram never snaps to the
ground and the server ground check fails with "no ground" for any wall standing on terrain (LFSecure
`LFS_HologramMod.c:116`, `LFS_Door_Kit.c:144`). Skip only object exit points: `if (!hit) continue; if (hit.obj &&
!hit.entry) continue;`, and treat `hit.obj == null` as terrain. `RaycastRVResult.dir` is documented as "direction
outside ... or (in case of line-object collision) direction and size of the intersection"
(`3_game/global/dayzphysics.c:104`): measured magnitudes 0.16-0.42, so `dot(dir, fwd) >= 0.9` never passes and
`sqrt(dir.x^2 + dir.z^2) >= 0.2` is a coin flip. Use it for sign/axis only. **SUPERSEDED 2026-09-09 (SP-LFS-2
below): `DayZPhysics.RaycastRV(... contactDir ...)` is NOT a surface normal either; the earlier advice to take the
normal from it, as `LFPowerGrid/scripts/4_World/LFPG_HologramMod.c:542,829` does, was wrong and LFPG carries the
same latent defect.** `g_Game.SurfaceY(x, z)` as the ground fallback (`:843`) stays valid; vanilla `hologram.c:1438` builds
`RaycastRVParams(from, to, m_Projection)` and leaves `with` unset. `RaycastRVParams.with` is documented only as
"ignore object with this object, otherwise collision hits" (`dayzphysics.c:55`): do not rely on it to restrict or
select targets.

### Surface normals: neither `RaycastRVResult.dir` nor `RaycastRV.contactDir` is one — use `RayCastBullet` (SP-LFS-2, added 2026-09-09)

[IN-GAME MEASURED, DayZDiag 1.29.163709, LFSecure placement cycles 1-2, 2026-09-09] For object hits BOTH fields
carry the ray direction, not the face normal: `RaycastRVProxy` `dir` on a dozen vertical wall components of
`Land_House_1W09_Yellow` had Y between 0.25 and 0.45 (the camera pitch), and `RaycastRV` `contactDir` on
`Land_House_1W02` pointed the same way with magnitudes 0.01-3.3 ("direction and size of the intersection",
`dayzphysics.c:104`; the doc example at `dayzphysics.c:170-181` prints a `contactDir` equal to the ray direction). A
hologram yaw derived from either FACES THE CAMERA: it looks aligned only when the player faces the wall squarely,
and at any other angle the ghost's box collides with the wall it is supposed to hug (the "grey hologram, no
action" symptom). `LFPG_HologramMod.c:542,711` inherits this; its floor/wall/ceiling split works only because
camera pitch correlates with the surface aimed at. For a physics normal use
`DayZPhysics.RayCastBullet(beg, end, PhxInteractionLayers.BUILDING, ignoreObj, hitObject, hitPos, hitNormal,
hitFraction)` (`dayzphysics.c:211`; layers `dayzphysics.c:14-40`; vanilla users `environment.c:661`,
`actiontargets.c:386`, `undergroundhandlerclient.c:147`), keep the fire-geometry ray for identity and `entry`,
accept the normal only when both contacts lie within ~15 cm, and log which source the pose used (`src phx|ray`).
The physics path shipped in LFSecure R6 and was NOT yet exercised in-game; its fallback (face the camera) is the
behaviour accepted in V1/R5. Verification: `dir`/`contactDir` claims = runtime_verified; `RayCastBullet` = source_verified.

### Ambient temperature falls with ABSOLUTE height — elevated structures freeze players (SP-LFS-5, added 2026-09-10)

`WorldData.GetBaseEnvTemperatureAtPosition(vector pos)` (`3_game/worlddata.c:227-231`) subtracts `pos[1] * m_TemperaturePerHeightReductionModifier` (0.02 °C/m, `:87`) using the absolute Y, and `GetBaseEnvTemperatureAtObject` delegates to it (`:222-225`; used by `Environment` for players, `ItemBase` for items, fireplaces). A room at 3900 m is ~78 °C colder than ground level: the player died of hypothermia within minutes (LFSecure, 2026-09-10). Fix measured in-game («temperatura normal en la sala»):

```c
modded class WorldData
{
	override float GetBaseEnvTemperatureAtPosition(vector pos)
	{
		float surface = g_Game.SurfaceY(pos[0], pos[2]);
		if (pos[1] - surface > 1000.0)   // far above the terrain: use the ground under it
		{
			vector ground = pos;
			ground[1] = surface;
			return super.GetBaseEnvTemperatureAtPosition(ground);
		}
		return super.GetBaseEnvTemperatureAtPosition(pos);
	}
}
```

Restrict the condition to your own structure (class name check from 3_Game via `GetType()`) before shipping; put the override in the contract of any elevated room/platform design.

### Custom cookware: every vanilla heat source ends in `Cooking.CookWithEquipment` (SP-430, added 2026-09-26)

[EXACT][CLAIM-ENF-COOKWITHEQUIPMENT-HUB] The gas stove (`portablegasstove.c:216-222`) and every `FireplaceBase` cooking path — cooking stand (`fireplacebase.c:1898-1902`), direct slots, and the common wrapper (`fireplacebase.c:2153-2159`) — converge on `Cooking.CookWithEquipment`. The second argument is NOT a time (on the stove it is 0.5 x consumed energy); the cadence is `Cooking.m_UpdateTime`, set by the caller (`cooking.c:37-42`; fireplaces use 3 s) (DayZ 1.30.164014 Exp). Intercept it for your class in one `modded class Cooking` and advance your own process by `m_UpdateTime`; return `IsCookware() == true` so the stove and the fireplace register the item.

[EXACT] Attachment gates follow CONFIG inheritance, not script classes: a cookware under `Edible_Base` (every `Bottle_Base`, `DZ/data/config.cpp:2794`) gets the frying-pan rule on `Fireplace` — oven only (`fireplace.c:111-117`) — and closed-lid-only on `BarrelHoles_ColorBase` (`barrelholes_colorbase.c:160-166`); only cookware OUTSIDE `Edible_Base` falls through to `return true` (`fireplace.c:135`) and needs those two gates patched. To restrict which liquid can enter the container, override `GetLiquidContainerMask()` (`itembase.c:830`): its only consumer is `Liquid.CanFillContainer` (`liquid.c:248`).

[DESIGN] Do not let vanilla cooking run on a custom container: `ProcessItemToCook` burns non-cookware cargo by `PARAM_BURN_DAMAGE_COEF * 100` = 5 health per tick and boils off `LIQUID_VAPOR_QUANTITY` per tick (`cooking.c:94-105`).

[EXACT] **A cooling `FireplaceBase` cooks its cookware twice per tick** (SP-439): while cooling it cooks the registered cookware (any `IsCookware` item in any slot, `fireplacebase.c:334-341`) and then every direct slot in the same tick (`fireplacebase.c:2059-2081`): an `IsCookware` on `DirectCookingA/B/C` passes twice through `Cooking.CookWithEquipment` per tick while the fire dies (the vanilla frying pan included). [DESIGN] Credit cooking time as `min(dt, real time since the item's last step)` so an item alternating between two fires cannot bank time.

### Custom player camera: a small id, registered in `RegisterCameras` (LFSkateboard, added 2026-10-24)

[EXACT][CLAIM-ENF-CAMERA-CREATOR-ID-130] A ride camera registered with `RegisterCameraCreator` under id 1171, from a `modded class DayZPlayerCameras` whose override of the static `RegisterCameras` calls `super` first, crashed the dedicated server at startup (DayZDiag 1.30.164014 Exp server, LFSkateboard, 2026-10-07): ACCESS_VIOLATION, with that override on the script stack under vanilla's `DayZPlayerTypeCreate` (`4_world/entities/manbase/dayzplayer/dayzplayercfgbase.c:27`). With id 17 the same camera works in game. Vanilla's ids are 1-14 and 30-32 (`4_world/entities/manbase/dayzplayer/dayzplayercameras.c:3-16` and `:18-20`, each registered with its class at `:46-63`); 32, the motorbike's third-person camera, is new in 1.30, and 1.29 has 1-14, 30 and 31. The id ceiling was not measured: take a free id in the gap 15-29 (LFTurret's P0 used 15).

Register the creator in that override, after `super`, and not from `ModItemRegisterCallbacks.RegisterCustom`, where LFSkateboard's did not survive. [EXACT][CLAIM-ENF-CAMERA-CREATOR-RESET-ORDER] Vanilla's order explains it: `DayZPlayerTypeUtils.DayZPlayerTypeCreate` registers the item types (`DayZPlayerTypeRegisterItems`, `dayzplayercfgbase.c:21`), then the sounds (`:24`), then the cameras (`DayZPlayerCameras.RegisterCameras`, `:27`), and `RegisterCameras` (`dayzplayercameras.c:38`) begins by calling `ResetCameraCreators` on the player type (`:40`). `RegisterCustom` (`dayzplayercfgbase.c:329`) is called inside `DayZPlayerTypeRegisterItems` (`:334`, the call at `:1570`), so a creator it registers is reset before the cameras are registered. `DayZPlayerTypeInitMovement` (`:10-14`) calls `DayZPlayerTypeRegisterItems` too; when the engine calls it is not visible in script. Lines of 1.30.164.200; 1.29 has the same code, with the `RegisterCustom` call at `:1487` and `RegisterCameras` at `dayzplayercameras.c:37`, its reset at `:39`.

### Safe Inventory Operations
```
PlayerBase player = PlayerBase.Cast(GetGame().GetPlayer());
if (!player)
    return;
EntityAI item = player.GetInventory().CreateInInventory(className);
if (!item)
    return;
// item created successfully
```

### `ReplaceItemWithNewLambdaBase` does not carry quantity — set it after `super.CopyOldPropertiesToNew`

[source_verified] Subclass it, keep the count in a member set by the constructor, and apply it after
`super.CopyOldPropertiesToNew(old_item, new_item)`: step E in the base is an empty hook that derived classes are meant
to fill in, so nothing — quantity included — is carried over (`3_game/systems/inventory/replaceitemwithnewlambdabase.c:193-196`),
and the mod does the work here (Moon: moongear/scripts/4_World/moongear_seedcapsules.c:1-18). Fire it with
`player.ServerReplaceItemInHandsWithNew(new MyLambda(pack, type, count))`; a `Class.CastTo` right after the copy is
enough, then `SetQuantity(m_ItemCount)`. The mod derives the count from the pack's own config instead of a constant —
`ConfigGetText("cfgVehicles " + type + " Horticulture ContainsSeedsType")` and
`ConfigGetInt(... "Horticulture ContainsSeedsQuantity")`, scaled by `pack.GetHealth01("", "")` and floored at 1 (same
file, :20-35).

### `EnumerateInventory` results: skip null entries before use (SP-525, added 2026-11-15)

[EXACT][CLAIM-ENF-ENUMINV-SKIP-NULL] Check each entry of the array that `GetInventory().EnumerateInventory(...)` fills before you use it, as vanilla does: the five `InventoryTraversalType.LEVELORDER` calls in the 1.30.164.200 scripts each test the entry first (`4_world/static/miscgameplayfunctions.c:131` → `:136`, `:351` → `:356`, `:1224` → `:1241`; `4_world/entities/manbase/playerbase.c:7004` → `:7011`; `4_world/classes/useractionscomponent/actions/continuous/actionskinning.c:238` → `:241`). Never pass an unchecked entry to a `notnull` parameter, such as that of `HasInventoryJunctureItem(notnull EntityAI item)` (`3_game/global/game.c:757`).

[EXACT][CLAIM-ENF-ENUMINV-NULL-RUNTIME-130] Measured in dayz-mcp's Expansion AI adapter (PR #410, DayZDiag 1.30 server with Expansion AI): in two in-game runs on 2026-11-14, a fresh array filled only by `EnumerateInventory(InventoryTraversalType.LEVELORDER, entries)` led to `Virtual Machine Exception: NULL pointer to instance` at `HasInventoryJunctureItem(entry)`. The script went on and the candidate was counted as kept, so the defect showed as a wrong result, not a crash. With `if (entry && ...)` in the loop, the run of 2026-11-15 logged no such exception and its sweep deleted the dropped items. Not established: what the null stands for inside the native traversal (not visible in script), whether `PREORDER` or `INORDER` return nulls too, and whether a null ever stands for a real item. That `LEVELORDER` returns nulls is inferred from the exception and its disappearance; no null was seen directly.

### Scripted attach on a live player — return is not success (SP-184)

**Code-review check (first):** inventory `Take*`/`LocalTake*` return ≠ success — gate is identity `FindAttachment(slot) == item`.

**Live player: LOCAL take returns `true` unconditionally.** On 1.29, on a LIVE player/survivor, `LocalTakeEntityAsAttachmentEx` does NOT execute the EntityAI base (1.29 `entityai.c:2012-2015`) — `Man` overrides it (1.29 `man.c:503-518`) → `HumanInventory.TakeEntityAsAttachmentEx` (1.29 `humaninventory.c:308-331`; item on GROUND falls through to `super` GameInventory) → `DayZPlayerInventory.TakeToDst` (1.29 `dayzplayerinventory.c:1904`), whose `case InventoryMode.LOCAL:` does `LocationSyncMoveEntity(src,dst); return true` **unconditionally** (1.29 `:1984-1986`), gated by `IsAlive()` (= `!IsDamageDestroyed`, 1.29 `object.c:523-526` — a freshly spawned survivor is always alive). (since 1.30: `LocalTakeEntityAsAttachmentEx` is `[Obsolete]` in favour of `LocalTakeEntityToTargetAttachmentEx` (`entityai.c:4887-4891`) and `Man` no longer overrides it; the `LOCAL` case of `DayZPlayerInventory.TakeToDst` (`dayzplayerinventory.c:3811`) still moves and returns `true` (`:3891-3893`), but the 1.30 path from the call to it was not traced.) Corollary: on live players that return cannot be treated as a failure signal; citing the EntityAI base as the live receiver's semantics is the same failure as LL-222.

**Occupied destination slot = silent false success.** `GameInventory.TakeEntityAsTargetAttachmentEx` does `CombineItemsClient(item)` and `return true` WITHOUT attaching the new item (`inventory.c:1107-1119`) — the slot keeps the old item (same-type swap is invisible to `GetType()`).

**Correct gate is identity, not the return.** `FindAttachment(slot) == item` by entity IDENTITY + `return_liar` telemetry when return is true and find ≠ item. `CanAddAttachmentEx` returns bool only, no reason (`inventory.c:247`). Slots via `InventorySlots.*` constants (engine-prepopulated from CfgSlots, `inventoryslots.c:7`), not strings (`GetSlotIdFromString` looks up `Slot_<name>`; config uses Title case — `Slot_Body name="Body"`, `scripts\config.cpp:90-94`; runtime lookup case unverified). [CODE-VERIFIED 2026-08-06, LF-COM R22b GRK2-002/006/008]. In-game confirmation expected in S2/M0 — mark here if S2 confirms. Cross-ref: skill `dayz-characters` (script-equip NPCs/survivors).

### Script-triggered `RespawnPlayer()` on a living player: refuse before calling it (SP-527, added 2026-11-16)

[EXACT][CLAIM-ENF-RESPAWN-LIVING-NOOP] Before calling `RespawnPlayer()` from script, on the client and before changing anything, refuse when the local `PlayerBase` exists, `IsAlive()`, `!IsUnconscious()` and `!IsRestrained()`; a null player is not refused, and to give a living player a new body, kill it first. In the 1.30.164.200 scripts, `RespawnPlayer()` is `proto native void RespawnPlayer();` at `3_game/global/game.c:1107`, reached as `GetGame().RespawnPlayer()`. On the server, `MissionServer.OnClientRespawnEvent(PlayerIdentity identity, PlayerBase player)` (`5_mission/mission/missionserver.c:611-624`) kills the character only if the player is unconscious or restrained (`player.IsUnconscious() || player.IsRestrained()`, `:615`; `player.SetHealth("", "", 0.0)`, `:621`) and leaves any other player alone, so the rule above is the complement of `missionserver.c:615`. Vanilla's menus follow the same split: the in-game menu shows Respawn only when the player is not alive (`playerAlive = player && player.GetPlayerState() == EPlayerStates.ALIVE`, `5_mission/gui/ingamemenu.c:321`; `m_RespawnButton.Show(!playerAlive)`, `:326`; a null player counts as not alive), and the respawn-while-unconscious button only when the player is alive and unconscious and cfggameplay's `disableRespawnInUnconsciousness` is off (`:325`), and when the respawn dialog is confirmed the request is dropped if `player && player.IsAlive() && !player.IsUnconscious()` (`:286-291`; the comment at `:287` speaks of players "still alive and not unconscious anymore"). Vanilla's recipe `InGameMenu.GameRespawn(bool random)` (`5_mission/gui/ingamemenu.c:345-363`) calls `RespawnPlayer()` (`:348`), then on the local player `SimulateDeath(true)` (`:353`) and the dead screen (`:354`), then `SetPlayerRespawning(true)` on the mission (`:359`); `SimulateDeath(true)` (`4_world/entities/dayzplayerimplement.c:844-881`) locks the controls (`:849`), shows the dead screen, which fades to black (`:868`), and mutes the sound scene (`:870-874`), and the only `SetPlayerRespawning(false)` in vanilla is inside `PlayerBase.OnPlayerLoaded()` (`4_world/entities/manbase/playerbase.c:2569`, at `:2595`) for the controlled player (`:2585`), so only a newly loaded controlled player clears the flag, and the mission's pause handling returns early while `IsPlayerRespawning()` (`5_mission/mission/missiongameplay.c:1314`). Signatures: `IsAlive()` on `Object` (`3_game/entities/object.c:517`); `IsUnconscious()` on `Man` (`3_game/entities/man.c:63`); `IsRestrained()` on `DayZPlayerImplement` (`4_world/entities/dayzplayerimplement.c:3935`); `PlayerBase` overrides both (`4_world/entities/manbase/playerbase.c:3925`, `:2219`). Cfggameplay's `disableRespawnInUnconsciousness` is read only by the two in-game menus (`5_mission/gui/ingamemenu.c:325`, `5_mission/gui/ingamemenuxbox.c:599`); `OnClientRespawnEvent` does not read it.

[EXACT][CLAIM-ENF-RESPAWN-LIVING-RUNTIME-130] Measured with dayz-mcp on DayZDiag 1.30 (experimental instance, server respawn mode CUSTOM): in dayz-mcp PR #408, `player_respawn`, which copies `InGameMenu.GameRespawn`, answered `ok`/`requested` on a living, conscious player and nothing happened; after `player_kill` it worked. Copying vanilla's `GameRespawn` recipe without the check gives a false success and costs an in-game round. In dayz-mcp PR #416, in-game run `99d065fa` (2026-11-15), with the rule's check on the client before anything changes, the living, conscious player was refused (`player_alive_conscious`); its position and class did not change, the view was not black, the in-game menu opened and closed, and the player could move. After `player_kill`, once the death had reached the client, the respawn worked, and the new living body was refused again. The check reads the client's replicated state: right after a kill the client can still see the player alive and refuse; retry once the death has reached the client (#416, known limit). Not established: that the client stays locked (controls, dead screen, `IsPlayerRespawning()` left true) after a request the server ignores, read from the code (`5_mission/gui/ingamemenu.c:345-363`, `4_world/entities/dayzplayerimplement.c:844-881`, `4_world/entities/manbase/playerbase.c:2600`, `5_mission/mission/missiongameplay.c:1318`), not measured, and #408 recorded only that nothing happened; the unconscious and restrained paths were not exercised in game; what the engine itself does with a living, conscious player's request, where only the script side is readable; and how long the client takes to see the death after a kill.

### Reusing a vanilla script class and switching parts of it off

[source_verified] `nutrient_gel_pack_base extends BloodBagIV` keeps the IV's model, attachment logic and damage
system, and turns off what it does not want instead of rewriting it: `IsBloodContainer()` returns `false`, and
`SetActions()` calls `super`, removes `ActionGiveBloodTarget` and `ActionGiveBloodSelf`, then adds its own feed
actions (Moon: core2/scripts/4_World/MoonNutrientFeed.c:209-225). Config does the rest of the pruning: a
`scope = 0` base with `liquidContainerType = 0`, which does switch the IV's liquid handling off — the field becomes the
container mask, and `Liquid.CanFillContainer` refuses a container whose mask is 0 (`4_world/static/liquid.c:250-254`) —
while three variants override two custom members plus one `hiddenSelectionsTextures[]` entry over
`hiddenSelections[] = {"zbytek"}`: a re-skin, no new model (Moon: core2/food/config.cpp:23-57). Vanilla's waterskin
fills the same field with a long sum of liquid-type bits (`dayz-clothing/references/dayz-1-30-clothing.md:388`). Same
rule as the TROUBLESHOOTING row on custom barrels: the config parent and the script parent are chosen separately, and
the script side inherits nothing from the config parent.

### Config Lookup / String / Math operations

Moved to `references/verified-api-catalog.md` — ConfigIsExisting/ConfigGet patterns, Enforce string ops (Substring/IndexOfFrom/Replace/ToLower), and Math/vector/world helpers.

## VERIFIED GLOBAL FUNCTIONS

Moved to `references/verified-api-catalog.md` — verified global functions (screen/mouse, profiling, CLI, FindFile, RestApi, sound, notifications, JSON, per-frame callbacks, full keybind API, clipboard/time, bones).

## ADDITIONAL PITFALLS — Style guide & performance

Moved to `references/pitfalls-advanced.md` (appended section) — EnScript style-guide and performance pitfalls: empty #ifdef (reported segfault, not reproduced on 1.30), int.MIN, switch/default return, bitwise precedence, GetType vs ClassName, notnull, EXTrace, CfgMods defines[], cross-mod #ifdef gates, DEVELOPER vs DIAG_DEVELOPER (SP-037), foreach-on-getter.

## TROUBLESHOOTING — Common Errors & Fixes

| Error | Cause | Fix |
|---|---|---|
| **Segfault on shutdown** | `delete` on live ref object | Replace `delete x;` with `x = null;` — let GC handle cleanup |
| **"Illegal write to memory"** | Allocating arrays/maps inside CallLater repeat callback | Move to member field, `.Clear()` each tick instead of `new` |
| **NPE (null pointer) in Cast** | Using result without null-check | Always: `if (Cast(obj)) { ... }` — never assume Cast succeeds |
| **ObservableCollection not updating UI** | Binding set up but NotifyPropertyChanged not called | Call `NotifyPropertyChanged("PropertyName")` when data changes |
| **Circular reference leak** | Collection holds view, view holds controller | Break in destructor: `m_Controller = null;` — call Clear() on close |
| **UI color flashes on hover exit** | Hover cache not updated when controls disabled | Update cache: `CacheColor(widget, newDisabledColor)` in SetControlsEnabled |
| **Hover state persists after drag** | m_HoveredWidget not cleared on drag start | In OnMouseButtonDown: reset `m_HoveredWidget = null;` |
| **Player stuck with input locked** | Input lock not released in destructor | Add unlock logic to `~ClassName()` destructor |
| **SyncVar not synchronizing to client** | RegisterNetSyncVariable called in EEInit instead of constructor | Move registration to **constructor only** — EEInit is too late |
| **Layout child counts don't match** | Mismatched braces or child block structure | Use `grep '{' layout_file | wc -l` vs `grep '}' layout_file | wc -l` — must be equal |
| **"Undefined variable" in if/else** | Variable declared in one branch, used in sibling branch | Hoist all variables BEFORE conditionals: `string result; if (...) { result = "a"; } else { result = "b"; }` |
| **CallLater loses precision after 4.5 hours** | 32-bit float overflow (known engine bug) | Use centralized Manager with Timer class instead, or resync after 4h |
| **IsKindOf returns false unexpectedly** | Comparing config class name with script class name | Always use GetType() for entities: `if (entity.GetType() == "MyItem")` not `if (entity.ClassName() == "MyItem")` |
| **String concatenation compiles but no output** | Rare edge case with very long concat chains | Break into multiple statements if >5 concatenations |
| **Foreach on temporary NPEs** | foreach on method return creating temporary | Store in local first: `TStringArray arr = GetItems(); foreach (string s : arr) { }` |
| **CONFIG\_NOT\_FOUND in logs** | Reading config path incorrectly | Format: `"CfgVehicles ClassName propertyName"` — space-separated, not dot-notation |
| **RPC executes on wrong side** | SyncVar write outside `#ifdef SERVER` | Wrap writes: `#ifdef SERVER` `SetSynchDirty();` `#endif` |
| **CreateObjectEx fails silently** | Not checking return value or entity cast | Check: `EntityAI e = EntityAI.Cast(obj); if (!e) return;` before using |
| **Modded class member vars unstable** | Some entity classes may have issues with added member vars | Safe for DayZGame. For ItemBase/PlayerBase use external static maps if uncertain |
| **Widget color stays black/invisible** | Widget not in scene tree or parent hidden | Call FindAnyWidget from root, verify all parents are Show(true) |
| **ScriptInvoker crash on shutdown** | Remove() called on null invoker during cleanup | Always null-check: `if (MyClass.Event_X) MyClass.Event_X.Remove(cb);` |
| **Math.Clamp not found** | Outdated reference — it EXISTS | Use `Math.Clamp(val, min, max)` directly. Also: Math.Min, Math.Max, Math.Sqrt |
| **IndexOfFrom not found** | Outdated reference — it EXISTS | Use `str.IndexOfFrom(startPos, searchStr)`. Also: LastIndexOf, Hash, Replace |
| **String copy not working** | ToLower mutates in place | Copy first: `string lower = original + ""; lower.ToLower();` The `+ ""` forces a copy |
| **RPC collision with other mods** | Using low RPC IDs | Use high unique base: `START_RPC = 25416533` then auto-increment enum values; see `references/networking.md` |
| **GetScreenPos marker behind camera** | Not checking z component | `GetGame().GetScreenPos(pos)[2] <= 0` means behind camera — hide the widget |
| **Layout path crash + ghost menu** | `GetLayoutFile()` returns path not matching `$PBOPREFIX$` | Path must use exact prefix: if `$PBOPREFIX$` is `SimpleGroup`, return `"SimpleGroup/gui/layouts/file.layout"` |
| **ScriptViewMenu blocks all other menus** | Layout failed but singleton set | Guard: `if (!dialog.GetLayoutRoot()) { s_Instance = null; dialog = null; return; }` |
| **Action not appearing when holding tool** | `CCINone` used with tool-in-hand check | Change to `CCINonRuined` — `CCINone` tells engine "no item needed" so engine may skip action when holding item |
| **Action appears on client but server rejects** | Client uses `IsKindOf()`, server uses `GetType() !=` | Make both sides use identical check (`IsKindOf` preferred) |
| **Keybind does nothing** | Wrong `inputs.xml` format or missing config reference | Must use `<modded_inputs>` root tag + `inputs = "Mod\\inputs.xml"` in CfgMods + `GetGame().GetInput().LocalPress()` |
| **Attachment slot not accepting items** | Vanilla inventorySlot is string, mod uses `+=` | Bohemia T148506: `+=` on string inventorySlot fails silently; redeclare as `inventorySlot[] = {"vanilla_slot", "custom_slot"}` |
| **Item fits in slot but quantity limited** | Vanilla `varQuantityMax` lower than needed | Override `varQuantityMax` in config.cpp: `class Stone: Inventory_Base { varQuantityMax = 16.0; }` |
| **Placed item can be picked up by dragging** | Only `IsTakeable()` overridden | Also need `RemoveAction(ActionTakeItem)` + `RemoveAction(ActionTakeItemToHands)` in SetActions + `CanPutInCargo()` returning false |
| **SetObjectTexture has no effect** | hiddenSelections not declared in config, or selection name mismatch with P3D model | Verify `hiddenSelections[]` in config matches named selections in P3D exactly (case sensitive). Check with `GetHiddenSelectionsTextures()` → `TStringArray` (`hiddenselectionsdata.c:28`, override `entityai.c:2796`) — empty = no selections. ⚠️ **There is no `GetObjectTextures()`** (plural): 0 hits across 2805 vanilla `.c` files, measured 2026-08-22, and calling a method that does not exist fails the WHOLE script at compile — see the `SetObjectTextureGlobal` row below |
| **SetObjectTexture wrong slot** | Using wrong index | Index = position in `hiddenSelections[]` array (0-based), NOT the selection name. Barrel has 1 selection at index 0 |
| **Returned texture path differs from config** | Engine normalizes paths | The getter is per-index: `proto native owned string GetObjectTexture(int index);` (`entityai.c:2882`; material twin `GetObjectMaterial(int)` at `:2885`). Config reads `"\dz\gear\..."`, the engine returns `"dz\gear\..."` with no leading backslash, so save/restore off the getter, not off a hardcoded config path. ⚠️ **This normalization claim needs re-checking**: it was written against `GetObjectTextures()`, which does not exist, so it cannot have come from that call |
| **Custom barrel/container missing functionality** | Script extends ItemBase instead of vanilla script class | Extend `Barrel_ColorBase` (not `ItemBase`) for barrels. Always extend the vanilla SCRIPT class that matches the config parent. Needs `requiredAddons` = addon of config parent (e.g. `DZ_Gear_Containers`). Deliberate exception: the two parents are chosen separately and may differ when only the assets are wanted — the mod's injectors are `class moon_antibioticinjector: Morphine` in config and `extends Inventory_Base` in script, so config supplies the morphine sounds, `itemSize[] = {1,2}`, `weight = 60`, `rotationFlags = 17` and `hitpoints = 50` while script supplies the behaviour; extending `Morphine` in script would have run the morphine effect (Moon: moongear/config.cpp:851-872, moongear/scripts/4_World/moongear_injectors.c:181). What breaks is expecting the script class to inherit anything from the config parent |
| **Procedural texture ignored** | Feature may not exist in DayZ SA | Check RPT: "unknown procedural" = stripped. "class/extension not found" = parser exists. color() most likely to work. text(), r2t(), ui(), extension() = test first |
| **SetObjectTextureGlobal may not compile** | Method may not exist in DayZ SA | Do NOT call `SetObjectTextureGlobal` without confirming it exists — if absent, entire script fails to compile. Use `SetObjectTexture` and verify sync in multiplayer instead |
| **Diag server crash: `SCRIPT (E): "Method argument can't be strong reference"` → `Can't compile "World" script module!` (SP-047)** | DayZDiag STRICT compiler rejects `ref` on method params as FATAL; retail compiler tolerates it, so a mod only tested on retail can carry latent ref-on-param bugs that surface only under diag | Drop the OUTER `ref` on the param: `ref array<ref X> p` → `array<ref X> p` (the inner `<ref X>` is legal). [VERIFIED LFPowerGrid 2026-06-18, LFPG_DeviceInspector.c:1100] |
| **`SCRIPT (E): Broken expression (missing ';'?`** on a syntactically clean variable declaration (SP-073)** | `owned` is an Enforce KEYWORD (reference modifier: `proto native owned string GetWorldFile()` — `2_gamelib/gamelib.c:57`); declaring it as a variable name (`EntityAI owned;`) makes the parser fail on the declaration line with an error that never names the keyword. Same family: `out`, `ref`, `autoptr`, `notnull`, `local`, `event`, `reference`, `external`, `volatile` | Rename to a non-keyword identifier (e.g. `EntityAI cached;`). Diag: if "Broken expression" points at an innocent-looking declaration, suspect keyword collision BEFORE missing punctuation. [VERIFIED LFPowerGrid T0 2026-07-20, init.c:304 `EntityAI owned;` → `cached` compiled clean] |
| **CarScript `OnPossess`/`OnUnPossess` never fire; `GetVelocity(this)` on grounded owner returns commanded velocity; client ghost pose persists after dismount (SP-280)** | (1) `pawn.c:224-232` declares `protected event void OnPossess()/OnUnPossess()`; a `protected override event` in a derived `CarScript` receives NO calls (0 lines in 3 cells with real get-in/get-out, both sides) — not usable as a possession-edge hook. (2) With commanded force/velocity, `GetVelocity(this)` on a grounded owner returns the last COMMANDED velocity (−1.96 m/s with heli quiet; contact probe read 0.0003) — do not gate "grounded" by velocity. (3) `Synchronize()`+`ForceCorrection()` in `ForceUpdateLightsStart` (get-out start, server hook) does NOT correct the client's ghost pose on dismount: the client presents the CREATION transform (XZ of spawn) after releasing possession. | (1) Detect the possession edge by polling `IsOwner()` in the owner tick (or by absence of the owner tick: 1.48 s without B3ELIG before `OnDriverExit`). (2) Gate "grounded" by contact/altitude, not by `GetVelocity`. (3) Do not rely on `Synchronize()`/`ForceCorrection()` for client pose correction on dismount; the client retains the spawn transform. [MEASURED 2026-08-17, LFHeli LF-001 / cell hover-02, cell-exit3-0{1,3}; `LFHeliCore/scripts/4_world/LFHeli/LFHeli_Base.c` (`LogPossessionEdge`, `[LFHELI-EXITSYNC]`)] |

---

## Quick Reference: Most Common Fixes

1. **Crash on close?** → Remove `delete`, check destructors, clear collections
2. **Memory leak?** → Break circular refs in destructors, Clear() on collections before close
3. **UI not updating?** → Call NotifyPropertyChanged when data changes; check binding syntax
4. **Input stuck?** → Unlock in destructor; check ChangeGameFocus(0) + SetDisabled(false)
5. **SyncVar not syncing?** → Move RegisterNetSyncVariable to constructor; check #ifdef SERVER wraps

## Vehicles — crew seated pose, soft-dep, get-in (added 2026-05-23)

### Driver seated pose = GetAnimInstance() int (SP-007)
The seated driver pose is chosen by `Transport.GetAnimInstance()` returning a
`VehicleAnimInstances` int (`scripts/4_world/entities/vehicles/vehicleaniminstances.c`); the
base `Error`s if not overridden, so every drivable vehicle must override it. Vanilla has no
quad pose (CIVVAN=0, V3S=1, SEDAN=2, HATCHBACK=3, BUS=4, S120=5, MULTICAR=6, GOLF=7, HMMWV=8,
ZODIAC=9); the Croco quad reuses V3S.

### Soft-dependency on another mod's anim pack (runtime, with fallback)
To prefer another mod's pose (e.g. survivorAnimations' `CustomVehicleAnimInstances.QUADBIKE=22`)
but fall back when absent: do NOT reference the other mod's enum name (hard compile dependency),
and do NOT use `#ifdef` (compile-time — bakes one behavior, no runtime fallback). Use a runtime
check + raw int:
`return GetGame().ConfigIsExisting("CfgPatches <Mod>") ? <raw_int> : VehicleAnimInstances.<vanilla>;`
This compiles without the mod and picks the pose per the server's modset. Trade-off: the raw int
couples to the upstream enum value — document the literal with a path:line to its definition.

### Get-in: single mount point per seat; bilateral via dual entry components
The seat is decided by the looked-at component (`Transport.CrewPositionIndex(componentIndex)`);
the action is gated by `CanReachSeatFromDoors(selection, fromPos)`, looped over multiple door
selections (`actiongetintransport.c:45-68`). The mount uses a SINGLE getInPos per seat
(`pos_driver`) + a one-sided get-in anim. For "enter from either side", give the seat two entry
components/door selections mapping to the same crew index → the action is reachable from both
sides; a truly mirrored mount, though, needs a mirrored get-in animation.
Before changing a value consumed by native code, list which arguments you have SEEN and which
you have assumed (LL-477): a signature default is not caller's value; instrument first
(override that logs) or declare assumption and test it in isolation. For each field of an engine
result in a predicate, enumerate input classes and measure norm/sign/range with live probe
before threshold (LL-482): without measured sign, signless invariant; type definition
plus precedent is not verification.

### Moving the 1PP view when the seat was moved

[source_verified] Work inside `modded class DayZPlayerCamera1stPersonVehicle`: after `super.OnUpdate(pDt, pOutResult)`,
bail out unless the player is in the driver seat and `hcv.IsGettingIn()`, `IsGettingOut()` and `IsSwitchSeat()` are
all false; then read the head bone with `vector htm[4]; pb.GetBoneTransformMS(m_iBoneIndex, htm);` and add the offset
projected on that bone's axes —
`pOutResult.m_CameraTM[3] = m_OffsetLS + Vector(vector.Dot(d, htm[0]), vector.Dot(d, htm[1]), vector.Dot(d, htm[2]))`
with `d = Vector(0, 0, 0.45)` (Moon: moonltv1/scripts/4_World/LTV1.c:1710-1737). Projecting the offset on the
bone's axes, instead of adding a world-space vector to the transform, is what keeps the view correct while the player
looks around. The constant is `LTV1.PILOT_VIEW_FORWARD` = 0.45 m (Moon: moonltv1/scripts/4_World/LTV1.c:42) and the
file's comment puts the seat 0.9 m aft, a figure the code does not reproduce — how much of the 0.9 m the offset pays
back is the author's claim, untested. No model edit and no camera memory point involved.

### Vital parts gate engine start — override IsVital* when cloning a reference vehicle (LL-026)
A drivable `CarScript` decides which parts are required to run via `IsVital*()` methods, all
`true` in the base (`carscript.c`: `IsVitalCarBattery/TruckBattery/GlowPlug/EngineBelt/Radiator/FuelTank`).
The start gate sets `NO_IGNITER` if a vital igniter part is missing (`carscript.c` ~2011-2015:
`IsVitalGlowPlug()` true + no GlowPlug attached → no start), and a vital-but-absent radiator
makes the running engine self-damage each tick (no coolant). So a vehicle that uses
CarBattery + SparkPlug (the common case) MUST override the parts it does not have, or it never
starts. Vanilla shows the pattern: `offroadhatchback.c` overrides `IsVitalTruckBattery()` and
`IsVitalGlowPlug()` to `false`; a quad with no radiator/belt also overrides
`IsVitalRadiator()`/`IsVitalEngineBelt()` to `false`.


### Networking pitfalls on vehicles with PHYSICS (SP-286, measured 2026-08-17)

Five measured facts (LFHeli LF-007 / LF-001; evidence `evidence-2026-08-17/cell-exit3-{06,08,09,10}/`; verified-apis §Red/vitales/sondas 2026-08-17 tarde; LL-305/306):

1. **`CheckVitalItem` false `EngineStop` on the owner.** `CarScript.EOnPostSimulate` (1.29 `carscript.c:986-997`) calls `CheckVitalItem` (1.29 `:2513-2524`) with `IsServerOrOwner()` every `CARS_FLUIDS_TICK=1` s. On the OWNER this reads the local inventory replica and calls `EngineStop()` if the vital item is absent. With parts created by script after spawn, a late replica stops a healthy engine ~1 s after sitting (measured with stack). Remedy: `override protected void CheckVitalItem(bool,int)` as a no-op outside the server. On 1.30 the tick calls `Transport.CheckVitalItemCallback(..., this, "EngineStop")` instead (`carscript.c:844-859`, `transport.c:427-442`) and `CheckVitalItem` is `[Obsolete]` and never called (`carscript.c:2852-2875`), so that override does nothing there: override `CheckVitalItemCallback` the same way (read in the source, not measured on 1.30).

2. **`SetPosition` on a client-side proxy Pawn (PHYSICS) does not apply, not even one frame.** The ex-owner's proxy stays at the last pre-possession snapshot and never receives the transform (a 10 cm server-side movement did not arrive in 25 s). Fix on server with empty crew: `GetGame().RemoteObjectTreeDelete(obj)` + `GetGame().RemoteObjectTreeCreate(obj)` (`game.c:708/710`; vanilla pattern `replaceitemwithnewlambdabase.c:117-123`). All clients rebuild the replica in the authoritative pose; the client script instance is destroyed (its `CallLater`s die).

3. **`Object.GetHealth01(zone,type)` (`object.c:1001`) is not callable on client.** Throws `Virtual Machine Exception ... cannot be called on client` (non-fatal, returns 0).

4. **The script log truncates EVERY `Print` line at 255 characters**, not only `DumpStackString(out string)` (`endebug.c:50`): measured 2026-09-09, 172 of 193 LFSecure diagnostic lines cut at exactly 255, losing the fields that mattered. Write diagnostics as several short lines sharing an event tag (`Hologram#12 wall …`, `Hologram#12 ground …`), clip variable-length fields, and print stacks line by line.

5. **`ActionStopEngine.OnExecute` (`actionstopengine.c:35-59`) with PHYSICS executes the stop ONLY on client.** The server sees it via replication (its stack shows only `OnEngineStop`).

### Cloning a binarized reference vehicle: the config is NOT the full contract (LL-026)
When porting a vehicle by copying the `config.cpp` of a workshop reference (Croco, etc.), the
behavioral overrides that make it work live in its **script (`.c`), which is binarized and not
visible** — `IsVital*`, `GetSeatAnimationType`, `CrewCanGetThrough`, the get-in mapping. Cloning
only the config compiles and looks complete, yet the vehicle won't start or won't let you in.
Verify the script side against an **open-source vanilla equivalent** in `scripts/` (e.g.
`offroadhatchback.c`), not against the binarized reference. Two checks that bite:
- **`IsVital*`**: match overrides to the actual attachment set (see previous subsection).
- **get-in action selection must exist in the `.p3d` geometry**: `config` `actionSel="seat_driver"`
  / `"seat_codriver"` and the chain `GetActionComponentNameList → CanReachSeatFromDoors`
  (`carscript.c` `GetDoorConditionPointFromSelection`: `seat_driver→seat_con_1_1`) need a NAMED
  selection `seat_driver`/`seat_codriver` painted on faces of the **Geometry LOD**. The
  `seat_con_*` memory point is only the mapping DESTINATION; the override maps the name, it does
  not create it. Read the `.p3d` back (py3d) and confirm the action selection exists in geometry —
  a vehicle can pass all internal model checks and still have get-in silently fail (this is the
  forward-contract trap of LL-025). Cross-ref `dayz-p3d-audit` for the geometry-side read-back.

### Wheel attachment to simulation: `CfgSlots.selection` ↔ FireGeometry proxy selection (added 2026-05-28)

For PhysX to actually simulate a wheel (`WheelCountPresent() > 0`, not merely `WheelCount() = N`),
the **selection that `CfgSlots…<Slot>.selection` names MUST exist in the FireGeometry LOD of the
body, and must contain the faces of a wheel proxy** (`proxy:\…`). Bohemia wiki
*DayZ:Vehicle_Configuration* states it directly: *"Inside the fire geometry LOD there must be a
proxy object placed with the correct name of the wheel slot so the simulation can attach a
wheel and suspension to that position."*

**Vanilla pattern (Croco quadbike, sedan, etc.):** one consistent name (typically `wheel_X_X`)
used for all three roles — `CfgSlots…<Slot>.selection`, the wheel proxy's selection in the
visual LODs (hide-when-detached), AND the wheel proxy's selection in the FireGeometry LOD. The
*consistency across LODs* is the invariant; the concrete name is free.

**Anti-pattern (silent killer):** hybrid naming — visual proxy in selection name `A` (so
`CfgSlots.selection = "A"` makes wheel-hide work), but the FireGeometry proxy face lives in a
different selection name `B`. `CfgSlots.selection = "A"` then points at a selection that exists
ONLY in visual LODs → the simulation LOD has no proxy in that selection → the wheel never
seats in PhysX. Compile clean, no warning, no RPT error.

**Symptoms (with NO RPT error — silent failure):**
- `WheelCountPresent() = 0` while `WheelCount() = 4` (config is fine).
- Wheels mount as inventory but never spin nor provide traction; engine RPM rises with throttle
  but `speedo ≈ 0`.
- Vehicle sinks slightly into terrain and bounces on its hull (hull collision is still valid).
- Steering animates the wheels (input source is the anim graph, separate from sim) even though
  they do not simulate.

**Detection (offline, py3d):**
1. From `config.cpp > CfgSlots > Slot_*` referenced by
   `…SimulationModule.Axles.<*>.Wheels.<Left|Right>.inventorySlot`, read each slot's
   `selection = "<name>"`.
2. In the body `.p3d`, verify the **FireGeometry LOD** contains a selection named `<name>`
   AND that selection contains the faces of a `proxy:\…` proxy.
3. If missing → P1: vehicle will not drive, will fail silently, every post-mortem will
   mislead you toward suspension/mass/geometry. **Fix this first.**

**Fix (additive, safe — preserves visual hide):** alias the FireGeometry proxy face into a new
selection named `<name>` (the slot's `selection`), without removing the original selection.
py3d: read the existing FireGeo selection that contains the proxy face; build a new
`Selection(lod.points, lod.faces)` with `points`/`faces` dicts copied from it; insert into
`lod.selections` under the slot's `selection` name. Read back and verify everything else
byte-identical (mass, properties, other selections).

**Origin / case study:** LFQuad 2026-05-27. Blocker `wheelPresent=0` cost ~12 failed iterations
over a month, all targeting suspension / mass / hub geometry / `class=vehicle` / etc., all of
which were red herrings. The actual cause was `CfgSlots.selection = "wheelfrontleft"` (which
existed only in Visual LOD0/1, where the visual proxy was authored for wheel-hide) vs the
FireGeometry proxy face living in `wheel_X_X` selection. Aliasing the FireGeo proxy face into
`wheelfrontleft` (additive, single py3d session) flipped `wheelPresent` 0→4 on the next deploy.

**Cross-ref:** LL-044 (parity audits must include cross-LOD wiring consistency, not only
geometry); bug-ledger LFQuad UPDATEs 1-16; handoff
`30_Sessions/2026-05-27-LFQuad-fixY-firegeo-wheelslot-selection.md`.


### `EngineIsOn()` on a non-owner client is always false — replicate, don't snapshot (SP-288)

`Car.EngineIsOn()` on a client that is NOT the owner of the Pawn returns **false** even when the authority has the engine running — no exception, no warning. Measured on the seat-1 occupant with a two-component probe in the same frame (`natEng=false syncEng=true`) and the server log showing no stop. Consequence: any client-side subsystem gated by `EngineIsOn()` shuts itself off (here, the thermal camera died instantly: LF-008).

Remedy: replicate the state (`RegisterNetSyncVariableBool` written in `OnEngineStart`/`OnEngineStop`) and have **every** client-side path read `native OR replicated`. An OwnerState-style snapshot (`m_EngineOnAuthority`) does NOT serve passengers — it is owner-scoped.

**Two-source probe pattern:** when a client-side check decides to shut something off, print BOTH sources (native + replicated) in the same frame. This converts "it shuts off by itself" into a one-line datum and proves the fix in the same run.

**Autotest harness — close the transition:** an autotest that only covers the ENTRY of a transition does not test the EXIT, where the bug usually lives. Close the cycle with a hook the project already has (a watcher that forces the cancel) instead of synthetic input.

Evidence: `LFHeli_dev/reviews/evidence-2026-08-17/flir-autotest-0{1,2}/`, `LFHeli_dev/tools/run_flir_autotest.ps1` (project file, not shipped), LL-309/310, bugs.md LF-008.


### `HumanCommandVehicle` is client-local — the get-in ACTION creates it, not crew replication (SP-295)

`PlayerBase.GetCommand_Vehicle()` returns the LOCAL `HumanCommandVehicle`. In the entire `scripts\` tree there are exactly **four** `StartCommand_Vehicle` call-sites: the proto (`3_game\human.c:1526`), the get-in action (`4_world\classes\useractionscomponent\actions\interact\actiongetintransport.c:104`), the unconscious-recovery path from LOCAL cache (`4_world\entities\dayzplayerimplement.c:2395`, `fromUnconscious=true`), and a `#ifdef DEVELOPER` path (`4_world\entities\manbase\playerbase.c:3546`). **No path creates the command from replicated crew.** `CommandHandler` only CONSUMES an existing command (`dayzplayerimplement.c:2369-2384`); it does not create one.

The creator on the owner is `ActionGetInTransport.Start()` (`actiongetintransport.c:71-111`), which is **not** under `#ifdef SERVER` and calls `GetDayZGame().GetBacklit().OnEnterCar()` (`:109`) — presentation code, i.e. it runs on the client. The client's action manager invokes it on the ACK (`actionmanagerclient.c:86`, branch `UA_AM_ACCEPTED`).

**Consequence for mod code:** any client-side action gated by "I am seated" (vanilla pattern: `GetCommand_Vehicle()` then `GetTransport()`, as in `actionstartengine.c`) behaves differently depending on HOW the player got seated. A human who used the normal get-in action passes the gate; an occupant placed by server script has the crew replicated (`CrewMember(n) == player` is true on the client) **and yet** `GetCommand_Vehicle()` is null, so the action is never offered.

**Consequence for autotests (dayz-test-ingame):** an autotest that seats the player from the server and then fires the subsystem RPC **bridges the real gate** and reports green on a human path that may be broken. Measured: the OH-1 FLIR was unopenable by hand for months while the autotest passed, because it emitted the RPC directly. Remedy: the client half of the autotest calls its own `StartCommand_Vehicle` even when the seat already appears occupied, and does not probe until `GetCommand_Vehicle().GetTransport() == <vehicle>`. The gate probe must evaluate `ActionBase.Can(player, target, item)` (public, `actionbase.c:968`), **never** `ActionCondition`, which is `protected` — calling it from outside breaks compilation of the World module (the client does not start; the server stays up because it does not compile client-only classes).
(hasta 1.29: `ActionBase.Can` public at `actionbase.c:912`). (desde 1.30: 3-arg `Can(PlayerBase, ActionTarget, ItemBase)` is at `ActionBase.c:968`; 4-arg overload still below. The rule "probe `Can`, never `ActionCondition`" is unchanged. `UA_AM_INIT = 14` shifted later `UA_AM_*` values — do not hardcode the integers.)

Evidence: `LFHeli_dev\reviews\evidence-2026-08-18\flir-actiongate-01\` — probe `[LFHELI-FLIR-F0] action gate can=false cond=false vehCmd=false natEng=false syncEng=true` with `seat fixed (client) crew=1` and no `seat commanded (client)` in the same log.

## Llama Mod Extraction Patterns

Moved to `references/llama-extraction-patterns.md` — LM_Planes-derived Enforce/DayZ patterns (pass 1 + pass 2), including the **CfgSoundSets parameters reference** table (`dayz-sound-system` cross-ref), custom inputs XML, buildings (Doors/damage isolation), custom RPC enums, server-authoritative input, and parent/child mod architecture.

## Deep-dive verified additions

Moved to `references/vanilla-deep-dive.md` — source-verified vanilla v1.24 facts: recipes/crafting, ComponentEnergyManager, action system, damage pipeline, player internals/sync.

## Fire modes (single / burst / full-auto)

Moved to `references/weapon-firemodes.md` — inherit-vs-redeclare fire-mode classes on derived weapons, and the `Mode_*` root-scope forward-declaration trap (SP-031). Cross-ref: SP-038 in `dayz-pbo-build`.

## Client preload lifecycle - native camera/world getters crash, not catchable (SP-064, added 2026-07-14)

Native getters that walk the world camera - `Game.GetCurrentCameraPosition/Direction`, `Camera.GetCurrentCamera/GetCurrentFOV/IsInterpolationComplete` - are NOT safe during the client's preload. The world camera is not built yet, the native getter derefs null, and the process takes a **native crash (minidump), not a VM exception**. An Enforce guard on the derived object (`if (!Camera.GetCurrentCamera())`) does NOT catch it: the deref happens inside the next native call. A client-side handler that processes async input (RPC, pulled command, tick-driven poll) can receive a command BEFORE the local player exists and trip this.

Rule: in any client-side handler that touches camera / world / player-derived APIs, gate fail-closed on readiness BEFORE the first native call - `GetGame() && GetGame().GetPlayer()` (local player null = preload / not in-game). Same discriminator the vehicle handlers already use (`ResolveOwnedCar`: `if (!GetGame().GetPlayer()) return null`). Prefer a single gate in the dispatcher (covers the whole command class, R7) plus a defensive guard at the getter site if it has call-sites that do not re-enter the dispatch (e.g. an async job's report).

Cross-ref: `## ENTITY LIFECYCLE QUICK REFERENCE`, IsServer/IsClient side-checks, and the CallLater 4.5h rule (Timer Rules) - same lifecycle-timing family. Origin: DayZ_MCP BUG-041, minidump in `MCPClientBridge::BuildCameraResult`, repro 2026-07-11; in-game gate PASSED 2026-07-12 (a `camera_get` reaching the client bridge during preload returns `client_not_in_game`, dump_delta=0). The cited signatures (`game.c:731-732`, `camera.c`) are from the DayZ_MCP project tree; the base-vanilla scripts bundled here predate those symbols, so the durable, version-independent part is the readiness gate, not the exact signature.

## Math has no Math.Exp - exponential idiom is Math.Pow(Math.EULER, x) (SP-058, added 2026-07-14)

Enforce has no `Math.Exp` (0 hits tree-wide in `P:\scripts`, verified 2026-07-10 and re-verified 2026-07-14). Write any exponential - dt-invariant smoothing, decay, half-life, easing - with the verified primitives `Math.Pow` (`enmath.c:183`) and `Math.EULER` (`enmath.c:11`). Vanilla precedent for the idiom is `Pow(EULER,-mean)` in the Poisson helper (`enmath.c:710`).

dt-invariant tick pattern (cheap, one `Pow` per channel per tick): when tuning loads, precompute per channel `K_PER_SEC = Math.Pow(Math.EULER, -1.0 / TAU_channel)`; per tick compute `decay = Math.Pow(K_PER_SEC, dt)` and `alpha = 1 - decay`. This equals `exp(-dt/TAU)` with no exp call. Never use a per-tick constant (multiply by 0.95 each tick = frame-rate dependence - the real bug in RFFS `FlightSimulation`).

Cross-ref: `## TROUBLESHOOTING` row "Math.Clamp not found" - same assumed-missing/assumed-present Math API family. Origin: LFHeli fase 1, caught by the independent R22 as FAIL R22-001 before coding; shipped in LFHeli (4 K_PER_SEC channels).

## `$profile:` resolves to the exe's -profiles= folder, not always %USERPROFILE% - probe it at runtime (SP-029, added 2026-07-14)

`$profile:` resolves to the folder given by the exe's `-profiles=` (DayZDiag_x64 / DayZServer_x64), NOT always `%USERPROFILE%\Documents\DayZ\...`. Resolution changes with server-vs-client, diag-vs-retail, and the exact `-profiles=` value (relative paths resolve against the launch cwd). Canonical probe from the mod on first boot (mission/init):

    string p = "$profile:dayz_mcp.json"; // or whatever file
    Print("[MOD] profile resolves to: " + p);

Check in the RPT that `p` matches the absolute path where the wrapper (PowerShell/batch) wrote the config. A mismatch explains "config_url_empty" / "JsonFileLoader returned empty" symptoms without touching the read code or rebuilding: the fix is the wrapper's `-profiles=` or an absolute path in the mod, NOT the read logic. Origin: DayZ_MCP step0-rerun 2026-06-07 (GATE=FAIL config_url_empty). Cross-ref LL-113, LL-097 (path is a HINT), LL-101 (proto != runtime).

## Scheduled callbacks: the callback IS the deadline; sleeping entities miss EOnSimulate; one DbgLog marker per fix (SP-060, added 2026-07-14)

Clock race in a scheduled one-shot: a `GetGame().GetCallQueue(...).CallLater(fn, delayMs, false)` whose `fn` RE-CHECKS the deadline with `GetTickTime() >= armTime` can miss by milliseconds right at the due instant (the CallQueue keeps its own clock; `GetTickTime()` can lag in the firing frame) - with a one-shot the action is lost forever. Rule: the callback IS the deadline - do not compare clocks inside it, re-check only state conditions (`armed && !started && state==X`). A path that runs on an awake tick may keep the clock comparison. Evidence: LFHeli c3 (`TrySpikeStart fired state=0` then `skipped`), fixed clockless (`IsArmedNotStarted()`) first try.

Sleeping entities miss `EOnSimulate`: an idle, still CarScript sleeps within a few ticks and anything living inside `EOnSimulate` (countdowns, polls) dies with it. `dBodyActive(this, ActiveState.ALWAYS_ACTIVE)` alone did NOT guarantee the tick here - the robust path for timed logic on a possibly-sleeping entity is the CallQueue (immune to body sleep).

Process pattern: one DbgLog marker per fix. Each in-game-cycle fix adds its own log marker ("keep-awake applied", "TrySpikeStart fired state=X") - without it, "fix not compiled" and "fix insufficient" are indistinguishable and cost a full rebuild+boot cycle. Cross-ref the CallLater 4.5h rule (Timer Rules) and `dayz-mod-workflow` debug hierarchy. Origin: LFHeli batch #1 (2026-07-11), wake-bug cycles c1-c4.

## Enforce has METHOD scope, not block scope - the same local in two `case` blocks = compile FATAL (SP-066, added 2026-07-14)

Enforce treats local variables with METHOD scope, not block scope (like old-JS `var`). Declaring the same variable in two different `case`/blocks of the SAME method = `SCRIPT (E): Multiple declaration of variable 'X'` -> `Can't compile "World" script module!` -> server crash. DayZDiag strict rejects it; retail may tolerate it -> latent bug if only tested on retail (same diag-vs-retail split as SP-047, `ref` on a param). Fix: rename per block (e.g. `cgVel` / `cgVelRec`) or declare once at the top of the method. Origin: LFHeli rework v2 2026-07-14, `LFHeli_Base.c:789` (`vector cgVel` in both the FLIGHT and EMERGENCY_RECOVERY branches of one StepStateMachine); caught by the diag server compile-gate (`Multiple declaration of variable 'cgVel'`).

## Boot-killers that only a symbol index catches (added 2026-08-18)

Five failure modes that a `grep` of the vanilla tree does NOT catch and that only
surface when the script module compiles at boot. Each is verified against the
vanilla source on disk; the `path:line` are under `P:\scripts`.

### Defined is not alive — BI ships deprecated classes inside `/* */`

`modded class X` on a commented-out vanilla class = `Unknown type X` and the
script module dies at boot. A plain text search finds the class and says nothing,
because the corpse is syntactically present.

Canonical case: the WHOLE of
`4_World\Classes\UserActionsComponent\Actions\Continuous\ActionFishing.c:1`
opens with `/*class ActionFishingCB : ActionContinuousBaseCB` and never closes
before `class ActionFishing` — the live replacement is `ActionFishingNew.c` in
the same folder. Anyone modding "the fishing action" by name lands on the dead one.

Rule: before `modded class X`, confirm X is not inside a block comment. Grep for
the declaration AND read the head of the file. A symbol index that tracks
`commented_out` answers this in one query; without one, read the file.

### `TextWidget` has no `GetText()` — and the two live signatures differ

`1_Core\proto\EnWidgets.c:189` `class TextWidget extends Widget` declares
`SetText`, `GetTextSize` (`:210`) and `GetTextProportion` (`:214`), but **no
`GetText`**. Neither do its subclasses `MultilineTextWidget` (`:219`) and
`RichTextWidget` (`:224`). Calling it compiles nothing and reads as a typo.

`GetText` exists in exactly three places, and NOT with one signature:

| class | decl | signature |
|---|---|---|
| `MultilineEditBoxWidget extends TextWidget` (`:313`) | `EnWidgets.c:318` | `proto void GetText(out string text)` |
| `EditBoxWidget extends UIWidget` (`:347`) | `EnWidgets.c:349` | `proto string GetText()` — RETURNS the string |
| `ButtonWidget extends UIWidget` (`:381`) | `EnWidgets.c:389` | `proto void GetText(out string text)` |

So porting a read from an EditBox to a ButtonWidget silently changes the calling
convention. To display text use `TextWidget.SetText`; to read it back the widget
must be one of the three above.

### Overriding a method vanilla only defines under an inactive `#ifdef`

If vanilla declares a method inside `#ifdef PLATFORM_CONSOLE` (or any define not
active in the PC/RELEASE build), overriding it from a mod yields
`no function to override in base class` and the client hangs on the loading screen
— no crash, no useful RPT line.

Verified case: `5_mission\gui\inventorynew\inventory.c:1307` is
`#ifdef PLATFORM_CONSOLE` and `:1308` is
`protected string GetConsoleToolbarText(int mask)`. On a PC build that method does
not exist, so `override string GetConsoleToolbarText(...)` is a loading freeze.

Same family as the `DEVELOPER` vs `DIAG_DEVELOPER` trap in
`references/pitfalls-advanced.md:589`: before overriding, check whether the vanilla
declaration sits under a define, not just whether it exists.

### A method named exactly like a vanilla class resolves to the TYPE

Enforce identifiers are case-sensitive. Declaring a method whose name matches a
vanilla class EXACTLY, then calling it as a discarded statement `Name(args);`,
makes the compiler bind `Name` to the type (a cast/construct) instead of the
method: `Types X and Y are unrelated`.

`FoodStage` is the real collision: `4_world\classes\foodstage\foodstage.c:22`
declares `class FoodStage`, so a helper `void FoodStage(int n)` called as
`FoodStage(3);` fails. Using the result as an expression (`x = FoodStage(3);`,
`FoodStage(3).Foo();`) binds to the method and compiles — it is the bare statement
that breaks. Fix: rename the method (`FoodStageInfo`).

### A new action needs registration, not just a class

`extends ActionBase` alone is dead code: the action never reaches the player.
Registration goes through
`4_world\classes\useractionscomponent\actionconstructor.c:27`
`void RegisterActions(TTypenameArray actions)`, called from `:6`.

Decision split:
- **Modify an existing action's behaviour** -> `modded` the action class. `extends`
  is useless here, because the engine/mission instantiates the vanilla name.
- **Add a NEW action** -> `extends ActionBase` + `modded ActionConstructor` to
  `RegisterActions` + `AddAction` in the item's `SetActions()`.
(hasta 1.29: that triad was the whole contract). (desde 1.30: still required, and incomplete: also register the **replacement** if vanilla dropped the old class — `ActionFillBottleBase` is `[Obsolete]` and is **not** in `RegisterActions`; live class is `ActionObtainLiquidBase`. Info-only actions use `InitInfoData` + `CanBeStarted()==false` (manager will not `ActionStart`). Liquid CCT is `CCTLiquid`. Animation overrides live on `EntityAI.m_EntityActionOverrides`. Details: `references/dayz-1-30-enforce-script.md`.)

Blast radius: `modded` on a `*Base` class applies to EVERY descendant at once.
That is the right tool when a blanket change is the goal, and the wrong one when
a single new item is.

### Two claims from prior art, both FALSIFIED against the vanilla tree (2026-08-18)

Both came from a third-party tool's guide (`ZeripeDaniel/Lake-Dayz-MCP`, GPLv3 —
knowledge only, no code or text adopted). They were carried here flagged as
unverified, and a sweep of the whole vanilla tree killed both. The tree ships and
compiles, so one live counterexample is conclusive.

**C-style casts DO exist and vanilla uses them.**

```c
a = (int)h << 24;                                   // proto.c:312, h is float (:310)
float rand_float = (float)random_int / (float)max_range;     // enmath.c:110
ctx.Write((int)GetIsFrozen());                      // entityai.c:3206
int row= (int)Math.Floor( x / ITEMS_IN_ROW );       // vicinityslotscontainer.c:267
```

`Math.Floor` returns **float** (`enmath.c:427`), so it is not itself the
conversion — it is usually assigned to an `int` or wrapped in a cast. `.ToInt()`
is a member of `class string` (`enstring.c:20`), i.e. string→int, **not**
float→int. `class float` (`enconvert.c:109-116`) has only `ToString`.

**`string + bool` compiles.** Vanilla concatenates bool-returning calls into debug
strings outside any `#ifdef`:

```c
text += "Disabled: " + GetIsSimulationDisabled() + "\n";   // entityai.c:3300
```

with `proto native bool GetIsSimulationDisabled();` at `entity.c:6`. If that did
not compile, the Game module would not load. `bool.ToString()` exists too
(`enconvert.c:1-8`, returns `"true"`/`"false"`) but it is an alternative, not a
requirement. There is no `BoolToString` helper anywhere in the tree.

Consequence: **both rules were removed from our own linter** and are quarantined
with the evidence in their module headers. `ES-C-STYLE-CAST` produced **73
findings over the 2805-file vanilla tree** — every one a false positive by
construction. `ES-STRING-PLUS-BOOL` measured zero, because its scope was the
literal form (`"x" + true`) and vanilla never writes it; the rule went anyway,
since a rule whose stated rationale is false teaches the falsehood.

Still open, and only a compile settles it: what `"x" + someBool` actually prints
(`"true"`/`"false"` or `"1"`/`"0"`), whether the literal form `"x" + true`
compiles (0 usages in vanilla), and whether `(int)(-1.7)` truncates toward zero
or toward −∞.

## Rules promoted from lessons corpus (added 2026-07-27)

Promoted from `AI/20_Knowledge/lessons-learned.md` so they arrive via trigger instead
of relying on someone remembering to search for them. Each rule cites its origin `LL-NNN`;
the full entry (symptom, origin, evidence) lives there. Do not remove citation: the index
`lessons-index.md` detects promotion by searching for that reference inside skills.

- **LL-101** — Treat presence of a `proto native` symbol as proof of signature, not of functioning. For capture, rendering, hardware, or I/O APIs, consult tracker/prior art and run a probe verifying real artifact before basing design on them.
- **LL-141** — Before varying engine API formats, reproduce exact vanilla call-site. If it also fails, stop syntax adjustment and isolate execution context: server/client, headless/GUI, build, and defines.
- **LL-016** — Validate on server `sender`, its identity, and ID equality with target `PlayerBase`; additionally apply rate-limit per player. Reject by default even if payload does not contain sensitive data.
- **LL-186** — Do not initialize opaque Enfusion handles with literals (`FileHandle handle = 0`). Declare them uninitialized, assign API return, and apply guard according to documented value of that API.


## Three ways to break the compiler that do not produce a readable error (added 2026-08-31)

All three cost one diag server run each, and neither can be guessed by reading vanilla:
the compiler points to the wrong line or invents a missing `;`.

**1. String concatenation CANNOT be split across multiple lines.** The compiler closes the
statement at the line break, so this does not compile:

```c
return "type=" + top.GetType()
    + " wet=" + top.GetWet().ToString();      // Missing ';' at the end of line
```

The error appears on **every** continuation line (`Missing ';' at the end of line` ×N plus a
`Syntax error`), which suggests an issue with quotes or parentheses. Accumulate in a
variable, one statement per line:

```c
string desc = "type=" + top.GetType();
desc = desc + " wet=" + top.GetWet().ToString();
```

**2. `out` is a reserved keyword** (the `out` parameters, e.g.
`GetPlayers(out array<Man> players)` in `P:/scripts/3_game/global/game.c:945`). Using it as a local
variable name yields **`Broken expression (missing ';'?)`**, which does not mention the identifier or
suggest that the name is the problem.

**3. `Print(...)` at file level is not valid Enforce** — `Syntax error` and
`Can't compile "<Módulo>" script module!`. It matters more than it seems: **`CfgConvert -test`
accepts `config.cpp` and DOES NOT compile Enforce**, so a probe lab can pass all
its offline verifications and never have compiled at all. Measured on 2026-08-31 on a define-lab
whose three probes had this defect: offline gates were green and no probe had
ever reached the compiler.

**Takeaway rule from here**: the only gate that validates Enforce is **booting a module**. A
green `CfgConvert -test`, a custom linter, or an anchor grep prove form, not compilation.

### And the non-compiler one: the path with backslash that arrives empty

`SetObjectMaterial(idx, "dz\\data\\data\\mirror.rvmat")` written from a bash heredoc arrives in the
file with **a single** slash. Enforce discards escape sequences it does not recognize, so the engine
received `dzdatadatamirror.rvmat` — **the call executed, the log said yes, and it rendered nothing**.
Silent green failure mode; the entire run was useless.

Write those literals composing the backslash in Python (`chr(92)`) and verify with `repr()`. And if
the value is consumed by the engine, **check in its log that it arrived intact** before trusting the
run: here the log itself printed the received path, and there it could be seen without backslashes.

The same single-backslash trap repeats at mod scale, and script path literals belong in the audit: [EXACT] vanilla script literals write texture paths escaped and without a leading backslash (`"dz\\gear\\navigation\\data\\GPS_%1_ca.paa"`, `scripts/4_world/entities/itembase/gear/navigation/gpsreceiver.c:4`) (DayZ 1.30.164014 Exp); one mod shipped 64 `"\ModName\data\....rvmat"` literals with SINGLE backslashes in the source across 24 `.c` files — all of them its LEDs (measured, LFPowerGrid). [DESIGN] Recipe: grep the mod's `.c` files for string literals that carry a lone backslash inside a path, and print in the log the path the engine actually receives.

## DayZ 1.30

Bodies, `[EXACT]` blocks, and the full migration list: `references/dayz-1-30-enforce-script.md`.

**What changes.** CE tick is `OnCEIterate(float currentTime, float elapsedTime)` (`OnCEUpdate` `[Obsolete]`). Inventory net path is `ValidateInventoryCommandServer` + `ExecuteInventoryCommandServer/Client/Remote` (retail does not call `ProcessInputData`) plus `INPUT_UDT_INVENTORY_CHECK` / `OnInventoryCheck`. `TakeEntityToCargo*` / `TakeEntityAsAttachment*` are `[Obsolete]` → Target* variants. Hand guards no longer auto-pass `m_IsJuncture`; `HandGuardIsNotSurrendered` blocks surrendered players. `ItemBaseType` caches `headSelectionsToHide`, `varWetMax`, `GUIInventoryAttachmentsProps` groups. Actions: `CanBeStarted` / `SortActions` / `IsTargetInfoAction`; `ActionFillBottleBase` → `ActionObtainLiquidBase` + `CCTLiquid`; `EntityAI.OverrideActionAnimation`. Engine: `World.GetThirdPersonViewMode()`, `Weather.GetNoiseReductionByWeatherEx`, `array.Slice`, `EnumFlagsToString`, `DoOnce`, `DayZPlayer.IsFirstRenderFrame`, `Entity.DisableSimulation`; `vector.Cross`, a script method in 1.30.164014 Exp and 1.30.164078, is gone in 1.30.164200 (inline its body). `GAME_STORAGE_VERSION = 144`.

**What breaks.** A 1.29 `override OnCEUpdate`, `modded ProcessInputData`, `AddAction(ActionFillBottleBase)`, `ItemBase.m_ItemActionOverrides`, hardcoded `UA_AM_*` ints, or `Is3rdPersonDisabled()` as a bool. Recipe replace no longer overwrites result health. Fill/drink CCT copied from `CCTWaterSurfaceEx` misses vanilla liquid.

**Checklist.** `OnCEIterate` + `super`. Split inventory Validate/Execute*. Target* takes. `ActionObtainLiquidBase`. `OverrideActionAnimation` on the entity. `CanBeStarted` for info actions. `CCTLiquid` + `GetPlayerHeadPosition`. `ThirdPersonMode.ENABLED`. Storage `144`. Never hardcode `UA_AM_*`. Do not treat `GetNoiseReductionByWeatherEx` as the AI damper (native AIParams; Ex is kept for HUD).

## A newline terminates the statement ALSO in a condition (SP-386, added 2026-09-10)

Extension of **Three ways to break the compiler** (same file). Its item 1 already states
that the compiler closes the statement at a newline, but illustrates it **only** with
string concatenation. The rule belongs to the PARSER, not to the `+` operator, and whoever searches for
the symptom under `if` does not find it where it is filed.

Measured on 2026-09-10 on `LFHeli_Base.c`: a condition split across two lines

```c
if (m_RestProbeArmed && startVel.Length() < REST_PROBE_SPEED_MPS
    && m_RestProbeLines < REST_PROBE_MAX_LINES)
```

yields `Expected ')', not a 'REST_PROBE_SPEED_MPS'` plus `Missing ';' at the end of line`, and
behind it `Invalid statement ')'`, `Unexpected scope`, and `Syntax error` on the following
lines. The error points to a parenthesis and the defect is the newline.

**Cheap and decisive signal before writing:** count the multiline conditions that already
exist in the file. In this one there were **0 out of ~4,700 lines** — all on a single line,
including those with six clauses. That uniformity was not style, it was the parser. When an
entire file avoids a convenient construct, the default explanation is that it does not compile.

### A fourth false gate: "Build Successful" from AddonBuilder

The section already warns that `CfgConvert -test`, a custom linter, or an anchor grep
prove form and not compilation. Missing is the one that sits **inside the build pipeline**, which is
the most deceitful: AddonBuilder **packs**, it does not compile Enforce. In that very run:

| gate | verdict | what it proves |
|---|---|---|
| addon offline linter | `WARN=6 ERROR=0`, identical to base | form |
| AddonBuilder | `exit=0`, `Build Successful` | that the PBO was packed |
| PBO content gate | new string is inside | that text traveled |
| **server startup** | **`Can't compile "World" script module!`** | **compilation** |

The first three green and the module uncompiled. It costs the entire boot of a batch:
here, a server and a shared box that other sessions were waiting for.

**Operational corollary:** when the box is a queued resource, server startup is not
just the gate, it is the CHEAPEST gate that exists — it fails in ~20 s. Spending 20 s to boot
before queueing a 30 min batch is not caution, it is arithmetic.


## Moving a body between modules: field visibility moves with it (LL-521, added 2026-09-26)

[EXACT] Enforce `protected` reaches only the declaring class and its descendants. A body moved into `5_Mission` (facade + impl split) reaches device state through parameters (`dev.m_Field`), and that compiles only if the field is PUBLIC — the impl class is not a descendant of the state owner. Measured: a tree with linter 48 warnings / 0 errors and a passing isolated binarize still killed the first server boot with `Variable 'm_DeviceId' is protected` → `Can't compile "Mission" script module!`; the fields were public on the branch where the bodies were written, and that visibility change did not travel with the bodies (measured in game, LFPowerGrid, DayZDiag).

[DESIGN] In a cross-module body move, the move list includes the visibility of every field the body touches, not only the helpers it calls; resolve the type of every variable and require public before declaring the tree good. The gate is the ENGINE, not the linter: on 2026-09-26 the offline linter run in that project returned the identical verdict on the broken and the fixed tree, and cross-review missed it because its rounds read the branch where the field WAS public. The Pack's validator has a tree-level check for this pattern, `ES-PROTECTED-CROSS-MODULE` (`tools/dayz-script-validator/README.md`); run it, and still boot the server before declaring a cross-module move good — whether that check catches a receiver reached through a parameter, as here, was not measured.

## On Linux

Everything above is the Windows workflow and stays valid there. On Linux, the Proton setup, the measured tool matrix and the pitfalls are in [`_shared/linux-proton.md`](../_shared/linux-proton.md); this section only says what changes for this skill.

- Vanilla scripts (`P:\scripts\…`): use `dayzmake unpack` with dayzmake >= `v3.1.0` (entry-name containment since `v2.0.0`, commit `f31056ae`, `safe_relative_path`/`crosses_symlink`, whereas `v1.0.0` `src/pbo.rs:724,731-733` has none; dayzmake 3.x fixes a lot of security and file-handling issues of the earlier releases, see `dayz-pbo-reverse-engineering`, "On Linux") on the installed script PBOs, preserving their prefix paths, and cite the extracted file plus the game build. `dayzmake extract --derapify --only '*.c' --only 'config.*' <install> <dir>` writes every script and derapified config by prefix, with `pbo-map.tsv` (a few seconds); `dayzmake api class|find|chain|sub|enum|src|grep|config NAME` queries the declarations, script bodies and config classes straight from the PBOs (dayzmake >= `v3.1.0`; both hold Bohemia's code, so they stay local, never shipped). Online, https://diff.yadz.app/api/classes/<Name>.json gives one class of the latest build as JSON (`base`, `bases` with the define a base depends on, `methods`, `members`, file and line; `api/enums/<Name>.json`, `api/globals.json`; `api.json` is only a name index), per bzed's 2026-10-18 check against site build 1.30.164078 (`bzed/dayz-dev-plugin@6112ac5` `scripting/api-lookup.md:113-131`).
- Script logs: native server → its `-profiles` directory; Proton client → `<prefix>/pfx/drive_c/users/steamuser/AppData/Local/DayZ` (or the `-profiles=` directory).
- The native Linux server defines `PLATFORM_LINUX` and also `SERVER_FOR_WINDOWS` (observed); DayZDiag and the client under Proton define `PLATFORM_WINDOWS`. Do not use either define to mean "Windows host".

## Building, testing and publishing the mod

When this work has to end in a mod that builds, loads and ships (`config.cpp`/`CfgMods`, `requiredAddons`, the PBO and its signature, a boot on a local server, the Workshop), follow the loop and the rules every mod task needs in [`dayz-mod-dev`](../dayz-mod-dev/SKILL.md), the Pack's entry point for mod development.
