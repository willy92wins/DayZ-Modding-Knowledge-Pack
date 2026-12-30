# Config Wiring and Damage Materials

Use this reference when connecting textures and materials to DayZ configs.

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line. Statements cited that way are `source_verified` — read in the mod's files, not run in game.

## Texture-only hidden selection

Use `hiddenSelectionsTextures[]` when only the color/albedo changes and material response remains the same.

[DESIGN]

```cpp
hiddenSelections[]=
{
	"camo"
};
hiddenSelectionsTextures[]=
{
	"myaddon\data\asset_co.paa"
};
```

**List the selection in `sections[]` of `model.cfg` too, before binarizing.** Without it Binarize joins its faces to the rest, and the textures and materials of the config change nothing, without a warning (photographed on
three static test models, 2026-12-29). (claim: CLAIM-TEX-HIDDEN-SECTIONS)

**A selection named in `hiddenSelections[]` with nothing in the other two lists is not drawn** (photographed on four balls, 2026-12-30; claim: CLAIM-TEX-HIDDEN-SELECTION-BLANK). A texture or a material, either of the
two, is enough to draw it. The game hides parts this way on purpose, like the flame of `Blowtorch` (`P:\DZ\gear\tools\config.cpp:6201-6204`) or the Christmas lights of a shelter (`P:\DZ\gear\camping\config.cpp:49-62`), and
shows them from a script with `SetObjectTexture`. Check the name of the selection in the model and in the config before using it. *(Until 2026-12-30 this paragraph called `camoGround` a trap; it is this rule.)*

## Material swap through config

Use `hiddenSelectionsMaterials[]` when the material itself changes: SMDI, normal, emissive, glass response, or damage material.

[EXACT] Vanilla AKM pattern:

```cpp
hiddenSelectionsTextures[]=
{
	"dz\weapons\firearms\AKM\data\akm_co.paa"
};
hiddenSelectionsMaterials[]=
{
	"dz\weapons\firearms\AKM\data\AKM.rvmat"
};
```

Source: `P:\DZ\weapons\firearms\akm\config.cpp:205` to `:212`.

[DESIGN] Adapted addon pattern:

```cpp
hiddenSelections[]=
{
	"camo"
};
hiddenSelectionsTextures[]=
{
	"myaddon\data\asset_co.paa"
};
hiddenSelectionsMaterials[]=
{
	"myaddon\data\asset.rvmat"
};
```

The arrays must align with the model selections. Do not add a material path for a selection that does not exist.

**When you replace only one material, keep the other slots as `""`.** [EXACT] An empty string holds the position
without replacing the inherited material, so the array stays index-aligned with `hiddenSelections[]`. The mod's
PSO family is the full case — five selections, `reddot` and `camo2` deliberately empty — and its subclass repeats
the same array verbatim (Moon: lensfix/config.cpp:303, Moon: lensfix/config.cpp:685). The rule above is the other
half: `""` is how you skip a slot that *does* exist; deleting the entry and shifting the rest is what breaks the
alignment.

### Multi-material models: clear the inherited hidden selections (added 2026-11-30)

A vanilla parent declares its own selection, and the name differs by family: the M4A1 has
`hiddenSelections[]={"camo"}` with its own textures and material
(`P:\DZ\weapons\firearms\m4\config.cpp:84` to `:87`, `:220` to `:227`), while a torso base
uses `hiddenSelections[]={"personality"}` and a concrete torso overrides only its texture and
material (`P:\DZ\characters\tops\config.cpp:37` to `:44`, `:46` to `:55`). A subclass that
does not redeclare those arrays inherits the donor selection and its camo texture/rvmat as
declared in config; that declaration alone does not prove the engine applies it over the
model's own per-face materials.

When the `.p3d` carries its own per-face materials (one material slot per surface, no single
selection meant to be repainted), emit all three arrays empty on the subclass:

[DESIGN]

```cpp
hiddenSelections[]          = {};
hiddenSelectionsTextures[]  = {};
hiddenSelectionsMaterials[] = {};
```

Keep a single selection (`camo` on weapons, `camo1` in the addon's clothing config,
`personality` on the vanilla torso above) plus texture and material entry only when every
visible face is meant to use one texture/material pair. When one part must keep the parent's
selection layout (for example a flashlight part), do not clear that part's arrays: the addon
emits no hidden-selection arrays for the flashlight part, so it inherits the parent's instead
of copying them. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Shared material: one texture set, one rvmat (added 2026-11-30)

Deduplicate by material name, not by slot index: the addon keys its reuse table by
`material.name`, so two slots with the same material name share one `_co`/`_nohq`/`_smdi`/`_as`
set (where those maps exist) and one `.rvmat`; baking them twice produces duplicate files
that can drift. Name the output by asset and the slot index of the material's first occurrence
(`<asset>_<slot>_co.paa`, `<asset>_<slot>_nohq.paa`, `<asset>_<slot>.rvmat`) rather than from
the source texture file alone, because two source textures can share a basename. Keep the
slot-to-material mapping for the config, and record the chosen surface class on the material
for auditability. The dedup key is the name alone, so a renamed copy of the same material
(for example a `.001` suffix) does not merge and bakes twice. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Damage and destruct health levels

Use `healthLevels[]` to bind normal, damaged, and destroyed materials.

[EXACT] Vanilla AKM structure:

```cpp
healthLevels[]=
{
	{ 1, { "DZ\weapons\firearms\AKM\data\AKM.rvmat" } },
	{ 0.69999999, { "DZ\weapons\firearms\AKM\data\AKM.rvmat" } },
	{ 0.5, { "DZ\weapons\firearms\AKM\data\AKM_damage.rvmat" } },
	{ 0.30000001, { "DZ\weapons\firearms\AKM\data\AKM_damage.rvmat" } },
	{ 0, { "DZ\weapons\firearms\AKM\data\AKM_destruct.rvmat" } }
};
```

Source: `P:\DZ\weapons\firearms\akm\config.cpp:296` to `:335`.

For custom assets:

- keep normal/damage/destruct material stage layouts aligned;
- change Stage3 to a damage/destruct overlay texture;
- keep Stage1 normal and Stage5 SMDI consistent unless damage should also change those maps;
- verify the class hierarchy actually uses `DamageSystem` for the asset type.

### Redeclare healthLevels and list every material (added 2026-11-30)

`healthLevels[]` is inherited, and the inherited entries point at the parent's rvmats:
re-skinning a mesh without redeclaring the levels leaves the damage states switching to the
donor's materials. Vanilla concrete subclasses redeclare them — the hatchback hood base
(`P:\DZ\vehicles\wheeled\config.cpp:1060`) and its blue variant (`:2996`) each declare their
own levels; a doors damage zone likewise declares its own zone levels (`:974`).

When the model has several materials, each level lists every material's rvmat in the same
order as the slots, not one rvmat for all:

[DESIGN]

```cpp
healthLevels[]=
{
	{ 1.0, { "myaddon\data\a.rvmat", "myaddon\data\b.rvmat" } },
	{ 0.7, { "myaddon\data\a.rvmat", "myaddon\data\b.rvmat" } },
	{ 0.5, { "myaddon\data\a_damage.rvmat", "myaddon\data\b_damage.rvmat" } },
	{ 0.3, { "myaddon\data\a_damage.rvmat", "myaddon\data\b_damage.rvmat" } },
	{ 0.0, { "myaddon\data\a_destruct.rvmat", "myaddon\data\b_destruct.rvmat" } }
};
```

A face whose material is not in the first level keeps it at every health (next section). A weapon that looks new only in first person has another cause (`weapon-texturing.md`, "Wear that does not show in first person").
Vanilla also shows two variants worth copying instead of inventing: a level can be an empty
array (`{}` at `P:\DZ\vehicles\wheeled\config.cpp:940`), and the 0-health entry can be the
literal string `"hidden"` to make the part vanish (`:960` to `:962`).

#### What the first level has to name (added 2026-12-28)

(claim: CLAIM-TEX-HEALTHLEVELS-MATCH) **The material written in the `.p3d`**, not the one that `hiddenSelectionsMaterials[]` puts over it. Photographed:

- Three test items took the materials of their twenty selections from `hiddenSelectionsMaterials[]` and named exactly those in the first level. Nothing changed at 60, 40, 20 and 0 % of health.
- An item whose first level named the `.rvmat` of its model changed at every level.
- Vanilla variants that put on a material of their own, in no level, do show the damage of their parent: the model carries the parent's material, and the parent's levels name it.

So look the material up in Object Builder and write that one in the first level, also when a variant always covers it. When a level changes, the new material replaces whatever the configuration or a script had put
on that face. To photograph a level, wait some seconds after `SetHealth01`: 2 s later an item on the ground still showed the one before.

#### How the lists of the levels are read (added 2026-12-30)

(claim: CLAIM-TEX-HEALTHLEVELS-LISTS) Photographed on items with two faces, one item per case, at 100, 60, 40, 15 and 0 % of health and back up:

- **By position.** The faces that carry the first material of level 1 take the first of every other level, and so on. Crossed lists cross the faces.
- **A shorter list changes only the faces it names.** Entries beyond the length of the first list are ignored. An empty list `{}` leaves the faces as the level before.
- **Level 1 has to be there, and the levels go from 1 down to 0.** Written from 0 up to 1, or without a level 1, nothing ever changes. Three levels work, and eleven.
- **The path in the first level** may be in capitals, but not with `/` or with a `\` in front: that face then never changes. In the other levels `/` works; a `\` in front leaves the face plain grey, and the log says nothing.
- **To hide, write the word alone**: `{0,"hidden"}`. It hides the faces of the first material and gives the others back their healthy one; at the next level, or healed, all return.
- **Do not put `"hidden"` or `""` inside a list of several.** The entry disappears from the list: the ones after it move up one face, and the face that is left with one material fewer gets the rest one level late.
- Super and MatPBR materials can follow one another in either direction.

**A re-skin can ship without authoring damage materials.** [EXACT] Each level picks its own path, so your material
can sit in the healthy levels and the vanilla parent's `_damage` / `_destruct` in the low ones: the mod's AK-101
re-skin keeps its own rvmat at 1 and 0.7 and switches to the parent's `ak101_damage.rvmat` at 0.5 and 0.3 and
`ak101_destruct.rvmat` at 0 (Moon: moonweapons/config.cpp:331) — one authored material, and the weapon still reads
damaged and then wrecked. The mix is chosen per weapon and not always the same way round: `Moon_VSS` keeps the
vanilla healthy materials and supplies only its own damage material (Moon: moonweapons/config.cpp:351), and the
Izh18 carries a custom level only at 0 health (Moon: moonweapons/config.cpp:497). The slot count and order still
have to match the model at every level (see the rule above); only the choice of path per level is free. Look at
the borrowed pair on your re-skin in game: the parent's damage maps are tuned for the parent's `_smdi` and tiling,
and a re-skinned albedo can make them read as the wrong kind of wear.

For weapons, the addon copies `hitpoints` from the vanilla parent chain of the same asset
class — the M4A1 uses 200 (`P:\DZ\weapons\firearms\m4\config.cpp:234`), the hatchback hood
500 (`P:\DZ\vehicles\wheeled\config.cpp:1055`). Its weapon table lookup falls back silently
to 100 when the class is not in the table; that 100 is a placeholder, not vanilla durability:
it changes how many hits the item survives. The addon's other routes do not look the value up
at all (its clothing config hard-codes 150). If the hitpoint table is unavailable, say so and
run a TTK comparison against the vanilla parent before shipping.
Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Damage/destruct rvmat pattern

Vanilla Saiga evidence:

- normal material Stage3 is procedural MC: `P:\DZ\weapons\shotguns\saiga\data\saiga.rvmat:35`.
- damage material Stage3 uses `dz\weapons\data\weapons_damage_generic_mc.paa`: `P:\DZ\weapons\shotguns\saiga\data\saiga_damage.rvmat:35`.
- destruct material Stage3 uses `dz\weapons\data\weapons_destruct_generic_mc.paa`: `P:\DZ\weapons\shotguns\saiga\data\saiga_destruct.rvmat:35`.
- damage/destruct Stage3 uses 4x tiling: `saiga_damage.rvmat:39` to `:40`, `saiga_destruct.rvmat:39` to `:40`.

### What vanilla changes between a material and its damage states (census, added 2026-12-27)

(claim: CLAIM-TEX-DAMAGE-CENSUS) 949 `_damage` and 955 `_destruct` materials with the `Super` shader, each against its base material:

| What changes | `_damage` | `_destruct` |
| --- | ---: | ---: |
| Stage3, the macro overlay | 94 % | 94 % |
| Nothing but that | 63 % | 61 % |
| Stage2, the detail map | 19 % | 18 % |
| `specular[]` (median factor) | 19 % (× 0.67) | 21 % (× 0.58) |
| `specularPower` | 14 % (× 0.80) | 15 % (× 0.71) |
| Stage5, the `_smdi` | 7 % | 10 % |
| Stage1, the normal | 4 % | 4 % |

- Weapons change more than the overlay in half of the cases: `specular[]` in 27 and 28 % (× 0.62 and × 0.50), Stage2 in 32 %.
- The overlays used most are `generic_damage_mc` (328), `weapons_damage_generic_mc` (193), `tops_damage_mc` (113), `vests_damage_mc` (80) and
  `weapons_damage_metal_mc` (47), with a `_destruct` twin each. They read `tex` in 99 % and repeat once per axis in 72 %; 2 × 2 in 9 %.
- The overlay does not touch the reflection (`pbr-to-super.md`), so a wrecked surface keeps shining like new unless `specular[]` or the
  `_smdi` drops as well.

### Damage macro family and specular scale vary per asset (added 2026-11-30)

Pick the damage/destruct overlay from the nearest vanilla material of the same class, not from
one global folder:

- Weapon family: the Saiga uses `dz\weapons\data\weapons_damage_generic_mc.paa` /
  `weapons_destruct_generic_mc.paa` on Stage3 (`P:\DZ\weapons\shotguns\saiga\data\saiga_damage.rvmat:35`,
  `saiga_destruct.rvmat:35`). Do not copy that damage macro to a weapon of your own: in first person its wear is
  rarely drawn, on vanilla weapons too. Use `dz\characters\data\generic_worn_mc.paa` at 4x in `_damage`
  (`weapon-texturing.md`, "Wear that does not show in first person").
- A different weapon layout: the Mosin puts `dz\weapons\data\weapons_damage_generic_dt.paa` /
  `weapons_destruct_generic_dt.paa` on Stage2 and keeps its own `mosin_9130_mc.paa` on Stage3
  (`P:\DZ\weapons\firearms\mosin9130\data\mosin_9130_damage.rvmat:23`, `:35`;
  `mosin_9130_destruct.rvmat:23`, `:35`).
- Gear / generic items: the 300-round box uses the character macros
  `dz\characters\data\generic_damage_mc.paa` / `generic_destruct_mc.paa` on Stage3
  (`P:\DZ\gear\containers\data\300roundbox_damage.rvmat:35`,
  `300roundbox_destruct.rvmat:35`).

A macro in a different family still loads as a valid `.paa`, so a wrong folder stays silent
until the damage state looks wrong. The tiling is family-specific too: 4x on the Saiga
(`saiga_damage.rvmat:39` to `:40`), 1x on the 300-round box (`300roundbox_damage.rvmat:39`
to `:40`) and 3x on the Mosin Stage2 (`mosin_9130_damage.rvmat:27` to `:28`). Cross-check the
macro-family comparison in `rvmat-cookbook.md`. The addon does the opposite of this rule: for
every non-glass surface it writes the character-family macro
(`dz\characters\data\generic_damage_mc.paa` / `generic_destruct_mc.paa`, or the plastic/wood
damage variants by surface) on Stage3 at 4x. Glass is the exception in the addon: its damage
branch changes Stage1 and Stage5 and leaves the Stage3 macro pattern out. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

Do not scale `specular[]` by a fixed factor. The Saiga and the 300-round box keep `specular[]`
identical to their base files (`saiga.rvmat:5` = `saiga_damage.rvmat:5` = `saiga_destruct.rvmat:5`;
`300roundbox.rvmat:5` = `300roundbox_damage.rvmat:5` = `300roundbox_destruct.rvmat:5`), while
the Mosin lowers it and changes `specularPower`: base `{0.4,0.4,0.4}`/`50`, damage
`{0.27,0.26,0.22}`/`40`, destruct `{0.3,0.3,0.3}`/`80` (`mosin_9130.rvmat:5` to `:6`, `mosin_9130_damage.rvmat:5` to `:6`,
`mosin_9130_destruct.rvmat:5` to `:6`). Measure the vanilla pair of the same family and record
the exact factor, or leave `specular[]` alone when the vanilla pair leaves it alone. The
`_damage` x0.7 / `_destruct` x0.35 factors are the addon's and match none of the three pairs
above. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

## Vehicle light material swaps

Vehicles often use config properties that point to on/off material pairs.

[EXACT] Vanilla sedan excerpt:

```cpp
dashboardMatOn="dz\vehicles\wheeled\sedan_02\data\sedan_02_int2e.rvmat";
dashboardMatOff="dz\vehicles\wheeled\sedan_02\data\sedan_02_int2.rvmat";
frontReflectorMatOn="dz\vehicles\wheeled\sedan_02\data\sedan_02_chrome_e.rvmat";
frontReflectorMatOff="dz\vehicles\wheeled\sedan_02\data\sedan_02_chrome.rvmat";
```

Source: `P:\DZ\vehicles\wheeled\config.cpp:14014` to `:14017`.

When adapting:

- do not assume these properties apply to non-vehicle classes;
- clone the nearest vehicle family;
- keep on/off material paths paired and verify case-sensitive packed paths.

### Vehicle light selections and on/off pairs (added 2026-11-30)

Declare the light selections in `hiddenSelections[]` and fill `hiddenSelectionsMaterials[]`
in the same order. The Niva example below is abbreviated: vanilla declares 17 selections
(nine light selections followed by eight `dmgZone_*` selections), while
`hiddenSelectionsTextures[]` has 19 empty strings and `hiddenSelectionsMaterials[]` has 19
entries (nine light rvmat entries followed by ten body rvmat entries, two more than the
17 selections listed), so same-order alignment with the selections cannot be read for the
two surplus entries from this declaration alone; which selections, if any, those two entries
serve is not settled by the config lines cited below:

```cpp
// Abbreviated: counts in the prose above are the vanilla lengths; entries are grouped here.
hiddenSelections[]= // 17 entries: 9 light, then 8 dmgZone_*
{
	"light_left", "light_right", "light_brake_1_2", "light_brake_2_2",
	"light_reverse_1_2", "light_reverse_2_2", "light_1_2", "light_2_2",
	"light_dashboard", "dmgZone_chassis", "dmgZone_front", "dmgZone_back",
	"dmgZone_roof", "dmgZone_fender_1_1", "dmgZone_fender_1_2",
	"dmgZone_fender_2_1", "dmgZone_fender_2_2"
};
hiddenSelectionsMaterials[]= // 19 entries: x9 lights, then x10 body
{
	"dz\vehicles\wheeled\offroadhatchback\data\offroadhatchback_lights.rvmat", /* x9, lights */
	"dz\vehicles\wheeled\offroadhatchback\data\green\niva_body.rvmat"          /* x10, body */
};
```

Source: `P:\DZ\vehicles\wheeled\config.cpp:1265` to `:1284` (17 selections), `:1285` to
`:1306` (19 empty texture entries) and `:1307` to `:1328` (19 material entries).

The addon emits a different, shorter layout: only the nine light selections, with
`hiddenSelectionsMaterials[]` as lamp, lamp, then the body rvmat seven times, so only
`light_left` and `light_right` get the lamp material there. Do not read the vanilla layout
above as what the addon generates. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

Five on/off pairs are declared in vanilla, not only dashboard and front reflector:
`dashboardMatOn/Off`, `frontReflectorMatOn/Off`, `brakeReflectorMatOn/Off`,
`ReverseReflectorMatOn/Off`, `TailReflectorMatOn/Off`
(`P:\DZ\vehicles\wheeled\config.cpp:1329` to `:1338`). Keep the vanilla capitalisation
(`Reverse`, `Tail`). Copy the selections, indices and pair names from the nearest vanilla
vehicle family. The `_on` material is not always the same mesh material with a raised
`emmisive[]`: the hatchback light pair differs only in the fourth `emmisive[]` component
(`{1,1,1,0}` off, `{1,1,1,50}` on;
`P:\DZ\vehicles\wheeled\offroadhatchback\data\offroadhatchback_lights.rvmat:4`,
`offroadhatchback_lights_e.rvmat:4`), while the front-reflector pair points at two different
material files (`niva_lights.rvmat` on, `green\niva_body.rvmat` off;
`P:\DZ\vehicles\wheeled\config.cpp:1331` to `:1332`). Measure the exact pair of the family
(see `rvmat-cookbook.md` §Emissive materials). The addon declares all five pair names but
sets `brakeReflectorMatOn/Off`, `ReverseReflectorMatOn/Off`, `TailReflectorMatOn/Off` and
`dashboardMatOn/Off` to the body rvmat on both sides, so its pairs other than the front
reflector do not switch. Source: DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); not verified against vanilla.

### Vehicle damage zones bind their own materials (added 2026-11-30)

Vehicle damage visuals are bound per damage zone, not only on `GlobalHealth`. A zone's
`class Health` can carry `RefTexsMats[]` and `healthLevels[]` listing the materials that zone
repaints, but not every vanilla zone carries both: the base hatchback `Doors` zone and the
white variant's `Roof` zone declare both, while the base `Window` zone declares
`healthLevels[]` only and no `RefTexsMats[]`
(`P:\DZ\vehicles\wheeled\config.cpp:921` to `:963`, `:966` to `:1016`, `:3177` to `:3226`).
The doors zone is a clean five-level example (thresholds as shipped):

```cpp
class Doors: Doors
{
	class Health: Health
	{
		RefTexsMats[]=
		{
			"dz\vehicles\wheeled\offroadhatchback\data\green\niva_door.rvmat"
		};
		healthLevels[]=
		{
			{ 1, { "dz\vehicles\wheeled\offroadhatchback\data\green\niva_door.rvmat" } },
			{ 0.69999999, { "dz\vehicles\wheeled\offroadhatchback\data\green\niva_door.rvmat" } },
			{ 0.5, { "dz\vehicles\wheeled\offroadhatchback\data\green\niva_door_damage.rvmat" } },
			{ 0.30000001, { "dz\vehicles\wheeled\offroadhatchback\data\green\niva_door_damage.rvmat" } },
			{ 0, { "dz\vehicles\wheeled\offroadhatchback\data\green\niva_door_destruct.rvmat" } }
		};
	};
};
```

For that single-material doors zone, `RefTexsMats[]` repeats the first `healthLevels[]`
material list. Do not generalise the repeat: colour variants can leave `RefTexsMats[]`
pointing at the previous colour while their levels use the new one (the white `Roof` zone
keeps the green body in `RefTexsMats[]` at
`P:\DZ\vehicles\wheeled\config.cpp:3180` to `:3183` and uses the white body in its levels at
`:3187` to `:3193`). Verify each list in the nearest vanilla vehicle instead of assuming they
match. The addon instead emits every zone with the model's full material list in both
`RefTexsMats[]` and each level, from its own hard-coded zone table (zone names, memory points,
transfer and inventory coefficients); copy zone names, memory points and transfer coefficients
from the nearest vanilla vehicle rather than reusing that table blindly. Source:
DayZ Model Tools 1.37.2 (see references/dayz-model-tools-harvest.md); the per-zone emission is
the addon's, the structure above is vanilla.

## Runtime material/texture changes

If a task needs runtime swaps from script, verify the method and side in the target codebase before writing final code. DayZ client/server API names are easy to confuse. For a skill response, prefer config-driven swaps unless runtime behavior is explicitly required.

