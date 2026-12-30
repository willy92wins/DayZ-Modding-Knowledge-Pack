# DayZ 1.30 — PBO / binarizer deltas

Companion to the `since 1.30` note at the top of `SKILL.md`. Folder structure, stringtable.csv,
include-list, and ODOL non-determinism still hold. This file is the 1.30
binarizer contract.

## Duplicate **members** abort binarize

(until 1.29: pre-build check "Duplicate class names: Same class cannot be
defined twice" — duplicate **properties** inside one class were a silent last-
write-wins.) (since 1.30 [CHANGELOG], `work\changelog-1.30-exp-modding.md:19`):

> Changed: Binarizer will now stop binarising if a member is defined multiple
> times in a config file

This is a **build blocker**. AddonBuilder / CfgConvert that used to succeed on
a repeated `scope`, `displayName`, `weight`, `hiddenSelections[]`, or an inner
class name now **stops**. There is no Enforce example in `exp\` — the check is
engine-side.

[DESIGN] Audit every `config.cpp` (and inherited fragments) for a member
written twice in the **same class body**. Vanilla-style `class Foo; class Foo:
Bar {}` (forward + definition) is not the same bug; the changelog is
**multiple definitions of a member inside one block**.

Pre-build check 2 in `SKILL.md` now covers both class names **and** members.

## Unpacked mods do not retire the PBO gate

(since 1.30 [CHANGELOG]: `-mod` can point at a folder and RV configs load
unpacked.) That is a **diag iteration** path (`dayz-test-ingame`). Workshop /
dedicated shipping still needs a PBO. Do not skip AddonBuilder for a release
because unpacked load exists.

Navmesh `.nm` regeneration (changelog `:21`) is a terrain/Workbench task, not
a PBO linter check. Flag it in the release notes of a custom map; this skill
does not validate `.nm` bytes (binaries are not in `exp\`).

## `fsShadowing`: a second PBO with a vanilla prefix (1.30 Update 2)

(since 1.30.164200: the PBO header property `fsShadowing=1` lets a PBO load even
when its prefix matches one already loaded, so its files can shadow vanilla
paths. Vanilla PBO headers do not carry it. A shadow PBO does not hide the
vanilla files it does not hold: with two holding only layouts, the rest of
vanilla `gui` still loaded on 1.30.164289 (`layout-variants-130.md` §2).)

[EXACT][CLAIM-PBO-GAME-PREFIX-RUNTIME-130] **For layouts it works (below). For the textures of models it does not, and a vanilla prefix
without the property breaks the folder** (DayZDiag 1.30.164484, photographed 2026-12-30). A PBO holding one texture of a vanilla folder:

- prefix `DZ\gear\tools\data`, no property: the new texture is used, and **every other file of that folder stops being found**: the
  other tools came out grey. With `DZ\surfaces\data\terrain`, black ground.
- the same with `fsShadowing=1`: nothing breaks and nothing changes. The vanilla texture stays, and a file that vanilla lacks is not found
  in that PBO either. The same with a deeper prefix, with the exact prefix of the vanilla PBO and with a `config.cpp` that depends on it.
  No line in the log.

So a vanilla texture is changed through `hiddenSelectionsTextures[]` or a class of your own, not through a PBO that takes over its path.

[EXACT][CLAIM-PBO-FSSHADOWING-GUI-PREFIX-130] Measured on DayZDiag 1.30.164200
(2026-11-05) for a Workbench-generated layout variant: a PBO whose
`$PBOPREFIX$.txt` is the bare line `gui`, built with RaG PBO Builder
`--fs-shadowing`, packed `config.bin`, the `.layout` and its `.layout.meta`,
and the header read back as `prefix=gui`, `fsShadowing=1`. It loaded unsigned
and the variant applied in game. A `config.cpp` was present. What the variant
does and how to author it:
`skills/dayz-ui-development/references/layout-variants-130.md`.

Checks for such a PBO: the header shows both properties; the PBO contains only
the files it means to shadow. A `.meta` beside each variant `.layout` is
optional, and so is `config.cpp`: variants packed without them applied on
1.30.164289 (2026-11-10, `layout-variants-130.md` §1 and §3).

[EXACT][CLAIM-PBO-FSSHADOWING-MAKEPBO-130] MakePbo writes the property too
(Mikero MakePbo 2.16, 2026-11-10): a `$PBOPREFIX$.txt` holding the two lines
`prefix=gui` and `fsShadowing=1` gives the header `prefix=gui`,
`Mikero=DePbo.dll.10.13`, `fsShadowing=1` and a `version=` stamp (the two
extra properties are MakePbo's own), with `config.cpp` compiled to `config.bin`
and the prefix file left out. Such PBOs loaded unsigned on DayZDiag
1.30.164289 and their variants applied. Without a `config.cpp`, MakePbo writes
no prefix. AddonBuilder (1.0.240639) has no option for the property: it writes
`product=dayz ugc` and `prefix`, and when the folder has no `config.cpp` it
packs an empty one and the prefix file.

[EXACT][CLAIM-PBO-FSSHADOWING-FILEBANK-130] FileBank, the DayZ Tools packer that
AddonBuilder calls (`Bin\PboUtils\FileBank.exe`; DayZ Tools Steam build
26405911, 2026-11-10), writes any property and needs no `config.cpp`:
`FileBank -property prefix=gui -property fsShadowing=1 -exclude <list file>
-dst <out folder> <folder>\gui` gave the header `prefix=gui`, `fsShadowing=1` and
nothing else, and a list file holding the line `$PBOPREFIX$.txt` kept the prefix
file out. The PBO is named after the source folder (`gui.pbo`). Such a PBO,
holding only a layout variant and installed under another name, loaded unsigned
on DayZDiag 1.30.164289 and its variant applied (`layout-variants-130.md` §3).
