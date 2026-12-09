# Timers, Performance & EnProfiler

## Timer Mechanisms in DayZ

DayZ offers several timing mechanisms, each with tradeoffs.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. What is taken from it
here is `source_verified` (scripts read offline); nothing of it is `runtime_verified`.

### CallLater (ScriptCallQueue)

The most common timer. Runs a callback after a delay, optionally repeating.

```
// One-shot: execute after 5 seconds
GetGame().GetCallQueue(CALL_CATEGORY_GAMEPLAY).CallLater(MyCallback, 5000, false);

// Repeating: execute every 3 seconds
GetGame().GetCallQueue(CALL_CATEGORY_GAMEPLAY).CallLater(MyCallback, 3000, true);

// With parameters (up to 9)
GetGame().GetCallQueue(CALL_CATEGORY_GAMEPLAY).CallLater(MyCallback, 5000, false, param1, param2);

// Cancel a scheduled call
GetGame().GetCallQueue(CALL_CATEGORY_GAMEPLAY).Remove(MyCallback);
```

**CallQueue categories:**
- `CALL_CATEGORY_SYSTEM` — System-level, runs even during loading
- `CALL_CATEGORY_GAMEPLAY` — Standard gameplay, paused during loading
- `CALL_CATEGORY_GUI` — UI updates

21b. **`CallLater` re-queued from within its own callback never fired again on client diag 1.29** (chain pattern: `fn` re-enqueues itself) — zero RPT errors, chain dies silently after the first step; the same `CallLater` fired from OUTSIDE the queue works normally. Remedy: `Timer(CALL_CATEGORY_GAMEPLAY).Run(s, this, "fn", null, true)` + `Stop()` on completion. Measured 2026-08-19 (SUB_BRZ_NavSpike s71 CallLater dies after S1 vs s74 Timer S1–S5 complete, client diag 1.29). Not reproduced on the retail DayZServer 1.30.164289 (2026-11-10): two chains that re-queue themselves from their own callback with `CallLater(fn, 500, false, …)`, one on `CALL_CATEGORY_SYSTEM` and one on `CALL_CATEGORY_GAMEPLAY`, both ran all six steps; the first queued step fired 14.3 s after `OnMissionStart` in both categories, the rest about 0.5 s apart. [EXACT][CLAIM-ENF-CALLLATER-REQUEUE-130]

**One live case of the risky shape, and the shape that avoids the queue.** `land_sca_emitter.UpdateAmbientSound`
re-queues itself from inside its own callback (`CallLater(UpdateAmbientSound, 5000, false)` on
`CALL_CATEGORY_SYSTEM`) and cancels it in `StopAmbientSound()` and in the destructor — rule 21b on the "works on
retail" side of the measurement (Moon: core2/scripts/4_World/Moon_WorldAmbientEmitter.c:26-51). The same mod carries
the shape that cannot die with the queue: `MoonHelmetFog` is pumped from `MissionGameplay.OnUpdate(timeslice)` with
an `s_CheckAccum` accumulator (0.25 s) and a second one for the breath pulse, needs no `Remove` and cannot lose a
chain (Moon: core2/scripts/5_Mission/MoonHelmetFog.c:22-53). Prefer the accumulator when the chain must run for the
whole session; keep `CallLater` when the work is rare and can be cancelled.

**A server event is a chain of `CallLater`, not a state machine on tick.** The mod's dust storm is three queued
calls with the durations kept as constants: `SDCBuildup` (480 s) -> `SDCHold` (150 s) -> `SDCDecline` (270 s) ->
`SDCEnd`, 15 minutes in total, each phase announcing itself once and scheduling the next
(Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:11-13, :175-210). The first event is queued `TEST_DELAY_MS`
after arming, 3 min — and that settings block is marked TEST BUILD, with `ENABLED = false` so the storm does not
run at all in the build read, and `REPEAT = false` so it would fire once (:4-9, :98). The audio pulse inside the
event re-schedules itself with `Lerp(28000, 5000, intensity) ms ± 2500 ms` and a 1500 ms floor, so it cannot
degrade into a burst of calls (:212-239); that chain, not the phase skeleton, is where the calls are. Nothing here
runs per frame on the server — the 200 ms `SDCPortalTick` is a separate repeating timer (:90) — and rule 21b
applies to every one of these chains: boot this shape on the target build before shipping it.

**A repeating `CallLater` as a 1 Hz supervisor for a loop.** When whether a sound should be audible depends on state
no event reports (which interior section the player is in), arm `CallLater(fn, 1000, true)` from
`OnVariablesSynchronized` — the SyncVar that matters is the "is it burning" flag — and re-evaluate on every tick: if
it should be heard and is not playing, null the wave handle and call the item's own
`RefreshFireParticlesAndSounds(true)`; if it should not be heard, `StopSoundSet()`. Cancel with
`GetCallQueue(CALL_CATEGORY_GAMEPLAY).Remove(fn)` both in the branch that stops and in `EEDelete`, and keep a
one-bool guard so a second sync cannot arm the same chain twice
(Moon: moonmiscaudio/scripts/4_World/MoonElectrolyzerSound.c:39-58, :71-91, :93-97). Cost: one tick per second per
active audible entity, client side only.

#### THE CALLLATER BUG — 4.5 Hour Precision Loss

**Known engine bug** (BI tracker T156746, unfixed as of DayZ 1.28+):

After ~4.5 hours of server runtime, `CallLater` intervals become increasingly
inaccurate. Root cause: internal time is stored as 32-bit float. After 16,200
seconds (4.5h), integer values above 16,777,216 lose precision due to IEEE 754
mantissa limits.

**Symptoms:**
- Callbacks scheduled every 5s start firing every 7s, 10s, 15s...
- After 8+ hours, some callbacks never fire at all
- Affects ALL mods using `CallLater` with `repeat=true`

**Workarounds:**
1. **Server restart schedule** — restart every 3-4 hours
2. **Timer class** — uses different internal mechanism, not affected
3. **Manual tick counter** — count frames in OnUpdate, fire when threshold reached

### Timer Class (Alternative)

The `Timer` class is NOT affected by the CallLater bug but is heavier on resources.

```
class MyManager
{
    ref Timer m_Timer;

    void Start()
    {
        m_Timer = new Timer(CALL_CATEGORY_GAMEPLAY);
        m_Timer.Run(5.0, this, "OnTick", null, true);  // 5s repeat
    }

    void Stop()
    {
        if (m_Timer)
        {
            m_Timer.Stop();
        }
    }

    void OnTick()
    {
        // Called every 5s, reliable even after 4.5h+
    }
}
```

**Timer class uses more memory** than CallLater (creates internal objects).
For a few timers this is fine. For 100+ devices each with their own Timer,
use the centralized tick pattern instead.

**Or skip the Timer entirely: `PlayerBase.OnScheduledTick(float deltaTime)` as a per-player clock.** Vanilla
already drives it: the server mission calls `OnTick()` on up to five players per frame, round-robin
(`5_mission/mission/missionserver.c:12`, `:795-812`), and the client ticks its own player every frame
(`5_mission/mission/missiongameplay.c:225-231`). The `deltaTime` handed in is the real time since that player was
last ticked, so accumulate it until 1.0 s, do the work, reset the accumulator: one float per player beats a `Timer`
per player — no allocation and no queue — and the period stays real time because it is driven by `deltaTime`, not
by frame count. Call `super.OnScheduledTick(deltaTime)` first and return unless `GetGame().IsServer()`
(Moon: core/scripts/4_World/entities/player/lifesupport.c:419-454). The cost is `min(players, 5)` `OnTick` calls per
frame (`5_mission/mission/missionserver.c:799`) — each player is visited every `ceil(players / 5)` frames — so the
win arrives at a few dozen players with a per-player periodic job.

### Centralized Tick Pattern (LFPowerGrid standard)

**The architecture we use for all periodic device ticks:**

```
class MyNetworkManager
{
    // Single timer for ALL devices
    ref Timer m_GlobalTimer;

    // Device registry
    ref array<MyDevice> m_RegisteredDevices;

    void MyNetworkManager()
    {
        m_RegisteredDevices = new array<MyDevice>;
    }

    void StartGlobalTick()
    {
        m_GlobalTimer = new Timer(CALL_CATEGORY_GAMEPLAY);
        m_GlobalTimer.Run(5.0, this, "OnGlobalTick", null, true);
    }

    void RegisterDevice(MyDevice dev)
    {
        if (m_RegisteredDevices.Find(dev) < 0)
        {
            m_RegisteredDevices.Insert(dev);
        }
    }

    void UnregisterDevice(MyDevice dev)
    {
        int idx = m_RegisteredDevices.Find(dev);
        if (idx >= 0)
        {
            m_RegisteredDevices.Remove(idx);
        }
    }

    void OnGlobalTick()
    {
        int i;
        int count = m_RegisteredDevices.Count();
        for (i = 0; i < count; i = i + 1)
        {
            MyDevice dev = m_RegisteredDevices[i];
            if (dev)
            {
                dev.OnDeviceTick();
            }
        }
    }
}
```

**Why not per-device CallLater:**
- Each `CallLater(repeat=true)` allocates internal queue entries
- 100 devices × repeating callbacks = heap fragmentation
- After hours → "Illegal write" crash (confirmed in production)
- Single Timer + array iteration = zero fragmentation, reliable indefinitely

**Exception**: `ScriptRPC` calls that create `new ScriptRPC()` are fine because
they're consumed on Send (no accumulation).

---

## EnProfiler API

Enforce Script has a built-in profiler for measuring script performance.

### Basic Usage

```
// Enable profiling (1_core/proto/enprofiler.c:103)
EnProfiler.Enable(true, true);  // (enable, immediate = false, sessionReset = true)

// Set the flags (enprofiler.c:8-18, :223). The only values are
// NONE, RESET, RECURSIVE and ALL; there are no per-metric flags.
EnProfiler.SetFlags(EnProfilerFlags.RESET);

// ... run code to profile ...

// Get results. The sorted data is filled at the end of each frame;
// call EnProfiler.SortData() to fill it now (enprofiler.c:158-172).
// EnProfilerTimeFuncPair is a typedef of Param2<float, string> (enprofiler.c:58),
// so the fields are param1 (time) and param2 (function name).
array<ref EnProfilerTimeFuncPair> timePerFunc = new array<ref EnProfilerTimeFuncPair>;
EnProfiler.GetTimePerFunc(timePerFunc, 20);  // top 20

int i;
for (i = 0; i < timePerFunc.Count(); i = i + 1)
{
    EnProfilerTimeFuncPair pair = timePerFunc[i];
    string funcName = pair.param2;
    float timeMs = pair.param1;
    string msg = funcName;
    msg = msg + ": ";
    msg = msg + timeMs.ToString();
    msg = msg + " ms";
    Print(msg);
}

// Disable when done
EnProfiler.Enable(false);
```

### Available Queries

| Method | Returns |
|---|---|
| `GetTimePerFunc(out, count)` | Top N functions by time consumed (`Param2<float, string>`) |
| `GetCountPerFunc(out, count)` | Top N functions by call count (`Param2<int, string>`) |
| `GetTimePerClass(out, count)` | Top N classes by time consumed (`Param2<float, typename>`) |
| `GetInstancesPerClass(out, count)` | Top N classes by instance count (`Param2<int, typename>`) |
| `GetAllocationsPerClass(out, count)` | Top N classes by allocation count (`Param2<int, typename>`) |
| `GetTimeOfFunc(name, clss, immediate)` | Time consumed by a method of class `clss` (:689) |
| `GetTimeOfFuncG(name, immediate)` | Time consumed by a global function (:701) |
| `GetCountOfFunc(name, clss, immediate)` | Call count of a method of class `clss` (:714) |
| `GetCountOfFuncG(name, immediate)` | Call count of a global function (:726) |

The pair typedefs are at enprofiler.c:55-59. For the `...Of...` queries, the third
parameter is `immediate`, not a "global" switch: global functions use the `G` variants.

### Profiling Flags

`EnProfilerFlags` has only four values (enprofiler.c:8-18):

```
EnProfilerFlags.NONE        // Data accumulates across frames; only the current module is sorted
EnProfilerFlags.RESET       // Data is reset after each sort
EnProfilerFlags.RECURSIVE   // All modules are sorted, not only the current one
EnProfilerFlags.ALL         // RESET | RECURSIVE (the default)
```

What gets profiled is chosen with `EnProfiler.SetModule(EnProfilerModule.X)` (:333), not
with flags. Native `proto` methods are not tracked on their own (:70).

### Practical Profiling Workflow

1. Add profiling around suspected bottleneck
2. Run for representative scenario (many devices, full grid)
3. Check `GetTimePerFunc` — top functions are your bottleneck
4. Check `GetAllocationsPerClass` — high alloc count = GC pressure
5. Optimize: cache lookups, reduce allocations, batch operations
6. Re-profile to verify improvement

---

## Performance Optimization Patterns

### String Concatenation — Pre-build, Don't Repeat

```
// WRONG — builds string every tick
void OnTick()
{
    string msg = "Device ";
    msg = msg + GetType();
    msg = msg + " at ";
    msg = msg + GetPosition().ToString();
    Print(msg);  // called every 5s for 50 devices = 250 string builds
}

// CORRECT — cache when data changes, print cached
class MyDevice
{
    protected string m_CachedLabel;

    void UpdateCachedLabel()
    {
        m_CachedLabel = "Device ";
        m_CachedLabel = m_CachedLabel + GetType();
        m_CachedLabel = m_CachedLabel + " at ";
        m_CachedLabel = m_CachedLabel + GetPosition().ToString();
    }
}
```

### IsKindOf Caching

`IsKindOf` walks the class hierarchy — expensive for hot paths.

```
// WRONG — checked every tick for every item
string cat = "";
string kWeapon = "Weapon_Base";
if (item.IsKindOf(kWeapon))
    cat = "weapon";

// CORRECT — cache per typeName
static ref map<string, string> s_CategoryCache;

static string GetCategory(EntityAI item)
{
    if (!s_CategoryCache)
    {
        s_CategoryCache = new map<string, string>;
    }

    string typeName = item.GetType();
    if (s_CategoryCache.Contains(typeName))
    {
        return s_CategoryCache.Get(typeName);
    }

    string result = ComputeCategory(item);
    s_CategoryCache.Set(typeName, result);
    return result;
}
```

### Distance Checks — DistanceSq First

```
// WRONG — sqrt every check
float dist = vector.Distance(posA, posB);
if (dist < 50.0)

// CORRECT — compare squared distances (no sqrt)
float distSq = vector.DistanceSq(posA, posB);
float thresholdSq = 2500.0;  // 50^2
if (distSq < thresholdSq)
```

### Batch Network Operations

```
// WRONG — separate RPC per device
int i;
for (i = 0; i < deviceCount; i = i + 1)
{
    ScriptRPC rpc = new ScriptRPC();
    rpc.Write(devices[i].GetState());
    rpc.Send(devices[i], RPC_STATE, true, identity);
}

// CORRECT — single RPC with batch data
ScriptRPC rpc = new ScriptRPC();
rpc.Write(deviceCount);
int j;
for (j = 0; j < deviceCount; j = j + 1)
{
    rpc.Write(devices[j].GetState());
}
rpc.Send(anchor, RPC_BATCH_STATE, true, identity);
```

### Config Reads — Cache Results

`GetGame().ConfigGetInt()` etc. read from binarized config every call.

```
// Cache config values on first access
static ref map<string, int> s_ItemSizeCache;

static int GetItemSlotSize(EntityAI item)
{
    if (!s_ItemSizeCache)
    {
        s_ItemSizeCache = new map<string, int>;
    }

    string typeName = item.GetType();
    if (s_ItemSizeCache.Contains(typeName))
    {
        return s_ItemSizeCache.Get(typeName);
    }

    // Read from config
    string cfgPath = "CfgVehicles ";
    cfgPath = cfgPath + typeName;
    cfgPath = cfgPath + " itemSize[]";
    TIntArray sizes = new TIntArray;
    GetGame().ConfigGetIntArray(cfgPath, sizes);

    int area = 1;
    if (sizes.Count() >= 2)
    {
        area = sizes[0] * sizes[1];
    }

    s_ItemSizeCache.Set(typeName, area);
    return area;
}
```
