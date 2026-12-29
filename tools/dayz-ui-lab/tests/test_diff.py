from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[3]
TOOL_DIR = REPO_ROOT / "tools" / "dayz-ui-lab"
MODULE_DIR = TOOL_DIR / "dayz_ui_lab"
THREE_CARDS = TOOL_DIR / "fixtures" / "scenarios" / "three-cards" / "scenario.json"
DEFECT_SCENARIO = TOOL_DIR / "fixtures" / "scenarios" / "defect-overlays" / "scenario.json"
DEFECT_RENDER = DEFECT_SCENARIO.parent / "observed.json"
EXPECTED_SC009_CODES = {
    "DIFF-CLIPPING",
    "DIFF-OVERLAP",
    "DIFF-REFERENCE-MISSING",
    "DIFF-STATE-MISSING",
}


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def find_widget(document: dict, name: str, occurrence: int = 0) -> dict:
    matches = [widget for widget in document["widgets"] if widget["name"] == name]
    return matches[occurrence]


def widget_by_id(document: dict, widget_id: str) -> dict:
    return next(widget for widget in document["widgets"] if widget["id"] == widget_id)


class DiffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.render = load_module("dayz_ui_lab_test_diff_render", MODULE_DIR / "render.py")
        cls.diff = load_module("dayz_ui_lab_test_diff", MODULE_DIR / "diff.py")

    def positive_document(self) -> dict:
        return self.render.render_document(THREE_CARDS, "populated")

    def test_cli_report_alias_preserves_inputs(self):
        import contextlib
        import errno
        import io
        import os
        for mode in ("observed", "malformed", "expected", "scenario", "scenario-relative", "implicit", "relative", "hardlink"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(dir=REPO_ROOT) as directory:
                root = Path(directory)
                observed = root / "observed.json"
                expected = root / "expected.json"
                scenario = root / "scenario.json"
                document = self.positive_document()
                if mode == "implicit":
                    document["scenario"] = scenario.relative_to(REPO_ROOT).as_posix()
                observed.write_bytes(self.render.canonical_bytes(document) if mode != "malformed" else b"{")
                expected.write_bytes(self.render.canonical_bytes(document))
                scenario.write_bytes(b"{}")
                args = ["--observed", str(observed)]
                report = observed
                if mode == "expected":
                    args += ["--expected", str(expected)]
                    report = expected
                elif mode in ("scenario", "scenario-relative"):
                    value = str(scenario) if mode == "scenario" else scenario.relative_to(REPO_ROOT).as_posix()
                    args += ["--scenario", value]
                    report = scenario
                elif mode == "implicit":
                    report = scenario
                elif mode == "relative":
                    (root / "sub").mkdir()
                    report = root / "sub" / ".." / observed.name
                elif mode == "hardlink":
                    report = root / "alias.json"
                    try:
                        os.link(observed, report)
                    except OSError as error:
                        if error.errno in (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP) or getattr(error, "winerror", None) in (1, 50):
                            self.skipTest(f"hardlinks unsupported: {error}")
                        raise
                snapshots = {path: path.read_bytes() for path in root.iterdir() if path.is_file()}
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    result = self.diff.main(args + ["--report", str(report)])
                self.assertEqual({path: path.read_bytes() for path in snapshots}, snapshots)
                self.assertEqual(result, 1)
                self.assertIn("report must not overwrite", stdout.getvalue())
                self.assertIn("findings=0 verdict=FAIL", stdout.getvalue())

    def test_cli_report_stat_failure_does_not_write(self):
        import contextlib
        import io
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            observed = Path(directory) / "observed.json"
            report = Path(directory) / "report.json"
            observed.write_bytes(self.render.canonical_bytes(self.positive_document()))
            report.write_bytes(b"old")
            before = observed.read_bytes()
            with patch.object(Path, "samefile", side_effect=PermissionError("denied")), contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = self.diff.main(["--observed", str(observed), "--report", str(report)])
            self.assertEqual(result, 1)
            self.assertIn("cannot compare report and observed file", stdout.getvalue())
            self.assertEqual(observed.read_bytes(), before)
            self.assertEqual(report.read_bytes(), b"old")

    def test_cli_distinct_error_report_still_written(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as directory:
            observed = Path(directory) / "observed.json"
            report = Path(directory) / "report.json"
            observed.write_bytes(b"{")
            report.write_bytes(b"stale")
            with contextlib.redirect_stdout(io.StringIO()):
                result = self.diff.main(["--observed", str(observed), "--report", str(report)])
            self.assertEqual(result, 1)
            self.assertEqual(observed.read_bytes(), b"{")
            self.assertEqual(json.loads(report.read_bytes())["verdict"], "FAIL")

    def defect_document(self) -> dict:
        with open(DEFECT_RENDER, "r", encoding="utf-8") as stream:
            return json.load(stream)

    @staticmethod
    def codes(findings: list[dict]) -> set[str]:
        return {finding["code"] for finding in findings}

    def test_analysis_reuses_source_order_without_changing_findings(self) -> None:
        from unittest.mock import patch

        diff = self.diff
        documents = [
            self.positive_document(),
            self.render.render_document(THREE_CARDS, "empty"),
            self.defect_document(),
        ]
        for document in documents + documents[:1]:
            with self.subTest(scenario=document["scenario_id"], state=document["state"]):
                # Independent per-pass reference, matching the old analyzer.
                widgets = diff._widget_map(document)
                scenario = diff._load_scenario_document(diff._scenario_path(document, None))
                visibility = {}
                with patch.object(diff, "_source_key", wraps=diff._source_key) as key:
                    expected = diff._reference_findings(document, widgets)
                    expected.extend(diff._containment_findings(document, widgets, visibility))
                    expected.extend(diff._overlap_findings(document, widgets, visibility))
                    expected.extend(diff._state_findings(document, widgets, scenario))
                    expected = sorted(expected, key=diff._finding_sort_key)
                    old_calls = key.call_count

                original = copy.deepcopy(document)
                with patch.object(diff, "_source_key", wraps=diff._source_key) as key:
                    actual = diff.analyze_document(document)
                    new_calls = key.call_count
                self.assertEqual(expected, actual)
                self.assertEqual(old_calls - 2 * len(widgets), new_calls)
                self.assertEqual(original, document)

    def test_shared_source_order_preserves_helper_results(self) -> None:
        diff = self.diff
        document = self.defect_document()
        widgets = diff._widget_map(document)
        # Reverse insertion order; sorting still uses the original full key.
        widgets = dict(reversed(list(widgets.items())))
        order = sorted(widgets.values(), key=diff._source_key)
        self.assertEqual(
            diff._reference_findings(document, widgets),
            diff._reference_findings(document, widgets, ordered_widgets=order),
        )
        old_visibility = {}
        new_visibility = {}
        self.assertEqual(
            diff._containment_findings(document, widgets, old_visibility),
            diff._containment_findings(
                document, widgets, new_visibility, ordered_widgets=order
            ),
        )
        self.assertEqual(old_visibility, new_visibility)

    def test_analysis_caches_displayed_paths_within_one_sort_only(self) -> None:
        from unittest.mock import patch

        diff = self.diff
        document = self.positive_document()
        distinct_paths = {
            widget["source"]["path"] for widget in document["widgets"]
        }
        self.assertEqual(3, len(distinct_paths))
        # The overlap pass has its own unchanged sort; isolate the shared order
        # computed by analyze_document.
        with patch.object(diff, "_display_path", wraps=diff._display_path) as display:
            with patch.object(diff, "_overlap_findings", return_value=[]):
                diff.analyze_document(document, THREE_CARDS)
                diff.analyze_document(document, THREE_CARDS)
        self.assertEqual(2 * len(distinct_paths), display.call_count)
        displayed = [call.args[0] for call in display.call_args_list]
        count = len(distinct_paths)
        self.assertEqual(sorted(distinct_paths), sorted(displayed[:count]))
        self.assertEqual(sorted(distinct_paths), sorted(displayed[count:]))
        self.assertTrue(all(type(path) is str for path in displayed))

    def test_source_key_optional_resolver_caches_nothing_and_falls_back(self) -> None:
        from unittest.mock import patch

        diff = self.diff
        widget = copy.deepcopy(self.positive_document()["widgets"][0])
        path = widget["source"]["path"]
        resolved: list[str] = []

        def resolver(value: str) -> str:
            resolved.append(value)
            return f"resolved:{value}"

        source_tail = (
            widget["source"]["line"],
            widget["source"]["column"],
            widget["id"],
        )
        with patch.object(
            diff,
            "_display_path",
            side_effect=lambda value: f"fallback:{value}",
        ) as display:
            self.assertEqual(
                (f"resolved:{path}", *source_tail),
                diff._source_key(widget, resolver=resolver),
            )
            self.assertEqual(
                (f"resolved:{path}", *source_tail),
                diff._source_key(widget, resolver=resolver),
            )
            self.assertEqual([path, path], resolved)
            self.assertEqual(0, display.call_count)

            path_widget = copy.deepcopy(widget)
            path_widget["source"]["path"] = Path(path)
            self.assertEqual(
                (f"fallback:{path_widget['source']['path']}", *source_tail),
                diff._source_key(path_widget, resolver=resolver),
            )
            self.assertEqual([path, path], resolved)
            self.assertEqual(1, display.call_count)

            class StrPath(str):
                pass

            subclass_widget = copy.deepcopy(widget)
            subclass_widget["source"]["path"] = StrPath(path)
            self.assertEqual(
                (f"fallback:{subclass_widget['source']['path']}", *source_tail),
                diff._source_key(subclass_widget, resolver=resolver),
            )
            self.assertEqual([path, path], resolved)
            self.assertEqual(2, display.call_count)

            self.assertEqual(
                (f"fallback:{path}", *source_tail),
                diff._source_key(widget),
            )
            self.assertEqual(3, display.call_count)

    def test_analysis_path_cache_preserves_findings_and_validation_errors(self) -> None:
        from unittest.mock import patch

        diff = self.diff
        document = self.defect_document()
        original = copy.deepcopy(document)
        baseline = diff.analyze_document(copy.deepcopy(document), DEFECT_SCENARIO)
        with patch.object(diff, "_display_path", wraps=diff._display_path):
            actual = diff.analyze_document(document, DEFECT_SCENARIO)
        self.assertEqual(baseline, actual)
        self.assertEqual(EXPECTED_SC009_CODES, self.codes(actual))
        self.assertEqual(original, document)

        invalid = copy.deepcopy(original)
        invalid.pop("widgets")
        with patch.object(diff, "_display_path", wraps=diff._display_path) as display:
            with self.assertRaises(self.diff.DiffError) as raised:
                diff.analyze_document(invalid, DEFECT_SCENARIO)
        self.assertEqual("DIFF-INPUT-INVALID", raised.exception.code)
        self.assertIn("observed render is invalid", raised.exception.message)
        self.assertEqual(0, display.call_count)

    def test_state_findings_preserves_order_and_fallback(self) -> None:
        diff = self.diff
        for unknown_state in (False, True):
            with self.subTest(unknown_state=unknown_state):
                document = self.positive_document()
                scenario = self.render.scenario.load_scenario(THREE_CARDS)
                target_name = None
                if unknown_state:
                    document["state"] = "Unknown"
                else:
                    selected = next(
                        state
                        for state in scenario["states"]
                        if state["name"] == document["state"]
                    )
                    target_name = selected["bindings"][0]["widget"]
                    selected["bindings"].append(
                        {
                            "widget": "SyntheticAbsentControl",
                            "property": "text",
                            "value": "unused",
                        }
                    )
                widgets = diff._widget_map(document)
                if target_name is None:
                    target_name = next(iter(widgets.values()))["name"]
                duplicate = copy.deepcopy(
                    next(
                        widget
                        for widget in widgets.values()
                        if widget["name"] == target_name
                    )
                )
                duplicate["id"] = f"{duplicate['id']}-duplicate"
                duplicate["source"]["line"] += 1
                duplicate["state"] = []
                widgets[duplicate["id"]] = duplicate
                reversed_widgets = dict(reversed(list(widgets.items())))
                ordered_widgets = sorted(widgets.values(), key=diff._source_key)
                original_document = copy.deepcopy(document)
                original_scenario = copy.deepcopy(scenario)
                original_widgets = copy.deepcopy(widgets)

                expected = diff._state_findings(document, widgets, scenario)
                self.assertEqual(
                    expected,
                    diff._state_findings(document, reversed_widgets, scenario),
                )
                self.assertEqual(
                    expected,
                    diff._state_findings(
                        document,
                        reversed_widgets,
                        scenario,
                        ordered_widgets=ordered_widgets,
                    ),
                )
                self.assertEqual(original_document, document)
                self.assertEqual(original_scenario, scenario)
                self.assertEqual(original_widgets, widgets)

    def test_equal_widgets_skip_property_walk(self) -> None:
        from unittest.mock import patch

        expected = self.positive_document()
        observed = copy.deepcopy(expected)
        observed["widgets"].reverse()
        for widget in observed["widgets"]:
            widget["attributes"].reverse()
            widget["state"].reverse()
        with patch.object(self.diff, "_property_changes", side_effect=AssertionError("equal widget walked")):
            self.assertEqual([], self.diff.compare_documents(expected, observed))

    def test_changed_widget_keeps_nested_paths_and_exact_order(self) -> None:
        expected = self.positive_document()
        observed = copy.deepcopy(expected)
        e = find_widget(expected, "HeaderTitle")
        o = find_widget(observed, "HeaderTitle")
        e["state"].extend([{"name": "probe", "value": {"gone": 1, "same": [1, 2], "payload": {"k": 1}}}])
        o["state"].extend([{"name": "probe", "value": {"same": [1, 2], "new": "z", "payload": [1, 2]}}])
        findings = self.diff.compare_documents(expected, observed)
        observed_changes = [(item["property"], item["expected"], item["observed"]) for item in findings]
        missing = self.diff.MISSING_VALUE
        self.assertEqual([
            ("state.probe.gone", 1, missing), ("state.probe.new", missing, "z"),
            ("state.probe.payload", {"k": 1}, [1, 2]),
        ], observed_changes)

    def test_deep_finite_state_equal_and_changed(self) -> None:
        from unittest.mock import patch

        def deep(leaf):
            for _ in range(32):
                leaf = {"n": leaf}
            return leaf

        expected = self.positive_document()
        find_widget(expected, "HeaderTitle")["state"].append({"name": "probe", "value": deep(1)})
        observed = copy.deepcopy(expected)
        with patch.object(self.diff, "_property_changes", side_effect=AssertionError("equal widget walked")):
            self.assertEqual([], self.diff.compare_documents(expected, observed))
        find_widget(observed, "HeaderTitle")["state"][-1]["value"] = deep(2)
        findings = self.diff.compare_documents(expected, observed)
        self.assertEqual([("state.probe" + ".n" * 32, 1, 2)], [
            (item["property"], item["expected"], item["observed"]) for item in findings
        ])

    def test_reordered_list_is_not_skipped(self) -> None:
        expected = self.positive_document()
        observed = copy.deepcopy(expected)
        find_widget(expected, "HeaderTitle")["state"].append({"name": "probe", "value": [1, 2]})
        find_widget(observed, "HeaderTitle")["state"].append({"name": "probe", "value": [2, 1]})
        findings = self.diff.compare_documents(expected, observed)
        self.assertEqual([("state.probe", [1, 2], [2, 1])], [
            (item["property"], item["expected"], item["observed"]) for item in findings
        ])

    def _assert_speculative_equality_fallback(self, expected, observed) -> None:
        from unittest.mock import patch

        expected_findings = self.diff.compare_documents(expected, observed)
        state = [True]
        comparable = self.diff._comparable_widget

        class RaiseOnceOnEquality(dict):
            def __eq__(self, other):
                if state[0]:
                    state[0] = False
                    raise RecursionError("synthetic equality exception")
                return dict.__eq__(self, other)

        before_expected, before_observed = copy.deepcopy(expected), copy.deepcopy(observed)
        with patch.object(self.diff, "_comparable_widget", side_effect=lambda w: RaiseOnceOnEquality(comparable(w))):
            findings = self.diff.compare_documents(expected, observed)
        self.assertFalse(state[0])
        self.assertEqual(expected_findings, findings)
        self.assertEqual(before_expected, expected)
        self.assertEqual(before_observed, observed)

    def test_speculative_equality_exception_unchanged(self) -> None:
        expected = self.positive_document()
        expected["widgets"][0]["state"].append({"name": "probe", "value": {"nested": [1, 2, 3]}})
        observed = copy.deepcopy(expected)
        self.assertEqual([], self.diff.compare_documents(expected, observed))
        self._assert_speculative_equality_fallback(expected, observed)

    def test_speculative_equality_exception_changed(self) -> None:
        expected = self.positive_document()
        expected["widgets"][0]["state"].append({"name": "probe", "value": {"nested": [1, 2, 3]}})
        observed = copy.deepcopy(expected)
        observed["widgets"][0]["state"][-1]["value"] = {"nested": [1, 2, 4]}
        findings = self.diff.compare_documents(expected, observed)
        self.assertEqual([("state.probe.nested", [1, 2, 3], [1, 2, 4])], [
            (item["property"], item["expected"], item["observed"]) for item in findings
        ])
        self._assert_speculative_equality_fallback(expected, observed)

    def test_original_property_walk_exception_propagates(self) -> None:
        from unittest.mock import patch

        expected = self.positive_document()
        observed = copy.deepcopy(expected)
        changed = observed["widgets"][0]["geometry"]
        changed["visible"] = not changed["visible"]
        with patch.object(self.diff, "_property_changes", side_effect=RecursionError("original helper")):
            with self.assertRaisesRegex(RecursionError, "original helper"):
                self.diff.compare_documents(expected, observed)

    def test_property_findings_resolve_each_changed_widget_source_once(self) -> None:
        from unittest.mock import patch

        populated = self.positive_document()
        empty = self.render.render_document(THREE_CARDS, "empty")
        for expected, observed in ((populated, empty), (empty, populated)):
            with self.subTest(state=observed["state"]):
                with patch.object(self.diff, "_source", wraps=self.diff._source) as source:
                    findings = self.diff.compare_documents(expected, observed)
                properties = [f for f in findings if f["code"] == "DIFF-PROPERTY-CHANGED"]
                ids = {f["widget_id"] for f in properties}
                self.assertEqual(15, len(properties))
                self.assertEqual(8, len(ids))
                self.assertEqual(21, len(findings))
                self.assertEqual(14, source.call_count)
                for widget_id in ids:
                    widget = widget_by_id(observed, widget_id)
                    self.assertEqual(1, sum(call.args[0]["id"] == widget_id for call in source.call_args_list))
                    self.assertTrue(all(f["source"] == self.diff._source(widget) for f in properties if f["widget_id"] == widget_id))
                self.assertEqual([], self.diff.compare_documents(expected, expected))
        with patch.object(self.diff, "_source", side_effect=AssertionError("unexpected source lookup")):
            self.assertEqual([], self.diff.compare_documents(populated, copy.deepcopy(populated)))

    def test_no_property_findings_skip_source_even_when_equality_shortcut_falls_back(self) -> None:
        from unittest.mock import patch

        expected = self.positive_document()
        observed = copy.deepcopy(expected)
        self._assert_speculative_equality_fallback(expected, observed)
        comparable = self.diff._comparable_widget

        class Fallback(dict):
            def __eq__(self, other):
                raise RecursionError("synthetic equality exception")

        with patch.object(self.diff, "_comparable_widget", side_effect=lambda w: Fallback(comparable(w))):
            with patch.object(self.diff, "_source", side_effect=AssertionError("unexpected source lookup")):
                self.assertEqual([], self.diff.compare_documents(expected, observed))

    def test_existing_state_targets_do_not_compute_fallback(self) -> None:
        from unittest.mock import patch

        for document, path in (
            (self.positive_document(), THREE_CARDS),
            (self.render.render_document(THREE_CARDS, "empty"), THREE_CARDS),
            (self.defect_document(), DEFECT_SCENARIO),
        ):
            with self.subTest(state=document["state"]):
                with patch.object(self.diff, "_fallback_widget", side_effect=AssertionError("unused fallback")):
                    findings = self.diff.analyze_document(document, path)
                expected_codes = {"populated": set(), "empty": {"DIFF-OVERLAP"}, "defective": EXPECTED_SC009_CODES}[document["state"]]
                self.assertEqual(expected_codes, self.codes(findings))

    def test_absent_state_target_preserves_fallback_attribution(self) -> None:
        from unittest.mock import patch

        document = self.positive_document()
        widgets = self.diff._widget_map(document)
        scenario = self.render.scenario.load_scenario(THREE_CARDS)
        selected = next(s for s in scenario["states"] if s["name"] == document["state"])
        selected["bindings"][0]["widget"] = "SyntheticAbsentControl"
        fallback = self.diff._fallback_widget(widgets)
        with patch.object(self.diff, "_fallback_widget", wraps=self.diff._fallback_widget) as resolve:
            findings = self.diff._state_findings(document, widgets, scenario)
        resolve.assert_called_once_with(widgets)
        self.assertEqual([{
            "code": "DIFF-STATE-MISSING",
            "evidence": "offline",
            "expected": "Available Cards",
            "observed": {"missing_widget": "SyntheticAbsentControl"},
            "property": "state.bindings.text",
            "scenario": "three-cards",
            "source": self.diff._source(fallback),
            "widget_id": fallback["id"],
        }], findings)

    def test_unknown_selected_state_preserves_fallback(self) -> None:
        from unittest.mock import patch

        document = self.positive_document()
        document["state"] = "Unknown"
        widgets = self.diff._widget_map(document)
        scenario = self.render.scenario.load_scenario(THREE_CARDS)
        fallback = self.diff._fallback_widget(widgets)
        with patch.object(self.diff, "_fallback_widget", wraps=self.diff._fallback_widget) as resolve:
            findings = self.diff._state_findings(document, widgets, scenario)
        resolve.assert_called_once_with(widgets)
        self.assertEqual([{
            "code": "DIFF-STATE-MISSING",
            "evidence": "offline",
            "expected": {"declared": ["empty", "populated"]},
            "observed": "Unknown",
            "property": "state",
            "scenario": "three-cards",
            "source": self.diff._source(fallback),
            "widget_id": fallback["id"],
        }], findings)

    def test_sc009_negative_fixture_has_exactly_four_expected_findings(self) -> None:
        findings = self.diff.analyze_document(self.defect_document(), DEFECT_SCENARIO)
        self.assertEqual(4, len(findings))
        self.assertEqual(EXPECTED_SC009_CODES, self.codes(findings))

    def test_three_cards_control_has_zero_findings(self) -> None:
        findings = self.diff.analyze_document(self.positive_document(), THREE_CARDS)
        self.assertEqual([], findings)

    def test_each_sc009_finding_is_actionable_and_repo_relative(self) -> None:
        findings = self.diff.analyze_document(self.defect_document(), DEFECT_SCENARIO)
        required = {"scenario", "widget_id", "property", "expected", "observed", "source"}
        for finding in findings:
            with self.subTest(code=finding["code"]):
                self.assertTrue(required.issubset(finding))
                self.assertEqual("defect-overlays", finding["scenario"])
                self.assertTrue(finding["widget_id"].startswith("widget-"))
                self.assertRegex(finding["source"], r"^[^:]+\.layout:\d+:\d+$")
                source_path = finding["source"].rsplit(":", 2)[0]
                self.assertFalse(Path(source_path).is_absolute())
                self.assertNotIn("\\", source_path)

    def test_structural_diff_matches_widgets_by_id_not_list_position(self) -> None:
        expected = self.positive_document()
        observed = copy.deepcopy(expected)
        observed["widgets"].reverse()
        self.assertEqual([], self.diff.compare_documents(expected, observed))

    def test_structural_diff_reports_added_removed_and_changed_property(self) -> None:
        expected = self.positive_document()
        observed = copy.deepcopy(expected)
        removed = observed["widgets"].pop()
        added = copy.deepcopy(observed["widgets"][0])
        added["id"] = "widget-" + ("e" * 64)
        added["name"] = "AddedWidget"
        added.pop("parent_id", None)
        added["children"] = []
        observed["widgets"].append(added)
        changed = find_widget(observed, "HeaderTitle")
        changed["geometry"]["visible"] = not changed["geometry"]["visible"]

        findings = self.diff.compare_documents(expected, observed)
        codes = self.codes(findings)
        self.assertEqual(
            {"DIFF-WIDGET-ADDED", "DIFF-WIDGET-REMOVED", "DIFF-PROPERTY-CHANGED"},
            codes,
        )
        changed_findings = [
            finding for finding in findings
            if finding["code"] == "DIFF-PROPERTY-CHANGED"
        ]
        self.assertEqual(["geometry.visible"], [finding["property"] for finding in changed_findings])
        self.assertEqual(removed["id"], next(
            finding["widget_id"] for finding in findings
            if finding["code"] == "DIFF-WIDGET-REMOVED"
        ))

    def test_structural_comparison_refuses_two_different_viewports(self) -> None:
        # Geometry resolves against the viewport, so comparing two renders taken
        # at different ones reported 86 property changes on this very fixture,
        # all of them resolution arithmetic. Failing closed is the point.
        expected = self.positive_document()
        observed = self.render.render_document(THREE_CARDS, "populated", viewport=(3440, 1440))

        with self.assertRaises(self.diff.DiffError) as raised:
            self.diff.compare_documents(expected, observed)
        self.assertEqual("DIFF-VIEWPORT-MISMATCH", raised.exception.code)
        self.assertIn("1920x1080", str(raised.exception))
        self.assertIn("3440x1440", str(raised.exception))

    def test_structural_comparison_accepts_two_equal_viewports(self) -> None:
        expected = self.positive_document()
        observed = self.render.render_document(THREE_CARDS, "populated")
        self.assertEqual([], self.diff.compare_documents(expected, observed))

    def test_overlays_still_accept_a_viewport_the_scenario_does_not_declare(self) -> None:
        # The guard must not be wider than the defect: composing one scenario at
        # two resolutions is what SC-005 requires, and an overflow that appears
        # only at 3440x1440 is a real responsive defect, not an artefact.
        observed = self.render.render_document(THREE_CARDS, "populated", viewport=(3440, 1440))
        self.assertNotEqual(observed["viewport"], self.positive_document()["viewport"])
        findings = self.diff.analyze_document(observed, THREE_CARDS)
        self.assertEqual({"DIFF-OVERFLOW"}, self.codes(findings))

    def test_same_report_has_identical_canonical_bytes(self) -> None:
        document = self.defect_document()
        first = self.diff.build_report(document, scenario_path=DEFECT_SCENARIO)
        second = self.diff.build_report(copy.deepcopy(document), scenario_path=DEFECT_SCENARIO)
        self.assertEqual(self.diff.canonical_bytes(first), self.diff.canonical_bytes(second))

    def test_reference_missing_detector_red_and_green(self) -> None:
        green = self.positive_document()
        self.assertNotIn("DIFF-REFERENCE-MISSING", self.codes(
            self.diff.analyze_document(green, THREE_CARDS)
        ))
        red = copy.deepcopy(green)
        red["widgets"][0]["children"].append("widget-" + ("f" * 64))
        self.assertIn("DIFF-REFERENCE-MISSING", self.codes(
            self.diff.analyze_document(red, THREE_CARDS)
        ))

    def test_clipping_detector_red_and_green(self) -> None:
        green = self.positive_document()
        self.assertNotIn("DIFF-CLIPPING", self.codes(
            self.diff.analyze_document(green, THREE_CARDS)
        ))
        red = copy.deepcopy(green)
        child = find_widget(red, "CardTitle")
        parent = widget_by_id(red, child["parent_id"])
        parent["geometry"]["clip_children"] = True
        child["geometry"]["position"]["x"] = parent["geometry"]["size"]["width"] + 1.0
        codes = self.codes(self.diff.analyze_document(red, THREE_CARDS))
        self.assertIn("DIFF-CLIPPING", codes)
        self.assertNotIn("DIFF-OVERFLOW", codes)

    def _overlap_widgets(self, count: int, spacing: float = 15.0) -> dict:
        template = self.positive_document()["widgets"][0]
        widgets = {}
        for i in range(count):
            widget = copy.deepcopy(template)
            widget["id"] = f"synthetic-{i:04d}"
            widget["source"]["line"] = i + 1
            widget.pop("parent_id", None)
            geometry = widget["geometry"]
            geometry["position"] = {"x": i * spacing, "y": 0.0}
            geometry["size"] = {"width": 20.0, "height": 20.0}
            geometry["status"] = "resolved"
            geometry["visible"] = True
            widgets[widget["id"]] = widget
        return widgets

    def _assert_overlap_parity(self, widgets: dict) -> list:
        from unittest.mock import patch
        document = {"scenario_id": "synthetic"}
        with patch.object(self.diff, "_OVERLAP_WIDE_GROUP_THRESHOLD", len(widgets) + 1):
            expected = self.diff._overlap_findings(document, widgets, {})
        observed = self.diff._overlap_findings(document, widgets, {})
        self.assertEqual(json.dumps(expected, ensure_ascii=False),
                         json.dumps(observed, ensure_ascii=False))
        return observed

    def test_wide_overlap_exact_pairs_and_threshold(self) -> None:
        from unittest.mock import patch
        for count in (32, 63, 64, 128, 256):
            for spacing in (20.0, 15.0):
                with self.subTest(count=count, spacing=spacing):
                    widgets = self._overlap_widgets(count, spacing)
                    finding = self._assert_overlap_parity(widgets)
                    self.assertEqual(count - 1 if spacing < 20.0 else 0, len(finding))
                    with patch.object(self.diff, "_wide_overlap_findings",
                                      wraps=self.diff._wide_overlap_findings) as helper:
                        self.diff._overlap_findings({"scenario_id": "synthetic"}, widgets, {})
                    self.assertEqual(1 if count >= 64 else 0, helper.call_count)

    def test_wide_overlap_mixed_groups_filtered_and_signed_zero(self) -> None:
        widgets = self._overlap_widgets(136)
        # Keep a wide group after filtering and a separate small sibling group.
        parent = copy.deepcopy(widgets["synthetic-0000"])
        parent["id"] = "parent"
        parent["geometry"]["position"]["x"] = -1000.0
        widgets["parent"] = parent
        for i in range(125, 136):
            widgets[f"synthetic-{i:04d}"]["parent_id"] = "parent"
        widgets["synthetic-0004"]["geometry"]["visible"] = False
        widgets["synthetic-0005"]["geometry"]["size"]["width"] = 0.0
        widgets["synthetic-0006"]["geometry"]["status"] = "unresolved"
        widgets["synthetic-0000"]["geometry"]["position"]["y"] = -0.0
        widgets["synthetic-0001"]["geometry"]["position"]["y"] = 0
        widgets["synthetic-0000"]["geometry"]["position"]["x"] = 15
        self.assertGreater(len(self._assert_overlap_parity(widgets)), 0)

    def test_wide_overlap_horizontal_rejection_preserves_nonfinite_pairs(self) -> None:
        # The plain-number path admits NaN and infinity. Keep the existing
        # ordered min/max behavior, not a symmetric finite interval shortcut.
        for value in (float("nan"), float("inf"), -float("inf"), -0.0, 0):
            for axis, field in (("x", "width"), ("y", "height")):
                with self.subTest(value=value, field=field):
                    widgets = self._overlap_widgets(65)
                    first = widgets["synthetic-0000"]
                    first["geometry"]["size"][field] = value
                    first["geometry"]["position"][axis] = -0.0
                    self._assert_overlap_parity(widgets)

    def test_wide_overlap_vertical_disjoint_and_callback_order(self) -> None:
        from unittest.mock import patch
        widgets = self._overlap_widgets(64)
        for i, widget in enumerate(widgets.values()):
            widget["geometry"]["position"]["x"] = 0.0
            widget["geometry"]["position"]["y"] = i * 30.0
        self.assertEqual([], self._assert_overlap_parity(widgets))
        for i, widget in enumerate(widgets.values()):
            widget["geometry"]["position"]["y"] = i * 15.0
        calls = []
        original = self.diff._finding

        def record(*args, **kwargs):
            calls.append((args[2]["id"], args[5]["sibling_widget_id"]))
            if len(calls) == 5:
                raise RuntimeError("fixture callback")
            return original(*args, **kwargs)

        with patch.object(self.diff, "_finding", side_effect=record):
            with patch.object(self.diff, "_OVERLAP_WIDE_GROUP_THRESHOLD", 65):
                with self.assertRaisesRegex(RuntimeError, "fixture callback"):
                    self.diff._overlap_findings({"scenario_id": "synthetic"}, widgets, {})
            expected = calls[:]
            calls.clear()
            with self.assertRaisesRegex(RuntimeError, "fixture callback"):
                self.diff._overlap_findings({"scenario_id": "synthetic"}, widgets, {})
            self.assertEqual(expected, calls)

    def test_wide_overlap_nonplain_number_uses_original(self) -> None:
        from unittest.mock import patch
        class Scalar(float):
            pass
        class EqualPlainType(type):
            def __eq__(cls, other):
                return other is int or other is float
            __hash__ = type.__hash__
        class EqualScalar(float, metaclass=EqualPlainType):
            pass
        self.assertIn(EqualScalar, (int, float))
        for scalar in (Scalar, EqualScalar):
            with self.subTest(scalar=scalar.__name__):
                widgets = self._overlap_widgets(64)
                widgets["synthetic-0000"]["geometry"]["position"]["x"] = scalar(0.0)
                self._assert_overlap_parity(widgets)
                with patch.object(self.diff, "_intersection", wraps=self.diff._intersection) as original:
                    self.diff._overlap_findings({"scenario_id": "synthetic"}, widgets, {})
                self.assertEqual(64 * 63 // 2, original.call_count)

    def test_wide_overlap_arithmetic_error_replays_pairwise_path(self) -> None:
        from unittest.mock import patch
        widgets = self._overlap_widgets(64)
        # A Python int too large for mixed float arithmetic, without allocating a large tree.
        widgets["synthetic-0002"]["geometry"]["position"]["x"] = 10 ** 400
        document = {"scenario_id": "synthetic"}
        with patch.object(self.diff, "_OVERLAP_WIDE_GROUP_THRESHOLD", 65):
            with self.assertRaises(OverflowError) as baseline:
                self.diff._overlap_findings(document, widgets, {})
        with patch.object(self.diff, "_intersection", wraps=self.diff._intersection) as original:
            with self.assertRaises(OverflowError) as candidate:
                self.diff._overlap_findings(document, widgets, {})
        self.assertEqual(str(baseline.exception), str(candidate.exception))
        self.assertGreater(original.call_count, 0)

    def test_overlap_detector_red_and_green(self) -> None:
        green = self.positive_document()
        self.assertNotIn("DIFF-OVERLAP", self.codes(
            self.diff.analyze_document(green, THREE_CARDS)
        ))
        red = copy.deepcopy(green)
        first = find_widget(red, "HeaderTitle")
        second = find_widget(red, "InventoryTab")
        second["geometry"]["position"] = copy.deepcopy(first["geometry"]["position"])
        second["geometry"]["size"] = copy.deepcopy(first["geometry"]["size"])
        self.assertIn("DIFF-OVERLAP", self.codes(
            self.diff.analyze_document(red, THREE_CARDS)
        ))

    def test_overflow_detector_red_and_green(self) -> None:
        green = self.positive_document()
        self.assertNotIn("DIFF-OVERFLOW", self.codes(
            self.diff.analyze_document(green, THREE_CARDS)
        ))
        red = copy.deepcopy(green)
        child = find_widget(red, "CardTitle")
        parent = widget_by_id(red, child["parent_id"])
        parent["geometry"]["clip_children"] = False
        child["geometry"]["position"]["x"] = parent["geometry"]["size"]["width"] + 1.0
        codes = self.codes(self.diff.analyze_document(red, THREE_CARDS))
        self.assertIn("DIFF-OVERFLOW", codes)
        self.assertNotIn("DIFF-CLIPPING", codes)

    def test_state_missing_detector_red_and_green(self) -> None:
        green = self.positive_document()
        self.assertNotIn("DIFF-STATE-MISSING", self.codes(
            self.diff.analyze_document(green, THREE_CARDS)
        ))
        red = copy.deepcopy(green)
        target = find_widget(red, "CheckoutButton")
        target["state"] = [entry for entry in target["state"] if entry["name"] != "enabled"]
        self.assertIn("DIFF-STATE-MISSING", self.codes(
            self.diff.analyze_document(red, THREE_CARDS)
        ))

    def test_cli_writes_negative_report_and_returns_one(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "diff.json"
            result = subprocess.run(
                [
                    sys.executable,
                    str(MODULE_DIR / "diff.py"),
                    "--observed",
                    str(DEFECT_RENDER),
                    "--scenario",
                    str(DEFECT_SCENARIO),
                    "--report",
                    str(report_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(1, result.returncode, result.stdout + result.stderr)
            self.assertIn("verdict=FAIL", result.stdout)
            with open(report_path, "r", encoding="utf-8") as stream:
                report = json.load(stream)
            self.assertEqual(4, report["stats"]["finding_count"])
            self.assertEqual("FAIL", report["verdict"])

    def test_cli_writes_positive_report_and_returns_zero(self) -> None:
        document = self.positive_document()
        with tempfile.TemporaryDirectory() as directory:
            observed_path = Path(directory) / "observed.json"
            report_path = Path(directory) / "diff.json"
            with open(observed_path, "wb") as stream:
                stream.write(self.render.canonical_bytes(document))
            result = subprocess.run(
                [
                    sys.executable,
                    str(MODULE_DIR / "diff.py"),
                    "--observed",
                    str(observed_path),
                    "--scenario",
                    str(THREE_CARDS),
                    "--report",
                    str(report_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn("verdict=PASS", result.stdout)
            with open(report_path, "r", encoding="utf-8") as stream:
                report = json.load(stream)
            self.assertEqual([], report["findings"])
            self.assertEqual("PASS", report["verdict"])



class PropertyWalkParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.diff = load_module("dayz_ui_lab_property_walk_parity", MODULE_DIR / "diff.py")

    def reference(self, expected, observed, prefix=""):
        changes = []
        if isinstance(expected, dict) and isinstance(observed, dict):
            for key in sorted(set(expected) | set(observed)):
                path = f"{prefix}.{key}" if prefix else key
                if key not in expected:
                    changes.append((path, self.diff.MISSING_VALUE, observed[key]))
                elif key not in observed:
                    changes.append((path, expected[key], self.diff.MISSING_VALUE))
                else:
                    changes.extend(self.reference(expected[key], observed[key], path))
        elif expected != observed:
            changes.append((prefix, expected, observed))
        return changes

    def assert_parity(self, expected, observed, prefix=""):
        actual = self.diff._property_changes(expected, observed, prefix)
        reference = self.reference(expected, observed, prefix)
        self.assertEqual(len(actual), len(reference))
        for got, want in zip(actual, reference):
            self.assertEqual(got[0], want[0])
            self.assertIs(got[1], want[1])
            self.assertIs(got[2], want[2])
        return actual

    def test_seeded_nested_values(self):
        import random
        rng = random.Random(0x5EED)
        keys = ["", "alpha", "a.b", "café", "日本", "x/y", "0"]
        values = [None, True, False, 0, 1, -7, 3.5, "text", [], {}, [1, None]]
        def node(depth):
            if depth >= 3 or rng.random() < .35:
                return rng.choice(values)
            return {rng.choice(keys): node(depth + 1) for _ in range(rng.randrange(5))}
        for seed in range(144):
            with self.subTest(case=seed):
                expected = node(0)
                observed = node(0)
                before = copy.deepcopy((expected, observed))
                self.assert_parity(expected, observed, rng.choice(["", "payload", "a.b"]))
                self.assertEqual((expected, observed), before)

    def test_reference_aliases_and_atomic_lists(self):
        shared = {"x": 1}; replacement = [1, {"inner": 2}]
        expected = {"a": shared, "d": [1, 2], "gone": replacement, "empty": {}}
        observed = {"a": shared, "d": [2, 1], "new": replacement, "empty": {}}
        changes = self.assert_parity(expected, observed, "root")
        self.assertEqual([x[0] for x in changes], ["root.d", "root.gone", "root.new"])
        self.assertIs(changes[-1][2], replacement)
        self.assertIs(changes[-1][1], self.diff.MISSING_VALUE)
        self.assert_parity({"k": {"missing": True}}, {})
        self.assert_parity({}, {"k": {"missing": True}})
        self.assert_parity({"a": {}}, {"a": {}})

    def test_subclasses_and_exception_order(self):
        class Boom(Exception):
            pass
        class Traced(dict):
            def __init__(self, value, trace, label, fail=None):
                super().__init__(value); self.trace = trace; self.label = label; self.fail = fail
            def record(self, operation):
                self.trace.append((self.label, operation))
                if self.fail == operation:
                    raise Boom(str(operation))
            def __iter__(self):
                self.record("iter"); return super().__iter__()
            def __contains__(self, key):
                self.record(("contains", key)); return super().__contains__(key)
            def __getitem__(self, key):
                self.record(("getitem", key)); return super().__getitem__(key)
            def __eq__(self, other):
                raise AssertionError("dict equality shortcut")
            def __ne__(self, other):
                raise AssertionError("dict inequality shortcut")
        def pair(trace, fail):
            a = Traced({"a": Traced({"b": 1}, trace, "ac"), "gone": 1}, trace, "a")
            b = Traced({"a": Traced({"b": 2}, trace, "bc", fail), "new": 2}, trace, "b")
            return a, b
        for fail in (None, "iter", ("contains", "b"), ("getitem", "b")):
            with self.subTest(fail=fail):
                ta, tb = [], []; a, b = pair(ta, fail); c, d = pair(tb, fail)
                if fail is None:
                    self.assertEqual(self.diff._property_changes(a,b), self.reference(c,d))
                else:
                    with self.assertRaises(Boom) as actual:
                        self.diff._property_changes(a,b)
                    with self.assertRaises(Boom) as reference:
                        self.reference(c,d)
                    self.assertEqual(actual.exception.args, reference.exception.args)
                self.assertEqual(ta, tb)
        class BadComparison:
            def __ne__(self, other):
                raise Boom("value-ne")
        for fn in (self.diff._property_changes, self.reference):
            with self.assertRaisesRegex(Boom, "value-ne"):
                fn({"leaf": BadComparison()}, {"leaf": 0})
            with self.assertRaises(TypeError):
                fn({1: 0, "x": 1}, {1: 2, "x": 3})

    def test_deep_recursion_contract(self):
        class Loop(dict):
            def __getitem__(self, key):
                return self
        for fn in (self.diff._property_changes, self.reference):
            with self.assertRaises(RecursionError):
                fn(Loop({"loop": 0}), Loop({"loop": 1}))
        limit = sys.getrecursionlimit()
        for depth in (160, min(400, limit // 2), max(1, limit - 80), limit + 20):
            with self.subTest(depth=depth):
                a, b = 0, 1
                for _ in range(depth):
                    a, b = {"k": a}, {"k": b}
                def outcome(fn):
                    try:
                        return ("ok", fn(a, b))
                    except RecursionError:
                        return ("recursion-error",)
                self.assertEqual(outcome(self.diff._property_changes), outcome(self.reference))


if __name__ == "__main__":
    unittest.main()
