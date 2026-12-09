# Optics and Reticles

This reference covers optic view models, reticle textures and the materials that draw them. It combines the optic leads of the MIT Blender add-on "DayZ Model Tools" 1.37.2 with what the vanilla optic config and `.rvmat` files under `P:\DZ\weapons\attachments\optics` actually declare. The config and rvmat fields below are quoted from those vanilla files; the addon's 2D/3D geometry, eyepiece PNG layout and reticle-alpha recipe cannot be read from text files, so they are recorded as leads and marked.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Statements cited that way are `source_verified` — read in the mod's files, not run in game.

## Two optic view paths (added 2026-11-30)

DayZ has two optic view paths. **3D** (`modelOptics="-"`): the camera sits at `eyeScope` and looks through the optic's own model; a collimator's reticle is drawn through the `reddot` hidden selection, which the add-on reports (DayZ Model Tools 1.37.2, see references/dayz-model-tools-harvest.md) and the vanilla script confirms (see "Script side of the 3D dot" below); that the selection sits on the glass is the model's choice. Vanilla: `memoryPointCamera="eyeScope"` and `modelOptics="-"` with `opticsZoomMin=0.52359998` on `M4_CarryHandleOptic` (`P:\DZ\weapons\attachments\optics\config.cpp:127-132`) and on `M68Optic` (`:334-342`); `M68Optic` declares `hiddenSelections[]={"camo","reddot"}` (`:269-273`), lists `lensglass_ca.paa` in the first level of its `GlobalHealth` `healthLevels[]` (`:296`) and points `opticSightTexture` at `collimdot_red_ca.paa` (`:350`).

**2D** (`useModelOptics=1`, `modelOptics=opticview_*.p3d`): in the add-on's generated model the reticle quad is always present, while the full-screen glass quad appears only for the `reticle` and dot kinds, not for an eyepiece. Vanilla: `useModelOptics=1` with `modelOptics="\DZ\weapons\attachments\optics\opticview_longrange.p3d"` (`config.cpp:1270-1272`, `:1390-1391`), `opticview_mark4.p3d` (`:1813`) and `1PN51_opticview.p3d` on `KazuarOptic` (`:2649-2651`); in the `OpticsModelInfo` blocks of mark4 and `KazuarOptic` the complete declaration is `hiddenSelectionsTextures[]={""}`, one entry whose value is the empty string, not a zero-length array: `hiddenSelectionsTextures[]=` followed by `{`, `""`, `};` (`P:\DZ\weapons\attachments\optics\config.cpp:1846-1849` and `P:\DZ\weapons\attachments\optics\config.cpp:2676-2679`), with the `reddot` selection in `hiddenSelections[]` immediately above (`:1842-1845`, `:2672-2675`); the file's other two `OpticsModelInfo` blocks, on `HuntingOptic` and `StarlightOptic`, declare the same two arrays (`:1420-1427`, `:2874-2881`). The camera memory point is per asset, not a marker of the 2D path: `eyeScope_temp` on the first longrange class and on `KazuarOptic` (`:1268`, `:2647`), but plain `eyeScope` on the second longrange class and on mark4 (`:1388`, `:1810`).

**`preloadOpticType` names a class you have to declare yourself.** [EXACT] The 2D optic of the mod sets
`preloadOpticType = "Preload2DOptic_EoTech_VUDU"` inside its `OpticsInfo` (Moon:
MoonOptics/Attachments/Optics/vudu/config.cpp:61) and then declares that class beside the optic entries, with
`scope = 0` and `model` pointing at the same `opticview_vudu.p3d` as `modelOptics` (Moon:
MoonOptics/Attachments/Optics/vudu/config.cpp:101) — `scope = 0` keeps it out of the editor and out of loot, and
the engine still needs the class to exist or the field points at nothing. Its FOV is `0.2/1.5` to `0.2/6.55`
(:65), not `0.3926/zoom`: the base constant is per asset (see §Zoom and FOV), so copy a zoom pair you have seen
work instead of deriving one.

The addon places the 2D reticle quad at `z=-0.045`; a glass quad at `z=-0.0277` (its header comment rounds this to `-0.028`) exists only for the `reticle` and dot kinds, while an eyepiece instead adds four black surround quads at the reticle depth and has no glass quad. That is geometry of its generated `opticview_*.p3d`, not something these config files settle. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Script side of the 3D dot (added 2026-12-07)

[EXACT][CLAIM-TEX-OPTIC-REDDOT-SCRIPT] `ItemOptics.InitReddotData()` reads the dot from `cfgVehicles <type> OpticsModelInfo` for a 2D optic and from `cfgVehicles <type> OpticsInfo` for a 3D one (`P:\scripts\4_world\entities\core\inherited\itemoptics.c:374-386`). When that class exists, the index comes from `FindOptics2DSelection("reddot")` in 2D and from `GetHiddenSelectionIndex("reddot")` in 3D (`:389-394`), and `opticSightTexture` and `opticSightMaterial` are read when present (`:396-407`). `ShowReddot()` runs on the client only (`:414-418`) and returns when there is no `reddot` (`:426-429`). It leaves the 2D path to `OnDrawOptics2D` (`:431`). For a 3D optic it writes the texture and the material into that hidden selection when the dot is shown, each only if it is not empty, and empty strings when it is hidden (`:432-446`). `UpdateOpticsReddotVisibility()` shows the dot while the optic `IsWorking()` and `IsSwitchedOn()`, and hides it otherwise (`:275-284`). `IsSwitchedOn()` is true only when the item has an energy manager that is switched on (`:268-273`). The iron-sights camera calls the update (`P:\scripts\4_world\entities\manbase\dayzplayer\dayzplayercameraironsights.c:348`).

So a 3D dot sight needs three things:

- a `reddot` entry in `hiddenSelections[]` with `""` at its index in `hiddenSelectionsTextures[]`, as in `M4_T3NRDSOptic` (`P:\DZ\weapons\attachments\optics\config.cpp:386-395`);
- `opticSightTexture` and `opticSightMaterial` inside `OpticsInfo`;
- an energy manager, because without one `IsSwitchedOn()` is false and this path never shows the dot.

This was read in the `P:\scripts` copy behind the pack's DayZ 1.30.164423 line numbers and not run in game here. A script that writes the dot itself, as some mods do for several reticles, should look up the index with `GetHiddenSelectionIndex("reddot")` rather than hard-code it (`references/weapon-texturing.md`, Optics).

## Reticle and lens materials (added 2026-11-30)

| Vanilla file | What it is | Evidence |
| --- | --- | --- |
| `nodiffuse.rvmat` | Super, no diffuse, procedural CA, `NoReceiveShadow` | `P:\DZ\weapons\attachments\optics\data\nodiffuse.rvmat:2-12`, `:15` |
| `opticview_default.rvmat` | Super, procedural CA/NOHQ/DT/MC/AS/SMDI plus fresnel and CO stages | `P:\DZ\weapons\attachments\optics\data\opticview_default.rvmat:7-99` |
| `collimdot.rvmat` | Super + `AddBlend`, `emmisive[]={8,8,8,1}`, red dot in Stage8 | `P:\DZ\weapons\attachments\optics\data\collimdot.rvmat:4`, `:9-12`, `:97-99` |
| `nodiffuse_glowing.rvmat` | Super, `emmisive[]={3,3,3,1}`, `NoReceiveShadow` | `P:\DZ\weapons\attachments\optics\data\nodiffuse_glowing.rvmat:4`, `:8-11` |
| `tritium_medium.rvmat` | Super + `AddBlend`, `emmisive[]={1.25,1.25,1.25,1}` | `P:\DZ\weapons\attachments\optics\data\tritium_medium.rvmat:5`, `:10-13` |
| `lensglass_clearer.rvmat` | lens glass; `renderFlags[]={"NoZWrite"}` (keyword lower-case, value capitalised) | `P:\DZ\weapons\attachments\optics\data\lensglass_clearer.rvmat:9-12` |

`opticview_default.rvmat` is self-contained: its stages are procedural inputs — Stage6 is a fresnel (`P:\DZ\weapons\attachments\optics\data\opticview_default.rvmat:82` to `:84`) — and it does not reference `lensglass_ca.paa`. The addon groups `opticview_default.rvmat` with `lensglass_ca.paa`; in the vanilla files read here they are separate (the `_ca` lens textures are used by the optic classes, e.g. `config.cpp:296`). `tritium_medium.rvmat` is the `opticSightMaterial` both for 3D PSO-family sights, in `OpticsInfo` (`config.cpp:2046`, `:2175`, `:2298`), and for 2D sights, in `OpticsModelInfo` (`config.cpp:1888`, `:2718`, `:2920`).

**A reticle can be a procedural colour, with no texture at all.** [EXACT] `opticSightTexture` takes the same
`#(...)` colour strings an rvmat uses — the four numbers are `r,g,b,a`, whatever the `argb` in the format string
says (`4_world/entities/building/underground/entrance/land_underground_panel.c:23` writes red as
`color(1,0,0,1.0,co)`) — and this mod's pistol red dot writes
`opticSightTexture = "#(argb,8,8,3)color(1,0,0,0.75,ca)"`, a red disc at 0.75 alpha with no `_ca` paa behind it
(Moon: MoonOptics/Attachments/Optics/HolosunHS507C/config.cpp:77). It is still painted into a hidden selection: the
engine calls `SetObjectTexture(m_reddot_index, ...)`, resolves that index from the `reddot` entry of
`hiddenSelections[]`, and returns before the write when there is none
(`4_world/entities/core/inherited/itemoptics.c:426-437`). This class declares `hiddenSelections[] = {}` (Moon:
MoonOptics/Attachments/Optics/HolosunHS507C/config.cpp:45), so as configured its dot never draws; the working
shape in the same mod is `hiddenSelections[] = {"reddot"}` with `hiddenSelectionsTextures[] = {""}` on the Vortex
(Moon: MoonOptics/Attachments/Optics/VortexAMG_UH1/config.cpp:43). Copy that pair and put the procedural string in
it. The rest of the same `OpticsInfo` is a complete 1× block to start from: `modelOptics="-"`,
`opticsZoomMin/Max/Init = 0.5236`, `PPMaskProperties[]={0.5,0.5,0.4,0.05}`, `PPLensProperties[]={1,0.15,0,0}`,
`PPBlurProperties=0.2`, `discreteDistance[]={25,50}` (Moon: MoonOptics/Attachments/Optics/HolosunHS507C/config.cpp:58).
Its magnified siblings in the same mod (4× ACOG, 1-8, 1-6, HAMR, 6×) swap the base constant and the zoom fraction
for `0.3926/zoom` — that author's tuning, not vanilla values — and the dot still needs an energy manager to appear
at all (see §Script side of the 3D dot).

**`collimdot.rvmat` belongs on the model's glass only.** The addon author reports that applying it to an eyepiece tints the whole screen; that placement effect was not reproduced here. Use `nodiffuse_glowing.rvmat` for a red-dot/chevron/holo quad and `tritium_medium.rvmat` for the optional glow layer (the `opticview_p3d` glow quad), then verify the result in the scope. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

**Killing the lens glint: vanilla's no-reflect lens glass, re-pointed.** [EXACT] A Super glass normally carries
Stage7 = an `env_*` map (`rvmat-cookbook.md` stage map) — vanilla's own optic glass, `lensglass_clearer.rvmat`,
puts `env_co.paa` there — so the optic hands back the sky and shows everyone where the shooter is. DayZ already
ships the counter-material: `dz\weapons\attachments\optics\data\lensglass_noreflect.rvmat` has `specular[]={0,0,0,1}`,
`specularPower=1000`, Stage6 `fresnel(0.98,0.01)` and Stage7 `#(argb,8,8,3)color(0,0,0,1,CO)`, a black stage where
the env map would be, and the file the mod ships, `lensfix/data/moon_lensglass_noreflect.rvmat`, is byte-identical
to it — same hash — which is where those constants come from (Moon: lensfix/data/moon_lensglass_noreflect.rvmat:5);
none of the nine rvmats in that folder, itself included, references an `env_` map at all. What the mod
contributes is the wiring: that rvmat written last in `hiddenSelectionsMaterials[]`, the slot of the glass
selection `zbytek` (Moon: lensfix/config.cpp:45), on ten vanilla optics re-declared whole rather than inherited,
because one entry of an inherited array cannot be swapped in place. [INFERRED] That `specular` 0 plus a black Stage7 is what removes the
glint is the arrangement the vanilla file makes, not measured here: put the optic beside a vanilla one at several
hundred metres before shipping. Keep the rest of the glass constants from the family you copied — `specularPower`
is 1,000 here, 2,500 on `niva_glass`.

## Zoom and FOV (added 2026-11-30)

Vanilla expresses the 1× field of view as `0.52359998` (≈ `0.5236`) and most magnified ones as `0.3926 / zoom`:

- 1×: `opticsZoomMin/Max/Init=0.52359998` on `M4_CarryHandleOptic` (`config.cpp:130-132`) and on `ACOGOptic`'s iron-sight weapon override (`:832-834`).
- Magnified 3D: `0.3926/4` (`config.cpp:817-819`), `0.3926/6.0` (`:952-954`), `0.3926/3.5` (`:1076-1078`), `0.3926/2.38` (`:1183-1185`).
- Magnified 2D: `0.3926/2.08` to `0.3926/7.5` (`config.cpp:1280-1282`), `0.3926/4` to `0.3926/12` (`:1400-1402`), `0.3926/3.5` to `0.3926/10` (`:1822-1824`), `0.3926/3.5` (`:2659-2661`).
- Exception: the PSO family writes `0.3926/4*5/4` (`config.cpp:2047-2049`, `:2176-2178`), so the plain quotient is not universal.
- `opticsDisablePeripherialVision=0.67000002` accompanies those magnified optics (`config.cpp:1273`, `:1393`, `:2652`), but it also appears on the 1× `M68Optic` (`:337`), so it is not a magnified-only marker.

So `fov(zoom) = 0.3926 / zoom` for a magnified optic and `0.5236` at 1× are the add-on's simplified `fov()` (rounded at 1×, with no `*5/4` case), fitted to the common vanilla forms above, not a vanilla rule. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## 2D eyepiece layout (added 2026-11-30)

A 2D sight uses a square RGBA PNG as the eyepiece: in the candidate script the reticle is fitted inside a circle at 92 % of the canvas by default, and the area outside the circle is opaque black; the add-on's own composer fits an eyepiece image to 92 % of the canvas (100 % for a dot) with a soft black ring outside 94 %. If the source image already carries alpha, use it as-is; if not, derive it from luminance (next section). Keep the reticle centred and preserve its aspect ratio; do not stretch it to fill the square. [DESIGN] The black surround can be `#(argb,8,8,3)color(0,0,0,1,co)`.

The selection names the addon targets are `reticle` (the reticle quad), `reddot` (the optional glow quad) and `zbytek` (the black surround in an eyepiece; in the reticle/dot kinds the full-screen glass quad is tagged both `scope` and `zbytek`, and an eyepiece has no `scope` quad). Of those, only `reddot` appears in the vanilla optic config read here, as the `OpticsModelInfo` hidden selection (`config.cpp:1842-1845`, `:2672-2675`); the other three are model-internal selection names and were not found in the text files, so treat the full set as a lead. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Reticle alpha from a flat image (added 2026-11-30)

If the source has no meaningful alpha, derive it from luminance: take the mean of the four corner patches to decide whether the background is light or dark, then `alpha = clip(((1−lum) if light else lum)/0.92 − 0.08, 0, 1)`. In the candidate script `reticle_alpha.py`, a light background keeps saturated pixels (saturation ≥ 0.25, e.g. a red dot) in colour and forces the rest to black, without boosting their alpha; on a dark background it keeps the bright lines as-is. It composites into a square canvas (1024 by default), fits the reticle to the fill fraction (0.92 by default), and paints everything outside that circle black opaque with a hard edge. The add-on's `compose_reticle` differs there: it boosts alpha by saturation and caps neutral lines at 0.05 instead of black, and softens the circle edge. Verify the result in the scope, especially the edge of the circle and the alpha of thin lines. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.
