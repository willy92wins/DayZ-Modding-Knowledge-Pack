# Beyond the seven stages: what else the engine offers

Levers that DayZ keeps from Arma 2, or that its engine describes itself, and that the other files of this skill do not cover: an emissive
map, cloth that moves with the wind, a layer projected from above, water, material values changed from script, the light of each map, the light
indoors and underground, night vision, depth drawn on a flat face, other image formats, what a material costs to draw, and the tools of the diagnostic build to look inside one.

**Evidence.** Read on 2026-12-27 in the vanilla files under `P:\DZ` and `P:\scripts` and in the text strings of `DayZDiag_x64.exe` 1.30.164.484, and then
photographed that day and the next in that build, on spheres next to a white, a grey and a black reference, as in `pbr-to-super.md`. "Photographed" marks what was
seen in game. Its brightness is linear, on a scale where the grey reference is 0.5. What is only read, computed or deduced says so.

| Lever | In game | Keep in mind |
|---|---|---|
| [Emissive map](#emissive-map-stage8-of-super), `Stage8` of `Super` | works | the material needs a `TexGen` class |
| [Wind on cloth](#cloth-moved-by-the-wind), `TreeNoFade` + `plantWind[]` | works | needs its mask, and vertices |
| [Layer from above](#a-layer-from-above-snow-dust-moss) | works, on a small object too | it follows the world, not the object; its alpha does nothing |
| [Values from script](#material-values-from-script) | `.emat` yes, `.rvmat` no | it changes every object that shares the file |
| [Moving UVs](#textures-that-move-by-themselves) | no | swap `_co` frames from script instead |
| [Depth on a flat face](#depth-drawn-on-a-flat-face-parallax), `parallaxScale` | works, 1 to 2 % of the size of the texture | not in `Super`; between −1 and +1, height over 0.1 |
| [Water](#water-and-a-hole-in-the-water) on a model of your own | works | an `.emat`, with a bottom under it |
| [`.edds` and `.dds`](#image-formats) | not in an `.rvmat`, not on a model | use `.paa` |
| [Images of the interface](#images-of-the-interface) | drawn with the numbers of the file | no curve, no exposure |
| [`perlinNoise`](#procedural-textures) | works in `_dt`, `_mc` and `_smdi` | `dither` draws nothing |

## Emissive map: `Stage8` of `Super`

(claim: CLAIM-TEX-EMISSIVE-MAP-RUNTIME) `Super` takes an eighth stage with the parts that shine. It is how to light the cracks, the numbers of a
dial or the windows of a lamp, and leave the rest of the object dark.

**It only works if the material has a `TexGen` class.** In one whose stages all carry `uvSource` and `uvTransform`, as most templates do, the game
ignores `Stage8` without a word in the log, and the whole `_co` shines. Photographed at midday and at night with a map of four bands, red, green, blue
and black. At night, red, green and blue of two of them:

| How the material is written | Red band | Black band |
|---|---|---|
| `TexGen` classes | 1.24, 0.51, 0.52 | 0.49, 0.50, 0.51, as dark as without emission |
| `uvSource` in each stage | 1.48, 1.23, 0.98 | 1.53, 1.33, 1.01, the same as with a black map or with no map |

**To add a map to a template with `uvSource`**, leave its stages alone and write one class `TexGen0` and a `Stage8` with `texGen="0"`: photographed, it lights the map and nothing
else. The other way round works too, `Stage1` to `Stage7` with `texGen` and `Stage8` with `uvSource`. An index of 8 (`class TexGen8`, `texGen="8"`) does not: the whole face shines. A vanilla
material writes it all with `TexGen`:

```cpp
emmisive[]={1,0.75,0.625,8};
class TexGen0
{
	uvSource="tex";
	class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; dir[]={0,0,1}; pos[]={0,0,0}; };
};
// TexGen1 to TexGen7: the same class, one for each stage, with the repeats that the stage needs
class Stage1 { texture="myaddon\data\lamp_nohq.paa"; texGen="1"; };
// Stage2 to Stage7 as in any Super material, with texGen="2" to texGen="7" and without uvSource
class Stage8 { texture="myaddon\data\lamp_e_co.paa"; texGen="0"; };
```

- **The light is `_co` × map × `emmisive[]`.** A white map over a `_co` of 0.05 hardly shines, so keep the `_co` pale where the light is. The alpha of the
  map does nothing. The fourth number of `emmisive[]` multiplies from 1 up; under 1 it means something else (`rvmat-cookbook.md`, "What the four numbers").
- **Paint it like a `_co`**: the colour of the light where there is light, black everywhere else. 80 % of the torch map is black, and 83 % of the
  one of the burning broom.
- **How strong.** The strongest channel times the fourth number goes from 0.2 to 1,000 in vanilla, so take the light that is most like yours:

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
- **Switched off**: a second rvmat with 0 in the RGB of `emmisive[]`, or with `#(argb,8,8,3)color(0,0,0,1,co)` in `Stage8`, as in `gear\tools\data\broom.rvmat`.
- `Stage0` and `Stage9` do nothing in `Super`. `SuperExt` reads `Stage8` in the same way and nothing from `Stage9` and `Stage10`; no vanilla material uses
  that shader, and a `.p3d` that carried it stopped the server with an access violation while the model loaded, so do not use it. A damage macro in `Stage8` with `emmisive[]` at 0, as in the barrel of a vanilla rifle, does not show either.

(claim: CLAIM-TEX-EMISSIVE-MAP-CENSUS) Of the 5,614 vanilla `Super` materials 131 have `Stage8`. The 82 that shine through a map are all written with `TexGen` from
the first stage to the last. Start from one of them, such as `P:\DZ\gear\crafting\data\torch_on.rvmat`, which lights its map and nothing else (photographed).
Eleven more with `TexGen` are switched off. Of the 38 written with `uvSource`, 36 do not emit, and the other two are `collimdot.rvmat` and `collimdot2.rvmat`,
where the whole face shines. No vanilla file mixes the two ways.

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
- **Only the picture moves** (photographed 2026-12-30). A cloth of 1 × 0.6 m waving in the wind was crossed by rays: 1,261 of 1,261 inside the outline of its flat plate hit it, and none of 1,288 outside, where
  the cloth was waving. Collision and bullets use other levels of the model, which have no such material.

(claim: CLAIM-TEX-WIND-CLOTH-RUNTIME) **Photographed** on cloths of 24 × 15 cm with 21 × 11 vertices a side and a mask that grows from the fixed edge to the
loose one, three frames with a wind of 12 m/s and three with 2 m/s:

| Change to the flag material | The cloth |
|---|---|
| none | folds that grow from the fixed edge to the loose one |
| stiffness 0, or branch length 0 (`0.1` as the fourth number) | flat |
| local speed 0, branch speed 0, or stiffness 0.3 | still waves |
| branch length 0.50 (`50.1`) | folds so deep that it crosses itself |
| mask red all over | the fixed edge moves too, and the cloth breaks into spikes |
| mask black, mask painted in green, or no `Stage4` | flat |
| `PixelShaderID="Super"` with `VertexShaderID="TreeNoFade"` | flat |

- The numbers of the school flag and of the camouflage net gave small waves.
- **The wind of the weather made no difference**: between one frame and the next the cloth moved as much with 2 m/s as with 12.
- Those vanilla numbers are for cloth of metres. On something small start from the school flag, or lower the branch length.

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

- The engine calls the first angle "start of top layer blend (zero visibility)" and the second "end (max visibility)". They are the slope of the face, with 90
  for one that looks straight up. Most used: 50 to 60 (17 materials) and 60 to 80 (5).
- `Multi` has its own keys, in 35 materials, all rocks and bridges: `multiTopProjectionLayer=3; degAngleTopProjectionStart=50; degAngleTopProjectionEnd=70;
  multiTopProjectionBlend=0; multiTopProjectionLayerNormal=-1;` (`P:\DZ\rocks\snow_rocks\data\rock_apart1\rock_apart1.rvmat:7-11`).
- Bohemia documents it: <https://community.bistudio.com/wiki/DayZ:Projection_Layer>.

(claim: CLAIM-TEX-PROJECTED-LAYER-RUNTIME) **Photographed** on spheres 10 cm wide, a layer of 0.9 over a grey of 0.5, at midday and overcast:

- With 50 and 80 the top is covered (0.89 to 1.04) and half way down nothing shows (0.50 to 0.52). With 0 and 90 it fades in from the equator up.
- An end below the start turns it over: 80 and 50 cover everything but the top. With −2 and −1 the layer covers the whole object.
- **The alpha of `Stage10` does nothing**: 1, 0.5 and a map with steps gave the same picture. For a layer with gaps, use the angles.
- `Stage11` gives it relief and `Stage12` gloss. `Stage10` alone is enough for a flat layer (0.78 to 0.95 at the top).
- Without `superAllowProjectionLayer=1` nothing shows.
- `projectionVector[]={0,-1,0};` puts it underneath and `{1,0,0}` on one side. In vanilla only `TreeAdvTrunk` has that key; `Super` reads it too.
- It works both with `uvSource` in each stage and with `TexGen`, unlike the emissive map.
- `Multi` with the keys above works too.
- **It follows the world, not the object.** With the object upside down, on its side or turned half round, the layer is on the faces that look up at that moment. That suits snow and dust on
  things that stay put. Dirt that belongs to one side of an object that moves has to be painted in `_mc` or `_co`.

## Material values from script

(claim: CLAIM-TEX-MATERIAL-FROM-SCRIPT) `g_Game.GetWorld().GetMaterial(path)` (`3_game\global\world.c:150`) returns a `Material` with `SetParam(name, value)`,
`SetParamByIndex`, `GetParamIndex` and `ResetParam` (`1_core\proto\proto.c:267-295`). Vanilla uses it for post-process effects only, with paths under
`Graphics/Materials/postprocess/`. Photographed on objects, from the script of the client:

- **An `.emat` changes at once.** `GetMaterial("MyAddon/data/x").SetParam("Color", four)`, with `float four[4]` holding 0, 1, 0, 1, turned a red sphere green. The
  path works with and without the extension, and every object that uses the file should change with it.
- **An `.rvmat` does not.** `GetMaterial` returned null for five of them, with and without the extension. For those the way is still `SetObjectMaterial` with several
  rvmats.
- `Emissive` shows only if the material has an `EmissiveMap`: {3,0,0,1} lit that sphere and did nothing to three others without the map, although `SetParam`
  returned true.
- `ResetParam` goes back to the default of the class, not to what the file says.
- Not every property of the file is a parameter. `SpecularPower` has index −1 and `SetParam` returns false. `AlbedoMapTexMat`, the matrix that moves the image, has an index, but `SetParam`
  with its six numbers returned false and nothing moved. The numbers inside `TCModFuncs` have none: fourteen ways of naming them (`ShiftU`, `TCModShift.ShiftU`, `TCModFuncs.TCModShift[0].ShiftU` and
  the like) gave index −1.
- **Never give an `.emat` to `SetObjectMaterial`.** The game reads it as an `.rvmat` and stops on an error box: `File …\x.emat, line 1: '.MatSuper': '{' encountered instead of '='`. Give it the `.rvmat` stub of the pair.
- `SetGUIWidget(entity, index, RTTextureWidget)` (`1_core\proto\enwidgets.c:634-637`), an interface drawn into a texture, "to which it is possible to reference in
  shader as $rendertarget": **no way was found to show one on an object.** The widget made from script or from a `.layout`, on screen or not, and with `RENDER_ALWAYS`, given to an object with `$rendertarget` as the hidden texture
  of a `Super`, as `AlbedoMap` and as `EmissiveMap` of a `MatSuper`: the face stays grey, black and with its own picture. An `ImageWidget` fed from the same widget with `SetImageTexture` stays white, so the texture is not being
  drawn at all. A panel moved into it with `AddChild` leaves the screen; making a second one inside it closed the game with 0xC0000005. `SetRenderView`, the camera version, is compiled out (`1_core\proto\enentity.c:774-782`).

The final image (bloom, grain, colour grading, depth of field) is changed with `PPEManager`: see `dayz-environment-hazards`,
`references/ppe-requester-lifecycle.md`.

## Textures that move by themselves

(claim: CLAIM-TEX-MOVING-UV) None that works was found, so swap `_co` frames from script (`SKILL.md`, "Animated texture by swapping `_co` frames"). Photographed:

- **`uvSource` of an `.rvmat`.** The engine lists `Tex`, `Tex1`, `None`, `WorldPos`, `WorldNorm`, `Norm`, `TexWaterAnim` and `TexShoreAnim`. In the `_mc` of a `Super`
  material `Tex1` and `None` gave the same as `Tex` on a model with one UV set, and the other five a single flat colour: neither movement nor a projection
  from the world. Vanilla reads `Tex` in 38,814 stages, `Tex1` in 2,945 and `WorldPos` in 530, always for the colour of trees in `Stage3`.
- **`TCModFuncs` of an `.emat`** moves, scales and turns the image, but it stays where the numbers put it. No vanilla file shows how to write it. This works:

```
MatSuper {
 AlbedoMap "MyAddon/data/x_dxt1.paa"
 TCModFuncs {
   TCModScale {
    ScaleU 3
    ScaleV 3
   }
 }
}
```

  `TCModShift` takes `ShiftU` and `ShiftV`, in widths of the image (0.0625 moved it 0.063); every property goes on a line of its own. **Do not use `TCModRotate` to turn an image**: `Rotate 45` with its centre in the
  middle turned a flat picture by half a degree and moved it sideways (2026-12-29), and the engine does not say the unit. To turn one, turn the UV of the model. With one more pair
  of braces around the function it does nothing. `AlbedoMapTexMat 3 0 0 0 3 0 0` scales the same. From script it does not change (previous section).
- **Numbered images** (`name.01.paa`, `name.02.paa`), the animated texture of Arma, stay on the first one. Eight images of different colours, on the face, on a face with a selection and in
  `_mc`: the first colour in four photographs between 0.3 and 2.3 seconds. The program still has the class.

The tracks of a tank do not scroll by themselves as in Arma: the config words that did it there (`selectionLeftOffset`, `selectionRightOffset`) are not in the program.

## Depth drawn on a flat face: parallax

(claim: CLAIM-TEX-PARALLAX-RUNTIME) `parallaxScale` slides the picture over a flat face as the view gets oblique, by the height of each point, so that bricks, planks or panels look deeper than the
face is. Photographed on slabs of 20 cm, a grid of lines over raised discs, from the front and at 45°, 60°, 65° and 75°:

- **Who draws it.** `NormalMapSpecularMap` and `NormalMapDiffuse`. `NormalMapSpecularDIMap` too, but nearly black. `Super` ignores the key.
- **The height is the alpha of the colour texture**, not a `_nopx`, where the ground keeps its own. A `_nopx` in `Stage1` gave no depth on fourteen slabs with scales from −0.55 to 0.9: at 60° the lines over the discs and
  the lines between them stayed within 0.1 mm, and the face came out darker. `VertexShaderID="VSTerrain"`, the shader of the ground, gives none either: set through the config it is drawn, flat, and on a face of the
  model it ends Binarize with 0xC0000005.
- **The sign.** Negative sinks the low parts and positive raises the high ones, by the same amount.
- **How much.** The depth is about 0.02 × scale × range of the alpha × size of the texture on the surface: 2 mm on the slab with −0.55 and 3 mm with −0.8. A texture that covers two metres of wall
  would get 2 to 3 cm (computed).
- **The range.** −0.55 and −0.8 work. **From −1 down the effect switches itself off**: −1, −1.25, −1.6 and −2 gave the flat picture. Upwards +0.55 works, +1 tears at a slant and +2 breaks up.
- **The alpha stops being an opacity.** With the key active a face is solid from 0.1 up: alphas of 0.02, 0.04, 0.06, 0.08 and 0.1 came out at 14, 31, 51, 73 and 100 %. With the key at 0 the same ramp
  blended as usual. In a `.paa` without the alpha flag the face stays solid, and below 0.1 the colour darkens instead. **So paint the height between 0.1 and 1**, and a `_ca` comes out solid.
- The outline of the face stays flat, so keep real geometry where the edge is seen against the sky.

These shaders have no `_as`, `_mc` or reflection: they are for masonry, wood and ground. The constants are the ones of the vanilla road decals:

```cpp
ambient[]={1,1,1,1};
diffuse[]={1,1,1,1};
forcedDiffuse[]={0,0,0,0};
emmisive[]={0,0,0,1};
specular[]={0.01,0.01,0.01,0.01};
specularPower=240;
parallaxScale=-0.55;
PixelShaderID="NormalMapSpecularMap";
VertexShaderID="NormalMap";
// Stage1: the _nohq.   Stage2: "#(argb,8,8,3)color(1,1,1,1,SMDI)" or a _smdi.   The face: a _ca with the height in its alpha, 0.1 to 1
```

## Water, and a hole in the water

(claim: CLAIM-TEX-WATER-MATERIAL) Ponds, rivers and frozen lakes are flat models with an `.emat` of class `MatWaterPool` and a stub `.rvmat` of the same name whose two shaders are `CalmWater`. To
make one, copy the nearest and change the numbers. Seven are under `P:\DZ\water_bliss` and `P:\DZ\water_sakhal`, with their stub; eleven more, without it, in `Graphics\Materials\Water` of
`graphics.pbo`: `pond_veryclear`, `pond_clear`, `pond_dirty`, `pond_verydirty`, `pond_moss_1`, `water_lake`, `water_river`, `water_stream` and others.

(claim: CLAIM-TEX-WATER-RUNTIME) **It works on a model of your own.** Photographed: 32 trays of 1.6 m in two models of a test mod, each with a flat face over a chequered bottom that goes from 0.05 to 0.9 m
deep, and one number of `enoch_50x50_clear.emat` changed in each. Without the `.emat`, with only the `CalmWater` `.rvmat`, the face is a murky green that hides all but the shallowest bottom. The vanilla pond model also shows when a script
creates it.

**To swim in it and drink from it, give the model a Roadway level** (3e15): a flat face at the height of the surface, with no material and one of the vanilla water surfaces as its texture,
`dz\surfaces\data\roadway\water_ext.paa`, `clean_water_ext.paa` or `still_water_ext.paa`; the name decides what one drinks (`P:\DZ\surfaces\config.cpp:1689-1755`). Photographed on 2026-12-30 in a tank of
4 × 4 m created by a script: the survivor swims and, crouched, drinks. Without that level the same surface is only a picture. `class=pond` in the Geometry level, which vanilla ponds carry, changed nothing.
How much a drink fills, and filling a bottle, were not measured.

| Parameter | What the engine says of it | Vanilla |
|---|---|---|
| `WaterExtinction` | extinction of the water, in metres. Photographed: 0.5 is opaque; with 5 a bottom under 1.3 m of water keeps about 60 % of its contrast; 50 is clean glass | very clear pond 9; pond and river of Livonia 3; dirty ponds 1 to 2; under moss 0.2; frozen lakes 100 |
| `GeometryBlend` | metres of water, along the line of sight, in which the surface fades in from the shore. Photographed with 0.678: even with opaque water, the bottom shows until 0.7 m | 0.01 to 1 |
| `Color` | tint of what is under the water. Photographed: red water with a red. The fourth number changes little: 0 tints somewhat more than 1 | 0.04, 0.05, 0.07, 0.37 in the pond of Livonia |
| `ReflectionColor` | colour of the reflection. Photographed: with alpha 1 it takes the place of the environment image, and a green one tinted the whole surface; alpha 0 leaves only the image | alpha 0 to 0.74 |
| `EnvironmentMap` | the image it reflects. Photographed: the sky images of the game work, and a `.paa` of those for objects too | `.edds` |
| `NormalPower`, `WindInfl` | strength of the waves, and how much the wind moves them. Photographed: at 1.5 the bottom is torn to pieces | 0.07 to 1.55; 0 on ice, 0.1 to 0.71 |
| `RefractScale` | how far the waves bend what is under them. Photographed: 0.5 frays the edges of the tiles | 0 to 0.57 |
| `Caustic` | light that plays on the bottom. Photographed: 2 draws the pattern and doubles the light of the bottom | 0 to 0.5 |
| `WetFloor` | light of the bottom. Photographed: 1.5 makes it 3 to 4 times brighter than 0.18 | 0.11 to 0.96 |
| `DepthScattering` | blue of the deep parts. Photographed: with 0 they are greyer | 0.3 to 1 |
| `SunInfluence` | strength of the glitter of the sun. Photographed: 5 gives white sparks where 0.158 shows none | 0.158 to 5 |
| `Fresnel` | veil of reflection seen from above. Photographed: 0.5 puts a pale veil over the surface, thicker away from the shore | 0.09 and 0.25, on the ice of Sakhal; not written in the ponds |

`P:\DZ\data\data\antiwater.emat` is the same class with `AntiWater 1`: a surface that keeps the water out of what is behind it. In a tray, `AntiWater 1` in a water material painted all that was under it navy blue, bottom included. The vanilla boat carries one so that the sea does not show inside
the hull (`P:\DZ\vehicles\water\boat_01\proxy\antiwater.p3d`).

- **Oil, tar, mud, blood.** A nearly black `Color` with `WaterExtinction` 0.05, `NormalPower` 0.01 and `WindInfl` 0 gives an opaque surface with a dull reflection at a low angle and fine ripples against the
  sun. **Lower `GeometryBlend` to 0.01 too**: with the 0.678 of the pond the bottom shows untouched up to 0.7 m of liquid along the line of sight, and with 0.01 the liquid covers up to its edge (both on trays
  5 to 90 cm deep, 2026-12-30). It still mirrors the sky, dark blue by day; `ReflectionColor` `0.02 0.02 0.02 1` makes it black. A `Color` of `0.09 0.05 0.02 1` came out as dark mud, and `0.12 0.002 0.002 1` as blood.
- No difference was seen with a foam map, a picture in `AlbedoMap` over the clear water, `"Enable effect"` 0 (the reflections of the screen), `FresnelRange` 0.2, `RefractOffset` 0.3 or
  `ChromAberation` 1. The first two may need numbers that were not found: the moss of the vanilla pond is an `AlbedoMap` and it does show.

## The light is not the same on every map

(claim: CLAIM-TEX-LIGHT-PER-MAP) The game has a light table for Chernarus and by default, one for Sakhal and one for Nasdara (`3_game\worldlighting.c:3-6`). Each was loaded on
Chernarus with `g_Game.GetWorld().LoadNewLightingCfg(path)`, the call of `worldlighting.c:17-29`, and the same spheres photographed. The maps themselves were not visited.

| Light | | Chernarus | Sakhal | Nasdara |
|---|---|---:|---:|---:|
| Midday, sun at 30° | sun over the shade of a wall | 20 | 19 | 38 |
| | blue / red of that shade | 2.3 | 2.6 | 1.7 |
| Low sun, 22° | sun over shade | 16 | 15 | 35 |
| | blue / red | 2.2 | 2.5 | 1.7 |
| Overcast | sun over shade | 2.2 | 2.2 | 5.9 |
| | blue / red | 1.8 | 1.8 | 1.2 |

- So the shade of Nasdara is darker and less blue, and the one of Sakhal the bluest. Sakhal and Nasdara aim at a brighter picture when overcast (0.58 and 0.59 against 0.34 in
  `desiredLuminanceCoef`), and it shows.
- **The numbers of a table do not give the shade.** Dividing `diffuse[]` by `ambient[]` gives 17 for Chernarus at midday and 7 for Nasdara, the opposite of what the
  photographs show. Load the table and look.
- **The same textures serve on the three.** Mean difference between the conversion of `pbr-to-super.md` (`--profile physical`) and its PBR source, photographed, 0 to 255:

| Light | Materials | Chernarus | Sakhal | Nasdara |
|---|---|---:|---:|---:|
| Midday | metals / the rest | 12.0 / 6.4 | 11.9 / 6.6 | 12.3 / 7.0 |
| Overcast | metals / the rest | 5.9 / 3.0 | 10.6 / 5.9 | 11.5 / 6.5 |
| Low sun | metals / the rest | 10.5 / 7.9 | 10.5 / 7.9 | 10.7 / 8.1 |

  Overcast, the error grows with the brightness of the picture, which is about twice as bright on the other two.
- That call is the way to look at an asset under the light of another map without changing map, and back: the second visit to Chernarus was within 3 levels of the first.

### The panel of the inventory

(claim: CLAIM-TEX-INVENTORY-LIGHT) The window that shows an item up close has a light of its own. Twenty spheres of different materials, mounted on one item, came out in it the same, pixel by pixel but
for their edges, at midday, overcast and at night, and with two exposures of the world. The `Stage7` reflection shows as well. So it is a studio that never changes: compare two versions of a material there,
and judge in the world how the item will look.

### Indoors and underground

(claim: CLAIM-TEX-INDOOR-LIGHT) Photographed inside a vanilla aircraft hangar at midday, and with the light of the vanilla tunnels: `LoadUserLightingCfg(path, "Underground")` and
`SetUserLightingLerp(1)` (`4_world\classes\undergroundhandlerclient.c:39`).

- **Under a roof the sun goes and the reflection stays.** Everything is lit by the bluish light of the shade, but a polished metal still shows the sky and the fields of its `Stage7` image.
  Next to a white sphere in the same photograph, the part of a steel ball that faces the camera goes from 0.05 outdoors to 0.38 inside at roughness 0.1, and from 0.47 to 0.84 at 0.5.
  So metal stands out in a dark room and seems lit from within. No map can tell indoors from outdoors, so judge a metal in both places before raising its `_smdi` green.
- **With the light of the tunnels everything is black, reflections too.** Only `emmisive[]` and lamps show.

### Night vision

(claim: CLAIM-TEX-NIGHT-VISION) Read in `3_game\ppemanager\requesters\ppercameranv.c`: goggles and night scopes raise the exposure by 7 stops at night, 128 times, and by 2 by day; multiply the
strength of the light sources, by 2 with goggles and by 3 with scopes; add grain; and multiply the picture by {0,1,0}. Photographed through the goggles:

- **Only the green channel of the picture is left.** Two colours that differ in red or blue alone look the same.
- **An emissive that stands out at night hardly does through goggles.** One of 0.3 was at level 92 of 255 next to a grey at 25; through them, 197 next to 186. A pure red one falls to 64.

## Image formats

(claim: CLAIM-TEX-EDDS-NOT-LOADED) **`.edds` and `.dds` do not load in an `.rvmat`, nor as the texture of a model.** The object is drawn in flat grey, and the log says nothing. Photographed
with files written by hand: `_mc` as `.edds`, `.dds` and BC7 `.edds`; `_nohq` as BC7 `.edds`; the colour of the face as uncompressed `.edds`, BC7 `.edds` and BC7 `.dds`; and `.edds` through
`hiddenSelectionsTextures[]`. The `.paa` of the same image showed in every case. Three `.edds` of the game itself, made with its own tool, do not load either: `pond_moss_ca`, `enoch_pond_env_co` and
`enoch_pond_nohq`, tried on the face and in `Stage1`, `Stage3` and `Stage7`. The same writer makes cubes that an `.emat` does load
(`matpbr-emat-pipeline.md`).

(claim: CLAIM-TEX-ENGINE-IMAGE-FORMATS) Object textures in vanilla are `.paa` in DXT1 or DXT5 (`map-conventions.md`). Of the 485 `.edds` images of the engine 50 are BC7
(26 of them sRGB), 9 BC5, 2 BC4 and 325 have no compression. BC7 would keep more colour than DXT1, with a mean error of 0.2 to 0.45 of 255 against 0.5 to 1.6 (offline, five images), but
there is no way to use it on an object.

### Images from the profile folder

(claim: CLAIM-TEX-PROFILE-IMAGES) A client can show a picture that is in no PBO, by its path under `$profile:`, the folder of `-profiles`. Photographed on 2026-12-30 with the same picture in each format:

| File | In an `ImageWidget` | On an object, with `SetObjectTexture` |
|---|---|---|
| `.paa`, with `/` or `\` in the path | drawn | **drawn** |
| `.tga`, `.dds`, `.edds` | drawn | a plain light grey face |
| `.png`, `.jpg`, `.bmp` | blank | a plain light grey face |
| a `.paa` that is not there | blank | the face is not drawn |

A `.paa` copied into the folder while the game runs works at once. The game keeps open the file that it is showing and nothing can write over it, so give each new picture a new name. An `.rvmat` of that folder works too, with
`SetObjectMaterial`. Only the client that has the file sees it. None of this gives a warning in the log.

### Images of the interface

(claim: CLAIM-TEX-UI-IMAGE-RUNTIME) Pictures loaded in an `ImageWidget` with `LoadImageFile`, photographed over black and over white, at midday and at night:

- **They come out with the numbers of the file.** Sixteen greys in steps of 17 came out within 2 of 255, and eight flat colours exact. There is no curve and no exposure, and the hour does not matter.
  Export them like any picture for a screen.
- **Transparency is blended as light, not as numbers.** White over black with an alpha of 1/7, 2/7 … 6/7 gives 105, 146, 175, 199, 220 and 238, where a program that blends the numbers shows 36, 73, 109,
  146, 182 and 219. So glows and light text look stronger than in such a program, and dark fades over a light background weaker.
- **Drawn at half its size, a pattern of one-pixel black and white becomes 188**, its average as light: the first smaller copy of the `.paa`.
- **An `.edds` written by hand is drawn if it carries the mark of the game**, `ENF1` at byte 0x24, like the vanilla ones: with the numbers of the `.paa`, and opaque, because its header declared no alpha.
  Another one without the mark, and with alpha, was drawn scrambled, its small copies first. `LoadImageFile` returned true for both.
  **With the mark and an alpha in the header** (flags 0x41, alpha mask 0xFF000000) it is the same picture as the `_ca`: no difference in 131,072 pixels over black and white. Either needs `WidgetFlags.SOURCEALPHA`
  and `BLEND` on the widget, or it is drawn opaque. A `.paa` is still the simple way.

## Procedural textures

(claim: CLAIM-TEX-PROCEDURAL-CENSUS) Textures that are a formula, `#(format,width,height,mips)function(arguments)`. Vanilla objects use four:

| Function | Stages | Where |
|---|---:|---|
| `color(r,g,b,a,suffix)` | 26,829 | any stage: the neutral value of a map that is not needed |
| `fresnel(n,k)` | 5,732 | `Stage6` (`pbr-to-super.md`) |
| `fresnelGlass(n)` | 201 | `Stage6` of glass (`rvmat-cookbook.md`) |
| `irradiance(power)` | 35 | `Stage6` in 34 of them, with power 3 |

The program still parses five more from Arma, going by the message it keeps for bad arguments in each: `perlinNoise`, `dither`, `treeCrown`, `treeCrownAmb` and `waterIrradiance`. No vanilla
object uses them. `R2T`, the live image of Arma, is only a name in that list, with no message of its own.

(claim: CLAIM-TEX-PROCEDURAL-RUNTIME) Photographed:

- **`perlinNoise(xScale,yScale,min,max)` works** as `_dt`, as `_mc` and as `_smdi`: `#(argb,64,64,1)perlinNoise(16,16,0.2,0.8)` in
  `Stage2` breaks up an even surface at the cost of no file.
- `dither` in `_mc` came out as flat grey.
- **`Stage6` accepts `fresnel` and `fresnelGlass` only.** `irradiance(8)`, `treeCrown(0.5)` and a `.paa` with a ramp gave the same picture as each other, with about half
  of the reflection that `fresnel(0.9,1.8)` gives (0.44 to 0.52).

## Keys that exist and will not help an object

(claim: CLAIM-TEX-RARE-KEYS-CENSUS) From the 9,617 vanilla `.rvmat` that are not terrain:

| Key | Files | Where |
|---|---:|---|
| `parallaxScale` | 64 | ground (`NormalMapDiffuse` with a `_nopx`, 0.3 to 0.75) and road decals (`NormalMapSpecularMap`, −0.55 to 0.1). No `Super` material has it, and `Super` ignores it |
| `sortBias` | 14 | value 1: tritium and reticles, the glass of one car, a camping gradient |
| `nextPass` | 1 | `structures\industrial\cementworks\data\ind_expedice1_04.rvmat` |
| `shadowBias` | 117 | `Grass` |
| `treeAllowProjectionLayer`, `projectionVector` | 18 | `TreeAdvTrunk` |
| `StageTI` | 261 | the thermal image of Arma; vanilla DayZ has no thermal view |

The blue channel of an `_ads` map is described for `Multi` only: "shadow coefficient, multiplies specular and directional light".

**`class Wounds`** in the config of a character lists the material of the healthy body and the two of the injured one
(`P:\DZ\characters\zombies\config.cpp:150-159`). Items use `healthLevels[]` instead (`config-and-damage.md`).

**Properties of the model** (named properties in the levels of 1,447 vanilla `.p3d`, sampled from twelve families):

| Property | Models | Values |
|---|---:|---|
| `lodnoshadow` | 939 | 1 on some or on all the visual levels; it did not take the shadow away (below) |
| `drawimportance` | 290 | 0.01 to 12; furniture and trees |
| `sbsource` | 172 | `shadowvolume` 68, `explicit` 58, `visualex` 33, `none` 11: `none` leaves the object without a shadow, and so does `explicit` if the source has no shadow level (below) |
| `prefershadowvolume` | 169 | 0 in 119, 1 in 50 |
| `canocclude` | 166 | 0, on trees |
| `shadow` | 58 | `hybrid`, on trees and bushes |
| `forcenotalpha` | 11 | 1, on gear and weapons |
| `animated`, `notl`, `keyframe`, `minlod` | 0 | the engine still knows the words |

(claim: CLAIM-TEX-SHADOW-VISIBLE-LEVEL) **The shadow is drawn from the level on screen, holes included**, so there is no shadow level to build (photographed 2026-12-30). A model whose three levels are a ring, a cross and a bar casts
the shadow of the ring close by, of the cross farther away and of the bar beyond, at the best and at the poorest option of shadows. Holes cut by the alpha of a `_co`, by `AlphaTest128` and by a blended `_ca` all let the light
through, in the five steps of the option.

- Levels 1.0e4 and 1.1e4 changed nothing, not even in a model packed without binarizing. The binarizer of AddonBuilder deletes them, and none of 4,929 vanilla `.p3d` has one.
- `lodnoshadow` on every level does not take the shadow away; `sbsource` with `visualex` or `shadowvolume`, and `prefershadowvolume` 1, changed nothing.
- **To leave something without a shadow, write `sbsource` = `none`.** `explicit` does the same by accident when the source has no shadow level: the binarizer writes the same value for both (0x300 in the flags, against 0x200 with
  a shadow level), and no vanilla model of 632 read has it. A glass with an alpha of 0.5 casts no shadow either.

(claim: CLAIM-TEX-RARE-KEYS-RUNTIME) **Tried on `Super` spheres, no visible effect** next to the same sphere without them:

- `renderFlags[]` with `AlwaysInShadow`, `LandShadow`, `NoReceiveShadow` or `SurfaceDecal`; `mainLight` with `None`, `Sky`, `Stars` or `Horizon`; `useWorldEnvMap="none"`;
  a second material in `nextPass`; and `Filter="Point"` in a stage, where a map of a few pixels stayed as smooth as without it.
- In `Multi`, the red and the blue of the `_as` map as well: like `Super`, it reads only the green.
- **The lighting of the face from Object Builder** (no lighting, ambient, full, no shadow, both sides, sky lighting, reverse, flat): the same level to 1 of 255.
- **The special flags of the points of Oxygen** (shining, in shadow, half and full lit, no fog, decal, user): a model that carried them was not drawn at all, not even the parts without flags.
  Leave them at 0.
- **A decal in the plane of its wall** came out clean from the front. At 75° from the normal and 3 m away it broke into stripes or vanished, whatever the z-bias of the face, `sortBias` or `SurfaceDecal`.
  **A gap of 0.1 mm cures it**: opaque or with alpha, the decal was whole at 3, 10, 30, 60 and 100 m. Larger gaps, up to 5 mm, add nothing but a shadow.
- `SuperAToC` with an alpha of 0.5 came out up to 1.3 times too bright at midday and 3 to 4 times overcast, next to `Super` with the same colour. For cut-out edges use `Super` with `AlphaTest` (`alpha-and-mips.md`).

## What a material costs to draw

(claim: CLAIM-TEX-DRAW-COST) Time per frame on an RTX 3070 Ti Laptop at 1920×1080, with the picture filled by one material and 30 copies of the model in the same place. The model has 20 materials.

| Material that fills the picture | ms |
|---|---:|
| `Super`, metal or not | 9.9 to 10.7 |
| `Super` with a projected layer | 9.8 to 10.2 |
| `Skin`, `NormalMapDiffuse` | 10.2 to 10.5 |
| `Super` with `AddBlend`; `SuperExt` | 11.5 to 11.8 |
| `Multi` | 11.8 to 13.2 |
| `Super` glass, blended | 12.0 to 12.2, next to 11.3 for steel on the same model |
| any class of `.emat`, on a model with 20 of them | 24 to 30 |

- **Shaders of `.rvmat` hardly differ.** With one copy of the model `Super` took 7.5 ms and an `.emat` model 9.0.
- **An `.emat` is dear by the piece, not by the pixel.** `MatBasic`, the simplest class, took as long as `MatPBR` with a cube, so the time goes into drawing each material: about 0.035 ms each
  against 0.005 for an `.rvmat` (deduced from the difference; whether it is processor or graphics card was not isolated). Keep them for one or two objects in view.
- The number of sections of a static object did not show below 400: 9 to 10 ms with 200 and 400 copies of a small mesh, and 12 with 800.

## Looking inside a material with DayZDiag

(claim: CLAIM-TEX-DIAG-LIGHTS) **One light at a time.** The diagnostic build can switch off each part of the light, from the menu (Win + Alt, Diag render → Lights) or from the script of the
client with `DiagMenu.SetEngineValue(id, 1)`, and back on with 0 (`1_core\proto\endebug.c:335-342`). In 1.30.164.484 the ids are:

| Id | What it removes |
|---:|---|
| 132 | ambient light |
| 133 | ground, the light that comes back from the terrain |
| 134 | directional: the sun on the colour. It takes 135 with it |
| 135 | bidirectional; nothing changed on the spheres |
| 136 | specular: the highlight of the sun |
| 137 | reflection: the `Stage7` image |
| 138 | emission |

Photograph the object with each one off and subtract: that is what that light and the map behind it bring. The parts add up to the whole picture (median 1.006 over 36 spheres, 0.987 to 1.055
unless a highlight is burnt out). It is how the formula of `pbr-to-super.md` was checked term by term: the reflection came out at 1.00 of what it predicts and the highlight at 1.02. At midday a white matt surface
gets 81 to 91 % of its light from the sun, and a steel of roughness 0.1 gets 77 to 83 % from the reflection. The numbers are the order of the entries in the menu, so
check them again in another version. Names: <https://community.bistudio.com/wiki/DayZ:Diag_Menu>.

(claim: CLAIM-TEX-DIAG-MATERIAL-TOOLS) Other entries, read from the program:

- **RV Materials**: a switch per shader: `Super`, `Skin`, `Multi`, tree crown, tree trunk, water, sky.
- **RV Materials Settings → Grass/Tree wind**: wind angle and speed, stiffness, smoothness, branch speed and branch length, moved with sliders. The inspector below
  prints them already packed as `plantWind[]`.
- **RV Materials Settings → Env map debug**: saturation, brightness and power of the reflection.
- **An inspector of the object under the cross-hair**: level, section, `.rvmat`, engine class, pixel and vertex shader, every property with its value, and the texture
  of each stage with size, format and video memory. The entry is probably "Shape diagnostic".

Sliders take the `Range` pair of those functions; giving one a 1 or a 0 only writes an error in the log.

(claim: CLAIM-TEX-DIAG-RENDER-MODES) **Render debug mode** (right Ctrl + right Alt + W, or `DiagMenu.SetEngineValue(105, n)` on the client) draws the world in another way. Photographed one by one:

| n | What it shows |
|---:|---|
| 0 | the normal picture |
| 1, 2 | wireframe over the picture, and alone |
| 3, 4 | how many times each pixel is drawn, without and with depth |
| 5 to 10 | counts of calls, batches and instances: plain white in this test |
| **11** | **the colour alone**: the `_co` with no light, reflection or gloss |
| **12** | **the direction each point faces**, normal map included, as a colour |
| 13 | the vertex colour |

- **11 tells whether a wrong colour is in the texture or in the light.**
- **12 tells whether a normal map fits its model**, in one look: a round body has to be one smooth gradient. A grenade whose `_nohq` did not fit showed flat patches of unrelated colours; with the map mended,
  a gradient without a seam. In the normal picture the same fault looked like a wrong reflection.

## Not settled

- How to show an interface on an object. What was tried with `SetGUIWidget` is in "Material values from script".
