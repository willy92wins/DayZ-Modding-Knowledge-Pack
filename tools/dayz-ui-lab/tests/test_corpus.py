from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[1] / "dayz_ui_lab" / "corpus.py"
MANIFEST_PATH = Path(__file__).parents[1] / "corpora" / "manifest.json"
SPEC = importlib.util.spec_from_file_location("dayz_ui_lab_corpus", MODULE_PATH)
assert SPEC is not None
assert SPEC.loader is not None
corpus = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = corpus
SPEC.loader.exec_module(corpus)

LEAF_LAYOUT = (
    "FrameWidgetClass Root {\n"
    "    {\n"
    "        ButtonWidgetClass Leaf {\n"
    '            text "Leaf"\n'
    "        }\n"
    "    }\n"
    "}\n"
)
BROKEN_LAYOUT = "FrameWidgetClass Root {\n    position 0 0\n"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def codes(findings: list[dict[str, str]]) -> set[str]:
    return {item["code"] for item in findings}


class ReportDestinationTests(unittest.TestCase):
    @staticmethod
    def inputs(root):
        manifest = root / "manifest.json"
        roots = root / "sources" / "local-roots.json"
        roots.parent.mkdir()
        manifest.write_bytes(b'{"corpora":[]}')
        roots.write_bytes(b'{"roots":{}}')
        return manifest, roots

    def test_report_aliases_preserve_inputs(self):
        import contextlib
        import errno
        import io
        import os
        from unittest.mock import patch
        for mode in ("manifest", "roots", "relative-manifest", "relative-roots", "hardlink-manifest", "hardlink-roots", "default"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                manifest, roots = self.inputs(root)
                source = roots if mode.endswith("roots") else manifest
                report = source
                if mode.startswith("relative"):
                    (source.parent / "sub").mkdir()
                    report = source.parent / "sub" / ".." / source.name
                elif mode.startswith("hardlink"):
                    report = root / "report.json"
                    try:
                        os.link(source, report)
                    except OSError as error:
                        if error.errno in (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP) or getattr(error, "winerror", None) in (1, 50):
                            self.skipTest(f"hardlinks unsupported: {error}")
                        raise
                args = ["--root", str(root), "--report", str(report)]
                if mode != "default":
                    args += ["--manifest", str(manifest)]
                with patch.object(corpus, "DEFAULT_MANIFEST", manifest), contextlib.redirect_stdout(io.StringIO()) as stdout:
                    result = corpus.main(args)
                self.assertEqual(manifest.read_bytes(), b'{"corpora":[]}')
                self.assertEqual(roots.read_bytes(), b'{"roots":{}}')
                self.assertEqual(report.read_bytes(), source.read_bytes())
                self.assertEqual(result, 1)
                self.assertIn("CORPUS-REPORT-CONFLICT", stdout.getvalue())
                self.assertIn("verdict=FAIL", stdout.getvalue())
                self.assertNotIn(str(root), stdout.getvalue())

    def test_unexpected_report_stat_failure_preserves_inputs(self):
        import contextlib
        import io
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            manifest, roots = self.inputs(root)
            report = root / "report.json"
            original_stat = Path.stat
            for target in (report, roots, manifest):
                with self.subTest(target=target.name):
                    report.write_bytes(b"old report")
                    def stat(path, *args, **kwargs):
                        if path == target:
                            raise PermissionError("private path detail")
                        return original_stat(path, *args, **kwargs)
                    with patch.object(Path, "stat", stat), contextlib.redirect_stdout(io.StringIO()) as stdout:
                        result = corpus.main(["--root", str(root), "--manifest", str(manifest), "--report", str(report)])
                    self.assertEqual(result, 1)
                    self.assertEqual(report.read_bytes(), b"old report")
                    self.assertEqual(manifest.read_bytes(), b'{"corpora":[]}')
                    self.assertEqual(roots.read_bytes(), b'{"roots":{}}')
                    self.assertIn("CORPUS-REPORT-CHECK-FAILED", stdout.getvalue())
                    self.assertNotIn("private path detail", stdout.getvalue())

    def test_distinct_and_no_report_behavior(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest, roots = self.inputs(root)
            report = root / "report.json"
            report.write_bytes(b"old report")
            args = ["--root", str(root), "--manifest", str(manifest)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(corpus.main(args + ["--report", str(report)]), 0)
            self.assertEqual(json.loads(report.read_bytes())["verdict"], "PASS")
            before = report.read_bytes()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(corpus.main(args), 0)
            self.assertEqual(report.read_bytes(), before)
            roots.unlink()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(corpus.main(args + ["--report", str(report)]), 1)
            self.assertEqual(json.loads(report.read_bytes())["verdict"], "FAIL")
            self.assertFalse(roots.exists())
            manifest.write_bytes(b"{")
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(corpus.main(args + ["--report", str(report)]), 1)
            self.assertIn("CORPUS-MANIFEST-INVALID", stdout.getvalue())
            self.assertEqual(json.loads(report.read_bytes())["verdict"], "FAIL")


class ManifestShapeTests(unittest.TestCase):
    def test_invalid_manifest_shape_is_a_reported_failure_without_scan(self):
        import contextlib
        import io
        import subprocess
        from unittest.mock import patch

        valid_entry = {"corpus_id": "fixture", "local_root_id": "fixture",
                       "expected_layout_count": 0, "expected_parse_ok": 0}
        constants = ("NaN", "Infinity", "-Infinity")
        cases = ["{", "[]", "null", "true", "42", '"SENTINEL_NOT_TO_ECHO"', "{}",
                 *constants,
                 *['{"corpora": [], "SENTINEL_NOT_TO_ECHO": %s}' % c for c in constants],
                 *['{"corpora": [], "metadata": {"SENTINEL_NOT_TO_ECHO": %s}}' % c for c in constants],
                 *[json.dumps({"corpora": value}) for value in ({}, None, False, 42, "SENTINEL_NOT_TO_ECHO", [None], [1], ["SENTINEL_NOT_TO_ECHO"], [{}])],
                 *[json.dumps({"corpora": [{k: v for k, v in valid_entry.items() if k != missing}]}) for missing in valid_entry],
                 json.dumps({"corpora": [valid_entry, None]})]
        for raw in cases:
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                write(root / "sources" / "local-roots.json", '{"roots":{}}')
                manifest = write(root / "manifest.json", raw)
                report = write(root / "report.json", "stale report")
                argv = ["--root", str(root), "--manifest", str(manifest)]
                proc = subprocess.run([sys.executable, str(MODULE_PATH.resolve()), *argv, "--report", str(report)],
                                      capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(proc.returncode, 1, proc.stderr)
                self.assertEqual(proc.stderr, "")
                self.assertIn("verdict=FAIL", proc.stdout)
                result = json.loads(report.read_bytes())
                self.assertEqual(result["verdict"], "FAIL")
                self.assertEqual(result["corpora"], [])
                self.assertEqual(result["totals"], dict.fromkeys(("corpora_declared", "corpora_measured", "layouts_found", "parse_ok", "parse_failed", "diagnostics"), 0))
                self.assertEqual(result["provenance_audit"], {"tracked_layouts": 0, "leaked": [], "outside_first_party": [], "third_party_layouts_compared": 0})
                self.assertEqual(len(result["findings"]), 1)
                self.assertEqual(result["findings"][0]["code"], "CORPUS-MANIFEST-INVALID")
                self.assertEqual(result["findings"][0]["corpus_id"], "")
                self.assertNotIn("SENTINEL_NOT_TO_ECHO", proc.stdout + json.dumps(result))
                before = report.read_bytes()
                with patch.object(corpus, "_load_parser", side_effect=AssertionError("parser loaded")), patch.object(corpus, "resolve_roots", side_effect=AssertionError("roots read")), patch.object(corpus, "audit_redistribution", side_effect=AssertionError("audit run")), contextlib.redirect_stdout(io.StringIO()) as stdout:
                    self.assertEqual(corpus.main(argv), 1)
                self.assertEqual(report.read_bytes(), before)
                self.assertIn("CORPUS-MANIFEST-INVALID", stdout.getvalue())
                self.assertEqual(manifest.read_text(encoding="utf-8"), raw)

    def test_valid_empty_corpora_with_constant_like_strings_remains_valid(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root / "sources" / "local-roots.json", '{"roots":{}}')
            for raw in ('{"corpora": []}', '{"corpora": [], "metadata": ["NaN", "Infinity", "-Infinity"]}'):
                with self.subTest(raw=raw):
                    manifest = write(root / "manifest.json", raw)
                    report = root / "report.json"
                    self.assertEqual(corpus._manifest_entries(manifest), [])
                    with contextlib.redirect_stdout(io.StringIO()) as stdout:
                        self.assertEqual(corpus.main(["--root", str(root), "--manifest", str(manifest), "--report", str(report)]), 0)
                    self.assertIn("verdict=PASS", stdout.getvalue())
                    self.assertEqual(json.loads(report.read_bytes())["verdict"], "PASS")

    def test_invalid_manifest_report_alias_still_preserves_input(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = write(root / "manifest.json", '{"corpora": {}}')
            before = manifest.read_bytes()
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(corpus.main(["--root", str(root), "--manifest", str(manifest), "--report", str(manifest)]), 1)
            self.assertIn("CORPUS-REPORT-CONFLICT", stdout.getvalue())
            self.assertEqual(manifest.read_bytes(), before)


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_every_corpus_declares_identity_and_licence(self) -> None:
        required = {
            "corpus_id",
            "name",
            "role",
            "local_root_id",
            "pin",
            "expected_layout_count",
            "expected_parse_ok",
            "license",
            "redistributed_in_pack",
        }
        for entry in self.manifest["corpora"]:
            with self.subTest(corpus=entry.get("corpus_id")):
                self.assertTrue(required.issubset(entry), sorted(required - set(entry)))
                self.assertIn("kind", entry["pin"])
                self.assertIn("redistribution", entry["license"])

    def test_no_corpus_is_marked_as_redistributed(self) -> None:
        # C5: the pack ships identity, never payload.
        for entry in self.manifest["corpora"]:
            with self.subTest(corpus=entry["corpus_id"]):
                self.assertFalse(entry["redistributed_in_pack"])

    def test_the_public_corpus_still_sums_to_the_pinned_319(self) -> None:
        public = {"vpp-admin-tools", "dayz-expansion", "traderplus-v1"}
        total = sum(
            int(e["expected_parse_ok"])
            for e in self.manifest["corpora"]
            if e["corpus_id"] in public
        )
        self.assertEqual(total, 319)
        traderx = next(e for e in self.manifest["corpora"] if e["corpus_id"] == "traderx")
        self.assertEqual(int(traderx["expected_parse_ok"]), 46)


class MissingRootTests(unittest.TestCase):
    def test_absent_local_roots_file_is_a_finding_not_a_crash(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            roots, findings = corpus.resolve_roots(Path(temp_dir))
            self.assertEqual(roots, {})
            self.assertIn("CORPUS-LOCAL-ROOTS-MISSING", codes(findings))

    def test_unreadable_root_encoding_or_syntax_fails_with_report(self) -> None:
        import subprocess

        cases = (
            (b'{"roots":{"x":{"path":"SENTINEL_DO_NOT_LEAK"}', "JSON"),
            (b'{"roots":{"x":{"path":"SENTINEL_DO_NOT_LEAK-\xff"}}}', "UTF-8"),
        )
        for raw, kind in cases:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir).resolve()
                path = root / "sources" / "local-roots.json"
                path.parent.mkdir()
                path.write_bytes(raw)
                manifest = write(root / "manifest.json", json.dumps({"corpora": [{
                    "corpus_id": "synthetic", "local_root_id": "x",
                    "expected_layout_count": 1, "expected_parse_ok": 1,
                }]}))
                expected = corpus.finding(
                    "CORPUS-LOCAL-ROOTS-INVALID", "",
                    f"sources/local-roots.json is not valid {kind}; no roots were read.",
                    str(path),
                )
                self.assertEqual(corpus.resolve_roots(root, {"x"}), ({}, [expected]))
                output = root / "report.json"
                result = subprocess.run(
                    [sys.executable, str(MODULE_PATH.resolve()), "--root", str(root),
                     "--manifest", str(manifest), "--report", str(output)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertIn("verdict=FAIL", result.stdout)
                report_text = output.read_text(encoding="utf-8")
                self.assertNotIn("SENTINEL_DO_NOT_LEAK", report_text + result.stdout)
                report = json.loads(report_text)
                self.assertEqual(report["verdict"], "FAIL")
                self.assertEqual(report["totals"]["corpora_declared"], 1)
                self.assertEqual(report["totals"]["corpora_measured"], 0)
                self.assertFalse(report["corpora"][0]["measured"])
                self.assertEqual(report["findings"], [expected, corpus.finding(
                    "CORPUS-ROOT-MISSING", "synthetic",
                    "root 'x' is not configured or not a directory; corpus not measured.",
                    "x",
                )])

    def test_valid_json_with_invalid_root_shape_fails_with_report(self) -> None:
        import subprocess

        cases = ([], None, 42, "SENTINEL_NOT_TO_ECHO", True,
                 {"roots": ["SENTINEL_NOT_TO_ECHO"]}, {"roots": None}, {"roots": 42},
                 {"roots": "SENTINEL_NOT_TO_ECHO"}, {"roots": False})
        for value in cases:
            with self.subTest(value=value), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir).resolve()
                path = write(root / "sources" / "local-roots.json", json.dumps(value))
                manifest = write(root / "manifest.json", json.dumps({"corpora": [{
                    "corpus_id": "synthetic", "local_root_id": "x",
                    "expected_layout_count": 1, "expected_parse_ok": 1,
                }]}))
                expected = corpus.finding(
                    "CORPUS-LOCAL-ROOTS-INVALID-SHAPE", "",
                    "sources/local-roots.json must be a JSON object whose 'roots' "
                    "member, if present, is an object.", str(path),
                )
                self.assertEqual(corpus.resolve_roots(root, {"x"}), ({}, [expected]))
                output = root / "report.json"
                result = subprocess.run(
                    [sys.executable, str(MODULE_PATH.resolve()), "--root", str(root),
                     "--manifest", str(manifest), "--report", str(output)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertIn("verdict=FAIL", result.stdout)
                report_text = output.read_text(encoding="utf-8")
                self.assertNotIn("SENTINEL_NOT_TO_ECHO", report_text + result.stdout)
                report = json.loads(report_text)
                self.assertEqual(report["verdict"], "FAIL")
                self.assertEqual(report["totals"]["corpora_declared"], 1)
                self.assertEqual(report["totals"]["corpora_measured"], 0)
                self.assertFalse(report["corpora"][0]["measured"])
                self.assertEqual(report["findings"], [expected, corpus.finding(
                    "CORPUS-ROOT-MISSING", "synthetic",
                    "root 'x' is not configured or not a directory; corpus not measured.",
                    "x",
                )])

    def test_root_shape_accepts_absent_empty_and_valid_objects(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            path = write(root / "sources" / "local-roots.json", "{}")
            for value in ({}, {"roots": {}}):
                path.write_text(json.dumps(value), encoding="utf-8")
                self.assertEqual(corpus.resolve_roots(root), ({}, []))
            path.write_text(json.dumps({"roots": {
                "x": {"path": str(root)}, "env": {"path_env": "DOT_SHAPE_SET"},
                "optional": {"path_env": "DOT_SHAPE_UNSET"},
            }}), encoding="utf-8")
            with patch.dict("os.environ", {"DOT_SHAPE_SET": str(root)}, clear=True):
                self.assertEqual(corpus.resolve_roots(root, {"x", "env"}),
                                 ({"x": root, "env": root}, []))
                roots, findings = corpus.resolve_roots(root)
                self.assertEqual(roots, {"x": root, "env": root})
                self.assertEqual(findings, [corpus.finding(
                    "CORPUS-ROOT-ENV-UNSET", "",
                    "root 'optional' resolves through 'DOT_SHAPE_UNSET' and that variable is unset.",
                    "optional",
                )])

    def test_non_object_root_entries_fail_without_partial_roots(self) -> None:
        import subprocess

        cases = (None, 42, [], ["path"], "SENTINEL_NOT_TO_ECHO", "path", False)
        for value in cases:
            with self.subTest(value=value), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir).resolve()
                path = write(root / "sources" / "local-roots.json", json.dumps({"roots": {
                    "good": {"path": str(root)}, "bad": value,
                }}))
                expected = corpus.finding(
                    "CORPUS-LOCAL-ROOTS-INVALID-ENTRY", "",
                    "sources/local-roots.json must map each 'roots' entry to a "
                    "JSON object; no roots were read.", str(path),
                )
                for required in (None, {"good"}, {"good", "bad"}):
                    self.assertEqual(corpus.resolve_roots(root, required), ({}, [expected]))
                manifest = write(root / "manifest.json", json.dumps({"corpora": [
                    {"corpus_id": name, "local_root_id": name,
                     "expected_layout_count": 1, "expected_parse_ok": 1}
                    for name in ("good", "bad")
                ]}))
                output = root / "report.json"
                result = subprocess.run(
                    [sys.executable, str(MODULE_PATH.resolve()), "--root", str(root),
                     "--manifest", str(manifest), "--report", str(output)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertIn("verdict=FAIL", result.stdout)
                report_text = output.read_text(encoding="utf-8")
                self.assertNotIn("SENTINEL_NOT_TO_ECHO", report_text + result.stdout)
                report = json.loads(report_text)
                self.assertEqual(report["verdict"], "FAIL")
                self.assertEqual(report["totals"]["corpora_declared"], 2)
                self.assertEqual(report["totals"]["corpora_measured"], 0)
                self.assertTrue(all(not item["measured"] and item["root"] is None
                                    for item in report["corpora"]))
                self.assertEqual(report["findings"], [expected] + [corpus.finding(
                    "CORPUS-ROOT-MISSING", name,
                    f"root {name!r} is not configured or not a directory; corpus not measured.",
                    name,
                ) for name in ("good", "bad")])

    def test_invalid_optional_entry_identifier_is_not_disclosed(self) -> None:
        import subprocess

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            path = write(root / "sources" / "local-roots.json", json.dumps({"roots": {
                "good": {"path": str(root)}, "CONFIG_ONLY_IDENTIFIER_SENTINEL": None,
            }}))
            roots, findings = corpus.resolve_roots(root, {"good"})
            self.assertEqual(roots, {})
            expected = corpus.finding(
                "CORPUS-LOCAL-ROOTS-INVALID-ENTRY", "",
                "sources/local-roots.json must map each 'roots' entry to a "
                "JSON object; no roots were read.", str(path),
            )
            self.assertEqual(findings, [expected])
            manifest = write(root / "manifest.json", json.dumps({"corpora": [{
                "corpus_id": "good", "local_root_id": "good",
                "expected_layout_count": 1, "expected_parse_ok": 1,
            }]}))
            output = root / "report.json"
            result = subprocess.run(
                [sys.executable, str(MODULE_PATH.resolve()), "--root", str(root),
                 "--manifest", str(manifest), "--report", str(output)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stderr, "")
            report_text = output.read_text(encoding="utf-8")
            self.assertNotIn("CONFIG_ONLY_IDENTIFIER_SENTINEL", report_text + result.stdout)
            report = json.loads(report_text)
            self.assertEqual(report["verdict"], "FAIL")
            self.assertEqual(report["totals"]["corpora_measured"], 0)
            self.assertEqual(report["findings"], [expected, corpus.finding(
                "CORPUS-ROOT-MISSING", "good",
                "root 'good' is not configured or not a directory; corpus not measured.",
                "good",
            )])

    def test_invalid_entry_does_not_reorder_earlier_resolution_error(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write(root / "sources" / "local-roots.json", json.dumps({"roots": {
                "first": {"path": str(root)}, "bad": None,
            }}))
            with patch.object(corpus, "Path", side_effect=OSError("earlier resolution")):
                with self.assertRaisesRegex(OSError, "earlier resolution"):
                    corpus.resolve_roots(root)

    def test_object_entry_preserves_path_precedence_and_coercion(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            write(root / "sources" / "local-roots.json", json.dumps({"roots": {
                "direct": {"path": 42, "path_env": "DOT_ENTRY_SET"},
                "env": {"path_env": "DOT_ENTRY_SET"},
                "optional": {"path_env": "DOT_ENTRY_UNSET"},
            }}))
            with patch.dict("os.environ", {"DOT_ENTRY_SET": str(root)}, clear=True):
                self.assertEqual(corpus.resolve_roots(root, {"direct", "env"}),
                                 ({"direct": Path("42"), "env": root}, []))
                roots, findings = corpus.resolve_roots(root)
                self.assertEqual(roots, {"direct": Path("42"), "env": root})
                self.assertEqual(findings, [corpus.finding(
                    "CORPUS-ROOT-ENV-UNSET", "",
                    "root 'optional' resolves through 'DOT_ENTRY_UNSET' and that variable is unset.",
                    "optional",
                )])

    def test_root_decode_fix_does_not_change_other_failures(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            path = write(root / "sources" / "local-roots.json", "{}")
            with patch.object(Path, "read_text", side_effect=PermissionError("denied")):
                with self.assertRaisesRegex(PermissionError, "denied"):
                    corpus.resolve_roots(root)
            path.write_text(json.dumps({"roots": {"x": {"path": str(root)}}}), encoding="utf-8")
            self.assertEqual(corpus.resolve_roots(root, {"x"}), ({"x": root}, []))

    def test_an_unconfigured_corpus_is_reported_not_silently_skipped(self) -> None:
        # "not measured" and "passed" must not look alike.
        entry = {
            "corpus_id": "absent",
            "local_root_id": "nowhere",
            "expected_layout_count": 3,
            "expected_parse_ok": 3,
        }
        result, findings = corpus.measure_corpus(entry, {}, None)
        self.assertFalse(result["measured"])
        self.assertEqual(result["parse_ok"], 0)
        self.assertIn("CORPUS-ROOT-MISSING", codes(findings))

    def test_only_roots_this_manifest_uses_are_reported_unset(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write(
                root / "sources" / "local-roots.json",
                json.dumps(
                    {
                        "schema_version": 1,
                        "roots": {
                            "used_by_corpus": {"path_env": "PACK_TEST_UNSET_A"},
                            "unrelated": {"path_env": "PACK_TEST_UNSET_B"},
                        },
                    }
                ),
            )
            _, findings = corpus.resolve_roots(root, required={"used_by_corpus"})
            evidence = {item["evidence"] for item in findings}
            self.assertIn("used_by_corpus", evidence)
            self.assertNotIn("unrelated", evidence)


class ExpectationTests(unittest.TestCase):
    def _parser(self):
        return corpus._load_parser()

    def test_count_and_parse_mismatches_produce_distinct_codes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "corpus"
            write(root / "a.layout", LEAF_LAYOUT)
            write(root / "b.layout", BROKEN_LAYOUT)

            entry = {
                "corpus_id": "synthetic",
                "local_root_id": "synthetic",
                "expected_layout_count": 5,
                "expected_parse_ok": 5,
            }
            result, findings = corpus.measure_corpus(
                entry, {"synthetic": root}, self._parser()
            )

            self.assertTrue(result["measured"])
            self.assertEqual(result["layouts_found"], 2)
            self.assertEqual(result["parse_ok"], 1)
            self.assertEqual(result["parse_failed"], 1)
            self.assertIn("CORPUS-COUNT-MISMATCH", codes(findings))
            self.assertIn("CORPUS-PARSE-REGRESSION", codes(findings))

    def test_meeting_the_expectation_produces_no_finding(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "corpus"
            write(root / "a.layout", LEAF_LAYOUT)
            entry = {
                "corpus_id": "synthetic",
                "local_root_id": "synthetic",
                "expected_layout_count": 1,
                "expected_parse_ok": 1,
            }
            _, findings = corpus.measure_corpus(entry, {"synthetic": root}, self._parser())
            self.assertEqual(findings, [])


class ProvenanceAuditTests(unittest.TestCase):
    """The audit must be able to go RED; a green-only gate proves nothing."""

    def _pack(self, temp_dir: str) -> tuple[Path, Path]:
        pack = Path(temp_dir) / "pack"
        third_party = Path(temp_dir) / "third-party"
        write(pack / corpus.FIRST_PARTY_LAYOUT_DIR / "leaf.layout", LEAF_LAYOUT)
        write(third_party / "vendor.layout", "FrameWidgetClass Vendor {\n    {\n    }\n}\n")
        return pack, third_party

    def _entries(self) -> list[dict[str, object]]:
        return [
            {
                "corpus_id": "vendor",
                "role": "positive-external",
                "local_root_id": "vendor",
            }
        ]

    def test_clean_pack_passes_and_actually_counts_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            pack, third_party = self._pack(temp_dir)
            audit, findings = corpus.audit_redistribution(
                pack, self._entries(), {"vendor": third_party}
            )
            self.assertEqual(findings, [])
            # The count is the point: an audit that measures zero files reports
            # success for the wrong reason.
            self.assertEqual(audit["tracked_layouts"], 1)
            self.assertEqual(audit["third_party_layouts_compared"], 1)

    def test_a_planted_third_party_layout_is_caught_by_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            pack, third_party = self._pack(temp_dir)
            leaked = (third_party / "vendor.layout").read_text(encoding="utf-8")
            # Renamed and moved: the audit compares hashes, not paths.
            write(pack / corpus.FIRST_PARTY_LAYOUT_DIR / "innocent_name.layout", leaked)

            audit, findings = corpus.audit_redistribution(
                pack, self._entries(), {"vendor": third_party}
            )
            self.assertIn("CORPUS-THIRD-PARTY-REDISTRIBUTED", codes(findings))
            self.assertEqual(len(audit["leaked"]), 1)

    def test_a_layout_outside_the_first_party_directory_is_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            pack, third_party = self._pack(temp_dir)
            write(pack / "skills" / "dayz-ui" / "stray.layout", LEAF_LAYOUT)
            _, findings = corpus.audit_redistribution(
                pack, self._entries(), {"vendor": third_party}
            )
            self.assertIn("CORPUS-LAYOUT-OUTSIDE-FIRST-PARTY", codes(findings))

    def test_a_layout_under_the_scenario_fixture_directory_is_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            pack, third_party = self._pack(temp_dir)
            write(
                pack / "tools/dayz-ui-lab/fixtures/scenarios/green/card.layout",
                LEAF_LAYOUT,
            )
            _, findings = corpus.audit_redistribution(
                pack, self._entries(), {"vendor": third_party}
            )
            self.assertNotIn("CORPUS-LAYOUT-OUTSIDE-FIRST-PARTY", codes(findings))

    def test_a_layout_under_an_unlisted_third_directory_is_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            pack, third_party = self._pack(temp_dir)
            write(
                pack / "tools/dayz-ui-lab/fixtures/unlisted/stray.layout",
                LEAF_LAYOUT,
            )
            _, findings = corpus.audit_redistribution(
                pack, self._entries(), {"vendor": third_party}
            )
            self.assertIn("CORPUS-LAYOUT-OUTSIDE-FIRST-PARTY", codes(findings))

    def test_exclusions_apply_to_the_relative_path_not_the_absolute_one(self) -> None:
        # Regression: filtering on absolute path parts matched every file when the
        # pack itself lives under a directory named like an exclusion, so the audit
        # measured nothing while reporting success.
        with tempfile.TemporaryDirectory() as temp_dir:
            nested = Path(temp_dir) / "reports" / "pack"
            write(nested / corpus.FIRST_PARTY_LAYOUT_DIR / "leaf.layout", LEAF_LAYOUT)
            audit, _ = corpus.audit_redistribution(nested, [], {})
            self.assertEqual(audit["tracked_layouts"], 1)

    def test_generated_report_directories_are_still_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            pack = Path(temp_dir) / "pack"
            write(pack / corpus.FIRST_PARTY_LAYOUT_DIR / "leaf.layout", LEAF_LAYOUT)
            write(pack / "reports" / "staged" / "generated.layout", LEAF_LAYOUT)
            audit, findings = corpus.audit_redistribution(pack, [], {})
            self.assertEqual(audit["tracked_layouts"], 1)
            self.assertEqual(findings, [])




class IdentityIndexTests(unittest.TestCase):
    def test_exact_name_last_match_and_findings(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write(root / "a" / "same.txt", "first")
            write(root / "b" / "same.txt", "last")
            wrong = write(root / "Caf\u00e9.txt", "abc")
            write(root / "ignored.txt", "other")
            last = [path for path in root.rglob("*") if path.is_file() and path.name == "same.txt"][-1]
            entry = {"corpus_id": "synthetic", "identity_root_id": "test", "identity_files": [
                {"name": last.name, "bytes": last.stat().st_size, "sha256": corpus.sha256_of(last)},
                {"name": "cafe\u0301.txt", "bytes": 3, "sha256": corpus.sha256_of(wrong)},
                {"name": wrong.name, "bytes": 4, "sha256": corpus.sha256_of(wrong)},
                {"name": wrong.name, "bytes": 3, "sha256": "0" * 64},
            ]}
            findings = corpus.check_identity(entry, {"test": root})
            self.assertEqual(findings, [
                corpus.finding("CORPUS-IDENTITY-FILE-MISSING", "synthetic", "cafe\u0301.txt not found under the identity root.", str(root)),
                corpus.finding("CORPUS-IDENTITY-MISMATCH", "synthetic", f"{wrong.name} size differs from the pinned manifest.", "expected=4 actual=3"),
                corpus.finding("CORPUS-IDENTITY-MISMATCH", "synthetic", f"{wrong.name} sha256 differs from the pinned manifest.", f"expected={'0' * 64} actual={corpus.sha256_of(wrong)}"),
            ])

    def test_custom_root_mutation_retains_single_full_traversal(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            first = write(root / "first.txt", "a")
            second = write(root / "second.txt", "b")
            records = [{"name": first.name, "bytes": 1, "sha256": corpus.sha256_of(first)}]
            calls = []
            class Root:
                def is_dir(self):
                    return True
                def rglob(self, pattern):
                    calls.append(pattern)
                    yield first
                    records.append({"name": second.name, "bytes": 1, "sha256": corpus.sha256_of(second)})
                    yield second
            entry = {"corpus_id": "synthetic", "identity_root_id": "test", "identity_files": records}
            self.assertEqual(corpus.check_identity(entry, {"test": Root()}), [])
            self.assertEqual(calls, ["*"])


class OwnedIdentityIndexTests(unittest.TestCase):
    def test_public_identity_allows_manifest_mutation_during_digest(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            one = write(root / "one.txt", "one")
            two = write(root / "two.txt", "two")
            original_sha = corpus.sha256_of
            def pin(path):
                return {"name": path.name, "bytes": path.stat().st_size, "sha256": original_sha(path)}
            rows = [pin(one)]
            second = pin(two)
            def mutating_sha(path):
                if path == one and len(rows) == 1:
                    rows.append(second)
                return original_sha(path)
            entry = {"corpus_id": "synthetic", "identity_root_id": "root", "identity_files": rows}
            with patch.object(corpus, "sha256_of", side_effect=mutating_sha):
                self.assertEqual(corpus.check_identity(entry, {"root": root}), [])
            self.assertEqual(rows[1], second)

    def test_owned_run_matches_public_and_uses_owned_route(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temp_dir:
            pack = Path(temp_dir) / "pack"
            root = Path(temp_dir) / "corpus"
            first = write(root / "a" / "same.txt", "one")
            write(root / "b" / "same.txt", "two")
            write(root / "one.layout", LEAF_LAYOUT)
            write(root / "ignored.txt", "ignored")
            last = [path for path in root.rglob("*") if path.is_file() and path.name == first.name][-1]
            entry = {"corpus_id": "synthetic", "role": "first-party-regression",
                     "local_root_id": "root", "identity_root_id": "root",
                     "expected_layout_count": 1, "expected_parse_ok": 1,
                     "identity_files": [
                         {"name": last.name, "bytes": last.stat().st_size, "sha256": corpus.sha256_of(last)},
                         {"name": "absent.txt", "bytes": 1, "sha256": "0" * 64},
                         {"name": last.name, "bytes": 99, "sha256": "0" * 64},
                         {"name": last.name, "bytes": last.stat().st_size, "sha256": "0" * 64},
                     ]}
            manifest = write(pack / "manifest.json", json.dumps({"corpora": [entry]}))
            write(pack / "sources" / "local-roots.json", json.dumps({"roots": {"root": {"path": str(root)}}}))
            expected_result, expected_findings = corpus.measure_corpus(entry, {"root": root}, corpus._load_parser())
            with patch.object(corpus, "_check_identity", wraps=corpus._check_identity) as spy:
                report = corpus.run(pack, manifest)
                self.assertEqual(spy.call_count, 1)
                self.assertTrue(spy.call_args.kwargs.get("_owned_manifest"))
            self.assertEqual(report["corpora"], [expected_result])
            self.assertEqual(report["findings"], expected_findings)
            self.assertEqual([x["code"] for x in report["findings"]], [
                "CORPUS-IDENTITY-FILE-MISSING", "CORPUS-IDENTITY-MISMATCH", "CORPUS-IDENTITY-MISMATCH"])

    def test_malformed_owned_manifest_preserves_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            write(root / "one.txt", "one")
            for rows in ([{}], [{"name": "one.txt"}], [None]):
                entry = {"corpus_id": "synthetic", "identity_root_id": "root", "identity_files": rows}
                with self.subTest(rows=rows):
                    def outcome(fn):
                        try:
                            return fn()
                        except Exception as exc:
                            return type(exc), str(exc)
                    self.assertEqual(outcome(lambda: corpus.check_identity(entry, {"root": root})),
                                     outcome(lambda: corpus._check_identity(entry, {"root": root}, _owned_manifest=True)))


if __name__ == "__main__":
    unittest.main()
