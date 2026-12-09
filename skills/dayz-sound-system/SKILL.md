---
name: dayz-sound-system
description: "Use when: sonido DayZ, CfgSoundShaders, SoundSet, sound not playing, no sound on dedicated server, PlaySoundSet, NoiseSystem, bunker radio, HEAVY_BREATHING, GetEnvironmentNoiseReduction, IsHeadlessOrDedicatedServer, sandstorm noise, VegetationSounds. Audio is client-only. Not particles: dayz-particles; not UI: dayz-ui-development."
---

# DayZ Sound System (Enforce Script + config)

Verified reference for mod audio. Citations are `path:line` against the vanilla 1.30.164423 scripts
(first verified on v1.24, re-checked on 2026-10-28 and 2026-11-09; a cite labelled 1.29 is the 1.29 line; ±3 drift) and two real mods used as prior art (IMPWMODPart2 weapons, DoorLockSystem). The full
deep-dive with every signature lives in `references/sonido-deep-dive.md` — load it for AbstractWave
events, DynamicMusicPlayer internals, or PlayerSoundManager handlers. 1.30 cites:
`references/dayz-1-30-sound.md`.

Overriding vanilla audio and the config property tables observed in a real override pack:
`references/vanilla-sound-overrides.md`, `references/sustitucion-de-bancos-vanilla.md`,
`references/cfgsound-property-table.md`; muffling other players' voice events:
`references/voz-remota.md`.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## The one rule that explains most bugs

**Audio is client-only.** `SEffectManager.Init()` runs only on clients (`3_game/effectmanager.c:507-521`)
and `Object.PlaySoundSet` is guarded by `if (g_Game && !g_Game.IsDedicatedServer())`
(`3_game/entities/object.c:1249`). Any `Play*` call on a dedicated server is a silent no-op.
To make a sound happen "from the server", you synchronize a state change and let each client play it:
the official vehicle for that is `StartItemSoundServer` (below), or your own SyncVar +
`OnVariablesSynchronized`.
(hasta 1.29 / still on `Object.PlaySoundSet` in 1.30: the guard is `object.c:1249` —
`if ( g_Game && !g_Game.IsDedicatedServer() )`.)
(desde 1.30: item/player sound **handlers** use `g_Game.IsHeadlessOrDedicatedServer()` so headless
clients are skipped too — `ItemSoundHandler.c:121`, `PlayerSoundManager.c:105`,
`DayZPlayerCfgSounds.c:335`. Proto: `Game.c:1132-1136`. `[EXACT]`: `references/dayz-1-30-sound.md`.)

## Decision table — which API when

| Situation | Use |
|---|---|
| One-shot 3D sound at a position (client code) | `SEffectManager.PlaySound("Set", pos)` (`effectmanager.c:178+`) |
| Sound that follows an object (client code) | `SEffectManager.PlaySoundOnObject("Set", obj)` or `obj.PlaySoundSet(snd, "Set", fadeIn, fadeOut, loop)` (`object.c:1247-1325`) |
| Server-driven item sound, synced to all clients | `StartItemSoundServer(id)` / `StopItemSoundServer(id)` (`4_world/entities/itembase.c:4440-4507`) |
| Sound at a memory point of the model | `PlaySoundSetAtMemoryPoint(...)` (`object.c:1294+`) |
| Animation-bound audio (footsteps, gestures) | AnimEvents in the anim config — engine plays them client-side automatically |
| Building door/alarm | `building.PlaySound/PlaySoundLoop` (native on Building; prior art DoorLockSystem `ActionUnlockDLSDoor.c:63,73`) |
| Make AI/infected hear something | `g_Game.GetNoiseSystem().AddNoise/AddNoisePos/AddNoiseTarget` (`3_game/noise.c:1-26`) — server side |
| Ambient music zone | `DynamicMusicPlayer.RegisterDynamicLocation` (`dynamicmusicplayer.c:289`) |
| (since 1.30) Per-world static music boxes | Subclass `DynamicMusicPlayerRegistry` and `RegisterTrackLocationStaticMultiRectangle` (`DynamicMusicPlayerRegistryNasdara.c:39-67`, wired `missionBase.c:143-145`) |
| (since 1.30) Radio tuned to bunker frequency | Set `SOUND_BUNKER_STATIC_NOISE` on the transmitter; `IsTunedToBunkerFrequency()` (`TransmitterBase.c:6,135-137`, proto on `ItemTransmitter` in `InventoryItem.c:25`) |
| (since 1.30) Per-bush / static vegetation footsteps | `CfgNonAIVehicles <class> VegetationSounds` via `StaticObjectType` (`StaticObjectType.c:13-47`); macro `CUSTOM_PLAYER_MOVEMENT_SOUNDSETS` (`basicDefines.hpp:310-338`) |
| Impact audio of a projectile, casing or surface (`CfgAmmo`) | `references/sonido-deep-dive.md` § *Ammo impacts (CfgAmmo)* — legacy arrays + `hitXxx[]` + `SoundSetsGroundHits` |
| Door / building sound of a vanilla building (`CfgSounds`) | `references/sonido-deep-dive.md` § *CfgSounds (legacy)* — class name is the contract |
| Remote voice muffled by mask/helmet | `references/sonido-deep-dive.md` § *Voice* + §6 *Remote voice* |
| Long loop (storm, engine bed, ambience) | `references/sonido-deep-dive.md` §3 *Long loops* — create once, mix by volume |
| Mute or replace one vanilla animation event | `references/sonido-deep-dive.md` §6 *Silencing or replacing one animation sound event* |
| Own music playlist without trigger boxes | `references/sonido-deep-dive.md` §7 *Own TIME tracks* — subclass `DynamicMusicPlayerRegistry` |

Cleanup matters: every `SEffectManager.Play*` registers a ref; call `SEffectManager.DestroyEffect(eff)`
or set autodestroy, or you leak (`effectmanager.c:41-44`).

## Config: CfgSoundShaders + CfgSoundSets

Files: `.ogg` (universal in mods) or `.wav`; referenced **without extension** by convention, relative to
the mod root (real example: `samples[] = {{"IMPWMODPart2\Weapons\Automatic\Sounds\Rifle1Mid", 1}}`). The
@Moon pack writes both forms, extension-less under `core2` and with `.ogg` under `core/audio/overrides`;
see the `samples[]` row under "What does NOT exist" — whether the `.ogg` form resolves was not tested in
game.

```cpp
// config.cpp — minimal working pair (pattern from real mod, IMPWMODPart2 ...\Sounds\config.cpp:27-36)
class CfgSoundShaders
{
    class MyMod_Roll_SoundShader
    {
        samples[]    = {{"MyMod\Sounds\roll_loop", 1}};   // {path-no-extension, random weight}
        volume       = 1.0;
        range        = 40;                                 // meters
        rangeCurve[] = {{0, 1}, {20, 0.8}, {40, 0}};       // inline attenuation curve
        // or: rangeCurve = "closeShotCurve";              // reference a vanilla CfgSoundCurves name
    };
};
class CfgSoundSets
{
    class MyMod_Roll_SoundSet
    {
        soundShaders[] = {"MyMod_Roll_SoundShader"};
    };
};
```

Cleaner for variants: inherit a vanilla base via forward declaration (real example,
`IMPWMODPart2\Weapons\Automatic\F2000\Sounds\config.cpp:22-45`):
```cpp
class base_closeShot_SoundShader;                      // forward-declare vanilla base
class My_closeShot_SoundShader : base_closeShot_SoundShader
{
    samples[] = {{"MyMod\Sounds\my_close", 1}};
    volume    = 0.8;
};
class CfgSoundSets
{
    class Rifle_Shot_Base_SoundSet;                    // forward-declare vanilla base
    class My_Shot_SoundSet : Rifle_Shot_Base_SoundSet
    {
        soundShaders[] = {"My_closeShot_SoundShader", "My_midShot_SoundShader", "My_distShot_SoundShader"};
    };
};
```
SoundSet properties beyond `soundShaders[]` (`sound3DProcessingType`, `distanceFilter`, `volumeCurve`,
`spatial`, `frequencyFactor`, `delay`, `playTrigger`…) do exist on vanilla bases, and their literal values
are readable in an override pack: the Moon footstep sets write `character3DProcessingType` +
`BaseFootsteps_AttenuationFilter` + `footstepsAttenuationCurve`, the infected sets
`infected3DProcessingType` + `infectedAttenuationCurve`
(Moon: core2/audio/overrides/Characters/movement/footstep/config.cpp:1135-1143)
(Moon: core2/audio/overrides/infected/config.cpp:2049-2057). The full list with values is in
`references/cfgsound-property-table.md`; inheriting a vanilla base is still the cheaper route for a new
sound.

**Replacing vanilla audio in place — no script, no new name.** `CfgSoundSets` and `CfgSoundShaders`
merge by class name, so declaring `class <exact vanilla name>` with your own `soundShaders[]` re-points
every weapon, item or character that holds that name as a string. The members you declare win, the rest
of the vanilla class stays. A whole sound-override PBO can ship no `CfgWeapons` at all: this one
re-declares `RifleOnBack_walkErc_L_Soundset` with its own shader over the vanilla 3D block
(Moon: core2/audio/overrides/Characters/movement/attachment/weapon/config.cpp:49-58), and its weapon pack
re-declares 851 vanilla-named sets that inherit the forward-declared `baseCharacter_SoundSet`
(Moon: core2/audio/overrides/weapons/config.cpp:6915-6921). Copy the vanilla name byte for byte, name the
owning addon in `requiredAddons[]` and forward-declare every vanilla class you inherit — the two silent
failures and the `iterior` typo are in `references/sustitucion-de-bancos-vanilla.md`.

**Layered gunshot: one shader per distance band.** Range values in metres, all `volume = 1` except the
mechanical layer: pistols 40 close / 200 mid / 600 dist, 30/150 for the interior pair
(Moon: core/audio/overrides/cz75/config.cpp:22-51); rifles 80/600/1800 with the mech layer at 20 m and
`volume = 0.9` (Moon: core/audio/overrides/m16/config.cpp:22-57); with a kit, 20 close / 100 mid / 300
dist (Moon: core/audio/overrides/cz75/config.cpp:57-100). The set then carries `frequencyFactor = 0.7` —
a ~30 % pitch drop of the whole bank, 95 sets of this pack's override folders do it — with `spatial = 1`,
`doppler = 0`, `loop = 0` (Moon: core/audio/overrides/cz61/config.cpp:113-141). To make a suppressed shot
"silent", drop layers instead of lowering volume: the pro AKSU set keeps only the mech shader, the
home-made one close + mech (Moon: core/audio/overrides/kas74u/config.cpp:167-196).

**Inherit a vanilla shader, not only a set.** The forward-declaration trick works one level down: pick a
vanilla *shader* whose recorded level and reach fit, inherit it and write only `samples[]`; the template's
`volume` and `range` come along, so a new recording lands at the author's level without guessing. `loop`
and the 3D-processing trio (`sound3DProcessingType`, `distanceFilter`, `volumeCurve`) are set properties,
not shader ones: to keep those, inherit the vanilla *set* as well, which this mod does one level up
(Moon: moonmiscaudio/config.cpp:777-784 for the two fire shaders, :1314-1321 for the matching sets).

**Silencing a vanilla layer from config, without deleting anything.**

- `soundShaders[] = {}` on a re-declared set: the name stays valid, so the weapon keeps referencing it and
  nothing errors, but it resolves to silence. Used on every `shell_12ga_*` / `shell_39mm_*` set (`_int`
  included), the grenade tails and the CZ61 tail/slapback sets
  (Moon: moonmiscaudio/config.cpp:1150-1313) (Moon: core/audio/overrides/cz61/config.cpp:151-166).
- `volumeFactor = 0` alone on the vanilla set — no shader list needed; 19 wind/insect/meadow/fly sets are
  muted this way (Moon: core/config.cpp:680-790).
- `class CfgEnvSounds { soundSetEnvironment[] = {}; };` removes the per-terrain ambience list outright
  (Moon: core/config.cpp:791-794).

All three are global: every map that loads the addon loses those layers. That is a total-conversion
tool, not a quality-of-life tweak.

**Auditing shader ↔ set references.** A config compiles when a set names a shader that does not exist —
the set simply never plays. This pack's rover keeps `moonbuggy_Engine_Failed_Start_SoundShader` in a set
while the shader is defined nowhere, so the failed-start sound is silent with no error
(Moon: moonrover/sounds/config.cpp:286-292); the opposite direction shows the other waste, a shader
nobody references, `Moon_Zmb_WetLayer_SoundShader`
(Moon: core2/audio/overrides/infected/config.cpp:159-161). Two greps, one per direction, catch both
before a build.

**Volume is linear, so +5 dB is exactly 1.778.** To lift one layer above its shader's base level write
`volume = 1.7782794` (`20*log10(1.7782794) = 5.00`); the RD704 far tail uses that number while its
interior tail declares no `volume` and inherits the vanilla shader's
(Moon: moonrd704/config.cpp:61-69). The second value of every `samples[]` pair is the randomisation
weight, never a volume.
- What a full replacement pack looks like on disk (13,489 ogg, footstep naming, empty.ogg): `knowledge/dayz-audio-pack-layout.md`.

## Script API core (`3_game/sound.c`, `3_game/effects/effectsound.c`)

- `SoundParams("SetName")` → validates/loads a SoundSet (:137-144).
- `SoundObjectBuilder(params)` → `AddEnvSoundVariables(pos)` / `AddVariable(name, val)` →
  `BuildSoundObject()` (:82-108).
- `SoundObject.SetParent(entity)` / `SetPosition(pos)` / `SetKind(WaveKind.X)` (:111-134). With a
  parent, `SetPosition` is in the parent's model space: set it before `Play3D` (recipe A2).
- Play: `g_Game.GetSoundScene().Play3D(so, sob)` / `Play2D(...)` (:53-79; access `game.c:735`).
- `AbstractWave` handle: `Play/Stop/Loop(bool)/SetVolumeRelative(0..1)/SetFadeInFactor/
  SetFadeOutFactor/SetDoppler/GetLength/GetCurrPosition` + `GetEvents()` ScriptInvokers
  (Started/Stopped/Loaded/HeaderLoaded/Ended) (`3_game/sound.c:146-230`). `SetFrequency` takes a pitch factor,
  not Hz (recipe A2).
- `EffectSound` (high-level wrapper): `SetSoundSet/SetSoundLoop/SetSoundFadeIn/Out/SetSoundVolume/
  SoundPlay/SoundStop/IsSoundPlaying` + its own invokers — what `PlaySoundSet` returns.
  (desde 1.30: if `m_SoundFadeInDuration > 0`, `Event_OnSoundWaveStarted` calls `SetSoundVolume(0)`
  so the first frame is silent — `EffectSound.c:549-555`. `[EXACT]`: `references/dayz-1-30-sound.md`.)
- `WaveKind` enum: WAVEEFFECT, WAVEEFFECTEX, WAVESPEECH, WAVEMUSIC, WAVEENVIRONMENT, WAVEWEAPONS,
  WAVEATTALWAYS, WAVEUI... (:1-14) — controls mixer category (and thus user volume sliders).
- Global category volumes only: `AbstractSoundScene.SetSoundVolume(vol, time)/SetMusicVolume/...`
  (:64-75) — there is no per-instance "master volume" beyond `SetVolumeRelative`.

**Player audio: `soundAttType` vs `soundImpactType`.** Two independent axes on clothing, bags and
helmets. `soundAttType` is the *attachment sound category*: `GetAttachmentSoundType()` returns it, and the
engine uses it as a key — into `CfgSoundTables > CfgAttachmentSoundTables`, where each category names the
clothing-rustle sets that gear emits on its own (`4_world/entities/dayzplayerimplement.c:2137-2154`), and
into the boots/body switches (`"Sneakers"`, `"Boots"`, `"LeatherJacket"`, `:3132-3161`). A suit declares
`"LeatherJacket"`, a backpack `"Outdoor"` (Moon: core/gear/spacesuit_default/config.cpp:66)
(Moon: core/clothing/bag_emsp/config.cpp:41). `soundImpactType` names the *material* used for the item's
impact sounds — a helmet declares `"plastic"` (Moon: core/gear/helmet_default/config.cpp:126). Editing one
does nothing to the other.

A custom attenuation is a `CfgSoundEffects > AttenuationsEffects > <name>` entry with up to two EQ
stages plus an optional echo; vanilla ships `HouseAttenuation`, `CarAttenuation` and `FlashbangAttenuation`
in exactly that shape (`Equalizer0`, `Equalizer1`, `Echo`). The Moon helmet attenuation boosts 120 Hz to 1.6,
keeps 800 Hz at 0.22, drops 2 kHz to 0.12 and 6 kHz to 0.05, and adds a short echo —
`center[] = {120,800,2000,6000}`, `bandwidth[] = {2,2,1.2,1}`, `gain[] = {1.6,0.22,0.12,0.05}`, echo
wet/dry 0.15, feedback 0.12, delay 32 (Moon: core/config.cpp:632-658). It is switched on script-side, on the
wearer's own client: `player.SetMasterAttenuation("<name>")` on wear and `SetMasterAttenuation("")` off, as
vanilla does for the burlap sack (`4_world/entities/itembase/clothing/burlapsackcover.c:87`, `:55`) — not via
`soundAttType`, which is a sound-table key. The Moon entry itself is defined and referenced nowhere.

## Server→client item sound (the official pattern)

1. Register sets in `InitItemSounds()` (`itembase.c:4420-4437`):
```c
override void InitItemSounds()
{
    super.InitItemSounds();
    ItemSoundHandler handler = GetItemSoundHandler();
    handler.AddSound(SoundConstants.ITEM_DEPLOY, "MyMod_Deploy_SoundSet");
    SoundParameters params = new SoundParameters();
    params.m_Loop = true;
    handler.AddSound(SoundConstants.ITEM_DEPLOY_LOOP, "MyMod_Loop_SoundSet", params);
}
```
2. Fire from server: `StartItemSoundServer(SoundConstants.ITEM_DEPLOY)` /
   `StopItemSoundServer(SoundConstants.ITEM_DEPLOY_LOOP)` (`itembase.c:4440-4506`).
3. Client side is automatic. On 1.30 the server queues every sound started in a frame and sends them
   in one `RPC_ITEM_SOUND_PLAY` (`itembase.c:4440-4482`), a stop goes as `RPC_ITEM_SOUND_STOP`
   (`:4499-4506`), and `ItemBase.OnRPC` plays them on the client (`:2800-2828`). On 1.29
   `OnVariablesSynchronized` dispatched `m_SoundSyncPlay/m_SoundSyncStop` to
   `PlayItemSoundClient/StopItemSoundClient` (1.29 `itembase.c:3319-3332`); on 1.30 that path runs only
   in a class whose `OnVariablesSynchronized` calls `LegacyItemSoundSync()` (`:3297-3312`).

Limits: int IDs up to `ITEM_SOUNDS_MAX = 63` (`4_world/entities/itembase.c:116`; the vanilla IDs are in `3_game/constants.c:422-464`). On 1.29 only ONE play + ONE
stop could be in flight per sync tick (`4_world/classes/soundhandlers/itemsoundhandler.c:19-20`), and the
sync vars were cleared ~100 ms later via CallLater; on 1.30 the queue sends several sounds in one RPC, and
the handler's comment, unchanged, describes only the legacy path.

For non-item state sounds, the generic pattern is the same: server sets a SyncVar → client plays in
`OnVariablesSynchronized` (remote clients never see one-frame server states otherwise).

## NoiseSystem (AI hearing)

```c
// 3_game/noise.c:1-26 — server side
g_Game.GetNoiseSystem().AddNoise(entity, noiseParams, multiplier);      // at entity
g_Game.GetNoiseSystem().AddNoisePos(entity, pos, noiseParams, mult);    // at position
g_Game.GetNoiseSystem().AddNoiseTarget(pos, lifetimeSec, noiseParams);  // positional DECOY with duration
NoiseParams np = new NoiseParams();  np.Load("name_in_CfgNoises");      // or LoadFromPath
```
(hasta 1.29: Rain/wind reduce effective noise via `NoiseAIEvaluate.GetNoiseReduction(g_Game.GetWeather())`
(used by player steps, `4_world/entities/dayzplayerimplement.c:3250-3254`).)
(desde 1.30: climate is native. Query `GetGame().GetNoiseSystem().GetEnvironmentNoiseReduction(pos)`
— `exp\scripts\scripts\3_Game\Noise.c:13`. `GetNoiseReduction` / `GetNoiseReductionByWeather` are
`[Obsolete]` (`SensesAIEvaluate.c:92`, `Weather.c:454`). Player steps pass only
`NoiseAIEvaluate.GetNoiseMultiplier(this)` (`DayZPlayerImplement.c:3477-3479`). Infected
`AddNoise(this, sound_event.m_NoiseParams)` has no weather multiplier (`ZombieBase.c:597-600`).
Tune rain/snow/fog/wind/sandstorm in `class AIParams` (`exp\dz\DZ\data\aiconfigs\config.cpp:19-27`).
Do not also multiply `AddNoise` by a script weather factor — native attenuation would double-dampen.)
Weapon shots define
`class NoiseShoot { strength = 82; type = "shot"; }` in the weapon config (real example
`IMPWMODPart2\Weapons\Automatic\MCXSpear\config.cpp:73-77`). `AddNoiseTarget` is the tool for
distraction devices: infected investigate a position that has no entity.

## Environment sound controllers

`SetSoundControllerOverride(name, value, action)` / `MuteAllSoundControllers()` /
`ResetAllSoundControllers()` (`3_game/sound.c:38-48`). Controller names (from the proto docs): rain,
night, meadow, trees, hills, houses, windy, deadBody, sea, forest, altitudeGround, altitudeSea,
daytime, shooting, coast, waterDepth, overcast, fog, snowfall, caveSmall, caveBig.

## What does NOT exist / classic confabulations

| Confabulation | Reality |
|---|---|
| `SEffectManager` works on server | Client-only; `InitServer()` exists for particles, not sound (`effectmanager.c:507-521`) |
| `PlaySoundSet` audible on dedicated server | Guarded no-op (`object.c:1249`) — sync state instead |
| `GetGame().CreateSoundOnObject(...)` returns EffectSound | Returns `SoundOnVehicle` entity (`game.c:692`; class `3_game/entities/soundonvehicle.c:1-4`) — legacy, prefer SEffectManager |
| `DynamicMusicPlayer.PlayTrack("...")` | Private; public API is `SetCategory(...)` + `RegisterDynamicLocation` (`dynamicmusicplayer.c:511,289`) |
| `OnSoundEvent` override on ItemBase | Does not exist — use ItemSoundHandler or PlaySoundSet manually |
| Several simultaneous synced sounds via StartItemSoundServer | Up to 1.29, one play + one stop per sync, one sync variable each (1.29 `itembase.c:4472-4475`, `:4493-4494`). Since 1.30 the sounds started in one frame go in one `RPC_ITEM_SOUND_PLAY` (`itembase.c:4440-4452`, `:4468-4482`); the handler comment (`itemsoundhandler.c:19-20`) still states the old limit |
| Per-sound master volume API | Only `SetVolumeRelative(0..1)` per wave; shader `volume` is fixed config |
| samples[] with file extension | Both forms appear in one pack: `"Moon\core\audio\gasp_beep"` and `"Moon\moonsdc\sounds\sdc_pad.ogg"` (Moon: core/config.cpp:663) (Moon: moonsdc/config.cpp:91-96). Extension-less stays the convention; an extension is not a forbidden character in the path, but whether it resolves was not tested in game — a silent sample is usually a wrong *name* or a missing file |

(desde 1.30: the `PlaySoundSet` row above is still true for `Object.PlaySoundSet`. Item/player
**handlers** additionally skip headless via `IsHeadlessOrDedicatedServer()`. Do not write
`GetNoiseReductionByWeather()` into new mods — `[Obsolete]`; use `GetEnvironmentNoiseReduction(pos)`
or `AIParams`.)

## Recipes

**A. Local loop tied to movement (e.g. rolling object) — pure client**
```c
EffectSound m_RollSound;
void UpdateRollAudio()                          // call from client-side update
{
    bool moving = GetVelocity(this).Length() > 0.5;
    if (moving && !m_RollSound)
        PlaySoundSet(m_RollSound, "MyMod_Roll_SoundSet", 0.1, 0.5, true);   // loop
    else if (!moving && m_RollSound)
        StopSoundSet(m_RollSound);              // respects fade-out
}
```
Position is already replicated to clients, so no server involvement is needed for the audio itself.

**A2. The same loop built by hand, to set its pitch** (measured in game, DayZ 1.30.164014 Exp,
LFSkateboard R1e, 2026-10-07) [EXACT][CLAIM-SOUND-HANDBUILT-LOOP-POSITION-130]. `EffectSound` holds
its wave in the protected `m_SoundWaveObject` (`3_game/effects/effectsound.c:23`), so to call
`AbstractWave.SetFrequency` on a roll loop the project built the loop itself: `SoundParams`, then
`SoundObjectBuilder` with `AddEnvSoundVariables`, `BuildSoundObject`,
`SetKind(WaveKind.WAVEEFFECTEX)`, `SetParent` on the player and `g_Game.GetSoundScene().Play3D`. The
loop played (its header loaded, and the script logged it) but was barely audible, while one-shots of
the same character sound bases played through `PlaySoundSet` were loud. With a parent, the position
of a `SoundObject` is in the parent's model space, and `EffectSound` always sets it right before its
own `Play3D`: it calls `SetCurrentLocalPosition` at `:172`, just before `Play3D` at `:173`, and its
override of `SetCurrentLocalPosition` passes the position to `m_SoundObject.SetPosition`
(`:746-754`). The hand-built loop set no position, and sat far from the rider. What fixed it:
`SetPosition` on the sound object after `SetParent` and before `Play3D`, with a small offset in the
parent's model space (the project used 0.1 m up). Lines of 1.30.164.200; 1.29 has the same code, the
override at `:742-750`.

[EXACT][CLAIM-SOUND-WAVE-FREQUENCY-FACTOR-130] `GetFrequency()` of that wave, a playing OGG loop,
returned 1.0: `SetFrequency` takes a factor, a pitch multiplier, not a frequency in Hz. Set it
relative to `GetFrequency()` once `IsHeaderLoaded()` is true. The run called both; their lines in
`3_game/sound.c` were not read for this note.

**B. Server-triggered impact sound** — register a set in `InitItemSounds()`, call
`StartItemSoundServer(id)` from the server event (e.g. `EOnContact`), done.

**C. Distraction noise (server)**
```c
NoiseParams np = new NoiseParams();
np.Load("FlareLight");                          // any CfgNoises entry; verify name in config dump
g_Game.GetNoiseSystem().AddNoiseTarget(pos, 30, np, 2.0);
```
(desde 1.30: do not multiply that `2.0` by a weather reduction you computed in script.)

**D. Music zone** — `RegisterDynamicLocation(this, locationType, radius)` on spawn,
`UnregisterDynamicLocation(this)` on delete; track = SoundSet with `WaveKind.WAVEMUSIC`.
(desde 1.30: a custom world should also subclass `DynamicMusicPlayerRegistry` like
`DynamicMusicPlayerRegistryNasdara` and construct it from `missionBase` world switch.)

**E. Mute a vanilla sound without touching its owner** — re-declare the vanilla set with the factor
alone; the merge keeps the vanilla `soundShaders[]` and multiplies them by zero:
```cpp
class CfgSoundSets
{
    class baseShells_SoundSet { volumeFactor = 0; };   // casings on the ground: silent
};
```
`baseShells_SoundSet` is what every shell set inherits, so one line silences all of them, and the same
trick kills the five `*_rattling_teeth_SoundVoice_Char_SoundSet` variants, one per headgear
(Moon: core2/audio/no_shells/config.cpp:20-25) (Moon: core2/audio/no_teeth_chatter/config.cpp:20-41). No
shader list, no script, no edit of the weapon, ammo or character that triggers it.

**F. Ambient emitter that only plays near the player** — a `House` subclass polls the distance to the
camera instead of using a trigger area: when the squared distance drops below the start threshold it
plays a looping ambient set and marks the wave autodestroy; when it passes the higher stop threshold it
stops it; and it re-queues itself every 5 s, with the queue entry removed in the destructor, in
`EEDelete` and on stop (Moon: core2/scripts/4_World/Moon_WorldAmbientEmitter.c:26-51). The Moon emitter
uses 400 m to start and 450 m to stop — that 50 m band is the hysteresis that stops it flapping at the
edge — and queues the first check only when `GetGame().IsClient()` or the session is not multiplayer
(Moon: core2/scripts/4_World/Moon_WorldAmbientEmitter.c:9-13).

## Cross-skill pointers

- `dayz-enforce-script-reference` — SyncVars/OnVariablesSynchronized mechanics, CfgSoundSets params table
  (Llama extraction section), config.cpp rules.
- `dayz-physics-engine` — contact events that typically drive impact sounds.
- `dayz-particles` — SEffectManager also owns particles; same lifecycle/leak rules.
- `dayz-ai-patterns` — how the eAI/infected consume NoiseSystem events.

## DayZ 1.30

What changes, what breaks, and the migration checklist. `[EXACT]` blocks: `references/dayz-1-30-sound.md`.
Deep-dive updates: `references/sonido-deep-dive.md`. Shared AI noise: skill `dayz-ai-patterns` (its 1.30 noise section).

**What changes**

- Native noise attenuation + `GetEnvironmentNoiseReduction(pos)`; `AIParams` adds snow/fog/wind/sandstorm multipliers.
- `IsHeadlessOrDedicatedServer()` on item/player sound paths. `Object.PlaySoundSet` still uses `IsDedicatedServer()`.
- `EffectSound` zeros volume at wave start when fade-in is set.
- `EPlayerSoundEventID.HEAVY_BREATHING` / `HeavyBreathEvent1` (anim 907); silicosis requests it.
- Per-world `DynamicMusicPlayerRegistry*` + `DynamicMusicPlayerTimeOfDay.Translate` (MORNING/NOON/AFTERNOON→DAY, EVENING→NIGHT).
- Transmitters: `SOUND_BUNKER_STATIC_NOISE` / `IsTunedToBunkerFrequency()`.
- `StaticObjectType` + `CUSTOM_PLAYER_MOVEMENT_SOUNDSETS` for vegetation step sounds (digest H).
- `[CHANGELOG]` `SoundHitType` / `GetSoundHitType()` (T189758): **not** present in Enforce `SurfaceInfo.c` on this build (digest K). Do not call them.

**What breaks for a 1.29 audio / stealth mod**

1. `[Obsolete]` on `GetNoiseReductionByWeather` / `NoiseAIEvaluate.GetNoiseReduction`.
2. Double-damp if you still pass a weather multiplier into `AddNoise`.
3. Custom radios that ignore bunker frequency never play `bunkerbroadcast_staticnoise_SoundSet`.
4. Subclassing `~InfectedSoundEventBase` to `Stop()` without `if (g_Game)` can crash on shutdown (`SoundEvents.c:12-16`).
5. Looped sounds with fade-in now start at volume 0 — if you relied on the 1.29 first-frame peak, levels will differ.

**Migration checklist**

- [ ] AI-heard factor: `GetEnvironmentNoiseReduction(pos)`; balance via `AIParams`, not script weather math.
- [ ] New client play/stop: `IsHeadlessOrDedicatedServer()`.
- [ ] Custom transmitter: set `SOUND_BUNKER_STATIC_NOISE` and `SetSynchDirty()` on frequency change (vanilla `SetNextFrequency` already does).
- [ ] Custom world music: subclass `DynamicMusicPlayerRegistry`, register boxes with `RegisterTrackLocationStaticMultiRectangle`.
- [ ] Custom bushes: `VegetationSounds` on the `CfgNonAIVehicles` class, or the `CUSTOM_PLAYER_MOVEMENT_SOUNDSETS` macro.
- [ ] Do not call `SurfaceInfo.GetSoundHitType` — not in this Enforce dump.
- [ ] Load `references/sonido-deep-dive.md` for player-event and NoiseSystem signature tables.

## On Linux

Everything above is the Windows workflow and stays valid there. On Linux, the Proton setup, the measured tool matrix and the pitfalls are in [`_shared/linux-proton.md`](../_shared/linux-proton.md); this section only says what changes for this skill.

- Pack, sign and binarize with dayzmake >= 3.1.0, bzed's DayZ fork of armake2 (https://github.com/bzed/dayzmake), pinned to `v3.1.0`; 3.x fixes a lot of security and file-handling issues of the earlier releases, so do not use an older build. Install the release binary `dayzmake-v3.1.0-debian-trixie-x86_64.tar.gz` from https://github.com/bzed/dayzmake/releases/tag/v3.1.0 only after verifying it against the release's GPG-signed `SHA256SUMS` (key fingerprint `6624 41B3 6A57 85AD 18FB  8667 DF75 3D99 D064 EB7E`; commands and the list of fixes in `dayz-pbo-build/references/dayzmake-linux.md`, "Get the right dayzmake"), or `cargo install --locked --git https://github.com/bzed/dayzmake --tag v3.1.0`: use `dayzmake build`, `keygen`, `sign`, and `build --proton-binarize` where needed. Upstream armake2 is no substitute: it is built for Arma, its V3 file hash omits `*.c` files (dayzmake includes them) and lacks the DayZ-only functions dayzmake keeps adding. `skills/_shared/scripts/dayz-mod-pack.sh` wraps them (`init`, `keygen`, `build [--binarize-models]`, `check`, `publish-hint`; `dayz-pbo-build/references/dayzmake-linux.md`). The author's 2026-11-03 textured-cube comparison with BI binarize from a `P:` root matched byte for byte (fork commit `7dcb3cf`, then still named armake2; `v1.0.0` and later contain it); this is not an in-game ODOL check. See `skills/_shared/linux-proton.md` for setup and limits.
- `P:\` is a plain directory mapped by `skills/_shared/scripts/dayz-proton.sh init <dir>`; a `P:\<Mod>\...` path in this skill is `<dir>/<Mod>/...`.
- Object Builder and TexView run under Proton: `dayz-proton.sh gui ObjectBuilder <p3d>`, `gui TexView <paa>`. Object Builder opened and displayed a model; editing in it was not exercised. Offline checks (`py3d`, `dayz-model-preflight`, `dayz-3d-viewer`) are Python and run natively.
- In-game checks: the Linux notes of `dayz-test-ingame`.

## Building, testing and publishing the mod

When this work has to end in a mod that builds, loads and ships (`config.cpp`/`CfgMods`, `requiredAddons`, the PBO and its signature, a boot on a local server, the Workshop), follow the loop and the rules every mod task needs in [`dayz-mod-dev`](../dayz-mod-dev/SKILL.md), the Pack's entry point for mod development.
