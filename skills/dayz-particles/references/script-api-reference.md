# Script API Reference — Particle System

All signatures verified from vanilla source (Particle.c, ParticleSource.c,
ParticleManager.c, ParticleBase.c). Inheritance: ParticleBase → Particle → ParticleSource.

---

## CLASS HIERARCHY

```
Entity
 └─ ParticleBase          (abstract base, events, IsParticle)
     └─ Particle           (legacy, EOnFrame lifetime, #particlesourceenf child)
         └─ ParticleSource  (native C++ backed, no EOnFrame, proto methods)

ParticleManager (Managed)  — pool of ParticleSource, singleton
SEffectManager (static)    — wraps Effect objects (particle+sound combos)
```

---

## Particle (legacy) — Static Factory Methods

```
// Create without playing
static Particle CreateOnObject(int particle_id, Object parent_obj,
    vector local_pos = "0 0 0", vector local_ori = "0 0 0",
    bool force_world_rotation = false);

static Particle CreateInWorld(int particle_id, vector global_pos,
    vector global_ori = "0 0 0", bool force_world_rotation = false);

// Create AND play immediately
static Particle PlayOnObject(int particle_id, Object parent_obj,
    vector local_pos = "0 0 0", vector local_ori = "0 0 0",
    bool force_world_rotation = false);

static Particle PlayInWorld(int particle_id, vector global_pos);

// Legacy aliases (backwards compat)
static Particle Play(int particle_id, Object parent_obj, vector local_pos, vector local_ori);
static Particle Play(int particle_id, vector global_pos, vector global_ori);
static Particle Create(int particle_id, Object parent_obj, vector local_pos, vector local_ori);
static Particle Create(int particle_id, vector global_pos, vector global_ori);
```

**A long-lived particle bound to the local player has to be rebuilt when the controlled character changes.**
`PlayOnObject` binds the effect to the object you pass, not to "the player", so it does not follow a respawn. Keep the
particle *and* a pointer to its owner, and rebuild when `GetGame().GetPlayer()` returns a different object — if the
cached owner still equals the current player, return; otherwise destroy the old particle and call `PlayOnObject` again
on the new one (Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:423-453). The mod's own header says the earlier code
left the effect on the corpse and the respawned player saw nothing (Moon:
moonfall/scripts/5_Mission/MoonfallTrigger.c:7-8) — that is the author's account, not a measurement; confirm it in
game. The stop path there mutes birth first, `SetParameter(-1, EmitorParam.BIRTH_RATE, 0)`, and only then calls
`Stop()` (Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:414): the default stop is a gradual fade that nulls the
lifetime (`3_game/particles/particlemanager/particlesource.c:29-34`), so muting birth first is what stops new ones
while the fade drains.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Everything taken from it
in this file is `source_verified`; none of it is `runtime_verified`.

## Particle — Instance Methods

```
// Playback
void PlayParticle(int particle_id = -1);
bool PlayParticleEx(int particle_id = -1, int flags = 0);
bool StopParticle(int flags = 0);
void Stop();                              // legacy alias
void Play(int particle_id = -1);          // legacy alias

// State
bool IsParticlePlaying();                 // from ParticleBase
bool HasActiveParticle();
int GetParticleCount();
bool IsRepeat();
float GetMaxLifetime();

// Properties
void SetSource(int particle_id);          // set ID (does NOT change live particle)
int GetParticleID();
Object GetDirectParticleEffect();         // child #particlesourceenf entity
Object GetParticleParent();

// Parenting
void AddAsChild(Object parent, vector local_pos = "0 0 0",
    vector local_ori = "0 0 0", bool force_rotation_to_world = false);

// Parameter tuning
void SetParticleParam(int parameter_id, float value);             // all emitters
void SetParameter(int emitter, int parameter, float value);       // -1=all
void GetParameter(int emitter, int parameter, out float value);
float GetParameterEx(int emitter, int parameter);
float GetParameterOriginal(int emitter, int parameter);
void ScaleParticleParamFromOriginal(int parameter_id, float coef);
void ScaleParticleParam(int parameter_id, float coef);
void IncrementParticleParamFromOriginal(int parameter_id, float value);
void IncrementParticleParam(int parameter_id, float value);

// Wiggle API
void SetWiggle(float random_angle, float random_interval);
void StopWiggle();
bool IsWiggling();
```

**One emitter per zone, muted per zone.** `SetParameter(idx, EmitorParam.BIRTH_RATE, 0 | rate)` above addresses a
single emitter of a live particle (`-1` = all), so one effect can be silenced region by region instead of entirely.
The pattern: build the effect as several emitters spread over the player, then mute each one on its own test. A mod's
meteor shower is `Particle.PlayOnObject(...)` on the local player with a `.ptc` of five Box emitters in a cross over
the head — `Offset 0 30 0`, `0 30 ±30`, `±30 30 0`, `ShapeSize 30 2 30`, `BirthRate 44`, `GravityMultiply 12`
(Moon: moonfall/graphics/particles/moonfall_sprinkle.ptc:3-12); the script mirrors them with `EMITTER_COUNT = 5` and
`SPREAD = 30` plus a `GetOffsetX/GetOffsetZ(idx)` pair that reproduces those offsets exactly
(Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:162-190). Every 0.5 s it raycasts 30 m up from each offset and
sets `BIRTH_RATE` to `0` (covered) or `44` (open)
(Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:482-502): the dust stops only above the part of the player that
is under a roof, with no second particle and no re-creation.

- Emitter index is a bare `int`; vanilla documents only that `-1` means every emitter
  (`3_game/particles/particle.c:621-622`) and offers `GetParticleEmitors` to list the names
  (`1_core/proto/envisual.c:216-217`). In this mod the script's index order matches the `.ptc` declaration order — its
  offsets line up emitter by emitter (Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:482-502) — so an index that
  slips by one would mute a neighbouring zone without an error.
- The same call mutes everything with `-1` before `Stop()`, and the default stop is a gradual fade, not an instant cut
  (`3_game/particles/particlemanager/particlesource.c:29-34`; Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:414),
  so muting birth first is what stops new particles while the fade runs.

---

## ParticleSource — Additional/Override Methods

```
// Static factory (preferred over Particle statics for new code)
static ParticleSource CreateParticle(int id, vector pos,
    bool playOnCreation = false, Object parent = null,
    vector ori = vector.Zero, bool forceWorldRotation = false,
    Class owner = null);

static ParticleSource CreateParticleEx(int id, vector pos,
    int flags = ParticlePropertiesFlags.NONE, Object parent = null,
    vector ori = vector.Zero, Class owner = null);

// Playback (native C++ backed — faster than Particle)
override bool PlayParticleEx(int particle_id = -1, int flags = 0);
override bool StopParticle(int flags = 0);   // flags: StopParticleFlags enum
override bool ResetParticle();
override bool RestartParticle();              // reset + play
override bool IsParticlePlaying();

// Auto-destroy control
void SetParticleAutoDestroyFlags(ParticleAutoDestroyFlags flags);
void DisableAutoDestroy();                    // alias for flags=NONE
int GetParticleAutoDestroyFlags();

// Particle assignment
bool SetParticleByID(int id);
override void SetSource(int particle_id);     // calls SetParticleByID
bool GetParticle(out string path, EGetParticleMode mode);
override int GetParticleID();
```

## ParticleSource Enums

```
enum ParticleAutoDestroyFlags {
    NONE,       // no auto destroy — must ObjectDelete manually
    ON_END,     // destroy when particle ends (looping=never)
    ON_STOP,    // destroy when stopped
    ALL         // ON_END | ON_STOP (DEFAULT)
};

enum StopParticleFlags {
    NONE,       // = 0; no-op flag value. The default StopParticle() behavior
                // (called with no flags or NONE) IS gradual fade — but that's
                // the default mode, not something the NONE flag activates.
    RESET,      // reset state after stopping
    IMMEDIATE,  // stop NOW, clear VISIBLE flag
    VISIBLE,    // keep visible (use with IMMEDIATE for PAUSE)
    PAUSE       // IMMEDIATE|VISIBLE — freeze visible
};

enum ParticlePropertiesFlags {
    NONE,
    PLAY_ON_CREATION,    // auto-play after create
    FORCE_WORLD_ROT,     // orientation in world space not parent
    KEEP_PARENT_ON_END   // don't unparent when particle ends
};

enum EGetParticleMode {
    FULL,    // "graphics/particles/name.ptc"
    NO_EXT,  // "graphics/particles/name"
    FILE     // "name"
};
```

---

## ParticleManager — Pool Management

```
// Singleton access (returns null on dedicated server!)
// (until 1.29: skipped when IsDedicatedServer.) (since 1.30: skipped when IsHeadlessOrDedicatedServer — ParticleManager.c:65)
static ParticleManager GetInstance();
static void CleanupInstance();

// Create (mirrors Particle/ParticleSource statics)
ParticleSource CreateParticle(int id, vector pos,
    bool playOnCreation = false, Object parent = null,
    vector ori = vector.Zero, bool forceWorldRotation = false,
    Class owner = null);

ParticleSource CreateOnObject(int particle_id, Object parent_obj,
    vector local_pos = "0 0 0", vector local_ori = "0 0 0",
    bool force_world_rotation = false);

ParticleSource CreateInWorld(int particle_id, vector global_pos,
    vector global_ori = "0 0 0", bool force_world_rotation = false);

// Play (create+play in one call)
ParticleSource PlayOnObject(int particle_id, Object parent_obj,
    vector local_pos = "0 0 0", vector local_ori = "0 0 0",
    bool force_world_rotation = false);

ParticleSource PlayInWorld(int particle_id, vector global_pos);

// Batch operations (native)
proto native int CreateParticles(out array<ParticleSource> particles,
    string path, notnull array<ref ParticleProperties> properties, int count);
proto native int PlayParticles(out array<ParticleSource> particles,
    string path, notnull array<vector> positions, int count);

// Pool info
proto native int GetPoolSize();
proto native int GetAllocatedCount();
proto native int GetVirtualCount();
proto native int GetPlayingCount();
proto native bool IsFinishedAllocating();

// Direct access
proto native ParticleSource GetParticle(int index);
proto native int GetParticles(out array<ParticleSource> outArray, int startIndex, int count);
```

---

## ParticleList — Registration & Lookup

```
// Register from mod (3_Game layer)
// modded class ParticleList { static const int MY_ID = RegisterParticle("path/", "name"); }
static int RegisterParticle(string file_name);                    // uses default path
static int RegisterParticle(string root_path, string file_name);  // custom path

// Lookup
static string GetParticlePath(int particle_id);       // without .ptc suffix
static string GetParticleFullPath(int particle_id);    // with .ptc suffix
static int GetParticleID(string particle_file);        // by path (without .ptc)
static int GetParticleIDByName(string name);           // by filename only
static bool IsValidId(int id);                         // != NONE && != INVALID
static string GetPathToParticles();                    // "graphics/particles/"
static void PreloadParticles();                        // client-side preload

// Constants
static const int INVALID = -1;
static const int NONE = 0;
```

---

## ParticleEvents — Event System

```
class ParticleEvents {
    ref ScriptInvoker Event_OnParticleStart;     // particle begins playing
    ref ScriptInvoker Event_OnParticleStop;      // particle stops (or lifetime over)
    ref ScriptInvoker Event_OnParticleReset;     // particle reset (ParticleSource only)
    ref ScriptInvoker Event_OnParticleEnd;       // particle fully ended (no active emitters)
    ref ScriptInvoker Event_OnParticleParented;  // received parent (ParticleSource only)
    ref ScriptInvoker Event_OnParticleUnParented; // lost parent (ParticleSource only)
};

// Usage:
ParticleSource ps = ...;
ps.GetEvents().Event_OnParticleEnd.Insert(MyCallback);
// void MyCallback(ParticleBase psrc) { ... }
```

---

## FireplaceBase Pattern (recommended for LFPG)

Vanilla FireplaceBase helper methods — the gold standard for particle lifecycle:

```
// Play: creates particle if not already playing, returns success
protected bool PlayParticle(out Particle particle, int particle_type, vector pos, bool worldpos = false)
{
    if (!particle && GetGame() && (!GetGame().IsDedicatedServer()))
    {
        if (!worldpos)
            particle = ParticleManager.GetInstance().PlayOnObject(particle_type, this, pos);
        else
            particle = ParticleManager.GetInstance().PlayInWorld(particle_type, pos);
        return true;
    }
    return false;
}

// Stop: stops and nulls reference, returns success
protected bool StopParticle(out Particle particle)
{
    if (particle && GetGame() && (!GetGame().IsDedicatedServer()))
    {
        particle.Stop();
        particle = NULL;
        return true;
    }
    return false;
}
```

Key insight: `out Particle particle` ensures the caller's reference is nulled,
preventing double-stop bugs.

(until 1.29: FireplaceBase used `!g_Game.IsDedicatedServer()` as in the block above.) (since 1.30: vanilla is `!g_Game.IsHeadlessOrDedicatedServer()` at `FireplaceBase.c:1112` / `:1132`. Copy the 1.30 check for new helpers.)

## DayZ 1.30: SurfaceInfo, vehicle VFX, synced spawn

Signatures verified from the 1.30.164014 sources. Full narrative: `dayz-1-30-particles.md`.

`proto native bool IsHeadlessOrDedicatedServer();` — `exp\scripts\scripts\3_Game\Global\Game.c:1136` (comment at `:1132-1135`: also true for headed dedicated servers).

`ParticleManager.GetInstance()` creates the global pool only when `!g_Game.IsHeadlessOrDedicatedServer()` (`ParticleManager.c:63-75`). (until 1.29: `!IsDedicatedServer()`.)

Synced effecter API (existed in 1.29; 1.30 ceiling dust is a new caller):

```
static int CreateParticleServer(vector pos, EffecterParameters parameters);
static void ReinitParticleServer(int effecterID, EffecterParameters parameters);
static void ReactivateParticleServer(int effecterID);
```

`CreateParticleServer` lived in 1.29; 1.30 ceiling dust (`DustEffectCeilingHandlerSynced`) is the new high-traffic caller.

```
// EffectParticle surface + runtime override (1.30)
void SelectFromSurface(string surface);              // leftover; vehicle VFX use SurfaceInfo
void SelectFromSurface(SurfaceInfo surfaceInfo);
void ParticleParamsOverride(notnull ParticleParamsOverrideData data);

class ParticleParamsOverrideData {
    ref TFloatArray m_FloatModifiers;  // [0]=speed, [1]=weight in vehicle dust/contact
    void ClearAll();
};
```

`Surface.GetStepsParticleID` / `GetWheelParticleID` are `[Obsolete("1.30: ...")]` wrappers around `SurfaceInfo.GetByName(name).GetStepParticleId()` / `GetWheelParticleId()`.

`VehicleVFXComponent` (`VehicleVFXComponent.c:96`): `RegisterEffect(EVehicleVFXEffect, typename, VehicleVFXDataParams)`, `RegisterEffectGroup(...)`, `GetParticleParamsOverrideData`, `GetEffectGroupParticleParamsOverrideData`. Enums in `EVehicleVFXTypes.c`.

`EffWheelSmoke.SetSurface(string)` is `[Obsolete("1.30: use SelectFromSurface instead")]`.
