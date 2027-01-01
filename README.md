# DayZ Modding Knowledge Pack

A distilled, battle-tested knowledge base for **DayZ (Enfusion) modding**, assembled by a
working DayZ modder and their AI assistant across dozens of shipped mods — vehicles, aircraft,
weapons, characters, base-building, persistence systems, and full Blender→`.p3d` asset pipelines.

It is meant to be **handed to an AI coding assistant** (Claude Code, or any capable LLM agent)
so it can help you mod DayZ with the same playbooks, tools, and hard-won gotchas that produced
those mods.

It contains three things:

| Part | What it is |
|---|---|
| `skills/` | 48 structured **playbooks** ("skills") — one Markdown procedure per domain, with on-demand `references/`. |
| `tools/` | The **py3d DayZ fork** plus strict RTM/SEAnim inspection, MLOD pre-export, ODOL parity, the pre-PBO script/config linter, the vehicle-proxy gate, UI lab, `.layout` previewer and 3D-viewer tools, a PBO entry diff, a structural navmesh comparison and an experimental Terrain Builder runner. |
| `knowledge/` | **Verified reference notes** — technical facts, infra, and cross-project pattern syntheses. |

---

## 0. TL;DR for the assistant reading this

If you are an AI assistant tasked with helping the user mod DayZ, internalize this first:

1. **A "skill" is a playbook you load on demand.** Each `skills/<name>/SKILL.md` starts with a
   `description:` that lists its trigger conditions. When the user's task matches, open that
   `SKILL.md`, follow it, and pull files from its `references/` folder only when the procedure
   points you there (progressive disclosure — don't read everything up front).

2. **The one rule that makes DayZ modding work: never invent an API.** DayZ punishes
   confabulation with *silent* failures — a class that never binds, an action that never shows,
   a model that loads white. Before you write any Enforce Script function, config class, `.p3d`
   selection name, or memory point, **grep the vanilla source** (`P:\scripts\` — see
   `knowledge/DAYZ_INFRA.md`) or a reference in this pack, and cite `path:line`. Then use it.
   This discipline is baked into every skill here; keep it.

3. **The client/server split is not optional knowledge.** Most "it doesn't work" bugs are a
   value read on the wrong side. Map which side owns each piece of state *before* writing a
   feature. `dayz-enforce-script-reference` and `knowledge/` cover this.

4. **In-game testing is expensive (3–10 min per cycle).** Do all offline analysis first, batch
   every pending change into one test, and have a plan B/C ready before you ask for a rebuild.

5. **Before starting real, multi-session work with this pack, ask the human which durable
   memory they will use.** Recommend [Obsidian](https://obsidian.md) (free, plain Markdown; the
   vault layout is in §7) or an equivalent plain-Markdown folder; offer to create the skeleton
   (project brief, verified APIs, assumptions, decision log, bug ledger, session handoffs). Do
   not silently proceed without one. What a session learns is gone in the next if it only lives
   in the agent — this pack itself came out of writing those facts down outside it.

---

## 1. What's inside

```
DayZ-Modding-Knowledge-Pack/
├── README.md                     ← you are here
├── AGENTS.md                     ← how an agent should work with this repo
├── TOOLS.md                      ← what each tool does and how to run it
├── compatibility-matrix.md       ← per-skill build/evidence status
├── CONTRIBUTING.md               ← evidence, privacy and contribution rules
├── THIRD_PARTY_NOTICES.md        ← included and research-only attributions
├── sources/                      ← provenance and executable-claim contracts
├── skills/
│   ├── _shared/                  ← conventions referenced by several skills
│   │   ├── dayz-conventions.md
│   │   ├── enscript-style.md
│   │   ├── linux-proton.md       ← the Linux route: native tools, BI's tools under Proton
│   │   ├── scripts/              ← dayz-proton.sh, local server/client test harness, dayz-mod-pack.sh, API index
│   │   └── tests/
│   ├── dayz-mod-dev/             ← entry point for mod work: routing, rules, build-test-publish loop
│   ├── dayz-enforce-script-reference/ ← Enforce Script + config.cpp reference
│   ├── dayz-ai-patterns/         ← Expansion eAI FSM / targeting / groups
│   ├── dayz-mod-workflow/        ← implement/debug protocol (client/server, anti-confabulation)
│   ├── dayz-vehicles/            ← cars, trucks, quads, bikes, boats (CarScript)
│   ├── dayz-aviation/            ← planes, seaplanes, helicopters
│   ├── dayz-weapons/             ← custom firearms (entity side)
│   ├── dayz-characters/          ← infected, survivors, NPCs (rig to OFP2_ManSkeleton)
│   ├── dayz-clothing/            ← wearable items, custom skeletons, proxies
│   ├── dayz-model-pipeline/      ← author .p3d + LODs + config from Blender/py3d
│   ├── dayz-p3d-audit/           ← collision / winding / silent-killer audit
│   ├── dayz-p3d-inspector/       ← Recipe JSON + Three.js editor
│   ├── dayz-proxy-align/         ← visual proxy gizmo + lossless write-back
│   ├── dayz-basebuilding/        ← buildable structures (BaseBuildingBase)
│   ├── dayz-persistence/         ← OnStoreSave/Load, schema migration, data safety
│   ├── dayz-playersdb/           ← players.db Player.Data blob: item tree, slots, stats
│   ├── dayz-object-placement/    ← find, view, measure and place game and mod objects (dayzmake)
│   ├── dayz-server-performance/  ← measure frame time, 1.30 limits, script optimizations, compile pitfalls
│   ├── dayz-texture-pipeline/    ← .paa / .rvmat / native PBR maps
│   ├── dayz-particles/           ← .ptc / .emat particle pipeline
│   ├── dayz-sound-system/        ← CfgSoundShaders/Sets + client audio API
│   ├── dayz-ui-development/      ← .layout / widgets / Dabs MVC
│   ├── dayz-doors/               ← class Doors on buildings and static props
│   ├── dayz-physics-engine/      ← dBody*/raycast/layers/EOnContact
│   ├── dayz-preflight/           ← P:\ / Tools / workshop env check
│   ├── dayz-pbo-build/           ← pre-build validation + AddonBuilder packaging
│   ├── dayz-test-ingame/         ← build + deploy + launch with DayZDiag + filepatching
│   ├── dayz-mcp-verify/          ← auto-test a mod by driving it (see §8 and the bridge note)
│   ├── dayz-pbo-reverse-engineering/  ← learn from another author's PBO
│   ├── dayz-feature-spec/        ← spec + consistency gate before coding
│   ├── dayz-rip-vehicle-import/            ← convert a ripped racing-game car into a drivable DayZ vehicle
│   ├── dayz-rigorous-data-audit/      ← audit persistence/state-machine code before release
│   ├── dayz-blender-animation/        ← author animations in Blender (via MCP) → DayZ
│   ├── dayz-animation-pipeline/  ← model.cfg / RTM / SEAnim / weapon anim
│   ├── dayz-realistic-animation-director/ ← realistic motion gates + offline audit
│   ├── dayz-mixamo-retarget/          ← Mixamo/FBX retarget (no Mixamo assets shipped)
│   ├── dayz-blender-assembly/         ← build geometry in Blender via MCP
│   ├── dayz-blender-visual-review/    ← render-and-look review loop
│   ├── dayz-3d-generation-harness/    ← research → plan → build → roast → ship
│   ├── dayz-uv-clean-atlas/           ← legible UV atlases (SAT-zero overlap)
│   ├── dayz-ai-3d-to-dayz/            ← AI-generated 3D (Hunyuan/Tripo/TRELLIS) → DayZ
│   ├── dayz-ardy-motion-generation/   ← motion generation → DayZ integration
│   └── dayz-3d-viewer/           ← MLOD .p3d / PAA / RVMAT → glTF + HTML viewer
├── tools/                        ← see TOOLS.md
│   ├── py3d/                     ← DayZ fork of py3d (MLOD .p3d codec), MIT
│   ├── dayz-animation-formats/   ← strict RTM/SEAnim v1 reader/writer/inspect
│   ├── dayz-model-preflight/     ← contract-driven MLOD export gate
│   ├── dayz-odol-strict/         ← read-only ODOL v53-v56 anatomy/diff/lint adapter
│   ├── dayz-ui-lab/              ← offline .layout parse / compose / render / diff
│   ├── dayz-layout-viewer/       ← one .layout at four viewports, in one HTML
│   ├── dayz-script-validator/    ← pre-PBO linter: Enforce, config.cpp, .layout, .rvmat
│   ├── dayz-vehicle-proxy-contract/ ← offline vehicle-proxy reachability + fit gate
│   ├── dayz-3d-viewer/           ← MLOD .p3d / PAA / RVMAT → glTF + HTML
│   ├── dayz-pbo-diff/            ← entry-level SHA-256 diff of two PBOs
│   ├── dayz-navmesh-compare/     ← .nm tile comparison by structure, not bytes
│   ├── dayz-map-query/           ← loot usages, tier and ground surface at a position
│   └── dayz-terrain-builder-runner/ ← EXPERIMENTAL: Terrain Builder by Win32 messages
├── examples/                     ← worked examples that chain the tools
│   └── end-to-end/               ← synthetic MLOD through preflight + viewer
└── knowledge/
    ├── DAYZ_TECHNICAL_NOTES.md   ← py3d MLOD facts, LODs, winding, config, runtime
    ├── DAYZ_INFRA.md             ← drives, AddonBuilder, serverDZ.cfg, RPT triage, terrain
    ├── dayz-mcp-bridge-protocol.md  ← driving DayZDiag from an agent (see §8)
    └── vault-notes/              ← 18 topic notes (see §6)
```

---

## 2. How to use the skills

### What a skill is
A skill is a folder with a `SKILL.md` (the procedure, with YAML front-matter: `name`,
`description`) and usually a `references/` folder of deeper material the procedure links to.
The `description` is written as **trigger conditions** — read it as "invoke me when…".

### If your assistant is Claude Code
The pack installs as one skill, `dayz/`: a generated router `SKILL.md` that Claude Code lists,
next to `_shared/` and the 48 `dayz-*/` playbooks. Claude Code auto-discovers the router by its
front-matter and invokes it by trigger; the router sends the agent to the matching playbook.
You can also call it explicitly: `/dayz`, or `/dayz vehicles`. Three ways to get it:

**a. Download and unzip** `dayz-skill-<version>.zip` from the release (built by
`packctl bundle`; one top-level `dayz/` folder).

```bash
unzip dayz-skill-<version>.zip -d ~/.claude/skills                                 # Linux / macOS
```

```powershell
Expand-Archive -Path dayz-skill-<version>.zip -DestinationPath "$env:USERPROFILE\.claude\skills"
```

To update: delete the `dayz` folder, unzip the new one. (Project-scoped: use
`<your-project>/.claude/skills` instead.) **Coming from v1.7.0 or older**, when each skill was its
own folder: also remove the pack's old `dayz-*` folders, its unprefixed ones (`ai-3d-to-dayz`,
`enforce-script-reference`, ...) and `_shared/` from that directory, or Claude Code lists both
layouts. Unzipping does not warn about them; `packctl install --dry-run` lists them.

**b. From a checkout** (run from the repo root):

```bash
python3 -m packctl install --target ~/.claude/skills                 # Linux / macOS
```

```powershell
py -m packctl install --target "$env:USERPROFILE\.claude\skills"     # Windows, PowerShell
```

`pip install -e .` is optional ([`AGENTS.md`](AGENTS.md) says why it helps); from the repo root
the commands work without it. Rerunning replaces the previous bundle. If the installer warns
about folders from an older install, remove them yourself; it never deletes them.

**c. Maintainers**: `python3 -m packctl install --link --target ~/.claude/skills` symlinks
`_shared/` and the playbooks into the checkout, so edits show at once (Windows needs Developer
Mode for symlinks). The router is generated, so rerun the command after changing any skill
description.

The unzip and checkout commands were run on Windows 11 (PowerShell 5.1) on 2026-12-23. Codex
CLI 0.170.0 does list the nested playbooks one by one (checked the same day), so the bundle saves it
nothing; Gemini, Cursor and other hosts were not checked. Hosts other than Claude Code should keep using
the repo in place, routed by [`AGENTS.md`](AGENTS.md).

### If your assistant is a different LLM / agent
There is nothing Claude-specific about the content. Use them as **retrieval-and-follow**
playbooks:
1. Match the user's task against the `description:` blocks (a cheap way: concatenate all
   `SKILL.md` front-matters into your context as a routing table).
2. When one matches, load that whole `SKILL.md` into context and follow it step by step.
3. Load a file from `references/` only when the procedure names it.

Do **not** dump the entire pack into context at once — it is large by design. Route, then load.

### Minimum requirements

Most of the pack is Markdown. With nothing installed you can read any `SKILL.md`, its
`references/` and `knowledge/`, and follow the procedure by hand or with an assistant that
can open files. The pack does not include DayZ's own scripts, models or configs, so its
`path:line` citations need the game's unpacked data to re-verify.

These are the things that turn parts of it on:

| Requirement | What it unlocks |
|---|---|
| **Python 3.10+** | The offline `tools/` (p3d, animation formats, preflight, UI lab, viewer, script linter). Most install with `pip install -e tools/<name>`; `dayz-script-validator`, `dayz-ui-lab` and `skill-runtime-pin` also run from the tree ([`TOOLS.md`](TOOLS.md)). `tools/py3d` is the base for most 3D skills and requires 3.10 or later. |
| **DayZ Tools** (AddonBuilder, Object Builder / Workbench, TexView / ImageToPAA) and **DayZ** with vanilla data unpacked under `P:\` | Packing, inspecting and converting assets, and checking `path:line` citations against vanilla scripts. `dayz-preflight`, `dayz-pbo-build` and the asset skills expect them. |
| **Blender** (with `bpy`) | The 3D and animation authoring skills (`dayz-model-pipeline`, `dayz-blender-*`, `dayz-animation-pipeline`). |
| **DayZDiag_x64.exe** | `dayz-test-ingame` for the Windows `-filePatching` iteration path; the same playbook also documents a native `DayZServer` route on Linux/Proton. |
| **Windows / PowerShell** | `dayz-test-ingame` generates a Windows PowerShell orchestrator, and `tools/dayz-terrain-builder-runner` drives Terrain Builder by Win32 messages and refuses off Windows. The rest is Python, Markdown or shell scripts; `skills/_shared/linux-proton.md` covers the Linux/Proton route. |

`P:\` is the standard DayZ work-drive convention, not part of this repository: `dayz-preflight`
hard-fails when it is not mounted, several skills cite `P:\scripts\` and `P:\Mods`, and
`dayz-test-ingame` also assumes a `<Mod>_dev\tools\` layout (§8). To adapt them, point the
scripts at your own drive and mod folder; the `DAYZ_TOOLS_PATH` and `DAYZ_VANILLA_DATA_PATH`
environment variables override the tool and vanilla-data roots
([`skills/dayz-preflight/SKILL.md`](skills/dayz-preflight/SKILL.md) §How paths are resolved).
The *ideas* transfer even where the paths do not.

[`AGENTS.md`](AGENTS.md) says the same thing in the form most agent hosts expect to read;
`GEMINI.md`, `.cursorrules` and `.github/copilot-instructions.md` are entry points that lead
back to it.

---

## 3. Skill index

**Vehicles & aircraft**
| Skill | Use when |
|---|---|
| `dayz-vehicles` | Authoring, importing or debugging a **drivable ground/water vehicle** (car, truck, quad/ATV, motorbike, boat) on the CarScript/Boat base. Owns the full `config.cpp` + `model.cfg` contract (SimulationModule drivetrain, Axles/Wheels, Crew, AnimationSources, `wheel_1_1..2_2`), structural parity vs a vanilla vehicle, and the packaging failures that pass local filepatching but break on a dedicated server (white/untextured, reversed wheel spin). **Invoke before writing any ground-vehicle entity/config.** |
| `dayz-motorbikes` | **Single-track vehicles (motorbikes / motorcycles)** in DayZ 1.30 (stable build 1.30.164200). Covers `MotorbikeScript`, `simulation = "motorbike"`, 2-wheel physics (Wheels block without Axles, Brakes split Front/Rear, lean/steering/tipover), kickstand/kickstart, 3rd person camera (ID 32), and 1.30 modular refactor (`VehicleLightsComponent`, `VehicleHornComponent`, `VehicleVFXComponent`). |
| `dayz-aviation` | **Planes, seaplanes, and helicopters** via the CarScript-as-aviation pattern. Real aerodynamics in Enforce Script (lift/drag/stall, ISA atmosphere), NaN-safe physics, PID auto-stabilization, flight-control AnimationSources, aviation memory points, script-driven dials, Buoyancy for seaplanes, retractable gear, RPM-band sound. Documents 5 flight-model implementations across 4 authors. |
| `dayz-rip-vehicle-import` | Converting a **racing-game rip** (source-game Grub: `.modelbin`/`.carbin`) into a drivable, textured DayZ CarScript car. A 12-step pipeline + day-1 checklist + winding/glass/interior/material rules distilled from ~30 sessions on the first car. Pairs with `dayz-vehicles`. |

**Weapons, characters & animation**
| Skill | Use when |
|---|---|
| `dayz-weapons` | Custom **firearm** (entity side): the `.p3d` contract (bolt/trigger/magazine selections + memory points), weapon-selection→player-bone remap (`AddItemBoneRemap`), the `CfgWeapons`/`config.cpp` contract, inheritance base choice (Rifle_Base / BoltActionRifle_Base / Pistol_Base…), fire modes, dispersion, recoil, jam config, attachment/optics slots, muzzle-flash + ejection points. |
| `dayz-characters` | **Humanoid characters** (custom infected/zombies, survivors, NPCs): mesh → retopo → rig to `OFP2_ManSkeleton` → UV + normal bake → character LODs → `config.cpp` inheritance (ZombieMaleBase / SurvivorBase…) → PBO. Owns baked scaling (runtime `SetScale` is broken), the one-anim-mod-at-a-time wall, canonical bind pose. |
| `dayz-clothing` | **Clothing mods and worn models** (`_m`/`_f`): `ClothingTypes`, slot setup (`Vest`, `Body`, `Armband`, `NBCHead`/`NBCTop`/`NBCPants`/`NBCBoots`/`NBCGloves`), `NBCBag`, `Waterskin`, gas mask filters, `headSelectionsToHide`, and wet clothing. Fixes floating, rigid or rotated clothing. |
| `dayz-blender-animation` | Authoring or modifying **animations in Blender** (via the Blender MCP) and handing them off to DayZ (RTM / `.anm` / `.txa` / SEAnim). Includes physics-sim driven motion. |
| `dayz-animation-pipeline` | **DayZ animation end-to-end**: config-driven object animation (`model.cfg` / AnimationSources), item carry IK, hide-on-attach, skeletal RTM / Enfusion `.anm` via SEAnim, anim-graph / weapon states, vehicle-rider IK. Use before writing any animation that has to play in-game. |
| `dayz-realistic-animation-director` | **Realistic motion director**: contract, blocking, offline audit and in-game gate for player/hands/weapons/locomotion/creatures/vehicles. Orchestrates `dayz-blender-animation` and `dayz-animation-pipeline`; ships no third-party motion models. |
| `dayz-mixamo-retarget` | **Retarget Mixamo (or any FBX/DAE) mocap** onto a custom Blender / DayZ rig through the Blender MCP. Ships the retargeting flow only — no Mixamo or Adobe assets. Experimental until the fixture at the bottom of the skill is recorded. |
| `dayz-ardy-motion-generation` | **Motion generation** for characters/creatures and the plan to integrate generated motion into DayZ. |

**Base building**
| Skill | Use when |
|---|---|
| `dayz-basebuilding` | **Buildable player structures** on `BaseBuildingBase` (fences, watchtowers, gates, tents, shelters, flag poles). The `Construction{}` block field-by-field, the four-class runtime quartet (BaseBuildingBase / Construction / ConstructionPart / ConstructionActionData), synced-bitmask persistence (part id caps at 93, `OnStoreSave/Load` ordering), hologram deploy, `RecipeBase` craft, upgrade/dismantle. |

**3D / AI asset pipeline**
| Skill | Use when |
|---|---|
| `dayz-ai-3d-to-dayz` | Index/pointer skill for taking **AI-generated 3D** (Hunyuan, Tripo, TRELLIS) into DayZ: geometry-first, normal-bake into `_nohq`, and why AI-retopo output needs a manifold cleanup pass. |
| `dayz-3d-generation-harness` | **End-to-end 3D generation gates**: research dossier → plan with tests → per-part build → adversarial roast → ship. Orchestrates pack `dayz-blender-assembly`, `dayz-blender-visual-review`, `dayz-model-pipeline` and `dayz-p3d-audit`. Image-to-3D generators named in the playbook are optional/external and are not shipped here. |
| `dayz-uv-clean-atlas` | **Legible UV atlases** for hard-surface meshes (vehicle/prop/weapon): artist-style charts, SAT-zero overlap, semantic shelf pack. Blender-headless scripts ship; PartUV/weights do not. |
| `dayz-model-pipeline` | Author a complete DayZ object: Blender headless geometry, LODs, memory points, named selections, `.rvmat`, `model.cfg` / `config.cpp`, assembled through pack `tools/py3d` (>= 1.5.0). |
| `dayz-p3d-audit` | Offline **silent-killer audit** of an MLOD `.p3d` (winding, Component01, FireGeo wheel slots, mass-on-the-wrong-LOD). The script is `scripts/audit_p3d.py`; it needs `pip install -e tools/py3d`. |
| `dayz-p3d-inspector` | Extract an MLOD to Recipe JSON, inspect/edit it in a Three.js viewer, rebuild a `.p3d`. Visual work — structural audits stay with `dayz-p3d-audit`. |
| `dayz-proxy-align` | Visually **align and orient proxies** (clothing / attachments / crew) with a move/rotate gizmo and write the triangle back losslessly. |
| `dayz-blender-assembly` | Build or assemble geometry **in Blender** via the Blender MCP: primitives, modifiers, booleans, the cube-size and bevel rules. |
| `dayz-blender-visual-review` | **Render and look**: multi-angle captures, a typed stop policy, and winding that a Blender render cannot judge. Complements `dayz-blender-assembly`. |
| `dayz-3d-viewer` | Convert an MLOD **`.p3d`**, **PAA** and **RVMAT** into a `.glb` and a Three.js HTML viewer (`embedded` or `web`). The executable is `tools/dayz-3d-viewer`; this playbook is how to invoke it. |
| `dayz-texture-pipeline` | **Textures and materials**: `.paa` / `.rvmat` / native PBR (MatPBR `.emat`), the `_co/_nohq/_smdi/_as` suffixes, hiddenSelections, damage/destruct swaps, Multi shader masks. |

**Script, audio, VFX, UI, doors & physics**
| Skill | Use when |
|---|---|
| `dayz-enforce-script-reference` | **Any Enforce Script or `config.cpp` work.** Memory (`ref`/`autoptr`/Managed/GC), networking (ScriptRPC, SyncVars, `OnStoreSave/Load`), timers (the `CallLater` 4.5 h bug), type system, action system, side checks, verified API catalog. Load it before writing script. |
| `dayz-ai-patterns` | **DayZ Expansion eAI**: FSM states, combat hysteresis, threat/targeting, LOS/FOV, pathfinding, group formation and NoiseSystem. Expansion scripts are cited, not shipped. |
| `dayz-sound-system` | **Audio**: `CfgSoundShaders`/`CfgSoundSets`, client-only `EffectSound`/`SEffectManager`, server→client `StartItemSoundServer`, NoiseSystem, "sound not playing on dedicated server". |
| `dayz-particles` | **Particles**: plain-text `.ptc`/`.emat`, GUID materials, `Particle`/`ParticleSource`/`ParticleManager`/`SEffectManager`. Consult before writing any particle code. |
| `dayz-ui-development` | **UI / HUD / menus**: `.layout` brace format, `.styles`, vanilla widgets, Dabs MVC, Expansion menus. Especially when the UI does not match the design or breaks at other resolutions. |
| `dayz-doors` | A **door, hatch or lid** on a building or static prop (`class Doors`), including a button/lever source and `model.cfg` skeleton work. |
| `dayz-physics-engine` | **Rigid bodies, layers, raycasts, contacts**: `dBody*`/`dGeom*`/`dJoint*`, `PhxInteractionLayers`, `RaycastRV` vs `*Bullet`, `EOnContact`, TransportHit, "player walks through my object". |
| `dayz-environment-hazards` | **Environmental hazards and weather events**: sandstorms (`sandstormFrequency`, `ScriptedSandstormController`, shelter fade, `DEF_DUST_PARTICLE`), temperature and solar exposure (`ThermalBias`, `HeatStroke`, `IsInShadow`), oil pits (`OilPitArea`), silicosis, irritated eyes, `AGT_AIRBOURNE_SOLID`, `WashHead`, Badlands, and Nasdara. |
| `dayz-persistence` | **Entity persistence and data safety**: designing, implementing, debugging, or auditing `OnStoreSave`/`OnStoreLoad` streams, CF `ModStorage` and `storageVersion`, format migration/rollback, sidecar JSON, recoverable file replacement, `CombinationLock` stream v143, code lock, `ThermalBiasHandler`, `GAME_STORAGE_VERSION`, and `BunkerBroadcastPersistenceStorage.bin`. |
| `dayz-playersdb` | **A saved character in `players.db`**: reading `Players.Data` offline (item tree, slots and cargo, script stats, character state), the field map behind the JSON, and `tools/playersdb_blob.py` — stdlib only, 63 offline tests, world/sidecar files refused. Snapshot of the last save, not live state. |
| `dayz-underground` | **Underground areas and terrain holes** in DayZ 1.30 (stable 1.30.164200): bunkers, tunnels, caves, `SurfaceIsHole`, `holes.cfg`, `CfgWorlds Holes` (`tiles[]`), Buldozer `MarkUnderground`/`CopyTileCoord`, `cfgundergroundtriggers.json` (`UndergroundTrigger`, `EyeAccommodation`, `EUndergroundPresence`, `INPUT_UDT_UNDERGROUND_SYNC`), and `cfgbunkerbroadcast.json`. |

**Process, QA & tooling** (domain-agnostic — use them across all of the above)
| Skill | Use when |
|---|---|
| `dayz-mod-dev` | **Start here for mod work as a whole**: writing, reviewing or porting a mod for DayZ 1.30 or later, then building, booting on a local server and publishing it. Routes to the domain skills, holds the rules every mod task needs (look up every API, forward slashes, PBOs in `addons/`, load order), and the local API index. |
| `dayz-feature-spec` | **Before coding a non-trivial feature.** Writes a lightweight spec with measurable success criteria and Given/When/Then acceptance scenarios (incl. in-game repro), plus a **Forward Contract** — every classname / `model.cfg` selection / `.p3d` proxy / stringtable key the next phase will consume — and a read-only cross-artifact consistency gate. Adapted from github/spec-kit. |
| `dayz-mod-workflow` | **How to implement and debug**, not what. Client/server data mapping before each feature, anti-confabulation, top-down six-layer diagnosis, edge-case checklists, the verified error catalog. Use alongside the domain skills, not instead of them. |
| `dayz-object-placement` | **Find, look at, measure and place objects**: searches every model of the game and installed mods by words and size, renders a picture with a metre grid, gives the height to write, and computes position and yaw for `CreateObjectEx`, `CreateStaticObjectUsingP3D` and object spawner files (degrees by class name, radians by model path; measured on a 1.30 server). Needs dayzmake >= 3.3.0. |
| `dayz-server-performance` | **Dedicated server performance for many players**: frame-time telemetry (P50/P95/P99 from `GetTickTime`), `EnProfiler` limits, 1.30 `maxPlayers` clamp to 127 and 128-entry engine arrays, vanilla script hot spots, 155-measure optimization catalog with tradeoffs and `super` compatibility, discarded ideas, compile pitfalls and a fair A/B. |
| `dayz-preflight` | **Before any other DayZ skill.** Read-only check that `P:\` is mounted, DayZ Tools and vanilla data are locatable, and `P:\Mods` is the workshop junction. Hard-fails if `P:\` is missing. |
| `dayz-pbo-build` | **Pre-build validation and packaging**: `config.cpp`, `model.cfg`, textures, `.p3d` LODs, stringtable, AddonBuilder invocation. Use when packing, deploying, or asking "is this addon ready". |
| `dayz-pbo-reverse-engineering` | **Learning from another author's PBO**: Mikero ExtractPbo, source-vs-deployable classification, the sweep order (config.cpp → model.cfg → scripts → rvmats → p3d), and citation discipline so you don't confabulate what their code does. |
| `dayz-rigorous-data-audit` | **Before releasing data-critical code** (persistence, state machines, admin commands, async multi-tick queues) — anything where a bug means lost player progression. A multi-angle parallel audit + adversarial verification for invariant violations, races, path inconsistencies, and recovery-path defects. |
| `dayz-test-ingame` | **Building, deploying and launching a mod locally** with `DayZDiag_x64.exe` + filepatching (server+client on one box, or single-exe offline). Generates a parametrized test orchestrator. *Assumes a specific Windows/DayZ tooling layout — see §8.* |
| `dayz-mcp-verify` | **Auto-testing a mod in-game** by driving it with MCP tools (spawn a classname, orbit the camera, screenshot, raycast, read telemetry) and the drivable-car acceptance ladder. *Drives the game through [DayZ-MCP](https://github.com/willy92wins/dayz-mcp), published separately — see §8 for the wiring.* |
| `dayz-systematic-debugging` | **A bug, a failing test or unexpected behaviour**: find the root cause before proposing a fix. Ported from obra/superpowers (MIT); see its `SOURCE.md`. |
| `dayz-task-observer` | **During multi-step work with tools**: watches for patterns, user corrections and methods worth turning into skills, and keeps an observation log. Ported from rebelytics' "One Skill to Rule Them All" (CC BY 4.0) and modified; see its `SOURCE.md`. |

---

## 4. What is in the pack, and what you still install separately

These playbooks are the author's own work, apart from two ported skills. They
ship under the same MIT licence as the rest of the pack. The two ported skills
keep their own licence and ship their `LICENSE` and `SOURCE.md`:
`dayz-task-observer`, adapted from rebelytics' "One Skill to Rule Them All" (Eoghan Henn, CC BY 4.0,
modified), and `dayz-systematic-debugging`, from obra/superpowers (MIT, Copyright (c) 2025 Jesse
Vincent). See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

### Shipped in this pack

Every playbook listed in §3 lives under `skills/` and loads like any other skill here.
That is the complete set the author chose to distribute.

Six of the p3d/pipeline playbooks used to vendor a py3d 1.4.0 wheel; the wheel is not
in the pack. Install the pack fork with `pip install -e tools/py3d` (1.10.1, distribution
`py3d-dayz`, import `py3d`). The pinned wheel built from that source is
`py3d_dayz-1.10.1-py3-none-any.whl`, SHA-256
`c9f000a51e6aca83104a8f021ef5e3eefe8d7f0a5b053623544b49dbdd5d1785`
(`tools/py3d/rollout/wheel-manifest.json`).

### True external dependencies

These are *not* in the pack and have to be installed (or already present) on the machine that
builds and tests mods:

| Dependency | Role |
|---|---|
| **DayZ** + unpacked vanilla data on `P:\` | Ground truth for scripts, models and configs. |
| **DayZ Tools** (AddonBuilder, Object Builder / Workbench, TexView / ImageToPAA) | Pack, inspect and convert assets. |
| **Python 3** | Pack tools (`pip install -e tools/py3d` and the other `tools/` packages). |
| **Blender** (with `bpy`) | Authoring and export; several 3D skills assume it. |
| **DayZDiag_x64.exe** | Local filepatching launch (`dayz-test-ingame`). |
| Optional: Community Framework, Dabs Framework, VPP Admin Tools | Only when a given skill or project actually uses them. |
| [dayzmake](https://github.com/bzed/dayzmake) >= 3.3.1 | PBO build/pack/sign/verify, configs, PAA, binarize, the script-API, script-body and config look-ups, model search, pictures and sizes, navmeshes and source extraction, on Linux and Windows. Agents talk to it through its MCP server `dayzmake mcp`: [`skills/_shared/dayzmake-mcp.md`](skills/_shared/dayzmake-mcp.md). |
| [DayZ-MCP](https://github.com/willy92wins/dayz-mcp) | Optional for offline work; **required to close the loop** — see below. |

There is nothing to install from an "Anthropic skills" marketplace for this pack.

### The in-game half: DayZ-MCP

Everything in this pack is **offline**. Every gate here ends at the same sentence — *now go
look in game* — and that step is the expensive one: a rebuild, a server, a client, a scenario
set up by hand, several minutes per iteration. **[DayZ-MCP](https://github.com/willy92wins/dayz-mcp)**
(MIT, its own repository) is what lets an agent take that step itself.

It is an MCP server that drives a running DayZDiag server **and** client. The number of tools changes
with each release (its README gives it); `exec_enforce` is an escape hatch, off by
default behind an exact-match allowlist. They group into: a **session lease** so two agents
cannot fight over one game, **queries** on player state, **world mutation** (spawn, delete,
animate, time, weather, inventory, teleport), **scene reads** (raycast, surface query, object
inspect, telemetry), **camera and capture**, a **vehicle** group (enter, engine, control,
telemetry, trace), an **AI group** (spawn, order, state), **weapons**, **actions and input**,
**UI**, **knowledge**, **playbooks**, the **pipeline inbox**, and **lifecycle**: `dayz_test_run`
builds a mod, starts a diag server and client with it loaded, and waits for readiness.

The detail that shows it was built against the engine and not against a wish: the split is not
by tool group, it is **by peer**. `vehicle_enter` seats a player server-side by default; only
`authority="client"`, which makes the *client* take ownership, lets you actually drive.
Facts of that shape — `SetThrottle` setting *future* input that `CarScript.OnInput` then
overwrites, `DEVELOPER` not being defined in DayZDiag while `DIAG_DEVELOPER` is, freecam
freezing the simulation you are trying to measure — cost in-game cycles to learn and are
written down in [`knowledge/dayz-mcp-bridge-protocol.md`](knowledge/dayz-mcp-bridge-protocol.md),
each cited to vanilla `path:line`.

The easiest way is to give the agent the install guide, which it follows for you:
[llms-install.md](https://github.com/willy92wins/dayz-mcp/blob/main/llms-install.md). Two things
an agent cannot do: subscribe to the
[DayZ-MCP Workshop item](https://steamcommunity.com/sharedfiles/filedetails/?id=3846741037) in
Steam, and have DayZ, DayZ Tools and DayZ Server installed from Steam. `dayz-mcp setup`
registers Claude Code and Codex, whichever it finds; one of them has to be installed, and
without either `setup` stops with `installer_cli_missing` whether or not `--json` is passed.
So the entry that `setup --json` prints for another MCP client (`stdio_entry`) is for a
machine that already has one. A clone is only for those who change DayZ-MCP itself:
[Development install from a clone](https://github.com/willy92wins/dayz-mcp/blob/main/README.md#development-install-from-a-clone).

The `dayz-mcp` entry of `.mcp.example.json` in this repository is the client wiring for an MCP
client other than Claude Code and Codex: paste the `mcpServers` fragment of `stdio_entry`, which
`setup --json` prints; its arguments carry the key file path of that install and never the key. The
skill that consumes it is [`dayz-mcp-verify`](skills/dayz-mcp-verify/); the acceptance ladder it
runs for a drivable vehicle is spawn → render → get-in → drive → wheel direction.

**What it is not.** It is not a test framework: it drives the engine and reports, and deciding
what counts as a pass stays with the caller. Headless execution is bounded by the engine — some
operations need a real client attached, which is DayZ's limitation and not a design choice. A
live daemon serves the modules it loaded at start, so a newly added verb does not exist until it
restarts. And multi-client behaviour is under-tested, because one Steam account is one client.

### Related: DayZ Sandbox

[DayZ Sandbox](https://github.com/willy92wins/dayz-sandbox) is another project of the same author as
this pack and DayZ-MCP: a free cinema studio for DayZ on your own PC, for Chernarus. You build a
scene in the browser, put it in the game, shoot it and repeat it, and an AI agent can edit the same
scene. It is a separate program: the pack does not need it, and DayZ Sandbox and DayZ-MCP can be
installed on the same PC, because they use different ports.

---

## 5. 3D tooling

> Full index, including `tools/dayz-ui-lab` and what each tool refuses to do:
> **[`TOOLS.md`](TOOLS.md)**.

### `tools/py3d`

`tools/py3d/` is a **DayZ-specific fork of** [KoffeinFlummi/py3d](https://github.com/KoffeinFlummi/py3d)
(MIT) — a pure-Python reader/writer for the **MLOD `.p3d`** format (the editable, non-binarized
model format). Most asset scripts in these skills import it. Upstream is an unmaintained minimal
codec; this fork (`__version__ = "1.10.1"`, `IS_DAYZ_FORK = True`) adds anti-corruption guards so
the paths that used to silently corrupt a `.p3d` now fail *early* with an actionable message.

Highlights (see `tools/py3d/README.md` for the full list):
- `lod.new_selection(name)` — get-or-create a named selection that binds and registers correctly.
- `lod.set_memory_point(name, xyz)` / `lod.get_memory_points()` — idempotent memory-point upsert.
- `lod.faces_by_material()` / `faces_for_material(n)` — case-insensitive material match.
- `p3d.save(path, verify=True, backup_dir=...)` — atomic write with reopen+parse+invariant verify;
  on failure the original stays byte-intact.
- `p3d.validate()` → `list[Finding]` with codes (stale selection, weight range, normals budget…).
- Complete fail-closed proxy lifecycle: raw/engine frame conversion,
  `add_proxy`, strict enumeration, in-place align and index-safe remove.

**Install:** it targets Python 3. From the pack root:
```
pip install -e tools/py3d        # editable install
# then, in scripts, assert you got the fork (PyPI 'py3d' is a DIFFERENT library):
python -c "import py3d; assert getattr(py3d,'IS_DAYZ_FORK',False); print(py3d.__version__)"
```
Or just add `tools/py3d/` to `PYTHONPATH`. **License:** MIT — `tools/py3d/LICENSE` (© 2017 Felix
Wiegand, upstream author); keep that file with any redistribution.

### `tools/dayz-animation-formats`

Strict stdlib reader/writer for SEAnim v1 and DayZ RTM (`RTM_MDAT` and
`RTM_0101`) plus deterministic JSON inspection:

```text
python -m dayz_animation_formats inspect input.rtm --output anatomy.json
```

Frozen first-party fixtures are independently decoded by
Arma3ObjectBuilder during validation. BMTR and `.anm` conversion remain
explicitly out of scope; unsupported signatures fail closed.

### `tools/dayz-model-preflight`

Read-only MLOD gate driven by a versioned JSON contract. It composes
`py3d.validate()` with intended scale, required non-empty bone selections and
determinant-aware face-lineage/winding checks:

```text
python -m dayz_model_preflight check target.p3d \
  --contract preflight.json --json preflight-result.json
```

The DayZ py3d fork `>=1.4.0` is required. Missing or ambiguous one-to-one
lineage is `INVALID`; the tool never guesses a mapping or repairs a model.

### `tools/dayz-odol-strict`

Fail-closed, read-only ODOL v53-v56 anatomy inspection, deterministic diff and post-Binarize lint:

```text
python -m dayz_odol_strict inspect input.p3d \
  --backend-root <external-backend> --json anatomy.json
python -m dayz_odol_strict diff reference.json candidate.json
python -m dayz_odol_strict lint mod.pbo --root P:\ --backend-root <external-backend>
```

The adapter, schemas and first-party fixtures are
redistributable. The compatible BisDLL-derived backend has no redistribution
license and is therefore external, hash-pinned and loaded only in an isolated
subprocess. No ODOL writer or partial-success mode is included.

### `tools/dayz-3d-viewer`

MLOD `.p3d` plus optional PAA/RVMAT to a `.glb` and a Three.js HTML viewer
(`embedded` or `web`):

```text
python -m dayz_3d_viewer build-viewer model.p3d --textures ./tex --mode embedded
```

Requires the pack py3d fork `>=1.5.0`. Pillow and LZO are optional extras.
Generated HTML loads three.js 0.160.0 from jsDelivr and is not self-contained
offline. Documented converter gaps live in
`tools/dayz-3d-viewer/KNOWN-ISSUES.md`.

---

## 6. Knowledge notes

`knowledge/` is verified reference material — facts to consult, but still **cite-then-verify**
against the vanilla source for your game version (the engine moves).

- **`DAYZ_TECHNICAL_NOTES.md`** — py3d MLOD reader facts, the canonical LOD resolutions
  (Geometry / Memory / LandContact / ViewGeometry / FireGeometry), winding handedness
  Blender→DayZ and the canonical fix, debris/selection centroids, single- vs double-sided faces,
  Container base requirements, magazine ammo, JSON schema migration, loot resolution cascade.
- **`DAYZ_INFRA.md`** — the environment: drive layout and the `P:\` work-drive convention,
  AddonBuilder / DayZDiag commands, `serverDZ.cfg` `allowFilePatching`, mission templates, texture
  suffixes, `.p3d` named properties, Central Economy file layout, BattlEye codes, RPT triage,
  terrain pipeline.
- **`workbench-scripting-api.md`** — the build 119356 Workbench Enforce API map: the `#ifdef WORKBENCH` guard boundary, the exact `Workbench` entry points, the `ResourceManager`/`ScriptEditor` modules, the `WorkbenchPlugin`/`ResourceManagerPlugin` events, `BuildResourceContext`, `WBProgressDialog`, `MetaFile` and `GeneratedResources`.
- **`dayz-mcp-bridge-protocol.md`** — driving DayZDiag from an agent: the bridge's tool surface,
  the invariants that keep it safe (server-authoritative, one FIFO lease, fail-closed ingress,
  deadman-held controls), and the engine facts it cost in-game cycles to learn — client vs
  server vehicle ownership, why `SetThrottle` alone never moves a car, `DIAG_DEVELOPER` vs
  `DEVELOPER`, and why freecam freezes the thing you are trying to measure.
- **`vanilla-native-surface.md`** — the `proto native` surface of DayZ scripts build 119356:
  2,758 line-start declarations (1,956 in `3_game`), the 52 `owned` and 25 `static`
  counts under that rule, and the exact `GetBoneMatrix` / `AudioSystem.BankLoad` call shapes.
- **`mission-lifecycle.md`** — build 119356 mission bootstrap order and the exact `super` chain (`MissionBase` constructor, `MissionServer.OnInit/OnUpdate`, `MissionGameplay.OnInit/OnMissionStart`), the `m_Initialized` guard, rain-handler ownership, `DayZGame.OnRPC` → `target.OnRPC` routing, and the real persistence hooks (135 `OnStoreSave`, 148 `OnStoreLoad`, no `RegisterPersistent`).
- **`vault-notes/`** — 18 topic notes, including: `dayz-animations-creatures-weapons`,
  `dayz-custom-infected`, `dayz-enforce-script-reference`, `dayz-mod-implementation-checklists`,
  `dayz-modded-class-server-stub-pattern`, `dayz-objectbuilder-lod-conventions`,
  `dayz-wiki-systems-reference`, `dayz-wrp-roadgraph-extraction`, `uv-mapping-dayz`, and
  cross-project syntheses for vehicles and weapon configs.

> `vault-notes/` is a slice of the author's durable-memory vault — the practice described in §7,
> which is where this whole pack came from. If you take one process idea away, take that one.
>
> The notes use Obsidian **`[[wikilink]]`** syntax for cross-references between notes that ship
> in this pack; a pointer to the author's private vault is written as plain text, so every
> remaining link resolves inside the repository. The substantive knowledge is inline.

---

## 7. Working conventions that make AI-assisted DayZ modding reliable

These are the process rules — distilled from many painful cycles — that the skills enforce. They
are the real value; keep them even if you adapt everything else.

1. **Verify every API before you use it.** Grep the vanilla scripts (`P:\scripts\` → `1_core`,
   `3_game`, `4_world`) or a reference here, and cite `path:line`. Memory and semantic search are
   *hints*, not facts — open the file.
2. **Trace an invariant to every call-site.** When a change alters a system invariant (not just a
   local bug), grep *all* sites that assumed the old one and propagate the fix. The classic bug is
   "fixed it here, forgot the adjacent site."
3. **Walk it end-to-end before declaring it done.** Compiling ≠ correct. Mentally run the happy
   path, then kill the process between each I/O pair (crash recovery), then re-check admin/reset
   flows. For data-critical code, run `dayz-rigorous-data-audit`.
4. **Respect the client/server split.** Decide which side owns each value before coding; most
   "doesn't work" bugs are a read on the wrong side.
5. **Batch in-game tests.** A test cycle is minutes. Exhaust offline analysis (grep logs, simulate
   the fix in Python) and apply all pending fixes before asking for one rebuild; keep a plan B/C.
6. **Be honest about verification.** State *what* you verified, *how* (grep / checksum / repro /
   in-game), and what you did *not*. "It compiles" is not "it works." An error of exactly 0.000 in
   a test is suspicious (a tautology), not perfection.
7. **Keep a durable memory outside the agent.** This is the rule that produced everything else
   here, and the one most people skip.

   An assistant's context dies at the end of the session. Without somewhere to put what was
   learned, every session re-derives the same facts, re-proposes hypotheses that were already
   refuted, and re-pays for the same in-game cycles. The fix is boring and it works: a plain
   Markdown vault, in version control, that outlives the conversation.

   The author's is **[Obsidian](https://obsidian.md)** — free, local-first, plain `.md` files on
   disk with no lock-in, which is exactly why it suits an agent: any assistant can grep it, and
   the notes stay readable if the app disappears. The `[[wikilink]]` syntax you will see
   throughout `knowledge/vault-notes/` is Obsidian's, and it is the whole mechanism: linked notes
   let a fact be written once and reached from every context that needs it. Any tool over plain
   Markdown works the same way.

   What earns a note is narrow: a **verified API with its `path:line`**, an **assumption that
   turned out false and why**, a **decision and the alternative it rejected**, a **bug and the
   measurement that found it**. Not transcripts, not summaries of what you did — those are
   recoverable from git. Convert relative dates to absolute; "last week" ages badly.

   Three surfaces, three jobs, and keeping them distinct is what stops the drift: **git** is the
   distributable source, the **vault** is durable memory and full evidence including the private
   parts, and **installed skills** are the operational deployment. Knowledge flows outward from
   the vault into skills; releases are never built from an installed copy.

---

## 8. Caveats & disclaimers

- **Example project names are illustrative.** The skills cite the author's real mods (e.g.
  `LFQuad`, `SUB_BRZ`/`BRZ`, `MercedesAMGLF`, `A6_SR2M`, `LF_VStorage`, `LFPowerGrid`,
  `KT-Roadkill`) as *where a given rule came from*. The rules are general; **the mod source is not
  included**. Treat the names as case-study labels.
- **One skill assumes the author's local tooling layout.** `dayz-test-ingame` generates a
  Windows PowerShell orchestrator around a specific setup (the `P:\` work-drive junction,
  AddonBuilder, a `<Mod>_dev\tools\` convention). The *ideas* transfer; the generated scripts
  will need to be re-pointed to yours.
- **One skill needs a service you install separately.** `dayz-mcp-verify` drives the game
  through [DayZ-MCP](https://github.com/willy92wins/dayz-mcp), which is published as its own
  repository under MIT and installs independently of this pack. It is no longer private
  infrastructure; see §4 — *The in-game half* — for what it does and how to wire it.
- **Skills the author keeps private.** A handful of the author's other playbooks stay
  unpublished (process/handoff helpers and some local-only tooling). They are not
  dependencies of this pack and are not listed in §3 or §4.
- **Placeholders.** Angle-bracket tokens like `<notes>`, `<research-notes>`, `<skills>`,
  `<claude-home>`, `<tmp>`, and `C:\Users\<you>\…` replace the author's private local paths. `P:\`
  is the standard DayZ work-drive convention, left as-is.
- **Provenance & integrity.** Releases are built from the versioned
  [`sources/source-map.json`](sources/source-map.json), scanned for secrets,
  identities and private paths, and checked for broken local links. Physical
  source and promotion roots stay in ignored local configuration.
- **Licensing.** Original pack material is MIT under [`LICENSE`](LICENSE).
  `tools/py3d` retains its own upstream MIT license. Research-only GPL,
  DPL-ND, proprietary and unknown-license material is not release payload; see
  [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
- **Moving target.** DayZ/Enfusion changes across versions. Dates and version-specific facts are
  noted where known; re-verify against your game build and consult the
  [`compatibility-matrix.md`](compatibility-matrix.md).

---

## 9. Updates and releases

For every skill listed in `promotions/promotion-map.json`, this repository is
the **editable source**: a change lands here first (the skill, a resealed
`sources/source-map.json`, `packctl validate` green) and is then promoted into
the installed skill trees with `packctl promote`. Those installed trees are
promotion targets, not working copies; a hand edit there is what
`PROMOTION-TARGET-UNEXPLAINED` exists to catch ([`CONTRIBUTING.md`](CONTRIBUTING.md) §7).
Harvest from a working store is by UNION, never a wipe of the destination.
A release is created only after
`python -m packctl gate --root .` passes from a clean commit and two clean
builds produce the same SHA-256. The Cowork plugin tree is ephemeral.
The pack is the OFFLINE layer; DayZ-MCP is the ONLINE/in-game layer.

For a DayZ stable update, first pin the exact build and diff the relevant
vanilla contracts, then rerun offline validation and the smallest
representative in-game matrix. Record evidence and unknowns in
[`compatibility-matrix.md`](compatibility-matrix.md) and notable changes in
[`CHANGELOG.md`](CHANGELOG.md). Contribution and privacy requirements are in
[`CONTRIBUTING.md`](CONTRIBUTING.md).

**Build coverage (2026-11-09).** The per-skill levels of the compatibility matrix are
pinned to stable `1.29.0.163451`. DayZ 1.30 reached stable on 2026-10-15. 28 skills
carry 1.30 sections, written on Experimental build `1.30.164014`, and `dayz-motorbikes`
targets 1.30 only. On 2026-10-28 the vanilla `path:line` citations in the skills were
re-checked against stable `1.30.164200`: every script citation whose text some build
has, and the data citations the re-check could read. On 2026-11-09 they moved to
`1.30.164289`, the stable build since 2026-11-04, which changed 27 script files and no
data file's text. Line numbers with no build named are that build's, but for the data citations that
[`skills/_shared/dayz-conventions.md`](skills/_shared/dayz-conventions.md) §Vanilla line
numbers: which build lists. Measurements keep the build they were made on.
Where each 1.30 section lives: [`compatibility-matrix.md`](compatibility-matrix.md)
§DayZ 1.30.

---

## 10. A worked first move (for the assistant)

> **User:** "Help me make this ripped car drivable in DayZ."
>
> 1. `dayz-rip-vehicle-import` if it's a racing-game rip (import pipeline), else `dayz-vehicles` (authoring).
> 2. `dayz-enforce-script-reference` for any Enforce Script / config work.
> 3. `dayz-feature-spec` first if it's non-trivial — lock the Forward Contract (classnames,
>    `model.cfg` selections, wheel names) before coding.
> 4. `dayz-test-ingame` to build/deploy/launch locally; verify in-game.
> 5. `dayz-mcp-verify` (or manual) to confirm spawn → get-in → drive → correct wheel sense.
>
> Throughout: verify every class/field against vanilla (`P:\scripts\`), respect the client/server
> split, and batch your in-game tests.

Happy modding.
