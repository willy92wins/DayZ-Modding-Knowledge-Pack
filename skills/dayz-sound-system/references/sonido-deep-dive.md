# 02 — DayZ sound system (Enfusion/Enforce Script)
> Deep-dive verificado contra vanilla v1.24 scripts + prior art real. 2026-06-06.
> Line numbers re-checked on 1.30.164200 (2026-10-28), 1.30.164289 (2026-11-09) and 1.30.164423 (2026-12-05); a cite labelled 1.29 is the 1.29 line.
> `Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Everything cited from it here is `source_verified` — config or script text read offline — never `runtime_verified`.

---

## Resumen ejecutivo

DayZ Enfusion sound system has two cleanly separated layers:

1. **Config (no-script):** `CfgSoundShaders` + `CfgSoundSets` in `config.cpp`. Defines which audio file plays, at what volume, and how it attenuates with distance. Engine resolves everything automatically in 3D.
2. **Script API:** `EffectSound` / `SEffectManager` (client-only). Server CANNOT play sounds directly; network variables + `OnVariablesSynchronized` are used to synchronize audio in multiplayer.

For a rolling stone (LF_RollingStone): simplest approach is defining a SoundSet in config, and triggering it from client (`PlaySoundSet` / `SEffectManager.PlaySoundOnObject`) within already synchronized events (for example `OnVariablesSynchronized`, or upon receiving local contact).

---

## 1. Audio pipeline

### Formatos
- **Supported format:** `.ogg` (Vorbis) and `.wav`. In practice **all mods use `.ogg`**; IMP and armory files go as `.ogg` without extension in config paths (engine infers it).
- **WSS:** proprietary Bohemia compressed sound format; in DayZ Standalone mods use `.ogg` directly.
- Samples are referenced **without extension** in `CfgSoundShaders`, e.g.: `"IMPWMODPart2\Weapons\Automatic\F2000\Sounds\F2000_close"` — [IMPWMODPart2\Weapons\Automatic\F2000\Sounds\config.cpp:24].

### Where files live in a mod
```
MiMod/
├── Sounds/           ← archivos .ogg
├── config.cpp        ← CfgSoundShaders, CfgSoundSets
└── scripts/          ← lógica Enforce Script
```
Paths in `samples[]` are relative to mod root (same as model paths).

---

## 2. Config verificada

### CfgSoundShaders

Defines a sound "shader": which audio file(s), volume, range, and attenuation curve.

**Propiedades verificadas** [IMPWMODPart2\Weapons\Automatic\Sounds\config.cpp]:

| Property | Type | Description |
|---|---|---|
| `samples[]` | array of `{path, weight}` pairs | List of samples; the second number is a **relative** weight, not a share of 1 |
| `volume` | float | Linear gain, **not a percentage**: `0.56234133` is −5 dB, i.e. `10^(dB/20)` |
| `range` | float | Maximum distance in meters where audible — inherited with the base, declare only from scratch |
| `rangeCurve[]` | array of `{distance, factor}` pairs | Distance attenuation curve — ditto |
| `rangeCurve` | string | Predefined curve name (e.g. `"closeShotCurve"`) |

**Real example** (shader without inheritance, with inline curve):
```cpp
class IMP_SoundShaderMid
{
    samples[] = {{"IMPWMODPart2\Weapons\Automatic\Sounds\Rifle1Mid", 1}};
    volume = 0.56234133;
    range = 1500;
    rangeCurve[] =
    {
        {0,   0.2},
        {50,  1},
        {300, 0},
        {1500,0}
    };
};
```
[IMPWMODPart2\Weapons\Automatic\Sounds\config.cpp:27-36]

**Example with vanilla base inheritance** (cleanest way for mods):
```cpp
class base_closeShot_SoundShader;   // forward-declare la base vanilla
class IMP_F2000_closeShot_SoundShader: base_closeShot_SoundShader
{
    samples[] = {{"IMPWMODPart2\Weapons\Automatic\F2000\Sounds\F2000_close", 1}};
    volume = 0.8;
};
```
[IMPWMODPart2\Weapons\Automatic\F2000\Sounds\config.cpp:22-26]

**Inherited shader: two fields are enough.** A shader that inherits a vanilla base needs only `samples[]` and `volume`; range, attenuation curve, frequency and 3D processing come from the base. In one weapon pack, 1,542 shaders declare 716 `volume` and **zero** `range`, `rangeCurve` or `frequency`; 1,521 of them derive from `reloadWeapon_SoundShader` or its `reloadWeaponINT_SoundShader` twin and the other 21 from a crossbow, closure, character or rifle base (Moon: core2/audio/overrides/weapons/config.cpp:30-38). Declare `range`/`rangeCurve` only when the class has no base, as in the IMPWMOD example above. The side effect is a distance budget you get for free: new foley plays exactly as far as vanilla, nothing leaks further.

**Two layers per event: dry plus interior tail.** Weapon handling is built as pairs, and both names go in `soundShaders[]`:

- `MyMod_<Gun>_<event>_SoundShader : reloadWeapon_SoundShader` → `<gun>\handling\<event>.ogg`
- `MyMod_<Gun>_<event>_TailInterior_SoundShader : reloadWeaponINT_SoundShader` → `<gun>\handling\tail\<event>_tail_Interior.ogg`

The `INT` base is the interior-processing one in this mod; whether vanilla pairs its handling shaders the same way was not checked here. The tail shader normally declares nothing but `samples[]` — 692 tail shaders in that pack, 15 with a `volume` (Moon: core2/audio/overrides/weapons/config.cpp:35-38). Nothing in the mod's scripts chooses between dry and tail — no `TailInterior` name appears in any `.c` file — so the choice is the engine's. The tree repeats the idea for the rest of the foley — `meleehits\<family>_weapon_hits\`, `hits\bullet\`, `hits\arrow\`, `hits\melee\<family>\` — 2,300 ogg in that one pack.

**`volume` is linear gain: `10^(dB/20)`.** Not a percentage. Every value the pack writes is one of thirteen, each the dB round-trip rounded to 7 decimals:

| dB | −6 | −5 | −4 | −3 | −2.5 | −2 | −1 | 0 | +1 | +2 | +3 | +4 | +5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gain | .5012 | .5623 | .6310 | .7079 | .7499 | .7943 | .8913 | 1.0 | 1.1220 | 1.2589 | 1.4125 | 1.5849 | 1.7783 |

`0.7943282` (−2 dB) is 450 of those 716 lines; values above 1 are normal (+5 dB = ×1.78), and 35 lines sit at +2 dB. The same encoding drives `CfgSounds` (a bunker door at `1.4125376` = +3 dB, Moon: core2/audio/overrides/doors/config.cpp:25) and pickup shaders (`0.63095737` = −4 dB, Moon: core2/audio/overrides/pickup/config.cpp:26); the 450-of-716 count is in the weapons config (Moon: core2/audio/overrides/weapons/config.cpp:33). Decide the level in dB and convert once: the `0.56234133` in the example above is −5 dB.

**One file per count is a statistical illusion.** `samples[]` draws at random on every play, so a block of N files is the only script-free way to vary a sound "by how much of something happened" — and nothing in the config ties a take to a count: the SKS clip reload ships eleven takes (`clip_shell_1..11`, Moon: core2/audio/overrides/weapons/config.cpp:5652-5656) and several chamber loads five (`chamber_load`, `_2`..`_5`, Moon: core2/audio/overrides/weapons/config.cpp:5591). A block that long is a variation pool, not a lookup table: any "more shells, longer click" match the player hears is statistical. Most shaders stay at one sample (1,493 of 1,542); 22 use three, 15 use four. Do not document it as "one click per bullet".

**The weight is relative, and a silent sample can be a candidate.** Only the ratio between weights matters, which gives a volume-free way to thin a layer: seven real samples at weight 1 plus the same muted ogg at weight 60 and again at 1 → the layer is heard 7/68 ≈ 10 % of the steps (Moon: core2/audio/overrides/infected_movement/config.cpp:4701). One wet layer in the same pack goes the other way, ten samples at `0.01` against a single `0.9`, so the real one plays 0.9/1.0 = 90 % (Moon: core2/audio/overrides/infected/config.cpp:161). The muted file is a real ogg shipped in the pack (`footstep\shoes\shared\empty.ogg`), not a broken path.

### CfgSoundSets

Groups shaders into a "set" that script references by string name.

**Minimum verified properties:**

| Property | Description |
|---|---|
| `soundShaders[]` | Array of CfgSoundShaders names to combine |

**Additional properties** (inherited from base, [UNVERIFIED in decompiled mod vanilla — see Bistudio]): `sound3DProcessingType`, `volumeCurve`, `spatial`.

**Ejemplo real** (heredando de base vanilla):
```cpp
class CfgSoundSets
{
    class Rifle_Shot_Base_SoundSet;   // forward-declare base vanilla
    class IMP_F2000_Shot_SoundSet: Rifle_Shot_Base_SoundSet
    {
        soundShaders[] = {
            "IMP_F2000_closeShot_SoundShader",
            "IMP_F2000_midShot_SoundShader",
            "IMP_F2000_distShot_SoundShader"
        };
    };
};
```
[IMPWMODPart2\Weapons\Automatic\F2000\Sounds\config.cpp:39-45]

**Simple SoundSet without inheritance** (for items, alarms, etc.):
```cpp
class CfgSoundSets
{
    class LFRS_Roll_SoundSet
    {
        soundShaders[] = {"LFRS_Roll_SoundShader"};
    };
};
```
[UNVERIFIED — pattern deduced from prior art; one shader suffices for simple effects]

**`volumeFactor` is the set-level mixer.** It multiplies the whole set after the shader gains — the "this weapon is too loud" knob, as opposed to `volume` inside a shader, which is "this sample is too loud". 43 sets in one pack use it and only two values appear: `0.7` (38 sets, the whole M14 and SV98 handling blocks) and `0.5` (5, Vikhr). Those are also the sets that list a single shader instead of the usual dry+tail pair, so `volumeFactor` does part of the work the missing layer would do (Moon: core2/audio/overrides/weapons/config.cpp:8614-8618).

**Impact sets are a cross product.** Throwables and items use one family of shaders per item (`Impact_Item_<item>_SoundShader`: backpack, bones, clock, default, grenade, gun, pills, Water) and one per surface (`Impact_Surface_<surface>_SoundShader`: ground, glass, metal, wood, foliage, ice, snow, textile, plastic, organic, water splash). A set then names `Impact_<item>_<surface>_SoundSet` and lists two shaders — item layer plus surface layer — so 8 + 11 shaders cover 127 sets, nine of which add a third debris-style shader (Moon: core2/audio/overrides/impact/config.cpp:157-161). Adding an item or a surface is one shader plus a generator over the grid, not 127 hand-written sets.

### Ammo impacts (CfgAmmo)

`CfgAmmo` carries the impact audio of every projectile, written as **two** layers that reference each other:

- legacy per-material arrays — `soundGroundSoft1[] = {"path", 0.6, 1, 50}`: path, **gain**, pitch, max distance in metres;
- `hit*` selection arrays — `hitGroundSoft[] = {"soundGroundSoft1", 0.125, ...}`: the legacy **array names**, with weights that add up to 1 (8 × 0.125) (Moon: core2/audio/overrides/ammo/config.cpp:172-190).

The `hit*` entry names one `sound*` array and gives it a weight; that array holds the file and its four parameters, so a surface needs both halves written. How the engine consumes the pair internally is not visible in the vanilla scripts. The pack writes the same eight ground samples twice, once as `soundDefault1..8[]` and `soundGroundSoft1..8[]`, then once as `hitDefault[]` and `hitGroundSoft[]` (Moon: core2/audio/overrides/ammo/config.cpp:52-67; Moon: core2/audio/overrides/ammo/config.cpp:174-186). Distances in that file: ground 50 m, metal 80 m, ground-hard 60 m, glass 70 m, foliage 40 m, body 20 m. Melee uses the same shape with six body variants (`0.166×5 + 0.17`), and its `hitDefault[]` points at the **concrete** samples, so any surface without a material mapping sounds like concrete (Moon: core2/audio/overrides/ammo/config.cpp:924-934).

**`SoundSetsGroundHits`: surface material → SoundSet.** Inside `CfgAmmo`, this class maps the surface material name to the set played when a casing or projectile lands: `default[]` as fallback plus 79 materials — `asphalt_ext`, `asphalt_int`, `cp_broadleaf_dense1`, `gravel_small_ext`, `fresh_water_ext`, `metal_thin_mesh_ext`, `wood_planks_int` — of which 12 are Sakhal (`sakhal_snow`, `sakhal_ice_sea`, `sakhal_volcanic_red`, `sakhal_hotwater`…). `_ext`/`_int` pairs are the outdoor/indoor variants. `Bullet_Base` (39 mm shell sets) and `Shotgun_Base` (12ga sets) carry the same table — `Shotgun_Base` with one extra key, `water_int` — and only the set names change, so it is a per-base table: override it once per base and every calibre inherits it (Moon: core2/audio/overrides/ammo/config.cpp:192-274).

**The impact gain goes above 1.** `Bolt_Base` (arrows and bolts) carries its ground samples at gain **10** and its metal samples at **7**, where bullets use 0.6, while its snow/ice hits stay at 1: the author picked the two materials that should stand out, not the projectile (Moon: core2/audio/overrides/ammo/config.cpp:635-658). Values above 1 are legal in the config; whether the mixer clamps them has not been measured — the pack relies on them being loud.

**Silencing a field without deleting it.** Three idioms from one base class, each leaving the rest of the class working:

- `soundFly[] = {"", 9.999997e-09, 1};` — empty path plus a 1e-8 gain (how a float zero gets written) kills the bullet whizz;
- `supersonicCrackNear[] = {};` and `supersonicCrackFar[] = {};` — an empty array plays nothing but keeps the key defined (Moon: core2/audio/overrides/ammo/config.cpp:275-276);
- the crack moves to sets instead: `soundSetSuperSonic[]` naming `SuperSonicCrack_SoundSet` + `SuperSonicCrackTail_SoundSet` (Moon: core2/audio/overrides/ammo/config.cpp:35,191).

Empty or zeroed silences that path while the set-based path still resolves. Whether the engine clamps the 1e-8 gain to 0 is untested; the mod depends on it.

**Melee `_Heavy`: same samples, hotter mix, `hitAnimation = 1`.** `MeleeKnife_Heavy` inherits `MeleeKnife` and keeps its material samples; only the numbers move — `soundConcrete1[]` 0.5 → 1.0, foliage and water 0.5 → 1.0, plastic 0.35 → −3 dB (0.70794576), and the body hit swaps the file to `..._body_heavy_1` at −5 dB (0.56234133) while damage goes 15 health / 17 shock → 20 / 25 (Moon: core2/audio/overrides/ammo/config.cpp:15560). Separately from audio, `hitAnimation = 1` — set on 78 classes of that file, 0 on three — is what makes a close-combat hit play the full-body reaction: vanilla reads it as an int and only when the damage type is `CLOSE_COMBAT` (4_world/entities/dayzplayerimplement.c:1500-1502). Reusing the material samples is the cheap half; the heavier body file is the half that reads as "heavy".

### CfgSounds (legacy)

`CfgSounds` is the older, separate table: no shaders, no sets, one four-field tuple per class, and the class **name** is what a building config calls from `soundOpen`/`soundClose`:

```cpp
class CfgSounds
{
    class default;
    class doorAirlockClose: default   // {path, volume (linear gain), pitch, distance in m}
    { sound[] = {"MyMod\...\airlock_door_close", 1.4125376, 1, 50}; };
};
```

That is why replacing a vanilla building's door sounds means declaring a `CfgSounds` class with the name the building already asks for. One pack declares 245 `door*` classes (Open and Close families, `_1.._N` variants); pitch is 1 in all of them, the radius is 30 m in 217, 50 m in the 18 bunker/airlock doors, 40 m in 6 and 20 m in 4, and the gain ranges from `0.22387211` (−13 dB) to `3.5481339` (+11 dB) — the same dB encoding as the shaders (Moon: core2/audio/overrides/doors/config.cpp:23-27). The class name, not the path, is the contract: a mod that renames `doorAirlockClose` gets a silent door and no error.

### Voice: `CfgSoundTables > CfgVoiceSoundTables`

Voice is a third structure, not `CfgSoundSets`: one lookup table per **event**, one subclass per **headgear state**. A pack that overrides character voice declares 44 tables (`cough`, `pain`, `Drowning`, `eating_boxfood`, `exhaustedBreath`, `meleeAttack`…) × 5 categories `None / Metalhelmet / Gasmask / Motohelmet / Gag` — 220 blocks, each with `category = "..."` and a one-element `soundSets[]` (Moon: core2/audio/overrides/voice/config.cpp:3673-3700).

The sets follow `<event>_<voice>_<state>_SoundVoice_Char_SoundShader` for voices `male_1 male_2 female_1 female_2 uni` × states *none / gasmask / greathelmet / motohelmet* (plus `male_2_gag`), recorded under `remotevoice\Characters\voice\<voice>_<state>\`. 546 shaders mirror vanilla names one for one and 220 sets group them, which is why the override is invisible unless you diff the names (Moon: core2/audio/overrides/voice/config.cpp:636-640).

### Search keys: the names the engine builds

Naming is the lookup key. The engine assembles a name from the action, the surface and the character type, then searches the config; one wrong token and the override never fires and nothing is logged. Reconstructed from a pack that overrides hundreds of them:

- player steps: `<action>_<surface>_Char_SoundSet`, action ∈ `walkErc walkRasErc runErc runRasErc sprintErc landFootErc landFeetErc scuffErc walkCro runCro jumpErc walkProne runProne step_ladder…`
- infected steps: same scheme with suffix `_Zmb_Soundset` (lowercase s), plus a footwear layer `_bare / _boots / _sneakers`;
- shoe-only layer: `<action>_shoes_Char_SoundSet`;
- falls: `bodyfall_<type>_<surface>_Char_SoundSet`, type ∈ *none* hand hand_light roll rollHard slide;
- clothing: `Cloth_<Back|Body>_<action>_<material>_Soundset`;
- impacts: `Impact_<item>_<surface>_SoundSet`.

(Moon: core2/audio/overrides/Characters/movement/footstep/config.cpp:1135; Moon: core2/audio/overrides/impact/config.cpp:157)

### CfgSoundCurves / CfgSound3DProcessingTypes

- `CfgSoundCurves`: defines volume curves by name (e.g. `"closeShotCurve"`). Vanilla bases exist; mods reference them. [UNVERIFIED in decompiled scripts — only references by name in prior art config].
- `CfgSound3DProcessingTypes`: configures HRTF processing, occlusion, reverb. [UNVERIFIED — not found in studied prior art].

---

## 3. Script API verificada

### Tipos core (scripts/3_game/sound.c)

```
enum WaveKind
{
    WAVEEFFECT, WAVEEFFECTEX, WAVESPEECH, WAVEMUSIC,
    WAVESPEECHEX, WAVEENVIRONMENT, WAVEENVIRONMENTEX,
    WAVEWEAPONS, WAVEWEAPONSEX, WAVEATTALWAYS, WAVEUI
}
```
[scripts\3_game\sound.c:1-14]

**`SoundParams`** — loads and validates a SoundSet by name:
```
class SoundParams
{
    void SoundParams(string name);
    proto native bool Load(string name);
    proto native bool IsValid();
    proto string GetName();
}
```
[scripts\3_game\sound.c:137-144]

**`SoundObjectBuilder`** — builds a SoundObject with environment variables:
```
class SoundObjectBuilder
{
    void SoundObjectBuilder(SoundParams soundParams);
    SoundObject BuildSoundObject();                        // llama g_Game.GetSoundScene().BuildSoundObject
    proto native void AddEnvSoundVariables(vector position);
    proto native void AddVariable(string name, float value);
}
```
[scripts\3_game\sound.c:82-108]

**`SoundObject`** — representa la fuente 3D:
```
class SoundObject
{
    proto native void SetParent(IEntity parent, int pivot = -1);
    proto native void SetPosition(vector position);
    proto native void SetKind(WaveKind kind);
    proto native void SetOcclusionObstruction(float occlusion, float obstruction);
}
```
[scripts\3_game\sound.c:111-134]

**`AbstractWave`** — handle to playing sound:
```
class AbstractWave
{
    proto void Play();
    proto void Stop();
    proto void Loop(bool setLoop);
    proto void SetVolumeRelative(float value);    // 0.0–1.0 relative to shader max
    proto void SetFadeInFactor(float volume);
    proto void SetFadeOutFactor(float volume);
    proto void SetDoppler(bool setDoppler);
    proto float GetLength();
    proto float GetCurrPosition();
    proto bool IsHeaderLoaded();
    AbstractWaveEvents GetEvents();               // accede a ScriptInvokers de eventos
}
```
[scripts\3_game\sound.c:155-230]

**`AbstractWaveEvents`** — lifecycle ScriptInvokers:
```
class AbstractWaveEvents
{
    ref ScriptInvoker Event_OnSoundWaveStarted;
    ref ScriptInvoker Event_OnSoundWaveStopped;
    ref ScriptInvoker Event_OnSoundWaveLoaded;
    ref ScriptInvoker Event_OnSoundWaveHeaderLoaded;
    ref ScriptInvoker Event_OnSoundWaveEnded;
}
```
[scripts\3_game\sound.c:146-153]

**`AbstractSoundScene`** — global sound engine access:
```
proto native AbstractWave Play2D(SoundObject soundObject, SoundObjectBuilder soundBuilder);
proto native AbstractWave Play3D(SoundObject soundObject, SoundObjectBuilder soundBuilder);
proto native float GetSoundVolume();
proto native void SetSoundVolume(float vol, float time);    // controla volumen GLOBAL
proto native float GetMusicVolume();
proto native void SetMusicVolume(float vol, float time);
// also: GetRadioVolume/SetRadioVolume, GetSpeechExVolume/SetSpeechExVolume
```
[scripts\3_game\sound.c:53-79]
Acceso: `g_Game.GetSoundScene()` [scripts\3_game\global\game.c:735]

### SEffectManager (scripts/3_game/effectmanager.c)

Static manager of Effects (sounds + particles). **Only exists on client** — on server `Init()` does not create sound maps.

**Verified sound methods:**

```
// Create + play at position
static EffectSound PlaySound(string sound_set, vector position,
    float play_fade_in = 0, float stop_fade_out = 0, bool loop = false);

// Create + play parented to an Object (follows object)
static EffectSound PlaySoundOnObject(string sound_set, Object parent_object,
    float play_fade_in = 0, float stop_fade_out = 0, bool loop = false);

// Create + play with pre-built SoundParams (more efficient if reused)
static EffectSound PlaySoundParams(notnull SoundParams params, vector position,
    float play_fade_in = 0, float stop_fade_out = 0, bool loop = false);

// With SoundParams cache (avoids recreating SoundParams object on each call)
static EffectSound PlaySoundCachedParams(string sound_set, vector position, ...);

// With environment variables (reverb, etc.)
static EffectSound PlaySoundEnviroment(string sound_set, vector position, ...);

// Cleanup seguro (respeta fade-out en curso)
static void DestroyEffect(Effect effect);
static bool DestroySound(EffectSound sound_effect);   // legacy alias
```
[scripts\3_game\effectmanager.c:169-256]

**WARNING:** All `Play*` methods register Effect in SEffectManager (retains `ref`). If `DestroyEffect` or `SetAutodestroy(true)` is not called, a memory leak occurs. [scripts\3_game\effectmanager.c:41-44] The worse case is not forgetting the destroy but re-creating a loop you already own — see *Long loops* below.

### EffectSound (scripts/3_game/effects/effectsound.c)

High-level wrapper over AbstractWave:

```
class EffectSound : Effect
{
    void SetSoundSet(string snd);
    void SetSoundLoop(bool loop);
    void SetSoundFadeIn(float fade_in);
    void SetSoundFadeOut(float fade_out);
    void SetSoundVolume(float volume);         // relativo 0-1
    void SetSoundMaxVolume(float volume);      // max para fade-in
    void SetSoundWaveKind(WaveKind wave_kind);
    void SetDoppler(bool setDoppler);
    void SetEnviromentVariables(bool setEnvVariables);
    bool SoundPlay();
    void SoundStop();                          // respects fade-out if configured
    bool IsSoundPlaying();
    float GetSoundWaveLength();

    // ScriptInvokers para eventos propios:
    ref ScriptInvoker Event_OnSoundWaveStarted;
    ref ScriptInvoker Event_OnSoundWaveEnded;
    ref ScriptInvoker Event_OnSoundFadeInStopped;
    ref ScriptInvoker Event_OnSoundFadeOutStarted;
}
```
[scripts\3_game\effects\effectsound.c — completo]

(since 1.30: if `m_SoundFadeInDuration > 0`, `Event_OnSoundWaveStarted` calls `SetSoundVolume(0)` to prevent a one-frame spike at full volume — `exp\scripts\scripts\3_Game\Effects\EffectSound.c:549-555`. `[EXACT]` in `references/dayz-1-30-sound.md`.)

### Object.PlaySoundSet (scripts/3_game/entities/object.c)

Convenience method on any Object to play parented:

```
bool PlaySoundSet(out EffectSound sound, string sound_set, float fade_in, float fade_out, bool loop = false);
bool PlaySoundSetLoop(out EffectSound sound, string sound_set, float fade_in, float fade_out);
bool PlaySoundSetAtMemoryPoint(out EffectSound sound, string soundSet, string memoryPoint,
    bool looped = false, float play_fade_in = 0, float stop_fade_out = 0);
bool StopSoundSet(out EffectSound sound);
```
[scripts\3_game\entities\object.c:1243-1321]

**IMPORTANT:** All have guard `if (g_Game && !g_Game.IsDedicatedServer())` — **play only on client**. [scripts\3_game\entities\object.c:1249]

(until 1.29 / continues in 1.30 for `Object.PlaySoundSet`: actual guard is in `object.c:1249`.)
(since 1.30: item/player handlers use `!g_Game.IsHeadlessOrDedicatedServer()` — `ItemSoundHandler.c:121`, `PlayerSoundManager.c:105`, `DayZPlayerCfgSounds.c:335`. New proto: `Game.c:1132-1136`. `PlaySoundSet` on `Object` did **not** migrate.)

### g_Game.CreateSoundOnObject

```
proto native SoundOnVehicle CreateSoundOnObject(Object source, string sound_name, float distance, bool looped, bool create_local = false);
proto native SoundWaveOnVehicle CreateSoundWaveOnObject(Object source, SoundObject soundObject, AbstractWave soundWave);
```
[scripts\3_game\global\game.c:691-692]

`SoundOnVehicle` is an Entity class (not EffectSound):
```
class SoundOnVehicle extends Entity
{
    proto native float GetSoundLength();
};
```
[scripts\3_game\entities\soundonvehicle.c:1-4]

This method exists and differs from SEffectManager — used internally for vehicles. For item mods, `SEffectManager.PlaySoundOnObject` is preferred.

### Script category volume control

`AbstractSoundScene` exposes setters for global volume by category (Sound, Music, Radio, SpeechEx, VOIP). **There is NO per-sound-instance API beyond `SetVolumeRelative` on AbstractWave or `SetSoundVolume` on EffectSound.** [scripts\3_game\sound.c:64-75]

### Long loops: create once, mix by volume, never stop/start

Anything that lasts longer than a few seconds (storm, engine bed, ambient) must be created once and then mixed, because `SoundPlay()` builds a new wave on every call and forgets the previous one (`3_game/effects/effectsound.c:199-212`). A stop/start pair whose stop is still inside a fade-out leaves the old wave playing forever at a volume no handle controls any more — that is the bug this pattern documents, a loop still heard after the event ended (Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:5-7).

The shape: `SEffectManager.CreateSound(set, pos, 0, 0, true)` → `SetAutodestroy(false)` → `SetSoundVolume(0)` → `SoundPlay()`; from then on a per-frame `SetSoundVolume()` toward the target, the step being `timeslice / fade_seconds`. Two loops (outside, inside) cross-fade against each other, so the player never hears a restart, and teardown is a single path: volumes to zero, `SetSoundFadeOut(0)`, `SoundStop()`, `DestroyEffect()` (Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:505-577). Re-apply the volume every frame if a fade-in is configured, or the engine's own fade-in overrides yours.

### Script one-shots: the camera decides the `WaveKind`

A one-shot that belongs to an entity (ramp-up, mechanism, hit) is an `EffectSound` built by hand rather than `PlaySoundOnObject` when the 3D processing has to depend on where the listener is: one set, two `WaveKind`s — `WAVEEFFECT` while the camera is inside the vehicle and `WAVEEFFECTEX` otherwise, the same split vanilla vehicle scripts use (`4_world/entities/vehicles/carscript.c:1377-1387`). Build the object, `SetSoundSet`, `SetAutodestroy(true)`, then `SetParent(this)`, `SetPosition(ModelToWorld(local))` **and** `SetLocalPosition(local)` so it follows the entity, `EffectRegister()`, `SoundPlay()` (Moon: moonrover/scripts/4_World/entities/vehicles/moonbuggy.c:210-228). `SetAutodestroy(true)` is what keeps a repeated one-shot from leaking.

### Event audio: tiered pulse plus a pad that defends itself

A timed event needs two very different sounds with two different lifetimes.

**Pulse.** The server owns cadence and intensity, the client owns the audio. Resolve tier and volume once from intensity — `tier` is far/mid/near at the 0.33 and 0.66 thresholds, `volume = lerp(0.35, 1.0, intensity)` — send both as one RPC pair, and on the client `SEffectManager.PlaySoundOnObject(setFor(tier), player, 0, 0, false)` → `SetParent(player)` → `SetSoundAutodestroy(true)` → `SetSoundVolume(volume)` (Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:213-239; Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:408-420). Different sets per tier, not one set at three volumes: the near recording is a different take. The reschedule adds jitter so the pulses never lock into a metronome.

**Pad.** A 13-minute bed has to survive respawn, disconnect and an event that ends early. Give it a fixed tick (1 s) that re-checks every level instead of reacting to one transition — still active, player alive, same character, not in the teleport area, age under the cap, wave actually started within 30 s, wave finished on its own, fade-out overran — and a single `Stop(why)` that only starts a fade with `SetSoundAutodestroy(true)` so `SEffectManager` finishes the job, plus a hard destroy on mission finish (Moon: moonsdc/scripts/5_Mission/MoonDustPadClient.c:50-162). The pad also holds ambient music down while it plays and releases it on every exit path; that mutual exclusion is the only reliable way to keep two long beds from fighting.

---

## 4. Sounds on Items (ItemBase)

### ItemSoundHandler — server→client pattern

Official mechanism for triggering sounds from server and synchronizing them to clients:

1. **Declare IDs** in `SoundConstants` (or custom added ones):
   ```
   class SoundConstants
   {
       const int ITEM_PLACE        = 1;
       const int ITEM_DEPLOY_LOOP  = 2;
       const int ITEM_DEPLOY       = 3;
       const int ITEM_FOLD_LOOP    = 4;
       const int ITEM_FOLD         = 5;
       const int ITEM_ATTACH       = 6;
       const int ITEM_DETACH       = 7;
       // ... hasta ITEM_SOUNDS_MAX = 63
   }
   ```
   [scripts\3_game\constants.c:423-464] [scripts\4_world\entities\itembase.c:116]

2. **Registrar soundsets** en `InitItemSounds()`:
   ```
   override void InitItemSounds()
   {
       super.InitItemSounds();
       ItemSoundHandler handler = GetItemSoundHandler();
       handler.AddSound(SoundConstants.ITEM_DEPLOY, "MiMod_Deploy_SoundSet");
       // para loop:
       SoundParameters params = new SoundParameters();
       params.m_Loop = true;
       handler.AddSound(SoundConstants.ITEM_DEPLOY_LOOP, "MiMod_DeployLoop_SoundSet", params);
   }
   ```
   [scripts\4_world\entities\itembase.c:4420-4437]

3. **Disparar desde servidor** (o SP):
   ```
   StartItemSoundServer(SoundConstants.ITEM_DEPLOY);           // one-shot
   StopItemSoundServer(SoundConstants.ITEM_DEPLOY_LOOP);       // para loop
   ```
   [scripts\4_world\entities\itembase.c:4440-4507; 1.29 :4468-4498]

4. **Client reception.** On 1.30 by RPC: the server queues every sound started in a frame and sends them in one `RPC_ITEM_SOUND_PLAY`, a stop is one `RPC_ITEM_SOUND_STOP`, and `ItemBase.OnRPC` calls `PlayItemSoundClient`/`StopItemSoundClient` on the client. [scripts\4_world\entities\itembase.c:4440-4484, 4499-4507, 2800-2829] On 1.29 it went through `OnVariablesSynchronized`; 1.30 keeps that path only as `LegacyItemSoundSync()`, for a class that calls it from its own `OnVariablesSynchronized` [scripts\4_world\entities\itembase.c:3297-3314]:
   ```
   // 1.29 ItemBase.OnVariablesSynchronized (automatic if using handler):
   if (m_SoundSyncPlay != 0)
       m_ItemSoundHandler.PlayItemSoundClient(m_SoundSyncPlay, m_SoundSyncSlotID);
   if (m_SoundSyncStop != 0)
       m_ItemSoundHandler.StopItemSoundClient(m_SoundSyncStop);
   ```
   [1.29 scripts\4_world\entities\itembase.c:3319-3332]

**Used network variables (1.29, and the 1.30 legacy path):** `m_SoundSyncPlay` (int), `m_SoundSyncStop` (int), `m_SoundSyncSlotID` (int). Cleared 100ms later via `CallLater`. [1.29 scripts\4_world\entities\itembase.c:4468-4508; on 1.30 only `LegacyStopItemSoundServer`, itembase.c:4487-4497]

**Documented limitation (1.29):** Can only synchronize one sound play and one stop at a time (a single int). For two simultaneous sounds, a second sync variable would be needed. [scripts\4_world\classes\soundhandlers\itemsoundhandler.c:19-20] On 1.30 the comment is unchanged, but the RPC queue sends every sound started in the same frame.

### PlaySoundSet directly on client

For objects already on client (e.g. local action feedback):
```
EffectSound m_RollSound;
PlaySoundSet(m_RollSound, "LFRS_Roll_SoundSet", 0, 0.5, true);  // loop con fade-out 0.5s
// ...
StopSoundSet(m_RollSound);
```
[scripts\3_game\entities\object.c:1243-1321]

---

## 5. Synchronization patterns (Multiplayer Gotcha)

**Audio IS client-only.** Server does not have `SEffectManager` or `Play*`. Patterns to synchronize:

| Pattern | Mechanism | Typical usage |
|---|---|---|
| `StartItemSoundServer` | Network variable + OnVariablesSynchronized | Items: deploy, place, looped deploy |
| `PlaySoundSet` in `OnVariablesSynchronized` | Existing network variable | Sound upon item state change |
| AnimEvent (bind in anim config) | Engine processes automatically on client | Footsteps, player actions |
| Direct `SEffectManager.PlaySound*` | Only in `#ifndef SERVER` or explicit guard | Local effects, impacts |

**For LF_RollingStone:** rolling sound can be triggered on client upon detecting object motion (speed > threshold), as `OnVariablesSynchronized` already receives synchronized position. No server needed for audio.

### The audio arrives before the damage that goes with it

When one event both plays a sound and hurts somebody, the two travel by different roads — an RPC the client runs on receipt, a health value replicated on the next sync tick. The @Moon author states that split explicitly (Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:29-32); it was not measured in game. On that reading the client can hear the hit before the shock or recoil reaction that is supposed to explain it, and on a bad tick they read as two unrelated events.

Two ways out:

- **Hold the audio back.** Resolve the pair (tier, volume) once, send the damage immediately and schedule the audio with `CallLater(offset_ms)`: a positive offset lets the shock land on the same frame as the sound, `0` means same server frame, audio first (Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:29-32). Resolve the pair *before* the split, or the two halves describe different moments (Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:212-239).
- **Let the damage carry the sound** when the damage is already computed client-side; then there is nothing to synchronise.

The mod keeps that offset as a per-effect constant (0 s), i.e. it accepts the audio-first order instead of hiding it. Pick the value per effect by ear; there is no globally correct one.

---

## 6. Player sounds

### PlayerSoundManagerBase

```
const float SOUNDS_HEARING_DISTANCE = 50;    // constante global

enum eSoundHandlers { STAMINA, HUNGER, INJURY, THIRST, COUNT }

class PlayerSoundManagerBase
{
    ref SoundHandlerBase m_Handlers[MAX_HANDLERS_COUNT];
    void RegisterHandler(SoundHandlerBase handler);
    SoundHandlerBase GetHandler(eSoundHandlers id);
}
```
[scripts\4_world\classes\soundhandlers\playersoundmanager.c:2-55]

Handlers separados: `StaminaSoundHandler`, `HungerSoundHandler`, `InjurySoundHandler`, `ThirstSoundHandler`, `FreezingSoundHandler`. Cada uno extiende `SoundHandlerBase`.

### Player footsteps

Handled in `DayZPlayerImplement.OnStepEvent`:
- Reads `DayZPlayerType.GetStepSoundLookupTable()` → surface table → soundset
- Builds `SoundObjectBuilder` with environment variables
- Calls `g_Game.GetSoundScene().Play3D(so, sob)` directly
- **Executes only on client** (`#ifndef SERVER`) [scripts\4_world\entities\dayzplayerimplement.c:3331-3346+]

#### The other half: `CfgSoundTables.CfgStepSoundTables`

`OnStepEvent` asks the engine for a set; the table it asks is config. `CfgStepSoundTables` holds one lookup table per action *and* per footwear layer — `walkErc_Char_LookupTable`, `runErc_…`, `landFeetErc_…`, `jumpErc_Bare_Zmb_LookupTable`, `walkErc_Boots_Zmb_LookupTable` — and each entry is `surface = "<material name>"` plus `soundSets[]`. A mod adds a surface by declaring the table again with only its new entries: the class merges with the vanilla one, so nothing has to be copied (Moon: data/surfaces/config.cpp:244-265). That also means a surface is never added in one place — three surfaces cost 65 tables × 3 = 195 entries in that pack (Moon: data/surfaces/config.cpp:788-793). This is the half that explains "I painted the ground and the footsteps are still vanilla".

#### Surface coverage: players and infected are separate trees

Adding a surface for players is half the job: steps are looked up per character type (`_Char_SoundSet` vs `_Zmb_Soundset`) in different tables, so the infected need their own entries, sets and shaders. In one pack 937 `Moon_*_Zmb_SoundShader` classes are declared and **226 are never referenced** by any `soundShaders[]` in the whole mod: the entire `en_deforested` surface (21 shaders — seven action families × bare/boots/sneakers), the 21 `_add_` extra layers, and single stragglers such as `Moon_landFeetErc_cloth_Zmb_SoundShader` (Moon: core2/audio/overrides/infected_movement/config.cpp:1407). No `walkErc_en_deforested_bare_Zmb_Soundset` exists, so on that ground the player gets the new foley and the infected keep the vanilla step.

Before shipping, diff the declared shader names against every name listed in a `soundShaders[]`, case-insensitive, across all configs of the mod. An unreferenced shader is silent, costs a file and logs nothing.

#### Silencing or replacing one animation sound event

Vanilla animation events reach script through `OnStepEvent` (players) and `ProcessSoundEvent` (item, vehicle, carrier), both carrying a type, a string and an integer id. The integer is the handle: filter it and return without calling `super` and that one event is mute while everything else keeps working — no config, no shader, no other sound touched. A mid-air aiming mod drops the landing ids (its own constant plus two vanilla ones) for as long as a fall release lasts (Moon: moongrav/scripts/4_World/MoonAirAim.c:143-152).

The same hook substitutes instead of silencing: an id range that belongs to a borrowed animation (the seat sounds of another vehicle) is looked up in a script-side table and played as a different set, and `super` is skipped only when the table answered — `"none"` swallows the event, no entry lets vanilla have it (Moon: moonltv1/scripts/4_World/LTV1.c:1651-1675). Two details worth copying: the filter is on the id *range*, and the replacement plays through `PlaySoundOnObject` behind a `!g_Game.IsDedicatedServer()` guard.

#### Remote voice: one set family, headgear picks the variant

Muffling a remote player by what they wear needs no set per voice type. Two item config properties drive it — `soundVoiceType` (the category name) and `soundVoicePriority` — read once per type and cached; the mask and headgear slots are compared by priority, the higher one wins, empty falls back to `none` (Moon: core2/scripts/4_World/MoonRemoteVoice.c:253-300). The chosen category selects a set from a per-event table keyed by category, with `none` as fallback, and the set plays through a hand-built `SoundObjectBuilder` with two extra variables — `male` and `female`, the player's voice type in one and 0 in the other — so one set carries every voice and the shader picks by variable (Moon: core2/scripts/4_World/MoonRemoteVoice.c:336-371). `SoundParams` are cached per set name and reused, and the whole path is guarded by "not the controlled player": local voice stays vanilla's.

### Archivos relevantes
- `scripts/4_world/entities/manbase/dayzplayer/dayzplayercfgsounds.c` — [UNVERIFIED exact existence, path deduced from vanilla structure]
- Voice/VON sounds: `AbstractSoundScene.SetSpeechExVolume` + WaveKind.WAVESPEECHEX
- (since 1.30: path exists as `exp\scripts\scripts\4_World\Entities\ManBase\DayZPlayer\DayZPlayerCfgSounds.c`. Attachment/particle sound registration uses `IsHeadlessOrDedicatedServer()` at `:335`.)
- (since 1.30: path exists as `exp\scripts\scripts\4_World\Entities\ManBase\DayZPlayer\DayZPlayerCfgSounds.c`. Attachment/particle sound registration uses `IsHeadlessOrDedicatedServer()` at `:335`.)

### HEAVY_BREATHING (since 1.30)

New `EPlayerSoundEventID.HEAVY_BREATHING` (`PlayerSoundEventHandler.c:38`), registered with `RegisterState(new HeavyBreathEvent1())` (`:99`). Class `HeavyBreathEvent1` in `HeavyBreathEvents.c:21-27` with `m_SoundVoiceAnimEventClassID = 907`. Vanilla fires it from silicosis (`Silicosis.c:105`). `[EXACT]`: `references/dayz-1-30-sound.md`.

---

## 7. Music: DynamicMusicPlayer

Complete ambient/contextual music system on client:

```
class DynamicMusicPlayer
{
    void SetCategory(DynamicMusicPlayerCategoryPlaybackData playbackData);
    void RegisterDynamicLocation(notnull Entity caller, int locationType, float locationSize);
    void UnregisterDynamicLocation(notnull Entity caller);
}

enum EDynamicMusicPlayerCategory
{
    NONE, MENU, CREDITS, TIME,
    LOCATION_STATIC, LOCATION_STATIC_PRIORITY, LOCATION_DYNAMIC
}
```
[scripts\3_game\systems\dynamicmusicplayer\dynamicmusicplayer.c:81-303]

**Playback interno:** usa `SoundObjectBuilder` + `g_Game.GetSoundScene().Play2D(soundObject, soundBuilder)` con `WaveKind.WAVEMUSIC`. [scripts\3_game\systems\dynamicmusicplayer\dynamicmusicplayer.c:511-538]

**Fade-out:** implemented via `AbstractWave.SetFadeOutFactor(volume)` on 0.2s tick. [scripts\3_game\systems\dynamicmusicplayer\dynamicmusicplayer.c:574-580]

**For mods:** a dynamic location can be registered (e.g. event zone) with `RegisterDynamicLocation`, playing `LOCATION_DYNAMIC` tracks when player enters. Track is a normal SoundSet with `WaveKind.WAVEMUSIC`.

(since 1.30: `RegisterDynamicLocation` remains in `DynamicMusicPlayer.c:289`. Each world instantiates its `DynamicMusicPlayerRegistry*` — Nasdara in `missionBase.c:130-132`. Static rectangular zones: `RegisterTrackLocationStaticMultiRectangle` (`DynamicMusicPlayerRegistry.c:224`, calls in `DynamicMusicPlayerRegistryNasdara.c:39-67`). 15 DAY/DUSK/DAWN/NIGHT time tracks, not hourly (`:71-93`). `DynamicMusicPlayerTimeOfDay.Translate` maps MORNING/NOON/AFTERNOON→DAY and EVENING→NIGHT (`DynamicMusicPlayer.c:1053-1070`).)

**Own TIME tracks: replace the registry.** Static trigger boxes are one way in; the other is replacing the playlist from inside. `override protected void RegisterTracksTime()` reassigns `m_TracksTime` to a fresh array and calls `RegisterTrackTime("<set>")` once per track, each one a normal SoundSet (Moon: moonmisc/scripts/3_Game/MoonMusicRegistry.c:5-21). Pacing does not change — one track every 6-10 minutes, per the mod's own note about the vanilla TIME category — because only the list is replaced, not the category rules. Install it in a `modded MissionBase.InitialiseWorldData()` **after** `super`: read the world name with `g_Game.GetWorldName(name)`, lowercase it, and if it matches your world assign `m_DynamicMusicPlayerRegistry = new MyRegistry()`, leaving vanilla's in place otherwise (Moon: moonmisc/scripts/5_Mission/MoonMusicHook.c:4-13). This is the hook that gets music playing "any time of day" without placing a single location box. The mod's own comment claims vanilla has no case for its world name and silently falls back to the Chernarus playlist: that is the author's reading of the engine, not something verified here.

**Measured ambient-music levels.** The twelve TIME sets sit between `volumeFactor = 0.0309` and `0.0389` — 3-4 % of a shader that itself is `volume = 1`, `range = 1` — with `frequencyFactor 1`, `loop 0`, `spatial 0`, `doppler 0` and `sound3DProcessingType = "none"` (Moon: moonmisc/config.cpp:203-246). The loading theme is the exception: `volumeFactor = 1` on the set, `volume = 0.34` on the shader (Moon: moonmisc/config.cpp:118-122). Quiet shader plus tiny set factor is what keeps music under the ambience without fighting the music slider. Reusable detail: the `nightside` theme and the loading jingle are the **same** `.ogg`, stored in `sounds\` rather than `sounds\music\`, so eleven files cover twelve sets (Moon: moonmisc/config.cpp:89-91).

**One gate for all ambient music: `OnNextTrackSelected`.** `PlayTrack` is private, but every category reaches it through one virtual: `override protected void OnNextTrackSelected(track, waitTime)` — return without `super` and no track starts, in any category, for as long as the flag is set (Moon: moonsdc/scripts/3_Game/MoonSDCMusic.c:35-43). To stop what is already playing, build a `DynamicMusicPlayerCategoryPlaybackData` with the current category and `m_FadeOut = true` and call `SetCategory()`: that resets the pending queue and ramps the current track out over the category's own fade-out duration, with no track handling of your own (Moon: moonsdc/scripts/3_Game/MoonSDCMusic.c:47-56). It is the clean way for a scripted event to take the music bed and hand it back.

---

## 8. NoiseSystem

```
class NoiseSystem
{
    proto void AddNoise(EntityAI source_entity, NoiseParams noise_params,
        float external_strenght_multiplier = 1.0);
    proto void AddNoisePos(EntityAI source_entity, vector pos, NoiseParams noise_params,
        float external_strenght_multiplier = 1.0);
    proto void AddNoiseTarget(vector pos, float lifetime, NoiseParams noise_params,
        float external_strength_multiplier = 1.0);
    proto native float GetEnvironmentNoiseReduction(vector pos); // desde 1.30; Noise.c:13
}

class NoiseParams
{
    proto native void Load(string noise_name);        // loads from CfgNoises by name
    proto native void LoadFromPath(string noise_path); // path completo
}
```
[scripts\3_game\noise.c:1-23]

Acceso: `g_Game.GetNoiseSystem()` [scripts\3_game\global\game.c:738]

### How it feeds AI

En `DayZPlayerImplement.AddNoise`:
```
void AddNoise(NoiseParams noisePar, float noiseMultiplier = 1.0)
{
    if (noisePar != null)
        g_Game.GetNoiseSystem().AddNoise(this, noisePar, noiseMultiplier);
}
```
[scripts\4_world\entities\dayzplayerimplement.c:3255-3259]

(until 1.29: Multiplier is reduced with rain/wind via `NoiseAIEvaluate.GetNoiseReduction(g_Game.GetWeather())`.)
(since 1.30: obsolete. `GetEnvironmentNoiseReduction(pos)` is AI source of truth (`Noise.c:13`). `GetNoiseReduction` / `GetNoiseReductionByWeather` are `[Obsolete]` (`SensesAIEvaluate.c:92`, `Weather.c:454`). Footsteps no longer pass weather multiplier: `GetNoiseMultiplier(this)` (`DayZPlayerImplement.c:3477-3479`). Infected `AddNoise` carries no weather (`ZombieBase.c:597-600`). `class AIParams` adds snow/fog/wind/sandstorm (`exp\dz\DZ\data\aiconfigs\config.cpp:19-27`). Do not pass a multiplier that already includes weather: engine attenuates natively and you would duplicate reduction.)
Footsteps use noise types loaded from `DayZPlayerType.GetNoiseParamsLandLight()/LandHeavy()`. Gunfire uses `class NoiseShoot { strength = 82; type = "shot"; }` in weapon config [IMPWMODPart2\Weapons\Automatic\MCXSpear\config.cpp:73-77].

`AddNoiseTarget` allows creating a noise "decoy" at a fixed position with duration — useful for stun grenades or decoys.

**For LF_RollingStone:** if infected should react upon rolling, call `g_Game.GetNoiseSystem().AddNoise(this, noiseParams)` from item script (server) with a `NoiseParams` loaded from config.

---

## 9. Environment control (SoundControllerOverride)

```
proto native void SetSoundControllerOverride(string controllerName, float value, SoundControllerAction action);
proto native void MuteAllSoundControllers();
proto native void ResetAllSoundControllers();
```
[scripts\3_game\sound.c:38-48]

Available controllers (documented in proto comment):
`rain, night, meadow, trees, hills, houses, windy, deadBody, sea, forest, altitudeGround, altitudeSea, altitudeSurface, daytime, shooting, coast, waterDepth, overcast, fog, snowfall, caveSmall, caveBig`

---

## 10. What DOES NOT exist / typical confabulations

| Common confabulation | Verified reality |
|---|---|
| `GetGame().CreateSoundOnObject(obj, "MiSoundSet", ...)` for everything | Exists but returns `SoundOnVehicle`, NOT `EffectSound`. Name is soundset string, not file path. Prefer `SEffectManager.PlaySoundOnObject`. [game.c:692] |
| `SEffectManager` on server | **DOES NOT exist** — `Init()` is only called on client [effectmanager.c:507-515]. On server only `InitServer()` exists for particles. |
| Global script volume of a specific sound | No `SetMasterVolume`-type API for individual instances beyond `SetVolumeRelative(0-1)` in `AbstractWave`. Shader "volume" is fixed in config. |
| `OnSoundEvent` or automatic callback in ItemBase | NO such override exists. Item sounds are activated manually via `StartItemSoundServer` or `PlaySoundSet`. |
| `PlaySoundSet` working on server | Has guard `!g_Game.IsDedicatedServer()` — **silent on DS**. [object.c:1249] |

(since 1.30: that row remains true for `Object.PlaySoundSet`. Handlers also use `IsHeadlessOrDedicatedServer()`. Do not use `GetNoiseReductionByWeather()` in new code.)

| Public `DynamicMusicPlayer.PlayTrack(string)` | The `PlayTrack` method is **private**. Public API is `SetCategory`. [dynamicmusicplayer.c:511] |
| Multiple simultaneous sounds with `StartItemSoundServer` | Up to 1.29, only 1 play + 1 stop synchronizable at a time, one sync variable each (1.29 `itembase.c:4472-4475`, `:4493-4494`). Since 1.30 the server queues every sound started in a frame and sends them in one `RPC_ITEM_SOUND_PLAY` [itembase.c:4440-4452, 4468-4482]; each stop is its own `RPC_ITEM_SOUND_STOP` [itembase.c:4499-4506]. The handler comment that states the limit was not updated [itemsoundhandler.c:19-20]. |

---

## 11. Mod recipes

### A. Simple sound on an item (without server synchronization)
```cpp
// config.cpp
class CfgSoundShaders
{
    class LFRS_Roll_SoundShader
    {
        samples[] = {{"MiMod\Sounds\roll_loop", 1}};
        volume = 1.0;
        range = 40;
        rangeCurve[] = {{0,1},{20,0.8},{40,0}};
    };
};
class CfgSoundSets
{
    class LFRS_Roll_SoundSet
    {
        soundShaders[] = {"LFRS_Roll_SoundShader"};
    };
};
```
```c
// Script: on item (client only)
EffectSound m_RollSound;

void StartRolling()
{
    if (!g_Game.IsDedicatedServer())
        PlaySoundSet(m_RollSound, "LFRS_Roll_SoundSet", 0.1, 0.5, true);
}

void StopRolling()
{
    if (!g_Game.IsDedicatedServer())
        StopSoundSet(m_RollSound);
}
```

### B. Synchronized sound server→client (ItemSoundHandler pattern)
```c
// Add custom ID in subclass or reuse SoundConstants

override void InitItemSounds()
{
    super.InitItemSounds();
    GetItemSoundHandler().AddSound(SoundConstants.ITEM_PLACE, "LFRS_Impact_SoundSet");
}

// From server upon detecting impact:
StartItemSoundServer(SoundConstants.ITEM_PLACE);
// Client plays it in OnVariablesSynchronized automatically.
```

### C. Dynamic contextual music
```c
// Register music zone when item enters game (from client/server):
DynamicMusicPlayer dmp = GetGame().GetMission().GetDynamicMusicPlayer(); // [NO VERIFICADO - acceso exacto]
dmp.RegisterDynamicLocation(this, DynamicMusicLocationTypes.CONTAMINATED_ZONE, 100.0);
// Al destruirse:
dmp.UnregisterDynamicLocation(this);
```

### D. Noise for infected AI
```c
// On server, upon rolling / impacting:
NoiseParams np = new NoiseParams();
np.Load("Footstep_Heavy");    // nombre de CfgNoises vanilla o custom
g_Game.GetNoiseSystem().AddNoise(this, np, 2.0);  // multiplicador x2
```

(since 1.30: do not multiply that `2.0` by a script-calculated weather reduction; the engine already attenuates natively at the coordinate.)

### E. Looping 2D sound that no entity owns (menu theme, ambience)

No parent, no position: a static class holds the `AbstractWave` and the missions pump it. `Start()` checks the static handle first (so it is idempotent), then `new SoundParams(set)` → `IsValid()` → `SoundObjectBuilder` → `BuildSoundObject()` → `SetKind(WaveKind.WAVEMUSIC)` → `g_Game.GetSoundScene().Play2D(so, sob)` → `Loop(false)` → `Play()`; `Stop()` drops the handle (Moon: moonmisc/scripts/3_Game/MoonLoadingScreen.c:12-34). The 4 s fade is not an engine feature: a state variable starts at 1.0 and `Update(timeslice)` subtracts `timeslice / 4.0` per frame, applies `SetVolumeRelative(fade)` and stops the wave at 0 (Moon: moonmisc/scripts/3_Game/MoonLoadingScreen.c:41-60). The `Update` must be pumped from **every** mission the wave can outlive — the login queue widget's `Update`, `MissionMainMenu.OnUpdate`, `MissionGameplay.OnUpdate` — because the wave survives the screen change that created it (Moon: moonmisc/scripts/5_Mission/MoonLogoutMusic.c:1-31).

For an ambience bed instead: `MissionGameplay.OnInit` queues `CallLater(StartAmbient, 1000)` — a fixed one-second delay before the first `Play2D` — and `StartAmbient` repeats the same path with `WaveKind.WAVEEFFECT` and `Loop(true)`, keeping the wave in a mission member (Moon: core2/scripts/5_Mission/mission/missiongameplay.c:5-34).

### F. Three path checks nothing else does for you

1. **Check that every `samples[]` path resolves.** 64 of 2,648 paths in one movement config point at files that are not there — the `walkerc_`/`runerc_` layers under `shoes\shared`, `shoes\boots` and `shoes\sneakers` (`shoes\shared` holds nothing but `empty.ogg`) plus `cp_grass_tall\bare\scufferc_` — so those layers are mute (Moon: core2/audio/overrides/Characters/movement/footstep/config.cpp:1102). A silent layer looks exactly like a mixing decision.
2. **Vanilla audio is referenced, not copied.** Sounds the author did not record keep the `dz\` prefix (`dz\sounds\weapons\hits\bullet\Snow_01`), 348 references in one ammo config, while his own files live under his own root (Moon: core2/audio/overrides/ammo/config.cpp:36).
3. **The path belongs to the right thing.** The crossbow's distant-tail shader points at `firearms\CZ75\CZ75_tail_interior` and inherits a silenced-pistol base — a copy-paste that passes every existence check and still sounds wrong (Moon: core2/audio/overrides/weapons/config.cpp:1367-1370).

---

## 12. DayZ 1.30 — radios, vegetation, destructor

Detalle `[EXACT]` en `references/dayz-1-30-sound.md`.

- **Radio / bunker:** `TransmitterBase.SOUND_BUNKER_STATIC_NOISE`; `UseBunkerStaticNoise()` = `IsTunedToBunkerFrequency() && SOUND_BUNKER_STATIC_NOISE != ""` (`TransmitterBase.c:4-6,135-137`). Proto in `ItemTransmitter` (`InventoryItem.c:25`). `PersonalRadio` / `BaseRadio` assign `"bunkerbroadcast_staticnoise_SoundSet"`.
- **Static vegetation:** `StaticObjectType` reads `CfgNonAIVehicles <Name> VegetationSounds` (`StaticObjectType.c:13-47`). Macro `CUSTOM_PLAYER_MOVEMENT_SOUNDSETS` in `basicDefines.hpp:310-338` (not in `:68-96`).
- **Event destructor:** `~SoundEventBase` does `if (g_Game) Stop();` (`SoundEvents.c:12-16`). Do not reimplement a 1.29 destructor in `InfectedSoundEventBase` subclasses.

---

## Fuentes

| Path | Content |
|---|---|
| `scripts\3_game\sound.c` | SoundParams, SoundObjectBuilder, SoundObject, AbstractWave, AbstractSoundScene, WaveKind |
| `scripts\3_game\effectmanager.c` | Full SEffectManager |
| `scripts\3_game\effects\effectsound.c` | Full EffectSound |
| `scripts\3_game\entities\object.c:1247` | PlaySoundSet, PlaySoundSetAtMemoryPoint |
| `scripts\3_game\entities\soundonvehicle.c` | SoundOnVehicle, SoundWaveOnVehicle |
| `scripts\3_game\global\game.c:692,735,738` | CreateSoundOnObject, GetSoundScene, GetNoiseSystem |
| `scripts\3_game\noise.c` | NoiseSystem, NoiseParams |
| `scripts\3_game\constants.c:423` | SoundConstants |
| `scripts\3_game\systems\dynamicmusicplayer\dynamicmusicplayer.c` | DynamicMusicPlayer |
| `scripts\4_world\entities\itembase.c:4420-4507` | InitItemSounds, StartItemSoundServer, StopItemSoundServer |
| `scripts\4_world\entities\itembase.c:2800-2829`, `:3297` | item sound RPCs in OnRPC, LegacyItemSoundSync (1.29: OnVariablesSynchronized dispatch, 1.29 `:3319`) |
| `scripts\4_world\classes\soundhandlers\itemsoundhandler.c` | ItemSoundHandler |
| `scripts\4_world\classes\soundhandlers\playersoundmanager.c` | PlayerSoundManagerBase |
| `scripts\4_world\entities\dayzplayerimplement.c:3263,3274` | AddNoise, OnStepEvent |
| `IMPWMODPart2\Weapons\Automatic\Sounds\config.cpp` | Prior art: CfgSoundShaders with inline rangeCurve |
| `IMPWMODPart2\Weapons\Automatic\F2000\Sounds\config.cpp` | Prior art: vanilla base inheritance |
| `IMPWMODPart2\Weapons\Automatic\MCXSpear\config.cpp:59` | Prior art: soundSetShot in weapon mode + NoiseShoot |
| `DoorLockSystem\Scripts\...\ActionUnlockDLSDoor.c:63` | Prior art: building.PlaySound / PlaySoundLoop |
| `scripts\3_game\entities\staticobjecttype.c` | StaticObjectType / VegetationSounds (1.30) |
| `scripts\4_world\entities\itembase\transmitterbase.c` | SOUND_BUNKER_STATIC_NOISE |
| `scripts\3_game\systems\dynamicmusicplayer\dynamicmusicplayerregistrynasdara.c` | Nasdara music registry |
| `references/dayz-1-30-sound.md` | `[EXACT]` 1.30 blocks |
| `Moon:` core2/audio/overrides/*/config.cpp | @Moon mod: weapons, ammo, ammo impacts, doors, voice, impact and footstep audio overrides — counted and cited by line throughout §2, §6 and §11 |
| `Moon:` moonmisc/config.cpp | @Moon mod: TIME music sets, measured `volumeFactor` 0.0309–0.0389 |
| `Moon:` core2/scripts/4_World/MoonRemoteVoice.c | @Moon mod: voice category resolved from mask/headgear priority, `male`/`female` shader variables |
| `Moon:` moonsdc/scripts/3_Game/MoonSDCMusic.c | @Moon mod: single `OnNextTrackSelected` gate for all ambient music |
| `Moon:` moonfall/scripts/5_Mission/MoonfallTrigger.c | @Moon mod: create-once loops mixed by volume, and the stop/start leak that motivated it |
| `Moon:` data/surfaces/config.cpp | @Moon mod: `CfgStepSoundTables` surface → set entries, 65 tables |
