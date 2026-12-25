# Config-driven animation (Layer 1)

The text-based animation system: `model.cfg` + `config.cpp` + script. This is the part Claude produces fully in-sandbox. No RTM, no `.anm`, no Workbench — just config and Enforce Script driving named selections in the `.p3d`.

Primary source for the [VERIFIED] items below: PMC Editing Wiki mirror of BI's model.cfg page (`pmc.editing.wiki/doku.php?id=arma:modeling:model_config`, read in full 2026-05-20) plus working mods in this vault. Items marked [TBD-verify] were reported by a single secondary source — confirm against the user's vanilla `P:\` config before relying on them.

## Mental model

A controller (the `source`) outputs a value. An `Animations` entry maps that value to a phase (0..1) and applies a transform (rotate/translate/hide) to a named `selection` in the model, optionally around an `axis`. For script-driven motion the source is `"user"` and you set the phase yourself with `SetAnimationPhase`.

Three files, names must match exactly across all three:
- `model.cfg` — skeleton (bones) + the `class Animations` transforms.
- `config.cpp` — `class AnimationSources` (only for `user` / custom sources).
- script `.c` — `SetAnimationPhase("<animClassName>", phase)`.

## Animation types — `class Animations` member `type` [VERIFIED unless noted]

| type | effect |
|---|---|
| `rotation` | rotate around an arbitrary axis (defined by axis selection or begin/end points) |
| `rotationX` / `rotationY` / `rotationZ` | rotate locked to model X/Y/Z axis |
| `translation` | linear motion along an axis |
| `translationX` / `translationY` / `translationZ` | translation locked to X/Y/Z |
| `hide` | hide the selection and its child bones from a threshold on, `hideValue` | [VERIFIED: working mod kt_roadkill_scum `config_main.cpp:862-885`; exact rule in "When a part is hidden, and how it starts" below.] |
| `translationModelX/Y/Z`, `direct` | [TBD-verify: referenced in some community contexts, not confirmed in any primary source. Do not emit unless verified against vanilla.] |

## Properties of an `Animations` entry [VERIFIED]

- `source` — which controller drives it (engine source name, or a name you defined in `AnimationSources`).
- `selection` — the named selection (bone) in the `.p3d` that moves. Must be listed in the skeleton's `skeletonBones[]`.
- `axis` — named selection (two memory points) defining the rotation/translation axis.
- `begin` / `end` — alternative to `axis`: two named points giving an oriented axis.
- `memory` — bool, default `true`; whether the axis lives in the Memory LOD.

> The `.p3d` side here — adding the `selection` you animate, or the two memory points that define the `axis`/`begin`+`end` — is sandbox work, not Object Builder-only. Use `dayz-p3d-inspector` (extract → Recipe → edit points/selections → rebuild) or `dayz-model-pipeline` (py3d), an external ODOL→MLOD converter first if the `.p3d` is binarized, `dayz-p3d-audit` to verify. Don't tell the user to open Object Builder for a memory point or a selection — offer to do it.
- `minValue` / `maxValue` — controller input range mapped to phase 0 and phase 1.
- `minPhase` / `maxPhase` — inverse mapping (phase at controller min/max). They play no part in a `hide`.
- `sourceAddress` — `"clamp"` (default), `"loop"`, or `"mirror"` — what happens past the range.
- `animPeriod` — seconds for one cycle; used by custom (`user`) sources, not engine sources.
- `angle0` / `angle1` — start/end angle in radians (rotation types).
- `offset0` / `offset1` — start/end offset (translation types).
- `hideValue` — the selection is hidden when the phase is at or **above** it (`hide` type). Rule and traps: "When a part is hidden, and how it starts" below. *(Corrected 2026-12-24: this line said "at/under".)*
- **Rotation sign and chained segments** (measured in game, DayZDiag 1.29.163709) [EXACT]: a positive angle rotates right-handed around the P1->P2 axis, memory points taken in index order in model coordinates (axis toward +Z: +X moves toward +Y). Several `minValue`/`maxValue` segments over one clamped source chain a whole sequence, played back in reverse when it closes. A child rotation hung on a parent rotation via `skeletonBones` composes correctly (a leaf folding over another folding part). Measured with rays: blade tips cut at x = ±3.15 against ±3.21 predicted.

## `class AnimationSources` (in `config.cpp`, under your CfgVehicles class) [VERIFIED]

Defines/overrides controllers. Needed only for `user` and custom sources — engine sources work without it.

```cpp
class AnimationSources
{
    class Door1
    {
        source = "user";   // script-controlled phase
        animPeriod = 1;    // seconds for a full 0->1 transition
        initPhase = 0;     // phase at spawn
    };
};
```

- `source = "user"` — script controls the phase via `SetAnimationPhase`.
- `animPeriod` — transition speed in seconds (engine interpolates between phases).
- `initPhase` — start value of the source at spawn, if the engine reads it at all: see "When a part is hidden, and how it starts". Which value means closed or hidden is decided by your `angle0/angle1` or `hideValue`, not by a global rule.
- The class name (`Door1`) MUST equal the `source` string in the matching `class Animations` entry, and is the name you pass to `SetAnimationPhase`.

## When a part is hidden, and how it starts

Measured by the author of dayzmake on a DayZ 1.30.164484 Linux server with own models (18 combinations of limits,
`hideValue` and `sourceAddress` at 41 values each; 24 models for the start value), not repeated by this Pack. Source:
dayzmake v3.3.1, `docs/book/src/reference/model.md`, "The start state", and the design notes named in the claims ledger.
Confirmed in the game's scripts for limits 0..1: `EntityAI.HideSelection` and `ShowSelection` (`3_game/entities/entityai.c:3355-3371`, DayZ 1.30.164484) set the phase to 1 and to 0, and their comment says `1 = hide, 0 = unhide!`. That proves the direction only: not the exact threshold, not swapped limits, not the start value.

[EXACT][CLAIM-ANIM-HIDE-THRESHOLD] **Hidden or not.** The source has a value `v`:

1. `sourceAddress` brings `v` into `minValue..maxValue` (`clamp`, `loop` or `mirror`).
2. `t = (v - minValue) / (maxValue - minValue)`.
3. The bone and its child bones are hidden when `t >= hideValue`.

- With `minValue = 0; maxValue = 1; hideValue = 0.5`, value 1 hides and value 0 shows. To hide at 1, any `hideValue`
  above 0 and up to 1 will do; it only decides when the switch happens during `animPeriod`.
- **Do not swap the limits to invert it.** When `maxValue` is not larger than `minValue`, `t` is always 0, so the part
  never reacts: always shown, or always hidden when `hideValue <= 0`.
- To invert (shown at 1, hidden at 0): `minValue = -1; maxValue = 0; sourceAddress = "mirror"; hideValue = 0.5;`. Value
  0 gives `t = 1`; value 1 is mirrored to -1 and gives `t = 0`.

[EXACT][CLAIM-ANIM-START-VALUE] **Start value of a new object.** The animation in the model has a name `N` and a source
`S`. Look in `AnimationSources` of the config class, ignoring case, and stop at the first line that fits:

1. There is a class `S`: its `initPhase` counts only when its own `source` is `"user"`. With another `source`, or
   none, the start value is 0, even when there is also a class `N`.
2. There is no class `S`, and `S` is `"user"` or empty: the `initPhase` of the class `N`, whatever its `source` is;
   without a class `N`, 0.
3. Otherwise 0. An `initPhase` in a class `N` is ignored when `S` is some other name.

So for "starts hidden", write `initPhase = 1` in the class named after the animation's **source**, with
`source = "user"`. When `initPhase = 1` seems to do nothing, check for case 1 or 3 first.

Check without starting the game (dayzmake >= 3.3.0): `model_info` or `model_render` with the class name applies these
rules to the binarized model and leaves out the parts that start hidden; with the model path it takes every part.

## Engine-provided `source` values [VERIFIED list from PMC wiki]

These need no `AnimationSources` entry — the engine drives them:

`wheel`, `drivingWheel`, `speed`, `fuel`, `rpm`, `direction`, `time`, `clockHour`, `clockMinute`, `clockSecond`, `gear`, `altBaro`, `altRadar`, `horizonBank`, `horizonDive`, `vertSpeed`, `aileron`, `aileronB`, `aileronT`, `aoa`, `elevator`, `flap`, `rotor`, `rudder`, `speedBrake`, `damper`, `mainGun`, `mainTurret`, `rotorH`, `rotorV`, `rotorHDive`, `rotorVDive`, `hatchCommander`, `hatchDriver`, `hatchGunner`, `obsGun`, `obsTurret`, `turretDir`, `wheelL`, `wheelR`, `reload`, `revolving`, `compassArrow`, `compassCover`, `compassPointer`, `pedals`, `support`, `gmeter`.

For DayZ static props/containers most are irrelevant. The practical ones: `user` (script), `wheel`/`drivingWheel`/`damper` (vehicles), `reload`/`revolving` (weapons). [TBD-verify: DayZ-specific sources like `doors`, `damage` are cited in community guides but not in the PMC wiki list — confirm against a vanilla DayZ config (e.g. a vanilla car or `Land_*` door) before using.]

## Skeleton declaration — `CfgSkeletons` in `model.cfg` [VERIFIED]

```cpp
class CfgSkeletons
{
    class MySkeleton : ParentSkeleton
    {
        skeletonInherit = "ParentSkeleton";   // "" if none
        skeletonBones[] =
        {
            "bone1", "",        // bone1 has no parent
            "bone2", "bone1"    // bone2 is a child of bone1
        };
    };
};
```

Bones listed here must match the named selections in the `.p3d` used as `selection` in `class Animations`. `CfgModels` references the skeleton with `skeletonName = "MySkeleton"` and contains the `class Animations` block.

```cpp
class CfgModels
{
    class MyModel   // MUST match the .p3d filename (MyModel.p3d)
    {
        skeletonName = "MySkeleton";
        sectionsInherit = "";
        sections[] = {};
        class Animations
        {
            class Door1 { type="rotation"; source="Door1"; selection="door"; axis="door_axis"; minValue=0; maxValue=1; angle0=0; angle1="rad 90"; };
        };
    };
}
```

## Script interface [VERIFIED via community samples; signature TBD-verify line-read]

- `SetAnimationPhase(string animName, float phase)` — set the phase (0..1). `animName` is the `class Animations` entry name.
- `GetAnimationPhase(string animName)` — read current phase.
- For `user` sources the engine interpolates over `animPeriod` toward the phase you set.
- Selection positions on `Object` (DayZ 1.30.164289, `scripts/3_Game/Entities/Object.c:862-871`):
  `GetSelectionPositionLS` / `MS` / `WS` return where a selection is **now**, with animations applied;
  `GetSelectionBasePositionLS(string name)` returns its rest position in local space with no animation
  applied, so a script can measure how far a part moved from its modelled pose.
- Side discipline: drive state on the side that owns it (server for authoritative state) and let it replicate; for a purely cosmetic local toggle, client is fine. See `dayz-enforce-script-reference` for the IsDedicatedServer guards and the EEItemAttached/Detached lifecycle (used by hide-on-attach in `item-ik-and-hide.md`).

For a part that spins forever, the @Moon gate keeps no angle of its own: it reads the engine's value back and adds this tick's delta — `m_Phase = GetAnimationPhase("RingSpin") + (m_Rpm / 60.0) * TICK; SetAnimationPhase("RingSpin", m_Phase);`. Because the base is whatever the engine currently holds, changing the rpm mid-spin should cost nothing visually — that is the mod's own comment (`never set an absolute angle`), not something measured in game here. It drives the tick from a 0.05 s `Timer` with a 1.2 rpm/s up-ramp, a 14 rpm/s down-ramp and a 42 rpm (252 °/s) cap. The source is the usual `class AnimationSources { class RingSpin { source = "user"; initPhase = 0; animPeriod = 1; }; };` (Moon: moonsdc/scripts/4_World/MoonPortalGate.c:60-70; animation source at moonsdc/config.cpp:58-66).

[TBD-verify: exact method signatures against `object.c` in the user's script module or DayZ Explorer — the source page was too large to line-read. Confirm before shipping if the phase semantics matter.]

## Diagnostics for `user` sources: a read phase does not prove movement (SP-211, added 2026-08-31)

`GetAnimationPhase(src) == 1.0` even before the first `SetAnimationPhase(src, 1)` does not prove
that the instance is in phase 1. It is also compatible with a `user` source that was not
registered or actionable on that instance. Before blaming the phase:

1. Enumerate sources with `GetNumUserAnimationSourceNames()` and
   `GetUserAnimationSourceName(int)` (`entity.c:17-19`) and confirm that `src` exists.
2. Compare on the same model with a source that does produce movement, for example a rotor
   proxy. A selection of own faces on the bone might not be actuated where a proxy on that
   bone is; for doors, consider the proxied submodel pattern.

The enumeration probe is **READ-ONLY**. Do not call `SetAnimationPhase(door, 0)` to check
that the source exists: that call modifies live state. If the door was open, the cache of
`ApplyDoorAnim` might not restore it and leaves visual closed with logic open until another toggle.
Limit probe to enumeration and `GetAnimationPhase`; test writing and transition using
the instrumented real open/close action.
