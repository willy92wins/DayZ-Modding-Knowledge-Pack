# World lighting — `LightingNew`, runtime reload and scripted darkness

Three things a mod can do to the light of a map without re-authoring the terrain: reload the
whole `LightingNew` table from a text file while the game runs, write that table by hand (it is
28 phase keys, not one), and drive a darkness ramp from script over three engine channels. Read
from a 1.30 map mod offline (2026-12-08); the engine-side effect of each call is described as
the mod's scripts show it, and no in-game measurement is claimed.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## `WorldLighting` is the hook: reload the table without touching the map

`WorldLighting` is the 3_Game class that picks the lighting table; override
`SetGlobalLighting(int lightingID)`, call `super`, and then
`GetGame().GetWorld().LoadNewLightingCfg("<pbo>\core\lighting\lighting_CustomNight.txt")`. The
table is loaded from a `.txt` inside the PBO, with no edit to the map's `CfgWorlds` and no mission
restart (Moon: core/scripts/3_Game/WorldLighting.c:1-10). Vanilla calls `SetGlobalLighting` when the
gameplay config reaches the client (`OnGameplayDataHandlerSync` → `UpdateLighting`,
`4_world/entities/manbase/playerbase.c:6047-6063`), not on a day/night phase change.
Nothing else in the mod references that file, so this override is the only, and therefore strong,
link to it — the pattern to copy is "one override, one file, reloaded whenever vanilla calls `SetGlobalLighting`".

## What one `LightingNew` table contains

The table has 28 keys: 17 clear — `C_Night`, `C_Astro1..3`, `C_Nautical1..3`, `C_Civil1..3`,
`C_Day0/4/8/12/16/35/60` — and 11 overcast `O_*` with `overcast = 0.65`. Per key: `height = 0`,
`sunAngle` running from -18 to 60 with the key, `sunOrMoon` (0.0 in the night key, 0.5 at the
first astro key, 1.0 from there on), `diffuse[]`, `bidirect[]` (comment in the file: "opposite of
diffuse"), `ambient[]`,
`groundReflection[]`, `sky[]`, `desiredLuminanceCoef = 1.4`, `EVMin = -3.2` / `EVMax = 2.2`,
`filmGrainIntensity`, `spaceIntensity`, `starsIntensity` (Moon:
core/lighting/lighting_CustomNight.txt:9-38,485-511). `atmosphereIntensity = 0.0` switches off
atmospheric scattering, and it is what this table relies on to keep the sky black in full light.
The keys a given phase
does not use are switched off with a `#define UNUSED_PARAMS` block at the top of the file —
`luminanceRectCoef`, `rayleigh[]`, `mie[]`, `cloudsColor[]`, `swBrightness` — instead of being
deleted, so every phase keeps the same shape (Moon: core/lighting/lighting_CustomNight.txt:1-7).

## Scripted darkness over three channels

Three independent controls, one knob:

- `g_Game.SetEVValue(exposure)` — exposure.
- `g_Game.GetWorld().SetUserLightingLerp(level)` — blend of the light table.
- `s_Requester.SetEyeAccommodation(acco)` on the `PPERUndergroundAcco` requester taken from
  `PPERequesterBank.REQ_UNDERGROUND` — the same "eye accommodation" the underground system uses.

All three are driven from a single 0..1 fraction: `exposure = zoneExposure * frac`,
`level = zoneLevel * frac`, `acco = 1 - frac * (1 - zoneAcco)`; the fraction moves towards its
target by `timeslice / fade` and each channel is written only when it moved more than 0.002,
which is what keeps it cheap per frame (Moon: moonlight/scripts/4_World/MoonDarkness.c:205-250).
Total darkness at the map's arrival area is `(-3.3, 0.0, 0.3)` — exposure, level, accommodation
(Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:34-36) — pushed in as the storm fraction
while the player is down there (Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:366-379), and
clearing it is `SetStormFraction(0, 0, 0, 1.0)` (Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:550).

Two consequences worth knowing before copying it: the requester is created lazily on the first
accommodation change and must be `Start()`ed, and the same manager carries a storm fraction, so
"dark because of weather" and "dark because of being underground" are one interpolated value
rather than two systems competing for the exposure setting.

The zone-side design that sits on top of these three setters — config schema, per-player ring
fraction, sampler period, turning off vanilla's own underground detection — is documented in
`skills/dayz-underground/SKILL.md` ("Simulated underground: darkness by zone"). This note is the
API; that one is the system.
