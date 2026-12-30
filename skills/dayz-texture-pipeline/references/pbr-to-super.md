# From a PBR set to the Super shader: metal, wood, plastic, cloth and the rest (added 2026-12-27)

How to turn a metallic/roughness set into `_co`, `_smdi`, `_as` and rvmat constants. The response of the shader was measured
in game (DayZDiag 1.30.164.484): charts of 40 spheres with known maps, about 400 pictures by day, under clouds, with a low sun,
in the shade, at night and in the rain.
The engine was treated as a black box; nothing here comes from its code.

**State on 2026-12-27.** The response of the shader, the rule of `physical` and every number marked "photographed" come from the game.
A number marked "computed" comes from that response, without a photograph of its own.

## The short version

1. **Decide what to match**, then let `pbr_to_dayz.py` write the maps and the rvmat:
   - `--profile physical`: the game shows what the PBR source shows. It works for any opaque material, and it reflects more
     than the vanilla objects around it.
   - `--profile weapon` or `tool`: metal at the levels that vanilla ships. Darker and duller, and it sits well next to vanilla.
2. **The `_co` of a metal is not its base colour.** A PBR base colour stores reflectance, so steel is light grey. Super lights
   `_co` like plaster, always. On metal leave little in `_co` and put the reflectance in `_smdi` G.
3. **`specularPower` belongs to the material, not to the shader.** It sets how strong the sun highlight is, and `_smdi` B can only
   widen it. 300 on cloth, rubber or old wood gives plastic glints. Use `5 / r²`, with `r` the roughness of the glossier parts:
   300 for chrome, 125 for r 0.2, 55 for r 0.3, 20 for r 0.5, 10 for anything rougher than 0.7.
4. **Keep polished and matt parts in different rvmats.** One section has one `specularPower`.
5. **Every non-metal reflects about 4 % head-on.** Wood, plastic, cloth and paint differ in colour and in roughness, not in G.
6. **Put the AO in `_smdi` G, and its square root in `_as`.** `_as` never reaches the reflection, and it darkens the direct sun too:
   a face with an AO of 0 is black in DayZ at midday.
7. **Coloured metal** (brass, copper, gold) needs its own section, with the hue in `specular[]`: `--tint-specular`.
8. **Do not raise `specular[]` on its own** to make something shinier. Lower `specularPower` at the same time or it turns to plastic.
9. **Look for faults in the source before tuning constants.** A metallic map that is half grey, or a roughness read as sRGB, costs more
   than any constant can win back: see "What a wrong source map costs".
10. **No metallic or roughness maps at all?** A mask of what is metal and one roughness for each material get most of the look back: see
    "Without metallic and roughness maps". Never call the whole model metal.

```powershell
python .\scripts\pbr_to_dayz.py --base-color gun_BaseColor.png --normal gun_Normal.png --normal-convention gl --metallic gun_Metallic.png --roughness gun_Roughness.png --ao gun_AO.png --profile physical --stem gun --out out
python .\scripts\pbr_to_dayz.py --base-color crate_BaseColor.png --normal crate_Normal.png --normal-convention gl --roughness crate_Roughness.png --ao crate_AO.png --surface WOOD --profile physical --stem crate --out out
```

Then look at the result with `scripts/super_preview.py`, before opening the game (see below).

Without a metallic map, `physical` needs a `--surface` that is not metal. `weapon` and `tool` always need the map. Without a
profile the script keeps its earlier output, which turns metal into plaster (G tops out at 82 and `specular[]` is 0.4) and
leaves non-metals almost without reflection (0.04 to 0.9 % instead of 4 %).

## What the Super shader does with the maps

(claim: CLAIM-TEX-SUPER-RESPONSE) P is `specularPower`, F the Stage6 curve at the viewing angle and F0 the same curve seen
head-on, `((n−1)² + k²) / ((n+1)² + k²)`. A white surface that faces the light is 1.

```text
colour = _co × AS.G × ( ambient(n) + (1 − G × F) × sun × n·l × diffuse[] )
       + specular[] × G × ( F × env(reflection, blurred by B × P)
                          + F0 × 0.105 × min(P, 137) × (n·h)^(B × P) × sun )
```

| Measured | What it means for the maps |
| --- | --- |
| `_co` and the Stage7 image are read as sRGB, `_smdi` as plain numbers | Author G and B as values, not as colours |
| `_smdi` R changes nothing | Leave it at 255 |
| `_as` acts through G alone, on ambient and sunlit diffuse, never on reflections | Put the occlusion in `_smdi` G as well |
| G removes sunlit diffuse (by G × F) but no ambient light | Metal needs a dark `_co`; a high G alone leaves it pale, most of all under clouds |
| `diffuse[]` scales sunlight only: 2 gives 1.85 times the light at midday and 1.44 overcast | Do not darken metal with it: it goes pale again when overcast |
| `ambient[]` scales about half of the light in the shade: at 0 the shaded side keeps 47 to 61 % | Leave it at 1 |
| `forcedDiffuse[]` adds `_co × value × sun` on every side, whatever the angle: 0.3 made the shaded side 4 to 6 times brighter | Leave it at 0, or the object looks lit from inside |
| The strength of the sun highlight is proportional to P and does not depend on B; B × P is its exponent, within 2 % | A matt surface needs a low P. A low B with a high P is a wide glare |
| The strength stops growing at P 137 in clear weather and at 31 under clouds | Above 137 more P only narrows the highlight |
| The Stage7 mip depends on B × P: 1000 reads the full image, 300 a quarter of its width, 150 a sixteenth, 64 or less the last two mips | A metal shows a reflected horizon only when it is very polished |
| Stage6 `fresnel(n,k)` is the exact Fresnel curve of that index: 1 % from the photograph, against 7 to 8 % for the usual short formula. `fresnelGlass(n)` is a pane, both faces, `2F / (1 + F)`: 3 to 9 %; without a number, n is 1.7 | `fresnelGlass(1.5)` for a window. `fresnelGlass(0.9,0.9)`, in 8 vanilla materials, and `irradiance(8)` came out flat, 0.19 at every angle |
| `specular[]` tints the reflection and accepts values over 1 | This is where the hue of a coloured metal goes |
| Stage7 is a flat picture of a sphere fixed to the **world**: `u = 0.5 − 0.5 × r.x`, `v = 0.5 − 0.5 × r.y`, with r the reflected direction in world axes | Right for a camera that looks north or south; from the east or west the same picture is seen as rings. Avoid images with recognisable shapes |
| `useWorldEnvMap` made no visible difference | Do not count on it |
| Ambient light is flat below the horizon and grows with the height of the normal above it | The underside of a dark object has little more than its reflection |

The formula was then asked to predict 17 whole recipes of 16 textures that had been photographed: the error of each recipe against
its PBR source, as predicted and as photographed, differ by 0.9 levels of 255 at midday, 0.7 overcast and 1.0 with a low sun
(correlation 0.999, 0.999 and 0.996). On non-metals the photographs came out worse than predicted, by 1 level on average and 2 at
most.

Each term was also photographed alone at midday, by switching off one light at a time in the diagnostic build (`engine-visual-levers.md`,
"Looking inside a material with DayZDiag"). The reflection came out at 1.00 of the formula and the sun highlight at 1.02. The light on `_co` was 0.82 to
0.84 of it for nearly every material, which points to the clouds of that moment. The six parts add up to the whole picture.

## From metallic and roughness to `_co` and `_smdi`

(claim: CLAIM-TEX-PHYSICAL-RULE) `physical` inverts that formula against a GGX reference. Colours are linear, `m` is
metallic, `r` roughness, `r25` the 25th percentile of the roughness map, and `tint` is 1 unless `--tint-specular` is given:

```python
P    = clip(round(5 / r25**2), 10, 300)                                  # specularPower
grey = (base / tint).min(channels)
co   = base*(1-m) + m*(0.5*smoothstep(0.23, 0.76, r)*base + 0.35*(base - grey*tint)) + 0.02*r*r*(1-m)
G    = (0.04*(1 - r**4)*(1-m) + 1.05*(1 - 0.75*r*r)*grey*m) / (specular * F0) * AO
B    = clip(8 / r**2, min(30, P), P) / P
AS   = sqrt(AO)
```

- `specular[]` starts at 1.2 with `fresnel(0.9,1.8)` (F0 0.474), which covers steel (0.56). The script raises it when the metal is
  brighter, so that G does not clip. `env_land_co` in Stage7. One curve serves metal and non-metal: a separate one for non-metals
  gains 0.2 levels at most.
- Rough metal keeps some `_co` because the lowest mips of the env are darker than what a rough surface gathers.
- With P at 30 or less B is 255 everywhere. That is right, and not a missing map.
- **The square root of the AO is a middle ground.** `_as` darkens the sunlit part as well, so an asset with strong baked AO comes out
  darker than its source in the sun: 4 levels at midday on a gun whose AO averages 0.63 to 0.83. A softer `_as` gains there what it loses
  in the shade. Over three lights with sun and the same three without it, any exponent from 0.15 to 0.5 stays within 0.2 levels, and the
  plain AO is 0.4 to 0.7 worse (computed).
- The percentile counts the empty parts of the atlas too. If they hold white or black roughness, set `--specular-power` by hand.

Eight metals and eight non-metals (brushed, blued, rusted and painted steel, brass, copper, zinc, chrome; varnished and raw wood,
polymer, rubber, canvas, leather, concrete, enamel) against their own source under the same light. Mean error on screen, 0–255:

| Conversion | Metals: midday | Overcast | Low sun | Non-metals: midday | Overcast | Low sun |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `pbr_to_dayz.py` without a profile, photographed | 57.5 | 17.0 | 32.6 | 10.8 | 5.7 | 12.7 |
| Vanilla levels, photographed (metal: `weapon`; rest: the table below) | 29.6 | 18.0 | 35.0 | 9.8 | 4.9 | 11.3 |
| The same rule with P fixed at 300, photographed | 16.7 | 7.9 | 14.4 | 10.2 | 3.3 | 8.8 |
| **`physical`**, photographed | 12.0 | 5.9 | 10.5 | 6.4 | 3.0 | 7.9 |
| **`physical --tint-specular`** on the brass and the copper, photographed | 10.9 | 5.2 | 9.1 | | | |

The vanilla levels are not meant to score well here: they copy vanilla, not the source. On surfaces of one even material the rule
leaves 9.6 levels of error on metal and 1.9 on non-metal, and the best free choice of maps and power leaves 9.2 and 1.9, so what
is left is the shader and not the maps (computed).

**A low average error likes blur.** Look at the picture as well: with P at 300 the errors of raw wood or canvas were small
numbers, and the glints still stood out.

The photographs of the rule came out worse than computed: by 2.1, 0.5 and 0.1 levels on metal and by 1.9, 1.0 and 1.8 on the rest. The
same spheres in light that was not used to fit anything, photographed:

| Light | Metals | Non-metals |
| --- | ---: | ---: |
| Summer noon, sun at 55° | 10.5 | 9.2 |
| The sides in shade, at two hours around dawn | 8.9 and 9.2 | 4.2 and 4.9 |
| Night, one spotlight | 24.5 (19 with `--tint-specular`) | 10.4 |
| The light table of Sakhal: midday, overcast, low sun | 11.9, 10.6, 10.5 | 6.6, 5.9, 7.9 |
| The light table of Nasdara: midday, overcast, low sun | 12.3, 11.5, 10.7 | 7.0, 6.5, 8.1 |

**On a real weapon.** An SMG with five parts (2048² to 4096²) and `physical` gets 104, 107, 193, 93 and 37 as `specularPower`; the last one
is the polymer. With 300 on all of them, the polymer grip showed pale bands in the sun; with these powers they are gone (both
photographed). Against their PBR source, the five parts leave an error of 13.7, 4.6 and 10.8 (midday, overcast, low sun) with the maps
it shipped with, and 7.4, 2.1 and 6.0 with `physical` (computed with `super_preview.py`). It does not get brighter with distance: from
1.5 to 4.5 m its mean level fell by 2.5 (photographed).

**On 21 production sets** (guns, a helicopter, a turret, a door, a canister; copies at 1024²) the error is 7.8, 2.0 and 6.0 with
`physical` and 23.9, 6.7 and 19.1 without a profile, and it is lower in each of the 21 and in each light (computed with
`super_preview.py`). The sources were not clean: 13 of the 21 have more than a tenth of the atlas partly metallic; the median base colour
of the metal goes from 0.01 to 0.36 (steel is 0.56); and in 15 of the 20 with non-metal its median is under 0.02, darker than coal.
All of that arrives in the game as it is.

### A flat material, with constants instead of maps

(claim: CLAIM-TEX-FLAT-MATERIAL) The rule for one even material. It needs no `_smdi` file: Stage5 takes
`#(argb,8,8,3)color(1,G,1,1,SMDI)`, with `fresnel(0.9,1.8)` in Stage6 and `env_land_co` in Stage7. `specularPower` carries the roughness, so
B stays at 1.

| Roughness | `specularPower` | Non-metal: G, with `specular[]` 1.2 | Metal, with G 1: `specular[]` = reflectance × | Metal: `_co`, linear = reflectance × |
| ---: | ---: | ---: | ---: | ---: |
| 0.1 | 300 | 0.070 | 2.20 | 0 |
| 0.2 | 125 | 0.070 | 2.15 | 0 |
| 0.3 | 56 | 0.070 | 2.06 | 0.02 |
| 0.4 | 31 | 0.068 | 1.95 | 0.12 |
| 0.5 | 20 | 0.066 | 1.80 | 0.26 |
| 0.6 | 14 | 0.061 | 1.62 | 0.39 |
| 0.7 | 10 | 0.053 | 1.40 | 0.48 |
| 0.8 | 10 | 0.041 | 1.15 | 0.50 |
| 0.9 | 10 | 0.024 | 0.87 | 0.50 |
| 1.0 | 10 | 0 | 0.55 | 0.50 |

- **Non-metal**: `_co` is the colour of the material.
- **Metal**: the reflectance is the base colour of a PBR metal, linear, one value per channel, so a coloured metal comes out in its hue. A few,
  from [Physically Based](https://physicallybased.info/) (read 2026-12-27): stainless steel 0.67, 0.64, 0.60; iron 0.53, 0.51, 0.49; aluminium
  0.92, 0.92, 0.92; chromium 0.65, 0.69, 0.70; brass 0.91, 0.78, 0.42; copper 0.93, 0.62, 0.52; gold 1.06, 0.77, 0.31.
- `_co` is given in linear light: 0.15 is sRGB 108.
- Example, brass with a roughness of 0.3: `specular[]={1.87,1.60,0.87,1}`, `specularPower=56`, G 1 and an almost black `_co`.
- Photographed at eight values of roughness, the error is 10.0, 5.0 and 8.7 levels for steel (midday, overcast, low sun) and 3.1, 1.7 and 4.5 for a
  mid grey. Metal with a roughness of 1 is the weak spot: 15.5, 6.5 and 19.0. In those photographs the reflectance of the steel was in G; eight metals
  written as in the table give 8.8, 6.8 and 9.3 (computed).
- This shows what the PBR source shows. To blend in with vanilla, use the levels of "What vanilla ships".

### What a wrong source map costs

(claim: CLAIM-TEX-SOURCE-MAP-COST) The sixteen materials of the table above with one source map damaged at a time, converted with
`physical` and compared with the intact source. Mean error of the three lights, computed:

| Fault in the source | Metals | Non-metals |
| --- | ---: | ---: |
| None | 8.6 | 4.2 |
| No metallic map | 37.6 | 4.2 |
| Metallic × 0.9, × 0.7, × 0.5 | 9.8, 15.6, 22.1 | 4.2 |
| Metallic + 0.1, + 0.3 | 8.7, 9.3 | 5.1, 8.6 |
| Roughness inverted (a gloss map) | 22.6 | 5.7 |
| Roughness read as sRGB | 20.0 | 5.4 |
| Roughness 0.2 too high, 0.2 too low | 16.6, 17.9 | 4.6, 5.3 |
| Roughness 0.1 too high, 0.1 too low | 10.6, 13.2 | 4.3, 4.6 |
| Roughness flat, at its own mean | 9.8 | 4.2 |
| Colour 20 levels too bright, too dark | 11.2, 13.5 | 10.8, 12.2 |
| Colour flat, at its own mean | 13.3 | 5.9 |
| AO baked into the colour as well | 9.0 | 5.0 |
| No AO | 8.7 | 4.2 |
| Green of the normal inverted | 12.0 | 10.3 |
| No normal map | 9.9 | 7.0 |

Metallic and the level of the roughness decide how a metal looks. The colour and the normal decide the rest. The right average of the
roughness is worth more than its detail.

### Without metallic and roughness maps

(claim: CLAIM-TEX-NO-PBR-MAPS) Generated, ripped and old models often bring a colour texture and nothing else. The maps of the 21 production sets were
replaced by what a person can decide by eye, converted with `physical`, and compared with the intact source. Error, mean of the three lights and of
the 21 sets, computed:

| Metallic | Roughness | Error | Largest increase in one set |
| --- | --- | ---: | ---: |
| its map | its map | 4.9 | |
| a mask, metal or not | one value for the metal and one for the rest, the right ones | 5.7 | 3.3 |
| four clusters of the colour, each one metal or not | the right value for each cluster | 5.8 | 3.4 |
| a mask | 0.4 for the metal, 0.6 for the rest, without looking | 7.0 | 6.3 |
| a mask | 0.5 everywhere | 7.2 | 12.4 |
| no metal anywhere | its map | 9.6 | 34.4 |
| all metal | its map | 19.5 | 20.8 |

So paint a mask of what is metal, give each material one roughness, write both as RGB images, and convert as usual. Splitting the atlas by colour is a good
way to draw the mask: in these sets a colour was nearly always one material. "The right value" is the median of the real map; it went from 0.15 to 1 on
the metal of the 21 sets and from 0 to 1 on the rest, so look at the object instead of using a typical number.

### An AO of 0 is black in the sun too

(claim: CLAIM-TEX-BLACK-AO) `_as` darkens the direct sun, so a face with an AO of 0 stays black in DayZ at midday. In a PBR viewer the AO
takes only ambient light away and the same face looks right, so the fault does not show until the game. In two magazines of the 21 sets, 36 and
20 % of the atlas had an AO under 5 %; with those texels at 1 their error at midday fell from 29.9 to 3.2 and from 17.3 to 10.0
(computed). [DESIGN] Bake a part that comes off (magazine, door, wheel) on its own, so that the faces hidden in its place are not black
when it is out. Black in the atlas is not a fault by itself: in vanilla the median asset has 6.5 % of its `_as` under 5 % on weapons
and about 8 % on vehicles and gear. Before you raise it, look at where those texels are on the model: in a third magazine 24.5 % of the atlas was under
5 % and none of it on a face that can be seen, only inside the body, so there was nothing to fix.

## Distant LODs keep the material

(claim: CLAIM-TEX-LOD-MATERIAL-CENSUS) 470 vanilla models, their last visual LOD against the first:

| Kind | Triangles of the last LOD that keep the material of the first |
| --- | ---: |
| Weapons, attachments, magazines, melee, clothing, bags, camping gear, animals and infected, rocks | 90 to 100 % |
| Optics, vehicles and their parts | 79 to 91 % |
| Tools, containers, food, furniture, buildings | 55 to 67 % |
| Medical and radio items | 43 % |

Most of the rest goes to `dz\data\data\default.rvmat`, which has `specular[]` 0 and no maps. 60 of the 470 use it, 49 of them with the same `_co`,
nearly always in the last two LODs and from a median of 117 triangles.

**Never do that to a metal converted with this rule.** Its colour is in the reflection and its `_co` is almost black, so it would turn black in the
distance. Computed, mean level on screen at midday, 0 to 255:

| Material | With its rvmat | With `default.rvmat` |
| --- | ---: | ---: |
| Steel, roughness 0.2 | 103 | 0 |
| Steel, roughness 0.4 | 132 | 77 |
| Steel, roughness 0.6 | 155 | 136 |
| Grey plastic, roughness 0.6 | 133 | 129 |

Non-metals lose next to nothing. A material whose `_co` holds both keeps its rvmat all the way down.

## Look at it before opening the game

`scripts/super_preview.py` turns the formula above into a picture: the material on a ball under the three measured lights, the PBR
source below it, and the mean difference between them.

```powershell
python .\scripts\super_preview.py out\gun.rvmat --root P:\ --out gun_preview.png --base-color gun_BaseColor.png --metallic gun_Metallic.png --roughness gun_Roughness.png --ao gun_AO.png
```

- Without the source maps it only draws the material. With `--tool ImageToPAA.exe --co <its _co.paa>` it reads any `Super` rvmat,
  vanilla ones included, which is the quick way to compare a level with the asset next to it.
- Checked against 108 photographed textured spheres in each light, on the part that no neighbour shades: 6.4 levels of difference per
  pixel at midday, 2.2 overcast and 6.8 with a low sun, correlation 0.98, 0.99 and 0.98. The mean brightness of a sphere is off by 1 to 4
  levels.
- It knows nothing about the shape of the object, shadows, lamps, `uvTransform`, damage and detail textures, or relief finer than a
  pixel. It chooses between recipes; the game has the last word.

## Which environment image

The images are not equally bright. Light that each one gives to a surface that reflects the sky 60° up, divided by the ambient
light of the scene (1 is coherent), and the same towards the ground at midday:

| Stage7 | Midday | Low sun | Overcast | Towards the ground |
| --- | ---: | ---: | ---: | ---: |
| `env_land_co` | 1.2–1.5 | 1.0–1.2 | 0.5–0.6 | 0.1–0.3 |
| `env_land_optic_co` | 1.2–1.3 | 0.9–1.0 | 0.5 | 1.0–1.2 |
| `env_co`, `env_mirror_co` | 1.3–1.5 | 1.1–1.3 | 0.5–0.6 | 2.4–2.8 |
| `env_land_chrome_co` | 1.7–2.2 | 1.4–1.8 | 0.6–0.9 | 0.2–0.7 |
| `env_chrome_co`, `env_land_plastic_co` | 1.7–2.0 | 1.4–1.6 | 0.7–0.8 | 3.0–3.7 |
| `env_roughness_co` | 0.6–0.7 | 0.5–0.6 | 0.3 | 0.3–0.4 |

- `env_land_co` is the right default. The chrome images make a metal brighter than the scene that lights it, which is a look and
  not a mistake. The last column is why the images without a dark ground light up the underside of an object.
- All of them fall short under clouds, so metal looks darker than it should when overcast. In shade the reflection is not
  switched off: metal with no direct sun still shows the sky of the image. There `physical` leaves plain steel 6 levels darker than its
  source, textured metal 2 brighter and the rest 2 darker (photographed at dawn).
- **A custom image did not pay.** One with every mip blurred for its gloss took 1 to 2 levels off the error of metal while P was 300
  (photographed). With P from the roughness it takes off nothing (8.9 against 8.5, computed).

## What vanilla ships

### Metal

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

- `weapon` and `tool` come from this table: `_co` × 0.38 or × 0.60 on metal, G × `specular[]` of about 100 or 125, with
  `specular[]` 0.8, `specularPower` 150 and `fresnel(0.7,0.8)`.
- **Vanilla metal reflects little too.** `specular[]` × F0 is the most that a material can reflect head-on. Over 392 weapon rvmats
  its median is 0.12 and its 90th percentile 0.25; real steel is about 0.56. That is why `physical` stands out next to them.
- Exposed metal is about 3 to 4 times more specular than the rest of its own atlas. That contrast is what reads as wear.
- Bare metal is often *not* glossier than the finish around it: G and B correlate negatively in 6 of the 11 firearms
  and 6 of the 16 tools. Five of the tools ship a constant B = 255 and set the highlight width with a low `specularPower`.
- G means nothing without its rvmat. Compare G × `specular[]` × F0, never G alone.

### Everything else

(claim: CLAIM-TEX-VANILLA-MATERIAL-LEVELS) 200 `Super` materials, chosen by hand from their file names, one row per kind. Each
cell is the median of the per-asset medians, with the quartiles in brackets. "Reflects head-on" is `specular[]` × G × F0; for
a real non-metal it is about 4 %. "Equivalent roughness" is the GGX roughness with the same highlight width,
`(2 / (B × P + 2)) ** 0.25`.

| Material (n) | Colour, linear | Reflects head-on, % | Equivalent roughness | `_smdi` G / B, 0–255 | `specular[]` | Power |
| --- | ---: | --- | --- | --- | ---: | ---: |
| woven cloth (31) | 0.05 | 0.1 (0.0–0.3) | 0.60 (0.52–0.71) | 7 / 74 | 0.60 | 55 |
| coated cloth (9) | 0.05 | 0.4 (0.4–1.0) | 0.54 (0.52–0.57) | 27 / 96 | 0.50 | 55 |
| leather (22) | 0.09 | 0.7 (0.2–1.1) | 0.54 (0.49–0.59) | 22 / 99 | 0.48 | 62 |
| rubber (8) | 0.04 | 0.9 (0.5–1.1) | 0.51 (0.45–0.54) | 28 / 108 | 0.66 | 85 |
| plastic (26) | 0.03 | 1.3 (0.8–2.6) | 0.46 (0.43–0.57) | 34 / 95 | 0.84 | 112 |
| wood (26) | 0.08 | 0.5 (0.1–1.1) | 0.48 (0.42–0.58) | 24 / 106 | 0.60 | 78 |
| paper and card (10) | 0.23 | 0.8 (0.3–1.6) | 0.49 (0.46–0.62) | 46 / 138 | 0.26 | 67 |
| stone (5) | 0.12 | 2.5 (0.8–3.3) | 0.65 (0.65–0.74) | 43 / 66 | 1.00 | 40 |
| ceramic and enamel (10) | 0.21 | 2.4 (0.7–4.7) | 0.47 (0.43–0.53) | 29 / 130 | 1.00 | 90 |
| painted steel (16) | 0.06 | 0.8 (0.4–1.8) | 0.45 (0.39–0.51) | 41 / 102 | 0.57 | 93 |
| clear glass (14) | 0.11 | 3.5 (1.1–5.1) | 0.34 (0.29–0.43) | 125 / 133 | 0.61 | 278 |
| raw flesh and fish (10) | 0.16 | 8.4 (2.6–10.3) | 0.25 (0.23–0.43) | 88 / 129 | 0.66 | 1000 |
| fruit and vegetables (13) | 0.17 | 1.2 (0.6–1.9) | 0.47 (0.47–0.53) | 81 / 129 | 0.89 | 80 |

- **Leather, wood, rubber, plastic, paper, painted steel and coated cloth reflect 3 to 9 times less than the real thing, and
  woven cloth about 50 times less**; stone, ceramic and glass come close. That is the matte look of the game, and it is why a
  PBR asset converted faithfully looks wet or plastic next to them. To blend in, scale `specular[]` down to the row above; to
  look real, use `physical`. Do not mix the two in one object.
- **Raising `specular[]` alone is not the way to 4 %.** Done on vanilla objects it turned a pair of leather boots and a hunting bag into
  silvery plastic, because their power of 80 to 100 makes a strong sun highlight; a barrel, rubber boots, a helmet and a wooden crate
  hardly changed (photographed). Lower the power first.
- Read G, `specular[]` and the curve together. Plastic ships `specular[]` 0.84 and woven cloth 0.60, but G is 34 against 7.
- Glossy organic things are the exception: raw meat and fish use a power of 1000, a flat colour instead of a Stage7 image, and a G
  high enough to pass 4 %.
- Clothes share one `_smdi` between colour variants, so a dark and a light shirt reflect the same.

## Cavities: less specular and less colour

[EXACT][CLAIM-TEX-METAL-CAVITY-CENSUS] In 43 vanilla weapon and attachment materials that have their own `_as`, the occluded
texels (`_as` G) are also darker in `_smdi` G and in `_co`. Medians relative to the open texels of the same atlas (AO over
225), quartiles in brackets:

| AO, 0–255 | `_smdi` G | `_co` luma |
| --- | --- | --- |
| under 80 | × 0.33 (0.11–0.59) | × 0.48 (0.19–0.88) |
| 80–140 | × 0.53 (0.36–0.77) | × 0.59 (0.46–0.97) |
| 140–200 | × 0.73 (0.58–0.91) | × 0.74 (0.65–0.98) |

The G column is what the shader needs, because `_as` does not reach the reflection. The `_co` column is a habit: `_as` already
darkens the diffuse. `physical` multiplies G by the AO and writes the square root of the AO in `_as`; the other profiles write the AO
as it is, and only in `_as`.

## Fine relief at a distance

(claim: CLAIM-TEX-NORMAL-VARIANCE-GLOSS) The smaller copies of a `_nohq` lose the relief finer than their texels, and the gloss stays, so a
rough surface looks more polished from a distance (see "How ImageToPAA makes the smaller copies" in `map-conventions.md`). The
known remedy is to widen the highlight in the smaller copies of the `_smdi` by the relief that was lost. Photographed on 14 pairs of
spheres with P at 300, mean error against the source averaged inside each pixel:

| | Midday | Overcast | Low sun |
| --- | ---: | ---: | ---: |
| Copies of ImageToPAA | 16.5 | 6.6 | 15.6 |
| Corrected copies | 14.9 | 5.3 | 13.4 |

It helps where a polished surface carries fine relief (steel with 20° of relief: 23.5 to 14.0 at midday), does next to nothing for rust,
zinc, canvas or leather, and makes chrome worse at midday (12.3 to 18.5). **With P from the roughness it is not worth it**: metal stays at 8.5 to 8.6 and the rest gets worse, 4.4 to 5.2; only the
brushed steel gains, 13.5 to 11.3 (computed). Use ImageToPAA as it is.

## Coloured metal

G is one number per texel, so it cannot carry a hue. A brass and a copper, mean error of three lights with `physical`: 16.1 and 9.4
with the missing hue in `_co`, 8.3 and 8.0 with the hue in `specular[]` (computed; with P at 300 the photographs gave the same order for
brass, 24.0 against 15.2 at midday). The second needs a section of its own, because `specular[]` belongs to the rvmat.
`--tint-specular` wrote 2.02, 1.69, 0.87 for the brass and 2.11, 1.42, 1.20 for the copper.

Vanilla tints the reflection in `specular[]` too (870 of 5,509 `Super` materials with a non-black `specular[]` have a tint over
8 %), or in the Stage7 image. Values above 1 are used: `badge_livonia.rvmat` ships 3 and `mirror.rvmat` 2.

| Material | `specular[]` | Power | Stage6 | Stage7 |
| --- | --- | ---: | --- | --- |
| `structures\residential\firedep\data\chrom.rvmat` | 0.86, 0.65, 0.20 | 300 | `fresnel(1.17,0.94)` | `env_chrome_co` |
| `gear\food\data\foodcan_100g.rvmat` | 0.65, 0.58, 0.36 | 280 | `fresnel(4.26,1.23)` | `env_mirror_co` |
| `weapons\pistols\de\data\deagle_g.rvmat` (diffuse 0.5) | 1, 1, 1 | 350 | `fresnel(1.2887,2.4191)` | `env_gold_co`, coloured |
| `weapons\pistols\de\data\deagle.rvmat` (diffuse 0.5) | 1.15, 1.15, 1.15 | 550 | `fresnel(4.15,0.14)` | `env_land_chrome_co` |

## Surfaces with more than one highlight

A Super material has one highlight per texel. Where the real surface has two, choose which one to keep.

(claim: CLAIM-TEX-LACQUER-RUNTIME) **Paint under a clear coat** (car paint, varnish, polished plastic): use the roughness of the paint, not
of the coat. On a red lacquer that left an error of 5.1, 2.9 and 6.6 (midday, overcast, low sun), against 8.0, 3.8 and 8.1 with the roughness
of the coat. By hand, with the colour as it is, a power of 300 and G at 0.17 (`specular[]` × G × F0 of about 0.1), 5.6, 1.8 and 5.9
(photographed). The order is the same in silver paint (9.3 against 26.0), blue metallic paint (15.5 against 21.6), waxed green paint (6.8
against 8.7) and polished black plastic (8.0 against 12.2), computed as a mean of the three lights.

(claim: CLAIM-TEX-NAP-RUNTIME) **Cloth with a nap** (wool, felt) shines at the edges, and the rule does not draw that. Write its material by hand:
`fresnel(1.5,0.01)`, G 0.5, `specularPower` 2, `specular[]` in the tone of the nap with its largest channel at 1, and `_co` × 1.6 for wool or
× 1.4 for felt (linear). Photographed against a reference with a layer of sheen, error of the rule and then of the recipe:

| | Midday | Overcast | Low sun |
| --- | ---: | ---: | ---: |
| Wool | 9.7, 7.6 | 3.7, 2.3 | 6.6, 3.6 |
| Felt | 17.6, 10.1 | 7.1, 2.7 | 12.1, 4.6 |
| Velvet | 13.2, 14.3 | 4.7, 4.1 | 8.0, 4.8 |

Velvet only gains with a low sun. Cotton does not need it: the rule stays at 5.5, 1.7 and 3.8.

(claim: CLAIM-TEX-BRUSHED-METAL-RUNTIME) **Brushed metal**: Super cannot stretch a highlight. If the source has one roughness along the brushing and another across it, **use their geometric mean**, `sqrt(a × b)`. Photographed on
spheres on 2026-12-30 under three lights, mean difference in levels of 255 from an anisotropic GGX, for the pairs 0.6 and 0.25, 0.45 and 0.2, 0.35 and 0.15: 21.4, 16.1 and 12.7 with the mean; 25.3, 18.4 and 13.1 with the smaller one;
27.8, 22.0 and 17.3 with the larger. Fine streaks along the brushing in the `_nohq` take off another 0.2 to 1.4.

## Night, rain, detail, damage and glass

(claim: CLAIM-TEX-SUPER-OTHER-INPUTS) Measured on the same charts:

- **Lamps.** A spot light at night follows the formula with `0.031 × P` instead of `0.105 × min(P, 137)`: weaker than the sun and with no
  ceiling up to 300. Bright highlights also bloom. `physical` is closer to the source than the same rule with P at 300 there too: 13.6
  against 15.5 for metal and 5.7 against 7.2 for the rest (computed). In the photographs under the spotlight the error is larger, 24.5 and
  10.4, and `--tint-specular` pays more than by day: the brass goes from 53.5 to 18.4.
- **With a torch, polished metal goes black.** Mean light of a steel ball next to a white one, photographed at midday and at night with the Flashlight of
  the game 2 m away (the Universallight gave the same):

  | Roughness of the steel | 0.1 | 0.2 | 0.3 | 0.4 | 0.5 | 0.6 | 0.8 |
  | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
  | Midday | 0.26 | 0.32 | 0.39 | 0.47 | 0.53 | 0.58 | 0.52 |
  | Flashlight | 0.04 | 0.07 | 0.12 | 0.23 | 0.33 | 0.43 | 0.50 |

  Only the small highlight is left, because there is no sky to reflect. Wood, polymer, cloth and paint keep their level or gain a little. **What has to
  be recognised at night needs zones of roughness 0.4 or more**: wear, paint, a sticker. Photographed on 2026-12-30 with rifles of plain steel in front of concrete, lit by a flashlight from 2, 5 and 10 m; light of the rifle over that of
  the concrete: 0.01, 0.01 and 0.19 with a roughness of 0.2; 0.13, 0.14 and 0.30 with 0.3; 0.59, 1.30 and 2.94 with 0.4; 1.53, 2.76 and 5.37 with 0.5; 1.58, 1.86 and 5.33 with 0.6. The vanilla M4A1: 0.14, 0.37 and 0.64.
- **The torches of the game are warm**: grey comes out with 1.14 times more red than blue under the Flashlight and the Universallight, and 1.48 under the Headtorch. The
  light follows the angle as `n·l`, and the automatic exposure hides the distance: from 2 to 10 m only the Headtorch faded, to 0.55.
- **Rain does not change a material.** Objects at rest kept their brightness, 0.99 to 1.05 of the overcast photograph. A wet look has
  to come from the maps or from another rvmat.
- **`_dt` multiplies the colour by twice its value**, so 0.5 is neutral; its alpha does nothing. **`_mc` blends by its alpha.** Neither of
  them, nor the vanilla weapon damage macros, touches the reflection (1.00 to 1.02): worn paint keeps shining like new
  unless its `_smdi` changes too.
- **Normal maps are exact and DirectX.** A map that leans 5, 10 or 20° leans the surface by 5.0, 10.0 and 19.5°.
- **Emissive light is multiplied by `_co`**: a black texel hardly glows. From 1 up the fourth number multiplies it too; under 1 the light shows only
  in the dark. Levels in `rvmat-cookbook.md`, "What the four numbers of `emmisive[]` do". A map in `Stage8` lights only some parts, if the material
  has a `TexGen` class (`engine-visual-levers.md`, "Emissive map").
- **Indoors the reflection of the sky stays**, so polished metal stands out in a dark room (`engine-visual-levers.md`, "Indoors and underground").
- **Glass**: the alpha of `_co` is the opacity, exact from 0.05 to 1, and the reflection keeps 86 to 106 % of its strength whatever the
  alpha, so a clear pane still reflects. At alpha 0 nothing is drawn, not even the reflection. Recipe in `rvmat-cookbook.md`, "A clean pane".

## MatPBR, the native PBR shader

It runs, and it stays further from the source than `physical`, both with the source maps as they are and with maps corrected for it
(photographed). Numbers and the reasons in `matpbr-emat-pipeline.md`, "Measured in game".

## Taking comparable photos in game

- Fix the date, the hour and the weather, wait for the clouds to settle, and use a free camera with the same position, target
  and field of view for every variant. Two captures that differ in any of those do not compare materials.
- Lock the exposure with `World.SetEyeAccom`. In the test scene values under 0.5 made no further difference, and −1 blacked the
  picture out.
- Photograph at midday, with a low sun and overcast. A pale `_co` hides at midday behind the highlight and shows when overcast.
- A white, a grey and a black reference in the same picture tell whether two photos share exposure.
- Watch the shadows between neighbours. Spheres 12 cm apart shaded each other, and the light had to be measured again on the part of
  each sphere that nothing shades.
- Metals clip at midday. The screen stops separating levels above about 222 of 255, so judge polished metal with a lower sun.
- The light is in text files: `P:\DZ\data\lighting\lighting_default.txt` and one more for each of the other ids of
  `P:\scripts\3_game\worldlighting.c:3-6` (dark night, Sakhal, Nasdara). In the default file the sun is 4 to 8 times as strong as
  the ambient light when it stands at 4 to 12°, 14 times at 16°, 18 at 35° and 21 at 60°; overcast, 0.3 to 0.8. With those numbers the
  error of `physical` stays between 9.5 and 10.9 on metal and between 4.8 and 7.4 on the rest at every height of the sun (computed).
  The ratio between the two only holds for the default table: on the one of Nasdara the numbers give 7 and the photographs 38
  (`engine-visual-levers.md`, "The light is not the same on every map").
- Shading does not follow a sun lower than about 15°. At 06:01 and 06:27 on 22 September the highlights sat where a sun at 15.5° puts them.

## Limits

- One DayZ version, one place, one set of video settings.
- The reference is a GGX model lit by the same sun and by the same Stage7 image. It shows whether the maps carry the source,
  not whether the source is good. A wrong colour in the source arrives intact: the plastic of the SMG used as a test is plum
  coloured (sRGB 66, 53, 53) in its own base colour.
- **A painted metal part is not metal** in a PBR set: its metallic is near 0 and no profile darkens it. Check that the metallic
  map really has white texels before choosing one.
- Partly metallic texels are blended linearly, so a metallic map that is grey all over darkens everything partway. A correction for those
  texels was photographed and dropped: 4.9 levels of error with it, 5.2 without it.
- Glass, skin, hair, foliage and terrain use other shaders or other curves, and `physical` does not cover them.
