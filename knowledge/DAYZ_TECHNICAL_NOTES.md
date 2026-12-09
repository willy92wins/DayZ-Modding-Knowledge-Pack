# Technical facts — DayZ reference

Technical notes verified through experience or source. Applies to working with
`.p3d` models, debris, configs, persistence, LBmaster integrations, loot.

This file was extracted from CLAUDE.md (2026-05-09) to keep the main
file below the sweet spot. Load on-demand when a task touches
DayZ geometry / config / runtime.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

## py3d (KoffeinFlummi MLOD reader)
- Constructor: `P3D(file)` — NOT `P3D.read(file)`.
- `lod.resolution` → float. Table in section "DayZ LODs".
- `lod.points[i].coords` → tuple `(x, y, z)`.
- `face.vertices[i].point.coords` → tuple `(x, y, z)`.
- `face.vertices[i].normal` → **direct tuple `(x, y, z)`**, NOT `.coords`. Confusing them results in silent fallback.
- `lod.facenormals` → **global pool of `(x, y, z)` tuples indexed by `vertex.normal_index`**, NOT a per-face array. Size = MLOD header `num_facenormals`, **independent** of `len(lod.faces)`. Each `Vertex` has `point_index` (→ `lod.points` pool) and `normal_index` (→ `lod.facenormals` pool). `face.vertices[i].normal` is a property resolving `all_normals[normal_index]`.
- `face.vertices[i].uv` → tuple `(u, v)`.
- `lod.selections['Name'].points` / `.faces` → named subsets.

## DayZ LODs — canonical resolutions

| LOD | resolution | Notes |
|---|---|---|
| Visual | `0.0`, `1.0`, `2.0`, ... | LOD0 = base |
| ShadowVolume | `10000`, `11000` | |
| Geometry | `1e13` | physical collision |
| Memory | `1e15` | named points |
| LandContact | `2e15` | |
| ViewGeometry | **`6e15`** | cursor/actions raycast; without this actions fail |
| FireGeometry | **`7e15`** | bullets/projectiles; without this bullets pass through |

⚠️ **Known bug in `dayz-p3d-audit/scripts/audit_p3d.py`:** `classify_lod()` uses legacy Arma 3 values (FireGeo=`3e13`, ViewGeo=`7e13`), which are NOT modern DayZ values. See Pending in CLAUDE.md.

Verification: `DZ/gear/camping/wooden_case.p3d` debinarized → 9 LODs with Visual(1..4) + Geometry(`1e13`) + Memory(`1e15`) + LandContact(`2e15`) + ViewGeo(`6e15`) + FireGeo(`7e15`).

## Winding & normals (handedness Blender→DayZ) — CRITICAL TOPIC
It is the #1 cause of failures when porting models from Blender to DayZ. Subtle symptoms, misleading diagnostics. We already ran into this on WallLamp and Crate_Wooden — read entirely before touching any imported model.

### Síntomas in-game
- **The texture is only visible from INSIDE the object.** The object looks "empty" from outside (classic case, bad Visual LOD).
- **Bullets pass through the object** (bad winding in FireGeo + Geometry → raycast from outside finds no solid surface).
- **Actions do not appear** or cursor does not detect object (bad winding in ViewGeo or Geometry).
- **The player can walk through the object** (bad Geometry or GeoPhys).
- Sometimes only ONE of these symptoms: winding may be fine in Visual and bad in Geometry, or vice versa. **Verify each LOD separately.**

### Root cause
The winding decision follows the map, which is the same for Blender-authored geometry and for GLB/glTF geometry brought through Blender; a glTF read without Blender follows "GLB/glTF imports" (source: [`skills/dayz-model-pipeline/SKILL.md`](../skills/dayz-model-pipeline/SKILL.md), Rule 12 and "GLB/glTF imports"):
- **Blender-authored geometry**, via the reflection `x'=x, y'=z, z'=y` (det=-1): map vertices and normals in all LODs, keep the face order and negate the normals (`dayz-model-pipeline` Rule 12, measured in game 2026-10-01; the old det=+1 rotation `z'=-y` ships a mirrored model).
- **Geometry originating from GLB/glTF** (exported to spec, brought through Blender): the same map, the same face order, normals negated. **Never** reverse the faces after the det=-1 map: that rendered see-through in game (MercedesAMGLF, 2026-06-24), and A6_MK47 v12c rendered correctly with the order kept (2026-06-11).
Never assume: verify the result with `check_face_winding` (it must yield ~0% flipped, and it shows only that the face order and the normals agree) and check chirality on an asymmetric feature. *(Aligned 2026-10-03: the opening read "The winding decision depends on the asset source — Blender-authored or GLB/glTF; both maps below are det=-1 (source: [`skills/dayz-model-pipeline/SKILL.md`](../skills/dayz-model-pipeline/SKILL.md), Rule 12), with two cases:", the GLB/glTF case read "**Geometry originating from GLB/glTF**, via pure swap `(x,y,z)->(x,z,y)` (det=-1): **ALWAYS** invert vertex order of each face across each LOD, except proxy triangles, whose order encodes attachment frame." and this line read "Never assume which of the two cases applies: verify result with `check_face_winding`; must yield ~0% flipped.")*

Reversing faces does NOT touch the normals in the `lod.facenormals` pool — they keep pointing where they pointed before (for Blender-authored geometry, Rule 12 negates them explicitly). That is why the model *looks* correct when inspecting normals but fails in game: **what matters to the raycast/render engine is the winding, not the declared normal**.

### Canonical fix
For Blender authorship and for a GLB/glTF brought through Blender, follow `dayz-model-pipeline` Rule 12 (det=-1 reflection, face order kept, normals negated); the det=+1 rotation ships a mirrored model. A glTF read without Blender follows that skill's "GLB/glTF imports" (node transforms baked, mirrored instances reversed, its own det=-1 map). Reverse every face only to undo a reversal that hit every face, such as py3d `P3D.transform()` with a det<0 map (it reversed the proxy triangles too), and then negate every normal (Rule 12; `py3d.blender_to_dayz()` does both); faces that read outward only in part are fixed per face (`dayz-p3d-audit` killer #1). The whole-model reversal: *(Aligned 2026-10-03: this paragraph read "For Blender authorship, follow `dayz-model-pipeline` Rule 12 (det=-1 reflection, face order kept, normals negated); the det=+1 rotation ships a mirrored model. For a GLB/glTF source with det=-1 swap, invert vertex order with:")*
```python
import py3d
with open(p3d_path, 'rb') as f:
    p = py3d.P3D(f)
for lod in p.lods:                   # ALL LODs, not just Visual
    for face in lod.faces:
        face.vertices.reverse()       # inverts corner order in-place
with open(p3d_path, 'wb') as f:
    p.write(f)
```

Rules:
- When the whole-model reversal above is right, apply it to **all** LODs, proxy triangles included (`P3D.transform()` reversed them too): Visual + ShadowVolume + Geometry + LandContact + ViewGeometry + FireGeometry. Leaving one out produces inconsistencies between render and collision. *(Aligned 2026-10-03: this bullet opened "When Rule 12 requires inverting winding (GLB/glTF case, det=-1), apply to **all** LODs except proxy triangles:".)*
- `reverse()` operates in-place on the list of Vertex objects. **It does NOT touch the `lod.facenormals` pool** (it is global, indexed by `vertex.normal_index`) or `normal_index` — declared normals still point to the same pool location, which is correct.
- **DO NOT use the old "swap `vertices[1]` and `vertices[2]`"** — works only for tris. Quads and larger polys require `reverse()`.
- **UNIFORM application is essential.** If you skip some faces, the model ends up with mixed winding, which is WORSE than an inside-out flipped model: some areas show from outside, others from inside, unpredictable rendering. **Verify post-fix with Check B (edge-pair topology).**

Script: `outputs/flip_winding.py`.

### Verification and gotchas — see `dayz-p3d-audit` skill

To verify winding (Check A diagnostic, Check B edge-pair topology, Check C
vs vanilla), known pitfalls (`flip_winding.py` idempotency, Crate_Wooden
tolerated mixed winding, `face.flags |= 0x20000` failed to achieve double-sided rendering in Visual LOD
(remained transparent in-game; the "both sides" bit remains disputed between `0x20000` and
`0x00000020` from the wiki, and the wiki value has not been tested),
interaction with `make_double_sided.py`), and complete checklist when importing a
new Blender model → see `dayz-p3d-audit/SKILL.md` section
**WINDING DIAGNOSTICS — Deep Methodology** (moved 2026-05-04 from here).

## Debris spawn offsets — from crate selection centroids, NOT debris bbox
**Rule:** spawn offset of each debris from the **centroid of the selection with that name inside Visual LOD0 of the main crate**. Do NOT use the bbox of the debris individual .p3d.

**Reason:** both bboxes may differ by several cm because Object Builder recenters when exporting/importing the individual .p3d, whereas the named selection in the intact crate maintains the original pose. Using the individual bbox produces embedded or height-misaligned offsets.

```python
with open(crate_main_p3d, 'rb') as f:
    model = py3d.P3D(f)
visual_lod = next(l for l in model.lods if l.resolution == 0.0)
sel = visual_lod.selections['plank_front']  # selection por nombre, no bbox
pts = [p.coords for p in sel.points]
centroid = (sum(p[0] for p in pts)/len(pts),
            sum(p[1] for p in pts)/len(pts),
            sum(p[2] for p in pts)/len(pts))
# centroid = spawn offset of the corresponding debris
```

## Single-sided vs double-sided faces
.p3d exported from Blender are single-sided by default (0 back-twin pairs, `face.flags = 0x0`). This is correct for parts only visible from the outside (sides, floor, corners of a closed crate).

**Exception:** planks at the **ends** (Front/Back) on an open crate are visible from outside (intact box) AND inside (gaps between planks once broken or when spawning detached) → require back-twin.

`outputs/make_double_sided.py` duplicates each face of Visual LOD with inverted vertex order and negated normal, and extends selections to include twins. Does NOT touch Geo/Shadow/Memory (collision and shadow remain single-sided, as they should).

**Measured in-game:** setting `face.flags |= 0x20000` on single-sided faces of Visual LOD did not
achieve two-sided rendering: they remained transparent. The route that did work was duplicating
geometry (double-siding). This does not establish that DayZ ignores the "both sides" flag in general:
the bit remains in dispute (`0x20000` versus `0x00000020` from wiki), and wiki value has not been tested.

## Container_Base custom — requisitos no obvios
Inheriting from `Container_Base` is NOT enough by just declaring `scope = 2; model = ...;`. The resulting object takes no damage or bullets if config.cpp lacks:

1. `class Cargo { itemsCargoSize; openable; allowOwnedCargoManipulation; }` — some builds do not initialize the object as container without this.
2. `class GlobalArmor { class FragGrenade { ... } }` — without this the engine may not register projectile impacts.
3. `healthLevels[] = { {1.0, {"rvmat"}}, ... }` — modern format. **DO NOT** use `healthLevelValues[]` (legacy, silently breaks DamageSystem).

**Closed crates without player Cargo (Crate_Wooden case):** if loot spawns world-space via `EEKilled` and does not use Cargo, set `itemsCargoSize[] = {0, 0}`. Keep `class Cargo` empty because Container_Base needs it to initialize. If `{0,0}` yields RPT warning, plan B: inherit from `Inventory_Base` and remove entire `class Cargo`. See Pending in CLAUDE.md.

Reference: vanilla `WoodenCrate` in `DZ/gear/camping/config.cpp` lines 10074–10210.

## Inheriting a vanilla item drags in its conversions
`thermal_lining: Rag` would turn into whatever a rag turns into when it is attached, so the
config empties the inherited properties instead of overriding behaviour: `ChangeInventorySlot[] = {""}`,
`ChangeIntoOnAttach[] = {"",""}`, plus `repairableWithKits[] = {}` and `repairCosts[] = {}` — the
two `Change*` arrays carry a placeholder empty string, the two repair arrays are declared empty,
and none of the four is left out (Moon: core/items/thermal_lining/config.cpp:33-41, class at :23).

The distinction matters: leaving a property out keeps the inherited value, while writing it out
with empty or placeholder entries replaces it. Before inheriting from an item that reacts to
being attached, combined or placed, read its config for every `Change*` property and neutralise
the ones the new item must not inherit.

## Dynamic item physics (`ThrowPhysically`)
**Symptom:** items spawned with `CreateObjectEx(name, pos, ECE_CREATEPHYSICS|ECE_UPDATEPATHGRAPH)` + `dBodyApplyImpulse(ent, impulse)` appear **frozen in mid-air** without falling.

**Cause:** for items with `simulation = "inventoryItem"` + `physLayer = "item"`, `ECE_CREATEPHYSICS` creates the **collision shape** but leaves the rigid body **static/kinematic**. `dBodyApplyImpulse` on a non-dynamic body is silently discarded. Dynamics + gravity + lifetime must be activated.

**Fix correcto — `ThrowPhysically`** (firma en `P:\scripts\3_game\entities\inventoryitem.c:26`):
```
proto native void ThrowPhysically(DayZPlayer player, vector force, bool collideWithCharacters = true);
```
Internally does `CreateDynamicPhysics(ITEM_LARGE)` + `SetDynamicPhysicsLifeTime(...)` + applies force as impulse. It is the vanilla pattern (`miscgameplayfunctions.c:1329/1345/1353`, `plugindeveloper.c`).

```enforce
ItemBase debrisEnt = ItemBase.Cast(spawned);
debrisEnt.ThrowPhysically(null, impulse, false);
```

**Related APIs verified in `P:\scripts`:**
- `1_core\proto\enphysics.c:141` → `proto void dBodyApplyImpulse(notnull IEntity body, vector impulse);` — valid but ONLY on already dynamic body.
- `1_core\proto\enphysics.c:64-69` → `dBodyActive`, `dBodyDynamic`, `dBodyIsDynamic`, `dBodyEnableGravity`.
- `3_game\entities\object.c:456-458` → `CreateDynamicPhysics(int interactionLayers)`, `EnableDynamicCCD(bool)`, `SetDynamicPhysicsLifeTime(float)` — `Object` members, manually usable.
- `3_game\global\dayzphysics.c:1-29` → enum `PhxInteractionLayers { NOCOLLISION, DEFAULT, BUILDING, CHARACTER, VEHICLE, DYNAMICITEM, DYNAMICITEM_NOCHAR, ROADWAY, ... }`. Vanilla uses `DYNAMICITEM` for inventory items.
- `4_world\entities\itembase.c:4534` → `StopItemDynamicPhysics()` ⇒ `SetDynamicPhysicsLifeTime(0.01)`. Confirms that lifetime keeps dynamics alive.

**Manual pattern** (fine control without `ThrowPhysically`):
```enforce
obj.CreateDynamicPhysics(PhxInteractionLayers.DYNAMICITEM);
obj.EnableDynamicCCD(true);
obj.SetDynamicPhysicsLifeTime(20.0);  // without this the engine puts it to sleep
dBodyEnableGravity(obj, true);
dBodyApplyImpulse(obj, impulse);
```

## Quantity in magazines (`ServerSetAmmoCount`)
**Silent bug:** `ItemBase.SetQuantity(N)` on a Magazine (actual mags `Mag_*` and ammo piles `Ammo_*` — both extend `Magazine_Base`) does NOT fill internal ammo count. Admin requests `quantity=30` and mag spawns with 0 bullets.

**DWIM fix** for "quantity" in loot presets:
```enforce
if (node.quantity >= 0.0)
{
    Magazine mag = Magazine.Cast(ent);
    if (mag)
    {
        mag.ServerSetAmmoCount(node.quantity);
    }
    else
    {
        ItemBase ib = ItemBase.Cast(ent);
        if (ib)
            ib.SetQuantity(node.quantity);
    }
}
```
Cast a `Magazine` primero (cubre mags + ammo piles), fallback a `ItemBase.SetQuantity` para stackables normales (Rag, PaperSheet, etc.).

**Firmas verificadas:**
- `4_world\entities\itembase\magazine\magazine.c:70` → `proto native void ServerSetAmmoCount(int ammoCount);`
- `3_game\entities\entityai.c:2227` → `bool SetQuantity(float value, bool destroy_config = true, bool destroy_forced = false, bool allow_client = false, bool clamp_to_stack_max = true);`

Vanilla uses `ServerSetAmmoCount` in 20+ places (`weapon_base.c:825`, `cfgplayerspawnhandler.c:330,340`, `recipebase.c:314,420`, etc.). Live implementation: `Crate_Wooden.c::ApplyNodeAttributes`.

## Schema migration JSON — ExpansionSettingBase pattern
**Problem:** I evolve schema (add fields), admin with old JSON lacks those fields. If constructor injects "didactic examples", on Load those examples remain intact → admin sees loot appearing out of nowhere, not knowing why.

**Canonical pattern** (reference: `salutesh/DayZ-Expansion-Scripts/ExpansionGarageSettings.c::OnLoad`):

1. `static const int SCHEMA_VERSION = N;` in config class. Bump N when adding fields.
2. **Minimal constructor:** numeric/scalar defaults only + `new array<T>` (empty so serializer does not receive null). `version = 0` as "not loaded yet" sentinel.
3. **Separate `Defaults()` method:** populates all fields with factory + examples. Idempotent (`Clear()` before `Insert()` in arrays).
4. **`LoadOrCreate` pattern:**
   - JSON does not exist → `cfg.Defaults(); SaveToDisk(cfg);`
   - JSON exists + load OK + `cfg.version < SCHEMA_VERSION` → `fresh = new Cfg; fresh.Defaults();`. Copy NEW fields via incremental migration (`if (cfg.version < 2) { ... }`, `if (cfg.version < 3) { ... }`). Then `cfg.version = SCHEMA_VERSION; SaveToDisk(cfg);`.
   - JSON exists + load FAILS → `cfg.Defaults()` ONLY in memory, do NOT overwrite file (admin may be editing with typo).

**Result:** server with old JSON performs transparent auto-upgrade → RPT shows `Migrating CrateConfig v1 -> v3` + JSON is resaved with new fields + didactic examples. Zero silent surprises.

Live implementation: `Crate/scripts/4_World/Crate_Config.c::LoadOrCreate` + `Defaults` (version history right there).

## LBmaster preset integration — `#ifdef` opcional
**Contract:** optional compile-time dependency. Do NOT add `LBmaster_Core` to `requiredAddons` of CfgPatches. Wrap ALL LB code in `#ifdef LBmaster_Core`. This way the mod compiles/runs on servers without LBmaster (with internal fallback) and uses LB when loaded.

**Verified APIs in `LBmaster_Core/scripts/`:**
- `LB_PresetBase.c:92` → `static void SpawnPresets(PlayerBase player, array<LB_PresetBase> presets, EntityAI parent, vector altPos = vector.Zero, float radius = 0.0)`
- `LB_PresetBase.c:138` → `void SpawnPreset(PlayerBase player, EntityAI parent, vector altPos = vector.Zero, float radius = 0.0)`
- `LB_PresetLoader.c:146` → `LB_PresetBase GetPreset(string name)` — null if not found.
- `LB_PresetLoader.c:189` → `array<LB_PresetBase> FindPresets(TStringArray arr)` — empty if nothing matches.
- `LBConfigLoader.c:6` → `static ref T1 Get;` — **static property, no parentheses**. Access: `LB_PresetLoader.Get.GetPreset(...)`, NOT `LB_PresetLoader.Get().GetPreset(...)`.

**Critical semantics:**
- `SpawnPreset` (instance, 1 preset) → enters directly into `minSpawnTries/maxSpawnTries` loop and **ignores the preset root chance** ⇒ guaranteed spawn.
- `SpawnPresets` (static, N presets) → **applies chance logic** (global weighted + individual) before spawning. With `individualChance = false` and chances < 1.0 it may spawn nothing.

Precedent for using `#ifdef LBmaster_Core`: `LFPowerGrid/scripts/4_World/LFPG_NetworkManager.c:370`, `LFPG_BalanceProvider_LBmaster.c:8`. Live implementation: `Crate_Wooden.c::TrySpawnLBPresets`.

## Loot resolution cascade — multi-tier pattern
For mods with multiple optional loot sources, recommended order in dispatcher:

1. **Tier 1 (most complex):** external system (LBmaster presets). Conditioned on admin toggle (`useLBPresets`). If framework not loaded or preset does not resolve → RPT warning + fallthrough to Tier 2.
2. **Tier 2 (medium):** native mod table with recursive nested attachments. If `lootTable.Count() == 0` → silent fallthrough to Tier 3.
3. **Tier 3 (simple):** flat list of classnames. Legacy. Empty → fallthrough to Tier 4.
4. **Tier 4:** no-op + RPT `All loot tiers empty -> crate broke without spawning any loot` (admin notices config is empty).

**Advantage:** admin moves up/down ladder depending on what they have on server. New mods do not break old JSONs (natural fallback). Admin without external framework still gets loot via Tier 2 or 3.

Live implementation: `Crate_Wooden.c::DispatchLootSpawn`.

## Player voice event ids (`m_SoundVoiceAnimEventClassID`)

The engine numbers the player's voice events one by one; a mod that re-skins the voice per
headgear keys its mirror sound sets by that number, and the set names give the list. Ids seen
in that table: 1 staminaDownLight, 2 staminaDownHeavy, 3 staminaUpHeavy, 4 staminaUpLight,
8 cough, 9 sneez, 10 laugh, 11 freezing, 12/13 takingDamageLight/Heavy, 16/17 meleeAttack/Heavy,
18 jump, 19 pickUpHeavy, 20 holdBreath, 21 releaseBreath, 22 exhaustedBreath, 23 vomit,
24 blow_fireplace, 25 inhale_fireplace, 26 staminaUpEnd, 27 generalgrunt, 28 pain, 30 hot,
31-33 gaspingForAir Empty/5perIdle/10perIdle, 200 drinking, 201-204 takeASip
sip/swallow/welldrinking/riverdrinking, 888 eating, 889-892 fruit/boxfood/tablets/snow,
900 Drowning, 901 UnderwaterBreathHold, 902 Thirst, 903 pushHeavy, 904 PneumoniaGasping,
905 fishingPushHeavy (Moon: core2/scripts/4_World/MoonRemoteVoice.c:31-250). 907 is
`HEAVY_BREATHING` (`skills/dayz-sound-system/references/dayz-1-30-sound.md:83`). 23333 is not
vanilla: the mod injects its own `vomitShort` under it (Moon: core2/scripts/4_World/MoonRemoteVoice.c:246-250).

Without this list a voice event can be neither replaced nor debugged by name: the engine calls
the id, and the only place the id appears is the sound-set keying.

## Paper map on a custom terrain

A paper map item is a set of textures plus four switches that decide how much the engine paints
on top. `mapTextureClosed` / `mapTextureOpened` / `mapTextureLegend` point at your own `.paa`,
and `mapDisplayNameKey = "#STR_CfgVehicles_ChernarusMap0"` keeps the item reading as a Chernarus
map in the UI (Moon: world/config.cpp:653-657). `maxSatelliteAlpha = 1` with
`alphaFadeStartScale = 1` / `alphaFadeEndScale = 2` makes the texture behave as the satellite
layer at close zoom; `userMapPath = ""` plus `maxUserMapAlpha = 0` disables player marks
entirely; `minTreesInForestSquare = 0` and `minRocksInRockSquare = 0` stop the engine drawing
forests and rocks over a pre-baked image (Moon: world/config.cpp:658-664). For place names baked
into the texture, set the `CfgLocationTypes` class `Village` colour alpha to 0
(`color[] = {0.29,0.6,1,0}`) so no engine label is painted on top (Moon: world/config.cpp:795-800).

## CfgWorlds.Weather.LightingNew: one phase for the whole day

`CfgWorlds > <world> > class Weather > class LightingNew` takes one block per sky phase —
`C_Night`, `C_Astro1..3`, `C_Nautical1..3`, `C_Civil1..3`, `C_Day0/4/8/12/16/35/60`, and the
overcast `O_*` set, 28 in all. Declaring a full `C_Night` and then the other 27 as empty
subclasses of it (`class C_Astro1: C_Night{};` …) makes the world look the same at every hour
and leaves nothing to maintain (Moon: world/config.cpp:403-461). The look lives in the phase
block: `sunAngle = -18` (sun below the horizon), `sunOrMoon = 0`, `diffuse {0.27,0.37,0.39}`,
`ambient {0.072,0.08,0.094}`, `sky {0.01,0.01,0.01}`, `desiredLuminanceCoef = 0.35`,
`EVMin 1` / `EVMax 2.5`, `starsIntensity 0.07`, `spaceIntensity 0.3`, `atmosphereIntensity 0.09`,
`rayleigh {0.01,…}`, `mie {0.001,…}`, `cloudsColor {0,0,0}`, `swBrightness 0`,
`filmGrainIntensity 0` (Moon: world/config.cpp:405-433). `EVMin`/`EVMax` bound the exposure the
engine may use — too narrow and no dynamic range is left — and `desiredLuminanceCoef` is the
target brightness. The same table can also be shipped as a text file and reloaded at runtime;
see `knowledge/dayz-world-lighting.md`.

## Zone circles derived from map place names

Three pieces that only pay off together when areas come from map data (place names, hand-made
JSON) instead of hand-placed circles: the radius, the world id the record belongs to, and the
rule that picks one zone when two overlap.

### Radius from the nearest neighbour (a Voronoi by halves)

`radius = min(maxRadius, 0.5 * (distance to the nearest other centre))`, then clamped up to
`minRadius`, with `maxRadius < 1 → 1` and `minRadius > maxRadius → maxRadius` before the loop
runs (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2944-2984). The defaults are
300 m and 100 m (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2732-2733). Two
villages 400 m apart get 200 m each and no circle overlaps its neighbour; an isolated hamlet
keeps the 300 m maximum. It is a radial Voronoi by halves — O(n²) once at boot, no per-zone
authoring — and its cost is that a dense cluster shrinks every zone to the floor, so `minRadius`
is the value that has to be honest.

### World ids and the alias table

`GetGame().GetWorldName()` returns the runtime id (`enoch`, `chernarusplus`, `sakhal`,
`deerisle`). Admins and third-party tables write `Livonia`, `Chernarus`, `chernarus+`,
`deer isle`, so fold them before comparing: `ToLower`, then `livonia → enoch`,
`chernarus` and `chernarus+ → chernarusplus`, `deer isle → deerisle`
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2382-2403). A zone record is the
flat tuple `(Map, Name, PositionX, PositionZ, Radius)` with horizontal X/Z and the radius in
metres; `Map` accepts `""` or `"*"` as "any terrain", otherwise the normalized id. Watch the
asymmetry: default zones are dropped server-side when they do not match the world
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:2882-2886), custom ones are loaded
unfiltered and travel to every client, where the world test happens at pick time
(Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:3010-3040,
moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:2394-2412). One typo in `Map`
on a custom zone therefore ships dead data to every player instead of failing on the server.

### Picking the current zone: proportional score, not nearest

Two overlapping zones must resolve to one. Score `d² / r²` per zone and keep the minimum — the
zone the player is most *centred* in, which in concentric circles is the smallest one, not the
closest centre (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:2435).
Reject `d² > r²` first; the radius is clamped to 1..10000 m and the name upper-cased when the
zone is validated (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:1265-1276).
Leaving a zone starts a 15 s per-zone cooldown; re-entering during it stores a pending name,
announced only when the cooldown expires, the player is still inside and nothing else is on
screen (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:2247-2298,
constants at :300-301, check loop every 0.50 s). Nearest-centre picks the big zone wrapped
around a small one; the ratio never does.
