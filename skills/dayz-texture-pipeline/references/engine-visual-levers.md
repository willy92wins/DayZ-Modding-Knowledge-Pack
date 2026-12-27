# Beyond the seven stages: what else the engine offers

Levers that DayZ keeps from Arma 2, or that its engine describes itself, and that the other files of this skill do not cover: an emissive
map, cloth that moves with the wind, a layer projected from above, water, material values changed from script, the light of each map, night vision,
other image formats, and the tools of the diagnostic build to look inside a material.

**Evidence.** Read on 2026-12-27 in the vanilla files under `P:\DZ` and `P:\scripts` and in the text strings of `DayZDiag_x64.exe`
1.30.164.484, or computed from them. **Nothing in this file has been photographed in game**, unlike `pbr-to-super.md`. Sentences that are a
deduction say so. Each lever that vanilla uses can be copied from the file cited; the rest are leads.

| Lever | Who uses it in vanilla | What nobody has checked |
|---|---|---|
| [Emissive map](#emissive-map-stage8-of-super), `Stage8` of `Super` | 85 materials | whether `_co` still multiplies the light |
| [Wind on cloth](#cloth-moved-by-the-wind), `TreeNoFade` + `plantWind[]` | flags, camouflage nets, tarps, hat braids | how far each number moves the cloth |
| [Layer from above](#a-layer-from-above-snow-dust-moss) | 25 `Super`, 35 `Multi` | on a small object |
| [Moving UVs](#textures-that-move-by-themselves) | nobody | everything |
| [Values from script](#material-values-from-script) | post-process only | on the material of an object |
| [BC7 images](#image-formats) | the engine's own images | on an object |

## Emissive map: `Stage8` of `Super`

(claim: CLAIM-TEX-EMISSIVE-MAP-CENSUS) `Super` takes an eighth stage with the parts that shine. It is how to light the cracks, the numbers of a
dial or the windows of a lamp, and leave the rest of the object dark. Of the 5,614 vanilla `Super` materials 131 have it: 85 with a painted
map, nearly all called `*_e_co.paa`, and the others with a neutral colour, a damage macro or nothing. `SuperExt` is not needed; no vanilla
material uses that shader.

```cpp
emmisive[]={1,0.74999982,0.625,8};          // P:\DZ\gear\crafting\data\torch_on.rvmat:4
// ... Stage1 to Stage7 as in any Super material ...
class Stage8                                 // same file, line 137
{
	texture="dz\gear\crafting\data\torch_e_co.paa";
	texGen="0";
};
```

- **Paint it like a `_co`**: the colour of the light where there is light, black everywhere else. 80 % of the torch map is black, and 83 % of the
  one of the burning broom.
- **`emmisive[]` sets the strength.** The strongest channel times the fourth number goes from 0.2 to 1,000, so take the vanilla light that is most like
  yours:

| Object | `emmisive[]` |
|---|---|
| Christmas lights on a headband, on an antler | {1,1,1,15} |
| Burning broom | {8,8,8,4} |
| Embers of a log (`gear\cooking\data\log01burned.rvmat`) | {8.7,1.6,0.2,5} |
| Torch | {1,0.75,0.625,8} |
| Road flare (`gear\consumables\data\road_flare_on.rvmat`) | {1,1,1,64} |
| Car headlights (`vehicles\wheeled\sedan_02\data\sedan_02_lights_e.rvmat`) | {1,1,1,120} |

- **One map, several colours.** Three materials of the reindeer lights share the map and differ in RGB: {100,0,0,1}, {0,100,0,1} and {0,0,100,1}
  (`animals\rangifer_tarandus\data\rangifer_tarandus_xlights_red.rvmat` and its `_green` and `_blue`).
- **Switched off**: a second rvmat with `#(argb,8,8,3)color(0,0,0,1,co)` in `Stage8`, as in `gear\tools\data\broom.rvmat`, or with 0 in RGB.
- The strings of the engine give its `Super` material an `EmissiveMap`. That it is this stage is a deduction from the names and the content of
  the maps. The measurements in `rvmat-cookbook.md`, "What the four numbers of `emmisive[]` do", were made without `Stage8`.

## Cloth moved by the wind

(claim: CLAIM-TEX-WIND-CLOTH) A material alone can make cloth wave: no bones, no `model.cfg`, no script. Vanilla does it with the territory flag, the
school flags, camouflage nets, the braids of a hat that the player wears, the tarps of a fair and a banner.

Copy `P:\DZ\gear\camping\data\flag.rvmat` whole. What makes it move:

```cpp
PixelShaderID="TreeAdv";                     // "Tree" in the nets and the school flags
VertexShaderID="TreeNoFade";
plantWind[]={1,1,100,15.1};
// Stage1 = _nohq, Stage2 = #(argb,8,8,3)color(1,1,1,0.0,MCA)
class Stage4 { texture="dz\gear\camping\data\flag_windmask_co.paa"; uvSource="tex"; /* uvTransform 1:1 */ };
```

- **The mask is its red channel**: 0 where the cloth is fixed, 255 where it is loose; green and blue are 0 in nearly all of them. On the school flag red goes
  from 27 at the pole to 255; on the hat only the braids are not black; the net is 255 all over (an 8×8 image). It is a DXT1 `_co`, 8 to
  1,024 pixels a side.
- **The four numbers.** The text of the material inspector in `DayZDiag` names them:

| Shader | x | y | z | w |
|---|---|---|---|---|
| `Tree`, `TreeAdv` | local speed | stiffness | branch speed `.` smoothness | branch length `.` direction |
| `TreeAdvTrunk` | local speed | stiffness | smoothness | direction |
| `Grass` | local speed | stiffness | smoothness | lightness `.` direction |

  The program stores a repeated line once, so x and y for trees, and z for trunks, are read from the line of `Grass`.
- **Two values in one number.** The part before the point is a hundredth: 0.12 and 0.34 are written `12.34`. So 60.95 is a branch speed of 0.60 and a
  smoothness of 0.95, and 15.1 is a branch length of 0.15 and a direction of 0.1.
- What the engine says of each: stiffness is "how much wind affects move, 0 = disabled", so in spite of its name more moves more; branch speed and branch
  length, "0 = disable"; smoothness, how much the noise is smoothed; direction, "1 = full, 0 = no affection, only global wind".

| Object | `plantWind[]` |
|---|---|
| Territory flag | {1,1,100,15.1} |
| Anniversary banner (`structures\signs\billboards\data\10thanniversarybanner_treeshader.rvmat`) | {2,1,100,15.1} |
| School flag (`structures\furniture\school_equipment\data\flag_chernarus_pole_wind.rvmat`) | {0.5,0.5,50.5,2.5} |
| Fair tarp (`structures\specific\lunapark\data\small_carousel_tarp.rvmat`) | {0.53,0.035,90.005,6.05} |
| Camouflage net, hat braids (`characters\headgear\data\sherpahat_braids.rvmat`) | {0.01,0.1,60.95,1.5} |

- **It moves vertices, so the cloth needs them.** The vanilla flag has 1,005 vertices up close and 111 in its last level (`P:\DZ\gear\camping\dz_flag.p3d`); a rectangle
  of four corners could only tilt.
- **It is not `Super`.** These shaders have no `_smdi` and no reflection (see `rvmat-cookbook.md`, the plant shaders), and their `ambient[]` and `emmisive[]`
  mean something else: the flag has `emmisive[]={2.1,2.1,2.1,1.5}` and does not glow. So change one number at a time from the vanilla file, and keep it
  for cloth, leaves, paper or rope.
- [DESIGN] Only the picture should move: collision and bullets use other levels of the model, which have no such material.

## A layer from above: snow, dust, moss

(claim: CLAIM-TEX-PROJECTED-LAYER) `Super` can lay a second material on the faces that look up, whatever the UV of the object. Vanilla snow on fallen trunks,
rocks, bridges and ice does it in 25 `Super` materials. Recipe, from `P:\DZ\plants_sakhal\winter\data\d_betula_pendula_winter_stem_fallen.rvmat`:

```cpp
superAllowProjectionLayer=1;
degAngleTopProjectionStart=50;               // here the layer starts to show
degAngleTopProjectionEnd=80;                 // from here on it covers
// class TexGen0 = UV of the object, class TexGen1 = repeats of the layer; Stage1 to Stage7 with texGen="0"
class Stage10 { texture="dz\surfaces_sakhal\data\objects\sakhal_snow_2_ca.paa"; texGen="1"; };
class Stage11 { texture="dz\surfaces_sakhal\data\objects\sakhal_snow_2_nohq.paa"; texGen="1"; };
class Stage12 { texture="#(argb,8,8,3)color(1,0.5,0.25,1,SMDI)"; texGen="1"; };
```

- The engine calls the first angle "start of top layer blend (zero visibility)" and the second "end (max visibility)". Read as the slope of the face, with 90
  for one that looks straight up (deduced). Most used: 50 to 60 (17 materials) and 60 to 80 (5).
- `Multi` has its own keys, in 35 materials, all rocks and bridges: `multiTopProjectionLayer=3; degAngleTopProjectionStart=50; degAngleTopProjectionEnd=70;
  multiTopProjectionBlend=0; multiTopProjectionLayerNormal=-1;` (`P:\DZ\rocks\snow_rocks\data\rock_apart1\rock_apart1.rvmat:7-11`).
- Bohemia documents it: <https://community.bistudio.com/wiki/DayZ:Projection_Layer>.

## Material values from script

(claim: CLAIM-TEX-MATERIAL-FROM-SCRIPT) Two functions of the engine that vanilla scripts leave unused on objects. Both are leads:

- `g_Game.GetWorld().GetMaterial(path)` (`3_game\global\world.c:150`) returns a `Material` with `SetParam(name, value)`, `SetParamByIndex`, `GetParamIndex` and
  `ResetParam` (`1_core\proto\proto.c:267-295`). Vanilla uses it for post-process effects only, with paths under `Graphics/Materials/postprocess/`. If it
  works on the material of an object, it should change every object that shares it. For one object, `SetObjectMaterial` with several rvmats is the known way.
- `SetGUIWidget(entity, index, RTTextureWidget)` (`1_core\proto\enwidgets.c:634-637`): an interface drawn into a texture, "to which it is possible to reference in
  shader as $rendertarget". It would be a live screen on a model. `SetRenderView`, the camera version, is compiled out (`1_core\proto\enentity.c:774-782`).

The final image (bloom, grain, colour grading, depth of field) is changed with `PPEManager`: see `dayz-environment-hazards`,
`references/ppe-requester-lifecycle.md`.

## Textures that move by themselves

(claim: CLAIM-TEX-MOVING-UV) The way that was tried in game is to swap `_co` frames from script (`SKILL.md`, "Animated texture by swapping `_co` frames"). The engine has three more that no vanilla object uses.
All are leads:

- **`uvSource="TexWaterAnim"` and `"TexShoreAnim"`** in a stage of an `.rvmat`: coordinates that move with the water, going by their names. The list of the engine is `Tex`, `Tex1`, `None`, `WorldPos`,
  `WorldNorm`, `Norm` and these two. Vanilla reads `Tex` in 38,814 stages, `Tex1` in 2,945 and `WorldPos` in 530, always for the colour of trees in `Stage3`; the other four words, in none.
- **`TCModFuncs`** in an `.emat`: `TCModShift` (`ShiftU`, `ShiftV`), `TCModScale` (`ScaleU`, `ScaleV`, `CenterU`, `CenterV`) and `TCModRotate` (`Rotate`), each for one `UVChannel`. No vanilla file shows how
  to write them.
- **Numbered images** (`name.01.paa`, `name.02.paa`), the animated texture of Arma: the program still has its class, and the pattern `%s%02d%s` next to the text of its texture loader.

The tracks of a tank do not scroll by themselves as in Arma: the config words that did it there (`selectionLeftOffset`, `selectionRightOffset`) are not in the program.

## Water, and a hole in the water

(claim: CLAIM-TEX-WATER-MATERIAL) Ponds, rivers and frozen lakes are flat models with an `.emat` of class `MatWaterPool` and a stub `.rvmat` of the same name whose two shaders are `CalmWater`. To
make one, copy the nearest and change the numbers. Seven are under `P:\DZ\water_bliss` and `P:\DZ\water_sakhal`, with their stub; eleven more, without it, in `Graphics\Materials\Water` of
`graphics.pbo`: `pond_veryclear`, `pond_clear`, `pond_dirty`, `pond_verydirty`, `pond_moss_1`, `water_lake`, `water_river`, `water_stream` and others.

| Parameter | What the engine says of it | Vanilla |
|---|---|---|
| `WaterExtinction` | extinction of the water, in metres: the depth that hides the bottom (deduced) | very clear pond 9; pond and river of Livonia 3; dirty ponds 1 to 2; under moss 0.2; frozen lakes 100 |
| `ReflectionColor` | colour of the reflection; alpha 0 leaves only the environment image | alpha 0 to 0.74 |
| `NormalPower`, `WindInfl` | strength of the waves, and how much the wind moves them | 0.07 to 1.55; 0 on ice, 0.1 to 0.71 |
| `GeometryBlend` | metres over which the edge melts into the ground | 0.01 to 1 |
| `Caustic` | light that plays on the bottom | 0 to 0.5 |

`P:\DZ\data\data\antiwater.emat` is the same class with `AntiWater 1`: a surface that keeps the water out of what is behind it. The vanilla boat carries one so that the sea does not show inside
the hull (`P:\DZ\vehicles\water\boat_01\proxy\antiwater.p3d`).

## The light is not the same on every map

(claim: CLAIM-TEX-LIGHT-PER-MAP) The game has a light table for Chernarus and by default, one for Sakhal and one for Nasdara (`3_game\worldlighting.c:3-6`). Computed from them,
with a clear sky: how many times brighter the direct sun is than the shade, with the sun at each height, and how blue the shade is.

| Map | 8° | 16° | 35° | 60° | Blue / red of the shade at 35° | Exposure target at 35° |
|---|---:|---:|---:|---:|---:|---:|
| Chernarus | 7.7 | 13.8 | 18.2 | 20.9 | 2.0 | 0.70 |
| Sakhal | 7.7 | 11.7 | 17.7 | 20.4 | 2.5 | 0.70 |
| Nasdara | 12.5 | 7.3 | 7.3 | 9.6 | 1.5 | 0.72 |

- So with a high sun Nasdara has less than half the contrast of Chernarus, and the shade of Sakhal is bluer. `darknight` changes only the night.
- **How far to trust it.** Under a clear sky the table gives 16.9 for the midday and 15.1 for the low sun of the photographs of `pbr-to-super.md`, taken on Chernarus, and a wall
  measured 20.9 and 17.0. Overcast it does not hold (0.4 against 2.2), so use it there only to compare maps: Nasdara keeps about three times more sun under the clouds than
  the other two, and Sakhal and Nasdara aim at a brighter picture (0.58 and 0.59 against 0.34).
- **The same textures serve on the three** (computed). The light measured on Chernarus was scaled by those tables, and the 21 production sets of `pbr-to-super.md` compared with their
  PBR source, 0 to 255:

| Conversion | Light | Chernarus | Sakhal | Nasdara |
|---|---|---:|---:|---:|
| `--profile physical` | midday / overcast / low sun | 7.9 / 2.0 / 6.1 | 7.8 / 2.7 / 5.9 | 6.9 / 3.5 / 5.2 |
| no profile | midday / overcast / low sun | 23.9 / 6.7 / 19.1 | 23.8 / 9.0 / 18.8 | 21.6 / 10.7 / 17.1 |

- [DESIGN] To look at an asset under the light of another map without changing map: `g_Game.GetWorld().LoadNewLightingCfg(path)`, the call of `worldlighting.c:17-29`, on the client. The
  vanilla tunnels use a second function, `LoadUserLightingCfg(path, "Underground")` with `SetUserLightingLerp(0 to 1)` (`4_world\classes\undergroundhandlerclient.c:39`).

### Night vision

(claim: CLAIM-TEX-NIGHT-VISION) Read in `3_game\ppemanager\requesters\ppercameranv.c`. Goggles and night scopes raise the exposure by 7 stops at night, 128 times, and by 2 by day; multiply the
strength of the light sources, by 2 with goggles and by 3 with scopes; add grain; and multiply the picture by {0,1,0}. The neutral value of that colour is {1,1,1}, so what is left is the green of
the picture (deduced). For a texture that means:

- a lamp or an emissive map that looks moderate at night can be a solid patch through goggles;
- a pure red or blue light may hardly show, and one with some green in it will.

## Image formats

(claim: CLAIM-TEX-ENGINE-IMAGE-FORMATS) Object textures in vanilla are `.paa` in DXT1 or DXT5 (`map-conventions.md`). Of the 485 `.edds` images of the engine 50 are BC7
(26 of them sRGB), 9 BC5, 2 BC4 and 325 have no compression. BC7 keeps far more colour than DXT1: mean error out of 255 against the source, offline,
with a BC7 encoder that uses one of its eight modes, next to ImageToPAA:

| Image | DXT1 | BC7 |
|---|---:|---:|
| Smooth ramp | 0.49 | 0.24 |
| Ramp with fine noise | 1.19 | 0.22 |
| Colour of a steel receiver | 1.60 | 0.32 |
| Colour of a polymer part | 1.32 | 0.45 |
| Colour of a painted receiver | 1.02 | 0.17 |

It takes twice the memory of DXT1 and the same as DXT5. Nobody has checked here whether an object accepts it, so `.paa` is still the rule.

## Procedural textures

(claim: CLAIM-TEX-PROCEDURAL-CENSUS) Textures that are a formula, `#(format,width,height,mips)function(arguments)`. Vanilla objects use four:

| Function | Stages | Where |
|---|---:|---|
| `color(r,g,b,a,suffix)` | 26,829 | any stage: the neutral value of a map that is not needed |
| `fresnel(n,k)` | 5,732 | `Stage6` (`pbr-to-super.md`) |
| `fresnelGlass(n)` | 201 | `Stage6` of glass (`rvmat-cookbook.md`) |
| `irradiance(power)` | 35 | `Stage6` in 34 of them, with power 3 |

The program still parses five more from Arma, going by the message it keeps for bad arguments in each: `perlinNoise`, `dither`, `treeCrown`, `treeCrownAmb` and `waterIrradiance`. No vanilla object uses them, so
they are leads. In Arma `perlinNoise(xScale,yScale,min,max)` draws noise: here it could give a cheap detail map in `Stage2` or a macro map in `Stage3`. `R2T`, the live image of Arma, is only a name in
that list, with no message of its own.

## Keys that exist and will not help an object

(claim: CLAIM-TEX-RARE-KEYS-CENSUS) From the 9,617 vanilla `.rvmat` that are not terrain:

| Key | Files | Where |
|---|---:|---|
| `parallaxScale` | 64 | ground (`NormalMapDiffuse` with a `_nopx`, 0.3 to 0.75) and road decals (`NormalMapSpecularMap`, −0.55 to 0.1). No `Super` material has it |
| `sortBias` | 14 | value 1: tritium and reticles, the glass of one car, a camping gradient |
| `nextPass` | 1 | `structures\industrial\cementworks\data\ind_expedice1_04.rvmat` |
| `shadowBias` | 117 | `Grass` |
| `treeAllowProjectionLayer`, `projectionVector` | 18 | `TreeAdvTrunk` |
| `StageTI` | 261 | the thermal image of Arma; vanilla DayZ has no thermal view |

The blue channel of an `_ads` map is described for `Multi` only: "shadow coefficient, multiplies specular and directional light". In `Super` the photographs of
`pbr-to-super.md` show that `_as` works through its green alone, so a blue channel there does nothing.

**`class Wounds`** in the config of a character lists the material of the healthy body and the two of the injured one
(`P:\DZ\characters\zombies\config.cpp:150-159`). Items use `healthLevels[]` instead (`config-and-damage.md`).

**Properties of the model** (named properties in the levels of 1,447 vanilla `.p3d`, sampled from twelve families):

| Property | Models | Values |
|---|---:|---|
| `lodnoshadow` | 939 | 1 on visual levels that must not cast a shadow |
| `drawimportance` | 290 | 0.01 to 12; furniture and trees |
| `sbsource` | 172 | `shadowvolume` 68, `explicit` 58, `visualex` 33, `none` 11: which level draws the shadow |
| `prefershadowvolume` | 169 | 0 in 119, 1 in 50 |
| `canocclude` | 166 | 0, on trees |
| `shadow` | 58 | `hybrid`, on trees and bushes |
| `forcenotalpha` | 11 | 1, on gear and weapons |
| `animated`, `notl`, `keyframe`, `minlod` | 0 | the engine still knows the words |

## Looking inside a material with DayZDiag

(claim: CLAIM-TEX-DIAG-MATERIAL-TOOLS) Entries of the diagnostic menu (Win + Alt) that answer "why does it look like that?", read from the program:

- **Diag render → Lights**: one switch each for ambient, ground, directional, bidirectional, specular and emission light, and for shadows. With all but one off,
  the picture shows what that light and the map behind it bring.
- **RV Materials**: a switch per shader: `Super`, `Skin`, `Multi`, tree crown, tree trunk, water, sky.
- **RV Materials Settings → Grass/Tree wind**: wind angle and speed, stiffness, smoothness, branch speed and branch length, moved with sliders. The inspector below
  prints them already packed as `plantWind[]`.
- **RV Materials Settings → Env map debug**: saturation, brightness and power of the reflection.
- **Render debug mode** (right Ctrl + right Alt + W): wireframe, overdraw.
- **An inspector of the object under the cross-hair**: level, section, `.rvmat`, engine class, pixel and vertex shader, every property with its value, and the texture
  of each stage with size, format and video memory. The entry is probably "Shape diagnostic".

From script, on the client of a diagnostic build: `DiagMenu.GetEngineValue(id)`, `SetEngineValue(id, value)` and the `Range` pair for sliders
(`1_core\proto\endebug.c:335-342`). The numbers are not published; the few that script names are in `3_game\enums\ediagmenugame.c`.

## What would settle each doubt

One photograph each, next to the same object without the lever, as in `pbr-to-super.md`:

- `Stage8` red over a white `_co` and over a black one: does the light pass through the colour?
- The same cloth with each number of `plantWind[]` at 0, two frames a second apart.
- A sphere with the projected layer: at what slope does it start, and does it follow the object when it turns?
- `SetParam("Emissive", …)` on the `.rvmat` of an object, and on an `.emat`.
- One image as `.paa` and as BC7 `.edds` on the same face.
- `perlinNoise` in `Stage2` and in `Stage3`: does the engine draw it?
- The spheres of `pbr-to-super.md` with the light table of Sakhal and with that of Nasdara.
- A red, a green and a white lamp through goggles.
