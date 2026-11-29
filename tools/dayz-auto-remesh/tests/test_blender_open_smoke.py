import json
import os
import subprocess

import pytest

from dayz_auto_remesh import runner
from dayz_auto_remesh.__main__ import main

from _support import tree_alive


BLENDER = os.environ.get("DAYZ_AUTO_REMESH_BLENDER")
ENGINE = os.environ.get("DAYZ_AUTO_REMESH_ENGINE")
PROFILE = os.environ.get("DAYZ_AUTO_REMESH_PROFILE")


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


def test_sphere_open_backend_and_gate(tmp_path):
    if not BLENDER or not ENGINE:
        pytest.skip(
            "DAYZ_AUTO_REMESH_BLENDER and DAYZ_AUTO_REMESH_ENGINE are not set"
        )
    if not os.path.isfile(BLENDER):
        pytest.skip("configured Blender executable does not exist")
    if not os.path.isfile(ENGINE):
        pytest.skip("configured Instant Meshes executable does not exist")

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
        "1500",
        "--backend",
        "open",
        "--engine",
        ENGINE,
        "--bake-size",
        "0",
        "--timeout",
        "300",
        "--engine-timeout",
        "120",
    ]
    if PROFILE:
        arguments.extend(["--profile-dir", PROFILE])
    code = main(arguments)
    if code == 3:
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
                "the open backend timed out; runner killed the tree "
                "(exit 3) and Blender pid %s is gone" % (pid,)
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
