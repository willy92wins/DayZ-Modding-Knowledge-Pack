---
name: dayz-uv-clean-atlas
description: 'Generate clean, human-readable UV atlases (livery-template style — few large semantic islands, zero overlap, moderate stretch) for hard-surface game meshes via a validated Blender-headless pipeline, and audit any UV set with exact SAT overlap + island/density metrics. Use whenever the user wants to unwrap or re-unwrap a vehicle/prop/weapon body for texturing — "generar UVs", "unwrap", "UV wrapping", "atlas legible", "las UVs salen con mil islas", "islas que se pisan", "textura estirada", "plantilla de livery", "UVs limpias", "preparar el modelo para texturizar", auditing UVs ("auditar UVs", "cuántas islas", "hay solape") — and for any rip-to-DayZ or LFQuad-style vehicle import needing UVs. Also covers the PartUV (AI) alternative — when the user asks about AI UV unwrapping, PartUV, PartField, or "IA para UVs", consult this skill''s pilot verdict BEFORE recommending any AI tool.'
---

# dayz-uv-clean-atlas — legible UV atlases for hard-surface game meshes

Turn a hard-surface mesh (vehicle body, prop, weapon furniture) into a UV atlas a
human can read like a livery template: each island is a recognizable panel, nothing
overlaps, texel density is uniform, and moderate stretch is accepted as the price of
legibility. Validated 2026-07-16 on the LFQuad Banshee body — both a clean 10.5k-quad
retopo (54 islands / 30 panels, straightened outlines, exact-zero overlap) and a raw
36.9k-tri decimated rip (65 islands, straightening auto-rolled-back, exact-zero
overlap), where 16 previous methods had produced 500–2000 islands.

**Re-unwrapping a model that already ships, or an atlas that must serve more than one
visual LOD, is a different job** — the constraint is "UV and nothing else", the LOD
chain and the material assignment are fixed, and the advice below about few large
islands stops being available. Read `references/multi-lod-shared-atlas.md` first: it
carries the measured seam trade-off, why a LOD transfer cannot work below a granularity
ratio, the shared-sheet layout that replaces it, and how to align and judge the bake.

**Paint organic (statue / coat / one-shell character, 2026-09-02):** do **not** run the view-chart + SLIM command below. Photograph (G12). Read `references/g12-paint-photograph.md` first.

## The quality gate (what "done" looks like)

Judge the atlas against these criteria, in priority order. The reference bar is a
professional game livery template (whole car side = ONE island, roof, hood, doors).

1. **Islands = semantic panels.** ~15–45 meaningful islands for a full vehicle body.
   A human must identify each island ("that's the left fender") without a legend.
2. **No detected inter-face overlap with complete coverage.** Monte-Carlo overlap has a noise floor (~0.06–0.15%);
   require SAT **0 pairs**, **excluded=0** and nonempty evaluated coverage
   (`scripts/sat_gate.py`). Never infer it from MC numbers or a numeric-only pair count.
   **The result is bounded by distinct faces, area and projection tolerances - see 2b.**
3. **Moderate stretch is acceptable.** Uniform texel density (p05/p95 within roughly
   0.8–1.5 of median) beats zero distortion. Chasing zero distortion is exactly what
   fragments atlases into confetti — that trade is the root failure this skill fixes.
4. **Organized layout.** Panels axis-aligned in rows, long strips grouped vertically
   at one side, micro-specks clustered in a corner. `pack_islands` optimizes area,
   not legibility — do not use it for the final pack.
5. **The final judge is the user.** Render the layout and show it; "un humano lee el
   atlas" is the acceptance test. Expect 1–2 feedback rounds.

### 2b. A SAT=0 is bounded by what entered the test (measured 2026-08-27, LFQuad material groups)

**LL-371** — Any gate that filters part of its input must publish total / evaluated / filtered in verdict; non-zero filtered bounds PASS to what entered. SAT=0 is not atlas-done if collapsed faces were skipped.

`scripts/sat_gate.py` admits fan triangles with UV area `> 1e-14`; smaller, collapsed or
other filtered triangles do not enter pair testing. Previously an unwrap that collapsed faces to
zero UV area could read clean; the report now exposes total/evaluated/excluded fan triangles
and incomplete coverage. These are triangle counts, not collapsed face counts.

Measured on the LFQuad material groups: a chrome group was shipped as "done, zero overlap
proven by exact SAT, 17 islands, 14140 px/m" while **31.0% of its faces were collapsed**; the
chassis read "96 islands, 1964 px/m" with **78.0%** collapsed and its px/m averaged over the
surviving 22%. Re-solved honestly, that same chassis gives 1198 islands and **755 px/m** - the
true number is 2.6x worse than the one reported as a win.

**Do this**: report `collapsed / total` next to the SAT pair count, and treat any non-zero
collapse as FAIL, not a footnote. Two cheap tells that it is happening:

- criteria 1 and 3 move the WRONG way - island count DROPS and texel density RISES as the
  defect grows, because both are computed over the survivors only. A gate metric that improves
  while the mesh degrades is the signature.
- a `mirrored%` that is neither 0 nor 100 may be collapse, not mixed handedness. DayZ's
  `uv_audit.py` (`:280-283`) excludes degenerate triangles from the `mirrored` numerator but
  not from its denominator, so a uniformly mirrored mesh with 31% collapsed reports 69%. Check
  whether `non-degenerate` and `mirrored` are the same integer before calling it a chirality
  defect - on three LFQuad groups they matched exactly.

## Preconditions

- Blender 4.3+ headless (`MINIMUM_STRETCH`/SLIM unwrap method required; verified in 5.1).
- Mesh health first: run mesh sanity (weld/degenerate checks) BEFORE unwrapping —
  duplicate verts read as open boundaries and zero-area faces crash naive code
  (every script here guards zero-length normals, but garbage in = specks out).
  For DayZ work the LFQuad tools apply: `mesh_health.py` / `mesh_sanitize.py`
  (adaptive weld ladder) in `LFQuad_dev\tools\`.
- Decimated rips CAN be unwrapped directly with this pipeline (validated), but if the
  mesh has 3D micro-detail on curved surfaces (tire lugs), retopo-then-bake is still
  the better product path — and any retopo/decimation destined for visuals is
  **user-gated**: ask before applying to production.

## The pipeline (one command)

```
blender -b <in.blend> -P scripts/uv_clean_atlas.py -- <out.blend> <out_dir> <tag> \
        <min_faces> <object_name>
# validated: min_faces=30 (10k mesh) / 60 (37k mesh)
```

Stages, and why each exists:

1. **Artist-style charts — per-shell dominant-view clustering** (`uv_view_charts.py`).
   For each connected shell (physical piece), k-means-cluster face normals (k=1–3 by
   normal spread) and cap the result to ≤k charts per shell: only the largest
   component of each cluster is a core; every other patch merges into its
   longest-boundary neighbor. This reproduces how an artist unwraps a body panel —
   one island per "view side" of each piece (fender top, its underside), swallowing
   stretch on wrap edges. Helicoid shells (springs: clustering shatters them) fall
   back to normal-cone region growing at 100°, which unrolls them as strips.
2. **Dust merge.** Charts under `min_faces` merge into the neighbor sharing the
   longest boundary. Kills confetti at the source. Isolated micro-shells with no
   neighbor survive — they become "specks" and are handled by the packer.
3. **SLIM unwrap + fold guard, ONE round.** Unwrap all with `MINIMUM_STRETCH`.
   Detect folded charts two ways — per-TRIANGLE winding mix >5% (bowtie quads hide
   when signed areas are summed per face) and per-chart MC self-overlap >3%
   (a >360° wrap keeps consistent winding while overlapping; winding checks alone
   miss it). Fix by normal-sign bisection (a wrapped cylinder becomes two half
   shells); centroid-PCA median split as fallback. **Never iterate the guard**: a
   second pass chases 1–2% cosmetic folds and cascades island count (measured
   32→84; same cascade documented in the July 2026 LFQuad spike).
4. **SAT finisher, ONE round.** Exact SAT tri-tri over the whole layer; offender
   faces (in practice mm²-scale crease slivers) get all edges seamed → isolated as
   invisible speck islands → global re-unwrap (plain SLIM flags — see traps).
5. **Boundary straightening, panels only, solver-free** (`uv_straighten.py`).
   Walk each panel island's boundary loops with the bmesh radial walk, smooth them
   with Taubin lambda/mu (shrink-free), cap each corner's displacement at 0.35× the
   local boundary spacing (thin hole-rims invert past that), and diffuse the
   displacement a few rings into the interior. No pins, no re-solve, no repack —
   displacement is bounded so it cannot explode the layout. Strips and thin islands
   are skipped (smoothing their two rails independently bowties them). Residual
   offender faces (≤ ~40) are excised as micro-specks; a larger offender set means
   the mesh doesn't tolerate straightening and the stage AUTO-ROLLS-BACK (measured:
   active on the LFQuad retopo, rolled back on the raw rip — both end SAT=0).
6. **Semantic shelf pack** (`uv_shelf_pack.py`). PCA-rotate every island so its major
   axis is horizontal; shelf-pack panels in rows biggest-first; rotate strips
   (aspect>6: springs, rails, trims) vertical, downscale them to the panel-field
   height (strips are near-invisible parts — they pay the texel cost so panels keep
   theirs) and group them right; specks go to a corner grid. Shelf width is iterated
   dry-run until the block is roughly square. Do NOT "improve" this with
   `pack_islands` — it will shuffle rotations and destroy legibility.
7. **Metrics + verdict.** The script prints islands / MC overlap / density spread and
   the SAT verdict, and renders `<tag>_uvlayout.png` + `<tag>_uvgrid.png`. Read the
   layout PNG yourself before showing the user (R1: verify artifacts).

### Reading the output

```
SHELLS: 13                          # connected components = island floor
CHARTS_VIEW: 41                     # after per-shell view clustering
CHARTS_AFTER_DUST: 34
FOLD_GUARD: bisecting 1 charts ...  # >2-3 charts here = mesh very wrap-prone
SAT_PRE_FINISH: pairs=3 faces=6     # mm2-slivers, expected small
STRAIGHTEN: loops=17 corners=1072   # panels whose outlines were smoothed
EXCISE: 9 residual offender faces   # or STRAIGHTEN_ROLLBACK_EARLY on hostile meshes
SHELF_PACK: islands=54 panels=30 strips=9 specks=15
SAT_VERDICT: pairs=0 total=N evaluated=N excluded=0 ... (no inter-face overlap at configured tolerances) # N is an illustrative placeholder for the fan-triangle count
METRICS[...] islands=54 overlap=0.09% density_p05/p50/p95=0.85/1.00/1.20
```

- `overlap` (MC) at 0.0–0.15% is an indicator only; report SAT pair count, nonempty coverage, excluded=0, and distinct-face/tolerance scope.
- `STRAIGHTEN_ROLLBACK*` lines are the safety valves working, not failures: the
  mesh keeps the (already validated) un-straightened layout.
- `islands` far above `3× SHELLS` → `min_faces` too small, or mesh health junk.

### Iteration knobs (change ONE per rebuild)

| Symptom | Knob |
|---|---|
| Tiny junk islands everywhere | mesh health pass first; `min_faces` up |
| A physical piece split oddly | its normal spread sits near a k threshold — check `_spread` cutoffs (70°/125°) in `uv_view_charts.py` |
| Springs/rails fragmented | `frag_limit`/cone fallback in `uv_view_charts.py` |
| Outlines still wobbly | straightening rolled back (see log); that mesh needs retopo or manual seams for crisp profiles |

## Auditing an existing UV set

- `scripts/sat_gate.py` — inter-face overlap, coverage status and offender face diagnostics; check status as well as numeric pairs/exit code:
  `blender -b <file.blend> --python-exit-code 1 -P sat_gate.py -- <object_name>`
- `scripts/uv_metrics.py` — import and call `score_and_render(obj, out_dir, tag)`
  for islands / MC overlap / density + layout render (headless-safe rasterizer).
- For DayZ `.p3d` files audit with `LFQuad_dev\tools\uv_audit.py` instead (works on
  assembled p3d LODs, knows about proxies and full-frame faces).

## Handing off to texturing / DayZ

- The out blend keeps the original mesh + new active UV layer. Export or feed py3d
  from there. DayZ note: binarization quantizes UVs to int16 over the LOD's min/max —
  one face with huge tiling degrades the whole LOD; this pipeline keeps everything in
  [0,1] so it is safe.
- Texel density reference: the LFQuad wheels, the closest shipped-and-accepted yardstick,
  measure UV density 0,1307-0,1438 on a `_co` that decodes at **1024^2** — i.e.
  **134-147 px/m** in game (re-measured 2026-09-01 by decoding the shipped `.paa`; the
  ~292 px/m this line used to quote is that same density read against a 2048 texture the
  asset does not use). Props ~512 px/m, first-person weapons ~1024 px/m.
  Measure both halves when you derive a floor — the density from the model and the
  texture side from the file — so nothing enters as a constant.

## AI alternative — PartUV (piloted, measured; read before recommending any "UV AI")

Verdict 2026-07-16 (RTX 3090, WSL2): PartUV works locally and is the only real
code+weights UV AI, but on vehicle content it LOST to this pipeline on the primary
criterion: 162 islands (t=1.25) / 127 (t=2.0) vs our 43 on the same retopo mesh, and
232 vs our 63 on the same rip — it charts per PartField part with no dust control, so
helicoids/junk shells explode into speck storms. Density spread was comparable; its
GPU cost is fine (~4 s inference @10–37k tris). Use it only when semantic part
separation matters more than island count, or as a chart-source experiment feeding
stages 4–7. Setup quirks, exact numbers and rerun commands: `references/partuv-pilot.md`.

The wider 2026 tool survey (Ministry of Flat, RizomUV, xatlas, Nuvo/SeamGPT etc. and
why each was descartado or shortlisted): `references/tool-research.md`.

## Known traps (all bitten during development)

- `bpy.ops.uv.smart_project` headless ignores face selection and unwraps EVERYTHING.
  This pipeline never uses it; if you script around it, don't rely on selection.
- Never dedupe bmesh loop-UV wrappers by `id()` — wrappers are transient and ids
  recycle, silently skipping loops. Each loop owns its UV; visit each loop once.
  Same for `loop.index`: not guaranteed initialized — key corners by
  `(face.index, vert.index)`.
- Zero-length face normals exist in real meshes; guard every `Vector.angle()`.
- MC overlap has a noise floor; SAT=0 only supports no detected inter-face overlap at the configured tolerances and complete, nonempty coverage.
- One guard round only — fold-guard iteration cascades island count (32→84 measured).
- Boundary smoothing: pure closed-curve Laplacian is curve-shortening flow — it
  collapses boundaries into the island (measured 605k SAT pairs). Use Taubin
  lambda/mu AND cap per-corner displacement by local boundary spacing.
- Pinned SLIM re-solve is a trap chain: `no_flip` defaults to False and 10 default
  iterations don't converge against pins (1302 folded pairs measured), and with
  pins the auto-pack drops UNPINNED islands on top of pinned ones — phantom
  cross-island SAT counts before packing. The shipped pipeline avoids pins
  entirely (local diffusion instead); don't reintroduce them casually.
- `no_flip=True` on a full re-unwrap makes wrap-prone charts spiral-overlap
  instead of flipping (133 residual pairs measured on the rip) — flips are the
  fold guard's signal; don't suppress them globally.
- Judge overlap ONLY on the final packed layout, and prefer rollback over mass
  excision: >~40 offender faces post-straighten means the stage hurt the mesh.
- Windows→WSL scripts: strip CRLF (`tr -d '\r'`) before `bash`; never inline-escape
  quoted python through PowerShell→bash — write a script file.
- OneDrive: don't Write/Edit `.py` in the OneDrive tree (null-byte/truncation risk);
  work in a scratchpad and copy results in with a size check.
- The fold guard's detector must be the gate's instrument. A Monte-Carlo estimate over a
  percentage threshold can never clear an exact zero-tolerance gate: whatever sits below the
  threshold survives every round, forever. Measured 2026-08-27 with exact per-island SAT as the
  detector instead: engine 31481 -> 0 pairs, chassis 5839 -> 0.
- "One guard round only" (above) is a COST rule, not a correctness rule. It bounds island
  growth and it is right whenever one round already leaves the exact gate at zero. When it does
  not, iterate until the gate is clean and pay the islands - measured 200->244, 546->1375, over
  3-7 rounds, with texel density essentially unchanged. A mesh that still folds is not
  shippable no matter how few islands it has. Pair counts are not monotone across rounds
  (4 -> 2 -> 7 -> 10 -> 0 measured); do not stop on the first increase.
- Sparse seams make SLIM fail silently. With a tree-cotree cut graph (133 seam edges for 42
  shells over 45k tris) `MINIMUM_STRETCH` returned **78.3% of triangles collapsed straight out
  of the unwrap**, median per-triangle UV extent exactly zero, and no warning. `ANGLE_BASED` on
  the same seams left 15.8% collapsed and squeezed the whole layout into u in [0, 0.048] - 18
  px/m. On another group both solvers returned an **all-NaN UV layer** (109086 NaN = 6 per
  triangle x 18181): NaN fails an `area > eps` test, so every triangle got filtered out and the
  downstream gate died in `min()` on an empty list. An `except TypeError` around
  `bpy.ops.uv.unwrap` only catches a Blender that does not know the enum - check the returned
  layer for NaN and for collapse instead.
- `smart_project` stays unusable for partial selections (first trap above), but as a
  whole-mesh seam generator it is the honest fallback when the topological cut collapses: on
  four LFQuad groups it gave 0.0% collapsed and SAT 0 where the tree-cotree route gave
  3.6-78.0% collapsed. Follow it with `seams_from_islands` so a later re-unwrap keeps the same
  cuts. The price is island count (17 -> 214, 96 -> 1198); section 2b is why that price is the
  correct one.


## Preceptos 2026-08-27 + noche 2026-09-01 — two tracks, do not mix

Guillermo 2026-09-01: the live session (LFQuad_dev\\noche_20260901\\unwrap_blender.py) added rules on top of this skill. Mixing Track B into a paint mesh is how you get hundreds of islands and a layout nobody can paint.

### Track A — paint atlas (DEFAULT for body, statue, prop, anything a human paints in Modddif)

**Organic / one-shell paint (statue, coat, character) — accepted 2026-09-02:** photograph, do **not** unwrap. Full recipe `references/g12-paint-photograph.md`. Engine `scripts/project_atlas.py` (copy of the Quad G12 projector; do not edit the Quad tree). The organic peel driver stays live-only under SKILL_SOURCE; it is not published here (machine-specific statue paths).

- n+ / n− = two alzados (skin / lining), never stacked. L/R stay in the **same** frame if the bbox crosses X mid; tiny U nudge for midline SAT, never extra frames.
- One global scale `a`. Peel overlapping **pieces** (legs = floor-reaching CC below the hem; limbs = front occluder in the photo) and rigid-translate them in that alzado until the ghost is gone. SAT = 0. Tube-thickness leftover ~0.03 was accepted.
- Do **not** run `uv_view_charts.py` + SLIM on this class. Statue 2026-09-01: 25 charts, dust-merge 5 density 0.00–3.95; k=6 / Voronoi deformed; Track B 215 islands rejected.

**Hard-surface vehicle panels (original Track A):** charts = view sides of each 3D shell (`uv_view_charts.py`). One island per camera-view of each physical piece, swallowing stretch on wrap edges.

- Island floor = SHELLS. Target ~1–3 charts per shell. islands >> 3× SHELLS means you used the wrong track.
- Vehicle body: ~15–45 islands (livery template).
- SAT pairs = 0 **and** collapsed = 0. SAT=0 with collapse is a fake pass (section 2b).
- Final pack = shelf pack. pack_islands optimizes area, not legibility — not the final pack on vehicle Track A.
- The user reading the atlas is the acceptance test.

### Track B — smart_project fallback (ONLY when SLIM / tree-cotree COLLAPSES faces)

- Validated 2026-08-27 (grupos_uv_20260827\\v2_ruta_angulo): G13 topological unwrap collapsed chrome 31% / chassis 78% with too-sparse tree-cotree seams. smart_project (66°) → seams_from_islands → SAT-exact fold loop → pack CONCAVE closed those groups at collapsed=0, SAT=0.
- Price: more islands (17→214, 96→1198). That price is correct versus fake-few islands that were collapsed faces.
- **Do not use Track B as the paint-atlas recipe.**

### Added 2026-09-01 in 
oche_20260901\\unwrap_blender.py

- Default SEAM_MODE=matonly (material-boundary seams only, no smart_project). Reason measured that night: 66° smart_project on the body produced **8711 islands vs 495 3D shells (17× overcut)**, occupancy 18%, 530 px/m — below G5 floor **755 px/m @4096**.
- Material boundaries are seams so no island contains two materials (G4). Mixed islands make per-material gates meaningless.
- LOD1 does not unwrap. UV is transferred from LOD0 by nearest surface, **one material at a time**, BVH built only from that material's LOD0 faces.
- Packer margin in **texels** (4 of 4096 = 0.000977), not a fixed UV 0.003: at 7760 islands, 0.003 threw away 90% of the sheet (occupancy 5.7% → 19.9% at 4 texels).
- Fold-loop detector must be **exact SAT**, not Monte-Carlo %. Same trap as below.
- smart_project headless still unwraps EVERYTHING; only acceptable as whole-mesh Track B.

### RETRACTION 2026-09-02 — three of the lines above were measured and are false

The subsection above was written from that session's mid-flight state, before the
measurements that closed it. Its text is kept because it records why the hypothesis
looked right; **do not follow it**. What the same night measured afterwards:

- **`SEAM_MODE=matonly` is not a default, it destroys the mesh.** Material-boundary
  seams alone gave 695 islands with a median of 19 faces — near the 495-shell floor,
  exactly as hoped — and **100,0% of triangles collapsed to zero UV area**. The probe
  that recommended it measured island count and NaN and not collapse, so over the
  survivors it reported 1.308 px/m and 76% occupancy, better numbers than the correct
  run's. `smart_project` remains the only seam family on this mesh with 0,0% collapse.
  Full table of five strategies in `references/multi-lod-shared-atlas.md` §3.
- **"LOD1 does not unwrap, UV is transferred from LOD0" does not work here.** Three
  transfer strategies were measured; the best left **4.647 overlapping pairs and 167
  collapsed faces**, and the one whose density came out right (ratio 0,97) still left
  8.409 pairs. The cause is arithmetic and no care in the transfer fixes it: LOD0's
  islands have a median of 2 faces while a LOD1 face is 2,5x the area of a LOD0 face.
  Each LOD is unwrapped on its own and both are packed into disjoint regions of one
  sheet — §2 and §4 of the same reference.
- **The 755 px/m @4096 floor was miscalibrated.** It came from two earlier atlases
  that each covered a *subset* of the same body, and packing less surface into the
  same sheet buys density for free. Against it a whole-body atlas failed while being
  denser than anything the mod ships. Re-derived from shipped work: the LFQuad wheel
  `_co` is 1024^2 at density 0,1307-0,1438, i.e. **134-147 px/m**. §7.

What the corrected recipe delivered on the same model: both visual LODs at **0,00%
collapsed and 0 SAT pairs**, 0 cross-LOD pairs, a 75/25 sheet split, 349 and 204 px/m.

### Decision

| Mesh | Track |
|---|---|
| Paint organic / statue / coat / one-shell character | **A-photo** G12 photograph (`references/g12-paint-photograph.md`) |
| Paint vehicle panels / livery | **A** view charts |
| Group that Track A or SLIM collapses (zero UV area, NaN layer) | **B** smart_project + SAT fold loop |
| Vehicle with materials + LODs | A or B **plus** noche additions (mat seams, LOD1 transfer, texel margin, G5) |

Statue 2026-09-01 (1 shell, Quadriflow 5.7k): Track B at 80° gave SAT=0 / 215 islands / 65.7% occupancy. User rejected it: not minimize, not by views. `uv_view_charts` also failed (25 charts, density). **Shipped 2026-09-02:** G12 photograph + peel (`g12_arm`, 15 islands, SAT=0, autosolape 0.033). User: mejor, guardar receta. Modddif next.


## Undistorted (HARD gate, restated 2026-09-01)

Guillermo: few islands + by views does NOT license wrap-stretch. Density p05/p95 must stay within ~0.8-1.5 of median. A 1-shell statue that view-clusters to 25 charts and then dust-merges to 5 (p05=0.00, p95=3.95) is a FAIL even though island count looks like a livery.

Do not dust-merge a view chart into its neighbor if that merge would make the island wrap past the density gate. Keep the extra view island. Minimize islands against Track B hundreds, not against this gate.

## On Linux

Everything above is the Windows workflow and stays valid there. On Linux, the Proton setup, the measured tool matrix and the pitfalls are in [`_shared/linux-proton.md`](../_shared/linux-proton.md); this section only says what changes for this skill.

- The WSL2 steps are Linux already: run them natively and skip the Windows → WSL plumbing (CRLF stripping, PowerShell → bash quoting). Headless Blender is `blender -b <file.blend> --python <script> -- <args>`. `project_atlas.py`'s PNG step (`render_atlas_pngs`) calls `powershell.exe` with `draw_atlas_fallback.ps1`, a script that is not shipped in this pack on any OS; on Linux skip that step or draw the atlas PNGs with PIL.
