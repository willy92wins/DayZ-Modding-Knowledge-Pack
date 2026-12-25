from dayz_3d_viewer import classify_lod, p3d_info, p3d_to_glb
from dayz_3d_viewer.p3d_to_gltf import extract_lod_geometry, find_best_visual_lod

from _support import (
    make_memory_lod,
    make_triangle_lod,
    parse_glb,
    save_model,
)
import py3d


def test_triangle_round_trip_has_expected_counts(tmp_path):
    model = save_model(
        tmp_path / "tri.p3d",
        [
            make_triangle_lod(selections={"Component01": {"points": [0, 1, 2], "faces": [0]}}),
            make_memory_lod(),
        ],
    )
    glb = tmp_path / "tri.glb"
    p3d_to_glb(str(model), str(glb))
    document = parse_glb(glb)
    positions = [item for item in document["accessors"] if item["type"] == "VEC3"]
    assert positions[0]["count"] == 3
    scalars = [item for item in document["accessors"] if item["type"] == "SCALAR"]
    assert scalars[0]["count"] == 3
    primitives = document["meshes"][0]["primitives"]
    assert len(primitives) == 1
    info = p3d_info(str(model))
    assert info["file"] == "tri.p3d"
    assert info["num_lods"] == 2
    assert info["lods"][0]["type"] == "visual_0"
    assert info["lods"][1]["type"] == "memory"
    assert "Component01" in info["lods"][0]["selections"]


def test_no_host_paths_in_glb(tmp_path):
    model = save_model(tmp_path / "tri.p3d", [make_triangle_lod()])
    glb = tmp_path / "tri.glb"
    p3d_to_glb(str(model), str(glb))
    payload = glb.read_bytes()
    assert str(tmp_path).encode("ascii", "ignore") not in payload
    assert b"C:\\Users" not in payload
    assert b"asset" in payload
    document = parse_glb(glb)
    assert document["asset"]["generator"] == "dayz-3d-viewer"


def test_classify_lod_res1100_is_shadow_not_visual():
    assert classify_lod(1100.0) == "shadow"
    assert not classify_lod(1100.0).startswith("visual")
    assert classify_lod(0.0) == "visual_0"


def test_proxy_faces_are_exported_as_geometry(tmp_path):
    visual = make_triangle_lod(
        points=(
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 0.0),
            (0.0, 1.0, 0.0),
            (5.0, 0.0, 0.0),
            (5.1, 0.0, 0.0),
            (5.0, 0.1, 0.0),
        ),
        faces=((0, 1, 2), (3, 4, 5)),
        selections={
            "zbytek": {"points": [0, 1, 2], "faces": [0]},
            "proxy:something.001": {"points": [3, 4, 5], "faces": [1]},
        },
    )
    path = save_model(tmp_path / "proxy.p3d", [visual])
    with path.open("rb") as handle:
        model = py3d.P3D(handle)
    geo = extract_lod_geometry(find_best_visual_lod(model))
    triangle_count = sum(len(indices) // 3 for indices in geo["material_groups"].values())
    assert triangle_count == 2
    assert len(geo["positions"]) == 6


def _make_extract_lod(points, facenormals, faces):
    lod = py3d.LOD()
    for coords in points:
        point = py3d.Point()
        point.coords = tuple(coords)
        lod.points.append(point)
    for normal in facenormals:
        lod.facenormals.append(tuple(normal))
    for texture, material, vertices in faces:
        face = py3d.Face(lod.points, lod.facenormals)
        face.texture = texture
        face.material = material
        for point_index, normal_index, uv in vertices:
            vertex = py3d.Vertex(lod.points, lod.facenormals)
            vertex.point_index = point_index
            vertex.normal_index = normal_index
            vertex.uv = uv
            face.vertices.append(vertex)
        lod.faces.append(face)
    return lod


def test_extract_geometry_reuses_shared_vertices_and_keeps_first_uv():
    near_u = 0.25 + 2.0 ** -25  # rounds to 0.25 at 6 decimals
    near_v = 0.5 + 2.0 ** -24  # rounds to 0.5 at 6 decimals
    lod = _make_extract_lod(
        points=(
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 0.0),
            (0.0, 1.0, 0.0),
            (1.0, 1.0, 2.0),
        ),
        facenormals=((0.0, 0.0, 1.0),),
        faces=[
            (
                "trim",
                "mat",
                [
                    (0, 0, (0.25, 0.5)),
                    (1, 0, (0.5, 0.25)),
                    (2, 0, (0.25, 0.5)),
                ],
            ),
            (
                "trim",
                "mat",
                [
                    (0, 0, (near_u, near_v)),
                    (1, 0, (0.5, 0.25)),
                    (3, 0, (0.75, 0.125)),
                ],
            ),
        ],
    )
    geo = extract_lod_geometry(lod)
    assert geo["positions"] == [
        (0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0),
        (0.0, 1.0, 0.0),
        (1.0, 1.0, 2.0),
    ]
    assert geo["normals"] == [(0.0, 0.0, 1.0)] * 4
    assert geo["uvs"] == [
        (0.25, 0.5),
        (0.5, 0.75),
        (0.25, 0.5),
        (0.75, 0.875),
    ]
    assert geo["material_groups"] == {("trim", "mat"): [0, 1, 2, 0, 1, 3]}


def test_extract_geometry_distinguishes_normals_and_rounded_uvs():
    near_u = 0.25 + 2.0 ** -25  # rounds to 0.25
    far_u = 0.25 + 2.0 ** -20  # rounds to 0.250001
    far_v = 0.5 + 2.0 ** -20  # rounds to 0.500001
    lod = _make_extract_lod(
        points=((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
        facenormals=((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
        faces=[
            (
                "normal",
                "mat",
                [
                    (0, 0, (far_u, far_v)),
                    (0, 1, (far_u, far_v)),
                    (0, 0, (near_u, 0.5)),
                ],
            ),
            (
                "normal",
                "mat",
                [
                    (0, 0, (0.25, 0.5)),
                    (0, 1, (0.25, 0.5)),
                    (1, 99, (far_u, far_v)),
                ],
            ),
        ],
    )
    geo = extract_lod_geometry(lod)
    assert geo["positions"] == [
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0),
    ]
    assert geo["normals"] == [
        (1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0),
        (1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0),
        (0.0, 1.0, 0.0),
    ]
    assert geo["uvs"] == [
        (far_u, 1.0 - far_v),
        (far_u, 1.0 - far_v),
        (near_u, 0.5),
        (0.25, 0.5),
        (far_u, 1.0 - far_v),
    ]
    assert geo["material_groups"] == {("normal", "mat"): [0, 1, 2, 2, 3, 4]}


def test_extract_geometry_preserves_material_order_empty_and_polygon_faces():
    uv = (0.0, 0.0)
    points = [(float(index), 0.5, -1.0) for index in range(12)]
    lod = _make_extract_lod(
        points,
        ((0.0, 0.0, 1.0),),
        [
            ("mixed", "mat", [(0, 0, uv), (1, 0, uv), (2, 0, uv)]),
            ("empty", "mat", []),
            (
                "quad",
                "mat",
                [(3, 0, uv), (4, 0, uv), (5, 0, uv), (6, 0, uv)],
            ),
            (
                "mixed",
                "mat",
                [
                    (7, 0, uv),
                    (8, 0, uv),
                    (9, 0, uv),
                    (10, 0, uv),
                    (11, 0, uv),
                ],
            ),
            ("", "", []),
        ],
    )
    geo = extract_lod_geometry(lod)
    assert geo["positions"] == [tuple(point) for point in points]
    assert geo["normals"] == [(0.0, 0.0, 1.0)] * 12
    assert geo["uvs"] == [(0.0, 1.0)] * 12
    assert list(geo["material_groups"]) == [
        ("mixed", "mat"),
        ("empty", "mat"),
        ("quad", "mat"),
        ("", ""),
    ]
    assert geo["material_groups"] == {
        ("mixed", "mat"): [0, 1, 2, 7, 8, 9, 7, 9, 10, 7, 10, 11],
        ("empty", "mat"): [],
        ("quad", "mat"): [3, 4, 5, 3, 5, 6],
        ("", ""): [],
    }


def test_extract_geometry_is_independent_between_calls():
    key = ("shared", "mat")
    face = [(0, 0, (0.0, 0.0)), (1, 0, (0.0, 0.0)), (2, 0, (0.0, 0.0))]
    lod_a = _make_extract_lod(
        ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
        ((0.0, 0.0, 1.0),),
        [(key[0], key[1], face)],
    )
    lod_b = _make_extract_lod(
        ((10.0, 0.0, 0.0), (11.0, 0.0, 0.0), (10.0, 1.0, 0.0)),
        ((0.0, 1.0, 0.0),),
        [(key[0], key[1], face)],
    )
    first_a = extract_lod_geometry(lod_a)
    first_b = extract_lod_geometry(lod_b)
    second_a = extract_lod_geometry(lod_a)
    assert first_a == {
        "positions": [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)],
        "normals": [(0.0, 0.0, 1.0)] * 3,
        "uvs": [(0.0, 1.0)] * 3,
        "material_groups": {key: [0, 1, 2]},
    }
    assert first_b == {
        "positions": [(10.0, 0.0, 0.0), (11.0, 0.0, 0.0), (10.0, 1.0, 0.0)],
        "normals": [(0.0, 1.0, 0.0)] * 3,
        "uvs": [(0.0, 1.0)] * 3,
        "material_groups": {key: [0, 1, 2]},
    }
    assert second_a == first_a
    assert first_a["positions"] is not second_a["positions"]
    assert first_a["normals"] is not second_a["normals"]
    assert first_a["uvs"] is not second_a["uvs"]
    assert first_a["material_groups"] is not second_a["material_groups"]
    assert first_a["material_groups"][key] is not second_a["material_groups"][key]
    assert (
        first_a["material_groups"][key]
        is not first_b["material_groups"][key]
    )
