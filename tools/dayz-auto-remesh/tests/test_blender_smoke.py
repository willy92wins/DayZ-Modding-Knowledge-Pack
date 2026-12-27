import json
import os
import subprocess

import pytest

from dayz_auto_remesh import runner
from dayz_auto_remesh.__main__ import main

from _support import tree_alive


BLENDER = os.environ.get("DAYZ_AUTO_REMESH_BLENDER")
PROFILE = os.environ.get("DAYZ_AUTO_REMESH_PROFILE")
ADDON_MODULE = "bl_ext.user_default.smart_remesh"


def _env():
    return runner.build_env(PROFILE)


def _run_blender(script, timeout):
    return subprocess.run(
        [
            BLENDER,
            "-b",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(script),
        ],
        capture_output=True,
        text=True,
        env=_env(),
        timeout=timeout,
    )


def test_sphere_remesh_and_gate(tmp_path):
    if not BLENDER:
        pytest.skip("DAYZ_AUTO_REMESH_BLENDER is not set")
    if not os.path.isfile(BLENDER):
        pytest.skip("configured Blender executable does not exist")

    probe = tmp_path / "probe_addon.py"
    probe.write_text(
        "import bpy\n"
        "module = '%s'\n"
        "try:\n"
        "    bpy.ops.preferences.addon_enable(module=module)\n"
        "except Exception:\n"
        "    pass\n"
        "print('ADDON_OK' if module in bpy.context.preferences.addons "
        "else 'ADDON_MISSING')\n" % ADDON_MODULE,
        encoding="utf-8",
    )
    probed = _run_blender(probe, timeout=180)
    if "ADDON_OK" not in probed.stdout:
        pytest.skip("Smart Remesh add-on is not available in this Blender")

    sphere = tmp_path / "sphere.glb"
    make_sphere = tmp_path / "make_sphere.py"
    make_sphere.write_text(
        "import bpy\n"
        "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
        "bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)\n"
        "bpy.ops.object.transform_apply("
        "location=True, rotation=True, scale=True)\n"
        "bpy.ops.export_scene.gltf(filepath=%r, export_format='GLB', "
        "use_selection=True)\n" % str(sphere),
        encoding="utf-8",
    )
    built = _run_blender(make_sphere, timeout=300)
    assert built.returncode == 0, built.stderr
    assert sphere.is_file()

    out_dir = tmp_path / "out"
    arguments = [
        "run",
        "--blender",
        BLENDER,
        "--input",
        str(sphere),
        "--out-dir",
        str(out_dir),
        "--target-faces",
        "1500",  # 500 faces can hang the Instant Meshes engine (0 % CPU); see README
        "--backend",
        "AUTO",
        "--bake-size",
        "0",
        "--timeout",
        "120",
    ]
    if PROFILE:
        arguments.extend(["--profile-dir", PROFILE])
    code = main(arguments)
    if code == 3:
        # Instant Meshes sometimes deadlocks at 0 % CPU on small targets (measured,
        # non-deterministic). Skip only when the runner recorded a timeout AND the
        # Blender pid tree it launched is actually gone; anything else is a failure.
        result_path = out_dir / "result.json"
        result = {}
        if result_path.is_file():
            try:
                result = json.loads(result_path.read_text(encoding="utf-8"))
            except ValueError:
                result = {}
        pid = result.get("blender_pid")
        recorded_timeout = result.get("status") == "timeout"
        if recorded_timeout and pid is not None and not tree_alive(pid):
            pytest.skip(
                "Instant Meshes hung; runner timeout killed the tree (exit 3); "
                "status=timeout and Blender pid %s is gone" % (pid,)
            )
        pytest.fail(
            "exit 3 without a recorded timeout and a dead Blender pid: "
            "status=%r blender_pid=%r" % (result.get("status"), pid)
        )
    assert code == 0

    assert main([
        "gate",
        "--result",
        str(out_dir / "result.json"),
        "--max-tris",
        "4000",
        "--max-p95",
        "5.0",
        "--max-pieces",
        "1",
    ]) == 0


def test_topo_stats_edge_categories(tmp_path):
    if not BLENDER:
        pytest.skip("DAYZ_AUTO_REMESH_BLENDER is not set")
    if not os.path.isfile(BLENDER):
        pytest.skip("configured Blender executable does not exist")

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    probe = tmp_path / "probe_topo_stats.py"
    probe.write_text(
        "import json\n"
        "import sys\n"
        "sys.path.insert(0, %r)\n"
        "import bpy\n"
        "from dayz_auto_remesh.metrics import topo_stats\n"
        "verts = [\n"
        "    (0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),\n"
        "    (3, 0, 0), (4, 0, 0),\n"
        "    (6, 0, 0),\n"
        "    (10, 0, 0), (10, 1, 0),\n"
        "    (9, 0, 1), (11, 0, 1), (10, 0, -1),\n"
        "    (0.5, -1, 0),\n"
        "]\n"
        "mesh = bpy.data.meshes.new('topo_stats_probe')\n"
        "mesh.from_pydata(verts, [(4, 5)], [\n"
        "    (0, 1, 2, 3), (7, 8, 9), (7, 8, 10), (7, 8, 11),\n"
        "    (1, 0, 12),\n"
        "])\n"
        "mesh.update()\n"
        "obj = bpy.data.objects.new('topo_stats_probe', mesh)\n"
        "bpy.context.collection.objects.link(obj)\n"
        "print('TOPO_STATS=' + json.dumps(topo_stats(obj)))\n" % root,
        encoding="utf-8",
    )
    completed = _run_blender(probe, timeout=120)
    assert completed.returncode == 0, completed.stderr
    found = [
        line
        for line in completed.stdout.splitlines()
        if line.startswith("TOPO_STATS=")
    ]
    assert found, completed.stdout
    stats = json.loads(found[0].split("=", 1)[1])
    assert stats["nonmanifold_edges"] == 13
    assert stats["boundary_edges"] == 11
    assert stats["multi_edges"] == 1
    assert stats["loose_edges"] == 1


def test_uv_stats_bounds_normal_and_flipped(tmp_path):
    if not BLENDER:
        pytest.skip("DAYZ_AUTO_REMESH_BLENDER is not set")
    if not os.path.isfile(BLENDER):
        pytest.skip("configured Blender executable does not exist")

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    probe = tmp_path / "probe_uv_stats.py"
    probe.write_text(
        "import json\n"
        "import sys\n"
        "sys.path.insert(0, %r)\n"
        "import bpy\n"
        "from dayz_auto_remesh.metrics import uv_stats\n"
        "def make(name, uvs):\n"
        "    mesh = bpy.data.meshes.new(name)\n"
        "    mesh.from_pydata(\n"
        "        [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)],\n"
        "        [], [(0, 1, 2, 3)],\n"
        "    )\n"
        "    layer = mesh.uv_layers.new(name='UVMap')\n"
        "    for index, uv in enumerate(uvs):\n"
        "        layer.data[index].uv = uv\n"
        "    mesh.update()\n"
        "    obj = bpy.data.objects.new(name, mesh)\n"
        "    bpy.context.collection.objects.link(obj)\n"
        "    return uv_stats(obj, res=64)\n"
        "normal = make('normal_uv', [\n"
        "    (0.1, 0.2), (0.9, 0.2), (0.9, 0.8), (0.1, 0.8),\n"
        "])\n"
        "flipped = make('flipped_uv', [\n"
        "    (1.1, -0.3), (1.1, 0.3), (1.9, 0.3), (1.9, -0.3),\n"
        "])\n"
        "print('UV_STATS=' + json.dumps("
        "{'normal': normal, 'flipped': flipped}))\n" % root,
        encoding="utf-8",
    )
    completed = _run_blender(probe, timeout=120)
    assert completed.returncode == 0, completed.stderr
    found = [
        line
        for line in completed.stdout.splitlines()
        if line.startswith("UV_STATS=")
    ]
    assert found, completed.stdout
    stats = json.loads(found[0].split("=", 1)[1])
    normal = stats["normal"]
    assert normal["has_uv"] is True
    assert normal["uv_layers"] == 1
    assert normal["islands"] == 1
    assert normal["uv_bounds"] == [0.1, 0.2, 0.9, 0.8]
    assert normal["uv_in_0_1"] is True
    assert normal["flipped_uv_tris"] == 0
    assert normal["uv_coverage_pct"] > 0
    flipped = stats["flipped"]
    assert flipped["uv_bounds"] == [1.1, -0.3, 1.9, 0.3]
    assert flipped["uv_in_0_1"] is False
    assert flipped["flipped_uv_tris"] == 2
    assert flipped["uv_coverage_pct"] == 0
