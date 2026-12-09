# Terrain road parts — `StaticObj_Roads_Part*`

How the road pieces of a custom terrain are declared: the generated class-name convention the
road engine matches on, the `scope` value that marks a piece as engine-consumed, and the two
traps that cost an afternoon when they bite. Read from a 1.30 map mod's road PBO offline
(2026-12-08); the behaviour of the road builder itself is not measured here.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## The classes

A road piece is a plain `HouseNoDestruct` class whose NAME is the contract:
`StaticObj_Roads_Part<tag>_<length>_<width>`. As far as the config shows, the road builder picks
the piece by that class name, not by a script reference, which is why the model path has to match
it — the class follows the convention with underscores while the file keeps the space from the
Terrain Builder export (`StaticObj_Roads_Partmoonmud_10_25` → `moonmud_10 25.p3d`). A working
piece is three lines: the `HouseNoDestruct` base, `scope = 1`, and `model` pointing at the `.p3d`
next to the config (Moon: moonmud/config.cpp:38-42).

## What each line is doing

- `requiredAddons[] = {"DZ_Data", "DZ_Structures_Roads"}` buys the piece base class and its
  materials; a terrain road package without it does not load (Moon: moonmud/config.cpp:17).
- `scope = 1` is the tell of an engine-consumed piece: hidden from the editor, still loadable by
  the engine. You never place these by hand.
- Spaces inside the `.p3d` name (`moonmud_10 25.p3d`) load fine — the file name comes from the
  Terrain Builder export — but they break shell and batch tooling and several binarize scripts.
  Rename the file and the `model` string together.
- For a road piece, a `.p3d` with no class behind it is never loaded: the builder has nothing to
  match it to. Loading a model by path does exist — `g_Game.CreateStaticObjectUsingP3D(...)`
  (`3_game/global/game.c:680`, used by the object spawner at `3_game/objectspawner.c:44`) — but
  that is a different mechanism, not the road one. An unreferenced model is harmless in itself,
  and it hides a typo in either the class name or the model path.
