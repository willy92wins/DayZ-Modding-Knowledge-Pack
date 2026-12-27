import struct
import unittest

from dayz_animation_formats import seanim


def _key(frame, *value):
    return {"frame": frame, "value": list(value)}


def _bone(name, position, rotation, scale, *, flags=0):
    return {
        "name": name,
        "flags": flags,
        "modifier": None,
        "position_keys": list(position),
        "rotation_keys": list(rotation),
        "scale_keys": list(scale),
    }


def _document(bones, notes=(), *, precision="float32", looped=False):
    frames = [
        key["frame"]
        for bone in bones
        for key_name in ("position_keys", "rotation_keys", "scale_keys")
        for key in bone[key_name]
    ]
    frames.extend(note["frame"] for note in notes)
    frame_count = max(frames) + 1 if frames else 0
    return {
        "anim_type": 0,
        "format": "seanim",
        "version": 1,
        "looped": looped,
        "framerate": 30.0,
        "precision": precision,
        "frame_count": frame_count,
        "bones": list(bones),
        "notes": list(notes),
    }


def _cstring(value):
    return value.encode("utf-8") + b"\0"


def _index_format(count):
    if count <= 0xFF:
        return "B"
    if count <= 0xFFFF:
        return "H"
    return "I"


def _presence(bones):
    value = 0
    for bone in bones:
        if bone["position_keys"]:
            value |= seanim.PRESENCE_POSITION
        if bone["rotation_keys"]:
            value |= seanim.PRESENCE_ROTATION
        if bone["scale_keys"]:
            value |= seanim.PRESENCE_SCALE
    return value


def _expected_bytes(document):
    bones = document["bones"]
    notes = document["notes"]
    frames = [
        key["frame"]
        for bone in bones
        for key_name in ("position_keys", "rotation_keys", "scale_keys")
        for key in bone[key_name]
    ]
    frames.extend(note["frame"] for note in notes)
    frame_count = max(frames) + 1 if frames else 0
    frame_format = _index_format(frame_count)
    scalar_format = "d" if document["precision"] == "float64" else "f"
    presence = _presence(bones) | (seanim.PRESENCE_NOTE if notes else 0)
    property_flags = (
        seanim.PROPERTY_HIGH_PRECISION
        if document["precision"] == "float64"
        else 0
    )
    anim_flags = seanim.FLAG_LOOPED if document["looped"] else 0
    output = bytearray(seanim.MAGIC)
    output.extend(struct.pack("<hH", seanim.VERSION, seanim.HEADER_SIZE))
    output.extend(
        struct.pack(
            "<6BfII4BI",
            document["anim_type"],
            anim_flags,
            presence,
            property_flags,
            0,
            0,
            document["framerate"],
            frame_count,
            len(bones),
            0,
            0,
            0,
            0,
            len(notes),
        )
    )
    for bone in bones:
        output.extend(_cstring(bone["name"]))
    for bone in bones:
        output.extend(struct.pack("<B", bone["flags"]))
        for key_name, presence_flag, components in (
            ("position_keys", seanim.PRESENCE_POSITION, 3),
            ("rotation_keys", seanim.PRESENCE_ROTATION, 4),
            ("scale_keys", seanim.PRESENCE_SCALE, 3),
        ):
            if not presence & presence_flag:
                continue
            keys = bone[key_name]
            output.extend(struct.pack("<" + frame_format, len(keys)))
            for key in keys:
                output.extend(
                    struct.pack(
                        "<" + frame_format + str(components) + scalar_format,
                        key["frame"],
                        *key["value"]
                    )
                )
    for note in notes:
        output.extend(struct.pack("<" + frame_format, note["frame"]))
        output.extend(_cstring(note["name"]))
    return bytes(output)


class SEAnimWriterStructTests(unittest.TestCase):
    def assert_matches_expected_and_roundtrips(self, document):
        actual = seanim.write_seanim_bytes(document)
        self.assertEqual(actual, _expected_bytes(document))
        parsed = seanim.read_seanim_bytes(actual)
        self.assertEqual(seanim.write_seanim_bytes(parsed), actual)

    def test_three_and_four_component_keys_expected_bytes_and_roundtrip(self):
        bones = [
            _bone(
                "Root",
                [_key(0, 0.0, -0.0, 1.5)],
                [_key(0, 0.0, 0.0, 0.0, 1.0)],
                [_key(0, 1.0, 1.0, 1.0)],
            ),
            _bone(
                "Swing",
                [
                    _key(0, 0.25, 0.5, -0.75),
                    _key(1, -0.25, 0.5, 0.75),
                ],
                [
                    _key(0, 0.0, 0.0, 0.0, 1.0),
                    _key(1, 0.5, -0.5, 0.25, 0.75),
                ],
                [
                    _key(0, 1.0, 1.0, 1.0),
                    _key(1, 2.0, 0.5, 1.25),
                ],
            ),
        ]
        notes = [{"frame": 1, "name": "decor_loop"}]
        document = _document(bones, notes, precision="float32", looped=True)
        self.assert_matches_expected_and_roundtrips(document)

    def test_frame_index_widths_and_float64(self):
        for frame_count, precision in ((256, "float64"), (65536, "float32")):
            with self.subTest(frame_count=frame_count, precision=precision):
                last = frame_count - 1
                bone = _bone(
                    "Lantern",
                    [_key(0, -0.0, 0.25, 0.5), _key(last, 0.75, -0.5, 0.125)],
                    [_key(0, 0.0, 0.0, 0.0, 1.0), _key(last, 0.25, 0.5, -0.25, 0.75)],
                    [_key(0, 1.0, 1.0, 1.0), _key(last, 1.5, 0.5, 2.0)],
                )
                notes = [{"frame": last, "name": "decor_finish"}]
                document = _document([bone], notes, precision=precision)
                self.assert_matches_expected_and_roundtrips(document)


if __name__ == "__main__":
    unittest.main()
