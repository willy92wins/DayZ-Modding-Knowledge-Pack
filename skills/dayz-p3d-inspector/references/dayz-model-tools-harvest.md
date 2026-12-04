# DayZ Model Tools 1.37.2 harvest for dayz-p3d-inspector

> **Third-party source.** "DayZ Model Tools" is a Blender add-on (version 1.37.2, MIT licence, archive sha256
> `ddbf6e2f7a558fceb6ce6638dd10e4220741f989f655e458afaebb67061c84db`). Citations are `path:line` relative to
> the add-on root `dayz_model_tools/`.
>
> **Evidence level.** Every item below was read from the add-on's source. This pack has not verified any of it
> against the vanilla game data or in game. Upstream's own "verified in game (DayZ 1.30)" statements are tagged
> `[UPSTREAM-CLAIM]`. Treat each item as a lead: verify it before relying on it. Harvested 2026-11-29.
>
> Tags: `[UPSTREAM-CODE]` a constant or template literally present in the add-on's code; `[UPSTREAM-CLAIM]`
> something its changelog, comments or docs state; `[INFERRED]` deduced by the reader. Code blocks are `[DESIGN]`.

## What is worth taking

- **A complete, bytes-level description of the MLOD container** — file header, the 6-integer `P3DM` LOD header, the 16-byte point record, the fixed-four-slot face record, and the `TAGG` block that follows the faces. This is the format the current skill only partly describes.
- **The `#UVSet#` / `#Property#` / `#Mass#` / `#SharpEdges#` / named-selection payloads**, plus the fact that a named selection splits its payload positionally into `npoints` weight bytes and `nfaces` face bits.
- **A 24-entry special-LOD resolution table reaching `2.1e16`** (`GEOMETRY_BUOYANCY`, `GEOMETRY_PHYSX`, the `VIEW_COMMANDER/PILOT/GUNNER` families, `SUB_PARTS`, the `SHADOW_*` family, `WRECK`) and a classifier with explicit float32-rounding tolerance.
- **The writer's tag ordering, which its code comment attributes to Object Builder compatibility** ("Some OB builds are surprisingly strict" — an upstream comment, not a verified Object Builder acceptance rule), and the rule that `#Selected#` is regenerated to `points + faces` bytes only when the LOD already carried `#Selected#` (the add-on's changelog says a stale one made Object Builder stop loading later LODs). `[UPSTREAM-CLAIM]` `dayz_model_tools/p3d.py:185`, `dayz_model_tools/p3d.py:186`, `dayz_model_tools/p3d.py:187` `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:196`, `dayz_model_tools/p3d.py:197`, `dayz_model_tools/p3d.py:198`
- **A round-trip test** (`test_p3d_core.py`): after writing and re-reading, it asserts the same LOD, point and face counts and `abs(res1-res2) <= max(1.0, abs(res1)*1e-6)`. `[UPSTREAM-CODE]` `dayz_model_tools/test_p3d_core.py:12`, `dayz_model_tools/test_p3d_core.py:13`, `dayz_model_tools/test_p3d_core.py:14`, `dayz_model_tools/test_p3d_core.py:15`, `dayz_model_tools/test_p3d_core.py:16`
- **A validation rule set per asset type** (Resolution/Memory/View/Fire presence, duplicate LODs, n-gons > 4, closed Geometry, memory-point and selection catalogs) and the numeric thresholds of the model check.
- **A mass rule to compare against the pack's heuristic**: for a `GEOMETRY` LOD without `p3d_mass`, spread `total_mass / max(1, npoints)` evenly.
- **The writer's own quirks to strip if the codec is reused**: a fixed `author=SAPlugin` signature and a hand-authored tag order.

## MLOD container and LOD record layout

- **File header and per-LOD header.** After the literal `MLOD` come `u32 version` and `u32 nlods`. Each LOD starts with the literal `P3DM` followed by six `uint32`: `major, minor, npoints, nnormals, nfaces, header_flags`. The module constants are `MLOD_VERSION=0x101`, `P3DM_MAJOR=28`, `P3DM_MINOR=0x100`. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:6`, `dayz_model_tools/p3d.py:8`, `dayz_model_tools/p3d.py:99`, `dayz_model_tools/p3d.py:103`, `dayz_model_tools/p3d.py:104`
- **Point record: 16 bytes, `struct '<3fI'`.** Each point is `x, y, z` (three `float32`) plus a `uint32` flags field. Flags are kept per point in `lod.point_flags` and re-emitted truncated to 32 bits with `int(fl)&0xffffffff`. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:105`, `dayz_model_tools/p3d.py:106`, `dayz_model_tools/p3d.py:169`, `dayz_model_tools/p3d.py:170`
- **Face record: `nv` then always four 16-byte vertex slots.** For each face the reader takes `u32 nv`, then reads four records of `struct '<IIff'` — `(point_idx, normal_idx, u, v)` — even when `nv` is 3; the fourth is discarded. Then `u32 flags`, cstring `texture`, cstring `material`. The writer does the same and zero-fills the unused slot of a triangle. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:108`, `dayz_model_tools/p3d.py:109`, `dayz_model_tools/p3d.py:112`, `dayz_model_tools/p3d.py:113`, `dayz_model_tools/p3d.py:114`, `dayz_model_tools/p3d.py:116`, `dayz_model_tools/p3d.py:176`, `dayz_model_tools/p3d.py:182`
  The four-slot reservation itself is already in this skill (`skills/dayz-p3d-inspector/SKILL.md:506`–`517`) and its warning stands: pad bytes carry no face data, so a changed hash is not by itself data loss. What is new here is the exact `<IIff` layout and the trailing `flags`/`texture`/`material` fields.
- **Triangles and quads only; a 5+ n-gon is a hard failure.** If `nv` is neither 3 nor 4 the reader raises `unsupported face vertex count` and the writer raises `P3DM writer supports triangles/quads only`. On the Blender side, `mesh_to_lod` (the export conversion) raises `n-gons >4 must be triangulated before P3D export` before writing. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:110`, `dayz_model_tools/p3d.py:174`, `dayz_model_tools/modules/p3d_blender.py:15`
  This is complementary to, not in conflict with, this skill's builder: `skills/dayz-p3d-inspector/SKILL.md:185` says the builder fan-triangulates n-gons. The builder repairs input; the MLOD format itself does not accept 5+ n-gons.

## The `TAGG` block: payloads and writer order

- **Block layout.** After the faces of each LOD the literal `TAGG` is required. Each tag is `u8 active`, a cstring name, `u32 size`, then `size` data bytes; the list ends with the tag `#EndOfFile#`. The writer reproduces the structure through `_tag()`. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:118`, `dayz_model_tools/p3d.py:119`, `dayz_model_tools/p3d.py:120`, `dayz_model_tools/p3d.py:121`, `dayz_model_tools/p3d.py:146`, `dayz_model_tools/p3d.py:147`, `dayz_model_tools/p3d.py:233`
- **The LOD resolution is a trailing `float32`, not a header field.** It is read only after every tag (`lod.resolution=_f32(f)`), and the writer emits it after `#EndOfFile#`. Do not look for it in the `P3DM` header. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:136`, `dayz_model_tools/p3d.py:233`, `dayz_model_tools/p3d.py:234`
- **Payload decodings.** `#UVSet#` is `u32 set_id` + N `float2` pairs. `#Property#` (at least 128 bytes) is two fixed 64-byte C strings, key then value. `#Mass#` is one `float32` per point. `#SharpEdges#` is N `(u32,u32)` point-index pairs. Any tag whose name does **not** start with `#` is a named selection whose payload is `npoints` point-weight bytes followed by `nfaces` face-selection bytes. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:122`, `dayz_model_tools/p3d.py:124`, `dayz_model_tools/p3d.py:126`, `dayz_model_tools/p3d.py:128`, `dayz_model_tools/p3d.py:129`, `dayz_model_tools/p3d.py:130`, `dayz_model_tools/p3d.py:131`, `dayz_model_tools/p3d.py:132`, `dayz_model_tools/p3d.py:133`, `dayz_model_tools/p3d.py:134`
- **A selection splits by counts, never by payload length.** `pw = data[:npoints]` and `fs = data[npoints:npoints+nfaces]`; on write both arrays are padded with zeros or truncated to exactly `len(points)` and `len(faces)`. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:133`, `dayz_model_tools/p3d.py:134`, `dayz_model_tools/p3d.py:202`, `dayz_model_tools/p3d.py:203`
- **Missing `UV0` is recovered from face UVs.** After reading the resolution, if `0 not in lod.uv_sets` the reader fills set 0 by flattening the face UVs in loop order; the writer does the same before emitting `#UVSet#`. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:137`, `dayz_model_tools/p3d.py:138`, `dayz_model_tools/p3d.py:139`, `dayz_model_tools/p3d.py:225`, `dayz_model_tools/p3d.py:226`, `dayz_model_tools/p3d.py:227`
- **Tag order exists for Object Builder compatibility.** The writer's comment: "Object Builder compatibility: keep the same tag ordering used by BI-authored editable MLOD files. Some OB builds are surprisingly strict when special LODs contain editor tags in a different order." `[UPSTREAM-CLAIM]` `dayz_model_tools/p3d.py:185`, `dayz_model_tools/p3d.py:186`, `dayz_model_tools/p3d.py:187`
- **Literal writer order:** (1) `#SharpEdges#`, only if `lod.sharp_edges` is non-empty; (2) `#Selected#` if it existed; (3) named selections; (4) `#Property#`; (5) `#Mass#`, only if `lod.mass is not None`; (6) other preserved editor tags not regenerated above; (7) `#UVSet#` last, "matching BI MLOD output exactly"; (8) `#EndOfFile#`. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:190`, `dayz_model_tools/p3d.py:194`, `dayz_model_tools/p3d.py:200`, `dayz_model_tools/p3d.py:205`, `dayz_model_tools/p3d.py:210`, `dayz_model_tools/p3d.py:215`, `dayz_model_tools/p3d.py:221`, `dayz_model_tools/p3d.py:232`, `dayz_model_tools/p3d.py:233`
- **Regenerate `#Selected#`; never copy a template payload.** If the template carried `#Selected#`, the writer emits `b'\0'*(len(points)+len(faces))`, with the comment "Never copy stale payload from a template; regenerate it to exactly points+faces bytes." `[UPSTREAM-CLAIM]` `dayz_model_tools/p3d.py:194`, `dayz_model_tools/p3d.py:196`, `dayz_model_tools/p3d.py:197`, `dayz_model_tools/p3d.py:198`
  The changelog gives the failure this prevents: a stale `#Selected#` after deleting proxy geometry made **Object Builder stop loading the LODs that followed Geometry**. The changelog also says an export check keeps valid `#Selected#` tags and only fixes an invalid length; the `p3d.py` writer itself regenerates the payload whenever the tag was present, regardless of its previous length. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:248`, `dayz_model_tools/CHANGELOG.md:276`, `dayz_model_tools/CHANGELOG.md:280-282`, `dayz_model_tools/CHANGELOG.md:249` `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:196`, `dayz_model_tools/p3d.py:198`
- **`#Property#` truncates each field to 63 bytes + NUL.** Key and value are encoded, cut with `[:63]`, NUL-padded to 64 and concatenated. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:206`, `dayz_model_tools/p3d.py:207`, `dayz_model_tools/p3d.py:208`
- **`#Mass#` and selections are padded or truncated to the LOD's counts.** Mass: `(lod.mass+[0.0]*len(lod.points))[:len(lod.points)]`; selections as above in the count split. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:212`, `dayz_model_tools/p3d.py:213`, `dayz_model_tools/p3d.py:202`
- **Point-only LODs still carry `#UVSet#`.** The writer's comment: "BI-authored MLOD files DO contain #UVSet# for point-only LODs such as Memory/LandContact. With zero face loops the payload is exactly the 4-byte UV set id. Do not omit it." `[UPSTREAM-CLAIM]` `dayz_model_tools/p3d.py:221`, `dayz_model_tools/p3d.py:222`, `dayz_model_tools/p3d.py:223`, `dayz_model_tools/p3d.py:224`

### Tag payload schema

| Tag | Payload |
|---|---|
| `#EndOfFile#` | empty; terminates the tag list |
| `#UVSet#` | `u32 set_id` + N × `float2 (u, v)` |
| `#Property#` | 64 B key + 64 B value (C strings with NUL padding) |
| `#Mass#` | N × `float32`, one per point |
| `#SharpEdges#` | N × `(u32, u32)` point-index pairs |
| `#Selected#` | `npoints + nfaces` zero bytes, regenerated only if `#Selected#` was present in the preserved tags |
| `<name without #>` | `npoints` point-weight bytes + `nfaces` face-selection bytes |
| other `#...#` | preserved verbatim as `Tag(name, data, active)` |

`[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:122`–`135`

## LOD resolution constants and classifier

- **Full special-resolution table (24 entries).** The add-on's map is literal; this table is a superset of the one in this skill. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:10`–`19`

| Resolution | LOD type | In this skill today |
|---|---|---|
| `1.0e13` | `GEOMETRY` | yes |
| `2.0e13` | `GEOMETRY_BUOYANCY` | **no** |
| `4.0e13` | `GEOMETRY_PHYSX` | **no** (skill calls "GeoPhys" a dead old-weapon LOD) |
| `1.0e15` | `MEMORY` | yes |
| `2.0e15` | `LANDCONTACT` | yes |
| `3.0e15` | `ROADWAY` | yes |
| `4.0e15` | `PATHS` | yes |
| `5.0e15` | `HITPOINTS` | yes |
| `6.0e15` | `VIEW_GEOMETRY` | yes |
| `7.0e15` | `FIRE_GEOMETRY` | yes |
| `8.0e15` | `VIEW_CARGO_GEOMETRY` | **no** |
| `9.0e15` | `VIEW_CARGO_FIRE_GEOMETRY` | **no** |
| `1.0e16` | `VIEW_COMMANDER` | **no** |
| `1.1e16` | `VIEW_COMMANDER_GEOMETRY` | **no** |
| `1.2e16` | `VIEW_COMMANDER_FIRE_GEOMETRY` | **no** |
| `1.3e16` | `VIEW_PILOT_GEOMETRY` | **no** |
| `1.4e16` | `VIEW_PILOT_FIRE_GEOMETRY` | **no** |
| `1.5e16` | `VIEW_GUNNER_GEOMETRY` | **no** |
| `1.6e16` | `VIEW_GUNNER_FIRE_GEOMETRY` | **no** |
| `1.7e16` | `SUB_PARTS` | **no** |
| `1.8e16` | `SHADOW_CARGO` | **no** |
| `1.9e16` | `SHADOW_PILOT` | **no** |
| `2.0e16` | `SHADOW_GUNNER` | **no** |
| `2.1e16` | `WRECK` | **no** |

- **Classification with float32 tolerance.** `< 1000` → `RESOLUTION`. Otherwise an exact match in the table above using `abs(res-k) <= max(1.0, abs(k)*2e-7)` (comment: "tolerate float32 rounding in large special LOD values"), then the ranges below, else `CUSTOM`. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:21`–`30`

| Range / condition | Type |
|---|---|
| `res < 1000.0` | `RESOLUTION` |
| `abs(res-k) <= max(1.0, abs(k)*2e-7)` | the matching type from the table |
| `1000 <= res < 2000` | `VIEW` |
| `10000 <= res < 12000` | `SHADOW` |
| `20000 <= res < 30000` | `EDIT` |
| anything else | `CUSTOM` |

- **The subset the generators can create (10 types).** `SPECIAL_RES` maps only `GEOMETRY 1.0e13`, `GEOMETRY_BUOYANCY 2.0e13`, `GEOMETRY_PHYSX 4.0e13`, `MEMORY 1.0e15`, `LANDCONTACT 2.0e15`, `ROADWAY 3.0e15`, `PATHS 4.0e15`, `HITPOINTS 5.0e15`, `VIEW_GEOMETRY 6.0e15`, `FIRE_GEOMETRY 7.0e15`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod.py:8`, `dayz_model_tools/modules/dayz_lod.py:9`, `dayz_model_tools/modules/dayz_lod.py:10`, `dayz_model_tools/modules/dayz_lod.py:11`, `dayz_model_tools/modules/dayz_lod.py:12`
- **Range conflict with the current skill.** This skill's table (`skills/dayz-p3d-inspector/SKILL.md:164`–`165`) reads `0.0..10` as visual and `1.0e3..1.5e4` as shadow; the add-on reads `1000–2000` as `VIEW`, `10000–12000` as `SHADOW`, and has an `EDIT` range `20000–30000`. The float32 tolerance `2e-7` has no counterpart in the skill. See `## Conflicts with this skill`.

## Mass in the Geometry LOD

- **Default mass is an even split.** If a LOD is `GEOMETRY` and there is no `p3d_mass` attribute, the add-on sets `lod.mass = [scene.dayz.total_mass / max(1, len(points))] * len(points)`. No mass is synthesised for other LOD types. `[UPSTREAM-CODE]` `dayz_model_tools/modules/p3d_blender.py:58`, `dayz_model_tools/modules/p3d_blender.py:59`, `dayz_model_tools/modules/p3d_blender.py:60`
  This is a different policy from this skill's density heuristic (`skills/dayz-p3d-inspector/SKILL.md:187`–`197`: geometry and fire only; metal 7800, wood 600, plastic 1200, default 2000 kg/m³). Keep both as options; the even split needs no material knowledge but assumes uniform density.

## The writer's plugin signature

- **`author=SAPlugin`, overwriting any other author.** `_sign()` removes every `author` property (case-insensitive) from all LODs and appends `('author','SAPlugin')` to the first `GEOMETRY` LOD, or to the first LOD if none is Geometry. The code comment describes this as a fixed plug-in signature that overwrites a foreign author. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:149`, `dayz_model_tools/p3d.py:151`, `dayz_model_tools/p3d.py:152`, `dayz_model_tools/p3d.py:153`, `dayz_model_tools/p3d.py:154`, `dayz_model_tools/p3d.py:155`, `dayz_model_tools/p3d.py:156`, `dayz_model_tools/p3d.py:157`, `dayz_model_tools/p3d.py:158`, `dayz_model_tools/p3d.py:161`
  If this codec is reused, remove `_sign()` or it will stamp every output. Removing a foreign `author` is destructive to provenance.

## Import, inspect and round-trip behaviour

- **Imported model name drops `_mlod`.** After importing all LODs into a collection "DayZ P3D - <stem>", it sets `scene.dayz.model_name = Path(filepath).stem.replace('_mlod','')`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/p3d_editor_blender.py:20`, `dayz_model_tools/modules/p3d_editor_blender.py:22`, `dayz_model_tools/modules/p3d_editor_blender.py:23`, `dayz_model_tools/modules/p3d_editor_blender.py:24`
- **Selection membership is persisted as JSON on the object.** Assigning a selection creates a vertex group, marks the face in an `INT` attribute on the `FACE` domain, and stores `{'name': …, 'w': safe_attr('dzw_', i), 'f': safe_attr('dzf_', i)}` in `obj['dayz_selection_map']` as JSON. In Edit Mode it uses the selected faces/vertices; in Object Mode, the object's own. `[UPSTREAM-CODE]` `dayz_model_tools/modules/p3d_editor_blender.py:46`, `dayz_model_tools/modules/p3d_editor_blender.py:49`, `dayz_model_tools/modules/p3d_editor_blender.py:51`, `dayz_model_tools/modules/p3d_editor_blender.py:53`, `dayz_model_tools/modules/p3d_editor_blender.py:54`, `dayz_model_tools/modules/p3d_editor_blender.py:55`, `dayz_model_tools/modules/p3d_editor_blender.py:58`, `dayz_model_tools/modules/p3d_editor_blender.py:59`, `dayz_model_tools/modules/p3d_editor_blender.py:60`, `dayz_model_tools/modules/p3d_editor_blender.py:61`, `dayz_model_tools/modules/p3d_editor_blender.py:62`
  The pairing `dzw_<i>` (weights) / `dzf_<i>` (faces) is a reusable convention for a headless round-trip that must keep selections without Blender.
- **Round-trip gate: counts plus a resolution tolerance.** `test_p3d_core.py` reads a `.p3d`, prints `inspect`, writes to a temp file, re-reads and compares: same number of LODs, points and faces, and `abs(res1-res2) <= max(1.0, abs(res)*1e-6)`. `[UPSTREAM-CODE]` `dayz_model_tools/test_p3d_core.py:8`, `dayz_model_tools/test_p3d_core.py:9`, `dayz_model_tools/test_p3d_core.py:10`, `dayz_model_tools/test_p3d_core.py:11`, `dayz_model_tools/test_p3d_core.py:12`, `dayz_model_tools/test_p3d_core.py:13`, `dayz_model_tools/test_p3d_core.py:14`, `dayz_model_tools/test_p3d_core.py:15`, `dayz_model_tools/test_p3d_core.py:16`
  This skill already asks for a round-trip (`skills/dayz-model-pipeline/SKILL.md:51`) but does not state the acceptance numbers; this is a concrete criterion. It does not compare selection membership, so it does not catch the Memory-selection loss SP-002 warns about.
- **`inspect()` returns one fixed-schema dict per LOD**: `index`, `resolution`, `type`, `points`, `normals`, `faces`, `uv_sets`, `selections`, `properties`, `mass_total`. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:238`, `dayz_model_tools/p3d.py:240`, `dayz_model_tools/p3d.py:241`, `dayz_model_tools/p3d.py:242`, `dayz_model_tools/p3d.py:243`, `dayz_model_tools/p3d.py:244`

## Validation and the model check

- **Base `validate_model`.** It marks `✗` when no `RESOLUTION` LOD exists; `⚠` when there are fewer than 2 ("doporučeno 2+", 2+ recommended); `⚠` when Memory, View Geometry or Fire Geometry is missing. `[UPSTREAM-CODE]` `dayz_model_tools/modules/validation.py:20`, `dayz_model_tools/modules/validation.py:22`, `dayz_model_tools/modules/validation.py:23`, `dayz_model_tools/modules/validation.py:29`, `dayz_model_tools/modules/validation.py:30`
- **Duplicate LODs detected by `(type, resolution rounded to 6 decimals)`.** It walks all LODs, keys on `(obj.dayz.lod_type, round(float(obj.dayz.lod_resolution), 6))`, and reports `✗ Duplicitní LOD: <new> a <previous>` on a repeat. `[UPSTREAM-CODE]` `dayz_model_tools/modules/validation.py:35`, `dayz_model_tools/modules/validation.py:36`, `dayz_model_tools/modules/validation.py:37`, `dayz_model_tools/modules/validation.py:38`, `dayz_model_tools/modules/validation.py:39`
- **Global n-gon check.** At the end, for each LOD: `if any(len(polygon.vertices) > 4 ...)` → `✗ '<name>: n-gon má více než 4 vrcholy'`. This is consistent with the codec's hard `nv ∈ {3,4}` rule. `[UPSTREAM-CODE]` `dayz_model_tools/modules/validation.py:89`, `dayz_model_tools/modules/validation.py:90`
- **Closed-mesh diagnostic for View/Fire Geometry.** In the special-LOD copy operator, when `special_geometry_check_closed` is enabled (the `getattr` default is `True`), `mesh_closed_info(obj)` returns `closed, boundary, nonmanifold, loose`, stored in `obj['dayz_mesh_closed']`, `obj['dayz_boundary_edges']`, `obj['dayz_nonmanifold_edges']`, `obj['dayz_loose_edges']`. If not closed the status text shows the non-manifold count only: "warning: open mesh (N problem edges)" with `N` taken from `nonmanifold`, not from the sum of the three counts. `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:107`, `dayz_model_tools/modules/dayz_lod_blender.py:108`, `dayz_model_tools/modules/dayz_lod_blender.py:109`, `dayz_model_tools/modules/dayz_lod_blender.py:110`, `dayz_model_tools/modules/dayz_lod_blender.py:111`
  This skill requires convex collision components (`skills/dayz-model-pipeline/SKILL.md:211`) but describes no boundary/non-manifold/loose counts. Those four counts are the useful part: they distinguish an open shell from a non-manifold seam.
- **Model-check preview is disposable and clearly marked.** The preview lives in a collection marked `dmt_check`; cleaning deletes its objects, orphan meshes, and unused materials prefixed `DMT_check_`. Pieces are drawn with `show_in_front=True`, `hide_select=True`, and a colour per group. `[UPSTREAM-CODE]` `dayz_model_tools/modules/model_check.py:12`, `dayz_model_tools/modules/model_check.py:24`, `dayz_model_tools/modules/model_check.py:25`, `dayz_model_tools/modules/model_check.py:28`, `dayz_model_tools/modules/model_check.py:31`, `dayz_model_tools/modules/model_check.py:32`, `dayz_model_tools/modules/model_check.py:33`, `dayz_model_tools/modules/model_check.py:34`, `dayz_model_tools/modules/model_check.py:42`, `dayz_model_tools/modules/model_check.py:50`
- **`DAYZ_OT_check_model` writes results; the checks it runs create preview geometry.** The operator itself runs `CHECKS[kind]` (`BUILDING` / `VEHICLE` / `WEAPON`), stores `check_kind` and `check_result` (lines joined with `\n`), and reports the first 3. The building/vehicle/weapon checks call `preview()`, which creates the temporary preview meshes, materials and objects described above; the melee-weapon branch and the vehicle-error branch instead only clear the preview. `check_clear` removes the preview and the text. `bl_options={'REGISTER','UNDO'}`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/model_check.py:38`, `dayz_model_tools/modules/model_check.py:47`, `dayz_model_tools/modules/model_check.py:50`, `dayz_model_tools/modules/model_check.py:84`, `dayz_model_tools/modules/model_check.py:122`, `dayz_model_tools/modules/model_check.py:148`, `dayz_model_tools/modules/model_check.py:152`, `dayz_model_tools/modules/model_check.py:155`, `dayz_model_tools/modules/model_check.py:160`, `dayz_model_tools/modules/model_check.py:162`, `dayz_model_tools/modules/model_check.py:165`, `dayz_model_tools/modules/model_check.py:166`, `dayz_model_tools/modules/model_check.py:170`, `dayz_model_tools/modules/model_check.py:175`
- **What the pre-build check summarises per asset type.** It prints what it found and highlights pieces in colour on the model (temporary "DayZ Kontrola" preview collection, whose meshes/materials/objects are created by `preview()`). **Building:** size, number of buildings in the file, doors with dimensions, glass, a units-and-size warning. **Car:** four wheels with diameter and roundness, steering wheel, seats, lights, doors/hood/trunk. **Weapon:** template, length, magazine, attachments. If a marked door is not a vertical slab, it warns. `[UPSTREAM-CLAIM]` `dayz_model_tools/CHANGELOG.md:96-97`
  This skill's preflight counts LODs (`skills/dayz-model-pipeline/SKILL.md:42`), not a per-type pre-build check with wheel diameter/roundness or a units warning. See `## Porting candidates`.
- **`lodnoshadow=1` on the written `0.0` LODs.** In the weapon loop the input value `resolution == 1.0` is written as `resolution - 1.0`, i.e. `0.0`; that LOD first receives the template's first-LOD properties, and only if those are empty does it fall back to `lodnoshadow=1`. The magazine loop writes its resolutions as-is (`0.0`–`3.0`), and its written `0.0` LOD receives `lodnoshadow=1`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/weapon_fit.py:762`, `dayz_model_tools/modules/weapon_fit.py:763`, `dayz_model_tools/modules/weapon_fit.py:795`, `dayz_model_tools/modules/weapon_fit.py:798`

### `validation.py` rule table

| Check | Severity | Line |
|---|---|---|
| Resolution LOD exists | error | `dayz_model_tools/modules/validation.py:22` |
| ≥ 2 Resolution LODs | warning | `dayz_model_tools/modules/validation.py:23` |
| Geometry exists | error | `dayz_model_tools/modules/validation.py:24` / `:28` |
| Geometry has mass (`p3d_mass`) | error | `dayz_model_tools/modules/validation.py:25` |
| Geometry has `componentN` | error | `dayz_model_tools/modules/validation.py:26` |
| Geometry closed (0 boundary edges) | error | `dayz_model_tools/modules/validation.py:27` |
| Memory exists | warning | `dayz_model_tools/modules/validation.py:29` |
| View Geometry exists | warning | `dayz_model_tools/modules/validation.py:30` |
| Fire Geometry exists | warning | `dayz_model_tools/modules/validation.py:30` |
| rotation/translation axis has 2 vertices | error | `dayz_model_tools/modules/validation.py:34` |
| Duplicate LOD (type + resolution) | error | `dayz_model_tools/modules/validation.py:38` |
| `class=house` on a building | error | `dayz_model_tools/modules/validation.py:42` |
| Weapon LOD chain complete | error | `dayz_model_tools/modules/validation.py:74`–`75` |
| Polygon with > 4 vertices | error | `dayz_model_tools/modules/validation.py:90` |

`[UPSTREAM-CODE]` (table assembled from the cited lines)

### Model-check numeric thresholds

| Scope | Condition | Message / effect | Citation |
|---|---|---|---|
| Building | `size.max() > 80` | "budova je větší než 80 m" (larger than 80 m) | `dayz_model_tools/modules/model_check.py:79` |
| Building | `size.max() < 2` | "menší než 2 m, zkontroluj jednotky" (smaller than 2 m, check units) | `dayz_model_tools/modules/model_check.py:80` |
| Building | `len(polygons) > 300000` | lower LODs will be simplified heavily | `dayz_model_tools/modules/model_check.py:81` |
| Building / door | `s[1] < 0.5` or `min(s[0], s[2]) > 0.4` | door is not a vertical slab | `dayz_model_tools/modules/model_check.py:71`–`72` |
| Building / door | `door_share > 0.5` | probably the whole house was marked | `dayz_model_tools/modules/model_check.py:76`–`77` |
| Weapon | `LAST_FRAME_SCORE < 0.3` | orientation uncertain (round shape) | `dayz_model_tools/modules/model_check.py:139` |
| Export | `binarize` reports > 65535 vertices | "Too many vertices" (per the code comment; conflicts with this pack's measured ceiling — see `## Conflicts with this skill`) | `dayz_model_tools/modules/p3d_blender.py:117` |
| Export | LOD resolution tolerance | `max(1, abs(res)*1e-6)` in the round-trip | `dayz_model_tools/test_p3d_core.py:16` |

`[UPSTREAM-CODE]` (table assembled from the cited lines)

## Memory points, selections and properties by asset type

- **Memory points the generators write.** The generic set, the weapon set and the animal set are literal lists. `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:128`, `dayz_model_tools/modules/dayz_lod_blender.py:129`, `dayz_model_tools/modules/dayz_lod_blender.py:135`
  - WEAPON: `usti hlavne`, `konec hlavne`, `nabojnicestart`, `nabojniceend`, `bolt_axis`, `trigger_axis`, `eye`, `boundingbox_min`, `boundingbox_max`, `invview`, `magazine`.
  - ANIMAL: `aimpoint`, `camera`, `head`, `pilot`, `spine2`.
  - Generic: `boundingbox_min`, `boundingbox_max`, `ce_center`, `ce_radius`, `throwingimpulseposition`, `invview`.
- **Generic and LandContact memory-point positions are derived from the bounding box.** `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:135`, `dayz_model_tools/modules/dayz_lod_blender.py:147`
  - Generic: `locations=[minimum, maximum, center, center+Vector((radius,0,0)), center, center]`.
  - LandContact: four corners at the minimum height, `(minimum_x,minimum_y,height)`, `(maximum_x,minimum_y,height)`, `(maximum_x,maximum_y,height)`, `(minimum_x,maximum_y,height)`, where `height` is the minimum point `z`.
- **Ladder point names are a fixed suffix ladder.** `[UPSTREAM-CODE]` `dayz_model_tools/modules/validation.py:48`, `dayz_model_tools/modules/validation.py:51`
  `[f'{base}_bottom_front', f'{base}_middle_left', f'{base}_middle_right', f'{base}_top_front', f'{base}_top_left', f'{base}_top_right', base, f'{base}_dir', f'{base}_con', f'{base}_con_dir']`

### Memory-point catalogs per asset

| Asset | Names | Enforcement | Citation |
|---|---|---|---|
| Generic | `boundingbox_min`, `boundingbox_max`, `ce_center`, `ce_radius`, `throwingimpulseposition`, `invview` | generator | `dayz_model_tools/modules/dayz_lod_blender.py:135` |
| Weapon | `usti hlavne`, `konec hlavne`, `nabojnicestart`, `nabojniceend`, `bolt_axis`, `trigger_axis`, `eye`, `boundingbox_min`, `boundingbox_max`, `invview`, `magazine` | generator reports existing; validation: 9 (without `nabojnicestart/end`) as warning | `dayz_model_tools/modules/dayz_lod_blender.py:128`, `dayz_model_tools/modules/validation.py:81` |
| Animal | `aimpoint`, `camera`, `head`, `pilot`, `spine2` | validation: error | `dayz_model_tools/modules/dayz_lod_blender.py:129`, `dayz_model_tools/modules/validation.py:70` |
| Infected | `aimpoint`, `aiming_axis`, `head_axis`, `camera`, `pilot`, `pelvis`, `head`, `neck`, `leftfoot`, `rightfoot` | validation: error | `dayz_model_tools/modules/validation.py:59`, `dayz_model_tools/modules/validation.py:60` |
| Ladder | `ladder<N>_bottom_front`, `_middle_left`, `_middle_right`, `_top_front`, `_top_left`, `_top_right`, `ladder<N>`, `_dir`, `_con`, `_con_dir` | validation: error | `dayz_model_tools/modules/validation.py:51`, `dayz_model_tools/modules/validation.py:52` |

`[UPSTREAM-CODE]` (table assembled from the cited lines)

### Required selections / components per type and LOD

| Asset | Geometry | View Geometry | Fire Geometry | Citation |
|---|---|---|---|---|
| Building | `class=house` | — | — | `dayz_model_tools/modules/validation.py:40`–`42` |
| Building doors | `animation.selection` | `animation.source or selection` | `animation.source or selection` | `dayz_model_tools/modules/validation.py:45` |
| Ladder building | — | `ladder<N>` | — | `dayz_model_tools/modules/validation.py:49` |
| Infected | `class=man`; validation warns only on missing `1a` (the generator label mentions `1a–34a` / `1c–8c`, not validated as a range) | `component01`, `dmgzone_spine` (warn) | `component01`, `dmgzone_spine` (warn) | `dayz_model_tools/modules/validation.py:55`–`64`, `dayz_model_tools/modules/dayz_lod_blender.py:74` |
| Animal | `component01`; validation warns only if `1a` or `34a` is missing (the generator label mentions `1a–34a`, not validated as a range) | — | — | `dayz_model_tools/modules/validation.py:67`–`68`, `dayz_model_tools/modules/dayz_lod_blender.py:72` |
| Weapon | `Component01` / `component01` | ≥ 1 `component\d+` | ≥ 1 `component\d+` | `dayz_model_tools/modules/validation.py:79`–`88` |

`[UPSTREAM-CODE]` (table assembled from the cited lines)

### Properties added to the Geometry LOD by asset type (only when the key is absent)

| Type | Imposed properties |
|---|---|
| INFECTED | `class=man` |
| ANIMAL | `autocenter=0` |
| WEAPON | `autocenter=0`, `canocclude=0`, `canbeoccluded=1` |
| Everything else (building, prop) | `autocenter=0`, `lodnoshadow=1` |

`[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:83`, `dayz_model_tools/modules/dayz_lod_blender.py:84`, `dayz_model_tools/modules/dayz_lod_blender.py:85`

## Add-on internals not worth porting

- **Module registry.** `ToolModule` is a frozen dataclass with `key, label, description, status, legacy_owner`; `is_available` is `status == 'ACTIVE'`. Each module declares `MODULE = ToolModule(...)`; `p3d_core` re-exports the codec and declares `status='ACTIVE'`, `legacy_owner='p3d.py + modules/p3d_blender.py'`. `[UPSTREAM-CODE]` `dayz_model_tools/modules/registry.py:11`–`19`, `dayz_model_tools/modules/registry.py:21`–`23`, `dayz_model_tools/modules/p3d_core.py:11`–`16`, `dayz_model_tools/modules/p3d_core.py:20`
  This is add-on architecture, not DayZ knowledge; it only matters if the harvest is used to lift source.
- **No agent-directed text was found in the sources.** `dayz_model_tools/**` and `dayz_model_tools/docs/en/*.txt` hold Czech/English code comments and user documentation (for example "Model check", "Importing a model"); the Czech strings describe behaviour, not instructions. `[INFERRED]` `dayz_model_tools/docs/en/kontrola.html`, `dayz_model_tools/docs/en/import.html`, `dayz_model_tools/modules/p3d_blender.py:17`, `dayz_model_tools/modules/dayz_lod_blender.py:39`
  Recorded here only so a later reader knows the source was screened; it carries no technique.

## Templates

This harvest reproduces no `config.cpp`, `model.cfg` or `.rvmat` template. The blocks below are limited to the P3D/tag format and name catalogs covered by this skill.

Block 1 — writer tag order (paraphrased): emit sharp edges, then `#Selected#` regenerated only if it existed, named selections, properties, mass, other preserved tags, then UV sets last; the code comment attributes this order to Object Builder compatibility with BI-authored MLOD files. `[DESIGN]` `[UPSTREAM-CLAIM]` `dayz_model_tools/p3d.py:185`, `dayz_model_tools/p3d.py:190`, `dayz_model_tools/p3d.py:194`, `dayz_model_tools/p3d.py:200`, `dayz_model_tools/p3d.py:205`, `dayz_model_tools/p3d.py:210`, `dayz_model_tools/p3d.py:215`, `dayz_model_tools/p3d.py:221`

Block 2 — literal `#Property#` encoding:

```
kb = k.encode('utf-8','replace')[:63]
vb = v.encode('utf-8','replace')[:63]
_tag(f, '#Property#', kb + b'\0'*(64-len(kb)) + vb + b'\0'*(64-len(vb)))
```

`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:207`, `dayz_model_tools/p3d.py:208`

Block 3 — literal named-selection payload:

```
data = (s.point_weights + b'\0'*len(lod.points))[:len(lod.points)] \
     + (s.face_selected + b'\0'*len(lod.faces))[:len(lod.faces)]
_tag(f, s.name, data)
```

`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:202`, `dayz_model_tools/p3d.py:203`

Block 4 — `_sign()` algorithm (paraphrased; remove it if the codec is reused): if the model has no LODs, do nothing; otherwise choose the first `GEOMETRY` LOD (or the first LOD), delete every `author` property (case-insensitive) from all LODs, and append `author=SAPlugin` to the chosen LOD. `[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:149`, `dayz_model_tools/p3d.py:151`, `dayz_model_tools/p3d.py:155`, `dayz_model_tools/p3d.py:157`, `dayz_model_tools/p3d.py:158`

Block 5 — Geometry properties by asset type: see the table under "Properties added to the Geometry LOD by asset type" above; each key is added only when absent. `[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:83`, `dayz_model_tools/modules/dayz_lod_blender.py:85`

Block 6 — memory-point name lists: see the lists under "Memory points, selections and properties by asset type" above. `[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:128`, `dayz_model_tools/modules/dayz_lod_blender.py:129`, `dayz_model_tools/modules/dayz_lod_blender.py:135`

Block 7 — memory-point positions (paraphrased): the generic six locations are the minimum, maximum, centre, centre offset by `radius` on X, centre and centre; LandContact uses the four bounding-box corners at the minimum height. `[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:135`, `dayz_model_tools/modules/dayz_lod_blender.py:147`

Block 8 — ladder point names (paraphrased): from base `ladder<N>`, the suffixes `_bottom_front`, `_middle_left`, `_middle_right`, `_top_front`, `_top_left`, `_top_right`, the base itself, `_dir`, `_con` and `_con_dir`. `[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/validation.py:48`, `dayz_model_tools/modules/validation.py:51`

Block 9 — literal `TAGG` writer:

```
def _tag(f,name,data=b'',active=1):
    f.write(bytes((active,))); _write_cstr(f,name); f.write(struct.pack('<I',len(data))); f.write(data)
```

`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:146`, `dayz_model_tools/p3d.py:147`

Block 10 — AABB as 8 vertices / 6 quads:

```
vertices=[(min_x,min_y,min_z),(max_x,min_y,min_z),(max_x,max_y,min_z),(min_x,max_y,min_z),
          (min_x,min_y,max_z),(max_x,min_y,max_z),(max_x,max_y,max_z),(min_x,max_y,max_z)]
faces=[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(4,0,3,7)]
```

`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod.py:88`, `dayz_model_tools/modules/dayz_lod.py:89`, `dayz_model_tools/modules/dayz_lod.py:90`, `dayz_model_tools/modules/dayz_lod.py:91`, `dayz_model_tools/modules/dayz_lod.py:92`

Block 11 — visual LOD decimation ratios 0–5:

```
ratios=[1.00,0.80,0.60,0.40,0.25,0.12]
```

`[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_lod_blender.py:28`

Block 12 — `.anm` constants: `ANIMSET5=3842772606135127617`, `ANIMSET6=3914830200173055553`, `SCALE=1.52590219e-05`, `SIG_DATA=1096040772`. `[DESIGN]` `[UPSTREAM-CODE]` `dayz_model_tools/modules/dayz_anm.py:9`, `dayz_model_tools/modules/dayz_anm.py:10`, `dayz_model_tools/modules/dayz_anm.py:11`, `dayz_model_tools/modules/dayz_anm.py:12`

## Porting candidates

- **Headless MLOD read/write + round-trip gate.** Resolves: inspect and re-emit a `.p3d` without Blender. Input: an MLOD `.p3d`. Output: LOD/point/face counts, per-LOD resolution/type, tag payloads, and a pass/fail on the `max(1, abs(res)*1e-6)` criterion. Dependencies: `struct`/stdlib only; no `bpy`, no `numpy`. This is the highest-value port: it duplicates `py3d`'s job, so use it as a cross-check rather than a replacement.
- **`TAGG` parser/emitter with unknown-tag preservation.** Resolves: lossless round-trip of editor tags the tool does not understand. Input: tag bytes plus `npoints`/`nfaces`. Output: named payloads, a `#Selected#` regenerated only when present in the input, preserved unknown tags in fixed order. Dependencies: none.
- **Resolution classifier.** Resolves: name a special LOD from its float resolution. Input: `res: float`. Output: one of the 24 types or `RESOLUTION`/`VIEW`/`SHADOW`/`EDIT`/`CUSTOM`. Dependencies: none. Port it only after settling the range conflict below.
- **Selection split/pad.** Resolves: keep point weights and face bits aligned when point/face counts change. Input: payload bytes, `npoints`, `nfaces`. Output: two byte arrays padded or truncated. Dependencies: none.
- **Mass distributor.** Resolves: give a Geometry LOD plausible per-point mass without materials. Input: `total_mass`, `npoints`. Output: `total_mass / max(1, npoints)` per point. Dependencies: none. Compare against the pack's density heuristic before choosing.
- **Validation rule engine.** Resolves: offline report per asset type. Input: LOD list with type/resolution/points/faces/properties/selections and memory-point names. Output: ordered `✗`/`⚠` lines. Dependencies: counts and name matching are pure Python; the n-gon and closed-mesh checks need mesh topology (`bpy` if run inside Blender, or a mesh library otherwise).
- **Model-check thresholds.** Resolves: catch wrong units, oversized buildings, non-vertical doors, uncertain weapon orientation. Input: world-space extents, polygon counts, door patch dimensions, a frame score. Output: warning strings. Dependencies: geometry math; `numpy` convenient but not required.
- **Memory-point and AABB generators.** Resolves: emit the generic six points and the LandContact four corners from a bounding box. Input: `minimum`, `maximum`, `center`, `radius`, and the minimum height. Output: named positions and an 8-vertex/6-quad box. Dependencies: vector math; no `bpy` needed in principle (the source uses `mathutils.Vector`).
- **Import naming and selection-map conventions.** Resolves: stable model name and selection persistence outside Blender. Input: file path; selection assignment. Output: `stem.replace('_mlod','')` and JSON `{name, w: dzw_<i>, f: dzf_<i>}`. Dependencies: `pathlib`/`json` only.
- **Closed-mesh diagnostic.** Resolves: separate open shell, boundary edges, non-manifold edges and loose edges. Input: mesh topology. Output: four counts plus a verdict. Dependencies: `bpy` in the source; any topology library that exposes boundary and non-manifold edge counts will do.

## Conflicts with this skill

- **LOD classification ranges.** This skill (`skills/dayz-p3d-inspector/SKILL.md:164`–`165`) says `0.0..10` is visual and `1.0e3..1.5e4` is shadow. The add-on instead returns `RESOLUTION` for every value `< 1000`, `VIEW` for `1000–2000`, `SHADOW` for `10000–12000`, and adds an `EDIT` band `20000–30000`. Both agree on the special constants from `1.0e13` upward. The add-on's `RESOLUTION` bucket is broader than "visual LOD": it is the default for any small resolution. **Resolution:** keep this skill's table until the add-on's ranges are checked against vanilla MLODs or Object Builder; do not adopt its ranges on the strength of the code alone. `[UPSTREAM-CODE]` `dayz_model_tools/p3d.py:21`–`30`
- **Vertex cap: the add-on's 65535 comment against this pack's measured ceiling.** A model-check/export row cites the code comment that `binarize` rejects `> 65535` vertices, with the message "Too many vertices" (`dayz_model_tools/modules/p3d_blender.py:117`). This pack has measured the ceiling lower and non-portable: **46.133** on the HH-60G (×1.4205 over its own counter), ×1.46 on the OH-1, because the engine caps post-split vertices in `(point, normal, uv)` triples (`skills/dayz-vehicles/SKILL.md:545`–`547`). **The pack's measurement wins.** Do not gate a model on 65535; a dense mesh can pass that number and still be refused by `binarize`.
- **No contradiction in the n-gon rule.** The add-on rejects 5+ n-gons in the codec, while this skill's builder fan-triangulates them. They act at different layers: the builder repairs input, the MLOD format only stores triangles and quads. Not a conflict; do not "fix" either side.

## Not verified

- **Classifier ranges and the `2e-7` tolerance** against vanilla `.p3d` files or Object Builder. The range conflict above is decided in favour of this skill only because its table is the established one, not because the add-on was disproved.
- **Whether Object Builder really refuses other tag orders.** The strictness is an upstream comment, not a reproduction here. Test with a special LOD carrying editor tags out of order before relying on the order for a production writer.
- **`#UVSet#` presence in BI point-only LODs** (Memory/LandContact) and the exact 4-byte payload for zero face loops. The add-on states it; no vanilla file was opened for this harvest.
- **Selection payload semantics.** The positional `npoints` weights + `nfaces` bits split is what the codec does. Whether every consumer (engine, Object Builder) interprets the point bytes as weights was not checked.
- **Mass policy.** The even `total_mass / npoints` split is plausible but unmeasured; compare it with real vanilla masses and with this skill's density heuristic before using it for a physics-bearing Geometry LOD.
- **Validation catalogs and thresholds.** The weapon/animal/infected/ladder memory-point lists, the required selections per type, and the numeric limits (80 m / 2 m / 300000 polygons / door `s[1] < 0.5` / `door_share > 0.5` / weapon score `< 0.3`) are the add-on's, not vanilla-verified. Several may be project conventions.
- **`lodnoshadow=1` on the written `0.0` weapon and magazine LODs.** Read from the generator; not confirmed against a shipped weapon.
- **`author=SAPlugin` and the destructive author removal.** Code behaviour, not an engine requirement; exactly what it would overwrite in a real model was not tested.
- **`SPECIAL_RES` as the generator's real capability.** The ten-entry subset is what the code exposes; whether the generators can actually produce `GEOMETRY_PHYSX` or `GEOMETRY_BUOYANCY` in a useful model was not checked.
- **`#Property#` 63-byte truncation.** Whether truncation silently loses a meaningful key/value (rather than only long descriptive strings) was not tested on a real model.
- **Packaged Bohemia-derived assets.** The delivered source tree contains `resources/weapon_templates.json`, `vehicle_templates.json`, `optics_vanilla.json` and `item_grips.json`; no `.p3d` template files were present in that tree. Their schemas were not covered here, so none of their content is reproduced or claimed here.

