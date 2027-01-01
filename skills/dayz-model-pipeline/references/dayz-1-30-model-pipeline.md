# DayZ 1.30 — model pipeline deltas

Companion to `SKILL.md` § DayZ 1.30. The LOD resolution table, py3d assembly
path, winding rules, and artist-return preflight (SP-246) still hold. This file
is the 1.30 engine/config delta for meshes, proxies, houses, and cache.

Line numbers are from files opened under `exp\` (and the official changelog
transcription). Digest O/F/H line numbers were **not** copied.
Since 2026-12-05 the line numbers are those of stable 1.30.164423; the `exp\` paths stay (`_shared/dayz-conventions.md` §Vanilla line numbers: which build).

## Inventory-attachment proxy position on dedicated server

(until 1.29: if the proxy triangle was missing from the **final** visual LOD, a
dedicated server could report the attachment at the parent origin / mesh
center.) (since 1.30 [CHANGELOG]: the server falls back to the **View
Geometry LOD** to read the inventory-attachment proxy position.)

Official changelog (`work\changelog-1.30-exp-modding.md:39`):

> Fixed: Getting the position of an inventory attachment proxy on the server
> will now use the view geometry LOD to prevent getting the center of the
> parent object if the proxy was not defined in the final lod

[DESIGN] Duplicate the proxy triangle + `proxy:…p3d.NNN` selection in
ViewGeometry (6.0e15), not only in Resolution LODs. The visual-LOD requirement
in `memory-and-selections.md` remains; ViewGeometry is now the server-side
fallback, not a substitute for visual proxies.

There is no Enforce Script call-site in this extract that names the LOD
fallback — it is engine C++. Do not invent an API for it.

## A proxy model with an inventory slot in the collision levels of a building without inventory closes the client

**Rule:** in a building or any other static object without inventory, no proxy
whose model has a `CfgNonAIVehicles` class `Proxy<model name>` with
`inventorySlot` goes in Geometry, View Geometry or Fire Geometry. The section
above puts attachment proxies in View Geometry; that is only for an object that
has that slot. In an object without inventory the same proxy closes the client.

[EXACT][CLAIM-SLOT-PROXY-BUILDING-CLOSE-130] Symptom, as somebody would search
for it: `Access violation. Illegal read ... at 0x0`, instruction
`DayZDiag_x64.exe+0xb459f6` (DayZDiag 1.30.164484), script stack `OnStepEvent`,
`4_World/entities/dayzplayerimplement.c:3396`. The client closed twice
(2026-12-23 and 2026-12-25), client and server on one PC, when the player walked
next to a mod building. That line is the vegetation sound of the footsteps:
every third step event (`m_StepCounterVegetation` incremented at
`4_World/entities/dayzplayerimplement.c:3383`, tested `>= 3` at line 3385) it
calls `g_Game.IsBoxCollidingGeometry(position, orientation, edgeLength,
ObjIntersectView, ObjIntersectNone, ...)` with `edgeLength = Vector(0.75, 2.5,
0.75)` (`4_World/entities/dayzplayerimplement.c:3391`). So the query runs
against the View Geometry of whatever is near any walking player, with nobody
aiming or using anything. The building was static, without inventory, and cited
`dz\gear\books\book_kniga.p3d` as a proxy in its collision levels, to decorate a
room. The game has a class for that model, `CfgNonAIVehicles/ProxyBook_kniga :
ProxyAttachment`, with `inventorySlot[] = {"Book"}`
(`DZ/gear/cooking/config.cpp:2077`). The reading of the two dumps: for such a
piece the engine asks the building's inventory for that slot, and the pointer to
the inventory is null. A piece without such a class has slot -1 and the engine
skips that step. In both dumps the piece is the book: the two dumps are two
different buildings, and in each one the (inverse) matrix of the piece matches
the `book_kniga` proxy of that building; the slot number is the same in both
(5120167). Read from the dumps and the files; the engine step itself
was not run again.

The usual models are the ones that can be picked up or attached. The game's
configs give 253 models a `CfgNonAIVehicles` class `Proxy<model name>` with an
`inventorySlot`; one of them (`part`) has it empty, so 252 models have at least
one slot. Examples: `book_kniga` ("Book"), `cookingpot` ("CookingEquipment"),
`walkietalkie` ("WalkieTalkie"), `alarmclock` ("TriggerAlarmClock"), `bp_rope`
("Rope", "Material_FPole_Rope"), `battery_car` ("CarBattery", "LargeBattery"),
`battery_truck` ("TruckBattery", "LargeBattery") and `tomato_seeds`
("SeedBase_1" to "SeedBase_13").

Check before packing: list the proxy names of the Geometry, View Geometry and
Fire Geometry levels with `python -m py3d info model.p3d`. `lod.N.kind` names the
level and `lod.N.selections` lists each proxy as `proxy:...\model.NNN(Np/Mf)`:
the model name with or without `.p3d`, then `.NNN`, then the point and face
counts of the proxy triangle, for example
`proxy:dz\gear\books\book_kniga.001(3p/1f)` (py3d writes the name without
`.p3d`; it reads MLOD only, not ODOL). Compare the model file name without
extension with the game's `CfgNonAIVehicles` classes: a class `Proxy<model name>`
with `inventorySlot` marks a model that must stay out of those three levels on an
object without inventory.

[EXACT][CLAIM-SLOT-PROXY-CENSUS-130] What the game's own models do: of the 3,562
models in the installed `structures*.pbo` (DayZ 1.30, ODOL v56; 2,642 under
`dz\structures` and 920 under `dz\structures_bliss`, two sibling prefixes), all
read, none unreadable, the only ones that cite a model with a slot in Geometry,
View Geometry or Fire Geometry are `garden_plot` (proxy `tomato_seeds`, slots
`SeedBase_1` to `SeedBase_13`) and `radio_panelbig`, `radio_panelpas` (proxy
`battery_car`, slots `CarBattery`, `LargeBattery`); those three are objects with
an inventory. `wreck_truck01_aban1_command` and `wreck_truck01_aban1_firetruck`
cite `replacement_headlight` (slots `Reflector_1_1`, `Reflector_2_1`) only in
the visual levels.

What to do instead: keep the slot model out of Geometry, View Geometry and Fire
Geometry of an object without inventory. Two of the game's `wreck_truck01*`
models (`wreck_truck01_aban1_command`, `wreck_truck01_aban1_firetruck`) keep
`replacement_headlight` only in the visual levels. [DESIGN] A copy of the mesh in
the mod's own `.p3d`, under a name that no `Proxy*` class has, would have slot -1
and the engine would skip that step: this is an inference from the slot check
above, not tried in game.

Not tried: walking next to the corrected building in the game; whether the engine
draws such a proxy when it is only in the visual levels of a building; a retail
client; a dedicated server.

## `-cacheP3D=0/1` and `.p3dcache` next to unbinarized meshes

(since 1.30 [CHANGELOG], `work\changelog-1.30-exp-modding.md:11`):

> Added: '-cacheP3D=0/1' command line launch option, creates .p3dcache files
> next to .p3d files to allow for quicker subsequent launches of the
> Game/Buldozer when working with unbinarized assets

[DESIGN] Use it on DayZDiag / Buldozer loops that iterate **MLOD** `.p3d` (not
yet AddonBuilder-binarized). The cache files are siblings of the `.p3d`; they
are not packed into a shipping PBO. Binary `.p3d` / `.p3dcache` are not in
`exp\`; existence of the flag is changelog-only.

Cross-ref launch argv: the `since 1.30` note at the top of `dayz-test-ingame` `SKILL.md` and
`dayz-test-ingame/references/dayz-1-30-test-ingame.md`.

## `disableSimulation` on house-based entities

(since 1.30 [CHANGELOG], `work\changelog-1.30-exp-modding.md:13`):

> Added: 'disableSimulation' config parameter to house-based entities to
> eliminate unnecessary entity ticking impacting client/server performance

Script API on `Entity` (verified):

```
// [EXACT] exp\scripts\scripts\3_Game\Entities\Entity.c:1-6
class Entity extends ObjectTyped
{
	proto native void DisableSimulation(bool disable);

	//! Returns whether simulation is disabled
	proto native bool GetIsSimulationDisabled();
```

[UNVERIFIED] No extracted `config.cpp` under `exp\` in this build contains a
vanilla `disableSimulation = 1;` assignment (Digest O §6.3 / Digest H §6.3). The
config key is engine-side; the script natives are exact. Prefer the config
parameter on static `House` / house-based classes that never need per-tick
simulation; use `DisableSimulation(true)` only when toggling at runtime.

## Selection `liquid_source` (wells / liquid interactables)

(since 1.30) Liquid actions that target a **well object** (not a pond
surface) look up ViewGeometry components named `liquid_source`:

```
// [EXACT] exp\scripts\scripts\4_World\Classes\UserActionsComponent\Actions\ActionConstants.c:175-181
class UAMisc
{
	const float FLAG_STEP_INCREMENT = 0.2; //0..1
	const float CONSUMPTION_SLOWDOWN_COEF_HOT = 5.0;
	
	const string LIQUID_SOURCE_SELECTION = "liquid_source";
};

```

Call-sites (same string, ViewGeometry level): `ActionWashHandsWell.c:38`,
`ActionDrinkWellContinuous.c:54`, `ActionWashHeadWell.c:38`,
`cctliquidframeprobe.c:260` (`CCTLiquidFrameProbe.IsWellComponentValid`, called from `CCTLiquid.c:100`; 1.30.164289 `CCTLiquid.c:89`) (`GetActionComponentsForSelectionName(…GetViewGeometryLevel(),
UAMisc.LIQUID_SOURCE_SELECTION, …)`).

[DESIGN] A custom well / pump `.p3d` that should accept wash/drink/fill must
carry a named selection `liquid_source` on **ViewGeometry**, not only a memory
point. Pond/sea surfaces go through `CCTLiquid` without this selection.

## `StaticObjectType` + `CfgNonAIVehicles` `VegetationSounds`

(since 1.30) New type class. Absent from `stable-1.29`. Loads optional
per-object vegetation step sounds from config:

```
// [EXACT] exp\scripts\scripts\3_Game\Entities\StaticObjectType.c:1-15
class StaticObjectType : EntityType
{
	//may not contain every soundset info, defaults from DayZPlayerType used in that case
	protected ref map<int, ref SoundObjectBuilder> m_CustomVegetationSoundsMap; //<stepEventID, SoundObjectBuilder>
	
	void StaticObjectType()
	{
		LoadCustomStepSounds();
	}
	
	protected void LoadCustomStepSounds()
	{
		string pathBase = "CfgNonAIVehicles " + GetName() + " VegetationSounds";
		if (!g_Game.ConfigIsExisting(pathBase))
			return;
```

Vanilla **player** vegetation macros live on `SurvivorBase` (not
CfgNonAIVehicles) — example:

```
// [EXACT] exp\characters_data\DZ\characters\data\config.cpp:258-264
		class VegetationSounds
		{
			class bush_walkErc
			{
				soundSet = "bush_walkErc_SoundSet";
				animEventIds[] = {1,2,23,24,51,52};
			};
```

[UNVERIFIED] This extract has **no** `class VegetationSounds` under a
`CfgNonAIVehicles` config.cpp (only the SurvivorBase block above). The loader
path is exact; a shipping bush/tree example is not in the public PBOs here.
Sound-set authoring belongs to `dayz-sound-system`.

## Animation graphs `.agr` → Enfusion `.agf` (out of scope for model.cfg)

Digest O attributed `.agr` / 250-bone / `skeletons.anim.xml` claims to
`references/animations.md`. That file is **model.cfg object animation**
(CfgSkeletons / CfgModels). It never mentioned `.agr`, a 250-bone cap, or
`skeletons.anim.xml`. Those are the **player/infected Enfusion animation
graph** (skill `dayz-animation-pipeline`).

(since 1.30 [CHANGELOG], `work\changelog-1.30-exp-modding.md:24, 30-31, 43`):
animation-graph files use Enfusion config format; the 250 global bone limit is
removed; most of `skeletons.anim.xml` is unused except the `lod` attribute.

**This skill's model.cfg contract does not change.** Do not convert object
`model.cfg` to `.agf`. Character/infected graph ports belong to
`dayz-animation-pipeline`.

## Unpacked-mod / named filesystem (packaging implication)

(since 1.30 [CHANGELOG]: `-mod` may point at a physical folder; RV configs
read unpacked; mods get a named filesystem —
`work\changelog-1.30-exp-modding.md:25-28`.) Iteration of **config.cpp** no
longer always requires AddonBuilder. Unbinarized `.p3d` still benefit from
`-cacheP3D`. Shipping / Workshop still packs a PBO. Operational launch:
`dayz-test-ingame`.

## Models you binarize are ODOL v56 (DayZ Tools 1.30.164.078)

(until the DayZ Tools update of 2026-10-15: `binarize.exe` wrote mod models as
ODOL v55.) (since DayZ Tools Steam build 25460346, installed 2026-10-15 21:47
UTC, `binarize.exe` 1.30.164.078: they come out as ODOL v56, the version of the
1.30 vanilla models.)

[EXACT][CLAIM-ODOL-V56-BINARIZE-130] One MLOD binarized by AddonBuilder before and after that update: the first 205 bytes are equal except the version (bytes 4-7); the v56 file has 4 more zero bytes inside a run of zeros in the model info (30 bytes in v55, 34 in v56); the 8 LOD start and end offsets after it are 4 higher; nothing else differs. A reader written for v55 fails on the v56 file.

[EXACT][CLAIM-ODOL-V56-MODEL-INFO-FIELD] Where the 4 bytes sit, which that pair cannot tell: in 488 vanilla 1.30 models, each compared byte by byte with the v54 file of the same model from an earlier game build, the v56 file has 4 zero bytes right after the float the debinarizer's `odol_reader` reads as `ht_min`, before the one it reads as `ht_max`; with them removed, 471 match their v54 file past the skeleton, until the v56 file has one byte more where `odol_reader` ends the v54 model info (in 102 the difference shows one byte before that end, in 5 one byte after it), and the other 17 already differ before `ht_min`. In the pair above that float is the 1.0 at bytes 201-204, so the new bytes are 205-208. Five of the 488 have non-zero floats there and fix the place; in the others a run of zeros would let it slide. What the field holds is not known; it is 0.0 in the 7,554 models of the installed game (2027-01-01). That reader had its names shifted by one: the float it called `ht_min` is the draw importance (it equals the `drawimportance` property of the model), and `htMin`, `htMax`, `afMax`, `mfMax`, `mFact` and `tBody` come after the new field (60, 1800, 30, 0, 1, 37 in animals and characters). LOD ends that come out exact do not prove the place: read after `shadow_buffer_source` instead, the 4 bytes still end every LOD exactly in the same 489 of 500 vanilla models, but give different model-info values for 92 of them. The other 11, all animated (tents, locks, a spotlight, garden plots, `pepper_plant`), fail wherever the 4 bytes are read while their v54 files parse, so v56 changes something more in them: one zero byte before the `hasAnims` flag, which v55 also has (identified 2027-01-01; with it the 7,554 models open and every LOD read to its end).

## Migration checklist (model / config)

1. Inventory attachments: proxy triangle in visual LODs **and** ViewGeometry.
2. Custom wells: ViewGeometry selection `liquid_source`.
3. Static houses with no tick: consider `disableSimulation` (config key
   [CHANGELOG]; script toggle `Entity.DisableSimulation`).
4. Unbinarized mesh loop: `-cacheP3D=1` on Diag/Buldozer.
5. Duplicate **members** inside one config class now fail binarize — see
   `dayz-pbo-build`.
6. Custom character/infected **graphs**: `.agf` via Workbench, not this skill.
7. Your own ODOL tooling (debinarizers, parity gates) must read v56 before it
   reads a model binarized by DayZ Tools 1.30.164.078. Later builds were not
   measured: read the version in bytes 4-7 of each model before choosing a reader.
