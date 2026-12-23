# DayZ environment & infra (L2)

DayZ workflow infrastructure data. Applies to any mod, not
specific to Crate or LFPowerGrid. Adopted from Agentic-Z 2026-05-04 and
verified against the local vanilla tree.

This file was extracted from CLAUDE.md (2026-05-09) to keep the main
file below the sweet spot of ~300 lines. Load on-demand when
a task touches DayZ infra (build, deploy, server config, terrain).

## Drive and mod layout

- **`P:\` IS A SYMLINK TO `<dayz-projects>\`** (already
  documented in "Path cheatsheet"). DayZ Tools / AddonBuilder / Buldozer
  require the work drive as `P:\`.
- **`P:\Mods\` must be a directory junction to the `!Workshop\` of the installed DayZ**
  (not a normal folder). The engine and the Launcher read mods from
  `<DayZ install>\!Workshop\`. The junction allows deploying PBOs like
  `P:\Mods\@<ModName>\Addons\<ModName>.pbo` and having them land where the engine
  looks for them:

  ```cmd
  cmd /c mklink /J P:\Mods "C:\Program Files (x86)\Steam\steamapps\common\DayZ\!Workshop"
  ```

  Does not require admin. Verify before every PBO build. If `P:\Mods\` exists
  as a normal folder, it must be deleted first (`rmdir /S /Q`).
- **Vanilla data candidates on `P:\`**: `P:\dz`, `P:\DZ`, `P:\dta` — the first
  that exists is the right one. Verified: on this machine `P:\dz` and `P:\DZ` exist.
- **Mod source convention**: `P:\<ModName>\` as a junction to the actual
  editable folder (typically outside OneDrive if you want to avoid the OneDrive
  race rule). AddonBuilder reads from `P:\<ModName>\`, you edit in the actual
  folder, and `$PBOPREFIX$` resolves relative to `P:\`.
- **Mod naming**: `[A-Za-z][A-Za-z0-9_]{0,63}`. **No hyphens** (the name
  doubles as a C-style identifier in `CfgPatches`). `Mi-Mod` does not parse, use
  `Mi_Mod` or `MiMod`.

## Mandatory diag binary for iteration

- **Client and server must be `DayZDiag_x64.exe`**, NOT retail binaries.
  Reason: with `-filePatching` (needed for the engine to read raw `.cpp`/`.c` from
  source) the retail client (`DayZ_x64.exe`) hangs past-loading-screen, and a diag client
  only joins a diag server. The retail server does load with the flag on Windows (1.30.164423;
  `dayz-test-ingame`, "Headless retail server as parity term"). The same `DayZDiag_x64.exe`
  runs in client or server mode depending on whether you pass `-server` or not.
- **DayZ Server install (Steam appid 223350) is NOT needed for iterating** — only
  for initial bootstrap of the mission template (e.g. `dayzOffline.chernarusplus`).
  After copying it to the workspace, it can be uninstalled.
- **Client display flags**: `-window`, `-x=<width>`, `-y=<height>` — useful
  for iterating without fighting fullscreen ultrawide. Convenient default: 1920x1080
  windowed.

## `serverDZ.cfg` — `allowFilePatching = 1;` obligatorio

If the client connects with `-filePatching` and the server does NOT have
`allowFilePatching = 1;`, BattlEye rejects with code `0x00020005`:
*"The server does not support the client's current filePatching setting"*.

```
// serverDZ.cfg
allowFilePatching = 1;
```

It is only lowered to `0` when deploying the server to real production (no live
script iteration).

## VPP AdminTools — admin access in dev (`vppDisablePassword`)

Recurring problem: VPP asks for password when activating admin mode (End key) and
rejects it even if the SteamID is in `Permissions\SuperAdmins\SuperAdmins.txt`.
Verified by extracting VPP source (`PermissionManager.c`, `missionServer.c`,
2026-06-09):

- Superadmins are read from `<profile>\VPPAdminTools\Permissions\SuperAdmins\SuperAdmins.txt`
  (one per line). The root `SuperAdmins.json` is from the old version — it is not used.
- The **Steam API key is NOT required** for superadmin (empty `SteamAPI.json` is
  non-fatal; the "Adding Super Admin" log precedes the SteamAPI error).
- Login = `SHA256(password)` vs `Permissions\credentials.txt` (≤32 chars → VPP
  hashes and rewrites it on boot; ==64 chars → uses it as direct hash). After match,
  `EnableToggles` uses `HasUserGroup`, which returns true for superadmins.

**Solution for dev (the good one — do not fight with credentials.txt):** in `serverDZ.cfg`:

```
vppDisablePassword = 1;
```

`missionServer.c:14` → `if (ServerConfigGetInt("vppDisablePassword")>0) DisablePasswordProtection(true)`
→ VPP asks for no password; superadmin (SteamID in SuperAdmins.txt) enters directly.
Default VPP keybinds: `kHome`=Open Menu, `kEnd`=Toggle Admin (rebindable under
Options→Controls if client profile was regenerated without them).

## Canonical invocation commands

**AddonBuilder** (build PBO):

```cmd
AddonBuilder.exe P:\<ModName> P:\Mods\@<ModName>\Addons ^
    -prefix=<ModName> -temp=P:\temp\<ModName> [-clear]
```

`-clear` wipes target dir before building (useful in large refactors /
chasing stale assets).

**Verified build gotchas (added 2026-06-10, LFGungame session):**

- **AddonBuilder cleans its `-temp` BEFORE copying** ("Clearing temp folder" in its log) and
  the default is `P:\temp\<mod>`. `P:\temp` and `P:\TEMP` are the SAME path (Windows
  case-insensitive): source staging under `P:\TEMP\<X>` with `-temp=P:\temp\<X>`
  causes AddonBuilder to DELETE the entire staging and fail with "Copy failed" (and exit 0 on
  some error paths — log is the truth, not exit code). NEVER place staging
  or sources under `P:\temp\*` / `P:\TEMP\*`.
- **Without `-clear` the sync of `-temp` is INCREMENTAL and can serve STALE source** (added
  2026-06-18, LFPowerGrid perf-audit session). Only with `-clear` does AddonBuilder log
  "Clearing temp folder"; without it, it does incremental "Syncing folders" and a changed `.c`
  may NOT be re-copied. Real case: `LFPG_DeviceInspector.c` kept a ~2-month copy
  in `P:\temp\LFPowerGrid\` → each build (packonly and binarize) packed old code,
  diag compiled the old version, and an applied fix verified on disk "did not take"
  during several rebuilds. Filepatching did NOT save the case (did not overwrite `.c` files in
  the PBO with loose ones from work drive). Canonical symptom: compilation error that
  persists identically after editing + verifying source. Mitigation: `dayz-test.ps1` now
  deletes `P:\temp\<Mod>` before each build; manually, use `-clear` or delete temp.
- **CfgConvert `-dst` fails SILENTLY (exit 0, no output) with quoted args** via
  `Start-Process -ArgumentList` (nested quotes). Reliable pattern: `-WorkingDirectory`
  in config folder + RELATIVE paths without quotes
  (`-bin -dst config.bin config.cpp`). ALWAYS validate output by
  timestamp+exact location, not by "a file with that name exists" (LL-135: a
  config.bin from 2024 in cwd almost ended up inside the day's PBO).
- **Pack-only pipeline validated in-game (LFGungame, RPT 06-02)** for pure script
  mods: (1) clean copy of sources WITHOUT `*.pbo`/`*.bisign` (robocopy `/XF`); (2)
  `CfgConvert -bin -dst config.bin config.cpp` and remove `config.cpp` + `mod.cpp` from
  staging (deployable PBO does NOT include them; `mod.cpp` goes loose in `@Mod\`); (3)
  `FileBank.exe -property prefix=<Mod> -property "product=dayz ugc" <folder>` → generates
  `<folder>.pbo` alongside. Verification: parse header (properties + file list
  vs previous validated PBO) + binary grep for new symbols + signature
  `\0raP` of config.bin. FileBank does NOT compile `.c` — first real compile-check
  is startup RPT.

**Server diag**:

```cmd
DayZDiag_x64.exe -server ^
    -config=workspace\_server\maps\<map>\serverDZ.cfg ^
    -profiles=workspace\_server\maps\<map>\profiles ^
    -mission=<absolute-path-to-mission-template> ^
    -mod=@Mod1;@Mod2 ^
    -filePatching -port=2302
```

**Critical**: `-mission=<absolute path>` must be absolute. If omitted, engine
looks in binary `mpmissions/` (does not exist in DayZ install) and server
boots with empty mission → log says *"Mission script has no main function.
PlayerConnect will stay disabled"*.

**Cliente diag**:

```cmd
DayZDiag_x64.exe -profiles=workspace\_server\!ClientDiagLogs ^
    -mod=@Mod1;@Mod2 -connect=127.0.0.1 -port=2302 -filePatching
```

`-profiles=` pointing to a dedicated folder contains all diag artifacts
(Users/, DataCache/, BattlEye/, RPT, script.log) in one place.

## Mission templates — canonical aliases

| Short alias | Mission folder |
|---|---|
| `chernarus` | `dayzOffline.chernarusplus` |
| `livonia` | `dayzOffline.enoch` |
| `sakhal` | `dayzOffline.sakhal` |
| custom | actual folder name (e.g. `dayzOffline.namalsk`) |

## Optional environment variables (resolvers)

In case your install lives outside Steam defaults. Resolution order: env var
→ registry (Tools only) → common fallback.

| Variable | Points to | Used by |
|---|---|---|
| `DAYZ_TOOLS_PATH` | DayZ Tools install root (parent of `Bin\AddonBuilder\AddonBuilder.exe`) | Build, preflight |
| `DAYZ_GAME_PATH` | DayZ game install (with `DayZ_x64.exe` and `DayZDiag_x64.exe`) | Launch-test |
| `DAYZ_DIAG_PATH` | Direct path to `DayZDiag_x64.exe` | Launch-test (override) |
| `DAYZ_VANILLA_DATA_PATH` | Folder with extracted vanilla (`P:\dz`, `P:\DZ`, `P:\dta`) | Preflight, lookup configs |
| `DAYZ_WORK_DRIVE` | Folder to mount as `P:\` | Mount script |

## Texturas — sufijos requeridos

Textures referenced in `.rvmat` and `config.cpp` must use canonical
suffixes. ImageToPAA validates this when converting from PNG/TGA. Textures in
**power-of-two dimensions** (1024x1024, 512x512, etc.).

| Suffix | Purpose |
|---|---|
| `_co` | Color (diffuse) |
| `_nohq` | Normal map |
| `_smdi` | Spec/mask |

## `.p3d` named properties — the ones that matter

Set en Object Builder via *Edit → Named Properties*:

| Property | Typical value | Purpose |
|---|---|---|
| `autocenter` | `0` | Items in hand: grip point is NOT recentered when loading model |
| `mass` | (kg) | Geometry LOD: physics weight |
| `mapType` | `building`, `vehicle`, etc. | Icon shown on in-game map |
| `class` | `house`, `car`, etc. | Engine behavior category |
| `damage` | named selection | Defines damage zone |

## Server / Central Economy — archivos relevantes

Standard layout under `<mission>/`:

| File | Function |
|---|---|
| `init.c` | Server-side mission entrypoint. Mandatory `main()` (if missing → "PlayerConnect will stay disabled" in RPT) |
| `cfgeconomycore.xml` | CE structure (points to type files) |
| `db/types.xml` | Spawn rates, lifetimes, locations |
| `db/events.xml` | Custom dynamic events (heli crashes, infected hordes, etc.) |
| `cfgeventspawns.xml` | Event spawn positions |
| `cfgspawnabletypes.xml` | Items appearing as event content |
| `cfggameplay.json` | Runtime tuning (movement, stamina, environment) |
| `cfgweather.xml` | Weather config (XML: `<weather reset= enable=>` + overcast/fog/rain/wind/storm). NOT `.json` (erratum corrected 2026-07-06 against DayZ wiki:Weather_Configuration) |
| `db/globals.xml` | CE global variables |
| `mapgroupproto.xml` + `mapgrouppos.xml` | Loot tier locations (military, residential, etc.) |
| `storage_1/` | Active persistence. **Backup BEFORE touching economy.** |

## BattlEye — most common kick codes

| Code | Typical cause | Fix |
|---|---|---|
| `0x00020005` | filePatching mismatch | `allowFilePatching = 1;` in serverDZ.cfg |
| `0x00010002` | Mismatched mod signatures | Rebuild PBO with AddonBuilder, verify `.bisign` |
| Public Variable Restriction | BattlEye filter detects unexpected sync | Whitelist in `publicvariable.txt` |

## When the RPT cites that a script fails

- `script_<date>_<time>.log` → script side errors (compile + runtime). On the retail server the RPT
  repeats its `SCRIPT` lines as well (server RPTs of 1.29.163047 and 1.30.164200, read 2026-11-09),
  so a script error shows up in both
- `<server>.RPT` / cliente RPT → engine-side errors (missing assets, malformed
  configs, access violations)
- `crash_<date>_<time>.log` → **excepciones manejadas, NO segfaults reales** (los
  crashes hard generan dump separado)

## Tooling realities

- **DayZ does NOT have a unit test runner for Enforce Script.** The quality lever
  is strict adherence to `dayz-enforce-script-reference` (style guide +
  pitfalls). Hence R5 (batch in-game tests) — each iteration is expensive
  (rebuild PBO ~30s + connect ~30s + scenario setup 1-3 min).
- **`shutil.rmtree` on Windows recurses INSIDE junction targets.** If you have
  `P:\<Mod>\` pointing to external source and you run `rmtree(P:\<Mod>)`, it wipes out
  external source. To delete junctions: `cmd /c rmdir <junction>`
  (does not recurse, only deletes link).

## Terrain / map (quick reference)

Basic pipeline:

| File / step | Function |
|---|---|
| Heightmap (`.png` / `.xyz`) | Terrain elevation |
| Satellite map | Large terrain texture color |
| Mask map | Surface assignment per pixel |
| `layers.cfg` | Layer config — which surface maps to which mask color |

## Caveats for this machine (added 2026-06-11, LFSlidingFloor session)

- **DayZServer standalone (Steam, app 223350) does NOT complete mission loading on this machine EVEN IN PURE VANILLA**: hangs after loading configs, no error in logs, and dies ~6 min later with -freezecheck ("Termination successfully completed"). 4 verified runs 2026-06-10. For local tests ALWAYS use DayZDiag route (skill dayz-test-ingame; per-mod tools in `<Mod>_dev\tools\`). Its mpmissions folder remains useful as mission source for diag absolute -mission. **Not reproduced on 1.30 (2026-11-10):** on the same machine the retail DayZServer 1.30.164289 passed Steam init, loaded a copy of the vanilla mission and ran until a test mod asked it to exit, with a `serverDZ.cfg` that sets `instanceId` (without it the server counts down `termination in: 10` and exits: `dayz-test-ingame` SKILL.md, `instanceId` bullet).
- **Parsing of -mod in standalone DayZServer**: embedded quotes in paths with spaces SPLIT the value (treats `"C:\Program` as mod name; symptom: `ANIMATION (E): Can't load "C:\Program...`). DayZDiag with ENTIRE -mod token wrapped in outer quotes does accept absolute paths with spaces separated by semicolons. General fix: junctions without spaces (mklink /J) and paths relative to working dir.
- Junctions created 2026-06-10 in DayZServer folder: `@CF` and `@VPPAdminTools` pointing to client !Workshop (for deprecated Steam server .bat; diag flow does not need them).

