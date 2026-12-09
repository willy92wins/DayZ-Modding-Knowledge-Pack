# PPE layers: which value wins, and how to sit above vanilla

Layer numbers and operators in `PPERequester_*` / `SetTargetValue*` calls: how two effects write the same
parameter, how a mod's own value beats a vanilla one, and which pass cannot be driven at all. Source-verified from
the @Moon map mod's storm requester, read offline. Requester registration and lifetime are in
`dayz-environment-hazards/references/ppe-requester-lifecycle.md`.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Everything below is
`source_verified`: the mod's code read offline, plus two places where that file records the author's own in-game test,
marked as such. Nothing here is `runtime_verified`.

## One value is per parameter AND per layer

Every write names a layer and an operator, in the `SetTargetValue*` helpers of the requester classes:

```
SetTargetValueFloat(PostProcessEffectType.Glow, PPEGlow.PARAM_SATURATION, false, value, LAYER, PPOperators.LOWEST);
SetTargetValueColor(PostProcessEffectType.Glow, PPEGlow.PARAM_COLORIZATIONCOLOR, {r, g, b, a}, PPEGlow.L_20_SANDSTORM, PPOperators.ADD);
```

The same parameter can therefore be written by several effects at once, and the operator decides what the screen
shows. The engine keeps one value per parameter per layer and applies the layers in ascending order, so a `SET` on a
higher layer overwrites a lower one (`3_game/ppemanager/materials/matparameters/ppematclassparametercommanddata.c:81-87`).
Vanilla blood loss desaturates on `L_22_BLOODLOSS` (100) with `SET` (`3_game/ppemanager/requesters/pperbloodloss.c:5`);
the storm writes Glow saturation on layer 150 with `LOWEST`, which is a `Math.Min` against the value accumulated so far,
so the two combine to the darker of the two — at full storm the storm writes 0 and blood loss cannot show through
(Moon: moondust/scripts/3_Game/MoonDustPPE.c:19-30, :104-122). Because a layer holds a single value for a parameter,
the storm folds its two inputs (the intensity-driven fade and the edge distance) into one number with `Math.Min` before
the write (Moon: moondust/scripts/3_Game/MoonDustPPE.c:83-90).

Pick a layer number above the vanilla layer you need to beat when the operator is `SET`, and prefer `LOWEST` when the
intent is "the darker of the two" rather than "mine, whatever vanilla says". A fixed constant is enough: on a
colourization `ADD` adds channel by channel to the accumulated value, `SET` replaces it
(`3_game/ppemanager/materials/matparameters/ppematclassparameterfloat.c:147-193`).

## Keep the override narrow

The storm swaps vanilla's amber sand tint for a neutral `{0,0,0}` colourization at alpha 0.10..0.30, keeps contrast,
brightness and the god-ray parameters on the vanilla ramps, and replaces the saturation ramp with its own
(Moon: moondust/scripts/3_Game/MoonDustPPE.c:104-122). Copying the vanilla requester and touching one parameter keeps
every other one at a value somebody already tuned.

## The `Colors` pass is a dead end

Do not try to drive the screen through the `Colors` post-process: the mod's own log records Colors saturation at
0.0025 with the picture unchanged, and its comment blames a missing material on the vanilla `ppecolors.c` side
(Moon: moondust/scripts/3_Game/MoonDustPPE.c:32-46). That is the mod author's reading, not a measured engine fact —
worth one test of your own before you build on the `Colors` pass, but Glow saturation is the pass that demonstrably
moved the picture here.

## Colour the screen, know what else greys

Desaturating the screen also greys everything that is drawn as part of it — the mod accepts that, including the blue
of its own teleporter effect, because the near-camera storm dust keeps a sand colour it reports as hardcoded
engine-side: setting `ParticlesColor` on the loaded material was accepted and changed nothing on screen
(Moon: moondust/scripts/3_Game/MoonDustPPE.c:1-13) — the author's own test, like the `Colors` one above, not a
measured engine fact. If your effect needs one element to keep its colour, it has to be a separate effect drawn after
the desaturation, not a value passed to it.
