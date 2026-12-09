# Advanced Pitfalls & Debugging

## Compiler Bugs & Quirks

### 1. `int.MIN` Comparison Bug

```
// BROKEN — Enforce Script bug
1 < int.MIN;       // returns TRUE (should be false)
1 < -2147483647;   // also returns TRUE

// The root cause: integer overflow in the comparison logic
// Workaround: avoid comparing against int.MIN directly
```

### 2. Negation of Array Element Doesn't Compile

```
// BROKEN — doesn't compile
if (!list[1])  // compile error

// CORRECT
if (list[1] == 0)  // compiles fine
```

### 3. switch/default Return Bug

```
// BROKEN — compiler claims "not all paths return a value"
string Test(string what)
{
    switch (what)
    {
        case "A":
        case "B":
            return "X";
        default:
            return "Y";
    }
    // Compiler insists there's a missing return even though
    // default catches everything
}

// WORKAROUND — move last return out of switch
string Test(string what)
{
    switch (what)
    {
        case "A":
        case "B":
            return "X";
    }
    return "Y";  // default case, outside switch
}
```

### 4. Compile Errors Show Wrong File/Line

When a class referenced in code doesn't exist (e.g., missing addon), the
compiler shows the **last successfully parsed file at EOF**, not the file
with the actual error. This is extremely misleading.

**Debugging strategy**: If you get a compile error in a file that looks
correct, check if any class it references requires an addon that isn't loaded.

### 5. An #ifdef Block Holding Only a Comment Compiles (no segfault measured)

[EXACT][CLAIM-ENFORCE-EMPTY-IFDEF-COMMENT-130] This entry used to say that an empty `#ifdef` block, comments or not, causes a segfault. Measured on DayZDiag 1.30.164289 (2026-11-09), in a mod's `4_World` scripts: a block holding only a comment compiled and ran on server and client, at file scope, in a class body and in a method body, each with `DIAG_DEVELOPER` (which DayZDiag defines on both peers) and with a macro nobody defines; the method's marker was printed and neither process hung (pipeline inbox dada). Vanilla 1.30 ships such a block at `4_world/classes/environment/environment.c:1-3`.

```
// Compiled and ran on DayZDiag 1.30.164289, server and client
#ifdef DIAG_DEVELOPER
// only a comment
#endif
```

Not measured: a block with nothing at all inside, a retail build, DayZ 1.29. `dayz-script-validator` still reports such a block, as a WARN (`ES-EMPTY-IFDEF`); remove the block if it holds no code.

### **`Expected ',' or ')', not a '0'`** + cascade (`Unexpected scope`, `Syntax error`) on a signature line (SP-364)

- The lexer splits an identifier that STARTS with a reserved keyword followed by a digit: `out vector out0` is tokenized as keyword `out` + type `vector` + keyword `out` + literal `0`, so the parser sees a stray `'0'` that "does not exist" on the line at first glance. Same family as SP-073 (keyword-as-name) but the trigger is keyword+digit, not keyword alone. Affected prefixes: `out`, `ref`, `new`, `auto`, `inout`. Vanilla contains zero `out<digit>` identifiers (full grep of `P:\scripts`)
- Rename to a non-keyword prefix: `dst0`, `res0`, `val0`, etc. Diag: if the error names a digit token (`'0'`, `'1'`, …) you cannot find on the line, suspect a parameter or variable whose name starts with a reserved keyword. [VERIFIED LF-COM S2b 2026-08-07, run `02d2ee1a` fail 284/285/288; fix `out0..out3`→`dst0..dst3` compiles clean run 3]

### **`Unknown operator '%'`**: `%` in an expression with a float literal (pipeline inbox d35a)

[EXACT][CLAIM-ENFORCE-MODULO-FLOAT-LITERAL-130] On DayZDiag 1.30.164289 (2026-11-09), in a mod's `4_World` script, `float x = (cell % 103) * 150 + 150 * 0.5;` and `float x = (cell % SIDE) * STEP + STEP * 0.5;` (`static const float STEP`, `static const int SIDE`) each stopped the World module with `Unknown operator '%'` at its own line, then `Can't compile "World" script module!`. With the `%` in an `int` local first, `int col = cell % SIDE; float x = col * STEP; x = x + STEP * 0.5;` compiled and ran. Both failing lines hold the literal `0.5`, so whether a `static const float` with no literal beside it fails is not isolated. The ticket that reported the second expression saw `Unknown operator ''` instead, in a mission's `init.c`, which was not measured again. `SKILL.md` item 13 gives the rule; `dayz-script-validator` reports it as `ES-MODULO-FLOAT-CONTEXT`.

### Six recurring compile-fail families (SP-208, added 2026-08-31)

1. **Opaque file handles are not integers.** `FileHandle` and `FindFileHandle` are `int[]` aliases (`1_core\proto\ensystem.c:390,503`). Declare the proper type without `= 0`; test `if (!handle)` and track open state separately. The directory API is `FindFile(pattern, out name, out attr, flags)`, `FindNextFile(handle, out name, out attr)`, then `CloseFindFile(handle)` (`:520-522`). `OpenFile` returns `FileHandle` (`:417`); `ReadFile(FileHandle, void, int)` (`:425`) is not a whole-file-by-path helper. Read text with `OpenFile(READ)` + repeated `FGets` + `CloseFile` (`5_mission\gui\controlsxbox.c:297-305`).
2. **`ScriptRPC` has no `WriteString`.** The class adds only `Reset` and `Send` to `ParamsWriteContext` (`3_game\gameplay.c:104-118`); that context is a `Serializer`, whose payload API is generic `Write` / `Read` (`1_core\proto\serializer.c:57-58`). A class member that keeps the RPC object needs a strong `ref`.
3. **`string.Replace` mutates and returns an `int`** (`1_core\proto\enstring.c:156`). Chaining `.Replace().Replace()` tries to call `Replace` on that integer. Copy to a local, call `Replace` once per step, then return the local.
4. **Long formulas have a compiler limit.** [EXACT][CLAIM-ENFORCE-FORMULA-TERMS-130] On DayZDiag 1.30.164289, one statement on one line that alternates string literals with an `int` and a float's `ToString()` (`string s = "a" + i0 + " b" + f0.ToString() + …`) compiled with 17 terms and failed with 18 and with 20: `Formula too complex` on its line, then `Incompatible parameter 'i0'`, then `Can't compile "World" script module!` (pipeline inbox 7b9e/7ce1). Other operand types and a statement over several lines are not measured; a JSON-style expression with roughly 30 operands also failed in the LF-COM compile gate. Build it incrementally (`result = result + part;`). `dayz-script-validator` warns on a statement that holds a string literal and joins 18 or more terms with `+` (`ES-FORMULA-TOO-COMPLEX`).
5. **Locals have method scope, not block scope.** Reusing one local name in sibling `if` or `switch` branches produces `Multiple declaration`; rename per branch or hoist once. Separate `#ifdef` / `#else` compile views may reuse a name because only one view exists at a time.
6. **Brace-only balance is incomplete.** `Unmatched brackets detected!` can come from parentheses or square brackets. An offline checker must balance `()`, `[]`, and `{}` after stripping strings and comments, per file. It cannot replace the game compile gate; preprocessor views, encoding failures, and these API contracts remain outside that check.

The compiler can stop after the first family and expose the next one only after a rebuild. Fix and re-run every required game compile view until all layers are clean.

### Generated tables: chunk the literals, join, then split

[source_verified] A generator that emits thousands of records must not build one expression — that is family 4
above, reached at machine speed. Emit a class with a `static void Fill(array<string> dst)` whose body is N
`dst.Insert("...")` calls of a fixed width, and let the consumer concatenate every chunk and only then split. The
mod's PDA map data does exactly that: 19 chunks of 3000 characters in one file (the last one 2236, 56 236
characters in total), joined into a single string and split twice — first on `;` into records, then on ` ` into
fields (Moon: moongear/scripts/5_Mission/moongear_mapbuildings_data.c:1-6,
moongear/scripts/5_Mission/moongear_pda.c:239-246). Join **before** splitting: the 3000-character cut lands
mid-number, so a chunk is not a record and only the concatenation is. 3000 is the width this generator uses — the
author's working limit, not a documented maximum, and nothing here shows where the compiler's limit actually is.

---

## Runtime Crashes (Segfaults)

### 6. Compound Expression Assigned to Array Element

```
// SEGFAULT
m_IsInside[index] = vector.DistanceSq(a, b) <= distSq;

// CORRECT — split into two statements
bool isInside = vector.DistanceSq(a, b) <= distSq;
m_IsInside[index] = isInside;
```

**Rule**: Never assign the result of a compound expression (comparison,
arithmetic, function call chain) directly to an array element. Always
use an intermediate local variable.

### 7. NormalMapMacro Shader on Dedicated Server

Using `NormalMapMacro` shader in .rvmat files causes dedicated server crash
at model load time. The shader references client-only rendering paths.

```
// CRASH on dedicated server
Stage3
{
    texture = "...nohq.paa";
    uvSource = "tex";
    class uvTransform { ... };
    shader = NormalMapMacro;  // CRASH
}

// CORRECT — use Super shader with 7 stages for all rvmats
shader = Super;
```

### 8. ProjectionBasedOnParent Creates Real Entities

If a kit/hologram uses `ProjectionBasedOnParent`, the engine creates an
actual entity during placement preview. Without overriding `PlaceEntity()`,
ghost entities accumulate.

```
// REQUIRED override in Hologram
override EntityAI PlaceEntity(EntityAI newEntity)
{
    // Prevent ghost spawn by returning the projected entity
    return newEntity;
}
```

### 9. map<Widget, T> Runtime Crash

```
// COMPILES but CRASHES at runtime
ref map<Widget, int> m_Map;  // Widget is not a valid key type

// Use parallel arrays instead
ref array<Widget> m_Keys;
ref array<int> m_Values;
```

### 10. ScriptView Constructor from RPC Context

```
// CRASH — new ScriptView() calls CreateWidgets() internally
// CreateWidgets() fails in RPC context (no workspace available)
void OnRPC(...)
{
    LFPG_SorterView view = new LFPG_SorterView();  // CRASH
}

// CORRECT — pre-create in MissionInit, show/hide later
class MissionGameplay
{
    ref LFPG_SorterView m_SorterView;

    override void OnInit()
    {
        m_SorterView = new LFPG_SorterView();  // safe here
    }
}
```

---

## Operator Precedence Trap

Enforce Script follows C/C++ precedence where bitwise operators have
LOWER priority than comparison operators:

```
// WRONG — interpreted as a & (b == b) = a & true = a & 1
int result = a & b == b;

// CORRECT — explicit parentheses
int result2 = (a & b) == b;
```

This catches developers coming from Python where bitwise ops have higher
precedence than comparisons.

---

## modded class Rules

`modded class` extends vanilla or other mod classes without inheritance:

```
modded class PlayerBase
{
    override void OnConnect()
    {
        super.OnConnect();
        // Custom code
    }

    // Can ADD new methods
    void MyCustomMethod()
    {
    }
}
```

**CRITICAL RULES:**
1. `modded class` **CANNOT add new member variables** — only methods/overrides
2. Two `modded class` declarations for the same class CAN coexist in different files
3. Call `super.MethodName()` in overrides to preserve vanilla behavior
4. Only ONE `modded class Hologram` can exist across ALL files — multiple declarations conflict

    - **`modded class MissionServer` — `OnGameplayDataHandlerLoad` has a vanilla implementation.** It sets `m_RespawnMode`, the debug monitor, and calls `InitialiseWorldData()` (`5_mission\mission\missionserver.c:161-167`). A `modded` override that omits `super` silently breaks world data. The same applies to `OnClientPrepareEvent`, which decides `useDB` from `GetHive()` (`missionserver.c:469-483`): without `super`, character loading breaks.
    - **CE-safe spawn timing is `GlobalsInit()`, not `OnGameplayDataHandlerLoad`.** The vanilla spawn and the comment *«CE being initialized before spawning them»* live inside `GlobalsInit()` (`3_game\dayzgame.c:1160`, opens with `if (GetCEApi())`, spawn at `:1173-1174`), queued separately at `:1096`. The Mission hook runs much earlier: `MissionServer.OnInit` calls `CfgGameplayHandler.LoadData()` at `missionserver.c:88` (`OnInit` from `:85`, carriers at `:91`). Citing `dayzgame.c:1173-1174` to justify a spawn in `OnGameplayDataHandlerLoad` is a misattributed citation. The derived rule is not "always spawn late" — vanilla spawns Underground carriers in `OnInit` (`missionserver.c:91`) because they do not touch the CE. Spawn where vanilla spawns the family you are creating: items / `ItemBase` with CE lifetime go through the ObjectSpawner route.

### One class declared in several files: each member survives once

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

[source_verified] Declaring `modded class ActionDigWorms` in three files of the same `4_World` module compiles
(rule 2 above), but two of the three define `GetText()` and two define `ActionCondition()`, and the bodies
disagree: one `ActionCondition` calls `super` and then adds a surface gate, the other replaces vanilla's without
`super`, so the fertile-surface gate vanilla applies is gone — vanilla's body is
`IsTargetFertile(target) && IsPlayerOnGround(player)`
(`4_world/classes/useractionscomponent/actions/continuous/actiondigworms.c:43-49`), and the mod's replacement
checks the player's own surface for `moon_regolith` instead. Which body ends up in the class is not visible from
any single file, so treat a member defined twice across files as a defect: one definition per member, and anything
else in a method of your own name (Moon: core/scripts/4_World/actions/action_dig.c:1-15,
core/scripts/4_World/actions/actiondigworms.c:1-7, core/scripts/4_World/actions/actiondigregolith.c:1-24).
Rule 4 above also says only one `modded class` may exist across all files; this mod ships with three, so that rule
reads as advice, not as something the compiler enforces.

### Lifetime of a manager owned by `MissionServer` / `MissionGameplay`

[source_verified] Hold the manager in a `ref` member, build it in the mission constructor, and release it in **both**
the destructor and `OnMissionFinish()`, through one cleanup that nulls the pointer after `delete` so the second
call is a no-op (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:3821-3856,
moonmisc/scripts/5_Mission/MoonAreas/MissionGameplay.c:1-43). The manager itself subscribes to
`DayZGame.Event_OnRPC` in its constructor and removes the same handler in its destructor, which keeps Insert and
Remove symmetric: no delegate is left pointing at a freed object, and a mission that is torn down and rebuilt does
not end up with two handlers (same PBO, moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:10-29,
moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:456-464).

One thing in that code should not be copied blind: its `void MissionServer()` never calls `super`. Vanilla's
mission constructors read as empty in 1.30, so the omission happens to be harmless — that is a hypothesis from
reading vanilla, not a measured result; confirm it before relying on it.

### A variable named like a type (`map`) fails the whole module (SP-317)

Declaring a variable whose name is already a type name does not compile:
`Widget map = root.FindAnyWidget("mapWidget")` fails with
`Variable name 'map' already used as type name` and the whole module dies
(`Can't compile "Mission" script module!`). The compiler also reports decoys
on later lines (`Trying to modify write protected variable '(null)'`,
`Undefined function 'map.GetFlags'`): the root cause is always the FIRST
line of the block; the rest is noise. Same risk with any type name
(`set`, `array`, `vector`, `string`, `Class`). Indirect symptom: the client
boots, never enters, and dies on its own; the server writes it clearly in
`script_*.log`, the client does not. Origin: LFVehicleUI
`scripts\5_Mission\LFVehicleUI\lfvui_spike.c:155` (2026-08-22). That probe
would never have compiled even if packed.

### Detecting Other Mods

```
// Compile-time detection (addon loaded)
#ifdef EXPANSION
// Expansion code here
#endif

// Runtime detection (config exists)
string cfgCheck = "CfgPatches ExpansionHardline";
bool hasHardline = GetGame().ConfigIsExisting(cfgCheck);
```

### Switching a vanilla subsystem off with an empty override

[source_verified] Four one-liners from the mod, each an override whose body does nothing or returns a constant,
which is the cheapest way to disable a subsystem without touching config or unregistering anything:

- an empty `SetDecayEffects(int effect = -1)` on `PlayerBase`: the fly/stink particle and its loop are never built,
  while the decay clock itself keeps running — it is `CorpseData`, which the mission advances and pushes into
  `m_CorpseState` (`4_world/classes/corpsedata.c:103`, `5_mission/mission/missionserver.c:840`)
  (Moon: core/scripts/4_World/corpse_noflies.c:1-4);
- an empty `OnMovedInsideCargo(EntityAI container)` on a `GPSReceiver` subclass: the auto-switch-off that
  `ComponentEnergyManager.HandleMoveInsideCargo` does for items configured with `autoSwitchOffWhenInCargo` never
  runs, so the device keeps whatever on/off state it had when it is put back into a container
  (`3_game/tools/component/componentenergymanager.c:715-724`)
  (Moon: core/scripts/4_World/entities/itembase/moongps.c:1-6);
- `DrowningMdfr.ActivateCondition` returning `false` and `DeactivateCondition` returning `true`: the drowning
  modifier never starts, water or not (Moon: core/scripts/4_World/entities/player/moondrowning.c:1-12);
- `CanSpawnBreathVaporEffect()` returning `false` together with an empty `SpawnBreathVaporEffect()`
  (Moon: core/scripts/4_World/entities/player/lifesupport.c:3-10).

The first three are global — `modded` overrides of vanilla classes, so they reach every player on any server that
loads the mod; the GPS one only reaches the mod's own item. That is acceptable only in a total conversion that also
ships its own world; in a mod added to Chernarus the same overrides remove flies, drowning or breath vapour for
everyone.

### Deleting a vanilla action without touching config

[source_verified] `modded class ActionWetClothingInHandsWater` with an `ActionCondition(player, target, item)` that
returns `false` removes the action as effectively as unregistering it, with nothing to keep in sync and no config
edit; three such classes cover the whole 1.30 wet-clothing set (Moon: moongear/scripts/4_World/moongear_habonly.c:273-297). The Pack documents what those actions require
(`dayz-clothing/references/dayz-1-30-clothing.md:425-427`); this is the switch that turns them off on a map with no
liquid sources at all. The parameter list has to match vanilla's — same names, same types (rule 24 in `SKILL.md`) —
or the override does not take.

### Inheriting a vanilla item for its recipe, then pruning the rest

[source_verified] A class can inherit a vanilla item only for the crafting system: `moon_fieldautoclave extends
DisinfectantAlcohol` gets the `DisinfectItem` recipe and its cost (10 % of quantity per use, ten charges) for free,
and its own `SetActions()` calls `super` and then removes what else the tincture offers — `ActionDisinfectTarget`,
`ActionDisinfectSelf`, `ActionFillGeneratorTank`, `ActionWashHandsItemContinuous` (Moon: moongear/scripts/4_World/moongear_fieldautoclave.c:5-16). The other half is on the recipes that *consume* the
alcohol: `modded` overrides of `PurifyWater`, `ChelateWater`, `FuelChainsaw` and `ExtinguishTorch` return false from
`CanDo` when `ingredients[1]` is the autoclave, and otherwise delegate to `super` (same file, :23-62). Two layers,
because an item owns its actions but not the recipes other items offer.

### Extending another mod's action with a fallback branch

[source_verified] Ask `super` first and add your case only when it refuses. `ActionRefillOxygen` is modded so that a
failed `super.ActionCondition` still accepts the refill when the item is an `o2_cart` with quantity, no oxygen
station is within 2 m, and the pack in the back slot is one of the mod's own bag types below its maximum
(Moon: moongear/scripts/4_World/moongear_lifesupport.c:14-30). `OnExecuteServer` then moves
`min(needed, canister quantity)` itself, and calls `super.OnExecuteServer` for every setup it did not claim
(same file, :32-53). This is how a new item joins a system owned by vanilla or another mod without copying its
class or asking for a change.

### Adding a type to another PBO's protected list

[source_verified] When the owner exposes the list through a protected virtual it calls, override that virtual, call
`super`, and guard each insert with `Find(...) == -1` so a second addon adding the same string cannot duplicate it
(Moon: moongear/scripts/5_Mission/moongear_hud.c:1-13). Here the owner is the mod's own `core2` PBO, which fills the
list with `"bag_emsp"` and calls `MoonEnsureBagTypes()` from the HUD update
(Moon: core2/scripts/5_Mission/MoonOxygenHud.c:41-47, :222); the same shape works for another author's mod. No
access to the other side's data and no config: you extend the list at the point the owner already consults. The
requirement is that the method really is a hook — a virtual the owner calls — not merely a protected method; check
the declaration and a call site first (`dayzmake api chain` / `dayzmake api src`).

### Scaling a light's brightness: override both setters, then re-implement `FadeIn`

[source_verified] Scaling `SetBrightnessTo(v)` and `FadeBrightnessTo(v, t)` covers every path, because the light's
own constructors, its battery dimming and `SetIntensity` all end in one of the two (Moon: moonsdc/scripts/4_World/MoonFlashlights.c:1-28, applied to `FlashlightLight`, `HeadtorchLight` and
`UniversallightLight` at 30 % brightness). The trap is `FadeIn`: it feeds the *current* `m_Brightness` back into
`FadeBrightnessTo`, which the override has already scaled, so the value is scaled twice and the torch dips; the mod
re-implements it as `super.SetBrightnessTo(0)` followed by `super.FadeBrightnessTo(saved, t)` (:22-27). When you
scale inside a setter, audit every other method of the class that calls that setter internally.

### One item, two repairs: bleeding and a structural hole in one action

[source_verified] `ActionSealSuitBreach.ActionCondition` accepts when the player is bleeding **or** the worn suit
reports a puncture, and refuses the other case on purpose: a leak that comes from a badly damaged suit cannot be
taped (Moon: moongear/scripts/4_World/moongear_suitbreach.c:191-200). `OnFinishProgressServer` then removes the
strongest bleeding source with `RemoveMostSignificantBleedingSourceEx(tape)` and calls `RepairSuitBreach()`, setting
a `used` flag when the player was bleeding (that call returns nothing, so being bleeding counts as done) or when the
repair returned `true`; only then does it spend the tape, with `AddQuantity(-1, true)` or `Delete()`
(same file, :202-224). The flag is what lets one tape close both conditions behind a single progress bar,
and it also means a hit that repaired nothing costs nothing: repair everything the action can satisfy, then charge
once.

---

## Variable Scoping Traps

### Sibling Scope Re-declaration

```
// COMPILE ERROR — same name in sibling scopes
if (condition)
{
    int x = 5;
}
else
{
    int x = 10;  // ERROR: multiple declaration
}

// CORRECT — hoist before conditional
int x;
if (condition)
{
    x = 5;
}
else
{
    x = 10;
}
```

### Nested Scope Re-declaration

```
// COMPILE ERROR — nested scope shadows outer
int i = 5;
for (int i = 0; i < 12; i = i + 1)  // ERROR
{
}

// CORRECT — different name or hoist
int i = 5;
int j;
for (j = 0; j < 12; j = j + 1)
{
}
```

---

## Debugging Tools

### Print / PrintFormat

```
// Basic print
Print("Hello");
Print(myInt);
Print(myVector);

// Formatted print (format string with %1, %2, etc.)
PrintFormat("Device %1 at pos %2 has load %3", typeName, pos.ToString(), load.ToString());
```

### Error / ErrorEx

```
// Log as error (shows in script errors)
Error("Something failed");

// ErrorEx with detail
ErrorEx("Failed to load config", ErrorExSeverity.WARNING);
```

### Script Console

In Workbench or with admin tools, the script console can execute
Enforce Script at runtime — useful for testing snippets:
```
Print(GetGame().GetTime());
```

### RPT Log Analysis

Common log patterns and what they mean:

| Log Pattern | Meaning |
|---|---|
| `SCRIPT (E): ...` | Script error (non-fatal, usually null reference) |
| `Segmentation fault` | Fatal crash — array bounds, dead pointer, shader |
| `Illegal write at ...` | Heap corruption — usually from timer/alloc fragmentation |
| `Multiple declaration of 'X'` | Variable declared in sibling scopes |
| `'X' not found` | Class/method doesn't exist — missing addon or typo |
| `Scripted variables corrupted upon "X"` | OnStoreLoad order mismatch |
| `Cannot create object of type 'X'` | Class not in config.cpp or wrong parent |

---

## String & Number Gotchas

### String Parameters — Always Local Variable

```
// CRASH or compile error — string literal as parameter
widget.FindAnyWidget("MyWidget");  // May cause issues

// CORRECT — assign to local first
string wName = "MyWidget";
widget.FindAnyWidget(wName);
```

### Float Precision

```
// Enforce uses 32-bit float — precision ~7 significant digits
// Large timestamps lose precision after 16,777,216 (2^24)
float time = GetGame().GetTime();  // milliseconds as float
// After 4.66 hours, this value loses sub-millisecond precision
// After 46 hours, loses sub-second precision
```

### ToString Limitations

```
// int.ToString() and float.ToString() work
int x = 42;
string s = x.ToString();  // "42"

// No printf-style formatting — build manually
// See FormatFloat1 pattern in LFPG_DeviceInspector for decimal formatting
```

---

# ADDITIONAL PITFALLS — Style guide & performance

Extracted from `dayz-enforce-script-reference/SKILL.md` on 2026-07-07 (F3 sectioning).


Aggregated from the EnScript Style Guide (TrueDolphin / Expansion devs) and verified
against vanilla DayZ source where applicable. Each entry notes verification status.

### Compiler / language quirks

- **Empty `#ifdef` / `#ifndef` blocks were reported to segfault**, even with only comments
  inside *(Expansion devs)*. Not reproduced: on DayZDiag 1.30.164289 a block holding only a
  comment compiled and ran on server and client, at file scope, in a class body and in a
  method body (section 5 above, pipeline inbox dada). A block with nothing at all inside, a
  retail build and DayZ 1.29 are not measured. Remove a block that holds no code.

- **`1 < int.MIN` returns TRUE** — and `1 < -2147483647` also returns TRUE. Integer
  comparison against `int.MIN` is broken. Always guard MIN/MAX comparisons explicitly.
  *(Reported community quirk; not a vanilla pattern.)*

- **Switch with `default` STILL requires a return outside** — even though every case
  including default returns, the compiler complains "function must return a value".
  Workaround: move the default branch's return to a final `return Y;` after the switch:

  ```c
  string Test(string what)
  {
      switch (what)
      {
          case "A":
          case "B":
              return "X";
      }
      return "Y";  // default moved outside
  }
  ```

- **`if (a & b == b)` parses as `a & (b == b)`** — bitwise has lower precedence than
  comparison in EnScript (C/C++ semantics). Always parenthesize:

  ```c
  if ((a & b) == b)   // CORRECT
  ```

- **Compiler errors with undefined classes / name conflicts point to the WRONG file** —
  the error shows the last `.c` parsed at EOF, NOT the line that triggered the issue.
  When the error location seems wrong, search the entire codebase for the symbol and
  check that all required addons are loaded.

- **`crash_<date>_<time>.log` contains EXCEPTIONS, NOT segfaults** — actual crashes
  (memory faults) write a different dump. When debugging, check both: exception logs
  for handled errors, separate crash dumps for hard segfaults.

### Performance traps (verified in vanilla `P:\scripts\3_game\global\game.c`)

- **`GetObjectsAtPosition` / `GetObjectsAtPosition3D` are slow** — `proto native` at
  `game.c:923,930`. Avoid in tick paths. Prefer:
  - Static arrays on the class you're looking for (`s_AllInstances`)
  - Triggers (`ScriptedEntity`-derived with collision events)
  - `GetScene()` API for scene-graph queries
  *(Vanilla call, performance claim is community guidance.)*

- **`SurfaceIsPond` / `SurfaceIsSea` / `SurfaceRoadY` are slow** — `proto native` at `game.c:1197`,
  `:1196`, `:1177` in 1.30 (`:1182`, `:1181`, `:1163` in 1.29). For "is this point in water?" prefer:

  ```c
  if (g_Game.GetWaterDepth(pos) > 0)  // pos is vector
  ```

  Vanilla itself uses both patterns (`hologram.c:1128` uses `SurfaceIsSea/Pond`,
  `transport.c:544` and `playerbase.c:7143` use `GetWaterDepth`). When you control
  the call site, prefer `GetWaterDepth`.

  Over water objects (the vanilla river and stream pieces, the streambed kit, a roadway
  `water_ext` face of your own), see `knowledge/vault-notes/dayz-engine-water.md`: on vanilla
  Chernarus, `SurfaceIsPond` read false at the centre of most river and stream pieces above 50 m.

- **Surface Y position fast pattern**:

  ```c
  vector GetSurfacePosition(float x, float z)
  {
      return Vector(x, g_Game.SurfaceY(x, z), z);
  }
  ```

  **Uniform points inside a disc.** Draw the angle and the radius separately — `a = Math.RandomFloat(0, Math.PI2)`
  and `r = Math.Sqrt(Math.RandomFloat01()) * radius` — then `x = cx + Math.Cos(a) * r`, `z = cz + Math.Sin(a) * r`,
  and resolve the height at the sampled XZ with `g_Game.SurfaceY(x, z)` as above. Drawing the radius without the
  square root puts half the points in the inner quarter of the disc: a visible blob at the centre. Taking Y from the
  source data instead of the terrain leaves the point floating or buried on a slope (Moon: moonsdc/scripts/4_World/MoonPlumeExits.c:245-254).

### Type system — `GetType()` vs `ClassName()` (verified `object.c:467`)

For entities, `GetType()` returns the **config.cpp class name** (resolved via
`g_Game.ObjectGetType(this, ret)`), while `ClassName()` returns the **script class
name**. They differ when the script class has no matching config declaration.

```c
// PREFERRED for entities
if (entity.GetType() == "MyMod_Vest") { ... }

// Use ClassName() only when you specifically need the script class name
```

Vanilla uses `GetType()` heavily for hidden selections lookup
(`object.c:128,134,140`) and config path construction (`object.c:424,430,436`).

### `[Obsolete()]` attribute (verified vanilla)

Marks methods/fields/vars as deprecated. Workbench surfaces a warning at call sites.
Use when removing API would break dependent mods — soft-deprecate first.

```c
[Obsolete("Use GizmoApi.GetCount")]
proto native int GetGizmoCount();
```

Vanilla examples: `game.c:802,808,814`, `ecrewmemberstate.c:1`.

### `notnull` keyword for parameters

Propagates non-nullness guarantees. The caller has already verified non-null, so the
function can skip the check. Combined with the EnScript rule "null-check where you
know how to handle it":

```c
void Foo()
{
    EntityAI entity = FindSomeEntitySomehow();
    if (!entity) { Print("entity not found"); return; }
    DoStuff(entity);
}

void DoStuff(notnull EntityAI entity)
{
    GameInventory inventory = entity.GetInventory();
    // entity guaranteed non-null; only check inventory if null is semantically valid
}
```

### Modded class member-var prefix convention

When adding members to `modded class X` or to a class extending vanilla, ALWAYS
prefix the member to avoid collision with other mods that also extend `X`:

```c
modded class ItemBase
{
    bool m_Expansion_CustomFlag;       // GOOD — prefixed
    int  m_LFPG_PowerDraw;             // GOOD — prefixed
    bool m_CustomFlag;                 // BAD — collides with any other mod's m_CustomFlag
}
```

### `EXTrace.Start` (Expansion / Community Framework only)

Modern minimal-overhead tracing. **NOT in vanilla DayZ.** Available when Expansion
or DayZ Community Framework is loaded. Replaces older `CF_Trace_0` pattern that
required `#ifdef EXPANSIONTRACE` guards.

```c
auto trace = EXTrace.Start(EXTrace.GENERAL, this, "MethodName");
// no #ifdef needed — no-op when tracing disabled
```

If your mod targets vanilla-only servers, fall back to `Print()` or your own
conditional logger.

### `defines[]` array in CfgMods (DayZ 1.26+)

Auto-generates `#define <ModClassName>` and any custom defines listed:

```cpp
class CfgMods
{
    class YourMod
    {
        defines[] = {"YOURMOD", "YOURMOD_FEATURE_X"};
    };
}
```

Then in script:

```c
#ifdef YOURMOD
    // mod-specific code
#endif
```

*(Version-gated — works only on DayZ 1.26 and later.)*

### Cross-mod `#ifdef` gates: use the CfgMods auto-define, NOT a manual `#define`

The CfgMods `defines[]` (or just the implicit `#define <ModClassName>` from
DayZ 1.26+) is visible to **other mods' compilation units**. A manual
`#define X` written inside `<TargetMod>/scripts/Common/Define.c` is **only
visible inside that target mod's own files** — even when the symbol name is
identical. A consumer mod's `#ifdef X` that gates code against the manual
define will silently compile to no-op.

```c
// In <YourMod>/scripts/4_World/...c — gating an override of a Boomlay class:

#ifdef bl_pallet_table   // CfgMods auto-define from bl_pallet_table.pbo
modded class bl_pallet_table_s { ... }   // works
#endif

#ifdef bl_pallet_furniture   // manual #define in bl_pallet_table/Common/Define.c
modded class bl_pallet_table_s { ... }   // never compiles, override silently lost
#endif
```

Symptom: the `modded class` body never runs. `IsKindOf` / `Open` / hook calls
behave as if the override does not exist, but the codebase compiles cleanly.

Rule: when picking the cross-mod gate symbol, audit the target PBO's
`config.cpp` `CfgPatches` / `CfgMods.defines[]` entries — never trust a
matching `#define` in `scripts/Common/Define.c` to propagate.

### `#ifdef DEVELOPER` ≠ `DIAG_DEVELOPER` — read the actual compile defines (SP-037, added 2026-06-29)

Anti-confabulation. Vanilla has APIs guarded by `#ifdef DEVELOPER` (e.g. `DayZPlayerSyncJunctures.SendGetInVehicle` → `SJ_DEBUG_GET_IN_VEHICLE`, much of `plugindeveloper.c`). Standard `DayZDiag_x64` defines `DIAG_DEVELOPER` but does **NOT** define `DEVELOPER`. Emitting a `DEVELOPER`-only symbol from your mod breaks the compilation of the **entire PBO** (cross-mod compile failure, no clean RPT, only "PBO not loaded" / addons missing) — not a silent no-op. Before relying on any `#ifdef <SYMBOL>` API, verify the `defines:` line of `<profiles>\script_*.log` for BOTH server and client peers (the runtime tells you what is defined). That `OnDebugSpawn` (`#ifdef DIAG_DEVELOPER`) works does NOT prove `DEVELOPER` is active — different macros. Origin: DayZ-MCP Fase 5 Tramo A 2026-06-28 (1st hypothesis refuted by adversarial review reading the real compile logs; would have shipped a broken PBO). Cross-ref: LL-173.

### PluginDeveloper is dead in release — use the retail substitutes (SP-287)

`PluginDeveloper` registers ONLY under `#ifdef DIAG_DEVELOPER` (`4_World/plugins/pluginmanager.c:66,:249-254`): in `DayZServer_x64` release, `GetPlugin(PluginDeveloper)` returns null and any teleport/give built on it (`TeleportAtCursor`, `SpawnEntityInInventory`…) is DEAD even though it compiles and works in DayZDiag. The retail substitutes (the pattern VPP/COT use, which run on retail):

- **Teleport**: `player.SetPosition(pos)` (if y==0, resolve `GetGame().SurfaceY(x, z)` first).
- **Seated player + vehicle**: `HumanCommandVehicle vc = player.GetCommand_Vehicle();` (`3_game\human.c:1528`) → `Transport veh = vc.GetTransport();` (`3_game\human.c:716`) → `veh.GetTransform(mat); mat[3] = pos; veh.SetTransform(mat);` — vehicle and occupant move together. **The occupant's position lags one frame**: to report the applied position, read `veh.GetPosition()`, not `player.GetPosition()`.
- **Give**: `player.GetInventory().CreateInInventory(cls)` / `player.GetHumanInventory().CreateInHands(cls)` (`humaninventory.c:44`) with `player.GetItemInHands()` as the hands-occupied guard.

### `foreach` on getter results re-calls the getter

Every iteration calls the method again. Hoist to a local first:

```c
// BAD — getter called N times
foreach (string t : GetTest()) { Print(t); }

// GOOD — getter called once
TStringArray test = GetTest();
foreach (string t : test) { Print(t); }

// ALSO GOOD — direct member access doesn't recall
foreach (string t : m_Test) { Print(t); }
```

### `modded class` must live in the base class's script module; compile both peers (SP-208, added 2026-08-31)

A `modded class X` declaration must be compiled in the same script module that defines `X`. This is stricter than merely referring to the type from a method in a higher module. `PPERequesterBank` is defined in `3_Game` (`3_game\ppemanager\pperequesterbank.c:4`): referring to it from `4_World` can compile, but declaring `modded class PPERequesterBank` under `Scripts/4_World/` fails with `Unknown type 'PPERequesterBank'` and kills the entire World module. Put that declaration under `Scripts/3_Game/<Mod>/`.

Do not hide the declaration with `#ifndef SERVER`. That can make the dedicated-server compile pass only by excluding the failing code, while the client still compiles it and fails. The release gate must compile **both the dedicated-server and client views**. A server-only gate cannot cover UI, camera, or post-process code excluded by `#ifndef SERVER`; a client-only gate cannot cover `#ifdef SERVER` code. Keep rebuilding both views until neither reports a script-module failure.

### Long concatenation diagnostic cascades (SP-080, added 2026-08-31)

For a long concatenation or formatting expression, `Formula too complex` is the root parser/compiler error. An `Incompatible parameter` reported on the same line can be a cascade, not a second API defect: the 18- and 20-term statements of item 4 in "Six recurring compile-fail families" logged that pair on one line. Split the build into incremental single-line assignments (`s = s + part;`). Extract vector or matrix indexing and function-call results into typed locals before formatting them.

A physical expression longer than 400 characters is a useful offline lint signal, not a language boundary. The limit measured in item 4 (17 terms compiled, 18 failed) holds for one pattern on one line; other operand types are not measured. `dayz-script-validator` warns from 18 terms joined by `+` in a statement that holds a string literal (`ES-FORMULA-TOO-COMPLEX`). The game compile remains the gate.

## DayZ 1.30 — obsolete callbacks, ID shift, hand FSM

This file did not document `OnCEUpdate` at line 87 (that row is `FileHandle`; digest O mis-mapped it). 1.30 traps:

- (through 1.29: `override void OnCEUpdate()`). (since 1.30: `[Obsolete]`; live tick is `OnCEIterate(float currentTime, float elapsedTime)` — `EntityAI.c:3904-3911`, `:4931-4932`.)
- (through 1.29: hand guards auto-passed `e.m_IsJuncture || e.m_IsRemote`). (since 1.30: only `e.m_IsRemote` — `Hand_Guards.c:299,325,351`. New `HandGuardIsNotSurrendered` `:405` returns `!m_Player.IsSurrendered()`.)
- (through 1.29: `UA_AM_PENDING` was 14). (since 1.30: `UA_AM_INIT = 14` inserted; `PENDING=15`, `ACCEPTED=16`, `REJECTED=17` — `constants.c:508-511`. Never hardcode the integers.)
- (through 1.29: `TakeEntityToCargo` / `AsAttachment` family). (since 1.30: `[Obsolete]` `Inventory.c:1346-1387` → Target* variants.)
- (through 1.29: `ActionFillBottleBase` in `RegisterActions`). (since 1.30: `[Obsolete]` `ActionFillBottleBase.c:28-29`; constructor inserts `ActionObtainLiquidBase` `ActionConstructor.c:156`.)
- `ProcessInputData` override is silent in retail (DIAG + debug flag only) — `DayZPlayerInventory.c:668-687`.
- `World.Is3rdPersonDisabled()` `[Obsolete]` (`World.c:291`). `GetNoiseReductionByWeather` was **not** deleted (digest O false); both Weather methods exist and are `[Obsolete]` (`Weather.c:407`, `:454`).

### Looping `CombineItems`: an emptied stack is deleted only on the next frame (added 2026-09-19)

`ItemBase.CombineItems` empties the donor with `AddQuantity(-used)`, which goes through `SetQuantity`. For items with `varQuantityDestroyOnMin = 1` (e.g. `Rag`), `SetQuantity` at the minimum calls `this.Delete()` (`4_world\entities\itembase.c:3333-3342`). `EntityAI.Delete()` only sets `m_PendingDelete` (`3_game\entities\entityai.c:779-782`), and `Object.Delete()` queues `ObjectDelete` for the next frame (`3_game\entities\object.c:82-85`). Until then the emptied stack is still a cargo child with quantity 0, and `CanBeCombined` (`itembase.c:2141-2201`) has no pending-delete check: an empty stack is "not full", so it is a valid target.

Any loop that performs several merges in one call (auto-stack, stack-all, loot consolidation) can therefore pick the emptied stack as a later target and move live quantity into it. Everything merged into it disappears on the next frame. Rag stacks 2/2/5: A←B (B=0, pending), A←C (A full, C=3), B←C (C=0) → 9 rags become 6.

[EXACT][CLAIM-ENFORCE-COMBINEITEMS-PENDING-DELETE] Before each target and donor, skip entities already queued for deletion (`IsSetForDeletion`, `entityai.c:812-814`), and empty ammunition piles:

```c
if (!item || item.IsSetForDeletion())
    continue;
Magazine pile = Magazine.Cast(item);
if (pile && pile.GetAmmoCount() <= 0)
    continue;
```

Verification: static trace through the vanilla script tree (TransferZ audit, 2026-09-19); not reproduced in game.
