# Validation Checklist

Use this checklist before handing off texture/material work.

## Inputs

- Target addon root and packed paths are known.
- The relevant model selections are verified.
- The intended behavior is classified: texture-only, material response, damage state, emissive/glass, penetration, Multi, or native PBR (MatPBR).
- A close vanilla `.rvmat` / `config.cpp` reference has been read.
- **(added 2026-11-30) Imported-model textures resolved, and no map silently blank.** Downloaded models store the author's absolute texture path, so rebind by name, not by that path: the addon indexes the model tree by lower-case file name and by stem (its index also accepts `.dds .exr .hdr .webp .paa` files). Separately, when `image.size[0] == 0`, its image check strips the extension from the path and retries only the sibling extensions `.png .jpg .jpeg .tga .tif .bmp`; an image already packed into the file is usable with no file on disk (`image.size[0] > 0`). A still-missing image is printed with `bpy.path.abspath(image.filepath)` on each failed image check (not once, and not necessarily with the original stored path) and returns no image, so name it in the build log instead of letting the downstream procedural/default stage stand in for it (see the failing-conversion item below). Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Texture files

- Final game-facing paths reference `.paa`.
- `_nohq` source orientation is known; OpenGL/Y+ sources were converted to DayZ DirectX/Y-. A source that does not state it got a candidate from `scripts/normal_convention.py` (exit 0: its albedo and curl readings agree and stay stable across the map's blocks; `INCONCLUSIVE` is not an answer), confirmed another way: the baker's export setting, or a raking-light render where a known groove reads as a groove. The light crosses V (not parallel to U), the groove runs along U, and the inverted-green copy reads it as a ridge; renders that look the same are inconclusive. Exit 0 alone is not proof.
- Written `_nohq` packing was derived from the file (DXT5nm: raw R=0, 255−X in alpha, SWIZ `05 04 02 03`) or from an `ImageToPAA` `_nohq` round-trip, not from the suffix. Amplitude/relief measured on the deswizzled PNG.
- If the normal was built from albedo luminance: a known dark seam was swept as a **valley** (not a ridge), and Sobel gain was calibrated on this atlas, not copied from another map.
- `_smdi` channels are intentional: R near white, G specular, B gloss/specular power.
- Alpha usage is deliberate for `_ca` or transparent materials. For static objects, [check cutout coverage or translucency across stored mips](alpha-and-mips.md).
- Source files are not accidentally referenced from `.rvmat` or config.
- **(added 2026-12-27) No greyscale PNG went into `ImageToPAA`.** It converts one without an error and writes a broken `.paa`. Save masks as 8-bit RGB (SKILL.md, "ImageToPAA rejects PNG written by Blender").
- **(added 2026-12-27) No visible face has an AO of 0.** It stays black in game, also in the sun; look under removable parts (`pbr-to-super.md`).
- **(added 2026-11-30) `_nohq` and `_co` are fully opaque; `_ca` alone keeps alpha.** The addon forces alpha to 255 in its PNG writer unless alpha is explicitly kept, and keeps it only for `_ca`; its `_ca` choice is exactly, inside the branch that requires a colour image and the converter tools: the material's blend method is not opaque, the Principled `Alpha` socket is linked, and a colour image is present — otherwise, in that same branch, it writes `_co`; with no colour image or no tools it writes neither and falls back to a procedural colour face texture. Flatten alpha to 255 before PAA export on `_nohq`/`_co` and keep an alpha channel only on `_ca` (or a deliberately transparent material); in TexView the normal and colour maps should show no transparent pixels. Do not present the forced alpha as a measured engine rule: this skill's measured SP-376 finding is that `Super` alone ignores a `_ca` alpha without `renderFlags[]={"nozwrite"}`, so the addon's opaque forcing is the safe pipeline behaviour, not proof that the engine reads every face texture's alpha. The addon reads the Blender material's `blend_method` (defaulting to opaque when absent) to make the `_ca` decision. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.
- **(added 2026-11-30) `_smdi` / `_as` never fall back to the map average or a flat white stage.** The addon does fall back: a failed `_smdi` conversion becomes a procedural stage from the map averages (`mean(spec)`/`mean(gloss)`), and a failed `_as` conversion leaves the flat `(1,1,1,1,AS)` stage. Do not copy that fallback: it keeps the `.rvmat` valid but destroys every per-texel specular/gloss difference, and the build still looks successful. Fail the conversion, or keep a previous verified `.paa` explicitly, and report the missing map. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.
- **(added 2026-11-30) A missing or failing `.paa` conversion stops the build.** The addon does not stop: with no converter tools or a failed conversion it writes no `_co`/`_ca` file and substitutes a procedural face texture (`CA` for glass without a cut-alpha texture, `CO` otherwise, and procedural/default `NOHQ`/`SMDI`/`AS` stages), which is indistinguishable from a successful conversion in the resulting `.rvmat` and ships an untextured part. Do not copy that substitution. Fail with the converter's message and the source path; use a procedural stage only when the material genuinely has no map. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## RVMAT

- `PixelShaderID` and `VertexShaderID` are present and match the intended shader.
- Super shader materials have expected Stage1, Stage3, Stage5, Stage6, and Stage7 for the asset class, unless intentionally omitted.
- Damage/destruct materials use Stage3 overlay textures when visible damage is expected.
- Emissive materials use verified `emmisive[]` values and an off material where needed.
- Glass/chrome materials are cloned from a similar vanilla glass/chrome material.
- Penetration materials have `surfaceInfo` pointing to a `.bisurf` and are assigned to collision LOD faces.
- Multi materials read the Stage4 mask with the UV set of the nearest vanilla donor: `tex1` in buildings, `tex` in vehicles.

## MatPBR / .emat (native PBR route)

Only applies to materials using `references/matpbr-emat-pipeline.md`. Skip for Super/Multi.

- `.emat` and its companion `.rvmat` share the exact same file name (differing only in extension).
- The `.rvmat` is a stub only: `PixelShaderID`/`VertexShaderID` set, no Stage blocks.
- The `.emat` contains one `MatPBR { ... }` block with `AlbedoMap`, `NormalMap`, `RoughnessMap`, `MetalnessMap`, `AOMap` (and `EnvReflMap ... cube` unless intentionally a non-reflective material).
- Every map reference in the `.emat` is a `{HEX16}` Resource ID, or a plain packed path to a `.paa` or a `.dds`, which works without Workbench (measured in game).
- Environment cube map source is exactly 256×128 before EDDS import.
- Normal map was **not** DXT-compressed; every other map (except normal) was.
- If the asset needs `healthLevels[]`-driven damage/destruct visuals or is terrain: confirm MatPBR is NOT being used for it (unverified/unsupported per `matpbr-emat-pipeline.md` limitations) — route to Super instead.

## Config

- `hiddenSelections[]` names match the model.
- `hiddenSelectionsTextures[]` and `hiddenSelectionsMaterials[]` array order matches selections.
- `healthLevels[]` references normal, damage, and destruct materials where damage visuals are required.
- Vehicle light on/off properties are cloned from the same vehicle family where possible.
- No local absolute paths appear in final config.

## Tooling checks

Run the linter on new or edited `.rvmat` files:

```powershell
python .\scripts\rvmat_lint.py path\to\material.rvmat --pdrive-root P:\
```

Useful variants:

```powershell
python .\scripts\rvmat_lint.py path\to\material.rvmat --warnings-as-errors
python .\scripts\rvmat_lint.py path\to\material.rvmat --json
```

The linter intentionally reports category-dependent vanilla differences as warnings, not hard failures.

**A syntax error in an `.rvmat` stops the game, server included (added 2026-12-28).** (claim: CLAIM-TEX-RVMAT-SYNTAX) One `};` too many in the material of a
model that the mission places, and a dedicated server of 1.30.164.484 stopped on an error box while it loaded that model; clients waited for it without a message.
`rvmat_lint.py` finds nothing wrong in that file. Bohemia's converter refuses it, so pass generated materials through it too:

```powershell
& "<DayZ Tools>\Bin\CfgConvert\CfgConvert.exe" -bin -dst "$env:TEMP\check.bin" path\to\material.rvmat
```

Code 1 and `some input after EndOfFile` for the broken one, 0 for the same file mended.

### ImageToPAA wrapper (added 2026-11-30)

Do not copy the addon's `ImageToPAA` call: it discards stdout/stderr, never checks the exit
code, and returns only `os.path.isfile()` on the destination, so a stale `.paa` left by a
previous run makes a failed conversion look successful and the `.rvmat` then points at the
old texture. Wrap `ImageToPAA` instead as `scripts/paa_convert.py` does: convert to a
temporary file, validate that temporary file, and only then replace the destination;
if the conversion or validation fails, the previous destination is left as it was.
Keep stderr: the converter's messages
(`Error (Loading of img failed)`, `Error (Img is not of power of 2 size)`) are the only clue.
The addon resolves the executable as `<DayZ Tools>\Bin\ImageToPAA\ImageToPAA.exe`.
Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Build gate: binarize (added 2026-11-30)

Run `binarize` with an explicit texture search path, `-textures=<dir>`, and compare the number
of `.p3d` files it produced with the number in the source tree. The addon's gate fails only
when fewer `.p3d` files were built than the source tree holds (it does not check the
`binarize` exit code), after filtering stdout/stderr lines matching `error`, `cannot`,
`invalid` or `out of bounds` and ignoring `No entry`; keep that count check and fail on any
shortfall, since a build can still have skipped a model. For the staged PBO the addon
excludes source `.png`, `.blend`, `.blend1` and `__pycache__`, stages no source `.p3d` or
`model.cfg`, and copies back only the built `.p3d`; the source `.p3d` is not what ships.
Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## In-game review

First, in `DayZDiag`, render modes 11 (colour alone) and 12 (direction of each point): they show a wrong `_co` or a normal map that does not fit before the light confuses it
(`engine-visual-levers.md`, "Looking inside a material with DayZDiag").

- Inspect the asset in daylight and shadow.
- Check normal direction with a strong side light.
- Check wet/bright lighting for SMDI over-shine.
- Damage the item or force health state where applicable.
- For lights, test on/off transitions.
- For penetration surfaces, test bullet impact sound/material behavior.
- Read a text or a number on the finished object (serial, calibre): a mirrored model or UV shows there first.
- Look at it with the light of the map it is for; Nasdara and Sakhal have their own (`engine-visual-levers.md`).
- For Multi, verify each mask color and blend boundary in engine.

