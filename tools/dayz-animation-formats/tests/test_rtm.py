import json
import math
import struct
from pathlib import Path

import pytest

from dayz_animation_formats.binary import require_finite
from dayz_animation_formats.errors import AnimationFormatError
from dayz_animation_formats.rtm import read_rtm_bytes, write_rtm_bytes


FIXTURES = Path(__file__).with_name("fixtures")


def _fixture_bytes():
    return (FIXTURES / "rtm-0101-mdat.rtm").read_bytes()


def _golden_document():
    return json.loads(
        (FIXTURES / "rtm-0101-mdat.json").read_text(encoding="utf-8")
    )


def test_reads_frozen_a3ob_fixture_as_hand_checked_document():
    """Rompe si ejes, bloques, casing o matrices divergen de A3OB."""
    assert read_rtm_bytes(_fixture_bytes()) == _golden_document()


def test_writer_reproduces_frozen_a3ob_bytes():
    """Rompe si el orden de componentes RTM deja de ser compatible."""
    assert write_rtm_bytes(_golden_document()) == _fixture_bytes()


def test_rtm_semantic_roundtrip_preserves_mdat_and_transforms():
    """Rompe si el writer pierde metadata o una fila de la matriz pública."""
    expected = _golden_document()
    assert read_rtm_bytes(write_rtm_bytes(expected)) == expected


def test_empty_mdat_container_roundtrip_preserves_exact_bytes():
    """Rompe si un RTM_MDAT observado se elimina por tener cero entradas."""
    raw = _fixture_bytes()
    animation = raw[raw.index(b"RTM_0101"):]
    original = b"RTM_MDAT" + b"\0" * 8 + animation

    document = read_rtm_bytes(original)

    assert write_rtm_bytes(document) == original
    assert document["mdat_present"] is True
    assert document["metadata"] == []


def test_animation_without_mdat_roundtrip_preserves_exact_bytes():
    """Rompe si el lector inventa un RTM_MDAT que no estaba declarado."""
    raw = _fixture_bytes()
    original = raw[raw.index(b"RTM_0101"):]

    document = read_rtm_bytes(original)

    assert write_rtm_bytes(document) == original
    assert document["mdat_present"] is False


def test_explicit_mdat_absence_with_metadata_is_rejected():
    """Rompe si el writer repara una contradicción emitiendo MDAT en silencio."""
    document = _golden_document()
    document["mdat_present"] = False

    with pytest.raises(AnimationFormatError) as raised:
        write_rtm_bytes(document)

    assert raised.value.code == "ANIM_DOCUMENT_INVALID"
    assert "mdat_present cannot be false" in raised.value.message


def test_manual_rtm_document_without_mdat_field_keeps_legacy_inference():
    """Rompe si el campo ausente deja de inferir MDAT desde metadata."""
    document = _golden_document()
    document.pop("mdat_present", None)

    assert write_rtm_bytes(document) == _fixture_bytes()

    document["metadata"] = []
    raw = _fixture_bytes()
    animation = raw[raw.index(b"RTM_0101"):]
    assert write_rtm_bytes(document) == animation


@pytest.mark.parametrize(
    "fixture_path", sorted(FIXTURES.glob("*.rtm")), ids=lambda path: path.name
)
def test_rtm_corpus_read_write_roundtrip_is_byte_exact(fixture_path):
    """Rompe si cualquier RTM del corpus se normaliza durante read→write."""
    original = fixture_path.read_bytes()

    assert write_rtm_bytes(read_rtm_bytes(original)) == original


@pytest.mark.parametrize(
    ("data", "code", "offset"),
    [
        (b"BMTR" + b"\0" * 20, "RTM_FORMAT_UNSUPPORTED", 0),
        (b"UNKNOWN!" + b"\0" * 20, "RTM_FORMAT_UNSUPPORTED", 0),
        (_fixture_bytes() + b"RTM_0101", "RTM_BLOCK_ORDER", 258),
        (_fixture_bytes() + b"X", "ANIM_TRAILING_BYTES", 258),
    ],
)
def test_unsupported_duplicate_and_trailing_blocks_fail_closed(
    data, code, offset
):
    """Rompe si RTM cae a best-effort o ignora un bloque final."""
    with pytest.raises(AnimationFormatError) as raised:
        read_rtm_bytes(data)
    assert raised.value.code == code
    assert raised.value.offset == offset


def test_mdat_after_animation_is_rejected_as_out_of_order():
    """Rompe si el parser acepta RTM_0101 seguido de RTM_MDAT."""
    raw = _fixture_bytes()
    animation_offset = raw.index(b"RTM_0101")
    reordered = raw[animation_offset:] + raw[:animation_offset]
    with pytest.raises(AnimationFormatError) as raised:
        read_rtm_bytes(reordered)
    assert raised.value.code == "RTM_BLOCK_ORDER"


@pytest.mark.parametrize("cut", [0, 7, 15, 31, 60, 120, 257])
def test_truncated_rtm_never_returns_partial_frames(cut):
    """Rompe si un frame/transform incompleto se rellena con ceros."""
    with pytest.raises(AnimationFormatError) as raised:
        read_rtm_bytes(_fixture_bytes()[:cut])
    assert raised.value.code in {
        "ANIM_COUNT_INVALID",
        "ANIM_TRUNCATED",
        "ANIM_STRING_UNTERMINATED",
        "RTM_FORMAT_UNSUPPORTED",
    }


def test_fixed_bone_field_without_nul_is_rejected():
    """Rompe si un nombre de 32 bytes se trunca silenciosamente."""
    raw = bytearray(_fixture_bytes())
    animation_offset = raw.index(b"RTM_0101")
    bone_field = animation_offset + 28
    raw[bone_field:bone_field + 32] = b"A" * 32
    with pytest.raises(AnimationFormatError) as raised:
        read_rtm_bytes(bytes(raw))
    assert raised.value.code == "ANIM_STRING_UNTERMINATED"
    assert raised.value.offset == bone_field


@pytest.mark.parametrize(
    "mutation",
    [
        lambda doc: doc.__setitem__("motion", [math.nan, 0.0, 0.0]),
        lambda doc: doc.__setitem__("bones", ["Pelvis", "Pelvis"]),
        lambda doc: doc.__setitem__("bones", ["é" * 16]),
        lambda doc: doc["frames"][0].__setitem__("transforms", []),
        lambda doc: doc["frames"][0]["transforms"][0].__setitem__(
            "bone", "pelvis"
        ),
        lambda doc: doc["frames"][0]["transforms"][0]["matrix"][0].__setitem__(
            0, math.inf
        ),
        lambda doc: doc["frames"][0]["transforms"][0]["matrix"].__setitem__(
            3, [0.0, 0.0, 1.0, 1.0]
        ),
        lambda doc: doc.__setitem__("version", "BMTR"),
    ],
)
def test_rtm_writer_validates_complete_document_before_emission(mutation):
    """Rompe si el writer acepta un RTM ambiguo o estructuralmente incoherente."""
    document = _golden_document()
    mutation(document)
    with pytest.raises(AnimationFormatError):
        write_rtm_bytes(document)


def test_rtm_float32_overflow_is_stable_format_error():
    """Rompe si struct.pack filtra OverflowError fuera del contrato público."""
    document = _golden_document()
    document["motion"][0] = 1e100
    with pytest.raises(AnimationFormatError) as raised:
        write_rtm_bytes(document)
    assert raised.value.code == "ANIM_VALUE_INVALID"


def _transform_matrix_offsets(raw):
    animation_offset = raw.index(b"RTM_0101")
    frame_count, bone_count = struct.unpack_from(
        "<II", raw, animation_offset + 20
    )
    offsets = []
    offset = animation_offset + 28 + bone_count * 32
    for _ in range(frame_count):
        offset += 4
        for _ in range(bone_count):
            offset += 32
            offsets.append(offset)
            offset += 12 * 4
    return offsets


def _expected_nonfinite_error(value):
    with pytest.raises(AnimationFormatError) as raised:
        require_finite(value, "transform matrix component")
    return raised.value


def test_transform_matrix_preserves_signed_zero_components():
    """Rompe si el camino finito normaliza +0.0 o -0.0."""
    raw = bytearray(_fixture_bytes())
    values_offset = _transform_matrix_offsets(raw)[0]
    struct.pack_into("<f", raw, values_offset, 0.0)
    struct.pack_into("<f", raw, values_offset + 6 * 4, -0.0)

    document = read_rtm_bytes(bytes(raw))
    matrix = document["frames"][0]["transforms"][0]["matrix"]

    assert matrix[0][0] == 0.0
    assert math.copysign(1.0, matrix[0][0]) == 1.0
    assert matrix[0][1] == 0.0
    assert math.copysign(1.0, matrix[0][1]) == -1.0


def test_finite_transform_matrix_output_preserves_component_order():
    """Rompe si el atajo finito altera la permutación RTM de la matriz."""
    raw = bytearray(_fixture_bytes())
    values_offset = _transform_matrix_offsets(raw)[0]
    disk_values = tuple(float(index + 1) for index in range(12))
    for index, value in enumerate(disk_values):
        struct.pack_into("<f", raw, values_offset + index * 4, value)

    document = read_rtm_bytes(bytes(raw))
    matrix = document["frames"][0]["transforms"][0]["matrix"]

    assert matrix == [
        [disk_values[0], disk_values[6], disk_values[3], disk_values[9]],
        [disk_values[2], disk_values[8], disk_values[5], disk_values[11]],
        [disk_values[1], disk_values[7], disk_values[4], disk_values[10]],
        [0.0, 0.0, 0.0, 1.0],
    ]


@pytest.mark.parametrize(
    ("component", "value"),
    [
        (0, math.nan),
        (6, math.inf),
        (11, -math.inf),
    ],
)
def test_transform_matrix_first_nonfinite_component_reports_exact_offset(
    component, value
):
    """Rompe si el fallback no conserva offset, código o mensaje originales."""
    raw = bytearray(_fixture_bytes())
    values_offset = _transform_matrix_offsets(raw)[0]
    struct.pack_into("<f", raw, values_offset + component * 4, value)
    expected = _expected_nonfinite_error(value)

    with pytest.raises(AnimationFormatError) as raised:
        read_rtm_bytes(bytes(raw))

    assert raised.value.code == expected.code == "ANIM_VALUE_INVALID"
    assert raised.value.message == expected.message
    assert raised.value.offset == values_offset + component * 4


def test_transform_matrix_reports_first_of_two_nonfinite_components():
    """Rompe si dos componentes inválidos reportan el último en vez del primero."""
    raw = bytearray(_fixture_bytes())
    values_offset = _transform_matrix_offsets(raw)[0]
    first_component = 3
    second_component = 9
    struct.pack_into(
        "<f", raw, values_offset + first_component * 4, math.inf
    )
    struct.pack_into(
        "<f", raw, values_offset + second_component * 4, math.nan
    )
    expected = _expected_nonfinite_error(math.inf)

    with pytest.raises(AnimationFormatError) as raised:
        read_rtm_bytes(bytes(raw))

    assert raised.value.code == expected.code == "ANIM_VALUE_INVALID"
    assert raised.value.message == expected.message
    assert raised.value.offset == values_offset + first_component * 4


class _EncodingString(str):
    calls = 0

    def encode(self, *args, **kwargs):
        type(self).calls += 1
        return super().encode(*args, **kwargs)


def _ordinary_prop_document():
    bones = ["PropRoot", "PropLid_é", "PropTip_漢"]
    frames = []
    for frame_index in range(4):
        transforms = []
        for bone_index, bone in enumerate(bones):
            transforms.append({
                "bone": bone,
                "matrix": [
                    [frame_index + 0.25, 0.5, -0.75, 1.25],
                    [2.5, bone_index + 0.5, -3.25, 4.75],
                    [
                        -5.5, 6.25,
                        frame_index + bone_index + 0.125, -7.5,
                    ],
                    [0.0, 0.0, 0.0, 1.0],
                ],
            })
        frames.append({
            "phase": frame_index + 0.5,
            "transforms": transforms,
        })
    return {
        "bones": bones,
        "format": "rtm",
        "frames": frames,
        "mdat_present": False,
        "metadata": [],
        "motion": [1.5, -2.25, 3.75],
        "version": "RTM_0101",
    }


def test_ordinary_prop_animation_roundtrip_is_byte_exact():
    """Rompe si la caché de huesos altera props ordinarios multibyte."""
    document = _ordinary_prop_document()

    raw = write_rtm_bytes(document)

    assert read_rtm_bytes(raw) == document
    assert write_rtm_bytes(read_rtm_bytes(raw)) == raw


def test_transform_string_subclass_falls_back_to_original_encoder():
    """Rompe si la caché sustituye el encode de un subtipo str."""
    document = _ordinary_prop_document()
    document["frames"] = document["frames"][:2]
    probe = _EncodingString(document["bones"][0])
    for frame in document["frames"]:
        frame["transforms"][0]["bone"] = probe
    plain_document = _ordinary_prop_document()
    plain_document["frames"] = plain_document["frames"][:2]

    _EncodingString.calls = 0
    raw = write_rtm_bytes(document)

    assert _EncodingString.calls == len(document["frames"])
    assert raw == write_rtm_bytes(plain_document)
    assert read_rtm_bytes(raw) == plain_document


def test_header_string_subclass_is_not_reused_by_plain_transform(monkeypatch):
    """Rompe si un subtipo str en cabecera cachea bytes para transforms str."""
    import dayz_animation_formats.rtm as rtm_module

    document = _ordinary_prop_document()
    document["frames"] = document["frames"][:2]
    first_bone = document["bones"][0]
    document["bones"][0] = _EncodingString(first_bone)
    expected_document = _ordinary_prop_document()
    expected_document["frames"] = expected_document["frames"][:2]

    calls = []
    original = rtm_module.encode_fixed_cstring

    def recording(value, size):
        calls.append((value, type(value) is str, size))
        return original(value, size)

    monkeypatch.setattr(rtm_module, "encode_fixed_cstring", recording)
    raw = write_rtm_bytes(document)
    transform_calls = [
        call for call in calls
        if call[0] == first_bone and call[1] and call[2] == 32
    ]

    assert len(transform_calls) == len(document["frames"])
    assert raw == write_rtm_bytes(expected_document)
    assert read_rtm_bytes(raw) == expected_document
