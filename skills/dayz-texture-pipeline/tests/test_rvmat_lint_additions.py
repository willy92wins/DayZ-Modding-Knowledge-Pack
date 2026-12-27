#!/usr/bin/env python3
"""Contract tests for the NEW rvmat_lint codes (stdlib only).

Codes under test: EMMISIVE_SPELLING, UVSOURCE_TEX_NO_TRANSFORM,
PROCEDURAL_STAGE_USES_TEX, SUPER_STAGE4_MISSING_AS_TAG. Each has a firing
fixture and a near-identical non-firing one. Vanilla shapes checked by
hand against _dmt/vanilla (see _dmt/CONTRACT.md) must stay quiet.

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_rvmat_lint_additions.py -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rvmat_lint as rl  # noqa: E402

NEW_CODES = {"EMMISIVE_SPELLING", "UVSOURCE_TEX_NO_TRANSFORM",
             "PROCEDURAL_STAGE_USES_TEX"}


def _codes(text, name="x.rvmat"):
    return {f.code for f in rl.lint_text(text, name)}


def _super(stage3_texture, stage3_aside="{1,0,0}", stage3_up="{0,1,0}",
           stage1_texture=r"dz\weapons\firearms\m4\data\m4_nohq.paa",
           extra=""):
    return f'''PixelShaderID="Super";
VertexShaderID="Super";
{extra}
class Stage1 {{ texture="{stage1_texture}"; uvSource="tex";
  class uvTransform {{ aside[]={{1,0,0}}; up[]={{0,1,0}}; }}; }};
class Stage3 {{ texture="{stage3_texture}"; uvSource="tex";
  class uvTransform {{ aside[]={stage3_aside}; up[]={stage3_up}; }}; }};
class Stage5 {{ texture="dz\\weapons\\x_smdi.paa"; uvSource="tex";
  class uvTransform {{ aside[]={{1,0,0}}; up[]={{0,1,0}}; }}; }};
'''


# --- EMMISIVE_SPELLING -------------------------------------------------

def test_emissive_spelling_fires():
    text = 'emissive[]={1,1,1,1};\nPixelShaderID="Super";\nVertexShaderID="Super";\n'
    findings = [f for f in rl.lint_text(text, "x.rvmat")
                if f.code == "EMMISIVE_SPELLING"]
    assert len(findings) == 1
    assert findings[0].severity == "WARN" and findings[0].line == 1


def test_correct_emmisive_spelling_is_quiet():
    text = 'emmisive[]={1,1,1,120};\nPixelShaderID="Super";\nVertexShaderID="Super";\n'
    assert "EMMISIVE_SPELLING" not in _codes(text)


def test_lint_text_strips_comments_once_for_battery_lamp(monkeypatch):
    text = (
        "// Generic battery lamp prop material.\n"
        'PixelShaderID="Super";\n'
        'VertexShaderID="Super";\n'
        'texture="ca//props//battery_lamp_ca.paa";\n'
        "/*\n"
        "emissive[]={1,1,1,1};\n"
        "*/\n"
        "emissive[]={1,1,1,1};\n"
    )
    calls = []
    original = rl.strip_comments

    def counting_strip_comments(source):
        calls.append(source)
        return original(source)

    monkeypatch.setattr(rl, "strip_comments", counting_strip_comments)
    findings = rl.lint_text(text, "battery_lamp.rvmat")
    assert len(calls) == 1
    hits = [f for f in findings if f.code == "EMMISIVE_SPELLING"]
    assert [(f.severity, f.line) for f in hits] == [("WARN", 8)]


def test_emissive_spelling_fires_even_beside_correct_key():
    text = ('emmisive[]={0,0,0,1};\nemissive[]={1,1,1,1};\n'
            'PixelShaderID="Super";\nVertexShaderID="Super";\n')
    assert "EMMISIVE_SPELLING" in _codes(text)


# --- UVSOURCE_TEX_NO_TRANSFORM -----------------------------------------

def test_tex_without_transform_fires_on_file_texture():
    text = ('PixelShaderID="Super";\nVertexShaderID="Super";\n'
            'class Stage1 { texture="dz\\\\x\\\\x_nohq.paa"; uvSource="tex"; };\n'
            'class Stage5 { texture="dz\\\\x\\\\x_smdi.paa"; uvSource="tex";'
            ' class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; }; };\n')
    findings = [f for f in rl.lint_text(text, "x.rvmat")
                if f.code == "UVSOURCE_TEX_NO_TRANSFORM"]
    assert len(findings) == 1 and findings[0].severity == "WARN"


def test_tex_with_transform_is_quiet():
    text = ('PixelShaderID="Super";\nVertexShaderID="Super";\n'
            'class Stage1 { texture="dz\\\\x\\\\x_nohq.paa"; uvSource="tex";'
            ' class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; }; };\n')
    assert "UVSOURCE_TEX_NO_TRANSFORM" not in _codes(text)


def test_procedural_tex_without_transform_is_quiet():
    # Vanilla shape: nodiffuse_glowing Stage0 / sedan lights Stage6.
    text = ('PixelShaderID="Super";\nVertexShaderID="Super";\n'
            'class Stage1 { texture="#(argb,8,8,3)color(0.5,0.5,1,1,NOHQ)";'
            ' uvSource="tex"; };\n')
    assert "UVSOURCE_TEX_NO_TRANSFORM" not in _codes(text)


def test_uvsource_none_is_never_flagged():
    text = ('PixelShaderID="Super";\nVertexShaderID="Super";\n'
            'class Stage1 { texture="dz\\\\x\\\\x_nohq.paa"; uvSource="none"; };\n'
            'class Stage5 { texture="dz\\\\x\\\\x_smdi.paa"; uvSource="tex";'
            ' class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; }; };\n')
    assert "UVSOURCE_TEX_NO_TRANSFORM" not in _codes(text)


# --- Discarded damage tiling rule: vanilla control ----------------------

GENERIC = r"dz\weapons\data\weapons_damage_generic_mc.paa"


def test_weapons_damage_generic_macro_untiled_produces_no_new_codes():
    # Synthetic control in the shape of mosin_sawn_damage.rvmat (not copied):
    # Stage1 under weapons, Stage3 generic_damage_mc macro, 1x uvTransform.
    text = _super(r"dz\characters\data\generic_damage_mc.paa")
    codes = _codes(text, "example_damage.rvmat")
    assert not (codes & NEW_CODES)
    assert "DAMAGE_STAGE3_NOT_TILED" not in codes


def test_damage_procedural_stage3_keeps_preexisting_code():
    text = _super("#(argb,8,8,3)color(0,0,0,0,MC)")
    codes = _codes(text, "x_damage.rvmat")
    assert "DAMAGE_STAGE3_PROCEDURAL" in codes  # pre-existing code, kept


# --- PROCEDURAL_STAGE_USES_TEX ------------------------------------------

def _stage67(stage6_aside="{1,0,0}", stage6_up="{0,1,0}",
             stage6_uv='"tex"', stage7_aside="{1,0,0}", stage7_up="{0,1,0}"):
    return f'''PixelShaderID="Super";
VertexShaderID="Super";
class Stage1 {{ texture="dz\\\\x\\\\x_nohq.paa"; uvSource="tex";
  class uvTransform {{ aside[]={{1,0,0}}; up[]={{0,1,0}}; }}; }};
class Stage5 {{ texture="dz\\\\x\\\\x_smdi.paa"; uvSource="tex";
  class uvTransform {{ aside[]={{1,0,0}}; up[]={{0,1,0}}; }}; }};
class Stage6 {{ texture="#(ai,32,128,1)fresnel(2.86,0.1)"; uvSource={stage6_uv};
  class uvTransform {{ aside[]={stage6_aside}; up[]={stage6_up}; }}; }};
class Stage7 {{ texture="dz\\\\data\\\\data\\\\env_land_co.paa"; uvSource="tex";
  class uvTransform {{ aside[]={stage7_aside}; up[]={stage7_up}; }}; }};
'''


def test_fresnel_with_nonidentity_transform_fires():
    assert "PROCEDURAL_STAGE_USES_TEX" in _codes(
        _stage67(stage6_aside="{4,0,0}", stage6_up="{0,4,0}"))


def test_env_with_nonidentity_transform_fires():
    assert "PROCEDURAL_STAGE_USES_TEX" in _codes(
        _stage67(stage7_aside="{4,0,0}", stage7_up="{0,4,0}"))


def test_procedural_identity_transform_is_quiet():
    assert "PROCEDURAL_STAGE_USES_TEX" not in _codes(_stage67())


def test_procedural_none_uvsource_is_quiet_even_when_scaled():
    assert "PROCEDURAL_STAGE_USES_TEX" not in _codes(
        _stage67(stage6_aside="{4,0,0}", stage6_up="{0,4,0}",
                 stage6_uv='"none"'))


def test_file_stage_with_nonidentity_transform_is_quiet():
    # Tiling a real texture (damage DT, detail maps) is legitimate.
    assert "PROCEDURAL_STAGE_USES_TEX" not in _codes(
        _super(GENERIC, stage3_aside="{4,0,0}", stage3_up="{0,4,0}"))


def test_lint_mut_procedural_one_modified_axis_fires():
    # Mutation killed (or -> and): deforming only one axis must fire.
    assert "PROCEDURAL_STAGE_USES_TEX" in _codes(
        _stage67(stage6_aside="{1,0,0}", stage6_up="{0,4,0}"))
    assert "PROCEDURAL_STAGE_USES_TEX" in _codes(
        _stage67(stage7_aside="{4,0,0}", stage7_up="{0,1,0}"))


def test_lint_p2_13_commented_transform_does_not_count():
    # REVIEW #13: a uvTransform inside /* ... */ is not a declaration.
    text = ('PixelShaderID="Super";\nVertexShaderID="Super";\n'
            'class Stage1 { texture="dz\\\\x\\\\x_nohq.paa"; uvSource="tex";'
            ' /* class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; }; */ };\n'
            'class Stage5 { texture="dz\\\\x\\\\x_smdi.paa"; uvSource="tex";'
            ' class uvTransform { aside[]={1,0,0}; up[]={0,1,0}; }; };\n')
    findings = [f for f in rl.lint_text(text, "x.rvmat")
                if f.code == "UVSOURCE_TEX_NO_TRANSFORM"]
    assert len(findings) == 1


def test_lint_p2_13_commented_emissive_does_not_fire():
    # REVIEW #13: the English spelling inside a comment is dead text,
    # and the correct emmisive[] next to it stays quiet.
    text = ('/*\nemissive[]={1,1,1,1};\n*/\n'
            'emmisive[]={0,0,0,1};\n'
            'PixelShaderID="Super";\nVertexShaderID="Super";\n')
    assert "EMMISIVE_SPELLING" not in _codes(text)


def test_lint_p2_13_emissive_line_is_the_token_line():
    # REVIEW #13: two blank lines before the typo on line 5 must be
    # reported as line 5, not as the first blank line.
    text = ('PixelShaderID="Normal";\nVertexShaderID="Basic";\n'
            '\n\n  emissive[]={1,1,1,1};\n')
    findings = [f for f in rl.lint_text(text, "x.rvmat")
                if f.code == "EMMISIVE_SPELLING"]
    assert len(findings) == 1 and findings[0].line == 5


def test_lint_r3_09_emissive_split_across_two_lines_fires():
    # Row 09 (round 3): `emissive` on line 3 with `[]={...}` on line 4 is
    # the same dead key; the pattern admits whitespace (newline included)
    # between the token and the brackets, reported at the token line.
    text = ('PixelShaderID="Super";\nVertexShaderID="Super";\n'
            'emissive\n[]={1,0,0,1};\n')
    findings = [f for f in rl.lint_text(text, "x.rvmat")
                if f.code == "EMMISIVE_SPELLING"]
    assert len(findings) == 1
    assert findings[0].severity == "WARN" and findings[0].line == 3


def test_lint_r3_09_stage7_without_up_axis_still_fires():
    # Row 09 (round 3): each known uvTransform axis is judged on its own;
    # a fresnel Stage7 with only aside[]={2,0,0} (no up[]) already breaks
    # identity, and so does one with only a deformed up[].
    only_aside = (
        'PixelShaderID="Super";\nVertexShaderID="Super";\n'
        'class Stage7 { texture="#(ai,64,64,1)fresnel(1.82,0.71)"; '
        'uvSource="tex"; class uvTransform { aside[]={2,0,0}; }; };\n')
    assert "PROCEDURAL_STAGE_USES_TEX" in _codes(only_aside)
    only_up = (
        'PixelShaderID="Super";\nVertexShaderID="Super";\n'
        'class Stage7 { texture="#(ai,64,64,1)fresnel(1.82,0.71)"; '
        'uvSource="tex"; class uvTransform { up[]={0,4,0}; }; };\n')
    assert "PROCEDURAL_STAGE_USES_TEX" in _codes(only_up)


# --- SUPER_STAGE4_MISSING_AS_TAG ---------------------------------------

def _stage4_findings(texture, shader="Super"):
    text = (f'PixelShaderID="{shader}";\nVertexShaderID="{shader}";\n'
            f'class Stage4 {{\n\ttexture="{texture}";\n\tuvSource="tex";\n}};\n')
    return [f for f in rl.lint_text(text, "x.rvmat")
            if f.code == "SUPER_STAGE4_MISSING_AS_TAG"]


def test_stage4_untagged_occlusion_fires_at_the_texture_line():
    for texture in ("#(argb,8,8,3)color(0.5,0.5,0.5,1)", "#(argb, 8, 8, 3) color(0.5, 0.5, 0.5, 1)",
                    "#(argb,8,8,3)color(1,0.99,1,1)", "#(argb,8,8,3)color(0,0,0,0)"):
        findings = _stage4_findings(texture)
        assert [(f.severity, f.line) for f in findings] == [("WARN", 4)], texture


def test_stage4_untagged_neutral_color_is_quiet():
    # Vanilla ships color(0,1,1,1). Occlusion is G alone: R, B and A do not count.
    for color in ("0,1,1,1", "1,1,1,1", "0,1.0,0,0"):
        assert _stage4_findings(f"#(argb,8,8,3)color({color})") == [], color


def test_stage4_tagged_color_is_quiet():
    # Vanilla tags Stage4 as AS and ADS, and a few materials as MC, DT or CO.
    for color in ("0.5,0.5,0.5,1,AS", "0.5,0.5,0.5,1,as", "0.7,0.7,0.7,1,ADS", "0,0,0,0,MC"):
        assert _stage4_findings(f"#(argb,8,8,3)color({color})") == [], color


def test_stage4_check_skips_maps_other_procedurals_and_other_shaders():
    for texture in (r"dz\weapons\x\data\x_as.paa", "#(ai,64,64,1)fresnel(1,9)"):
        assert _stage4_findings(texture) == [], texture
    assert _stage4_findings("#(argb,8,8,3)color(0.5,0.5,0.5,1)", shader="Multi") == []


def test_texture_line_is_right_with_the_brace_on_its_own_line():
    # Vanilla layout: `class StageN`, the brace and the texture on a line each.
    text = ('PixelShaderID="Super";\nVertexShaderID="Super";\n'
            'class Stage4\n{\n\ttexture="#(argb,8,8,3)color(0.5,0.5,0.5,1)";\n};\n')
    findings = [f for f in rl.lint_text(text, "x.rvmat")
                if f.code == "SUPER_STAGE4_MISSING_AS_TAG"]
    assert [f.line for f in findings] == [5]


def test_new_codes_are_warnings_and_vanilla_super_shape_is_quiet():
    text = _super(GENERIC, stage3_aside="{4,0,0}", stage3_up="{0,4,0}",
                  extra='emmisive[]={0,0,0,1};\n')
    findings = [f for f in rl.lint_text(text, "m4_damage.rvmat")
                if f.code in NEW_CODES]
    assert findings == []
    firing = _super(GENERIC, extra='emissive[]={1,1,1,1};\n')
    severities = {f.severity for f in rl.lint_text(firing, "m4_damage.rvmat")
                  if f.code in NEW_CODES}
    assert severities <= {"WARN"}
