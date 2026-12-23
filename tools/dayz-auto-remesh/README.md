# dayz-auto-remesh

A headless driver and gate for organic remeshing. It takes a high-poly AI mesh
(GLB), runs either the **Smart Remesh** Blender add-on or the clean-room
**open backend** (Instant Meshes), optionally bakes the original onto the
result, exports a new GLB, and measures the result so a later step can accept
or reject it without a human opening Blender.

This tool is original MIT code. It calls the add-on only through its public
Blender operators; it does not embed, patch, vendor or redistribute the
add-on or its dependencies. The open backend is written from scratch against
the public Instant Meshes command line and Blender's public API; it contains no
code from the add-on.

## Position in the pipeline

```text
Hunyuan / Tripo high-poly GLB
        |
        v
dayz-auto-remesh          <-- this tool: measured auto-retopo
        |
        v
dayz-uv-clean-atlas (SAT = 0)
        |
        v
normal / colour bake high -> low
        |
        v
dayz-model-pipeline
```

The output of this tool is still a retopo candidate. It must pass
`dayz-uv-clean-atlas` and the mandatory cleanup described in
`skills/dayz-ai-3d-to-dayz` before it is treated as game-ready. Auto-retopo is
not a substitute for the manifold + UV + bake gates.

## Requirements

- Blender **4.2 or newer**, invoked headless (`-b`).
- **Smart Remesh 3.0.7** installed as a Blender extension into a disposable
  user profile, for `--backend smartremesh` only. Install it separately and
  point `--profile-dir` at that profile; the tool sets
  `BLENDER_USER_RESOURCES` and drops inherited `BLENDER_USER_*` overrides, only
  in the child process.
- For `--backend open`, the public **Instant Meshes** executable, fetched with
  `fetch-engine` (not redistributed here); no Blender add-on is needed.
- The add-on ships its own **Instant Meshes** binary. Nothing else is
  redistributed here.
- Python 3.9+ for the runner. The in-Blender driver uses Blender's bundled
  `numpy`, `bmesh` and `mathutils`.

## Install

```bash
python -m pip install -e tools/dayz-auto-remesh
```

## Usage

```bash
python -m dayz_auto_remesh run \
  --blender /path/to/blender \
  --input model.glb \
  --out-dir out \
  --target-faces 5000 \
  --backend smartremesh \
  --sr-mode AUTO \
  --profile-dir /path/to/disposable-profile \
  --timeout 900
```

```bash
python -m dayz_auto_remesh gate \
  --result out/result.json \
  --max-tris 12000 \
  --max-p95 0.5 \
  --max-pieces 1
```

`run` writes `out/job.json`, `out/result.json`, `out/result.glb`,
`out/blender.log` and, when baking, `out/bake_<image>.png`. The job document
carries every parameter, so paths with spaces/quotes do not go through a shell
command line.

`gate` reads the result and prints a JSON verdict. Neither subcommand needs
Blender for argument handling or for the gate.

### Exit codes

| Code | Meaning |
| ---: | --- |
| 0 | OK / gate PASS |
| 1 | gate FAIL |
| 2 | invalid arguments, input, or `result.json` |
| 3 | timeout (own process tree killed) |
| 4 | driver or Blender failure |
| 5 | add-on missing/unexpected version, or open engine missing/bad hash |

A timeout always leaves `result.json` with `"status": "timeout"`.

## What the driver does

1. Enables `bl_ext.user_default.smart_remesh` and verifies the version through
   `addon_utils`/`bl_info`, falling back to the extension manifest. A different
   detected version exits 5; an undetectable version is recorded as
   `addon_version_unverified` and the run continues.
2. Imports the GLB, joins all meshes into one object and applies transforms.
3. Sets `scene.quadremesh` to `backend`, `mode = FACES`, `target_faces`,
   `replace = False`, selects only the source and runs
   `mesh.quadremesh_run('EXEC_DEFAULT')` synchronously.
4. If `--bake-size` is non-zero, sets `scene.quadremesh_lines.bake_size`,
   `bake_gpu = False`, `bake_pbr = False` and runs
   `mesh.quadremesh_bake_from_original('EXEC_DEFAULT')`. If the original has
   no material, a neutral placeholder is assigned and noted in
   `result.json` as `bake_note`.
5. Measures topology, connected pieces, symmetric distance and UV islands on the
   Blender mesh, then saves baked images and exports `result.glb`.
6. Writes `result.json` (schema `dayz-auto-remesh-result-v1`) with versions,
   parameters, operator seconds, `topo`, `geo`, `uv` and files. Any exception
   becomes `"status": "error"` with a traceback and exit 4. The result document
   is written atomically (temp file in the same directory, then `os.replace`).

### Result semantics

`topo`, `geo` and `uv` are measured on the Blender mesh **before** export. The
glTF exporter splits vertices per UV/normal seam, so the exported `result.glb`
can carry more vertices (and more connected components by index) than those
measurements; `export.note` repeats this caveat inside `result.json`:

> glTF export splits vertices per UV/normal seam; weld by position before
> reconnecting; topology metrics above were measured on the Blender mesh before
> export

A timeout result also records `blender_pid`, the process the runner launched.

The manifest is at
`schemas/dayz-auto-remesh-result-v1.schema.json`.

## Measured numbers

One asset, one session, measured 2026-11-28: a Hunyuan-generated revolver
shape (organic, 335,182 tris, no UV, bbox diagonal 2.283 units), Blender 5.1.1
headless, distances
sampled symmetrically at 30k points each way and expressed as a percentage of
the high-poly bounding-box diagonal. These are measurements, **not** a
guarantee for other assets.

| Variant | tris | faces | quad % | non-manifold e/v | pieces | mean % | p95 % | max % | UV | op time |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|---:|
| hy3d_retopo baseline | 15,472 | 8,275 | 87.0\* | 0/0 | 1 | 0.136 | 0.935 | 3.75 | 64 islands, 1.02 % overlap | - |
| SR organic AUTO 5k | 9,996 | 4,998 | 100 | 0/0 | 1 | **0.068** | **0.33** | 2.85 | none (input had none) | 6 s |
| SR organic AUTO 2k | 4,096 | 2,048 | 100 | 0/2 | 1 | 0.155 | 0.88 | 3.74 | none | 12 min (Instant Meshes hang, killed) |
| SR AUTO 5k + bake 1024 CPU | 9,996 | 4,998 | 100 | 0/0 | 1 | 0.068 | 0.33 | 2.85 | 268 islands, 0 % raster overlap at 1024 px (approximate: a triangulated square counts about 0.1 % on its shared diagonal), 47.6 % coverage, in 0-1 | 9.5 s + bake 9.8 s |

\* The baseline and Quadriflow control are glTF triangle soups; their quad
percentage was reconstructed by weld + join to quads, so it is not directly
comparable to the add-on's native quad output.

Reading the table: AUTO 5k is the useful default for this asset; AUTO 2k both
lost accuracy and exposed the Instant Meshes hang described below. The bake
produces a packed UV set in 0-1 at 47.6 % coverage with no raster overlap at
1024 px (approximate: the shared diagonal of a triangulated square counts about
0.1 % overlap; this is a raster measurement, not a proof of geometric
non-overlap).
Re-run through this tool (dayz-auto-remesh run, AUTO, 5,000 faces, real add-on 3.0.7, Blender 5.1.1): 9,996 tris, p95 0.332 %, 1 piece, manifold, gate PASS, 6.5 s operator time; with --bake-size 1024 the bake took 7.3 s.

## Known failure modes and what not to use

- **Instant Meshes hangs at low targets.** It can deadlock at 0 % CPU with
  goals of about 2,000 faces or fewer; the add-on's own timeout is 1800 s. This
  runner therefore always enforces `--timeout` and kills only its own process
  tree. Use 5k-scale targets on this generation of the add-on, or expect a
  timeout. The hang is non-deterministic: on 2026-11-28 the same revolver at 2,000 faces finished in 2.9 s through this tool, while a UV sphere at 500 and at 1,500 faces timed out (exit 3) in one run and at 1,000-1,500 finished in another. Always gate on the exit code.
- **Do not use the hardsurface / panel path** (`quadremesh_panels_build`). It
  is a panel rebuild, not a decimator: on the organic test blob it kept
  258k-288k tris.
- **Do not use `quadremesh_drop_useless` as a cleanup step here.** On the
  5k result it removed 56 faces and did not improve the gate.
- **Do not use `backend = STABLE` / MANUAL** as the default. On the test asset
  it produced 221 connected pieces (a non-manifold edge per cut), which fails
  the pieces gate.
- **Native Quadriflow is not a fallback for this input.** `quadriflow_remesh`
  returns CANCELLED on the non-manifold AI high-poly even after weld, largest
  piece and normals fixes.
- The runner never kills unrelated processes. On Windows it contains the child
  in a kill-on-close Job Object created before launch and assigned to a
  `CREATE_SUSPENDED` process before it resumes (`taskkill /T` is a best-effort fallback only if the job
  cannot be created, and may miss a descendant that has left the tree); on POSIX it signals the child's own session with
  `killpg`, including after the group leader has exited. containment: Job
  Object created before launch and assigned to a suspended process on Windows;
  process group on POSIX.

## Open backend (no paid add-on)

`--backend open` is a clean-room alternative for users who do not have the
GPL Smart Remesh add-on. It was written from scratch against the public
Instant Meshes command line and Blender's public `bpy`/`bmesh` API; it does not
use, copy or reconstruct any add-on code.

The engine binary is not shipped here. `fetch-engine` downloads it from the
pinned URL, checks the ZIP's SHA-256 **before** opening it, extracts only the
expected member (no absolute paths, no `..`) and writes `engine.json` next to
the binary. The binary is never executed by the fetch step.

```bash
python -m dayz_auto_remesh fetch-engine
```

```bash
python -m dayz_auto_remesh run \
  --blender /path/to/blender \
  --input model.glb \
  --out-dir out-open \
  --target-faces 5000 \
  --backend open \
  --engine /path/to/Instant Meshes \
  --uv auto \
  --solid auto
```

Without `--engine`, the tool reads the per-user fetch cache
(`%LOCALAPPDATA%/dayz-auto-remesh/engine` on Windows,
`~/.cache/dayz-auto-remesh/engine` elsewhere). A manual `--engine` without
`--engine-sha256` is accepted and its measured hash is recorded with
`versions.engine.pinned = false`; the cache path is always verified against
`engine.json`, and a mismatch exits 5.

The open backend:

1. cleans the mesh (weld at `diagonal * 1e-5`, loose/degenerate removal, small
   hole fill) and voxel-remeshes only when the result is still non-manifold or
   split (`--solid auto`), unless forced or disabled;
2. calibrates the engine's `-f` argument because it is not the final face
   count (retry with `target * target / faces_out`, clamped to 0.25x-4x);
3. searches `--crease-candidates` (default `30,45,60`), scoring by
   `p95_sym_pct_diag` plus 5 per extra piece and 50 for any non-manifold edge;
4. runs one short process per attempt (`--engine-timeout`, default 120 s) and
   kills only that attempt's process tree on timeout
   (`--engine-budget`, default 600 s for the whole search);
5. handles UVs (`--uv auto|keep|new|none`) and bakes with Cycles CPU
   (`--bake-size`) exactly like the Smart Remesh path, reusing its metrics.

| | `smartremesh` | `open` |
|---|---|---|
| Engine | Smart Remesh 3.0.7 (GPL) + bundled Instant Meshes | user-downloaded Instant Meshes (BSD-3-Clause) |
| Add-on required | yes | no |
| Default face target accuracy | add-on controlled | calibrated per candidate |
| Triangles (revolver, target 5,000 faces) | 9,996 | 9,812 |
| p95 symmetric error (% of bbox diagonal) | 0.332 | 0.284 |
| Hausdorff max (% of bbox diagonal) | 2.85 | 3.60 |
| Quads / pieces / non-manifold edges | 100 % / 1 / 0 | 100 % / 1 / 0 |
| Typical run time | 5.6 s remesh + 7 s bake | 3.4 s bake; remesh search ~4 s plus 120 s per hung attempt |
| Timeout granularity | one Blender process (`--timeout`) | per engine attempt (`--engine-timeout`) |

Both columns were measured once, on the same Hunyuan revolver (335,182 tris,
Blender 5.1.1, Windows, bake 1024): one asset and one run each, so read them as
a smoke comparison, not a benchmark. The open run needed `--solid auto` (the
input had 2 pieces and 144 boundary edges; the clean-up welded 466 vertices,
filled 48 holes and voxel-remeshed to 83k tris first) and its search hit one
Instant Meshes hang (crease 45, killed at the 120 s attempt timeout, recorded in
`calibration.attempts`) before choosing crease 60. UV: `--uv auto` on an input
without UVs makes a new unwrap (104 islands, 43.6 % coverage, 0.02 % overlap),
which is not DayZ's atlas: run `uv-clean-atlas` afterwards, as with the add-on.

The calibration and clean-up ideas (correct the face argument from the measured
output, search the crease angle, repair before remeshing) are generic
techniques; the code was written without access to the add-on's source.

Use `smartremesh` when the add-on is installed and its measurable results are
the reference; use `open` when no paid add-on is available or the engine call
must be owned end to end.

Known open-backend failure modes:

- **Instant Meshes can hang at 0 % CPU**, especially on small targets. Each
  attempt has its own short timeout; the process tree of that attempt is
  killed and the attempt is recorded as `timeout` in `calibration.attempts`.
- **AI meshes are often non-manifold or split into pieces.** The prep step
  records before/after tris, non-manifold edges and components; `--solid auto`
  voxel-remeshes when cleanup was not enough. If every crease candidate still
  produces no mesh, the run exits 4 with `ENGINE_FAILED` and the complete
  attempt list in `result.json`.

Licensing of the pieces: this tool is MIT; Instant Meshes is BSD-3-Clause and
is downloaded by the user with a pinned SHA-256, never redistributed here;
Smart Remesh is GPL-3.0-or-later, optional, and not needed with
`--backend open`.

## Licensing

This tool is original code released under the repository's **MIT** license. It
contains no code from the add-on.

- **Smart Remesh 3.0.7** is `GPL-3.0-or-later` and is an external dependency. It
  is not redistributed, vendored or copied here; install it yourself.
- **Instant Meshes** is BSD-3-Clause and is distributed with the add-on, not
  with this repository. It is not redistributed here.

Nothing in this directory bundles a binary, a ZIP or an asset from either
project.
