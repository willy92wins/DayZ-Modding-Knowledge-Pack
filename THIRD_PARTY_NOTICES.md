# Third-party notices

The repository-level [MIT license](LICENSE) covers original pack material.
Components listed below retain their own notices and licenses.

## Included component

### py3d

- Component: `tools/py3d/`
- Upstream: [KoffeinFlummi/py3d](https://github.com/KoffeinFlummi/py3d)
- License: MIT
- Copyright: © 2017 Felix Wiegand
- Local license: [`tools/py3d/LICENSE`](tools/py3d/LICENSE)

The pack contains a DayZ-specific fork. The upstream copyright and license
must remain with redistributions of that component.

### bzed/dayz-dev-plugin (contributed parts only)

- Component: the parts of this Pack that come from `bzed/dayz-dev-plugin` at `6112ac5`: the six helper scripts under `skills/_shared/scripts/` (`find-dayzserver.sh`, `make-server-tree.sh`, `free-ports.sh`, `dayz-client-headless.sh`, `dayz-client-test.sh`, `dayz-mod-pack.sh`, each with its `# Source:` header line) and `skills/_shared/tests/test_linux_helpers.py`, the AutoTest asset under `skills/dayz-test-ingame/assets/autotest-mod/`, `skills/dayz-mod-dev/SKILL.md`, and the references whose provenance entries in `sources/source-map.json` say so (`skills/dayz-test-ingame/references/linux-native-server.md`, `skills/dayz-test-ingame/references/linux-headless-client.md`, `skills/dayz-pbo-build/references/dayzmake-linux.md`, `skills/dayz-mod-workflow/references/dayz-1-30-server-measured.md`)
- Upstream: `bzed/dayz-dev-plugin` at `6112ac5`
- License: MIT, as stated in PR #183 for the contributed parts
- Copyright: held by the author of those parts

The plugin repository itself is GPL; only the contributed parts listed above are covered by this statement. The two references the source map describes as clean-room are not attributed to plugin text.

### obra/superpowers systematic-debugging

- Component: `skills/dayz-systematic-debugging/`
- Upstream: [obra/superpowers](https://github.com/obra/superpowers), `skills/systematic-debugging`
- License: MIT
- Copyright: © 2025 Jesse Vincent
- Local license: [`skills/dayz-systematic-debugging/LICENSE`](skills/dayz-systematic-debugging/LICENSE)

The skill is unmodified; what was fetched and what was left out is in
[`skills/dayz-systematic-debugging/SOURCE.md`](skills/dayz-systematic-debugging/SOURCE.md).

## Adaptation attribution

### GitHub Spec Kit

`skills/dayz-feature-spec/` adapts the general idea of specification-driven
development from [github/spec-kit](https://github.com/github/spec-kit)
(MIT). The DayZ workflow, Forward Contract and verification gates in this
pack are original adaptations; no Spec Kit executable is bundled.

### BI PAA LZSS variant

`tools/dayz-3d-viewer` reimplements the Bohemia Interactive LZSS variant
used on non-DXT PAA mipmaps (ring buffer 4096, init 0x20), as documented
on the BI Community Wiki. No third-party C source is bundled.

### img2threejs

`skills/dayz-blender-visual-review/` and the detail-scan protocol in
`skills/dayz-blender-assembly/SKILL.md` adapt staged-review methodology from
[img2threejs/img2threejs](https://github.com/img2threejs/img2threejs) commit
`9a8ecf129a58c1b557a1f03f7727f6295672cd51` (v1.4.3, Apache-2.0).
`correction_loop.py` is a verbatim copy; `vr_delta.py` is an adaptation.
Per-file provenance is in
`skills/dayz-blender-visual-review/references/NOTICE-img2threejs.md`.

### Dev-GOM blender-toolkit

`skills/dayz-mixamo-retarget/scripts/retargeting.py` and `bone_matching.py` are
adapted from [Dev-GOM/claude-code-marketplace](https://github.com/Dev-GOM/claude-code-marketplace)
`plugins/blender-toolkit` (Apache-2.0), pinned to `0b282e7dc981ce8f5b15251926b284e3a194337e`. Relative imports were flattened and
the logger replaced with stdlib logging in the retargeting script. The bone matcher was modified to reuse normalized names and target matching state for ordinary inputs. The original WebSocket CLI and UI
panel are not included. The original [LICENSE](skills/dayz-mixamo-retarget/LICENSE) and
[NOTICE](skills/dayz-mixamo-retarget/NOTICE) are bundled with the skill.

### SE2Dev io_anim_seanim

`tools/dayz-animation-formats/` implements a strict SEAnim v1 contract and
uses [SE2Dev/io_anim_seanim](https://github.com/SE2Dev/io_anim_seanim) at
commit `dffe313b635ce8940264201f25db9e68f4486d7e` as an independent
reader/writer oracle. That project is MIT-licensed. No SE2Dev source is bundled
in the tool.

### rebelytics One Skill to Rule Them All

`skills/dayz-task-observer/` adapts the task-observer skill of
[rebelytics/one-skill-to-rule-them-all](https://github.com/rebelytics/one-skill-to-rule-them-all)
(Eoghan Henn, CC BY 4.0) and modifies it: the session-start trigger in its
description is softened, so it observes only while work is in progress. The
license text is in [`skills/dayz-task-observer/LICENSE`](skills/dayz-task-observer/LICENSE),
and what changed and what was left out in
[`skills/dayz-task-observer/SOURCE.md`](skills/dayz-task-observer/SOURCE.md).

### DayZ Model Tools 1.37.2 (quoted excerpts only)

- Component: the `dayz-model-tools-harvest*.md` references under `skills/*/references/`. They quote short
  excerpts of the add-on, each with an upstream `path:line` citation: text templates it emits (`config.cpp`,
  `model.cfg`, `.rvmat`, command lines), config examples reconstructed from its emitters, individual constants,
  and Python fragments of up to three lines.
- Upstream: "DayZ Model Tools" Blender add-on, version 1.37.2 (archive sha256
  `ddbf6e2f7a558fceb6ce6638dd10e4220741f989f655e458afaebb67061c84db`)
- License: MIT
- Copyright: © 2026, as stated in the add-on's `LICENSE.txt` (no holder is named there)

`skills/dayz-texture-pipeline/scripts/surface_preset.py` and `pbr_to_dayz.py` adapt constants and
ideas from it as `[DESIGN]` defaults, and say so in their docstrings.

No module of the add-on is redistributed. The resources it bundles that derive from Bohemia Interactive
assets (template JSON files and three P3D files) are not redistributed either: the references describe
their schema with a few example values.

## First-party binary fixtures

The animation fixtures and the three ODOL v53/v54/v55 fixtures under
`tools/` contain first-party semantic/asset data authorized by the user for
public redistribution on 2026-07-25. Their byte sizes, SHA-256 hashes and
origins are tracked beside the fixtures. They contain no DayZ game data or
external backend source. The five `odol-v56-lint-*.p3d` cubes were made for this
pack on 2027-01-01.

## Validation-only dependency

The release process validates skills with the pinned `skills-ref` tool from
[agentskills/agentskills](https://github.com/agentskills/agentskills), commit
`38a2ff82958afee88dadf4831509e6f7e9d8ef4e` (Apache-2.0). It is a development
dependency and is not included in the release payload.

## Research-only sources excluded from the payload

The following projects were inspected as evidence or comparison corpora. No
source code, database, binary, asset or documentation payload from them is
redistributed by this pack:

| Project | Role | Observed license |
|---|---|---|
| [Borcioo/dayz-labs](https://github.com/Borcioo/dayz-labs) | MCP, build and CE tooling research | GPL-3.0 |
| [ZeripeDaniel/Lake-Dayz-MCP](https://github.com/ZeripeDaniel/Lake-Dayz-MCP) | public MCP protocol and API-database research | code: GPL-3.0; derived database: DPL-ND |
| [StarDZ-Team/Dayz-Modding-Skills](https://github.com/StarDZ-Team/Dayz-Modding-Skills) | skill-structure comparison and negative evaluation fixtures | MIT |
| [VanillaPlusPlus/VPP-Admin-Tools](https://github.com/VanillaPlusPlus/VPP-Admin-Tools) | UI/layout comparison corpus | MIT |
| [MrClock8163/Arma3ObjectBuilder](https://github.com/MrClock8163/Arma3ObjectBuilder) | proxy-frame and RTM external oracle | GPL-3.0-or-later |
| [ScripyZz/BisDLL-Arma-3](https://github.com/ScripyZz/BisDLL-Arma-3/tree/5600bad995c89154b4f6700ef087f86ef4c49315) | compatible ODOL parser backend; loaded externally through a pinned manifest | no license/redistribution grant observed |
| DayZ Expansion, TraderPlus and TraderX | UI/layout comparison corpora | not redistributed; license not asserted here |
| [salutesh/DayZ-Expansion-Scripts](https://github.com/salutesh/DayZ-Expansion-Scripts) @ `8f75d554fda209b257c00deb8f01c181e67c980a` | eAI pattern evidence cited by `dayz-ai-patterns` | not redistributed |
| PartUV / PartField ([EricWang12/PartUV](https://github.com/EricWang12/PartUV); NVIDIA-derived checkpoint) | UV-AI pilot cited by `dayz-uv-clean-atlas` | not redistributed; no weights or PartUV source shipped |
| Smart Remesh 3.0.7 (Milad Kambari / 3DRedbox Studio, Superhive Market) | Blender add-on driven through its public operators by `tools/dayz-auto-remesh`; its source was studied for that tool's review document | GPL-3.0-or-later (Blender add-on); **not redistributed** — no add-on code, zip or asset shipped; installed separately by the user |
| [wjakob/instant-meshes](https://github.com/wjakob/instant-meshes) | remeshing binary launched by the Smart Remesh add-on and, with `--backend open`, by `tools/dayz-auto-remesh` after the user runs `fetch-engine` (pinned URL and SHA-256, ZIP verified before extraction) | BSD-3-Clause; **not redistributed** — the binary is downloaded by the user from the upstream release bucket |
| [mrdoob/three.js](https://github.com/mrdoob/three.js/tree/r128) | runtime dependency of the `dayz-rip-vehicle-import` classify viewer (`three.min.js`, `GLTFLoader.js`, `OrbitControls.js`, r128 UMD) | MIT; **not redistributed** — the viewer's README says where to fetch them |
| [mrdoob/three.js](https://github.com/mrdoob/three.js/tree/r160) | runtime dependency of `tools/dayz-3d-viewer` generated HTML (`three.module.js`, `GLTFLoader.js`, `OrbitControls.js`, r160 ESM via jsDelivr `three@0.160.0`) | MIT; **not redistributed** — the tool README names the CDN URL |
| [mrdoob/three.js](https://github.com/mrdoob/three.js/tree/r147) | runtime CDN of `dayz-p3d-inspector` and `dayz-proxy-align` generated HTML (UMD r0.147.0, last UMD examples build) | MIT; **not redistributed** |
| Mixamo / Adobe Mixamo | mocap / FBX / character assets referenced by `dayz-mixamo-retarget` | not redistributed; only the retargeting flow ships |
| Dabs Framework, LBmaster Groups | UI/script pattern research cited by `dayz-ui-development` | not redistributed; license not asserted here |
| LM_Planes (Steam workshop 3730564764) | Enforce/config pattern extraction in `dayz-enforce-script-reference` | not redistributed; workshop terms |
| DayZ Modders Discord via [AnswerOverflow](https://www.answeroverflow.com) | Community snippets in `dayz-ui-development` and `dayz-particles`, spot-checked against vanilla | Discord/AnswerOverflow terms; snippets rewritten against `P:\scripts` |
| IMPWMODPart2, DoorLockSystem | Audio prior-art citations in `dayz-sound-system` | not redistributed |
| novoGOD's door tutorial *Doors_Buttons_Lesson* (a Discord attachment, files dated 2025-04-23) | The three door examples that `dayz-doors` describes and cites by path and line | no license or redistribution grant observed; not redistributed since 2026-10-02 (v1.3.0 to v1.5.0 shipped its nine example files under `skills/dayz-doors/assets/`, mislabelled as author-owned MIT) |
| DayZ game scripts, tools and data | API and runtime-contract evidence | Bohemia Interactive terms; not redistributed |

The source map records pinned revisions and decisions. A link or citation is
not permission to copy a source into the MIT payload.
