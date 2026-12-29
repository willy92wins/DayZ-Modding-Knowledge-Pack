from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


TOOL_DIR = Path(__file__).parents[1]
MODULE_PATH = TOOL_DIR / "dayz_ui_lab" / "scenario.py"
SCHEMA_PATH = TOOL_DIR / "schemas" / "dayz-ui-scenario-v1.schema.json"
FIXTURE_DIR = TOOL_DIR / "fixtures" / "scenarios"
THREE_CARDS = FIXTURE_DIR / "three-cards" / "scenario.json"
SPEC = importlib.util.spec_from_file_location("dayz_ui_lab_scenario", MODULE_PATH)
assert SPEC is not None
assert SPEC.loader is not None
scenario = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = scenario
SPEC.loader.exec_module(scenario)


def flatten(nodes: list[dict[str, object]]) -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for node in nodes:
        result.append(node)
        result.extend(flatten(node["children"]))
    return result


def run_cli(fixture: str) -> tuple[int, dict[str, object]]:
    with tempfile.TemporaryDirectory() as temp_dir:
        report_path = Path(temp_dir) / "report.json"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = scenario.main(
                [
                    "--scenario",
                    str(FIXTURE_DIR / fixture / "scenario.json"),
                    "--viewport",
                    "1920x1080",
                    "--report",
                    str(report_path),
                ]
            )
        report = json.loads(report_path.read_text(encoding="utf-8"))
    return exit_code, report



class CollectionTokenCacheTests(unittest.TestCase):
    def test_collection_compose_reuses_tokens_fresh_trees(self):
        with mock.patch.object(scenario.parse, "tokenize", wraps=scenario.parse.tokenize) as tokenize:
            first = scenario.compose_scenario(THREE_CARDS, "populated")
            second = scenario.compose_scenario(THREE_CARDS, "populated")
        self.assertEqual(first, second)
        self.assertEqual(6, tokenize.call_count)
        with mock.patch.object(scenario.parse, "tokenize", wraps=scenario.parse.tokenize) as tokenize:
            scenario.compose_scenario(THREE_CARDS, "empty")
        self.assertEqual(2, tokenize.call_count)

    def test_single_slot_fresh_reads_and_nodes(self):
        fixture = THREE_CARDS.parent / "layouts" / "card.layout"
        content = fixture.read_text(encoding="utf-8-sig")
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            a, b = root / "a.layout", root / "b.layout"
            a.write_text(content, encoding="utf-8")
            b.write_text(content, encoding="utf-8")
            cache = scenario._TokenCache()
            def load(name):
                return scenario._parse_layout(name, root, (1920, 1080), token_cache=cache)[1][0]
            with mock.patch.object(scenario.parse, "tokenize", wraps=scenario.parse.tokenize) as tokenize:
                one, two = load("a.layout"), load("a.layout")
                self.assertIsNot(one.node, two.node)
                self.assertIsNot(one.node.attrs, two.node.attrs)
                self.assertIsNot(one.children, two.children)
                self.assertIsNot(one.runtime_state, two.runtime_state)
                self.assertIsNot(one.children[0].node, two.children[0].node)
                one.node.attrs["position"] = [999, 999]
                one.children[0].runtime_state["test"] = True
                self.assertNotEqual(one.node.attrs, two.node.attrs)
                self.assertEqual({}, two.children[0].runtime_state)
                load("b.layout")
                load("b.layout")
                load("a.layout")
                self.assertEqual(3, tokenize.call_count)
                a.write_text(content.replace("CardTitle", "ChangedTitle"), encoding="utf-8")
                changed = load("a.layout")
                self.assertIn("ChangedTitle", [n.node.name for n in scenario._walk([changed])])
                self.assertEqual(4, tokenize.call_count)
                a.unlink()
                with self.assertRaises(scenario.ScenarioError) as raised:
                    load("a.layout")
                self.assertEqual("SCENARIO-LAYOUT-MISSING", raised.exception.code)
                self.assertEqual(4, tokenize.call_count)

    def test_fresh_parser_diagnostics_on_shared_immutable_tokens(self):
        text = (THREE_CARDS.parent / "layouts" / "card.layout").read_text(encoding="utf-8-sig")
        tokens = tuple(scenario.parse.tokenize(text, "fixture"))
        one = scenario.parse._document_from_tokens(tokens, "fixture", 100, 200)
        two = scenario.parse._document_from_tokens(tokens, "fixture", 300, 400)
        self.assertEqual((100, 200), (one.canvas_width, one.canvas_height))
        self.assertEqual((300, 400), (two.canvas_width, two.canvas_height))
        one.diagnostics.append({"code": "synthetic"})
        self.assertNotIn({"code": "synthetic"}, two.diagnostics)
        self.assertIsNot(one.roots[0], two.roots[0])
        self.assertIsNot(one.roots[0].attrs, two.roots[0].attrs)

    def test_invalid_layout_diagnostics_match_uncached(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            item = root / "bad.layout"
            cache = scenario._TokenCache()
            for text in ('FrameWidgetClass root {', 'FrameWidgetClass root { text "unterminated'):
                item.write_text(text, encoding="utf-8")
                errors = []
                for cached in (None, cache, cache):
                    with self.assertRaises(scenario.ScenarioError) as raised:
                        scenario._parse_layout("bad.layout", root, (1920, 1080), token_cache=cached)
                    e = raised.exception
                    errors.append((e.code, e.message, e.source))
                self.assertEqual(errors[0], errors[1])
                self.assertEqual(errors[0], errors[2])

    def test_cached_parse_matches_plain_and_bom_decoding(self):
        fixture = THREE_CARDS.parent / "layouts" / "card.layout"
        plain = fixture.read_bytes()
        bom = b"\xef\xbb\xbf"
        if plain.startswith(bom):
            plain = plain[len(bom):]
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            item = root / "card.layout"
            cache = scenario._TokenCache()
            outputs = []
            for payload in (plain, bom + plain, plain):
                item.write_bytes(payload)
                uncached = scenario._parse_layout("card.layout", root, (1920, 1080))
                cached = scenario._parse_layout("card.layout", root, (1920, 1080), token_cache=cache)
                self.assertEqual(uncached, cached)
                outputs.append(cached)
                resolved = cached[0]
                source = scenario._display_path(resolved)
                text = resolved.read_text(encoding="utf-8-sig")
                self.assertFalse(text.startswith("\ufeff"))
                self.assertEqual(tuple(scenario.parse.tokenize(text, source)),
                                 cache.get((resolved, source, text)))
            self.assertEqual(outputs[0], outputs[1])
            self.assertEqual(outputs[1], outputs[2])

    def test_invalid_utf8_never_returns_populated_cache(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            item = root / "card.layout"
            raw = b"FrameWidgetClass root { }"
            item.write_bytes(raw)
            cache = scenario._TokenCache()
            _, roots = scenario._parse_layout("card.layout", root, (1920, 1080), token_cache=cache)
            self.assertTrue(roots)
            item.write_bytes(raw + b"\xff")
            details = []
            for cached in (None, scenario._TokenCache(), cache):
                with self.assertRaises(UnicodeDecodeError) as raised:
                    scenario._parse_layout("card.layout", root, (1920, 1080), token_cache=cached)
                err = raised.exception
                details.append((type(err), err.encoding, err.start, err.end, err.reason))
            self.assertEqual((UnicodeDecodeError, "utf-8", len(raw), len(raw) + 1,
                              "invalid start byte"), details[0])
            self.assertEqual(details[0], details[1])
            self.assertEqual(details[0], details[2])

    def test_cached_tokens_are_frozen_scalar_values(self):
        from dataclasses import FrozenInstanceError
        text = (THREE_CARDS.parent / "layouts" / "card.layout").read_text(encoding="utf-8-sig")
        tokens = tuple(scenario.parse.tokenize(text, "fixture"))
        self.assertTrue(tokens)
        self.assertTrue(scenario.parse.Token.__dataclass_params__.frozen)
        for token in tokens:
            self.assertIsInstance(token, scenario.parse.Token)
            self.assertIn(type(token.value), (int, float, str, type(None)))
        for field in ("kind", "value", "line", "column", "index"):
            with self.subTest(field=field):
                with self.assertRaises(FrozenInstanceError):
                    setattr(tokens[0], field, getattr(tokens[0], field))

    def test_same_text_different_source_never_hits(self):
        path = Path("toy")
        cache = scenario._TokenCache()
        tokens = tuple(scenario.parse.tokenize("", "a"))
        cache.put((path, "a", ""), tokens)
        self.assertIs(tokens, cache.get((path, "a", "")))
        self.assertIsNone(cache.get((path, "b", "")))
        self.assertIsNone(cache.get((Path("other"), "a", "")))


class CompositionTreeCountsTests(unittest.TestCase):
    def test_empty_and_nested_counts_preserve_both_truthy_rule(self):
        self.assertEqual((0, 0), scenario._count_tree([]))
        nodes = [
            {"collection_id": "c", "item_key": "item", "children": [
                {"collection_id": "c", "children": []},
                {"item_key": "item", "children": []},
                {"collection_id": "", "item_key": "item", "children": []},
                {"collection_id": "c", "item_key": "", "children": [
                    {"collection_id": "nested", "item_key": "item", "children": []}
                ]},
            ]},
            {"children": []},
        ]
        self.assertEqual((7, 2), scenario._count_tree(nodes))

    def test_count_tree_visits_children_once_and_handles_large_collections(self):
        class CountedNode(dict):
            child_reads = 0
            def __getitem__(self, key):
                if key == "children":
                    self.child_reads += 1
                return super().__getitem__(key)
        for count in (32, 128, 1024):
            with self.subTest(count=count):
                children = [CountedNode(children=[]) for _ in range(count)]
                nodes = [CountedNode(collection_id="c", item_key=str(i), children=[child])
                         for i, child in enumerate(children)]
                self.assertEqual((count * 2, count), scenario._count_tree(nodes))
                self.assertTrue(all(node.child_reads == 1 for node in nodes + children))

    def test_actual_populated_and_empty_composition_stats(self):
        for state, widgets, items in (("populated", 17, 3), ("empty", 11, 0)):
            with self.subTest(state=state):
                result = scenario.compose_scenario(THREE_CARDS, state)
                self.assertEqual({"widget_count": widgets, "collection_item_count": items},
                                 result["stats"])


class ApplyStateLookupTests(unittest.TestCase):
    @staticmethod
    def nodes(count):
        from types import SimpleNamespace
        return [
            scenario.ComposedNode(
                node=SimpleNamespace(name=f"w{i}", attrs={}),
                source_path="toy",
            )
            for i in range(count)
        ]

    def test_zero_one_two_rules_preserve_linear_lookup(self):
        for count in (0, 1, 2):
            with self.subTest(count=count):
                roots = self.nodes(17)
                state = {"visibility": [{"widget": f"w{i}", "visible": False} for i in range(count)]}
                with mock.patch.object(scenario, "_find_binding_target", wraps=scenario._find_binding_target) as lookup:
                    scenario._apply_state(roots, state, "toy")
                self.assertEqual(count, lookup.call_count)
                for i, node in enumerate(roots):
                    self.assertEqual({"visible": False} if i < count else {}, node.runtime_state)
                    self.assertEqual({"visible": [0]} if i < count else {}, node.node.attrs)

    def test_repeated_target_preserves_all_rule_groups_and_mutation_order(self):
        roots = self.nodes(2)
        target = roots[0]
        state = {
            "bindings": [{"widget": "w0", "property": "text", "value": "a"},
                         {"widget": "w0", "property": "text", "value": "b"}],
            "visibility": [{"widget": "w0", "visible": True}],
            "colors": [{"widget": "w0", "color": [1, 2, 3], "alpha": 0.5}],
            "positions": [{"widget": "w0", "x": 1, "y": 2, "width": 3, "height": 4}],
            "tabs": [{"widget": "w0", "active": True}],
            "controls": [{"widget": "w0", "enabled": False}],
            "modal": [{"widget": "w0", "visible": False}],
            "pointer": [{"widget": "w0", "state": "hover"}],
        }
        with mock.patch.object(scenario, "_find_binding_target", wraps=scenario._find_binding_target) as lookup:
            scenario._apply_state(roots, state, "toy")
        self.assertEqual(2, lookup.call_count)
        self.assertEqual({"text": ["b"], "visible": [0], "color": [1, 2, 3],
                          "alpha": [0.5], "position": [1, 2], "size": [3, 4]}, target.node.attrs)
        self.assertEqual({"bindings": {"text": "b"}, "visible": True, "color": [1, 2, 3],
                          "alpha": 0.5, "position": {"x": 1, "y": 2, "width": 3, "height": 4},
                          "tab_active": True, "enabled": False, "modal_visible": False,
                          "pointer": "hover"}, target.runtime_state)
        self.assertEqual({}, roots[1].runtime_state)

    def test_missing_and_duplicate_targets_keep_first_error_and_earlier_mutations(self):
        for name, count in (("absent", 0), ("dup", 2)):
            with self.subTest(name=name):
                roots = self.nodes(4)
                roots[2].node.name = roots[3].node.name = "dup"
                state = {"visibility": [{"widget": "w0", "visible": False},
                                        {"widget": "w1", "visible": True},
                                        {"widget": name, "visible": False},
                                        {"widget": "w0", "visible": True}]}
                with self.assertRaises(scenario.ScenarioError) as raised:
                    scenario._apply_state(roots, state, "toy")
                self.assertEqual("SCENARIO-BINDING-MISSING", raised.exception.code)
                self.assertEqual(f"widget {name!r} must resolve to exactly one binding target; found {count}", raised.exception.message)
                self.assertEqual("toy", raised.exception.source)
                self.assertEqual([{"visible": False}, {"visible": True}, {}, {}],
                                 [node.runtime_state for node in roots])

    def test_large_state_walks_at_most_three_times_and_no_cache_between_calls(self):
        roots = self.nodes(1024)
        state = {"visibility": [{"widget": f"w{i}", "visible": bool(i % 2)} for i in range(128)]}
        with mock.patch.object(scenario, "_find_binding_target", wraps=scenario._find_binding_target) as lookup:
            with mock.patch.object(scenario, "_walk", wraps=scenario._walk) as walk:
                scenario._apply_state(roots, state, "toy")
            self.assertEqual(2, lookup.call_count)
            self.assertEqual(3, sum(call.args[0] is roots for call in walk.call_args_list))
        self.assertEqual([{"visible": bool(i % 2)} for i in range(128)],
                         [n.runtime_state for n in roots[:128]])
        roots[127].node.name = "changed"
        with self.assertRaisesRegex(scenario.ScenarioError, "found 0"):
            scenario._apply_state(roots, state, "toy")


class ScenarioSchemaTests(unittest.TestCase):
    def test_schema_is_versioned_and_declares_every_task3_capability(self) -> None:
        document = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(document["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(
            document["properties"]["schema_version"]["enum"],
            ["dayz-ui-scenario-v1"],
        )
        root_properties = set(document["properties"])
        self.assertTrue(
            {"entrypoint", "viewport", "subviews", "collections"}.issubset(root_properties)
        )
        state_properties = set(
            document["properties"]["states"]["items"]["properties"]
        )
        self.assertTrue(
            {
                "bindings",
                "visibility",
                "colors",
                "positions",
                "tabs",
                "controls",
                "modal",
                "pointer",
            }.issubset(state_properties)
        )

    def test_positive_fixture_validates_with_the_stdlib_validator(self) -> None:
        document = scenario.load_scenario(THREE_CARDS)
        self.assertEqual(document["schema_version"], "dayz-ui-scenario-v1")

    def test_number_schema_accepts_finite_builtin_floats(self) -> None:
        for value in (0.0, -0.0, 1.5, -2.25, 1e308, -1e308, 5e-324, 17.0):
            with self.subTest(value=value):
                scenario.validate_against_schema(value, {"type": "number"}, "numeric.schema.json")

    def test_numeric_schema_preserves_integer_and_boolean_type_rules(self) -> None:
        for expected in ("integer", "number"):
            for value in (0, 1, -7, 10**30):
                with self.subTest(expected=expected, value=value):
                    scenario.validate_against_schema(value, {"type": expected}, "numeric.schema.json")
            for value in (True, False, "3", None):
                with self.subTest(expected=expected, value=value), self.assertRaises(scenario.ScenarioError) as raised:
                    scenario.validate_against_schema(value, {"type": expected}, "numeric.schema.json")
                self.assertIn(f"expected {expected}, got {type(value).__name__}", str(raised.exception))
                self.assertNotIn("number must be finite", str(raised.exception))
        for value in (1.0, 1.5, float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value), self.assertRaises(scenario.ScenarioError) as raised:
                scenario.validate_against_schema(value, {"type": "integer"}, "numeric.schema.json")
            self.assertIn("expected integer, got float", str(raised.exception))

    def test_nonfinite_number_keeps_original_diagnostic(self) -> None:
        schema = {"type": "object", "properties": {"amount": {"type": "number"}}, "required": ["amount"]}
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value), self.assertRaises(scenario.ScenarioError) as raised:
                scenario.validate_against_schema({"amount": value}, schema, "numeric.schema.json")
            self.assertEqual("SCENARIO-SCHEMA-INVALID", raised.exception.code)
            self.assertIn("$.amount", str(raised.exception))
            self.assertIn("number must be finite", str(raised.exception))

    def test_float_subclass_keeps_existing_equality_semantics(self) -> None:
        class LegacyNonfinite(float):
            def __ne__(self, other):
                return True

        schema = {"type": "number"}
        scenario.validate_against_schema(type("OrdinaryFloat", (float,), {})(1.0), schema, "numeric.schema.json")
        with self.assertRaisesRegex(scenario.ScenarioError, "number must be finite"):
            scenario.validate_against_schema(LegacyNonfinite(1.0), schema, "numeric.schema.json")

    def test_float_subclass_comparison_truth_is_evaluated_once(self) -> None:
        calls = []

        class ComparisonResult:
            def __bool__(self):
                calls.append(True)
                return len(calls) == 1

        class StatefulFloat(float):
            def __ne__(self, other):
                return ComparisonResult()

        with self.assertRaises(scenario.ScenarioError) as raised:
            scenario.validate_against_schema(StatefulFloat(1.0), {"type": "number"}, "numeric.schema.json")
        self.assertEqual("SCENARIO-SCHEMA-INVALID", raised.exception.code)
        self.assertIn("number must be finite", str(raised.exception))
        self.assertEqual([True], calls)

    def test_validator_fails_closed_on_an_unsupported_schema_keyword(self) -> None:
        with self.assertRaises(scenario.ScenarioError) as raised:
            scenario.validate_against_schema(
                {}, {"type": "object", "maxLength": 4}, "unsupported.schema.json"
            )
        self.assertEqual(raised.exception.code, "SCENARIO-SCHEMA-INVALID")
        self.assertIn("maxLength", str(raised.exception))


class ScenarioCompositionTests(unittest.TestCase):
    def _cards(self, composition: dict[str, object]) -> list[dict[str, object]]:
        return [
            node
            for node in flatten(composition["roots"])
            if node.get("collection_id") == "cards" and node.get("item_key")
        ]

    def test_three_cards_keep_identity_and_order_across_two_viewports(self) -> None:
        standard = scenario.compose_scenario(
            THREE_CARDS, state_name="populated", viewport=(1920, 1080)
        )
        ultrawide = scenario.compose_scenario(
            THREE_CARDS, state_name="populated", viewport=(3440, 1440)
        )
        standard_cards = self._cards(standard)
        ultrawide_cards = self._cards(ultrawide)

        self.assertEqual(len(standard_cards), 3)
        self.assertEqual([node["sibling_index"] for node in standard_cards], [0, 1, 2])
        standard_ids = [node["id"] for node in standard_cards]
        ultrawide_ids = [node["id"] for node in ultrawide_cards]
        self.assertEqual(len(set(standard_ids)), 3)
        self.assertEqual(standard_ids, ultrawide_ids)
        self.assertNotEqual(
            [node["geometry"] for node in standard_cards],
            [node["geometry"] for node in ultrawide_cards],
        )

    def test_named_states_are_values_and_do_not_mutate_previous_output(self) -> None:
        populated = scenario.compose_scenario(
            THREE_CARDS, state_name="populated", viewport=(1920, 1080)
        )
        populated_bytes_before = json.dumps(
            populated, indent=2, sort_keys=True
        ).encode("utf-8")
        empty = scenario.compose_scenario(
            THREE_CARDS, state_name="empty", viewport=(1920, 1080)
        )

        self.assertEqual(len(self._cards(populated)), 3)
        self.assertEqual(len(self._cards(empty)), 0)
        self.assertNotEqual(populated, empty)
        self.assertEqual(
            json.dumps(populated, indent=2, sort_keys=True).encode("utf-8"),
            populated_bytes_before,
        )

    def test_missing_named_state_fails_closed(self) -> None:
        with self.assertRaises(scenario.ScenarioError) as raised:
            scenario.compose_scenario(
                THREE_CARDS, state_name="absent", viewport=(1920, 1080)
            )
        self.assertEqual(raised.exception.code, "SCENARIO-STATE-MISSING")

    def test_same_scenario_and_viewport_emit_identical_bytes(self) -> None:
        first = scenario.composition_bytes(
            THREE_CARDS, state_name="populated", viewport=(1920, 1080)
        )
        second = scenario.composition_bytes(
            THREE_CARDS, state_name="populated", viewport=(1920, 1080)
        )
        self.assertEqual(first, second)
        self.assertNotIn(b"timestamp", first.lower())
        self.assertNotIn(str(Path.cwd()).encode("utf-8"), first)

    def test_composed_sources_are_repo_relative(self) -> None:
        composition = scenario.compose_scenario(
            THREE_CARDS, state_name="populated", viewport=(1920, 1080)
        )
        self.assertEqual(
            composition["scenario"],
            "tools/dayz-ui-lab/fixtures/scenarios/three-cards/scenario.json",
        )
        for node in flatten(composition["roots"]):
            source = str(node["source"]["path"])
            self.assertFalse(Path(source).is_absolute(), source)
            self.assertNotIn("\\", source)


class ScenarioErrorAndCliTests(unittest.TestCase):
    def test_cli_report_alias_preserves_scenario(self):
        import errno
        import os
        import shutil
        for mode in ("valid", "malformed", "relative", "hardlink"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(dir=TOOL_DIR.parents[1]) as directory:
                root = Path(directory)
                if mode == "malformed":
                    source = root / "invalid.json"
                    source.write_bytes(b"{")
                else:
                    shutil.copytree(THREE_CARDS.parent, root / "fixture")
                    source = root / "fixture" / "scenario.json"
                report = source
                if mode == "relative":
                    (source.parent / "sub").mkdir()
                    report = source.parent / "sub" / ".." / source.name
                elif mode == "hardlink":
                    report = root / "hardlink.json"
                    try:
                        os.link(source, report)
                    except OSError as error:
                        if error.errno in (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP) or getattr(error, "winerror", None) in (1, 50):
                            self.skipTest(f"hardlinks unsupported: {error}")
                        raise
                before = source.read_bytes()
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    result = scenario.main(["--scenario", str(source), "--viewport", "1920x1080", "--report", str(report)])
                self.assertEqual(source.read_bytes(), before)
                self.assertEqual(report.read_bytes(), before)
                self.assertEqual(result, 1)
                self.assertIn("SCENARIO-REPORT-CONFLICT", stdout.getvalue())
                self.assertIn("verdict=FAIL", stdout.getvalue())

    def test_cli_report_alias_after_creating_parent_preserves_scenario(self):
        import shutil
        with tempfile.TemporaryDirectory(dir=TOOL_DIR.parents[1]) as directory:
            root = Path(directory)
            shutil.copytree(THREE_CARDS.parent, root / "fixture")
            source = root / "fixture" / "scenario.json"
            before = source.read_bytes()
            new_parent = source.parent / "new"
            self.assertFalse(new_parent.exists())
            report = new_parent / ".." / source.name
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = scenario.main(["--scenario", str(source), "--viewport", "1920x1080", "--report", str(report)])
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(result, 1)
            self.assertIn("SCENARIO-REPORT-CONFLICT", stdout.getvalue())
            self.assertEqual(stdout.getvalue().splitlines().count("verdict=FAIL"), 1)

    def test_post_mkdir_identity_error_refuses_report(self):
        import shutil
        with tempfile.TemporaryDirectory(dir=TOOL_DIR.parents[1]) as directory:
            root = Path(directory)
            shutil.copytree(THREE_CARDS.parent, root / "fixture")
            source = root / "fixture" / "scenario.json"
            before = source.read_bytes()
            report = root / "new" / "report.json"
            original_stat = Path.stat
            def stat(path, *args, **kwargs):
                if path == report and report.parent.exists():
                    raise PermissionError("identity unavailable after mkdir")
                return original_stat(path, *args, **kwargs)
            with mock.patch.object(Path, "stat", stat), contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = scenario.main(["--scenario", str(source), "--viewport", "1920x1080", "--report", str(report)])
            self.assertEqual(source.read_bytes(), before)
            self.assertTrue(report.parent.is_dir())
            self.assertFalse(report.exists())
            self.assertEqual(result, 1)
            self.assertIn("SCENARIO-REPORT-CHECK-FAILED", stdout.getvalue())
            self.assertNotIn("widgets=", stdout.getvalue())
            self.assertEqual(stdout.getvalue().splitlines().count("verdict=FAIL"), 1)

    def test_cli_distinct_report_from_missing_scenario(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "missing.json"
            report = Path(directory) / "report.json"
            report.write_bytes(b"old report")
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = scenario.main(["--scenario", str(source), "--viewport", "1920x1080", "--report", str(report)])
            self.assertEqual(result, 1)
            self.assertFalse(source.exists())
            self.assertEqual(json.loads(report.read_bytes())["verdict"], "FAIL")
            self.assertIn("verdict=FAIL", stdout.getvalue())

    def test_cli_without_report_does_not_compare_destinations(self):
        with mock.patch.object(scenario, "_report_aliases_scenario", side_effect=AssertionError("unexpected comparison")), contextlib.redirect_stdout(io.StringIO()) as stdout:
            result = scenario.main(["--scenario", str(THREE_CARDS), "--viewport", "1920x1080"])
        self.assertEqual(result, 0)
        self.assertIn("verdict=PASS", stdout.getvalue())

    def test_cli_report_identity_stat_failure_preserves_both_files(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scenario.json"
            report = Path(directory) / "report.json"
            source.write_bytes(b"{")
            report.write_bytes(b"old report")
            original_stat = Path.stat
            def stat(path, *args, **kwargs):
                if path == report:
                    raise PermissionError("identity unavailable")
                return original_stat(path, *args, **kwargs)
            with mock.patch.object(Path, "stat", stat), contextlib.redirect_stdout(io.StringIO()) as stdout:
                result = scenario.main(["--scenario", str(source), "--viewport", "1920x1080", "--report", str(report)])
            self.assertEqual(result, 1)
            self.assertEqual(source.read_bytes(), b"{")
            self.assertEqual(report.read_bytes(), b"old report")
            self.assertIn("SCENARIO-REPORT-CHECK-FAILED", stdout.getvalue())
            self.assertIn("verdict=FAIL", stdout.getvalue())

    def test_each_fixture_returns_the_required_error_code_and_nonzero_exit(self) -> None:
        cases = {
            "schema-invalid": "SCENARIO-SCHEMA-INVALID",
            "cycle": "SCENARIO-CYCLE",
            "layout-missing": "SCENARIO-LAYOUT-MISSING",
            "state-missing": "SCENARIO-STATE-MISSING",
            "binding-missing": "SCENARIO-BINDING-MISSING",
            "mount-missing": "SCENARIO-MOUNT-MISSING",
        }
        for fixture, expected_code in cases.items():
            with self.subTest(fixture=fixture):
                exit_code, report = run_cli(fixture)
                self.assertNotEqual(exit_code, 0)
                self.assertEqual(report["verdict"], "FAIL")
                self.assertIn(
                    expected_code,
                    {finding["code"] for finding in report["findings"]},
                )
                for finding in report["findings"]:
                    self.assertFalse(Path(finding["source"]).is_absolute())

    def test_duplicate_widget_id_is_a_hard_error(self) -> None:
        fixture = FIXTURE_DIR / "duplicate-widget-id" / "scenario.json"
        with mock.patch.object(
            scenario, "_stable_widget_id", return_value="widget-collision"
        ):
            with self.assertRaises(scenario.ScenarioError) as raised:
                scenario.compose_scenario(
                    fixture, state_name="default", viewport=(1920, 1080)
                )
        self.assertEqual(
            raised.exception.code, "SCENARIO-DUPLICATE-WIDGET-ID"
        )

    def test_valid_cli_writes_pass_report_and_returns_zero(self) -> None:
        exit_code, report = run_cli("three-cards")
        self.assertEqual(exit_code, 0)
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["findings"], [])
        self.assertEqual(
            report["composition"]["schema_version"], "dayz-ui-scenario-v1"
        )
        self.assertEqual(report["composition"]["state"], "populated")


if __name__ == "__main__":
    unittest.main()
