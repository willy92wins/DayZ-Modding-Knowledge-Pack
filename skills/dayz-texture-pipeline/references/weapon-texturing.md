# Weapon texturing: what vanilla, SNAFU Weapons and an A6 pack ship (added 2026-12-07)

A census of three weapon corpora, read offline on 2026-12-07:

- `VANILLA:` is `P:\DZ\weapons` on the P: drive.
- `SNAFU:` is SNAFU Weapons (Steam Workshop item 2443122116, 11 PBOs, terms DPL-ND), cited by PBO prefix.
- `A6:` is an A6 weapons test pack (13 PBOs; the copy read carries no license text), cited by PBO prefix.

Both mods are studied, not redistributed: this page gives counts and `<corpus>:<path>:<line>` citations in
its own words and copies none of their files. PAA headers were read inside the PBOs, every `.rvmat` and
`config.cpp` was parsed as text, and the binarised `.p3d` files were read as strings. Nothing here was
tested in game unless a line says so. A census shows what authors ship, not what the engine requires: use it
as a range to sanity-check a new weapon, and calibrate against the closest vanilla weapon (SKILL.md rule 4).

## Texture sets and formats

| Suffix | Format | TAGG `SWIZ` | Holds |
| --- | --- | --- | --- |
| `_co` | DXT1 | none | colour |
| `_nohq` | DXT5 | `05 04 02 03` | DXT5nm normal, X in alpha (SKILL.md rule 3) |
| `_smdi` | DXT1 | `08 08 02 03` | R forced to 255, G specular, B gloss (`map-conventions.md`) |
| `_as` | DXT1 | `08 08 02 08` | G ambient occlusion; R, B and A forced to 255 |
| `_ca` | DXT5 | none | colour with alpha |
| `_mc` | DXT5 | none | macro overlay |

[EXACT][CLAIM-TEX-WPN-PAA-FORMATS] The four main suffixes match the table in all three corpora. `_co` / `_nohq` /
`_smdi` / `_as` count 366 / 294 / 312 / 61 in vanilla, 496 / 397 / 399 / 376 in SNAFU and 752 / 480 / 490 / 455
in A6; the only exceptions are one SNAFU `_co` stored as DXT5 and one A6 `_smdi` without a `SWIZ` tag. For these
four suffixes, the first mip is LZO-compressed in every map of both mods and in all but 6 of the vanilla maps,
and the mip chain ends at 4 texels: a 2048² map carries 10 mips, 1024² 9 and 4096² 11.

## Resolution by category

[EXACT][CLAIM-TEX-WPN-RESOLUTION-CENSUS] Longest side of each `_co`. The category comes from path keywords
(optic, magazine, ammunition, attachment; everything else counts as weapon body), so the split is approximate.

| Category | Vanilla | SNAFU | A6 |
| --- | --- | --- | --- |
| Weapon body | 2048: 115 of 165; 1024: 31 | 2048: 242 of 256 | 2048: 197 of 248; 4096: 39 |
| Attachment | 1024: 56 of 73; 512: 8; 2048: 7 | 2048: 78 of 100; 1024: 17 | 2048: 244 of 277; 1024: 27; 4096: 4 |
| Magazine | 1024: 39 of 60; 512: 17 | 2048: 43 of 54; 1024: 10 | 2048: 45 of 68; 1024: 22 |
| Optic | 2048: 14 of 28; 1024: 12 | 2048: 51 of 53 | 2048: 53 of 66; 4096: 8 |
| Ammunition | 1024: 21 of 40; 512: 15 | 2048: 21 of 33; 1024: 9 | 1024: 55 of 93; 512: 26; 2048: 12 |

Vanilla gives 2048 to weapon bodies and keeps attachments, magazines and ammunition at 1024 or below. Both mods
use 2048 almost everywhere, and A6 ships 51 `_co` with a 4096 side (39 weapon bodies, 8 optics, 4 attachments).
The other maps of a set follow its `_co`: `_nohq`, `_smdi` and `_as` have the `_co` size in 816 of 818 SNAFU
pairs and 1 296 of 1 310 A6 pairs. [DESIGN] A pack that wants vanilla's memory profile keeps attachments and
magazines at 1024; 2048 there is the mods' choice, not a vanilla convention.

## Sets and colour variants

[EXACT][CLAIM-TEX-WPN-SET-STRUCTURE] Counting a set as one name stem inside one PBO with any of the four main
suffixes, SNAFU has 617 stems: 257 carry all four maps and 215 only a `_co`. A6 has 795, 417 and 294. The
`_co`-only stems examined were colour variants, whose class swaps `hiddenSelectionsTextures[]` and reuses the
rvmat, and with it the `_nohq`, `_smdi` and `_as`, of the base. SNAFU also ships variant colour maps without the
`_co` suffix (`snafubodytacgrip_Tan.paa`, `_OD`, `_Grey` in
`SNAFU_Guns_02.pbo:Data/Pistol_Grips/Tac_Grip/Textures/`). They came out DXT1 like a `_co`, but the suffix is
what tells TexConvert how to treat a file, so keep `_co` on colour maps.

## Header averages (AVGC) as a calibration range

[EXACT][CLAIM-TEX-WPN-AVGC-PRE-SWIZZLE] The `AVGC` tag of a PAA averages the source image before the suffix
swizzle, not the stored channels. Eighteen files were decoded with ImageToPAA (PAA to PNG), two `_as`, two
`_smdi` and two `_nohq` per corpus:

- a stored `_as` is R = B = A = 255 with the occlusion in G, while its AVGC R and B follow the source;
- a stored `_smdi` has R = 255, and its G and B equal AVGC;
- the AVGC of a `_nohq` matches the mean of the deswizzled PNG.

The header therefore calibrates only `_co`, the G and B of `_smdi`, the G of `_as` and `_nohq`. A vanilla `_smdi`
often reports AVGC R near 0 (p10 = 3) because its source R was 0 before TexConvert forced it to 255.

[EXACT][CLAIM-TEX-WPN-AVGC-MEDIANS] Header medians with p10 to p90 in brackets. Luma is
0.2126 R + 0.7152 G + 0.0722 B of AVGC, without linearisation.

| Map, channel | Vanilla | SNAFU | A6 |
| --- | --- | --- | --- |
| `_co` luma, weapon body | 54 (36–102) | 47 (27–74) | 34 (14–86) |
| `_co` luma, attachment | 48 (28–88) | 43 (27–76) | 28 (13–76) |
| `_co` luma, magazine | 52 (36–88) | 44 (23–80) | 26 (13–58) |
| `_co` R / G / B, all | 60 / 54 / 48 | 48 / 47 / 47 | 35 / 32 / 29 |
| `_smdi` G, specular | 46 (23–84) | 53 (21–83) | 44 (26–83) |
| `_smdi` B, gloss | 101 (50–167) | 110 (62–167) | 128 (103–161) |
| `_as` G, occlusion | 186 (126–228) | 190 (125–233) | 195 (158–231) |
| `_nohq` R / G / B | 128 / 128 / 248 | 127 / 127 / 248 | 127 / 127 / 247 |

A6 albedo is a third to a half darker than vanilla's, and SNAFU sits between them. Specular and gloss ranges
are close in all three. These are sanity ranges, not targets: a weapon calibrated to the A6 medians reads darker
than the vanilla guns beside it.

### Worn edges in numbers (added 2026-12-27)

(claim: CLAIM-TEX-EDGE-WEAR-CENSUS) 93 vanilla materials of weapons, attachments and tools, drawn at random. Convex edges and hollows were found in the `_nohq`,
and the other maps read there, relative to the flat surface around them. Medians, quartiles in brackets:

| | `_smdi` G | `_co` luma | `_smdi` B |
| --- | --- | --- | --- |
| Convex edges, all 93 | × 1.21 (1.03–1.79) | × 1.19 (1.06–1.50) | × 1.00 (0.90–1.04) |
| Convex edges, the 48 with clear wear | × 1.78 (1.38–2.59) | × 1.41 (1.23–1.72) | × 1.00 |
| Hollows, all 93 | × 0.83 (0.52–0.97) | × 0.88 (0.69–1.03) | × 1.00 |

- **Vanilla draws wear with G and colour, and leaves B alone.** The line is 1 or 2 texels wide on each side of the edge at 1024.
- Pistols and melee weapons are worn the most (G × 1.79 and × 1.76), long guns and attachments less (× 1.21 and × 1.22).
- [DESIGN] Raise G together with the colour. Super lights a pale `_co` like plaster, so an edge that is only paler reads as chalk and not as bare metal.

### Common port trap when `_SpecMap` feeds both channels

If metal looks like shiny plastic, check whether the importer copied the same values into `_smdi` G (specular strength) and B (gloss). Choose a G scale against a comparable material in the same light. If bright 4×4 squares remain, check for skipped DXT1 blocks. Restoring a whole block to protect its palette mode leaves it at the old brightness while its neighbours get darker.

[EXACT][CLAIM-TEX-WPN-DXT1-GREEN-ORDER] For example, to scale the six-bit greens by `7/20` (round to nearest, ties to even), work on each mip.
- Rebuild both RGB565 words with only G changed. Compare `c0 > c1` on the **full words** before and after. Keep the edit if the result agrees, even if the greens now match.
- A flip requires both greens to round to the same level `q`. Using the original greens `g0` and `g1`, set `low = q - 1` when `7 * (g0 + g1) < 40 * q`, otherwise `low = q`. Give the larger original green `low + 1` and the smaller one `low`.
- With equal reds and equal blues, `(14, 13)` rounds to `(5, 5)` and needs `(5, 4)` to retain the strict order. The reverse input `(13, 14)` can keep `(5, 5)` because the comparison stays false.
- Verify that the mode, red, blue and selector bits are unchanged. Recompute `AVGC` G from the decoded top mip.
- **Automated check:** run `python scripts/paa_avgc_audit.py <mod_data_dir>` to flag `_smdi` G medians above vanilla p90 (`84`), `G == B` copies, and unexpected `SWIZ` tags.
- **Why G hurts so much:** the sun highlight is `specular[] × G × F0 × specularPower` strong, up to a power of 137, and B cannot dim it (measured in game, `pbr-to-super.md`). A matt polymer needs a low `specularPower` of its own, so keep it in a different rvmat from the metal.
- **Neutral `Stage4`:** write `color(1,1,1,1,AS)`, vanilla's usual form. `color(0,1,1,1)` is neutral too (occlusion is G, here 1) and vanilla ships it, so it is not an error. No vanilla Super material leaves G below 1 untagged, as in `color(0.5,0.5,0.5,1)`; `scripts/rvmat_lint.py` warns about that (`SUPER_STAGE4_MISSING_AS_TAG`).

## Materials

[EXACT][CLAIM-TEX-WPN-RVMAT-CENSUS] Counted over base materials, whose names have no `_damage` or `_destruct`.
Super is the shader of 392 of 405 vanilla base materials, 610 of 611 SNAFU and 577 of 579 A6. Neither mod ships
a shader of its own or a glass shader: lenses use vanilla rvmats (see Optics below). Both mods keep the 7-stage
Super of SKILL.md:

| Stage | Holds |
| --- | --- |
| Stage1 | own `_nohq` |
| Stage2, Stage3 | neutral DT and MC |
| Stage4 | `_as` |
| Stage5 | `_smdi` |
| Stage6 | procedural fresnel |
| Stage7 | environment map |

Stage4 and Stage5 use `uvSource="tex"` wherever they declare one, in all three corpora. Their textures per base
Super material:

| | Vanilla (392) | SNAFU (610) | A6 (577) |
| --- | --- | --- | --- |
| Stage4 `_as` map | 56 | 552 | 539 |
| Stage4 neutral, G = 1 | 332 | 54 | 34 |
| Stage5 `_smdi` map | 351 | 597 | 573 |
| Stage5 procedural `#(...)color(...,SMDI)` | 41 | 10 | 4 |

[EXACT][CLAIM-TEX-WPN-STAGE5-PROCEDURAL] No vanilla firearm material uses a procedural Stage5. The 41 vanilla
base materials that do are:

- 29 optics glass and dot materials in `attachments/optics`, such as `VANILLA:attachments/optics/data/forceddiffuse.rvmat:64`;
- 4 collimator sights, `optics_kolimator_srs*` in `attachments/data`;
- 3 projectiles and 2 explosives;
- one axe (`VANILLA:melee/blade/data/axe.rvmat:59`), one barbed wire and one set of dart gun gauges.

The mods follow the same pattern. SNAFU's 10 are 4 collimator glows and 6 weapon-body materials with
`color(0.025,0.025,0.025,0.025,SMDI)`, such as `SNAFU:SNAFU_Guns_01/Data/AWM/Textures/Body.rvmat:59`. A6's 4 are
glowing reticles. A weapon body without its own `_smdi` therefore has no vanilla precedent. A procedural
Stage5 gives the whole material one specular value and one gloss value, so metal, polymer and worn edges
inside one zone respond alike. [DESIGN] If a pack allows only `_co` and `_nohq` as author maps, split zones
by surface (metal, polymer) so that each rvmat carries its own constants, or derive a `_smdi` per zone during
integration.

[EXACT][CLAIM-TEX-WPN-FRESNEL-ENV] Stage6 `fresnel(1.82,0.71)` is the most common value, but not a vanilla
constant:

- A6 uses it in 533 of its 577 base materials, as a template.
- SNAFU uses it in 265 of 610, then `(0.7,0.8)` in 137 and `(0.4,0.6)` in 109.
- Vanilla uses it in 71 of 392, then `(0.7,0.8)` in 67 and `(5.64,1.81)` in 23.

Stage7 is `dz\data\data\env_land_co.paa` in 603 of SNAFU's 607 materials with a Stage7 path, in 565 of A6's 577
and in 327 of vanilla's 391. Vanilla's other choices include a black `color(0,0,0,1,CO)` (26),
`env_roughness_co.paa` (16), `env_co.paa` (8) and `env_land_optic_co.paa` (4). A6's gold pistols point Stage7
at the vanilla Desert Eagle `dz\weapons\pistols\de\data\env_gold_co.paa`
(`A6:A6_Weapons/Pistols/DesertEagle/DeagleGold.rvmat:92`) or at a gold env map of their own
(`A6:A6_Weapons/Pistols/500SW/SW500_Gold.rvmat:92`). Take the fresnel and env of the closest vanilla weapon
before the census mode (SKILL.md rule 4, LL-571).

Constants follow the author more than the surface:

- A6 is a template: ambient `{1,1,1,1}` in 559 of 577, specularPower 120 in 466, specular between 0.2 and 0.5.
- SNAFU spreads specularPower over 40 to 100 (50 in 116 materials, 40 in 105, 100 in 84). 105 materials set
  ambient, diffuse and forcedDiffuse to 0.1882353 (`SNAFU:GCGN_Guns/Data/Attachements/FAL_magazine/data/magazine_fal_drum.rvmat:1-3`),
  and 81 set ambient alpha to 0.01 (`SNAFU:Guns_01/Data/Spas12/Textures/NEW/MattMetal.rvmat:1`).
  (claim: CLAIM-TEX-WPN-CONSTANTS-RUNTIME) Photographed on spheres, 2026-12-28: the three at 0.188 leave 60 to 67 % of the light on the lit side and more than double the shade, so the weapon
  looks darker and flatter; keep `{1,1,1,1}`, `{1,1,1,1}` and `{0,0,0,0}`. An ambient alpha of 0.01 looks like 1. **An ambient alpha of 0 turns the object black** in the three lights that were tried.
  `forcedDiffuse[]` by itself lights the shaded side as if the sun reached it (`pbr-to-super.md`), and there its fourth number does nothing.
- In vanilla, the most common values are specular `{1,1,1,1}` (95 materials) and specularPower 100 (97) or
  120 (49).

Two outliers are worth knowing. Four A6 glowing reticles put a zero `color(0,0,0,0,NOHQ)` in Stage1 instead of
a neutral normal (`A6:A6_Optics/Optics/OpticReticleTextures/ScopeViews/AcogGlowing.rvmat:31`) and draw the
emissive reticle in Stage8 with `texGen="0"` (`:106-109`). That is the way in which the game reads the
map of Stage8 (`engine-visual-levers.md`). On a flat pane it draws the reticle with a flat normal and with the zero one, dimly at an `emmisive[]` of 1, and with `AddBlend` it nearly vanishes (photographed 2026-12-30). The zero normal is harmless only because they emit: on a sphere
lit by the world it gives wrong light, from 0.6 to 5 times that of a flat normal and with its shaded side 7 to 40 times too bright (photographed 2026-12-28). A thermal
`StageTI` appears in 3 vanilla weapon materials (`cmag100_ti_ca.paa`, `suppressor556_ti_ca.paa`,
`herstal45tactical_ti_ca.paa`) and in neither mod.

## Damage and destruct materials

[EXACT][CLAIM-TEX-WPN-DAMAGE-PAIRS] All three corpora build `_damage` and `_destruct` from the base material by
replacing Stage3 with a damage macro, `dz\weapons\data\weapons_damage_generic_mc.paa` or
`weapons_destruct_generic_mc.paa`:

| Corpus | Damage materials | Destruct materials |
| --- | --- | --- |
| SNAFU | 359 of 382 | 354 of 380 |
| A6 | 367 of 412 | 408 of 456 |
| Vanilla | 149 of 277 | 145 of 277 |

Vanilla has two other families:

- Character macros, `dz\characters\data\generic_damage_mc.paa` and `generic_destruct_mc.paa` (71 and 69),
  used on ammunition boxes such as `VANILLA:ammunition/data/00buck_box_damage.rvmat`. A6 applies them to
  30 optics (`A6:A6_Optics/Optics/BarskaOptic/data/BarskaOptic_damage.rvmat`).
- A metal family: `weapons_damage_metal_mc.paa` (26) and `weapons_destruct_metal_mc.paa` (30), as in
  `VANILLA:attachments/data/m4_bayonet_damage.rvmat`, and `weapons_destruct_metal_smdi.paa` in Stage5 of
  20 destruct materials such as `VANILLA:attachments/magazine/data/m14_mag_destruct.rvmat`.

Vanilla and SNAFU also darken Stage2 DT:

- Vanilla writes `color(0.4,0.4,0.4,1,DT)` at damage and `color(0.3,0.3,0.3,1,DT)` at destruct (32 and
  31 pairs, as in `VANILLA:ammunition/data/22lr_damage.rvmat`).
- SNAFU writes 0.4 and 0.2 (105 and 103 pairs, as in
  `SNAFU:GCGN_Guns/Data/M200/New_Textures/snafubody_damage.rvmat`).

The `healthLevels[]` side is in `config-and-damage.md`.

### Wear that does not show in first person (added 2026-12-29)

(claim: CLAIM-TEX-WPN-FIRST-PERSON-WEAR) A weapon at 40 % or 20 % of health can be drawn as new in the hands of its own player although its
health level is right. Ruined, it does change, and seen from outside every state shows. It happens to vanilla weapons too.

**On a weapon of your own, put `dz\characters\data\generic_worn_mc.paa` at 4 × 4 in Stage3 of the `_damage` materials.** Photographed on
2026-12-28 in first person, at 40 % of health, with a new weapon for every try:

| Stage3 of `_damage` | Repeats | Weapon | Wear drawn |
| --- | --- | --- | ---: |
| `dz\characters\data\generic_worn_mc.paa` | 4 × 4 | custom SMG | 8 of 8 |
| `dz\characters\data\generic_worn_mc.paa` | 2 × 2 | custom SMG | 0 of 3 |
| `dz\characters\data\generic_damage_mc.paa` | 4 × 4 | custom SMG | 3 of 3 |
| `dz\weapons\data\weapons_damage_generic_mc.paa` | 4 × 4 | custom SMG | 2 of 8 |
| `dz\weapons\data\weapons_damage_generic_mc.paa` | 2 × 2 | custom SMG | 0 of 3 |
| a copy of `weapons_damage_generic_mc.paa` under a path of the mod | 4 × 4 | custom SMG | 3 of 3 |
| a scratch map painted for the weapon, in the mod | 4 × 4 | custom SMG | 5 of 5 |
| `dz\weapons\data\weapons_damage_generic_mc.paa` | 4 × 4 | vanilla UMP45 | 1 of 3 |
| `dz\weapons\data\weapons_damage_generic_mc.paa` | 4 × 4 | vanilla MP5K | 0 of 3 |

The rows of 8 mix three ways of wearing the weapon: damaged in the hands (3), from 55 to 45 % in the hands (2) and picked up already worn (3).
The weapons map showed only in two of the last kind. The vanilla weapons were all picked up worn; in the other rows the weapon lost its health
in the hands.

- `generic_worn_mc` draws fine grey scuffs that look natural on steel and polymer. `generic_damage_mc` marks the weapon much more, almost like
  a camouflage; the vanilla M4A1 (4 × 4) and AK101 (1 × 1) carry it, and both showed their wear. `_destruct` can keep
  `weapons_destruct_generic_mc.paa`: the custom SMG and the UMP45 carry it and both looked ruined.
- **What it comes down to:** the change to `_damage` does not reach the screen while its scratch map is not loaded in enough detail, and the
  game does not come back to it by itself. With a worn weapon that looked new in the hands, another one of the same class and just as
  worn was put close to the eyes: the wear came up on the one in the hands too, and stayed after the other was taken away (3 of 3
  weapons). This is what the tests point to, not something read in the engine.
- The wear also came up after going to third person and back (2 of 3) and after writing the material with `SetObjectMaterial` on the client
  (1 of 1). Waiting 10 s, `Update()`, and hiding and showing the weapon with `SetInvisible` did nothing.
- **Not explained:** why some maps fail nearly always and others do not. It is not the picture, since the same file works from another path.
  The recommended map was tried on one weapon model and on one machine.
- **How to check yours:** several photographs in first person, each with a newly created weapon. A look from outside does not find the fault,
  and neither does `GetObjectMaterial`: on the client it returned the healthy material whether the wear was on the screen or not.

## Hidden selections, variants and `healthLevels[]`

- Selection names differ by author:
  - Vanilla uses `camo` (37 of the 59 names declared by its weapon classes), plus `zbytek` on magazines and
    attachments.
  - A6 gives each swappable part its own `camo_<part>` (`A6:A6_Weapons/WeaponScripts/RiflesConfigs/AK/config.cpp:180`).
  - SNAFU uses `color` and `snafu`, with one name per part on its modular rifles (six on
    `SNAFU:SNAFU_Guns_02/Data/Lvoa_556/config.cpp:166`).

  `simpleHiddenSelections[]` is a separate index space (`SNAFU:SNAFU_Guns_05/Data/AK5C/config.cpp:51-52`;
  SKILL.md, simple hidden selections).
- In an optic, the `reddot` slot holds an empty string in `hiddenSelectionsTextures[]`, so the dot starts hidden
  until script writes it. Vanilla `M4_T3NRDSOptic` does this (`VANILLA:attachments/optics/config.cpp:386-395`),
  and so do 79 A6 classes such as `A6:A6_Optics/OpticScripts/AcogOptic/config.cpp:42-44`. The script side is
  in `optics-reticles.md`.
- Some classes write an empty level `{}` at 0.7 and at 0.3: 20 vanilla attachment classes (15 with two
  materials, such as `VANILLA:attachments/light/config.cpp:41-80`), 20 A6 classes and 12 SNAFU classes. Every
  level is empty in 13 A6 classes and in 4 vanilla ones (three ammunition classes and a magazine).
- [EXACT][CLAIM-TEX-WPN-HEALTHLEVELS-MATERIALS] `healthLevels[]` lists the model's materials, not its hidden
  selections. `ACOGOptic` has one hidden selection (`VANILLA:attachments/optics/config.cpp:744-747`) and two
  materials per level, the lens glass and the body (`:763-772`). `ACOGOptic_6x` has two selections (`:864-868`)
  and three materials per level (`:895-905`). [DESIGN] Do not gate a build on the number of materials per level
  equalling the number of hidden selections.
- Colour variants: a vanilla child sets `color`, textures and `scope`; a SNAFU child sets `displayName`,
  textures and `scope`; most A6 children redeclare `hiddenSelectionsMaterials[]` with the parent's own values.
  Few variants change a material for real:
  - A6 has 6, and all of them redeclare `healthLevels[]`, as `A6_HK_Handguard_MI_9_Tan` does
    (`A6:A6_Weapons/WeaponScripts/AttachmentsConfigs/Handguards/config.cpp:272`).
  - SNAFU has 3: 2 redeclare the levels and 1 inherits levels that already list its materials.
  - Vanilla has 16: 3 redeclare (`PSO6Optic`, `VANILLA:attachments/optics/config.cpp:2195`), 4 inherit levels
    that list the variant's materials (`Mag_AK74_30Rnd_Black`, `VANILLA:attachments/magazine/config.cpp:5687`),
    and 9 inherit levels that list only the parent's materials. `B95_Black` is one of them: it sets
    `b95_painted.rvmat` (`VANILLA:firearms/b95/config.cpp:321-332`).

  Variants of this last kind do show damage (photographed 2026-12-28): `Mosin9130_Black`, `SKS_Black` and `M4A1_Green` at 40 % of health wear the `_damage` of their parent under their own colour texture. The engine looks for
  the material of the model, not for the one that the variant put on top (`config-and-damage.md`, "What the first level has to name"). So a variant that only changes the colour needs nothing more. One whose
  material matters, by its gloss or its relief, loses it at the first level that changes: redeclare `healthLevels[]` with damage materials of its own, as A6 does.

## Optics, lenses, reticles and lasers

- Vanilla script (`ItemOptics`, client side) draws a 3D optic's dot by writing `opticSightTexture` and
  `opticSightMaterial` into the `reddot` hidden selection while the optic works and is switched on, and writes
  empty strings when it turns off. The source lines are in `optics-reticles.md`.
- [EXACT][CLAIM-TEX-WPN-LENS-REUSE] Lenses reuse vanilla materials. SNAFU references
  `dz\weapons\attachments\optics\data\lensglass_standard.rvmat` from 45 models, such as
  `SNAFU_Scopes.pbo:Data/SNAFU_Aimpoint_ACO/Aimpoint_ACO.p3d`. A6 references `nodiffuse.rvmat` from 27 models,
  `lensglass_noreflect.rvmat` from 14, `collimdot.rvmat` from 13 and `collimdot2.rvmat` from 2.
  Eight SNAFU models, four Aimpoint M5 and four EOTech EXPS3 variants, name a `reddot_ca.paa` or `redot_ca.paa`
  that their PBO does not contain (`SNAFU_Scopes.pbo:Data/SNAFU_EOTech_EXPS3/EOTech.p3d`). A binarised model
  can carry texture paths that resolve nowhere, so check every texture and material string of each `.p3d`
  against the PBO and vanilla before release.
- Script-driven reticles. These are third-party patterns, described here in this pack's own words:
  - A6 multi-reticle collimator. A net-synced mode integer (`A6:A6_Optics/OpticScripts/Scripts/4_world/Entities/ItemBase/A6_ItemOptics_MultipleReticles.c:4`)
    selects a `_ca` reticle. Each mode writes its reticle, with the vanilla `collimdot.rvmat`, to hidden
    selection 0 and turns a `reticle_knob` animation to phase 0, 0.33 or 0.655 (`:33-48`). Turning it off
    writes empty strings (`:29-32`). Index 0 is hard-coded where vanilla asks `GetHiddenSelectionIndex("reddot")`,
    so it works only while `reddot` is the first hidden selection.
  - A6 night-vision toggle. It writes a green reticle with the vanilla `tritium.rvmat` or a red one with
    `collimdot2.rvmat`
    (`A6:A6_Optics/OpticScripts/Scripts/4_world/Entities/ItemBase/A6_ItemOptics_NVReticle.c:33-41`) and saves
    the choice with the item (`:52-64`).
  - SNAFU laser dot. It chooses one of three dot objects by hit distance (under 6 m, 6 to 15 m, 15 to 1000 m)
    and paints selection 0 of each with a procedural red `CO` and the vanilla
    `dz\weapons\projectiles\data\tracer_red.rvmat`
    (`SNAFU:SNAFU_Scripts/Scripts/4_World/Support/Laser/LaserRed.c:13-19`, `:68-85`).

## Models

- Distinct `.rvmat` strings per binarised model, counting all LODs and penetration materials: 1 to 3 in 330 of
  452 SNAFU models and in 386 of 488 A6 models. The most is 16 in SNAFU
  (`SNAFU_Guns_03.pbo:Data/SNAFU_MAR10/SNAFU_Mar10.p3d`) and 12 in A6 (`Rifles.pbo:M4A1/M4A1_Standard.p3d`).
- Fire geometry uses vanilla penetration materials. `dz\data\data\penetration\metalplate.rvmat` appears in 274
  SNAFU and 107 A6 models, followed by `plastic.rvmat`, `iron.rvmat` and the armour plates.
- ODOL versions: SNAFU has 319 v54 and 133 v56 models, A6 405 v54 and 83 v53.

## UI icons

Both mods ship imagesets whose textures are Workbench-imported `.edds`.
`SNAFU:SNAFU_Guns_01/gui/Imagesets/M1_Gun.imageset:1-8` declares a 2048 reference size and a GUID-prefixed
`.edds` path, and A6's `AttachmentsIcons.edds.meta` records the PNG import per platform. A6's custom slots point
`ghostIcon` at the vanilla imageset (`set:dayz_inventory image:supressor`,
`A6:A6_Weapons/WeaponScripts/AttachmentsConfigs/Suppressors/config.cpp:1214`). SNAFU writes bare names
(`ghostIcon = "missing"`, `SNAFU:SNAFU_Guns_05/Data/M60/config.cpp:452`); whether those resolve was not
checked.

## Checklist for a new weapon pack

[DESIGN] Built from the census above. Verify each item against the closest vanilla weapon before relying on
it.

1. Each material zone has `_co`, `_nohq`, `_smdi` and `_as` at the size of its `_co`. A neutral Stage4
   `color(1,1,1,1,AS)` is fine, as vanilla uses it in 332 materials. A procedural Stage5 on a firearm body has
   no vanilla precedent.
2. Size by category, as vanilla does: 2048 for weapon bodies, 1024 for attachments and magazines, 512 to 1024
   for ammunition. That is about 40 pixels per centimetre (`map-conventions.md`, "Pixels per centimetre in vanilla").
3. Copy the rvmat of the closest vanilla weapon, including its fresnel and env, then check the AVGC medians
   against the vanilla column, not a mod's. From a PBR set, convert with `pbr-to-super.md`, and look for faces with
   an AO of 0 that show when a magazine or an attachment comes off: they are black in game.
4. Each base material gets `_damage` and `_destruct` that change Stage3: `generic_worn_mc` at 4 × 4 for damage,
   because the weapon macro rarely shows in first person ("Wear that does not show in first person"), and the
   generic weapon macro for destruct. Both may also darken Stage2 DT, as vanilla does (0.4 at damage, 0.3 at
   destruct).
5. Write one `camo` hidden selection per swappable zone. A `reddot` slot starts as `""`. `healthLevels[]` lists
   every model material in each level, lens glass included.
6. Prefer texture-only colour variants. A variant that swaps a material redeclares `healthLevels[]` with its
   own damage materials.
7. Optics use the `reddot` selection with `opticSightTexture` and `opticSightMaterial` in `OpticsInfo`. Script
   reticles look up their index with `GetHiddenSelectionIndex`, not a hard-coded 0.
8. Before release, resolve every texture and material string of every `.p3d` against the PBO and vanilla.
