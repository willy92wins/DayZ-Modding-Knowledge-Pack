# Terrain road parts — `StaticObj_Roads_Part*`

How the road pieces of a custom terrain are declared: the generated class-name convention the
road engine matches on, the `scope` value that marks a piece as engine-consumed, and the two
traps that cost an afternoon when they bite. Read from a 1.30 map mod's road PBO offline
(2026-12-08); the behaviour of the road builder itself is not measured here.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## The classes

A road piece is a plain `HouseNoDestruct` class whose NAME is the contract:
`StaticObj_Roads_Part<tag>_<length>_<width>`. The terrain road engine picks the piece by name,
not by a script reference, so the class name and the `.p3d` name have to agree with the
convention, and only the class makes the file reachable. A working piece is three lines: the
`HouseNoDestruct` base, `scope = 1`, and `model` pointing at the `.p3d` next to the config
(Moon: moonmud/config.cpp:38-42).

## What each line is doing

- `requiredAddons[] = {"DZ_Data", "DZ_Structures_Roads"}` buys the piece base class and its
  materials; a terrain road package without it does not load (Moon: moonmud/config.cpp:17).
- `scope = 1` is the tell of an engine-consumed piece: hidden from the editor, still loadable by
  the engine. You never place these by hand.
- Spaces inside the `.p3d` name (`moonmud_10 25.p3d`) load fine — the file name comes from the
  Terrain Builder export — but they break shell and batch tooling and several binarize scripts.
  Rename the file and the `model` string together.
- A `.p3d` with no class behind it is never loaded. Harmless in itself, but it hides a typo in
  either the class name or the model path.
