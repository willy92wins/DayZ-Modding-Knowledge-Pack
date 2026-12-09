# Audio tree layout of a large sound pack

What a full character/weapon sound replacement looks like on disk, measured on one 1.30 map
mod (2026-12-08): counts, byte sizes and the naming convention per family. Useful when sizing
or naming a pack — the numbers are this mod's, the conventions are the ones the vanilla sound
system looks for.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## Size and shape

13,489 `.ogg` under `core2/audio/overrides/` (114.8 MB, 109.5 MiB; median file 6.6 KiB):
`Characters/` 6,616 — movement 4,806, actions 1,612, voice 118, throw 80 — then
`remotevoice/` 3,695, `weapons/` 2,300, `ai/` 644, `environment/` 234. One config file per
family points the sound shaders at those paths; the footstep one alone is 8,535 lines (Moon:
core2/audio/overrides/Characters/movement/footstep/config.cpp:1-60).

## Footsteps

Layout: `footstep/<surface>/{bare,shared,boots,sneakers}/<action>erc[_heel|_toe|_thump]_1..8.ogg`
— eight samples per (surface, footwear, action) triple, all listed in one `samples[]` entry of
the shader, which is what makes a step sound varied without extra shaders (Moon:
core2/audio/overrides/Characters/movement/footstep/config.cpp:40-48). A second pass for clutter
sits in `footstep/additional/{branches,creakes,dirt_stones,stones}/add_1..16.ogg`. Most surface
directory names are the `soundEnviron` string of a `CfgSurfaces` entry
(`concrete_ext`, `gravel_small_ext`, `metal_thick_ext`), so the directory name is not free: it
is the key a terrain surface resolves to.

`footstep/shoes/shared/empty.ogg` is a 4 KB file of silence — point a set at it when a state
must play nothing at all instead of muting a sound that already started.

## Remote voice, interiors and doors

`remotevoice/Characters/voice/<voice>[_state]/<event>_1..N.ogg`, one folder per voice and per
helmet state (a `_gasmask` / `_greathelmet` / `_motohelmet` folder next to the bare one), with
the event names matching the voice event ids documented in `knowledge/DAYZ_TECHNICAL_NOTES.md`
(`cough_1..8`, `blow_fireplace_1..8`, `Drowning_1..7`, …). Interiors are not one flat pile:
`environment/buildings/doors/<family>/` is keyed by what makes the sound — `MetalGate`,
`MetalJail`, `bunker`, `car`, `MetalContainer`, the `wood` set — with a sibling
`environment/buildings/power_station_bunker/`, and `doors/` at the root of the overrides carries
its own config that re-points the shaders at those families instead of duplicating samples.
