# DZWorldEditor v0.5.0 — tool note (unverified)

This is a **tool note**: a short, pack-authored summary of what an external
DayZ map editor says its v0.5.0 release adds. DZWorldEditor is **not** shipped
by this Pack. The Pack's own tools live under [`tools/`](../tools) and are
indexed in [`TOOLS.md`](../TOOLS.md); nothing here is installed, imported or
executed by the Pack.

Status: **UNVERIFIED**. The Pack did not download, install, sandbox, scan or run
DZWorldEditor, and did not inspect its source or binary. Every feature below is
a restatement of the project's public v0.5.0 release notes, not a measurement.
No claims are registered in `sources/claims.json` for this note.

## 1. Source and what the repository looks like

- Upstream repository: https://github.com/MrKamil404/DZWorldEditor
- Release cited: https://github.com/MrKamil404/DZWorldEditor/releases/tag/v0.5.0
- Release published: 2026-11-28T11:55:26Z (12:55 Europe/Madrid).
- Project description, as published: "A complete DayZ map editor in one
  program, written in Rust."
- Facts measured on 2026-11-28 in the evening, Europe/Madrid, from the GitHub
  API and the release page (text only; no clone and no asset download):
  - **1 star**, 0 forks.
  - License: **GPL-3.0**.
  - The **Rust source is publicly visible** in the repository.
  - The Windows release asset is `DZWorldEditor.exe`, **29.7 MB**, with
    **3 downloads**.

An earlier oral briefing described the repository as having 0 stars and no
visible source. That briefing is superseded by the measured facts above and is
not repeated here. The measurement does not make the tool verified: a public
repository and a download counter say nothing about whether the binary is safe
or whether the features work.

## 2. Before using it: sandbox and scan

Because this is an unverified third-party Windows binary:

- Download it only if you have decided you need it, and record the SHA-256 of
  the file you actually received.
- Submit that file to **VirusTotal** and read the result before running it.
  Prefer uploading from a machine that does not hold credentials or game
  installs.
- Run it inside a **sandbox** or a disposable VM, not on a machine that holds
  your Steam account, your map projects or your DayZ Tools install.
- Keep a backup of any project before opening it with an editor you have not
  tested. The release notes themselves warn about one destructive operation
  (see §5).

None of that replaces a code review or a second opinion; it only lowers the
cost of being wrong.

## 3. Generators added in v0.5.0

The release groups its new built-in landscape and line generators as follows:

- **Orchard, vineyard, and tree alley.** Fills polygons with regular rows of
  fruit trees or vines, with jitter, missing slots and a ground surface. The
  linear **Tree alley** generator supports **Both**, **Left** or **Right** side
  placement and an optional stagger.
- **Wetland and marsh.** Uses terrain wetness and hollows to paint mud or peat
  and to scatter reeds, willows and fallen logs.
- **Roadblock and checkpoint.** Snaps and aligns to roads, lines or map points
  in **Military**, **Civilian** or **Mixed** styles, placing barriers, wrecks,
  sandbags, hedgehogs, barbed wire and an optional guard shed.
- **Grid areas — cemetery, parking lot, container yard.** Fills polygons with
  rows, aisles and optional aisle props, with position and rotation jitter,
  180° flips, a missing share and noise-clustered gaps so layouts look natural.
- **Trenches.** Carves a zigzag trench modifier along a line, paints dirt or
  soil on the mask, and places parapet sandbags, timbers or crates, and barbed
  wire in front.
- **Tourist trail.** Follows a polyline or road using road-style smooth Bezier
  curves and a side offset, paints a ragged footpath on the mask, clears trees
  and bushes from the corridor (restorable on re-run or delete), and places
  coloured trail marker poles, a start map board and resting benches.

## 4. Presets, prefabs and content-browser additions

**Built-in object presets** (`Built-in > Presets`): ready-to-use wall and fence
sets for Chernarus, Livonia and Sakhal (with low weights on damaged or holed
pieces), plus rocks and boulders, civilian and military wrecks, debris and
pallets, hay bales, street lamps, signs, poles, and shoreline bushes.

**Built-in prefabs** (`Built-in > Prefabs`): *Bus stop*, *Forest camp*,
*Hunting post*, *Road checkpoint*, *Military outpost*, and *Transformer
station*.

**Surface-painting biome presets**: five ready-made biome rule sets that match
the project's layers and offer to add missing vanilla layers:

- *Chernarus / Central Europe*
- *Livonia / Summer*
- *Sakhal / Winter & Volcanic*
- *Desert / Steppe*
- *Alpine*

**New forest presets**: *Orchard*, *Summer orchard*, *Windthrow / Clear-cut*,
*Tundra / Mountain pine*, *Winter tundra*, and *Dead / Burned forest*.

## 5. Terrain stamps, terrain shapes and experimental resolution

**Six new terrain stamps**: *Plateau / Mesa*, *Bomb crater field*, *Trench*,
*Cliff*, *Levee / Dyke*, and *Pond basin*.

**Four new terrain shapes** in the **Terrain** generator: *Volcanic island*
(caldera), *Fjords*, *Sand desert* (erg), and *Karst* (sinkholes).

**Terrain resolution (experimental)** sits at the bottom of the **Sculpt** tab
and appears only when **Edit > Settings > General > Show experimental
features** is enabled. It resamples the heightmap grid to **512**, **1024**,
**2048** or **4096** using bicubic or linear interpolation, while keeping the
exact map size in metres, remapping terrain holes and re-applying all terrain
modifiers.

The same release note carries a warning: **resizing the terrain grid clears the
undo history**. Make a backup of the project before changing the resolution.

## 6. Project compatibility

- Projects from **0.4.4 and earlier** open in **0.5.0**.
- Projects saved in **0.5.0** also open in **0.4.4**, because the new
  generators and new terrain shapes are stored in `extra_generators`, so older
  versions skip them cleanly instead of failing to load.

That is the release note's claim about file compatibility; this Pack did not
open a project in either version to confirm it.

## 7. Pending: Terrain Builder and Workbench export

The v0.5.0 release notes do not describe how, or whether, DZWorldEditor exports
to Bohemia's **Terrain Builder** or to **Workbench**. This note therefore says
it is **unknown and not checked**. Do not assume a supported export path from
this summary. Confirming it would require the editor itself, a project, and a
test that opens the result in Terrain Builder or Workbench, which the Pack has
not done.

## 8. Licensing of this note

The upstream project is **GPL-3.0**. This note, like the rest of the Pack, is
**original MIT writing**: it paraphrases publicly published release notes and
adds no upstream text, source, assets or binary. **No upstream source, assets or
binary was copied into this Pack**, and GPL material must not be vendored here.
The upstream repository is cited by URL only, as provenance for the claims about
what its release says.

If you need the actual tool, obtain it from upstream under its own license and
on its own terms; nothing in this note grants you rights to it.
