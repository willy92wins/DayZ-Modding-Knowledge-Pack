# Generating a terrain's navmesh with dayzmake

A custom terrain needs its own `.nm`, and a new one after every change of the terrain or its objects: infected, animals
and eAI walk by it. The game gives the geometry only from a running `DayZDiag_x64.exe`; dayzmake (>= `v3.2.5`) builds
the file from that. Tools `navmesh_probe`, `navmesh_generate`, `navmesh_info` of `dayzmake mcp`
(`_shared/dayzmake-mcp.md`), or `dayzmake navmesh probe|generate|info`.

Source: dayzmake v3.3.1, guide *Navigation meshes for a terrain mod* (https://bzed.github.io/dayzmake/), whose author
ran it on Linux under GE-Proton11-1 with DayZ 1.30, not on Windows. This Pack ran only `navmesh_info` and a
`navmesh_probe` without a server (2026-12-24). Read the guide for the full command lines.

## 1. Start the data server

Run `DayZDiag_x64.exe` of the **client** install with `-server -startNavmeshDataServer`, your terrain in `-mod=`, a
`-port=` that is not 2302, and `-config=`, `-mission=` and `-profiles=` in a folder of your own outside the install.

- The mission is a **complete copy** of the terrain's mission in which only `init.c` is replaced by an empty
  `void main() {}`. A folder with only `init.c` makes the server exit after about 7 seconds.
- The config has `verifySignatures = 0;` and `BattlEye = 0;`.
- The mod must be inside the DayZ folder (a symlink; remove it afterwards). Under Proton give the other paths as
  `Z:\...`.
- The data port is always 36533, so one such game per machine. Starting a game is the user's machine and memory: say so
  first.

## 2. Wait until it is ready

The port opens after about 25 seconds and drops connections while the world loads. Call `navmesh_probe` until it
answers **twice** in a row, and check that the world size it prints is the one of your terrain.

## 3. Generate, small first

```text
navmesh_generate {"range": "0,0,2,0", "target": "/abs/test.nm"}
navmesh_generate {"target": "/abs/mymap.nm", "record": "/abs/mymap.dzgeo", "checkpoint": 2000}
navmesh_info     {"source": "/abs/mymap.nm"}
```

- A whole map takes minutes to hours and the MCP call returns only at the end. For a full map use the CLI in the
  background; use the tool for a `range`.
- The mesh is written even when tiles failed; the call then reports an error that lists them. Continue with
  `base` + `skip_existing` + `force`, and keep all other options the same.
- After a local change rebuild only its tiles: `base` = the old file, `range` = the tiles, `force`.
- `record` keeps the geometry, so another door state or a later dayzmake needs no game (`capture`). For a whole map it
  can be tens of gigabytes; it does not belong in the PBO.
- `navmesh-seed` (island filter skipped) is normal for a small range and wrong for a full map: the seed must be a
  walkable spot.
- Keep one connection per `DayZDiag_x64.exe`. Leave `doors`, `no_links` and `sea_level` alone without a reason.

## 4. How far to trust it

The author of dayzmake rebuilt the central half of Badlands from a live capture and compared it with the shipped mesh:
52,381 of 52,441 inner tiles were byte-identical, leaving out the polygon flags and the link array. So a difference to
the old file usually has a cause in the data:

- Objects with moving parts are captured in the pose of that moment (44 of the 60 tiles: animated towers). Two
  captures differ there; that is not a fault of the build.
- Door objects or trees can arrive in another order (9 tiles). A few jump or climb links differ (8 tiles, dayzmake
  issue #127; one tile counts twice).

The edges of the map, whole maps and other terrains are not covered by that, so look at your own mesh in the game.

## 5. Ship and check

Copy the file to the path in `navmeshName` of the world's `CfgWorlds` class, build the PBO (`.nm` is copied as it is),
boot, and look for `Unable to load navmesh` in the log. Then watch infected walk in the changed area: a file that loads
is not yet a good mesh. What changed against the old file, tile by tile: `tools/dayz-navmesh-compare`. The format:
`knowledge/dayz-navmesh-format.md`; the config class: `knowledge/dayz-cfgworlds-reference.md`.
