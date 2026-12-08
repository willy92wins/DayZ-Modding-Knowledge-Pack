# PPE layers: which value wins, and how to sit above vanilla

Layer numbers and operators in `PPERequester_*` / `PPEffect` calls: how two effects write the same parameter, how a
mod's own value beats a vanilla one, and which pass cannot be driven at all. Source-verified from the @Moon map
mod's storm requester, read offline. Requester registration and lifetime are in
`dayz-environment-hazards/references/ppe-requester-lifecycle.md`.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Everything here is
`source_verified`; nothing of it is `runtime_verified`.

## One value is per parameter AND per layer

Every write names a layer and an operator, in `PPEffect` and in requester subclasses alike:

```
SetTargetValueFloat(PostProcessEffectType.Glow, PPEGlow.PARAM_SATURATION, false, value, LAYER, PPOperators.LOWEST);
SetTargetValueColor(PostProcessEffectType.Glow, PPEGlow.PARAM_COLORIZATIONCOLOR, {r, g, b, a}, PPEGlow.L_20_SANDSTORM, PPOperators.ADD);
```

The same parameter can therefore be written by several effects at once, and the operator decides what the screen
shows. Vanilla blood loss desaturates on `L_22_BLOODLOSS` (100) with `SET`; the storm writes Glow saturation on
layer 150 with `LOWEST`, so its grey wins over the blood-loss value and a stronger blood-loss desaturation (a
smaller value) still shows through (Moon: moondust/scripts/3_Game/MoonDustPPE.c:19-30, :104-122). The mod keeps one
value per parameter per requester: the same layer carries both the intensity-driven fade and the edge-distance
grey, combined with `Math.Min` before the write (Moon: moondust/scripts/3_Game/MoonDustPPE.c:83-90).

Pick a layer number above the vanilla layer you need to beat, and prefer `LOWEST` when the intent is "the darker of
the two" rather than "mine, whatever vanilla says". A fixed constant is enough: `PPOperators.ADD` on a colourization
adds to whatever is already there, `SET` replaces it.

## Keep the override narrow

The storm swaps vanilla's amber sand tint for a neutral `{0,0,0}` colourization at alpha 0.10..0.30 and leaves
contrast, brightness and the god-ray parameters on the vanilla formulas; only saturation is pushed to its own value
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
of its own teleporter effect, because the engine draws the near-camera storm dust with a hardcoded sand colour that
cannot be recoloured from script (Moon: moondust/scripts/3_Game/MoonDustPPE.c:1-13). If your effect needs one
element to keep its colour, it has to be a separate effect drawn after the desaturation, not a value passed to it.
