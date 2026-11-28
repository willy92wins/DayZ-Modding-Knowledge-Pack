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
- Upstream presents the project as a DayZ map editor that runs as a single Rust
  program.
- Facts measured on 2026-11-28 in the evening, Europe/Madrid, from the GitHub
  API and the release page (text only; no clone and no asset download):
  - **1 star**, 0 forks.
  - License: **GPL-3.0**.
  - The **Rust source is publicly visible** in the repository.
  - The Windows release asset is `DZWorldEditor.exe`, **29.7 MB**, with
    **3 downloads**.

The measurement above does not make the tool verified: a public repository and
a download counter say nothing about whether the binary is safe or whether its
features work.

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

v0.5.0 widens the built-in generator set in six directions:

- **Fruit rows and tree lines.** **Orchard** and **Vineyard** fill a polygon
  with regular rows of fruit trees or vines, allowing jitter, missing slots and
  a ground surface. **Tree alley** is the line-based companion: it plants along
  a line on **Both** sides, or only **Left** or **Right**, and can stagger the
  two sides.
- **Wet ground.** In damp terrain and hollows, **Wetland and marsh** lays down
  mud or peat and distributes reeds, willows and dead logs.
- **Road furniture and checkpoints.** **Roadblock and checkpoint** attaches
  itself to a road, a line or a point on the map and offers **Military**,
  **Civilian** and **Mixed** looks. Its pieces include barriers, wrecks,
  sandbags, hedgehogs and barbed wire, plus an optional guard shed.
- **Rectangular layouts.** **Cemetery**, **Parking lot** and **Container yard**
  share a row-and-aisle scheme. Each fills a polygon, can add props between the
  rows, randomizes position and rotation, allows 180-degree turns and skipped
  slots, and groups gaps with noise so the result does not look mechanical.
- **Fieldworks.** **Trenches** follows a line, cuts a zigzag trench modifier into
  the terrain, paints the mask with dirt or soil, and adds sandbag parapets,
  timber or crates and a barbed-wire belt on the forward side.
- **Walking routes.** **Tourist trail** runs along a road or polyline, smoothed
  with Bezier curves and shifted sideways by an offset. Deleting or re-running
  the generator restores the trees and bushes it cleared from the corridor. What
  remains visible is a rough painted footpath on the mask, with coloured poles,
  a board at the start and benches along the way.

## 4. Presets, prefabs and content-browser additions

**Object presets** under `Built-in > Presets` provide assembled wall and fence
kits for the three shipped terrains — Chernarus, Livonia and Sakhal — with
damaged and holed variants given low selection weights. The same menu offers
rocks and boulders, civilian and military vehicle wrecks, debris and pallets,
hay bales, street lights, signs, utility poles and coastal bushes.

**Prefabs** under `Built-in > Prefabs` are small ready-made scenes: *Bus stop*,
*Forest camp*, *Hunting post*, *Road checkpoint*, *Military outpost* and
*Transformer station*.

**Biome rule sets for surface painting.** Five presets supply biome-specific
surface rules that adapt themselves to the layers a project already has and
offer to add any vanilla layer that is missing:

- *Chernarus / Central Europe*
- *Livonia / Summer*
- *Sakhal / Winter & Volcanic*
- *Desert / Steppe*
- *Alpine*

Six **forest presets** are also new. Cultivated and damaged woodland is covered
by *Orchard*, *Summer orchard* and *Windthrow / Clear-cut*; the colder and burnt
cases are *Tundra / Mountain pine*, *Winter tundra* and *Dead / Burned forest*.

## 5. Terrain stamps, terrain shapes and experimental resolution

**Terrain stamps** gain six entries: *Pond basin*, *Levee / Dyke*, *Cliff*,
*Trench*, *Bomb crater field* and *Plateau / Mesa*.

The **Terrain** generator gains four **terrain shapes**: *Fjords*, *Karst*
(sinkholes), *Volcanic island* (a caldera) and *Sand desert* (an erg).

**Experimental heightmap resizing** lives at the bottom of the **Sculpt** tab
and stays hidden until **Edit > Settings > General > Show experimental
features** is switched on. It can resample the heightmap to **512**, **1024**,
**2048** or **4096**, with bicubic or linear interpolation, without changing
the map's size in metres. Terrain holes are remapped and terrain modifiers are
applied again.

The release note carries one warning about this operation: **it discards the
undo history**. Copy the project before trying a new resolution.

## 6. Project compatibility

According to the release note, project files are compatible in both directions.
A project last saved by **0.4.4** or an older build opens in **0.5.0**. A
project saved by **0.5.0** also opens in **0.4.4**, because generators and
terrain shapes introduced in 0.5.0 are kept in the `extra_generators` field,
which the older build ignores instead of refusing the file. This Pack did not
open a project in either build to confirm the round trip.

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
