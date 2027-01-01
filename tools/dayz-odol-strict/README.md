# dayz-odol-strict

A strict, read-only adapter for inspecting ODOL v53 to v56 anatomy.
It validates the container and complete parse around an external parser
backend and emits deterministic JSON suitable for parity checks. Its `lint`
command looks for mistakes that only show after Binarize.

This package does not write ODOL, convert ODOL to MLOD or accept partial
recovery as success.

## Why the backend is external

The compatible local backend is derived from `ScripyZz/BisDLL-Arma-3`, whose
pinned source revision does not publish a license or redistribution grant.
The MIT pack therefore contains no backend source. It contains only:

- this independently authored strict adapter;
- `backend/manifest-v1.json`, which pins the required external file closure;
- three user-authorized first-party binary fixtures and five cubes made for
  this pack.

The adapter verifies the manifest and every backend file by SHA-256 in the
parent process, launches an isolated subprocess, and verifies the same
identity again before the subprocess imports `odol_reader`.

## Install

```powershell
python -m pip install -e tools/dayz-odol-strict
```

Python 3.9 or newer is required. Before inspection, supply a local backend root
whose files exactly match `backend/manifest-v1.json`. The pinned manifest hash
is:

`a127058e91b4353b1d73fc295b3afef4cfa7089ee24033529b6079a983b5cdcc`

## Inspect

```powershell
$env:DAYZ_ODOL_BACKEND_ROOT = 'D:\external\odol-backend\scripts'
python -m dayz_odol_strict inspect model.p3d
python -m dayz_odol_strict inspect model.p3d --json anatomy.json
```

The explicit `--backend-root ROOT` option overrides the environment variable.
`--backend-manifest FILE` may select a manifest path, but its bytes must still
match the adapter's pinned manifest identity.

Success returns exit `0` and a `dayz-odol-strict-v1` document containing input
and sliced-payload hashes, container offset, version, declared resolutions,
backend identity and per-LOD boundaries/hashes/anatomy counts. A strict error
returns exit `2` with stable `code`, `message` and optional byte `offset`.

The backend pinned until 2027-01-01 did not read v56 and, for v54 and v55, could decode
tables of more than 16 KB wrongly (skin weights, normals, positions). The one pinned now
uses the standard LZO1X distance in every version.

## Lint

```powershell
python -m dayz_odol_strict lint model.p3d
python -m dayz_odol_strict lint mod.pbo --root P:\
python -m dayz_odol_strict lint folder --root D:\mod --root D:\dz --json report.json
```

[EXACT][CLAIM-ODOL-LINT-130] Checks a binarized model, every model of a PBO or a folder. It looks at the compiled file,
so it sees what Binarize lost without failing: in the control below Binarize exited 0 for
every broken model. It is not the script validator and does not replace a test in the game.

| Code | Severity | Meaning | Models of DayZ 1.30 with it, of 7,554 |
|---|---|---|---:|
| `LINT_LOD_UNREADABLE` | error | A LOD cannot be read. | 0 |
| `LINT_NON_FINITE_VERTEX` | error | A vertex position is NaN or infinite. | 0 |
| `LINT_BAD_SKIN_WEIGHTS` | error | A weight record is impossible. | 0 |
| `LINT_ANIMATION_NO_SOURCE` | error | The animation has no `source`. | 0 |
| `LINT_MISSING_FILE` | error | Only with `--root`: a texture, material, surface or proxy is in none of the folders, nor in the PBO being checked. | not measured |
| `LINT_EMPTY_MATERIAL` | warning | The material came out with the default values, as when Binarize does not find the `.rvmat`. | 135 |
| `LINT_DRIVE_PATH` | warning | A path carries a drive letter. | 11 |
| `LINT_ANIMATION_FILLER_AXIS` | warning | The axis has no length or is the filler one (origin, pointing to X). | 5 |
| `LINT_SOURCE_TEXTURE` | warning | A texture is still `.tga`, `.png` or similar. | 0 |
| `LINT_NOT_BINARIZED` | warning | The model is MLOD. | 0 |
| `LINT_ANIMATION_MOVES_NOTHING` | note | No vertex or proxy follows the animated bone; often a misspelled selection. | 88 |

Measured on 2027-01-01 over the installed game, 118 PBOs. A warning is a lead, not a
verdict: compare an empty material with the text of its `.rvmat`.

Control of the same day with `binarize.exe` of DayZ Tools 1.30: one sound cube gives no
finding, and its copies with a missing `.rvmat`, a `P:\` path, a misspelled bone selection,
a missing axis and no source each give their own. Two mistakes leave no trace to find:
an animation whose `selection` is not a bone disappears from the file, and an axis with a
single point turns into that point with the X direction. Binarize renames `.tga` to `.paa`
by itself, so `LINT_SOURCE_TEXTURE` was seen only in a mod, not in the control.

| Exit | Meaning |
|---:|---|
| `0` | No errors (there may be warnings and notes). |
| `1` | At least one error, or a model that cannot be read. |
| `2` | The input or the backend is invalid, or there is no `.p3d`. |

## Diff

```powershell
python -m dayz_odol_strict diff reference.json candidate.json
python -m dayz_odol_strict diff reference.json candidate.json --json diff.json
```

Diff validates both summaries and compares every anatomy field recursively.
Findings use deterministic JSON-pointer-like paths.

| Exit | Meaning |
|---:|---|
| `0` | Summaries are equal. |
| `1` | Both summaries are valid and differ. |
| `2` | A summary or command input is invalid. |

## Strict boundary

- Accepted direct or embedded payload versions: v53 to v56. v56 is what the
  1.30 game and DayZ Tools since 1.30.164.078 (2026-10-15) use.
- LOD count must be `1..64` before the external backend runs.
- A local census of 13,108 direct-signature v53-v55 files observed at most 15
  LODs; 64 is a conservative hostile-count guard, not a claim about the format
  maximum.
- More than one plausible supported embedded signature is ambiguous.
- Every declared interval must satisfy
  `0 <= declared_start < declared_end <= payload_size`.
- Actual and declared LOD ends must match exactly.
- LOD intervals must not overlap.
- Header fields, resolution count/order, anatomy fields and LOD count must
  agree between preflight and backend.
- Any backend `lod_errors`, missing LOD, incomplete field or partial result is
  a hard failure.

Recovery remains an explicit external workflow. A recovered or partially
converted model must not be represented as a strict inspection pass.

## Stable error codes

| Code | Meaning |
|---|---|
| `ODOL_SIGNATURE_MISSING` | No readable/plausible supported ODOL payload. |
| `ODOL_SIGNATURE_AMBIGUOUS` | Multiple plausible embedded payloads. |
| `ODOL_VERSION_UNSUPPORTED` | A direct ODOL header is not v53-v56. |
| `ODOL_HEADER_TRUNCATED` | Header or resolution table is incomplete. |
| `ODOL_LOD_COUNT_INVALID` | Signed LOD count is outside `1..64`. |
| `ODOL_BACKEND_MISSING` | Explicit root, manifest or pinned file is unavailable. |
| `ODOL_BACKEND_DRIFT` | Manifest identity, shape, path or file hash changed. |
| `ODOL_BACKEND_FAILURE` | Isolated worker did not return valid complete JSON. |
| `ODOL_PARTIAL_RESULT` | Backend/header/LOD anatomy is incomplete or inconsistent. |
| `ODOL_BOUNDARY_OOB` | A declared interval escapes the sliced payload. |
| `ODOL_BOUNDARY_INEXACT` | Actual LOD end differs from its declaration. |
| `ODOL_BOUNDARY_OVERLAP` | Declared LOD intervals overlap. |
| `ODOL_SUMMARY_INVALID` | A diff input is not a complete valid strict summary. |
| `ODOL_OUTPUT_UNWRITABLE` | Requested JSON output cannot be written atomically. |

## Authorized fixtures

| Fixture | Version / LODs | Size | SHA-256 |
|---|---:|---:|---|
| `odol-v53-ammo-box.p3d` | v53 / 1 | 462 | `c2ba93cc05d3d47df5400c6f5f68aef928687eef06ce38747340927cd39e96ba` |
| `odol-v54-rugermarkiv-optic.p3d` | v54 / 1 | 562 | `ccdb62e78661f2a0d98e5d5ca8844a8a7f0ae5242c2e1f403530d01d0ef037f9` |
| `odol-v55-lfquad-body.p3d` | v55 / 5 | 1,441,109 | `9dd2b16a70001b5e6513bf26da0b24db6c2a92c09f6fa09ae9aab20f77ef19d3` |

The five `odol-v56-lint-*.p3d` (v56, 3 LODs, about 3 KB each) are a cube generated with
`tools/py3d` and binarized for this pack; `fixtures.json` has their hashes.

The user confirmed that the three above are first-party assets authorized for public
redistribution. They contain no backend source.

## Test

Tests that do not need the external backend always run. Real fixture
integration is enabled only when `DAYZ_ODOL_BACKEND_ROOT` points to the exact
pinned closure.

```powershell
python -m pytest -q tools/dayz-odol-strict/tests

$env:DAYZ_ODOL_BACKEND_ROOT = 'D:\external\odol-backend\scripts'
python -m pytest -q tools/dayz-odol-strict/tests
```
