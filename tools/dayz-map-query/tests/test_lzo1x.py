"""LZO1X decompressor tests with hand-made streams."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_TOOL = _TESTS.parent
for _p in (str(_TOOL), str(_TESTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import lzo1x  # noqa: E402

END = b"\x11\x00\x00"


def _long_m3(zeros: int) -> bytes:
    """M3 match of length (zeros*255 + 31 + 16 + 2) at offset 1 (overlapping copy)."""
    return b"\x20" + b"\x00" * zeros + bytes([0x10]) + b"\x00\x00"


def streams():
    """(name, stream, expected output) triples."""
    pattern = bytes(range(0x41, 0x41 + 21))  # b"ABCDEFGHIJKLMNOPQRSTU"
    lit = bytes(i % 251 for i in range(2088))
    overlap = (
        bytes([17 + 21]) + pattern
        + _long_m3(64)                      # 16369 bytes at offset 1
        + b"\x11" + struct.pack("<H", 5 << 2)   # M4: offset 16389, length 3
        + _long_m3(65)                      # 16624 bytes at offset 1
        + b"\x19" + struct.pack("<H", 4 << 2)   # M4 with the 0x8000 bit: offset 32772, length 3
        + END
    )
    return [
        # initial literal run (> 17) and an M2 match
        ("literals_then_m2", b"\x16ABCDE\x90\x00" + END, b"ABCDEABCDE"),
        # initial literal run shorter than 4, straight into an M1 match (offset 1, length 2)
        ("initial_short_run_then_m1", b"\x13AB\x00\x00" + END, b"ABBB"),
        # M2 carrying two trailing literals, then an M1 token
        ("m2_trailing_literals_then_m1", b"\x16ABCDE\x92\x00XY\x00\x00" + END, b"ABCDEABCDEXYYY"),
        # literal run token 3 (6 literals) then an M3 match (offset 3, length 4)
        ("literals_then_m3", b"\x03ABCDEF\x22" + struct.pack("<H", 8) + END, b"ABCDEFDEFD"),
        # exactly four initial literals, then the end marker
        ("four_initial_literals_then_end", bytes([17 + 4]) + b"ABCD" + END, b"ABCD"),
        # overlapping M2 match (offset 6, length 8)
        ("overlapping_m2", bytes([17 + 6]) + b"ABCDEF\xf4\x00" + END, b"ABCDEFABCDEFAB"),
        # extended literal run (2088 literals) then the 3-byte M2 match at offset 2049
        ("long_literal_run_then_three_byte_m2", b"\x00" + b"\x00" * 8 + bytes([0x1E]) + lit + b"\x00\x00" + END, lit + lit[39:42]),
        # M3 and M4 matches far back, both M4 forms
        ("m3_and_m4", overlap, pattern + b"U" * 16369 + b"BCD" + b"D" * 16624 + b"UUU"),
    ]


def _cases():
    return [(name, stream, expected) for name, stream, expected in streams()]


_CASES = _cases()


@pytest.mark.parametrize("case", _CASES, ids=[case[0] for case in _CASES])
def test_hand_made_streams(case):
    _, stream, expected = case
    assert lzo1x.decompress(stream, len(expected)) == expected


@pytest.mark.parametrize("case", _CASES, ids=[case[0] for case in _CASES])
def test_truncated_at_every_prefix(case):
    _, stream, expected = case
    for cut in range(len(stream)):
        with pytest.raises(lzo1x.LzoError):
            lzo1x.decompress(stream[:cut], len(expected))


def test_empty_input_and_negative_size():
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(b"", 0)
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(b"\x11\x00\x00", -1)


def test_output_size_must_match_exactly():
    stream = b"\x16ABCDE\x90\x00" + END  # produces 10 bytes
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(stream, 9)  # overrun
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(stream, 11)  # too little output at the end marker


def test_match_offset_before_output_start_is_an_error():
    # M2: offset 1 + 1 + 8 = 10 with only 6 bytes produced
    stream = bytes([17 + 6]) + b"ABCDEF" + b"\x84\x01" + END
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(stream, 9)


def test_trailing_bytes_after_end_marker_are_an_error():
    stream = b"\x16ABCDE\x90\x00" + END
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(stream + b"\x00", 10)


def test_missing_end_marker_is_an_error():
    stream = b"\x16ABCDE\x90\x00"
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(stream, 10)


def test_malformed_end_marker_is_an_error():
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(b"\x12\x00\x00", 0)  # length field says 2, not the marker's 1


def test_m3_and_m4_extended_lengths_need_input():
    # truncated extension (only zeros) must not loop or raise anything but LzoError
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(b"\x05ABCDEFGH\x20\x00\x00\x00", 100)
    with pytest.raises(lzo1x.LzoError):
        lzo1x.decompress(b"\x05ABCDEFGH\x18\x00\x00\x00", 100)
