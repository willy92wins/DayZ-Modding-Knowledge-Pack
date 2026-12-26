# Metal from a PBR set: weapons, tools and blades (added 2026-12-26)

How to turn a metallic/roughness set into Super-shader maps when the surface is metal. Vanilla levels were measured
on the shipped files; the conversions were compared offline. **Nothing here was tested in game.**

## The short version

1. **Darken `_co` where the metallic map is white.** A PBR base colour stores the metal's reflectance (steel is light
   grey). Super always adds a diffuse term, so that light grey is lit like plaster. Multiply the stored bytes by
   about **0.38** for a firearm finish and **0.6** for bare tools and blades. Do not go to black: vanilla does not.
2. **Raise the specular of the same texels.** Aim for G × `specular[]` of about 100 (weapons) to 125 (tools).
3. **Do it in that order.** Raising G alone does not fix pale metal; it made the measured error slightly worse.
4. Leave the non-metal texels alone, and compare with a vanilla weapon in game before accepting the result.

```powershell
python .\scripts\pbr_to_dayz.py --base-color gun_BaseColor.png --normal gun_Normal.png --normal-convention gl --metallic gun_Metallic.png --roughness gun_Roughness.png --ao gun_AO.png --metal-profile weapon --stem gun --out out
```

`--metal-profile weapon|tool` applies steps 1 and 2 and writes `specular[]=0.8`, `specularPower=150` and
`fresnel(0.7,0.8)`. It needs a metallic source and refuses to run without one, because it would darken the whole atlas.
Without the option the script keeps its earlier output, which is too pale and too weak for metal: G tops out at
82 and `specular[]` is 0.4, an effective 33 at most.

## What vanilla ships

[EXACT][CLAIM-TEX-METAL-VANILLA-LEVELS] Eleven firearm materials (1911, 1911 engraved, Deagle, Magnum, CZ75, Longhorn,
Glock 19, P38, M4 body, AKM, AK101) and sixteen tools and blades (hammer, wrench, crowbar, shovel, handcuffs, kukri,
combat knife and others), decoded with ImageToPAA. "Exposed metal" is the 15 % of each atlas with the highest `_smdi` G,
keeping only texels with colour saturation under 0.3. Each cell is the median of the per-asset medians, with the
quartiles in brackets.

| | Firearms (11) | Tools and blades (16) |
| --- | --- | --- |
| Exposed metal, `_co` luma | 53 (47–62) | 118 (82–133) |
| Exposed metal, `_smdi` G | 138 (99–156) | 176 (118–195) |
| Exposed metal, G × `specular[]` | 101 (74–193) | 125 (104–186) |
| Whole atlas, G × `specular[]` | 30 (25–37) | 38 (28–69) |
| Exposed metal, B/255 × `specularPower` | 53 (38–90) | 59 (31–83) |

- The mask selects on G, so the G rows describe the shiniest metal, not all metal. In the eight atlases whose mask was
  looked at, it fell on worn edges and bare steel and left out wood, grips and paint.
- Exposed metal is about 3 to 4 times more specular than the rest of its own atlas. That contrast is what
  reads as wear; a flat specular level loses it.
- Bare metal is often *not* glossier than the finish around it: G and B correlate negatively in 6 of the 11 firearms
  and 6 of the 16 tools. Five of the tools ship a constant B = 255 and set the highlight width with a low
  `specularPower` (60 to 150).
- G means nothing without its rvmat. Compare G × `specular[]`, never G alone.
- Chrome is a different recipe: the Deagle uses `specularPower=550`, `fresnel(4.15,0.14)`, diffuse 0.5 and
  `env_land_chrome_co.paa`.

## What was compared

(claim: CLAIM-TEX-METAL-CONVERSION-BENCH) The source PBR maps of a real SMG (metallic, roughness, AO, normal) were shaded
on its mesh with a GGX reference, then with each conversion through a Super-like model: diffuse, a power highlight of
`B × specularPower` and an env reflection scaled by G, `specular[]` and fresnel. **That model is an assumption**; the
engine's formula was not available. Numbers are mean absolute error in display luminance (0–255) over the metal texels.

| Conversion | Midday | Grazing | Overcast |
| --- | ---: | ---: | ---: |
| `pbr_to_dayz.py` without a profile | 65.8 | 35.9 | 23.7 |
| Metallic copied into G, colour untouched | 72.4 | 43.7 | 33.4 |
| Weapon G level, colour untouched | 68.0 | 37.9 | 26.7 |
| **Weapon G level and `_co` × 0.38 (`weapon`)** | **10.9** | **11.3** | **12.0** |
| The same with B halved on metal | 11.5 | 11.3 | 11.8 |

The factor 0.38 came from the vanilla luma above, not from fitting this table.

Robustness: the comparison was repeated on synthetic spheres of polished, worn, blued and rusty steel and brass, under six
versions of the assumed model (env at 1, 0.3 and 0; sun highlight at 0.3 and 3 times; G decoded as sRGB). Darkening
by 0.38 or 0.6 beat both undarkened conversions in all 30 cases. 0.38 was the better of
the two on blued steel in every version; on the other metals the winner depends on the version. Going down to 0.2 helped
only on blued steel, and not in every version; the other metals came out too dark.

Halving B changed almost nothing, so this test does not say how to convert roughness to B.

## Limits and follow-ups

- **Coloured metal (brass, copper, gold).** G is a scalar, so highlights and reflections come out grey, and darkening
  `_co` also removes hue. [DESIGN] Give it its own section and rvmat, tint `specular[]`, or use a coloured env as
  vanilla does for the gold Deagle (`deagle_g.rvmat`, Stage7 `env_gold_co.paa`). Not compared here.
- **Mirror finishes** still miss the reference (error about 21 to 31 on polished steel): use the chrome recipe.
- **A painted metal part is not metal** in a PBR set: its metallic is near 0 and the profile leaves it alone. Check that
  the metallic map really has white texels before choosing a profile.
- Partly metallic texels are blended linearly, so a metallic map that is grey all over darkens everything partway.
- **MatPBR/`.emat` was not compared.** `matpbr-emat-pipeline.md` keeps its community-verified status.

## Checking it in game

[DESIGN] Put the current and the profiled version of one weapon next to a vanilla weapon of the same finish, same camera,
at midday and overcast. The profile holds if bare edges stay darker than a white object in the shade side and light up
only near the highlight. If metal looks black when overcast, raise the `_co` factor toward 0.6 before touching G.
