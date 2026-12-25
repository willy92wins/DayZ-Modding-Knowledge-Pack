import re

import pytest

import dayz_3d_viewer.rvmat_parser as rvmat_parser
from dayz_3d_viewer import parse_rvmat


MINIMAL_RVMAT = """\
ambient[] = {0.5, 0.5, 0.5, 1};
diffuse[] = {0.2, 0.4, 0.8, 1};
forcedDiffuse[] = {0, 0, 0, 0};
specular[] = {0.1, 0.1, 0.1, 1};
emmisive[] = {0, 40, 0, 1};
specularPower = 60;
PixelShaderID = "Super";
VertexShaderID = "Super";
class Stage1
{
    texture = "mod\\data\\base_nohq.paa";
    uvSource = "tex";
};
class Stage2
{
    texture = "mod\\data\\base_co.paa";
    uvSource = "tex";
};
"""


def test_parse_minimal_rvmat(tmp_path):
    path = tmp_path / "housing.rvmat"
    path.write_text(MINIMAL_RVMAT, encoding="utf-8", newline="\n")
    parsed = parse_rvmat(str(path))
    assert parsed["name"] == "housing"
    assert parsed["file"] == str(path).replace("\\", "/")
    assert parsed["colors"]["diffuse"] == [0.2, 0.4, 0.8, 1.0]
    assert parsed["colors"]["emmisive"] == [0.0, 40.0, 0.0, 1.0]
    assert parsed["specular_power"] == 60.0
    assert parsed["pixel_shader"] == "Super"
    assert parsed["textures"]["normal"].replace("\\", "/").endswith("base_nohq.paa")
    assert parsed["textures"]["diffuse"].replace("\\", "/").endswith("base_co.paa")
    # is_emissive only inspects `emissive` / `forceddiffuse`, not the BI
    # `emmisive` spelling. The converter still reads `emmisive` for PBR.
    assert parsed["is_emissive"] is False
    assert len(parsed["stages"]) == 2

    emissive_only = tmp_path / "led.rvmat"
    emissive_only.write_text(
        "emissive[] = {0, 40, 0, 1};\n",
        encoding="utf-8",
        newline="\n",
    )
    assert parse_rvmat(str(emissive_only))["is_emissive"] is True


class _RecordingRegex:
    def __init__(self, real_re):
        self._real = real_re
        self.calls = []

    def __getattr__(self, name):
        return getattr(self._real, name)

    def sub(self, pattern, repl, string, flags=0):
        self.calls.append(("sub", pattern))
        return self._real.sub(pattern, repl, string, flags=flags)

    def finditer(self, pattern, string, flags=0):
        self.calls.append(("finditer", pattern))
        return self._real.finditer(pattern, string, flags=flags)

    def search(self, pattern, string, flags=0):
        self.calls.append(("search", pattern))
        return self._real.search(pattern, string, flags=flags)


def _recorded_parse(tmp_path, monkeypatch, filename, text):
    path = tmp_path / filename
    path.write_text(text, encoding="utf-8", newline="")
    recorder = _RecordingRegex(re)
    monkeypatch.setattr(rvmat_parser, "re", recorder)
    return parse_rvmat(str(path)), recorder.calls, path


def test_empty_file_keeps_defaults_and_skips_optional_regexes(tmp_path, monkeypatch):
    report, calls, path = _recorded_parse(tmp_path, monkeypatch, "empty.rvmat", "")
    assert report == {
        "file": str(path).replace("\\", "/"),
        "name": "empty",
        "colors": {},
        "specular_power": None,
        "pixel_shader": None,
        "vertex_shader": None,
        "stages": [],
        "textures": {},
        "is_emissive": False,
    }
    assert [kind for kind, _ in calls if kind == "sub"] == []
    assert [kind for kind, _ in calls if kind == "finditer"] == []
    assert [kind for kind, _ in calls if kind == "search"] == [
        "search",
        "search",
        "search",
    ]


def test_sparse_comment_free_file_skips_optional_regexes(tmp_path, monkeypatch):
    text = 'specularPower = 12.5;\nPixelShaderID = "Sparse";\n'
    report, calls, path = _recorded_parse(tmp_path, monkeypatch, "sparse.rvmat", text)
    assert report == {
        "file": str(path).replace("\\", "/"),
        "name": "sparse",
        "colors": {},
        "specular_power": 12.5,
        "pixel_shader": "Sparse",
        "vertex_shader": None,
        "stages": [],
        "textures": {},
        "is_emissive": False,
    }
    assert [kind for kind, _ in calls if kind == "sub"] == []
    assert [kind for kind, _ in calls if kind == "finditer"] == []


def test_comments_are_stripped_before_literal_prechecks(tmp_path, monkeypatch):
    text = '/* [ ] class Stage1 // */specularPower = 4;\n'
    report, calls, path = _recorded_parse(tmp_path, monkeypatch, "comments_only.rvmat", text)
    assert report == {
        "file": str(path).replace("\\", "/"),
        "name": "comments_only",
        "colors": {},
        "specular_power": 4.0,
        "pixel_shader": None,
        "vertex_shader": None,
        "stages": [],
        "textures": {},
        "is_emissive": False,
    }
    assert [kind for kind, _ in calls if kind == "sub"] == ["sub"]
    assert [kind for kind, _ in calls if kind == "finditer"] == []


def test_line_comment_removes_tokens_and_skips_block_scan(tmp_path, monkeypatch):
    text = (
        "specularPower = 7;\n"
        '// ambient[] = {1, 1, 1, 1}; class Stage1 { texture = "x_co.paa"; }\n'
    )
    report, calls, path = _recorded_parse(tmp_path, monkeypatch, "line.rvmat", text)
    assert report == {
        "file": str(path).replace("\\", "/"),
        "name": "line",
        "colors": {},
        "specular_power": 7.0,
        "pixel_shader": None,
        "vertex_shader": None,
        "stages": [],
        "textures": {},
        "is_emissive": False,
    }
    assert [kind for kind, _ in calls if kind == "sub"] == ["sub"]
    assert [kind for kind, _ in calls if kind == "finditer"] == []


def test_block_comments_can_produce_adjacent_tokens(tmp_path, monkeypatch):
    text = (
        "ambient/*c*/[] = {0.1, 0.2, 0.3, 1};\n"
        "spe/*c*/cularPower = 1/*c*/.5;\n"
        'Pixel/*c*/ShaderID = "P";\n'
        'Vertex/*c*/ShaderID = "V";\n'
        "cl/*c*/ass Stage/*c*/1\n"
        "{\n"
        '    texture/*c*/=/*c*/"mod\\data\\body_co.paa";\n'
        '    uvSource = "tex";\n'
        "};\n"
    )
    report, calls, path = _recorded_parse(tmp_path, monkeypatch, "tokens.rvmat", text)
    assert report == {
        "file": str(path).replace("\\", "/"),
        "name": "tokens",
        "colors": {"ambient": [0.1, 0.2, 0.3, 1.0]},
        "specular_power": 1.5,
        "pixel_shader": "P",
        "vertex_shader": "V",
        "stages": [
            {
                "index": 1,
                "texture": "mod\\data\\body_co.paa",
                "uvSource": "tex",
            }
        ],
        "textures": {"diffuse": "mod\\data\\body_co.paa"},
        "is_emissive": False,
    }
    assert [kind for kind, _ in calls if kind == "sub"] == ["sub"]
    assert len([kind for kind, _ in calls if kind == "finditer"]) == 2


def test_unicode_crlf_content_preserves_report(tmp_path, monkeypatch):
    text = (
        "Über[] = {0.5, 0.25};\r\n"
        "class Stage1\r\n"
        "{\r\n"
        '    texture = "mod\\data\\café_co.paa";\r\n'
        '    uvSource = "tex";\r\n'
        "};\r\n"
        "// comment with [ class Stage2 and émoji \U0001f600\r\n"
    )
    report, calls, path = _recorded_parse(tmp_path, monkeypatch, "unicode.rvmat", text)
    assert report == {
        "file": str(path).replace("\\", "/"),
        "name": "unicode",
        "colors": {"über": [0.5, 0.25]},
        "specular_power": None,
        "pixel_shader": None,
        "vertex_shader": None,
        "stages": [
            {
                "index": 1,
                "texture": "mod\\data\\café_co.paa",
                "uvSource": "tex",
            }
        ],
        "textures": {"diffuse": "mod\\data\\café_co.paa"},
        "is_emissive": False,
    }
    assert [kind for kind, _ in calls if kind == "sub"] == ["sub"]
    assert len([kind for kind, _ in calls if kind == "finditer"]) == 2


def test_malformed_color_and_stage_are_ignored(tmp_path, monkeypatch):
    text = (
        "broken[] = {1, nope};\n"
        "ambient[] = {0.2, 0.4};\n"
        'class Stage1 { texture = "base_nohq.paa"; }\n'
        'class StageX { texture = "ignored_co.paa"; }\n'
    )
    report, calls, path = _recorded_parse(tmp_path, monkeypatch, "malformed.rvmat", text)
    assert report == {
        "file": str(path).replace("\\", "/"),
        "name": "malformed",
        "colors": {"ambient": [0.2, 0.4]},
        "specular_power": None,
        "pixel_shader": None,
        "vertex_shader": None,
        "stages": [{"index": 1, "texture": "base_nohq.paa"}],
        "textures": {"normal": "base_nohq.paa"},
        "is_emissive": False,
    }
    assert len([kind for kind, _ in calls if kind == "finditer"]) == 2


def test_invalid_specular_power_still_raises(tmp_path):
    path = tmp_path / "bad_spec.rvmat"
    path.write_text("specularPower = 1.2.3;\n", encoding="utf-8", newline="")
    with pytest.raises(ValueError):
        parse_rvmat(str(path))


def test_dense_material_preserves_precedence_and_full_report(tmp_path, monkeypatch):
    text = (
        "/* dense header */\n"
        "ambient[] = {0.1, 0.2, 0.3, 1};\n"
        "diffuse[] = {0.2, 0.4, 0.8, 1};\n"
        "diffuse[] = {0.9, 0.8, 0.7, 1}; // overwrite\n"
        "forcedDiffuse[] = {0.2, 0, 0};\n"
        "specularPower = 60;\n"
        'PixelShaderID = "Super";\n'
        'VertexShaderID = "Super";\n'
        "class Stage1\n"
        "{\n"
        '    texture = "mod\\data\\body_nohq.paa";\n'
        '    uvSource = "tex";\n'
        "};\n"
        "class Stage2\n"
        "{\n"
        '    texture = "mod\\data\\body_co.paa";\n'
        '    uvSource = "tex";\n'
        "};\n"
        "class Stage3\n"
        "{\n"
        '    texture = "mod\\data\\body_smdi.paa";\n'
        "};\n"
        "class Stage4\n"
        "{\n"
        '    texture = "mod\\data\\body_as.paa";\n'
        "};\n"
        "class Stage5\n"
        "{\n"
        '    texture = "mod\\data\\body_mc.paa";\n'
        "};\n"
        "class Stage6\n"
        "{\n"
        '    texture = "mod\\data\\body_dt.paa";\n'
        "};\n"
        "class Stage7\n"
        "{\n"
        '    texture = "mod\\data\\#(argb,8,8,3)color(1,0,0,1)";\n'
        "};\n"
        "class Stage8\n"
        "{\n"
        '    texture = "mod\\data\\other_nohq.paa";\n'
        "};\n"
        "class Stage9\n"
        "{\n"
        '    texture = "mod\\data\\unknown.paa";\n'
        "};\n"
    )
    report, calls, path = _recorded_parse(tmp_path, monkeypatch, "dense.rvmat", text)
    assert report == {
        "file": str(path).replace("\\", "/"),
        "name": "dense",
        "colors": {
            "ambient": [0.1, 0.2, 0.3, 1.0],
            "diffuse": [0.9, 0.8, 0.7, 1.0],
            "forceddiffuse": [0.2, 0.0, 0.0],
        },
        "specular_power": 60.0,
        "pixel_shader": "Super",
        "vertex_shader": "Super",
        "stages": [
            {
                "index": 1,
                "texture": "mod\\data\\body_nohq.paa",
                "uvSource": "tex",
            },
            {
                "index": 2,
                "texture": "mod\\data\\body_co.paa",
                "uvSource": "tex",
            },
            {"index": 3, "texture": "mod\\data\\body_smdi.paa"},
            {"index": 4, "texture": "mod\\data\\body_as.paa"},
            {"index": 5, "texture": "mod\\data\\body_mc.paa"},
            {"index": 6, "texture": "mod\\data\\body_dt.paa"},
            {
                "index": 7,
                "texture": "mod\\data\\#(argb,8,8,3)color(1,0,0,1)",
            },
            {"index": 8, "texture": "mod\\data\\other_nohq.paa"},
            {"index": 9, "texture": "mod\\data\\unknown.paa"},
        ],
        "textures": {
            "normal": "mod\\data\\other_nohq.paa",
            "diffuse": "mod\\data\\body_co.paa",
            "specular": "mod\\data\\body_smdi.paa",
            "ambient_shadow": "mod\\data\\body_as.paa",
            "macro": "mod\\data\\body_mc.paa",
            "detail": "mod\\data\\body_dt.paa",
            "procedural_stage7": "mod\\data\\#(argb,8,8,3)color(1,0,0,1)",
            "stage9": "mod\\data\\unknown.paa",
        },
        "is_emissive": True,
    }
    assert [kind for kind, _ in calls if kind == "sub"] == ["sub", "sub"]
    assert len([kind for kind, _ in calls if kind == "finditer"]) == 2
