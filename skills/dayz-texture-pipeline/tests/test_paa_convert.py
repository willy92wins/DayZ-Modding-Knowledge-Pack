#!/usr/bin/env python3
"""Contract tests for scripts/paa_convert.py (stdlib only, fake converter).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_paa_convert.py -q
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import paa_convert as pc  # noqa: E402

OK = "import sys; open(sys.argv[2],'wb').write(b'PAA-DATA')"
FAIL = "import sys; sys.stderr.write('BOOM-STDERR'); sys.exit(3)"
NOOP = "import sys; sys.exit(0)"
PARTIAL_FAIL = ("import sys; open(sys.argv[2],'wb').write(b'PARTIAL');"
                " sys.stderr.write('LATE-FAIL'); sys.exit(1)")
SLOW = "import time; time.sleep(5)"


def _tool(tmp_path: Path, body: str) -> Path:
    tool = tmp_path / "fake_paa.py"
    tool.write_text(body, encoding="utf-8")
    return tool


def _src(tmp_path: Path) -> Path:
    src = tmp_path / "in.png"
    src.write_bytes(b"png")
    return src


def test_success_with_argument_sequence_tool(tmp_path):
    out = pc.convert(str(_src(tmp_path)), str(tmp_path / "out.paa"),
                     tool=[sys.executable, str(_tool(tmp_path, OK))])
    assert Path(out).read_bytes() == b"PAA-DATA"


def test_success_with_single_python_tool_path(tmp_path):
    out = pc.convert(str(_src(tmp_path)), str(tmp_path / "out.paa"),
                     tool=str(_tool(tmp_path, OK)))
    assert Path(out).read_bytes() == b"PAA-DATA"


def test_nonzero_exit_raises_with_stderr(tmp_path):
    dest = tmp_path / "out.paa"
    with pytest.raises(pc.PaaConvertError) as exc:
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=[sys.executable, str(_tool(tmp_path, FAIL))])
    assert "BOOM-STDERR" in str(exc.value)
    assert not dest.exists()


def test_zero_exit_without_output_raises(tmp_path):
    dest = tmp_path / "out.paa"
    with pytest.raises(pc.PaaConvertError):
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=[sys.executable, str(_tool(tmp_path, NOOP))])
    assert not dest.exists()


def test_stale_destination_is_not_accepted_on_failure(tmp_path):
    dest = tmp_path / "out.paa"
    dest.write_bytes(b"OLD-PAA")
    with pytest.raises(pc.PaaConvertError):
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=[sys.executable, str(_tool(tmp_path, FAIL))])
    assert not dest.exists()  # never the stale file, never a partial file


def test_stale_destination_is_not_accepted_on_silent_noop(tmp_path):
    dest = tmp_path / "out.paa"
    dest.write_bytes(b"OLD-PAA")
    with pytest.raises(pc.PaaConvertError):
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=[sys.executable, str(_tool(tmp_path, NOOP))])
    assert not dest.exists()


def test_partial_output_is_removed_on_failure(tmp_path):
    dest = tmp_path / "out.paa"
    with pytest.raises(pc.PaaConvertError):
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=[sys.executable, str(_tool(tmp_path, PARTIAL_FAIL))])
    assert not dest.exists()


def test_missing_tool_and_missing_source_raise_filenotfound(tmp_path):
    with pytest.raises(FileNotFoundError):
        pc.convert(str(_src(tmp_path)), str(tmp_path / "o.paa"),
                   tool=str(tmp_path / "no_such_tool.exe"))
    with pytest.raises(FileNotFoundError):
        pc.convert(str(tmp_path / "no_such.png"), str(tmp_path / "o.paa"),
                   tool=[sys.executable, str(_tool(tmp_path, OK))])


def test_timeout_raises_convert_error(tmp_path):
    with pytest.raises(pc.PaaConvertError):
        pc.convert(str(_src(tmp_path)), str(tmp_path / "o.paa"),
                   tool=[sys.executable, str(_tool(tmp_path, SLOW))], timeout=0.5)


@pytest.mark.parametrize("n,expected", [(1, True), (2, True), (1024, True),
                                        (0, False), (3, False), (1000, False),
                                        (-2, False)])
def test_is_power_of_two(n, expected):
    assert pc.is_power_of_two(n) is expected


@pytest.mark.parametrize("n,expected", [(1, 1), (5, 8), (700, 1024),
                                        (1024, 1024), (1025, 2048)])
def test_next_power_of_two(n, expected):
    assert pc.next_power_of_two(n) == expected


def test_next_power_of_two_rejects_nonpositive():
    with pytest.raises(ValueError):
        pc.next_power_of_two(0)


def test_power_of_two_size_reject_mode():
    assert pc.power_of_two_size(1024, 512) == (1024, 512)
    assert pc.power_of_two_size(1024, 512, mode="reject") == (1024, 512)
    with pytest.raises(ValueError):
        pc.power_of_two_size(1000, 700)  # default mode rejects
    with pytest.raises(ValueError):
        pc.power_of_two_size(1000, 700, mode="reject")


def test_power_of_two_size_pad_mode_never_scales_axes_independently():
    # The forbidden addon result for 1000x700 is 1024x512 (per-axis rounding).
    assert pc.power_of_two_size(1000, 700, mode="pad") == (1024, 1024)
    assert pc.power_of_two_size(1000, 700, mode="pad") != (1024, 512)
    assert pc.power_of_two_size(300, 200, mode="pad") == (512, 256)


def test_power_of_two_size_bad_inputs():
    with pytest.raises(ValueError):
        pc.power_of_two_size(0, 100, mode="pad")
    with pytest.raises(ValueError):
        pc.power_of_two_size(100, 100, mode="bogus")
    with pytest.raises(ValueError):
        pc.power_of_two_size(5000, 100, mode="pad", max_dim=2048)


VALID_TAG = "import sys; open(sys.argv[2],'wb').write(b'PAA-DATA-VALID')"
PARTIAL_ZERO = "import sys; open(sys.argv[2],'wb').write(b'partial')"
UNKNOWN_TAG = "import sys; open(sys.argv[2],'wb').write(b'ZZZZZZZZZZ')"
EMPTY_OUT = "import sys; open(sys.argv[2],'wb').close()"


def test_paa_f1_partial_zero_exit_output_is_rejected(tmp_path):
    # REVIEW #1: exit 0 with a 7-byte partial write is not a conversion.
    dest = tmp_path / "out.paa"
    with pytest.raises(pc.PaaConvertError):
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=[sys.executable, str(_tool(tmp_path, PARTIAL_ZERO))])
    assert not dest.exists()


def test_paa_f1_unknown_paa_type_tag_is_rejected(tmp_path):
    # REVIEW #1 (round 2): the fresh output must start with a known
    # two-byte PAA type tag (b'PA' or b'GG', case-sensitive).
    dest = tmp_path / "out.paa"
    with pytest.raises(pc.PaaConvertError):
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=[sys.executable, str(_tool(tmp_path, UNKNOWN_TAG))])
    assert not dest.exists()


def test_paa_f1_locked_stale_destination_is_never_a_success(tmp_path):
    # REVIEW #1: destination still holding the old bytes while a no-op
    # converter reports success must be an error, never exit 0.
    dest = tmp_path / "out.paa"
    dest.write_bytes(b"OLD-PAA")
    src = _src(tmp_path)
    with dest.open("rb") as held:
        assert held.read() == b"OLD-PAA"
        with pytest.raises(pc.PaaConvertError):
            pc.convert(str(src), str(dest),
                       tool=[sys.executable, str(_tool(tmp_path, NOOP))])


def test_paa_mut_zero_byte_output_is_rejected(tmp_path):
    # Mutation killed: accepting any existing destination, even 0 bytes.
    dest = tmp_path / "out.paa"
    with pytest.raises(pc.PaaConvertError):
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=[sys.executable, str(_tool(tmp_path, EMPTY_OUT))])
    assert not dest.exists()


def test_paa_p2_17_same_source_and_destination_preserves_source(tmp_path):
    # REVIEW #17: aliasing must be rejected before anything is deleted.
    same = tmp_path / "same.png"
    same.write_bytes(b"original source")
    with pytest.raises((pc.PaaConvertError, ValueError)):
        pc.convert(str(same), str(same),
                   tool=[sys.executable, str(_tool(tmp_path, OK))])
    assert same.read_bytes() == b"original source"


def test_paa_p2_17_missing_tool_preserves_existing_destination(tmp_path):
    # REVIEW #17 (round 2): a pre-validation error (tool missing, before
    # any conversion is attempted) leaves an existing destination untouched.
    dest = tmp_path / "out.paa"
    dest.write_bytes(b"OLD-PAA")
    with pytest.raises(FileNotFoundError):
        pc.convert(str(_src(tmp_path)), str(dest),
                   tool=str(tmp_path / "no_such_tool.exe"))
    assert dest.read_bytes() == b"OLD-PAA"


def test_cli_exit_codes(tmp_path, capsys):
    src = _src(tmp_path)
    dest = tmp_path / "cli.paa"
    ok = _tool(tmp_path, OK)
    assert pc.main([str(src), str(dest), "--tool", str(ok)]) == 0
    assert dest.read_bytes() == b"PAA-DATA"
    bad_dest = tmp_path / "cli2.paa"
    _tool(tmp_path, FAIL)  # same filename, now failing
    assert pc.main([str(src), str(bad_dest), "--tool", str(ok)]) == 1
    assert "BOOM-STDERR" in capsys.readouterr().err
    assert not bad_dest.exists()
