# CfgSoundSets / CfgSoundShaders — property table with observed values

The documented minimum for a shader and a set is in `sonido-deep-dive.md` §2. This page lists the
properties the @Moon audio override pack writes on top of that, with the values it uses: timing and
concurrency, factors and expressions, the 3D-processing trio, volume and range, and the vehicle
`playTrigger` family. Everything here is `source_verified` config reading; none of it was measured in
game.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## Timing and concurrency

What each row does in the `Effect` column is read from the property name and from how the pack's sets use
it; none of those behaviours was measured in game.

| Property | Set by | Effect |
|---|---|---|
| `delay` | set | seconds a sample waits after the trigger |
| `delayRandomizer` | set | ± jitter on `delay`, so repeats do not fall on a grid |
| `startDelay` | set | delay before the first play of the set |
| `startDelayRandomizer` | set | ± jitter on `startDelay` |
| `soundObjectsLimit` | set | maximum simultaneous instances of the set |
| `frequencyRandomizer` | set | random pitch spread, in the same units as `frequencyFactor` |
| `volumeRandomizer` | set | random volume spread |

The infected voice sets are the clearest use: an alerted-move set carries `delay = 2` +
`delayRandomizer = 1`, and the calm-move set `delay = 3` + `startDelay = 3`, both randomizers 1
(Moon: core2/audio/overrides/infected/config.cpp:2982-2995). That spacing is what stops a horde of
infected from grunting in lockstep, and it costs no script. For concurrency, the bullet fly-by set caps
itself at `soundObjectsLimit = 3` with `frequencyRandomizer = 2` and `volumeCurve = "InverseSquare1Curve"`
— the cap is what avoids the machine-gun effect of ten near misses stacked on the same frame
(Moon: core2/audio/overrides/impact/config.cpp:146-156). Engine start sets also use `startDelay = 0.75`
alongside `positionOffset[]` (Moon: moonrover/sounds/config.cpp:280-292).

## Factors and expressions

`volumeFactor` and `frequencyFactor` live on the set and multiply everything its shaders produce. Both
accept a quoted arithmetic expression, not only a number: the same weapon-movement shader serves walk, run
and sprint because the sets scale it — `volumefactor = 0.09` standing, `volumefactor = "0.09 * 0.5"` walking
with `frequencyFactor = 0.8` (Moon: core2/audio/overrides/Characters/movement/weapons/config.cpp:178-200);
landing is the exception and has its own `Moon_WpnMove_Land_SoundShader`. That is the cheapest way to get one
recording to cover a family of states without duplicating files or shaders.

Two cautions. The pack mixes the spellings `volumeFactor` and `volumefactor` inside one file — write
`volumeFactor` and do not copy the lower-case form. And a factor expression is a string; an unquoted
expression is a compile error, not a silent zero.

## 3D processing trios

Three set properties travel together in this pack's sets, and they are literals you can type by hand — the
pack's override files give the names, not just "inherit from vanilla":

| Family | `sound3DProcessingType` | `distanceFilter` | `volumeCurve` |
|---|---|---|---|
| Character handling / movement | `character3DProcessingType` | `BaseCharacter_AttenuationFilter` | `characterAttenuationCurve` |
| Footsteps | `character3DProcessingType` | `BaseFootsteps_AttenuationFilter` | `footstepsAttenuationCurve` |
| Infected | `infected3DProcessingType` | — | `infectedAttenuationCurve` |
| Vehicle damper | `Vehicle_Damper_Ext_3DProcessingType` | — | `vehicleBumperVolumeCurve` |

Footsteps (Moon: core2/audio/overrides/Characters/movement/footstep/config.cpp:1135-1143), infected
(Moon: core2/audio/overrides/infected/config.cpp:2049-2057), damper
(Moon: moonrover/sounds/config.cpp:368-377). Inheriting a vanilla base set is still cheaper than typing
the trio, but a set built from scratch is not doomed: these are the strings that make it behave.

## Volume and range

`volume` is a plain linear multiplier on the shader and values above 1 are legal. The optics pack uses
that to make an interface click that cannot be heard across the map: `volume = 20` with `range = 1` for
zoom in/out, `volume = 5` for the zero-down click (Moon: MoonOptics/TRQ_OpticSounds/config.cpp:47-64).
Weapon packs stay at `volume = 1` and let `range` do the work — an interior close shot declares
`volume = 1` with `range = 40` (Moon: moonweapons/config.cpp:5923-5928).

Consequence: `range` is per shader, so a loud-but-tiny-range layer (UI, mechanical click) and a quiet-
but-huge-range layer (distant tail) can sit in the same set. See the layered-gunshot paragraph in
`../SKILL.md` § Config for the band values in use.

## playTrigger and vehicle variables

`playTrigger` gates a whole set on a vehicle expression, so a sound fires on the condition rather than on
an event: the rover's left damper set plays on `playTrigger = "damperLeft factor[0.29,0.30]"`, and the
right one inherits the whole set and swaps only that string
(Moon: moonrover/sounds/config.cpp:368-381). Shader-level expressions read vehicle variables the same
way — `speed`, `latSlipDrive`, `steerdelta`, `engineOn`, `thrust` — and `factor[min,max]` maps the
variable into 0..1, with `abs()` available:

- skid volume: `0.3 * (latSlipDrive factor[0.3,1]) * (speed factor[3,10])`
  (Moon: moonrover/sounds/config.cpp:154-159)
- turn volume: `0.2 * (abs(steerdelta) factor[0.01,0.05]) * (speed factor[15,0])`
  (Moon: moonrover/sounds/config.cpp:166-169)

The pair `factor[a,b]` clamps the variable into 0..1 with `a` at 0 and `b` at 1, and the pair may be
reversed — `speed factor[15,0]` falls from 1 at standstill to 0 at 15, which is why it multiplies the
turn layer down as the vehicle speeds up. A narrow pair such as `factor[0.29,0.30]` turns the trigger
into a threshold detector. Vehicle sound reacting to suspension, slip and steering, with no script at all.
