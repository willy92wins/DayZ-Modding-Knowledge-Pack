# `TESM` navmesh format — the `.nm` a 1.30 terrain ships

What a Terrain Builder navmesh looks like byte-wise on a current build, and which version pins
in older readers turn a valid file into a "corrupt" one. Measured directly on the binary of a
1.30 map mod (2026-12-08); the reader side is a claim about tooling, not about the engine.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## Header

`navmesh/utes.nm` is 625,765,288 bytes. The header starts `TESM`, then:

| Offset | Field | Value |
|---|---|---|
| 4 | version | 9 |
| 8 | tile count | 41,616 |
| 12 | tiles X | 204 |
| 16 | tiles Z | 204 |
| 20 | (three zero words) | 0, 0, 0 |
| 32 | tile width | 50.0 m |
| 36 | tile depth | 50.0 m |
| 40 | tile count, repeated | 41,616 |
| 44 | unknown word | 1,048,576 — not interpreted here |
| 48 | tile offset table | 41,616 × 4 bytes, running to byte 166,512 |

The offsets are relative to 166,512: the first entry is 0 and the second 1,296, which lands the
second tile record at 167,808. Each record opens with 16 bytes and then `VAND` (version 12), so
the first `VAND` sits at 166,528 — not at the end of the table, 16 bytes earlier. The mesh is
declared in the world class as `navmeshName` (Moon: world/config.cpp:50); the versions
above are read from the binary, not from config.

## Why it matters

204 tiles of 50 m is 10,200 m of edge, which matches a map of that size. A reader that pins
`TESM` version 6 and `VAND` (DNAV) version 11 rejects this file as corrupt, and the mesh is
perfectly valid. Two habits fix it: accept 9 / 12 and log the version pair you actually read,
and derive the tile layout from the header's tile count instead of hard-coding it. The file is
also large enough to matter by itself — 625 MB for one terrain — so read it with `mmap` or in
streamed tiles, not into a single in-memory buffer.
