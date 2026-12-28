"""Independent exact record-byte regression for ordinary decorative SEAnim data."""
import math
import struct

import pytest
from dayz_animation_formats.seanim import read_seanim_bytes, write_seanim_bytes


@pytest.mark.parametrize("frames,index", [(10, "B"), (256, "H"), (65536, "I")])
@pytest.mark.parametrize("precision,scalar", [("float32", "f"), ("float64", "d")])
def test_writer_key_records_match_exact_little_endian_bytes(precision, scalar, frames, index):
    channels = {"position_keys": [1.25, -0.0, -3.75],
                "rotation_keys": [-0.0, 0.25, 0.5, 0.75],
                "scale_keys": [1.0, 2.0, 0.5]}
    document = {"anim_type": 0, "format": "seanim", "frame_count": frames,
                "framerate": 30.0, "looped": False,
                "presence_flags": 7, "precision": precision, "version": 1,
                "notes": [], "bones": [{"flags": 0, "modifier": None,
                "name": "decoration", **{name: [{"frame": 0, "value": values},
                    {"frame": frames - 1, "value": values}]
                    for name, values in channels.items()}}]}
    # Explicit reference encoding uses individual scalars, not candidate Struct packing.
    wire = bytearray(b"SEAnim" + struct.pack("<hH", 1, 28))
    wire.extend(struct.pack("<6BfII4BI", 0, 0, 7, int(scalar == "d"), 0, 0,
                            30.0, frames, 1, 0, 0, 0, 0, 0))
    wire.extend(b"decoration\0\0")
    for values in channels.values():
        wire.extend(struct.pack("<" + index, 2))
        for frame in (0, frames - 1):
            wire.extend(struct.pack("<" + index, frame))
            for value in values:
                wire.extend(struct.pack("<" + scalar, value))
    actual = write_seanim_bytes(document)
    assert actual == bytes(wire)
    decoded = read_seanim_bytes(actual)
    assert decoded == document and math.copysign(1, decoded["bones"][0]["position_keys"][0]["value"][1]) == -1
