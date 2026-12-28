# Texture Intake and P3D Export

This reference collects the leads that the MIT Blender add-on "DayZ Model Tools" 1.37.2 contributes to the intake of a downloaded model (textures, materials, old FBX, XNALara), the UV and material data it writes on export, and the build and preview steps around a P3D. It was checked against the vanilla text files under `P:\DZ` wherever a text file can settle the claim; Blender importer/exporter behaviour and engine behaviour cannot be read from those files, so those blocks are leads rather than vanilla facts and say so explicitly.

## Resolving textures of an imported model (added 2026-11-30)

A downloaded model usually stores the author's absolute texture path. Do not rebind by that path: index the model folder tree by lower-case file name **and** by stem (the name without extension), then match each image by `os.path.basename(img.filepath)` or `img.name`. The add-on's own `relink_textures` walks that tree without a depth limit, keeps the first hit per key, skips packed images and images whose stored path still exists, and only relinks images the import just created; the search root it walks is the archive extraction root when the import came from an archive, and otherwise the model folder, replaced by its parent when that folder is named `source/`, `sources/`, `model/`, `models/`, `mesh/`, `meshes/`, `fbx/` or `obj/` (the Sketchfab layout), which reaches a sibling `textures/` only as part of that whole parent tree. Its target extensions are `.png`, `.jpg`, `.jpeg`, `.tga`, `.tif`, `.tiff`, `.bmp`, `.dds`, `.exr`, `.hdr`, `.webp` and `.paa`. The candidate script `texture_relink.py` is stricter and offline: it walks each search root to depth 3 by default, adds the parent and `<parent>/textures` as separate roots for those same folder names, and returns a `{"resolved": {old_path: new_path}, "unresolved": [...], "candidates": {old_path: [tied_path, ...]}}` plan — a tie stays unresolved and its tied candidates are listed under `candidates` (`scripts/texture_relink.py:172` to `:180`) — so the caller writes the mapping back into `image.filepath`; it does not load Blender. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

A Blender image can have `size[0] == 0` when the file is missing or its format was not loaded. The add-on then strips the extension from `bpy.path.abspath(image.filepath)` and tries the sibling extensions `.png`, `.jpg`, `.jpeg`, `.tga`, `.tif` and `.bmp` in turn, loading the first file that exists and loads as a new image; a failed load does not end the retry — it continues to the next extension — and only when no sibling loads does it print `textura nenalezena:` with that resolved absolute path and skip the texture, so a missing texture is a named error and not a silent blank material; the linked node is where the image came from, not a preference applied after that guess. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Matching textures to materials (added 2026-11-30)

Do not bind the first image whose name contains a generic word. This matcher is the weapon lane's `attach_textures`: it searches the model folders and subfolders to depth 3 for `.png`, `.jpg`, `.jpeg`, `.tga`, `.tif`, `.tiff`, `.bmp` and `.dds`. Split the material name and the object name on non-alphanumerics, keep only tokens of at least 3 characters, and drop generic tokens (`diffuse`, `albedo`, `basecolor`, `base`, `color`, `colour`, `normal`, `nrm`, `nohq`, `texture`, `tex`, `map`, `mat`, `material`, `materials`, `max`, `default`, `lambert`, `phong`, `blinn`, `standard`, `surface`, `shader`, `png`, `jpg`, `tga`, `car`, `gun`, `weapon`, `model`, `mesh`, `low`, `high`, `final`, `new`, `the`, `and`, `set`, `seta`, `setb`, `opaque`, `smooth`, `rough`, `2k`, `4k`). Base Color and Normal are separate sockets, not successive preferences for one socket: for each, candidates are first filtered by substring tier — `albedo`, `basecolor`, `base_color`, `diffuse` before `_co`, `color`, `_d.` for Base Color, while for Normal all four suffixes `normal`, `_nohq`, `_nrm` and `_n.` sit in the first tier together with no second tier — and any file whose stem matches `_(ao|rough|roughness|metal|metallic|height|opacity)\b` is excluded. Score whole words, with a substring counting only when the token has at least 5 letters; a file that contains a token belonging to another object or material scores −1, not a weak match. If the best candidate scores 0 or less, retry with the object-name tokens; after that, only a Base Color socket with exactly one candidate and a bright, near-neutral flat colour (`min(RGB) > 0.75`, channel spread `< 0.05`) uses that candidate as a last resort, otherwise nothing is bound and the material colour stays. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

**A name-based matcher is a convenience, not an oracle.** The addon scores candidates, falls back to the object name, and uses a sole candidate for a bright flat colour; that is a heuristic, not a verification. After it binds a texture, open the atlas and overlay the island before accepting it; a wrong bind looks like a mapping or normal problem and sends the diagnosis in the wrong direction. Keep the manual “no bind” state when the material is a flat color and the evidence is weak, and use `#(argb,8,8,3)color(...)` only as a deliberate placeholder. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Splitting a clothing model (added 2026-11-30)

For a clothing model that mixes body skin and gear in one atlas, the texture can act as an object classifier, not a per-face one: the add-on takes the first material that uses nodes and, in that material, the first image node that has an image (so it can skip the first material slot), samples that image at the mesh's loop UVs (subsampled, `x = clip((u % 1) * width)`, `y = clip((v % 1) * height)`), and calls the whole object skin when more than 60 % of the samples match `R > G > B`, `R > 0.25`, saturation between 0.18 and 0.7 and `R − G > 0.04`; a skin object is dropped from the garment split whole. Separately, an unnamed object that spans at least 35 % of the model's height and has at least 50 vertices is split into loose parts and each piece is then classified by name, height and position; that split decision uses the object name, its height span and its vertex count, not a comparison of shared gear textures. It is a heuristic on color, not a material rule: verify the boundary on the actual atlas before deleting or moving faces, and normalise XNALara's long part names before using them as material or file names. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Opening older source files (added 2026-11-30)

### Old FBX (added 2026-11-30)

Blender's importer does not open ASCII FBX or FBX 6.x. Convert the file to binary FBX 7.4 first, and write the converted copy **beside the original**, so relative texture paths still resolve; delete it after import (use a temp directory if the folder is read-only). FBX 6 keeps meshes, UVs, normals, vertex colors, materials, textures, bones, weights and bind pose, but its animation is dropped. In FBX 6 the texture is attached to the Model; in FBX 7 it must be attached to a material's `DiffuseColor`. FBX 5 and older is not supported: re-export as FBX 2014 or newer. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### XNALara / XPS (added 2026-11-30)

`.mesh.ascii` is Y-up and faces +Z; Blender is Z-up and faces −Y, so transform `(x, y, z) -> (x, -z, y)`. The stored normals are inverted relative to the face order: compute the mean dot of the face normal with the stored vertex normals and call `flip_normals()` when it is negative. V is flipped once (`v = 1 - v`). Textures are looked up in the model folder, its parent, `<folder>/textures` and `<parent>/textures`. If the texture stem contains `alpha`, link its Alpha output to the Principled Alpha and, only when the material has a `blend_method` property, try to set it to `'HASHED'`, with failures silenced, so the cutout survives import where that property exists. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## UV orientation and UV sets on export (added 2026-11-30)

### V is not the same coordinate in Blender and in the P3D (added 2026-11-30)

Blender's UV origin is bottom-left; the addon writes the P3D face UV as `v_p3d = 1 - v_blender`. XNALara `.mesh.ascii` is also imported with `v_blender = 1 - v_source`. When you overlay a UV island on a decoded atlas, use `image_y = (1 - v) * H` (the convention already used in `SKILL.md` §Atlas identity before mapping diagnosis); when you compare a Blender UV against a P3D UV, expect the V to be flipped once more. Do not “fix” a mirrored-looking island by flipping U until both conventions are accounted for. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### UV sets and the `tex1` requirement (added 2026-11-30)

Vanilla Multi materials do use `uvSource="tex1"`, so a P3D that feeds one must carry more than one UV set. `sedan_02_body.rvmat` is `PixelShaderID="Multi"` (`P:\DZ\vehicles\wheeled\sedan_02\data\sedan_02_body.rvmat:7`) and drives `TexGen1`, `TexGen2`, `TexGen6` and `TexGen7` from `tex1` (`:22`, `:33`, `:77`, `:88`); `niva.rvmat` repeats the pattern (`P:\DZ\vehicles\wheeled\offroadhatchback\data\niva.rvmat:7`, `:22`, `:33`, `:77`, `:88`). Confirm that the mesh really has a second UV layer before promising a Multi mask on `tex1`; the mask stage in both files samples `tex` (`sedan_02_body.rvmat:117-120` with `TexGen4` on `:53-55`; `niva.rvmat:117-120` with `TexGen4` on `:53-55`), so copy the stage-to-UV assignment from the target vanilla instead of assuming every stage uses `tex1`.

The addon exports at most the first **8** Blender UV layers (`list(mesh.uv_layers)[:8]`) as indexed UV sets and silently drops the rest; it does not emit `uvSource="tex1"` at all — its generated `.rvmat` stages use `uvSource="tex"` or `"none"`, so a `tex1` stage must come from a copied or hand-written `.rvmat`. A `uvSource="tex1"` in the `.rvmat` without a real second UV set samples undefined data, and an offline render that only reads UV0 cannot see the defect. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## P3D export limits (added 2026-11-30)

### N-gons over four vertices (added 2026-11-30)

Triangulate every polygon with more than four vertices **before** P3D export. The addon's exporter refuses n-gons >4 and names the object; the normal-bake checklist already triangulates the low mesh, but the export rule applies to every LOD, including Geometry and the visual LODs. Keep quads; split only the 5+ sided faces. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### The vertex ceiling (added 2026-11-30)

The add-on's code comment claims `binarize` refuses a LOD above **65535** vertices (“Too many vertices”), and its export guard decimates only `RESOLUTION` LODs toward 60000, counting the vertex/UV/normal combinations. Do not use 65535 as the gate: this pack has measured the real ceiling lower and model-dependent (46,133 resolved triples on the HH-60G; see `dayz-vehicles` `references/binarize-vertex-budget.md`), so a model can pass the add-on's count and still be refused. Measure the final LOD, not the Blender mesh, and let the `binarize` verdict decide: split or decimate the visual LOD before export. A model that loads in Blender can still fail in `binarize` with “Too many vertices”. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Negative scale and winding (added 2026-11-30)

A negative object scale mirrors the mesh; exporting it without reversing the face order produces inward-facing faces. Reverse the loop/vertex order when `matrix_world.determinant() < 0`. For corner normals the exporter does not always negate: when the mesh carries a `p3d_corner_normal` attribute it exports the stored value directly, and only for a calculated loop normal does it write the normal negated (the P3D stores them inward). A mirrored object that looks “transparent” is usually this, not alpha or normals. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Material wiring in Blender (added 2026-11-30)

### Face materials from custom properties (added 2026-11-30)

Write the face texture and rvmat from **material custom properties**, not from the image node name: `material["dayz_texture"]` and `material["dayz_rvmat"]`. When the evaluated mesh comes from a LOD/decimate operation it can retain material indices but lose those properties; when either value is empty, fall back to the source object's slot at the same index, which overwrites both values from that slot. This preserves the authored PAA and RVMat paths instead of exporting an empty face material, a defect that does not appear in Blender. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Custom-property convention (added 2026-11-30)

Keep the material wiring in material properties so a headless export and a manual export agree: the custom properties `dayz_texture` (packed `.paa` path) and `dayz_rvmat` (`.rvmat` path), the RNA enum property `dayz_surface` (surface class, default `AUTO`; the build also writes back the custom property `dayz_surface_used`), and `dayz_key = (texture + "|" + rvmat).lower()` for deduplication. Store favourites in the `.blend`, not in a sidecar that can drift. The exporter reads only `dayz_texture`/`dayz_rvmat` per face; the Material Manager captures and writes `dayz_rvmat` and recomputes `dayz_key`. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Build gate, paths and engine preview (added 2026-11-30)

### Build gate (added 2026-11-30)

Run `binarize` with an explicit texture search path, `-textures=<dir>`, and compare the number of `.p3d` files it produced with the number in the source tree. A build that exits 0 can still have skipped a model; the add-on collects stdout/stderr lines matching `error`, `cannot`, `invalid` and `out of bounds` (except lines containing `No entry`) into its report, but it fails the build only when fewer `.p3d` files come out than the source tree holds (or when FileBank produces no PBO). Exclude source `.png`, `.blend`, `.blend1` and `__pycache__` from both staged trees and `*.p3d`/`model.cfg` from the packed stage, then copy back only the built `.p3d`; the source `.p3d` is not what ships. The add-on's own texture conversion only checks `os.path.isfile()` on the `.paa` and ignores the converter's exit code, so a stale file can pass it; wrap the conversion with the candidate `paa_convert.py` instead, which converts to a temporary file, validates that temporary file, and only then replaces the destination; if the conversion or validation fails, the previous destination is left as it was. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Paths and prefixes (added 2026-11-30)

Vanilla keeps model, texture and rvmat under packed game paths. `M4A1` declares `model="\dz\weapons\firearms\m4\m4a1.p3d"` (`P:\DZ\weapons\firearms\m4\config.cpp:207`), `hiddenSelectionsTextures[]` → `dz\weapons\firearms\m4\data\m4_body_co.paa` (`:222`) and `hiddenSelectionsMaterials[]` → `dz\weapons\firearms\m4\data\m4_body.rvmat` (`:226`). Config, rvmat and P3D must all use that same kind of packed prefix; a local absolute path or a bare filename can resolve in Blender and fail in the PBO.

[DESIGN]

```text
<mod>\<item>\data\<item>_<material index>_co.paa
<mod>\<item>\data\<item>_<material index>_ca.paa
<mod>\<item>\data\<item>_<material index>_nohq.paa
<mod>\<item>\data\<item>_<material index>_smdi.paa
<mod>\<item>\data\<item>_<material index>_as.paa
<mod>\<item>\data\<item>_<material index>.rvmat      (+ _damage / _destruct)
<mod>\<item>\<item>.p3d                    (+ <item>_g.p3d for the clothing ground model)
```

The one-`data`-folder-per-item scheme above is the addon's clothing-package layout, not a vanilla rule: verify the resolved paths in the PBO. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Engine preview before packaging (added 2026-11-30)

For a visual check without launching the full game, open the P3D in Object Builder and start Buldozer from its View menu (`WM_COMMAND 33321`, “View > Viewers > Buldozer > Start/Restart”); the add-on first reuses an already built P3D when one exists, and only exports a new preview P3D, to `P:\DMT_Buldozer` (or the temp folder when there is no `P:\`), when none does. Object Builder reads the external viewer from `HKCU\Software\Bohemia Interactive\Dayz Tools\Object Builder\CConfig`, value `%External Viewer`; the addon writes that value only when it is missing or points at a missing executable, setting it to `<game>\DayZ_x64.exe -buldozer -noland -profiles=P:\Buldozer -window -nopause`. Keep the preview P3D out of the shipped addon, and do not treat the preview as a substitute for the in-game test. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Offline conversion and preview measurement

For a reproducible synthetic CLI timing comparison with identical generated files, see [Offline preview benchmark](offline-preview-benchmark.md). This is a measurement of offline tools, not evidence of in-game performance.
