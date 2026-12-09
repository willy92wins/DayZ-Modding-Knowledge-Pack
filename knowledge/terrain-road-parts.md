# Terrain road parts — `StaticObj_Roads_Part*`

How one map mod declares the road pieces of its terrain: the class-name convention its pieces
follow, the `scope` value it gives them, and two traps in the naming. Read from a 1.30 map mod's road PBO offline
(2026-12-08); the behaviour of the road builder itself is not measured here.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## The classes

In this mod a road piece is a plain `HouseNoDestruct` class named
`StaticObj_Roads_Part<tag>_<length>_<width>`, and its `model` points at the `.p3d` of the same piece:
the class uses underscores while the file keeps the space from the Terrain Builder export
(`StaticObj_Roads_Partmoonmud_10_25` → `moonmud_10 25.p3d`). That naming is the convention
observed here; the config does not show how Terrain Builder's road tool selects pieces, so treat
it as a convention to copy, not as a documented requirement of the tool. A working
piece is three lines: the `HouseNoDestruct` base, `scope = 1`, and `model` pointing at the `.p3d`
next to the config (Moon: moonmud/config.cpp:38-42).

## What each line is doing

- `requiredAddons[] = {"DZ_Data", "DZ_Structures_Roads"}` buys the piece base class and its
  materials; a terrain road package without it does not load (Moon: moonmud/config.cpp:17).
- `scope = 1` keeps the class out of the editor's object lists while it stays loadable by the
  engine. Whether you also place a piece by hand as a plain object is your choice; this mod's
  config does not say how its roads were placed.
- Spaces inside the `.p3d` name (`moonmud_10 25.p3d`) load fine — the file name comes from the
  Terrain Builder export — but they break shell and batch tooling and several binarize scripts.
  Rename the file and the `model` string together.
- Keep a class for every piece `.p3d` and check the `model` string against the file name: a
  piece whose class is missing or whose path has a typo does not show up in the class lists that
  config-driven tools read. Loading a model by path, with no class, also exists —
  `g_Game.CreateStaticObjectUsingP3D(...)` (`3_game/global/game.c:680`, used by the object spawner
  at `3_game/objectspawner.c:44`) — so a classless model is not unloadable in general.
