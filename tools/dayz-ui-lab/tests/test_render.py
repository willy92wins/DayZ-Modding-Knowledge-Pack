from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any


TOOL_DIR = Path(__file__).parents[1]
REPO_ROOT = TOOL_DIR.parents[1]
MODULE_PATH = TOOL_DIR / "dayz_ui_lab" / "render.py"
SCENARIO_MODULE_PATH = TOOL_DIR / "dayz_ui_lab" / "scenario.py"
SCHEMA_PATH = TOOL_DIR / "schemas" / "dayz-ui-render-v1.schema.json"
FIXTURE_DIR = TOOL_DIR / "fixtures" / "scenarios"
THREE_CARDS = FIXTURE_DIR / "three-cards" / "scenario.json"


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


scenario = load_module("dayz_ui_lab_render_test_scenario", SCENARIO_MODULE_PATH)
render = load_module("dayz_ui_lab_render", MODULE_PATH) if MODULE_PATH.is_file() else None


def require_render(test_case: unittest.TestCase) -> Any:
    if render is None:
        test_case.fail("render.py does not exist")
    return render


def flatten_composition(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for node in nodes:
        result.append(node)
        result.extend(flatten_composition(node["children"]))
    return result


def iter_values(value: Any):
    yield value
    if isinstance(value, dict):
        for key in sorted(value):
            yield from iter_values(value[key])
    elif isinstance(value, list):
        for item in value:
            yield from iter_values(item)


def run_process(
    scenario_path: Path,
    viewport: str,
    work_dir: Path,
) -> tuple[subprocess.CompletedProcess[str], Path, Path]:
    output_path = work_dir / "render.json"
    report_path = work_dir / "report.json"
    result = subprocess.run(
        [
            sys.executable,
            str(MODULE_PATH),
            "--scenario",
            str(scenario_path),
            "--state",
            "populated",
            "--viewport",
            viewport,
            "--out",
            str(output_path),
            "--report",
            str(report_path),
        ],
        cwd=work_dir,
        check=False,
        capture_output=True,
        text=True,
    )
    return result, output_path, report_path


def _reference_normalize(value: Any) -> Any:
    # Independent reference, reproducing the pre-optimization traversal.
    if value is None or isinstance(value, (bool, str, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise render.RenderError(
                "RENDER-NORMALIZATION-INVALID",
                "render values must not contain non-finite floats",
            )
        rounded = round(value, render.FLOAT_DECIMAL_PLACES)
        return 0.0 if rounded == 0 else rounded
    if isinstance(value, list):
        return [_reference_normalize(item) for item in value]
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise render.RenderError(
                "RENDER-NORMALIZATION-INVALID",
                "render object keys must be strings",
            )
        return {key: _reference_normalize(value[key]) for key in sorted(value)}
    raise render.RenderError(
        "RENDER-NORMALIZATION-INVALID",
        f"unsupported render value type {type(value).__name__!r}",
    )


class NormalizationParityTests(unittest.TestCase):
    def assert_same_value(self, actual: Any, expected: Any) -> None:
        self.assertIs(type(actual), type(expected))
        if isinstance(expected, dict):
            self.assertEqual(list(actual), list(expected))
            for actual_key, expected_key in zip(actual, expected):
                self.assertIs(actual_key, expected_key)
                self.assert_same_value(actual[actual_key], expected[expected_key])
        elif isinstance(expected, list):
            self.assertEqual(len(actual), len(expected))
            for a, b in zip(actual, expected):
                self.assert_same_value(a, b)
        else:
            self.assertEqual(actual, expected)
            if isinstance(expected, float):
                self.assertEqual(math.copysign(1, actual), math.copysign(1, expected))

    def test_exact_types_and_subclasses(self) -> None:
        class Text(str):
            pass

        class Number(int):
            pass

        class Rounded(float):
            def __round__(self, ndigits=None):
                return 42.0

        class ListSubclass(list):
            def __iter__(self):
                return iter([Rounded(1), Text("x"), Number(3)])

        class DictSubclass(dict):
            pass

        key = Text("k")
        cases = [
            None, True, False, 32, -0.0, 1.23456789012345, "hello",
            [], {}, Text("text"), Number(3), Rounded(1.25),
            ListSubclass([1]), DictSubclass({key: [Rounded(1)]}),
            {"z": [Rounded(2), Number(9)], "a": {"b": -0.0, "a": Text("x")}},
            {key: [1, 2.5]},
        ]
        for value in cases:
            with self.subTest(value_type=type(value).__name__):
                self.assert_same_value(
                    render._normalize_value(value), _reference_normalize(value)
                )
        for value in (Text("same"), Number(3)):
            self.assertIs(render._normalize_value(value), value)

    def test_recursion_boundary_parity(self) -> None:
        class Number(int):
            pass

        def nested(leaf: Any, depth: int) -> Any:
            value = leaf
            for _ in range(depth):
                value = [value]
            return value

        def succeeds(normalize: Any, value: Any) -> bool:
            try:
                normalize(value)
            except RecursionError:
                return False
            return True

        # Locate the boundary dynamically: older CPython versions may use
        # two Python frames per list level. Require success and failure.
        for leaf in ({}, {"a": 1}, [], 1, Number(1)):
            low, high = 0, sys.getrecursionlimit() + 2
            self.assertTrue(succeeds(_reference_normalize, nested(leaf, low)))
            self.assertFalse(succeeds(_reference_normalize, nested(leaf, high)))
            while high - low > 1:
                mid = (low + high) // 2
                if succeeds(_reference_normalize, nested(leaf, mid)):
                    low = mid
                else:
                    high = mid
            errors = []
            for depth in range(max(0, low - 3), high + 4):
                value = nested(leaf, depth)
                expected = succeeds(_reference_normalize, value)
                actual = succeeds(render._normalize_value, value)
                errors.append(expected)
                self.assertEqual(actual, expected, (type(leaf).__name__, depth))
            self.assertIn(True, errors)
            self.assertIn(False, errors)

    def test_errors_and_order(self) -> None:
        for value in [
            ("unsupported",), [1, ("unsupported",), float("nan")],
            {"ok": ("unsupported",), 1: "bad"}, {1: float("nan")},
            [float("nan")], [float("inf")], {"x": [-float("inf")]},
            {"b": float("nan"), "a": ("first",)},
        ]:
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(render.RenderError) as expected:
                    _reference_normalize(value)
                with self.assertRaises(render.RenderError) as actual:
                    render._normalize_value(value)
                self.assertEqual(actual.exception.code, expected.exception.code)
                self.assertEqual(str(actual.exception), str(expected.exception))

    def test_sorted_fresh_outputs_and_signed_zero(self) -> None:
        value = {"b": [-0.0, 2], "a": {"d": 4, "c": [-0.0]}}
        result = render._normalize_value(value)
        self.assert_same_value(result, _reference_normalize(value))
        self.assertIsNot(result, value)
        self.assertIsNot(result["a"], value["a"])
        self.assertIsNot(result["a"]["c"], value["a"]["c"])
        self.assertIsNot(result["b"], value["b"])
        self.assertEqual(math.copysign(1, value["b"][0]), -1.0)


class RenderSchemaTests(unittest.TestCase):
    def test_schema_is_versioned_strict_and_marks_raster_noncanonical(self) -> None:
        self.assertTrue(SCHEMA_PATH.is_file(), "render schema does not exist")
        document = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            document["$schema"],
            "https://json-schema.org/draft/2020-12/schema",
        )
        self.assertFalse(document["additionalProperties"])
        self.assertEqual(
            document["properties"]["schema_version"]["enum"],
            ["dayz-ui-render-v1"],
        )
        canonical = document["properties"]["canonical"]["properties"]
        self.assertEqual(canonical["semantic"]["enum"], [True])
        self.assertEqual(canonical["raster"]["enum"], [False])

    def test_emitted_document_validates_and_unknown_fields_fail_closed(self) -> None:
        module = require_render(self)
        document = module.render_document(
            THREE_CARDS,
            state_name="populated",
            viewport=(1920, 1080),
        )
        module.validate_render_document(document)

        mutated = dict(document)
        mutated["unexpected"] = True
        with self.assertRaises(module.RenderError) as raised:
            module.validate_render_document(mutated)
        self.assertEqual(raised.exception.code, "RENDER-SCHEMA-INVALID")

    def test_float_traversal_preserves_order_and_types(self) -> None:
        import math

        module = require_render(self)

        class FloatSubclass(float):
            pass

        subclass = FloatSubclass(2.5)
        document = {"b": [1.5, {"z": subclass, "a": [-0.0, 3.5]}],
                    "a": {"nested": 4.5, "ignored": 1}, "c": 5.5,
                    "nonfloats": [True, False, None, "1.5", {}, [], 0]}
        values = list(module._iter_floats(document))
        self.assertEqual([4.5, 1.5, -0.0, 3.5, subclass, 5.5], values)
        self.assertIs(values[4], subclass)
        self.assertLess(math.copysign(1.0, values[2]), 0)

    def test_fixture_float_traversal_matches_legacy_filter(self) -> None:
        module = require_render(self)
        document = module.render_document(THREE_CARDS, state_name="populated")
        expected = [value for value in iter_values(document) if isinstance(value, float)]
        self.assertTrue(expected)
        self.assertEqual(expected, list(module._iter_floats(document)))

    def test_float_diagnostics_keep_first_sorted_state_error(self) -> None:
        module = require_render(self)
        for first, last, expected in (
            (float("nan"), -0.0, "float nan exceeds the declared precision"),
            (float("inf"), -0.0, "float inf exceeds the declared precision"),
            (float("-inf"), -0.0, "float -inf exceeds the declared precision"),
            (-0.0, float("nan"), "negative zero is not canonical"),
        ):
            with self.subTest(expected=expected):
                document = module.render_document(THREE_CARDS, state_name="populated")
                document["widgets"][0]["state"].append({"name": "probe", "value": {"z": last, "a": first}})
                with self.assertRaises(module.RenderError) as raised:
                    module.validate_render_document(document)
                self.assertEqual("RENDER-SCHEMA-INVALID", raised.exception.code)
                self.assertEqual(expected, raised.exception.message)

    def test_absolute_source_path_fails_closed(self) -> None:
        module = require_render(self)
        document = module.render_document(
            THREE_CARDS,
            state_name="populated",
            viewport=(1920, 1080),
        )
        document["widgets"][0]["source"]["path"] = "C:/private/layout.layout"

        with self.assertRaises(module.RenderError) as raised:
            module.validate_render_document(document)
        self.assertEqual(raised.exception.code, "RENDER-SCHEMA-INVALID")


class RenderDeterminismTests(unittest.TestCase):
    def test_two_clean_processes_emit_byte_identical_render_hashes(self) -> None:
        require_render(self)
        with tempfile.TemporaryDirectory() as first_temp:
            with tempfile.TemporaryDirectory() as second_temp:
                first_result, first_path, _ = run_process(
                    THREE_CARDS.resolve(),
                    "1920x1080",
                    Path(first_temp),
                )
                second_result, second_path, _ = run_process(
                    THREE_CARDS.resolve(),
                    "1920x1080",
                    Path(second_temp),
                )
                self.assertEqual(first_result.returncode, 0, first_result.stdout)
                self.assertEqual(second_result.returncode, 0, second_result.stdout)
                first_bytes = first_path.read_bytes()
                second_bytes = second_path.read_bytes()

        first_hash = hashlib.sha256(first_bytes).hexdigest()
        second_hash = hashlib.sha256(second_bytes).hexdigest()
        self.assertEqual(first_hash, second_hash)
        self.assertEqual(first_bytes, second_bytes)

    def test_render_has_no_private_or_nondeterministic_metadata(self) -> None:
        module = require_render(self)
        payload = module.render_bytes(
            THREE_CARDS,
            state_name="populated",
            viewport=(1920, 1080),
        )
        lowered = payload.lower()

        self.assertNotIn(b"\\", payload)
        self.assertNotIn(b"timestamp", lowered)
        self.assertNotIn(b"generated_at", lowered)
        self.assertNotIn(str(Path.cwd()).encode("utf-8"), payload)

        document = json.loads(payload)
        paths = [
            document["scenario"],
            document["entrypoint"],
            *[widget["source"]["path"] for widget in document["widgets"]],
        ]
        for path in paths:
            with self.subTest(path=path):
                self.assertFalse(Path(path).is_absolute())
                self.assertNotIn("\\", path)

    def test_every_float_is_rounded_to_the_declared_precision(self) -> None:
        module = require_render(self)
        document = module.render_document(
            THREE_CARDS,
            state_name="populated",
            viewport=(1920, 1080),
        )
        precision = document["normalization"]["float_decimal_places"]
        floats = [
            value
            for value in iter_values(document)
            if isinstance(value, float)
        ]

        self.assertGreater(len(floats), 0)
        for value in floats:
            with self.subTest(value=value):
                self.assertEqual(value, round(value, precision))
                if value == 0:
                    self.assertEqual(str(value), "0.0")

    def test_two_viewports_change_render_bytes_but_keep_widget_ids(self) -> None:
        module = require_render(self)
        standard = module.render_document(
            THREE_CARDS,
            state_name="populated",
            viewport=(1920, 1080),
        )
        ultrawide = module.render_document(
            THREE_CARDS,
            state_name="populated",
            viewport=(3440, 1440),
        )
        standard_bytes = module.canonical_bytes(standard)
        ultrawide_bytes = module.canonical_bytes(ultrawide)

        self.assertNotEqual(
            hashlib.sha256(standard_bytes).hexdigest(),
            hashlib.sha256(ultrawide_bytes).hexdigest(),
        )
        self.assertEqual(
            [widget["id"] for widget in standard["widgets"]],
            [widget["id"] for widget in ultrawide["widgets"]],
        )

    def test_render_ids_are_the_compositor_ids_node_for_node(self) -> None:
        module = require_render(self)
        composition = scenario.compose_scenario(
            THREE_CARDS,
            state_name="populated",
            viewport=(1920, 1080),
        )
        document = module.render_document(
            THREE_CARDS,
            state_name="populated",
            viewport=(1920, 1080),
        )

        self.assertEqual(
            [node["id"] for node in flatten_composition(composition["roots"])],
            [widget["id"] for widget in document["widgets"]],
        )

    def test_semantic_is_canonical_and_raster_is_not(self) -> None:
        module = require_render(self)
        document = module.render_document(
            THREE_CARDS,
            state_name="populated",
            viewport=(1920, 1080),
        )
        self.assertEqual(
            document["canonical"],
            {"raster": False, "semantic": True},
        )


class RenderCliTests(unittest.TestCase):
    def test_conflicting_destinations_are_not_written(self):
        import errno
        import os
        module = require_render(self)
        for mode in ("missing", "missing-alias", "existing", "hardlink", "invalid-viewport"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                if mode in ("missing", "missing-alias"):
                    out = root / "new" / "artifact.json"
                else:
                    out = root / "artifact.json"
                    out.write_bytes(b"keep-existing")
                report = out
                if mode == "missing-alias":
                    (root / "sub").mkdir()
                    report = root / "sub" / ".." / "new" / "artifact.json"
                elif mode == "hardlink":
                    report = root / "report.json"
                    try:
                        os.link(out, report)
                    except OSError as error:
                        if error.errno in (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP) or getattr(error, "winerror", None) in (1, 50):
                            self.skipTest(f"hardlinks unsupported: {error}")
                        raise
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    result = module.main([
                        "--scenario", str(THREE_CARDS), "--state", "populated",
                        "--viewport", "invalid" if mode == "invalid-viewport" else "1920x1080",
                        "--out", str(out), "--report", str(report),
                    ])
                if mode in ("missing", "missing-alias"):
                    self.assertFalse(out.parent.exists())
                else:
                    self.assertEqual(out.read_bytes(), b"keep-existing")
                    self.assertEqual(report.read_bytes(), b"keep-existing")
                self.assertEqual(result, 1)
                self.assertIn("RENDER-DESTINATION-CONFLICT", stdout.getvalue())
                self.assertIn("verdict=FAIL", stdout.getvalue())

    @unittest.skipUnless(sys.platform == "win32", "Win32 path semantics")
    def test_win32_missing_normal_and_extended_aliases(self):
        module = require_render(self)
        for mode in ("dot", "space", "extended-same", "extended-dot-alias", "extended-space-alias"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                out = root / "artifact.json"
                if mode.startswith("extended-"):
                    report = Path("\\\\?\\" + str(out))
                    if mode == "extended-dot-alias":
                        out = root / (out.name + ".")
                    elif mode == "extended-space-alias":
                        out = root / (out.name + " ")
                else:
                    report = root / (out.name + ("." if mode == "dot" else " "))
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
                self.assertEqual(list(root.iterdir()), [])
                self.assertEqual(result, 1)
                self.assertIn("RENDER-DESTINATION-CONFLICT", stdout.getvalue())
                self.assertIn("verdict=FAIL", stdout.getvalue())

    @unittest.skipUnless(sys.platform == "win32", "Win32 path semantics")
    def test_win32_extended_literal_dot_is_distinct(self):
        module = require_render(self)
        for reverse in (False, True):
            with self.subTest(reverse=reverse), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                ordinary = root / "artifact.json"
                literal = Path("\\\\?\\" + str(ordinary) + ".")
                out, report = (literal, ordinary) if reverse else (ordinary, literal)
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
                    self.assertEqual(result, 0)
                    self.assertFalse(out.samefile(report))
                    data = json.loads(report.read_bytes())
                    self.assertEqual(data["artifact"]["sha256"], hashlib.sha256(out.read_bytes()).hexdigest())
                finally:
                    # Remove only the two disposable leaf paths, with literal Windows spelling.
                    literal.unlink(missing_ok=True)
                    ordinary.unlink(missing_ok=True)

    @unittest.skipUnless(sys.platform == "win32", "Win32 path semantics")
    def test_win32_standard_extended_prefix_mapping_is_literal(self):
        module = require_render(self)
        mapping = module._win32_destination_alias
        self.assertEqual(mapping(Path("\\\\?\\C:\\folder\\file.")), Path("C:\\folder\\file."))
        self.assertEqual(mapping(Path("\\\\?\\UNC\\server\\share\\file.")), Path("\\\\server\\share\\file."))
        volume = Path("\\\\?\\Volume{0123}\\file.")
        self.assertEqual(mapping(volume), volume)

    @unittest.skipIf(sys.platform == "win32", "POSIX trailing dot is a filename character")
    def test_posix_trailing_dot_is_distinct(self):
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "artifact.json"
            report = Path(directory) / "artifact.json."
            with contextlib.redirect_stdout(io.StringIO()):
                result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
            self.assertEqual(result, 0)
            self.assertFalse(out.samefile(report))
            self.assertEqual(json.loads(report.read_bytes())["artifact"]["sha256"], hashlib.sha256(out.read_bytes()).hexdigest())

    def test_report_alias_discovered_after_render_preserves_artifact(self):
        import errno
        import os
        from unittest.mock import patch
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "out.json"
            report = Path(directory) / "report.json"
            original_write = module._write_bytes
            payloads = []
            def write(path, payload, code, label):
                original_write(path, payload, code, label)
                if path == out:
                    payloads.append(payload)
                    # Model a destination whose alias identity becomes visible
                    # only after the first actual file write.
                    try:
                        os.link(out, report)
                    except OSError as error:
                        if error.errno in (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP) or getattr(error, "winerror", None) in (1, 50):
                            self.skipTest(f"hardlinks unsupported: {error}")
                        raise
            with patch.object(module, "_write_bytes", write), contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
            self.assertEqual(len(payloads), 1)
            self.assertEqual(out.read_bytes(), payloads[0])
            self.assertEqual(report.read_bytes(), payloads[0])
            self.assertEqual(result, 1)
            self.assertIn("RENDER-DESTINATION-CONFLICT", stdout.getvalue())
            self.assertEqual(stdout.getvalue().splitlines().count("verdict=FAIL"), 1)

    def test_late_stat_error_keeps_render_and_skips_report(self):
        from unittest.mock import patch
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            out = root / "out.json"
            report = root / "new" / "report.json"
            original_stat = Path.stat
            def stat(path, *args, **kwargs):
                if path == report and report.parent.exists():
                    raise PermissionError("identity unavailable after mkdir")
                return original_stat(path, *args, **kwargs)
            with patch.object(Path, "stat", stat), contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
            self.assertEqual(result, 1)
            self.assertTrue(report.parent.is_dir())
            self.assertFalse(report.exists())
            self.assertIn("widgets", json.loads(out.read_bytes()))
            self.assertIn("RENDER-DESTINATION-CHECK-FAILED", stdout.getvalue())
            self.assertEqual(stdout.getvalue().splitlines().count("verdict=FAIL"), 1)

    def test_case_variants_use_real_destination_identity(self):
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            probe = root / "CaseProbe"
            probe.write_bytes(b"probe")
            insensitive = (root / "caseprobe").exists()
            probe.unlink()
            out = root / "Artifact.json"
            report = root / "artifact.json"
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
            if insensitive:
                self.assertEqual(result, 1)
                self.assertIn("RENDER-DESTINATION-CONFLICT", stdout.getvalue())
                # Case-only identity is unknown before creation. Keep the
                # generated artifact when the subsequent identity check fails.
                self.assertIn("widgets", json.loads(out.read_bytes()))
            else:
                self.assertEqual(result, 0)
                self.assertFalse(out.samefile(report))
                self.assertEqual(json.loads(report.read_bytes())["artifact"]["sha256"], hashlib.sha256(out.read_bytes()).hexdigest())

    @unittest.skipUnless(sys.platform == "win32", "requires Windows directory case semantics")
    def test_windows_case_sensitive_directory_keeps_distinct_names(self):
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # Enable only this fresh disposable directory, not any shared path.
            result = subprocess.run(["fsutil", "file", "setCaseSensitiveInfo", str(root), "enable"], capture_output=True)
            if result.returncode != 0:
                self.skipTest("case-sensitive directory attribute unavailable")
            out = root / "Artifact.json"
            report = root / "artifact.json"
            try:
                out.write_bytes(b"probe A")
                report.write_bytes(b"probe B")
                self.assertFalse(out.samefile(report))
                out.unlink()
                report.unlink()
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    status = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
                self.assertEqual(status, 0)
                self.assertFalse(out.samefile(report))
                self.assertEqual(json.loads(report.read_bytes())["artifact"]["sha256"], hashlib.sha256(out.read_bytes()).hexdigest())
                self.assertIn("verdict=PASS", stdout.getvalue())
                report.unlink()
                with contextlib.redirect_stdout(io.StringIO()):
                    status = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
                self.assertEqual(status, 0)
                self.assertFalse(out.samefile(report))
                self.assertEqual(json.loads(report.read_bytes())["artifact"]["sha256"], hashlib.sha256(out.read_bytes()).hexdigest())
            finally:
                out.unlink(missing_ok=True)
                report.unlink(missing_ok=True)
                restored = subprocess.run(["fsutil", "file", "setCaseSensitiveInfo", str(root), "disable"], capture_output=True)
                self.assertEqual(restored.returncode, 0)

    def test_missing_case_variant_early_failure_has_no_render(self):
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "Artifact.json"
            report = Path(directory) / "artifact.json"
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = module.main(["--scenario", str(Path(directory) / "missing.json"), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
            self.assertEqual(result, 1)
            payload = json.loads(report.read_bytes())
            self.assertEqual(payload["verdict"], "FAIL")
            self.assertIsNone(payload["artifact"])
            self.assertNotIn("RENDER-DESTINATION-CONFLICT", stdout.getvalue())

    def test_existing_case_alias_preserves_sentinel(self):
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "Artifact.json"
            report = Path(directory) / "artifact.json"
            out.write_bytes(b"sentinel")
            if not report.exists() or not out.samefile(report):
                self.skipTest("directory distinguishes case variants")
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
            self.assertEqual(result, 1)
            self.assertEqual(out.read_bytes(), b"sentinel")
            self.assertIn("RENDER-DESTINATION-CONFLICT", stdout.getvalue())

    def test_destination_identity_error_writes_neither_file(self):
        from unittest.mock import patch
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "out.json"
            report = Path(directory) / "report.json"
            out.write_bytes(b"old output")
            report.write_bytes(b"old report")
            original_stat = Path.stat
            def stat(path, *args, **kwargs):
                if path == report:
                    raise PermissionError("cannot determine identity")
                return original_stat(path, *args, **kwargs)
            with patch.object(Path, "stat", stat), contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out), "--report", str(report)])
            self.assertEqual(result, 1)
            self.assertIn("RENDER-DESTINATION-CHECK-FAILED", stdout.getvalue())
            self.assertEqual(out.read_bytes(), b"old output")
            self.assertEqual(report.read_bytes(), b"old report")

    def test_cli_without_report_does_not_compare_destinations(self):
        from unittest.mock import patch
        module = require_render(self)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "out.json"
            with patch.object(module, "_same_destination", side_effect=AssertionError("unexpected comparison")), contextlib.redirect_stdout(io.StringIO()):
                result = module.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080", "--out", str(out)])
            self.assertEqual(result, 0)
            self.assertEqual(json.loads(out.read_bytes())["schema_version"], "dayz-ui-render-v1")

    def test_valid_cli_writes_output_report_and_returns_zero(self) -> None:
        module = require_render(self)
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "render.json"
            report_path = Path(temp_dir) / "report.json"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = module.main(
                    [
                        "--scenario",
                        str(THREE_CARDS),
                        "--state",
                        "populated",
                        "--viewport",
                        "1920x1080",
                        "--out",
                        str(output_path),
                        "--report",
                        str(report_path),
                    ]
                )
            payload = output_path.read_bytes()
            report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["artifact"]["bytes"], len(payload))
        self.assertEqual(
            report["artifact"]["sha256"],
            hashlib.sha256(payload).hexdigest(),
        )
        self.assertIn("verdict=PASS", stdout.getvalue())

    def test_invalid_scenario_propagates_stable_code_and_nonzero_exit(self) -> None:
        module = require_render(self)
        invalid = FIXTURE_DIR / "schema-invalid" / "scenario.json"
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "render.json"
            report_path = Path(temp_dir) / "report.json"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = module.main(
                    [
                        "--scenario",
                        str(invalid),
                        "--state",
                        "default",
                        "--viewport",
                        "1920x1080",
                        "--out",
                        str(output_path),
                        "--report",
                        str(report_path),
                    ]
                )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            output_exists = output_path.exists()

        self.assertNotEqual(exit_code, 0)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(
            {item["code"] for item in report["findings"]},
            {"SCENARIO-SCHEMA-INVALID"},
        )
        self.assertFalse(output_exists)
        self.assertIn("verdict=FAIL", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
