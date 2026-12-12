# DayZ PBO Build Validation Skill - Complete Documentation

## Quick Start

1. **Read this first:** [SKILL.md](SKILL.md) - Main skill documentation
2. **Run validators:** See [references/validation-scripts.md](references/validation-scripts.md)
3. **Use checklist:** [VALIDATION_CHECKLIST.txt](VALIDATION_CHECKLIST.txt) - Before packing

## File Structure

```
dayz-pbo-build/
├── SKILL.md                           # Main skill documentation
├── references/
│   ├── validation-scripts.md          # Python validators with source code (1071 lines)
│   ├── common-validation-failures.md  # Symptom -> cause -> fix catalog (F3 extract)
│   └── build-appendices.md            # Dated 2026-06-11 session appendices (F3 extract)
├── README.txt                         # Quick overview
├── VALIDATION_CHECKLIST.txt          # Pre-build checklist
└── INDEX.md                          # This file
```

## What This Skill Does

Complete pre-build validation pipeline for DayZ mod addons. Validates everything that would otherwise fail in-game or during AddonBuilder packing.

### 7-Step Validation Pipeline

1. **Folder Structure** - config.cpp, $PBOPREFIX$, naming conventions, stale files
2. **config.cpp Syntax** - Braces, semicolons, CfgPatches structure, inheritance
3. **model.cfg** - Skeleton bones, named selections, animation references
4. **Textures/Materials** - All .paa and .rvmat files exist and are accessible
5. **.p3d LOD Structure** - LOD types, geometry mass, vertex budgets, named selections
6. **Stringtable** - CSV structure, numbered placeholders and scoped UI key references
7. **Scripts** - Enforce Script syntax restrictions, #include paths

## Key Features

- **Catches errors BEFORE packing** - No more in-game surprises
- **7 comprehensive checks** - From folder structure to script syntax
- **JSON output** - Machine-readable for CI/CD integration
- **Offline Python checks** - Extractable references and bundled localization tools
- **Exit codes** - Interpret each tool according to its own CLI contract
- **No external deps** - Uses only Python standard library (py3d optional)

## Using the Validators

The build-validator examples are code blocks in
[references/validation-scripts.md](references/validation-scripts.md). Extract and
adapt them; there is no bundled `validate.py`. The DayZ localization tools below
are bundled and run directly from the repository root.

### Individual Validators (after extracting from the reference)

```bash
# Check config.cpp syntax
python config_cpp_validator.py /path/to/config.cpp

# Check all textures exist
python texture_path_checker.py /path/to/addon

# Check .p3d LOD structure (requires py3d)
python p3d_lod_checker.py /path/to/addon
```

### DayZ CSV Localization

Run from the Knowledge Pack repository root:

```bash
python tools/dayz-script-validator/scripts/stringtable_placeholders.py /path/to/addon/stringtable.csv
python tools/dayz-script-validator/scripts/ui_reconcile.py /path/to/addon
```

[The CSV checker](../../tools/dayz-script-validator/scripts/stringtable_placeholders.py)
checks table shape, empty or duplicate keys, and numbered placeholder parity in
nonblank translations. Use the repeatable `--require-locale NAME` option only
when a locale must be present and nonblank. Blank translations are skipped by
default. [UI reconciliation](../../tools/dayz-script-validator/scripts/ui_reconcile.py)
cross-checks UI references within the supplied addon roots. Neither check
proves in-game rendering or complete localization coverage.

For the CSV checker, exit `0` means no mismatch in the checked cells, `1`
means a numbered-placeholder mismatch, and `2` means invalid input or table
(for example, a missing reference for a row with numbered tokens). Treat both
`1` and `2` as failures in a CSV gate. The UI checker has its own exit codes.

### Batch Validation

The "Combined Validator Script" in
[references/validation-scripts.md](references/validation-scripts.md) is a
reference, not a DayZ CSV recipe. Omit its embedded Arma 3 XML
`stringtable_validator.py` step for DayZ; run the CSV checks above separately.

### Pre-Build Workflow

1. Use [VALIDATION_CHECKLIST.txt](VALIDATION_CHECKLIST.txt) for manual review
2. Run validators: `python config_cpp_validator.py .`
3. Fix any FAIL or WARN messages
4. Run AddonBuilder: `AddonBuilder.exe P:\<ModName> P:\Mods\@<ModName>\Addons -prefix=<ModName> -temp=P:\temp\<ModName> -clear`
5. Your .pbo is ready!

## Common Errors & Fixes

**"Unclosed brace in config.cpp"**
- Count all `{` and `}` pairs
- Use code editor with brace matching

**"Missing semicolon after property"**
- Every config.cpp property must end with `;`
- Exception: Opening `{` doesn't need semicolon

**"Texture not found"**
- Check path capitalization (case-sensitive!)
- Verify file actually exists relative to addon root

**"hiddenSelections count mismatch"**
- hiddenSelectionsTextures[] and hiddenSelectionsMaterials[] must EACH match hiddenSelections[] length (index-aligned)
- Each selection needs one texture AND one material

**"Missing ce_center in Memory LOD"**
- Add memory point `ce_center` to .p3d Memory LOD
- Required for physics to work in-game

## $PBOPREFIX$ Reference

**File:** Addon root (same location as config.cpp)
**Format:** Single line, e.g., `mymod\myaddon`
**Rules:**
- Use backslashes `\` (not forward slashes)
- No trailing backslash
- No quotes or spaces
- Unique across all addons

**Example folder:**
```
MyMod/
└── myaddon/
    ├── config.cpp
    ├── $PBOPREFIX$         (contains: mymod\myaddon)
    └── data/
        └── textures/
```

## AddonBuilder Integration

After validation passes, pack with AddonBuilder (canonical invocation — DAYZ_INFRA.md §Canonical invocation commands):

```batch
AddonBuilder.exe P:\<ModName> P:\Mods\@<ModName>\Addons -prefix=<ModName> -temp=P:\temp\<ModName> [-clear]
```

Temp-stale trap: without `-clear` the `-temp` sync is incremental and can pack stale
source. If the PBO does not reflect your changes, wipe `P:\temp\<ModName>` first.
The orchestrated build path lives in dayz-test-ingame's `dayz-test.ps1` template.

This:
1. Reads $PBOPREFIX$ → filename
2. Binarizes config.cpp
3. Optimizes .p3d files
4. Creates mymod\myaddon.pbo
5. Place in @YourMod/addons/

## CI/CD Integration

Example GitHub Actions workflow:

```yaml
- name: Validate DayZ addon
  run: |
    python config_cpp_validator.py . || exit 1
    python texture_path_checker.py . || exit 1
    echo "Validation passed, ready for build"
```

This example blocks the build on any nonzero exit from the extracted
reference scripts. Do not reuse a numeric status mapping across tools.

## Reference Scripts

All 4 validators are in [references/validation-scripts.md](references/validation-scripts.md):

1. **config_cpp_validator.py** (520 lines)
   - Brace/semicolon balance
   - CfgPatches validation
   - Class inheritance checking
   - hiddenSelections matching

2. **texture_path_checker.py** (400 lines)
   - Scans all .paa references
   - Checks file existence
   - Capitalization mismatch detection
   - Format warnings (.png, .dds)

3. **stringtable_validator.py** (legacy reference)
   - Parses Arma 3 XML; not a DayZ CSV validator
   - For DayZ, use the bundled checks under [DayZ CSV Localization](#dayz-csv-localization)

4. **p3d_lod_checker.py** (400 lines)
   - Verifies LOD types (Resolution, Geometry, Memory)
   - Checks geometry mass > 0
   - Validates vertex budgets
   - Named selection consistency

## Status Codes

Reference validator reports can use **PASS**, **WARN**, and **FAIL**. These
are report labels, not a shared numeric exit-code contract.

## Advanced: Scripting Notes

DayZ Enforce Script **supports** ternary (`x ? a : b`), `++`/`--`, and `foreach` — do NOT flag them.
The only array caveat: there is no `+=` concatenation; add elements with `.Insert()` / `.InsertAll()`.
See the `dayz-enforce-script-reference` skill for the authoritative rules.

## Support

For errors or questions:
1. Check [SKILL.md](SKILL.md) detailed explanations
2. Review validator source code in [references/validation-scripts.md](references/validation-scripts.md)
3. Use [VALIDATION_CHECKLIST.txt](VALIDATION_CHECKLIST.txt) for manual review

---

**Version:** 1.0 (2026-03-28)
**Status:** Production Ready
**License:** Use freely for DayZ mod development
