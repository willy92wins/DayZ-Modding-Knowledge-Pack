"""Ordinary SEAnim key-vector scalar precision and error-location regression."""
import math
import struct

import pytest
from dayz_animation_formats.errors import AnimationFormatError
from dayz_animation_formats.seanim import read_seanim_bytes, write_seanim_bytes

CHANNELS = {
    "position_keys": [1.25, 2.5, -3.75],
    "rotation_keys": [0.125, 0.25, -0.375, 0.5],
    "scale_keys": [5.25, 6.5, 7.75],
}


def _document(precision, frames):
    return {
        "anim_type": 0, "format": "seanim", "frame_count": frames,
        "framerate": 30.0, "looped": False, "notes": [],
        "presence_flags": 7, "precision": precision, "version": 1,
        "bones": [{
            "flags": 0, "modifier": None, "name": "decoration",
            **{name: [{"frame": 0, "value": values},
                      {"frame": frames - 1, "value": [-0.0] + values[1:]}]
               for name, values in CHANNELS.items()},
        }],
    }


@pytest.mark.parametrize("frames", [10, 256, 65536])
@pytest.mark.parametrize("precision,scalar", [("float32", "f"), ("float64", "d")])
def test_key_vectors_keep_exact_values_and_signed_zero(precision, scalar, frames):
    doc = _document(precision, frames)
    payload = write_seanim_bytes(doc)
    actual = read_seanim_bytes(payload)
    assert actual == doc and write_seanim_bytes(actual) == payload
    for name in CHANNELS:
        keys = actual["bones"][0][name]
        assert type(keys[0]["value"]) is list
        assert all(type(v) is float for v in keys[0]["value"])
        assert math.copysign(1, keys[1]["value"][0]) == -1


@pytest.mark.parametrize("frames", [10, 256, 65536])
@pytest.mark.parametrize("precision,scalar", [("float32", "f"), ("float64", "d")])
def test_first_nonfinite_component_has_exact_label_and_offset(precision, scalar, frames):
    data = write_seanim_bytes(_document(precision, frames))
    size = struct.calcsize("<" + scalar)
    for name, values in CHANNELS.items():
        vector = struct.pack("<" + str(len(values)) + scalar, *values)
        assert data.count(vector) == 1
        start = data.index(vector)
        for index in range(len(values)):
            offset = start + index * size
            for invalid in (math.nan, math.inf, -math.inf):
                bad = data[:offset] + struct.pack("<" + scalar, invalid) + data[offset + size:]
                if index + 1 < len(values):
                    # Confirm the first component wins even if a later component is also invalid.
                    later = offset + size
                    bad = bad[:later] + struct.pack("<" + scalar, math.nan) + bad[later + size:]
                with pytest.raises(AnimationFormatError) as caught:
                    read_seanim_bytes(bad)
                assert caught.value.code == "ANIM_VALUE_INVALID"
                assert caught.value.message == f"{name} component {index} must be a finite number"
                assert caught.value.offset == offset
