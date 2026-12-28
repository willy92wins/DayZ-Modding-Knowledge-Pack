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

First [check whether the engine accepts the target](#engine-classes-that-reject-modded-class). A script class such as `PlayerBase` can be extended in place.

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

### A method named like a class: the call builds an object

[EXACT][CLAIM-ENFORCE-METHOD-NAMED-LIKE-CLASS-130] A method whose name is also a class of the game can be called without a receiver, compile, and never run: the call builds an object of that class instead of calling the method. `class Step` is a class of the game (`2_gamelib/tests/testingframework.c:125-133`), with the constructor `void Step(EStage stage = EStage.Main)` at `:129`. Measured on a DayZDiag 1.30.164484 client, 2026-12-23, in a helicopter project: its autopilot stayed 161 s in its first phase and the script log held no line of the method that changes phase; the same method, renamed, wrote 68 of those lines on 2026-12-24.

```c
// WRONG: Step is also a class of the game. Step(dt) compiles and builds a
// Step object; the method never runs.
protected void Step(float dt)
{
    m_PhaseTime = m_PhaseTime + dt;
}

void Tick(float dt)
{
    Step(dt);
}

// RIGHT: rename the method. RunPhase(dt) calls it.
protected void RunPhase(float dt)
{
    m_PhaseTime = m_PhaseTime + dt;
}

void Tick(float dt)
{
    RunPhase(dt);
}
```

**Symptom.** A method that never runs, with nothing in the script log while the code compiles and starts. When the game closes, the script log says `Leaked 'Step' script instance (6990x)!`.

**Not measured:** `this.Step(...)` (whether it calls the method is unknown, so it is no fix to offer), a call whose value is used, an inherited method, and retail builds.

**Check it offline.** `tools/dayz-script-validator/scripts/script_validator.py` reports it as `ES-METHOD-CALL-BUILDS-CLASS`: FAIL for the shape above, WARN for the unmeasured neighbours it can resolve. `ES-METHOD-NAME-COLLIDES-VANILLA-CLASS` judges the declaration against a curated table and the local vanilla index instead.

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

[EXACT][CLAIM-ENFORCE-DEFINES-LOAD-ORDER-130] Load order does not hide a CfgMods define from another mod: a define in the `defines[]` of one mod was seen by the scripts of a mod loaded before it in `-mod=`, on the client and on the server (DayZDiag 1.30.164484, 2026-12-27).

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

### Optional cross-mod integration: call the other mod, do not override it (added 2026-12-12)

Inside an `#ifdef <OtherModCfgModsClass>` block, prefer **calling** a few stable
getters of the other mod over `modded class OtherModClass { override ... }`.
An override binds your PBO to the other mod's exact signature: when that mod
adds a parameter, the World module stops compiling **only on servers and
clients that load both mods** ("Function 'X' is marked as override, but there
is no function with this name in the base class"). Measured 2026-12-12: a
code-lock mod overrode `DissolveGroup(string)` of a group mod that later became
`DissolveGroup(string, int reason)`; the client failed to compile.

- `dayz-script-validator` reported PASS for that override, with and without the
  other mod passed as `--external-scripts`: it does not check `override` against
  classes of other mods. Only the real compile catches it.
- To react to the other mod's state changes without hooks, poll a getter on a
  `Timer` (server side, a few seconds) and act when the value changes.
- The same failure proved the gate itself: the error came from inside the
  `#ifdef <CfgModsClassName>` block, so that implicit define was active.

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

### Expressions that need a control case

These are diagnostic checks for 1.30. Reproduce the smallest expression on the target build before attributing it to the compiler.

- **Vector sums.** Evaluate each operand in its own local before adding. With `(0,1,2)` constructed inline and a helper returning `(10,0,0)`, the combined expression yielded `(20,0,0)` on both peers in a 1.30.164289 probe. Use distinct components so losing one operand is visible.
- **Two strings in one call.** Store each formatter result separately, including indirect calls through another helper. In a persistence trace, two distinct IDs became identical in the same argument list. Compare with separate statements and known distinct IDs. Reuse of a return temporary is a hypothesis. For a sum of two calls, which is measured, see [losing the first text](#losing-the-first-text-in-a-sum-of-two-calls).
- **Long strings.** Check lengths and a tail sentinel before and after `Replace`. A 3,730-byte JSON sample shrank to 1,443 bytes in a diagnostic run. Test reconstruction from slices and verify the complete decoded payload. This sample establishes no general size limit.
- **File state.** `FileHandle` is a typedef of `int[]` (`1_core/proto/ensystem.c:390`). Track open state separately. A comparison with zero compiling does not make assigning zero valid.
- **Settings extensions.** Before extending a settings class, inspect generic loaders instantiated on that class that accept the current instance as an output. Compile with the actual dependency. If the binding fails, operate on the loaded settings through a supported hook.
- **Quaternion interpolation.** Compare an off-midpoint sample of `Math3D.QuatLerp` against independent spherical and normalised component-wise interpolators with a large angle between inputs. A 1.30 sample followed the spherical path. Use explicitly normalised component interpolation for a negative control. Negative dot products remain untested. <!-- claim: CLAIM-QUEUE-514-DAYZ-ENFORCE-SCRIPT-REFERENCE -->

### Returning a scripted camera to the player

[DESIGN] Record a normal player view first. After deactivating a client camera, walk and turn. Verify a fresh world render and compare `GetCurrentCameraPosition` with the moving player alongside control and HUD checks. Deleting the camera alone left the last pose on a 1.30.164423 diagnostic client. Reselecting the current player on that client restored the view in that test. Treat reselection as a lifecycle event. Check selection hooks, pause and reconnect with the actual mod set before relying on it in retail. For a sustained player view, compare a registered player camera.

For depth of field, start from a sharp frame. Compare the game's depth-of-field override alone against a separate pass with camera focus. Use one near and one far edge and reverse the focus distance. Report sharpness retained on the subject and loss in the background. Combining both controls blurred the entire frame in one test. Calibrate pixel projection from a known rotation and measured image displacement before trusting a requested field of view. <!-- claim: CLAIM-QUEUE-534-DAYZ-ENFORCE-SCRIPT-REFERENCE -->

## Grounding six vanilla Land classes

[EXACT][CLAIM-ENF-LAND-GROUND-SP561] **SP-561.** A container or wreck can be half buried even when its reported Y equals the terrain height. For the six classes below, `CreateObjectEx` placed the **model origin** at the requested Y. The visible base extends below that origin.

1. On the server, read `CfgVehicles <class> model` with `ConfigGetText`. Remove a leading backslash and append `.p3d` if the extension is missing. Create a temporary model with `g_Game.CreateStaticObjectUsingP3D(model, "0 0 0", "0 0 0", 1.0, true)`. If the path or probe is missing, report that the offset is unknown.
2. Store `probe.GetBoundingCenter()` in a vector `bc` and delete the probe with `g_Game.ObjectDelete(probe)`. Use `g_Game.SurfaceY(x, z) + bc[1]` as the Y passed to `CreateObjectEx` from the start. Check its return value. The tested placement used `ECE_CREATEPHYSICS | ECE_UPDATEPATHGRAPH | ECE_KEEPHEIGHT` without `ECE_TRACE`, retaining the same lifetime and persistence flags as the control.
3. Check `GetPosition()[1] - SurfaceY` against `bc[1]` immediately and after settling. Take a low side view on clear, nearly level ground. Inspect the base or the wreck's supports for burial and visible gaps. Individual vertices may extend below the terrain even with the correct origin height.

**Dedicated DayZDiag 1.30.164484, Chernarus, 2026-12-15.** Server measurements and client images agreed for `Land_Container_1Bo`, `Land_Container_1Aoh`, `Land_Wreck_Ikarus`, `Land_Wreck_V3S`, `Land_Wreck_Volha_Blue` and `Land_Wreck_Volha_Police`. The maximum absolute difference from the installed ODOL centre was below 0.016 mm through the final sample after 75 seconds. Paired views showed the corrected models resting on concrete. Offline, dayzmake's `model_info` gives the same offset as the class-name height of `To place:` (`dayz-object-placement`).

**What changed the height.** Switching flags alone left all six origins at terrain height. Adding the offset also worked with the original `ECE_PLACE_ON_SURFACE` flags. This test establishes the offset for these upright models. Check other models, rotations and slopes separately.

DayZ 1.30 declares these APIs and flags in `3_game/global/game.c:449,680,703–705,1176`, `3_game/entities/object.c:103,287` and `3_game/ce/centraleconomy.c:10,13,17,28,30–32,38`.

## Engine classes that reject modded class

[EXACT][CLAIM-ENF-MODDED-TARGETS-SP568] **SP-568.** On a dedicated DayZDiag 1.30.164484 server, even an empty `modded class` declaration failed for each of the three targets below. In `3_Game` the compiler reported `Engine class 'EntityAI' cannot be modded.` with the corresponding class name. In `4_World` and `5_Mission` the same declarations produced `Unknown type`. Moving the declaration to a later module does not fix it.

| Rejected target in 3_Game | Declaration | Where to put the change |
|---|---|---|
| `EntityAI` | `entities/entityai.c:115` | For item events, use `modded class ItemBase` in 4_World (`entities/itembase.c:23,987`). This limits the change to items. |
| `DayZCreatureAI` | `entities/dayzanimal.c:191` | Use `modded class ZombieBase` for infected or `modded class AnimalBase` for animals in 4_World (`entities/creatures/infected/zombiebase.c:1` and `entities/creatures/animals/animalbase.c:1`). |
| `DamageSystem` | `damagesystem.c:20,76` | [DESIGN] For static calls your mod makes, wrap the call in your own script. Existing callers will keep using the original method. |

**Scope of the test.** On 2026-12-15 the server compiled and called a new method on each of `ComponentsBank` (3_Game), `ItemBase`, `ZombieBase` and `AnimalBase` (4_World). The control proves those four declarations work. Check the callback and its visibility separately. For example, `DayZCreatureAI.ProcessStepEvent` is private (`3_game/entities/dayzanimal.c:372`).

Run `tools/dayz-script-validator/scripts/script_validator.py` on the addon. `ES-MODDED-ENGINE-CLASS` checks exact targets the engine has rejected. These tests establish no general rule based on native methods or inheritance. Test a new target in isolation before adding it to the rule.

## Losing the first text in a sum of two calls

[EXACT][CLAIM-ENFORCE-CONCAT-TWO-CALLS-130] In `F(a) + G(b)`, when `G` calls `F` again inside, the text that the first `F` returned is lost and another one comes out in its place. It compiles, and neither the compiler nor the script log reports it: only the text is wrong. Look for this when a line is missing one field and repeats another.

```c
// WRONG: GroupFields() calls TextField() too. The line loses "uid" and has "group" twice.
string fields = TextField("uid", uid) + GroupFields(groupID, uid);

// RIGHT: keep the text of either call in a variable before the sum.
string tail = GroupFields(groupID, uid);
string fields = TextField("uid", uid) + tail;
```

Measured on a DayZDiag 1.30.164484 server on 2026-12-22, with the same results in three more starts the next day. The functions are static script functions that return a `string`: `One(text)` returns `"[" + text + "]"` and `Two(text)` returns `"<" + text + ">"`.

| Sum | What the second function does | Result |
|---|---|---|
| `got = One("a") + One("b");` | Calls nothing | `[a][b]`, right |
| `got = One("a") + OtherInside("b");` | Returns `Two(text) + Two("z")` | `[a]<b><z>`, right |
| `got = One("a") + SameInside("b");` | Returns `One(text) + One("z")` | `[b][b][z]`, **wrong** |
| `got = One("a") + SplitInside("b");` | Keeps `One(text)` and `One("z")` in variables and returns their sum | `[z][b][z]`, **wrong** |
| `got = One("a");` then `got = got + SameInside("b");` | As above | `[a][b][z]`, right |
| `tail = SameInside("b");` then `got = One("a") + tail;` | As above | `[a][b][z]`, right |

The variable belongs in the function that adds the two texts. Variables inside `G` do not help, as `SplitInside` shows.

**Not measured.** Engine functions such as `ToString`, other return types, several calls in one argument list, a sum that is returned or passed as an argument, functions that are not static, an `F` without parameters, an `F` reached through a third function, and retail builds. The safe form costs one variable, so use it there too. Why the text is lost is not known.

**One sum that kept its text.** Vanilla adds `"[wpnfsm] " + Object.GetDebugName(...) + " warning ..." + e.DumpToString()` (`4_world/systems/inventory/dayzplayerinventory.c:319`), and `DumpToString` calls `Object.GetDebugName` twice (`4_world/entities/firearms/fsm/events.c:62-68`). The first text was right in every log line read. That sum starts with a literal and has another one between the calls. It is one observation, not a form to rely on.

**Check it offline.** `tools/dayz-script-validator/scripts/script_validator.py` reports it as `ES-CONCAT-RESULT-OVERWRITTEN`: FAIL for the shape that was measured, WARN for the unmeasured ones it can resolve. It does not judge engine functions, other types or several calls in one argument list, so its silence says nothing about them.

## A second hit right after vanilla's melee hit

[EXACT][CLAIM-ENF-MELEE-SECOND-HIT-130] Damage dealt to the target right after `super.EvaluateHit_Common` had no effect. The same call made right before `super` kills, and the server log names the attacker. Look for this when a modded melee weapon deals no more than vanilla's damage, or when it kills but the log names no killer.

```c
modded class DayZPlayerMeleeFightLogic_LightHeavy
{
	override protected void EvaluateHit_Common(InventoryItem weapon, Object target, bool forcedDummy = false, int forcedWeaponMode = -1)
	{
		// RIGHT: before super. The same block after super does nothing.
		EntityAI victim = EntityAI.Cast(target);
		int component = m_MeleeCombat.GetHitZoneIdx();
		if (g_Game.IsServer() && !forcedDummy && component >= 0 && victim && victim.IsAlive() && MyKnife.Cast(weapon))
		{
			string zone = victim.GetDamageZoneNameByComponentIndex(component);
			victim.ProcessDirectDamage(DamageType.CLOSE_COMBAT, weapon, zone, "MyLethalAmmo", vector.Zero, 1.0, ProcessDirectDamageFlags.NO_ATTACHMENT_TRANSFER);
		}

		super.EvaluateHit_Common(weapon, target, forcedDummy, forcedWeaponMode);
	}
}
```

Measured on a DayZDiag 1.30.164484 server on 2026-12-23 and 2026-12-24, with a knife derived from `CombatKnife` and an ammo type that deals 1,000,000 Health damage. The victim is a survivor with 100 health, hit on the torso; in the fifth row, on the head, by animated swings:

| What the server called | Health | Killer passed to `EEKilled` | Death log (`.ADM`) |
|---|---|---|---|
| `ProcessDirectDamage` with the knife as source, alone | 100 → 0 before the call returns | The knife | `killed by Player … with <knife>` |
| `DamageSystem.CloseCombatDamage` with the knife as source, alone | 100 → 0 before the call returns | The knife | `killed by Player … with <knife>` |
| `super`, then `CloseCombatDamage` | 100 → 78, alive 0.3 s later | None | None |
| `super`, then the same `ProcessDirectDamage`, then `SetHealth("", "Health", 0)` if it is still alive | 100 → 0 | The victim itself | `died.` |
| The same `ProcessDirectDamage`, then `super` | 100 → 0 | The knife | `killed by Player … with <knife>` |
| `SetHealth("", "Health", 0)`, alone | 100 → 0 | The victim itself | `died.` |

The third row repeated on the other body zones and on every infected and animal that vanilla's hit does not kill by itself: a cow stayed at 423 of 500 and a wolf at 156 of 200.

**A kill by `SetHealth` has no attacker.** `EEKilled` receives the victim as its own killer, and `PluginAdminLog.PlayerKilled` takes its `player == source` branch, the one for starvation (`4_World/Plugins/PluginBase/PluginAdminLog.c:137-155`). Health alone cannot tell it from a proper kill: check the killer or the `.ADM`.

**Vanilla's hit still does its part after yours.** With the lethal hit first, the client still got the effect of vanilla's hit (`DayZGame.CloseCombatEffects`, with vanilla's ammo type), and the knife lost the same 0.35 health as in a hit without it.

**Keep the `forcedDummy` check.** It is true when a player blocks a light hit from the front. With it, that hit left the blocker at 100, and a heavy one, which vanilla lowers to light, killed.

**Not measured.** What other clients see, the killer that infected and animals receive, and why the second call does nothing. One reading is that the engine takes only the first damage on a victim in a tick.
