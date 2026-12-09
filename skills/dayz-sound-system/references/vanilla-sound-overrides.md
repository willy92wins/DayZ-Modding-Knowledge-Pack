# Overriding vanilla sounds: dependencies, tails, wind and ambience

What a sound-override addon has to declare before its classes can even see the vanilla ones, and the three
override tricks that need no script: emptying a tail, muting wind in three layers, and emptying a world's
ambient list. Replacing a set by its vanilla class name has its own page:
`sustitucion-de-bancos-vanilla.md`.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Config
reading only — `source_verified`, nothing here was measured in game.

## 0. `requiredAddons[]` is what lets the override see the vanilla class

The addon that owns the sets you redeclare must be named in `requiredAddons[]`, or its classes do not
exist at the moment your config is parsed: the forward declaration resolves to nothing, inheritance fails,
and the set stays silent with no visible error. Footstep overrides list the sounds addon explicitly —
`DZ_Data`, `DZ_Sounds_Effects`, `DZ_Sounds_Characters` (Moon: core2/audio/overrides/Characters/movement/footstep/config.cpp:10-19)
— and impact overrides only need `DZ_Data`, `DZ_Sounds_Effects`, `DZ_Characters`
(Moon: core2/audio/overrides/impact/config.cpp:10-19). Note what this does *not* buy: load order among
addons that all list the same dependency is not something `requiredAddons[]` settles by itself, so a
later addon can still land on top of your redeclaration (see the merge-order note in
`sustitucion-de-bancos-vanilla.md`).

## 1. Empty a tail or a slapback

When the recording already carries its tail, the vanilla tail set plays a second, delayed copy on the
same shot — the "double shot" a distance. The fix is an empty shader list on the vanilla-named set, with
the vanilla base kept so every other property survives:
`AK74_Tail_SoundSet`, `AK74_silencerTail_SoundSet`, `AK74_silencerInteriorTail_SoundSet`,
`AK74_Slapback_SoundSet`, `AK74_Tail_2D_SoundSet` (Moon: moonweapons/config.cpp:6497-6516). Same pattern on
the CZ61 and CZ75 banks (Moon: core/audio/overrides/cz61/config.cpp:151-166)
(Moon: core/audio/overrides/cz75/config.cpp:115-142) — an empty `soundShaders[]` is silence, and silence
is what a baked-in tail needs.

## 2. Mute vanilla wind, in three layers

Wind exists as sound, as an environment list, and as an AI masking factor; a windless map has to switch
off all three.

1. **The sets.** `volumeFactor = 0` on each vanilla-named wind set — `DustWindGust_SoundSet`,
   `ExtinguishByWind_SoundSet`, the `Sakhal_Wind*` cave/coast/snow variants — and on `baseDust_SoundSet`
   via inheritance (Moon: moondust/config.cpp:112-131).
2. **The ambience list.** `class CfgEnvSounds { soundSetEnvironment[] = {}; };` in the same config
   (Moon: moondust/config.cpp:745-753) removes the per-terrain ambience list outright, so the muted sets
   are not even reached on that path.
3. **The AI masking.** `windToNoiseMultiplier = 0` and `sandstormToNoiseMultiplier = 0` in `AIParams`
   (Moon: moondust/config.cpp:754-758). The direction of that field is what `dayz-ai-patterns` records:
   a higher multiplier means the AI hears *less*. Read that way, zero removes the wind's contribution to
   stealth, which is the consistent choice for a world with no wind sound to justify it — a plausible
   reading, not something this pack tested in game.

## 3. A world with no ambience at all

A dead world (moon, bunker, station) turns off ambience at the world level, not per set, in its
`CfgWorlds` entry:

- `soundMapAttenCoef = 0` and every entry of `SoundMapValues` at 0 (`treehard`, `treesoft`, `bushhard`,
  `bushsoft`, `forest`, `house`, `church`) — the terrain's own sound attenuation is neutralised.
- `class Sounds { sounds[] = {}; };` — no world-level sound list.
- every `class Ambient` species block (`BigInsects`, `BigInsectsAquatic`, `SmallInsects`, `NightInsects`,
  `WindClutter`, `NoWindClutter`) with `radius = 0`, `cost = "0"` and an empty `class Species{}`
  (Moon: world/config.cpp:665-718).

The last one is the cheap part: no crickets, no birds, and no CPU spent spawning ambient species that
would immediately be culled at radius 0. This is global to the world, so it belongs in the map itself,
not in a sound addon that other maps also load.
