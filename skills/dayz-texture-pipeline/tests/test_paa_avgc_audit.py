#!/usr/bin/env python3
"""Contract tests for scripts/paa_avgc_audit.py (stdlib only, synthetic PAA headers).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_paa_avgc_audit.py -q

The fixtures are header-only PAAs: 2-byte format, the GGAT chunks, then palette size 0.
Nothing here needs DayZ, TexView or a game file.
"""
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import paa_avgc_audit as pa  # noqa: E402

SWIZ_NOHQ = b"\x05\x04\x02\x03"
SWIZ_SMDI = b"\x08\x08\x02\x03"
SWIZ_AS = b"\x08\x08\x02\x08"


def _tag(name: str, payload: bytes) -> bytes:
    """One GGAT chunk: literal 'GGAT', the reversed tag name, uint32 LE length, payload."""
    return b"GGAT" + name[::-1].encode("ascii") + struct.pack("<I", len(payload)) + payload


def _paa(path: Path, *, avgc=None, swiz=None) -> Path:
    """Write a header-only PAA. avgc is (r, g, b, a) in reading order; the file stores BGRA."""
    raw = bytearray(struct.pack("<H", 0xFF01))
    if swiz is not None:
        raw += _tag("SWIZ", bytes(swiz))
    if avgc is not None:
        r, g, b, a = avgc
        raw += _tag("AVGC", bytes([b, g, r, a]))
    raw += b"\x00\x00" + b"\x00" * 16  # palette size 0, then a stub where the mips would be
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(raw))
    return path


def _run(argv, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["paa_avgc_audit.py", *argv])
    code = pa.main()
    out, err = capsys.readouterr()
    return code, out, err


# --- header reader ---------------------------------------------------------


def test_header_reads_swiz_tag_and_bgra_avgc(tmp_path):
    p = _paa(tmp_path / "body_smdi.paa", avgc=(11, 46, 101, 255), swiz=SWIZ_SMDI)
    hdr = pa.read_paa_header(p)
    assert hdr == {"fmt": "0xff01", "swiz": "08 08 02 03", "avgc": (11, 46, 101, 255)}


def test_header_without_tags_is_none_fields(tmp_path):
    p = _paa(tmp_path / "body_co.paa")
    hdr = pa.read_paa_header(p)
    assert hdr is not None and hdr["swiz"] is None and hdr["avgc"] is None


def test_truncated_file_is_ignored(tmp_path):
    p = tmp_path / "broken_co.paa"
    p.write_bytes(b"\x01\xff\x00\x00")
    assert pa.read_paa_header(p) is None


# --- the trap this script exists to catch ----------------------------------


def test_clean_vanilla_like_set_reports_no_warnings(tmp_path):
    # Negative control: p50 inside every vanilla range, correct SWIZ, G != B.
    _paa(tmp_path / "body_co.paa", avgc=(60, 54, 48, 255))
    _paa(tmp_path / "body_smdi.paa", avgc=(0, 46, 101, 255), swiz=SWIZ_SMDI)
    _paa(tmp_path / "body_as.paa", avgc=(255, 186, 255, 255), swiz=SWIZ_AS)
    _paa(tmp_path / "body_nohq.paa", avgc=(128, 128, 248, 255), swiz=SWIZ_NOHQ)
    res = pa.audit(tmp_path)
    assert res["warnings"] == []
    assert res["_smdi_gb_equal"] == 0 and res["_smdi_total"] == 1
    assert res["bad_swiz"] == {"_nohq": 0, "_smdi": 0, "_as": 0}
    assert res["_smdi_g"]["p50"] == 46.0
    assert res["_co_luma"]["p50"] == round(0.2126 * 60 + 0.7152 * 54 + 0.0722 * 48, 1)


def test_gb_equal_specmap_copy_is_flagged(tmp_path):
    # The port bug: AVGC G and B both carry the _SpecMap luminance (G == B == 136).
    for i in range(4):
        _paa(tmp_path / f"gun{i}_smdi.paa", avgc=(0, 136, 136, 255), swiz=SWIZ_SMDI)
    _paa(tmp_path / "gun_co.paa", avgc=(49, 49, 49, 255))
    res = pa.audit(tmp_path)
    assert res["_smdi_total"] == 4 and res["_smdi_gb_equal"] == 4
    assert res["_smdi_g"]["p50"] == 136.0
    gb = [w for w in res["warnings"] if "G == B" in w]
    high = [w for w in res["warnings"] if "exceeds vanilla p90 (84.0)" in w]
    assert len(gb) == 1 and "4/4" in gb[0]
    assert len(high) == 1 and "median 136 exceeds" in high[0]


def test_gb_equal_needs_more_than_half_the_smdi_maps(tmp_path):
    _paa(tmp_path / "a_smdi.paa", avgc=(0, 60, 60, 255), swiz=SWIZ_SMDI)
    _paa(tmp_path / "b_smdi.paa", avgc=(0, 60, 61, 255), swiz=SWIZ_SMDI)  # within the +-1 tolerance
    _paa(tmp_path / "c_smdi.paa", avgc=(0, 46, 101, 255), swiz=SWIZ_SMDI)
    res = pa.audit(tmp_path)
    assert res["_smdi_gb_equal"] == 2 and res["_smdi_total"] == 3
    assert any("2/3" in w and "G == B" in w for w in res["warnings"])

    clean = tmp_path / "clean"
    clean.mkdir()
    _paa(clean / "a_smdi.paa", avgc=(0, 60, 60, 255), swiz=SWIZ_SMDI)
    _paa(clean / "b_smdi.paa", avgc=(0, 46, 101, 255), swiz=SWIZ_SMDI)
    _paa(clean / "c_smdi.paa", avgc=(0, 50, 101, 255), swiz=SWIZ_SMDI)
    res = pa.audit(clean)
    assert res["_smdi_gb_equal"] == 1
    assert not any("G == B" in w for w in res["warnings"])


def test_smdi_g_median_warns_only_above_vanilla_p90(tmp_path):
    _paa(tmp_path / "edge_smdi.paa", avgc=(0, 84, 101, 255), swiz=SWIZ_SMDI)
    assert pa.audit(tmp_path)["warnings"] == []

    over = tmp_path / "over"
    over.mkdir()
    _paa(over / "edge_smdi.paa", avgc=(0, 85, 101, 255), swiz=SWIZ_SMDI)
    warnings = pa.audit(over)["warnings"]
    assert len(warnings) == 1 and "median 85 exceeds" in warnings[0] and "p90 (84.0)" in warnings[0]


# --- SWIZ tags --------------------------------------------------------------


def test_unexpected_swiz_tag_is_flagged_per_suffix(tmp_path):
    _paa(tmp_path / "body_nohq.paa", avgc=(128, 128, 248, 255), swiz=SWIZ_SMDI)
    _paa(tmp_path / "body_smdi.paa", avgc=(0, 46, 101, 255), swiz=SWIZ_AS)
    _paa(tmp_path / "body_as.paa", avgc=(255, 186, 255, 255), swiz=SWIZ_NOHQ)
    res = pa.audit(tmp_path)
    assert res["bad_swiz"] == {"_nohq": 1, "_smdi": 1, "_as": 1}
    assert res["_smdi_gb_equal"] == 0
    text = "\n".join(res["warnings"])
    assert "1 _nohq.paa files have unexpected SWIZ tag (expected 05 04 02 03)" in text
    assert "1 _smdi.paa files have unexpected SWIZ tag (expected 08 08 02 03)" in text
    assert "1 _as.paa files have unexpected SWIZ tag (expected 08 08 02 08)" in text


def test_missing_swiz_tag_counts_as_unexpected(tmp_path):
    _paa(tmp_path / "body_smdi.paa", avgc=(0, 46, 101, 255))
    res = pa.audit(tmp_path)
    assert res["bad_swiz"]["_smdi"] == 1
    assert res["_smdi_total"] == 1


def test_only_the_four_main_suffixes_are_read(tmp_path):
    # A _ca map has no SWIZ expectation and no AVGC range: it must not enter any statistic.
    _paa(tmp_path / "body_ca.paa", avgc=(0, 200, 200, 255), swiz=b"\x00\x00\x00\x00")
    res = pa.audit(tmp_path)
    assert res["_smdi_total"] == 0 and res["_co_luma"] is None
    assert res["warnings"] == []
    assert res["bad_swiz"] == {"_nohq": 0, "_smdi": 0, "_as": 0}


# --- CLI --------------------------------------------------------------------


def test_cli_json_reports_the_same_audit(tmp_path, monkeypatch, capsys):
    _paa(tmp_path / "gun_smdi.paa", avgc=(0, 136, 136, 255), swiz=SWIZ_SMDI)
    code, out, _ = _run([str(tmp_path), "--json"], monkeypatch, capsys)
    assert code == 0
    data = json.loads(out)
    assert data["_smdi_gb_equal"] == 1 and data["_smdi_g"]["p50"] == 136.0
    assert any("G == B" in w for w in data["warnings"])


def test_cli_text_lists_the_warning(tmp_path, monkeypatch, capsys):
    _paa(tmp_path / "gun_smdi.paa", avgc=(0, 136, 136, 255), swiz=SWIZ_SMDI)
    code, out, _ = _run([str(tmp_path)], monkeypatch, capsys)
    assert code == 0
    assert "WARNING" in out and "G == B" in out and "plastic" in out


def test_cli_missing_path_returns_1(tmp_path, monkeypatch, capsys):
    code, _, err = _run([str(tmp_path / "nope")], monkeypatch, capsys)
    assert code == 1
    assert "does not exist" in err
