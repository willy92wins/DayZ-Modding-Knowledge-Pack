# Generator + curated/index merge tests. Existing detector expectations stay
# in test_script_validator.py and must not change.
import io
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from contextlib import redirect_stdout


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = ROOT / "tests" / "fixtures"
MINI_TREE = FIXTURES / "vanilla_index" / "mini_tree"
sys.path.insert(0, str(SCRIPTS))

import build_vanilla_index
from shared import vanilla_reference


class _IndexIsolation(unittest.TestCase):
    def setUp(self):
        vanilla_reference.set_index_path_for_tests(
            pathlib.Path(tempfile.gettempdir()) / "missing-vanilla-index.json"
        )
        self.addCleanup(vanilla_reference.set_index_path_for_tests, None)


class TestGenerator(unittest.TestCase):
    def test_cli_entrypoint_writes_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            out_path = pathlib.Path(temp_dir) / "vanilla_index.json"
            with redirect_stdout(io.StringIO()):
                exit_code = build_vanilla_index.main(
                    [
                        "--vanilla-root",
                        str(MINI_TREE),
                        "--out",
                        str(out_path),
                    ]
                )
            self.assertEqual(0, exit_code)
            self.assertTrue(out_path.is_file())

    def test_cli_writes_index_with_provenance(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            out_path = pathlib.Path(temp_dir) / "vanilla_index.json"
            document = build_vanilla_index.build_index_document(MINI_TREE)
            build_vanilla_index.write_index(document, out_path)
            self.assertTrue(out_path.is_file())
            document = json.loads(out_path.read_text(encoding="utf-8"))

        self.assertEqual(
            vanilla_reference.INDEX_SCHEMA_VERSION, document["schema_version"]
        )
        self.assertEqual(str(MINI_TREE.resolve()), document["vanilla_root"])
        self.assertEqual(5, document["file_count"])
        self.assertGreater(document["total_bytes"], 0)
        self.assertEqual(64, len(document["tree_digest"]))
        self.assertRegex(document["tree_digest"], r"^[0-9a-f]{64}$")
        # Its paths are in lower case: casefolded, the digest is the same.
        self.assertEqual(
            document["tree_digest"], document["tree_digest_casefold_v1"]
        )
        self.assertIn("Alpha", document["global_class_names"])
        self.assertRegex(
            document["global_class_names"]["Alpha"],
            r"3_game/tools/alpha\.c:\d+",
        )
        self.assertIn("m_AlphaMember", document["base_members"]["Alpha"])
        self.assertIn("m_IndexOnlyMember", document["base_members"]["CarScript"])
        self.assertNotIn("UniqueHook", document["override_params"])
        self.assertIn("ConsoleOnlyHook", document["platform_gated_methods"])
        self.assertEqual(
            "PLATFORM_CONSOLE",
            document["platform_gated_methods"]["ConsoleOnlyHook"]["macro"],
        )
        self.assertEqual(
            "Inventory",
            document["platform_gated_methods"]["ConsoleOnlyHook"]["owner"],
        )
        self.assertNotIn("DiagOnlyHook", document["platform_gated_methods"])
        self.assertNotIn("WindowsOnlyHook", document["platform_gated_methods"])
        macros = document["preprocessor_macros"]
        self.assertEqual(
            "console-undefined-on-pc-release",
            macros["PLATFORM_CONSOLE"]["classification"],
        )
        self.assertEqual(
            "reported-undecided",
            macros["DIAG_DEVELOPER"]["classification"],
        )
        for name in vanilla_reference.VANILLA_NONEXISTENT_METHODS:
            self.assertEqual(
                0, document["nonexistent_method_verification"][name]["occurrences"]
            )

    def test_a_byte_that_is_not_utf8_does_not_stop_the_build(self):
        # Inbox 4c83: DayZ 1.30's 3_game/global/world.c has a cp1252 TRADE
        # MARK SIGN (0x99) in a comment. The generator reads the tree as the
        # detectors do, UTF-8 with replacement, and still indexes that file.
        with tempfile.TemporaryDirectory() as temp_dir:
            tree = pathlib.Path(temp_dir) / "tree"
            shutil.copytree(MINI_TREE, tree)
            world = tree / "3_game" / "global" / "world.c"
            world.parent.mkdir(parents=True)
            world.write_bytes(
                b"// Brand\x99 in a comment\n"
                b"class Gamma\n{\n    protected int m_GammaMember;\n}\n"
            )
            document = build_vanilla_index.build_index_document(tree)

        self.assertEqual(6, document["file_count"])
        self.assertEqual(6, document["parsed_file_count"])
        self.assertEqual([], document["diagnostics"]["read_errors"])
        self.assertRegex(
            document["global_class_names"]["Gamma"], r"3_game/global/world\.c:\d+"
        )
        self.assertIn("m_GammaMember", document["base_members"]["Gamma"])


class TestWithoutIndexMatchesCurated(_IndexIsolation):
    def test_query_functions_match_today(self):
        self.assertEqual(
            {"m_NoiseSystem"}, vanilla_reference.base_member_set("CarScript")
        )
        self.assertIs(
            vanilla_reference.VANILLA_BASE_MEMBERS["CarScript"],
            vanilla_reference.base_member_set("CarScript"),
        )
        self.assertEqual(set(), vanilla_reference.base_member_set("Alpha"))
        self.assertEqual(
            ["action_data"],
            vanilla_reference.override_param_names("OnExecuteServer"),
        )
        self.assertIs(
            vanilla_reference.VANILLA_OVERRIDE_PARAMS["OnExecuteServer"],
            vanilla_reference.override_param_names("OnExecuteServer"),
        )
        self.assertIsNone(vanilla_reference.override_param_names("ConsoleOnlyHook"))
        self.assertTrue(vanilla_reference.is_vanilla_global_class_name("LogManager"))
        self.assertFalse(vanilla_reference.is_vanilla_global_class_name("Alpha"))
        self.assertEqual(
            "scripts/3_game/tools/debug.c:691",
            vanilla_reference.vanilla_global_class_citation("LogManager"),
        )
        self.assertIsNone(vanilla_reference.vanilla_global_class_citation("Alpha"))
        self.assertEqual(
            vanilla_reference.VANILLA_PLATFORM_GATED_METHODS["GetConsoleToolbarText"],
            vanilla_reference.platform_gated_method("GetConsoleToolbarText"),
        )
        self.assertIsNone(vanilla_reference.platform_gated_method("ConsoleOnlyHook"))
        self.assertEqual(
            {
                "AddIngredient",
                "SetIsCacheable",
                "ProcessIndirectDamage",
            },
            set(vanilla_reference.VANILLA_NONEXISTENT_METHODS),
        )


class TestIndexExtendsAndCuratedWins(_IndexIsolation):
    def _load_mini_index(self):
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".json",
            delete=False,
        )
        handle.close()
        out_path = pathlib.Path(handle.name)
        self.addCleanup(out_path.unlink)
        document = build_vanilla_index.build_index_document(MINI_TREE)
        build_vanilla_index.write_index(document, out_path)
        vanilla_reference.set_index_path_for_tests(out_path)
        return document

    def test_index_extends_tables(self):
        document = self._load_mini_index()
        self.assertIn("Alpha", document["global_class_names"])
        self.assertTrue(vanilla_reference.is_vanilla_global_class_name("Alpha"))
        self.assertEqual(
            document["global_class_names"]["Alpha"],
            vanilla_reference.vanilla_global_class_citation("Alpha"),
        )
        self.assertIn(
            "m_AlphaMember", vanilla_reference.base_member_set("Alpha")
        )
        self.assertIn(
            "m_IndexOnlyMember", vanilla_reference.base_member_set("CarScript")
        )
        self.assertIn(
            "m_NoiseSystem", vanilla_reference.base_member_set("CarScript")
        )
        self.assertEqual(
            ["action_data"],
            vanilla_reference.override_param_names("OnExecuteServer"),
        )
        gated = vanilla_reference.platform_gated_method("ConsoleOnlyHook")
        self.assertEqual("Inventory", gated["owner"])
        self.assertEqual("PLATFORM_CONSOLE", gated["macro"])
        self.assertIn(":", gated["citation"])

    def test_curated_wins_on_conflict(self):
        document = self._load_mini_index()
        self.assertIn("LogManager", document["global_class_names"])
        self.assertNotEqual(
            document["global_class_names"]["LogManager"],
            "scripts/3_game/tools/debug.c:691",
        )
        self.assertEqual(
            "scripts/3_game/tools/debug.c:691",
            vanilla_reference.vanilla_global_class_citation("LogManager"),
        )
        indexed_params = document["override_params"].get("OnExecuteServer", {})
        self.assertEqual(["other_name"], indexed_params.get("params"))
        self.assertEqual(
            ["action_data"],
            vanilla_reference.override_param_names("OnExecuteServer"),
        )
        self.assertIs(
            vanilla_reference.VANILLA_PLATFORM_GATED_METHODS["GetConsoleToolbarText"],
            vanilla_reference.platform_gated_method("GetConsoleToolbarText"),
        )

    def test_nonexistent_methods_are_not_expanded(self):
        document = self._load_mini_index()
        self.assertNotIn("nonexistent_methods", document)
        self.assertEqual(
            set(vanilla_reference.VANILLA_NONEXISTENT_METHODS),
            {"AddIngredient", "SetIsCacheable", "ProcessIndirectDamage"},
        )


class TestIndexFallback(_IndexIsolation):
    def test_corrupt_index_falls_back_to_curated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "vanilla_index.json"
            path.write_text("{not json", encoding="utf-8")
            vanilla_reference.set_index_path_for_tests(path)
            self.assertFalse(vanilla_reference.is_vanilla_global_class_name("Alpha"))
            self.assertEqual(
                {"m_NoiseSystem"}, vanilla_reference.base_member_set("CarScript")
            )

    def test_schema_mismatch_falls_back_to_curated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "vanilla_index.json"
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 999,
                        "global_class_names": {"Alpha": "x.c:1"},
                    }
                ),
                encoding="utf-8",
            )
            vanilla_reference.set_index_path_for_tests(path)
            self.assertFalse(vanilla_reference.is_vanilla_global_class_name("Alpha"))
            self.assertTrue(vanilla_reference.is_vanilla_global_class_name("LogManager"))

    def test_loaded_index_path_names_only_an_index_in_use(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "vanilla_index.json"
            vanilla_reference.set_index_path_for_tests(path)
            self.assertIsNone(vanilla_reference.loaded_index_path())
            for text in (
                "{not json",
                json.dumps({"schema_version": 999}),
            ):
                path.write_text(text, encoding="utf-8")
                vanilla_reference.reset_index_cache()
                self.assertIsNone(vanilla_reference.loaded_index_path())
            build_vanilla_index.write_index(
                build_vanilla_index.build_index_document(MINI_TREE), path
            )
            vanilla_reference.reset_index_cache()
            self.assertEqual(path, vanilla_reference.loaded_index_path())

    def test_loaded_index_tree_is_what_the_generator_wrote_of_its_tree(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "vanilla_index.json"
            vanilla_reference.set_index_path_for_tests(path)
            self.assertIsNone(vanilla_reference.loaded_index_tree())
            path.write_text(json.dumps({"schema_version": 999}), encoding="utf-8")
            vanilla_reference.reset_index_cache()
            self.assertIsNone(vanilla_reference.loaded_index_tree())
            document = build_vanilla_index.build_index_document(MINI_TREE)
            build_vanilla_index.write_index(document, path)
            vanilla_reference.reset_index_cache()
            self.assertEqual(
                {
                    "vanilla_root": str(MINI_TREE.resolve()),
                    "file_count": 5,
                    "parsed_file_count": 5,
                    "total_bytes": document["total_bytes"],
                    "tree_digest": document["tree_digest"],
                    "tree_digest_casefold_v1": (
                        document["tree_digest_casefold_v1"]
                    ),
                },
                vanilla_reference.loaded_index_tree(),
            )
            # A hand-written index names what it has and nothing else. It
            # still needs the four tables to be an index at all.
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "file_count": 7,
                        "base_members": {},
                        "override_params": {},
                        "global_class_names": {},
                        "platform_gated_methods": {},
                    }
                ),
                encoding="utf-8",
            )
            vanilla_reference.reset_index_cache()
            self.assertEqual(
                {
                    "vanilla_root": None,
                    "file_count": 7,
                    "parsed_file_count": None,
                    "total_bytes": None,
                    "tree_digest": None,
                    "tree_digest_casefold_v1": None,
                },
                vanilla_reference.loaded_index_tree(),
            )



class _CountingPattern:
    def __init__(self, pattern):
        self.pattern = pattern
        self.calls = 0

    def match(self, line):
        self.calls += 1
        return self.pattern.match(line)


class TestPreprocessorFastPath(unittest.TestCase):
    @staticmethod
    def patterns():
        return {name: _CountingPattern(getattr(build_vanilla_index, name))
                for name in ("PP_OPEN_RE", "PP_UNSUPPORTED_OPEN_RE", "PP_ELSE_RE", "PP_ENDIF_RE")}

    @staticmethod
    def scan_text(text):
        with tempfile.TemporaryDirectory() as work:
            path = pathlib.Path(work) / "sample.c"
            path.write_text(text, encoding="utf-8")
            return build_vanilla_index.scan_file(path, "sample.c")

    def test_exact_str_without_hash_skips_all_pp_regexes(self):
        patterns = self.patterns()
        stack = [{"directive": "ifdef", "macro": "KEEP", "else": False}]
        with mock.patch.multiple(build_vanilla_index, **patterns):
            for line in ("", "ifdef X", "endif", "if defined(X)", "plain line"):
                build_vanilla_index.update_pp_stack(stack, line)
        self.assertEqual(stack, [{"directive": "ifdef", "macro": "KEEP", "else": False}])
        self.assertEqual([p.calls for p in patterns.values()], [0, 0, 0, 0])

    def test_hash_lines_keep_original_order_and_stack(self):
        patterns = self.patterns()
        stack = []
        with mock.patch.multiple(build_vanilla_index, **patterns):
            for line in ("#ifdef A", "plain", "#elif X", "#else", "#endif"):
                build_vanilla_index.update_pp_stack(stack, line)
        self.assertEqual(stack, [{"directive": "ifdef", "macro": "A", "else": False}])
        self.assertEqual([p.calls for p in patterns.values()], [4, 3, 2, 1])

    def test_malformed_and_literal_hash_do_not_change_stack(self):
        stack = [{"directive": "ifndef", "macro": "A", "else": False}]
        for line in ("#", "#ifdef", "#not-a-directive", "int value = 1; # literal", "#elsewhere"):
            build_vanilla_index.update_pp_stack(stack, line)
        self.assertEqual(stack, [{"directive": "ifndef", "macro": "A", "else": False}])
        build_vanilla_index.update_pp_stack(stack, "  # else")
        self.assertEqual(stack, [{"directive": "ifndef", "macro": "A", "else": True}])
        build_vanilla_index.update_pp_stack(stack, "#endif trailing")
        self.assertEqual(stack, [])

    def test_nonexact_string_and_non_str_keep_original_regex_path(self):
        class Line(str):
            def __contains__(self, item):
                raise AssertionError("subclass containment consulted")

        patterns = self.patterns()
        stack = []
        with mock.patch.multiple(build_vanilla_index, **patterns):
            build_vanilla_index.update_pp_stack(stack, Line("ifdef A"))
        self.assertEqual(stack, [])
        self.assertEqual([p.calls for p in patterns.values()], [1, 1, 1, 1])
        patterns = self.patterns()
        with mock.patch.multiple(build_vanilla_index, **patterns):
            with self.assertRaises(TypeError):
                build_vanilla_index.update_pp_stack(stack, object())
        self.assertEqual([p.calls for p in patterns.values()], [1, 0, 0, 0])

    def test_plain_file_skips_pp_matchers_and_preserves_declarations(self):
        text = ("class Alpha\n{\n    protected int m_AlphaMember;\n"
                "    void AlphaMethod()\n    {\n    }\n}\n")
        patterns = self.patterns()
        with mock.patch.multiple(build_vanilla_index, **patterns):
            scanned = self.scan_text(text)
        self.assertEqual([p.calls for p in patterns.values()], [0, 0, 0, 0])
        self.assertEqual(dict(scanned["macros"]), {})
        self.assertEqual([(c["name"], c["line"], c["unknown_pp"]) for c in scanned["classes"]],
                         [("Alpha", 1, False)])
        self.assertEqual([(m["name"], m["owner"], m["line"], m["params"]) for m in scanned["methods"]],
                         [("AlphaMethod", "Alpha", 4, ())])
        self.assertEqual([(m["name"], m["owner"], m["line"]) for m in scanned["members"]],
                         [("m_AlphaMember", "Alpha", 3)])

    def test_directives_and_literal_hash_preserve_index(self):
        text = (
            "#ifdef PLATFORM_CONSOLE\n"
            "class ConsoleOnly\n{\n    protected int m_ConsoleMember;\n"
            "    void ConsoleMethod()\n    {\n    }\n}\n#endif\n"
            "#ifndef EMPTY_BLOCK\n#endif\n#if defined(OTHER)\n"
            "class UnknownClass\n{\n    protected int m_UnknownMember;\n}\n#endif\n"
            "class Plain\n{\n    protected int m_PlainMember;\n"
            "    void PlainMethod()\n    {\n    }\n}\n"
            "#ifdef\n#not-a-directive\nint value = 1; # literal\n#endif trailing\n")
        scanned = self.scan_text(text)
        self.assertEqual(dict(scanned["macros"]), {"PLATFORM_CONSOLE": 1, "EMPTY_BLOCK": 1})
        self.assertEqual([(c["name"], c["required_defined"], c["required_undefined"], c["unknown_pp"])
                          for c in scanned["classes"]],
                         [("ConsoleOnly", frozenset({"PLATFORM_CONSOLE"}), frozenset(), False),
                          ("UnknownClass", frozenset(), frozenset(), True),
                          ("Plain", frozenset(), frozenset(), False)])
        self.assertEqual([(m["name"], m["owner"], m["console_macro"]) for m in scanned["methods"]],
                         [("ConsoleMethod", "ConsoleOnly", "PLATFORM_CONSOLE"),
                          ("PlainMethod", "Plain", None)])
        self.assertEqual([(m["name"], m["owner"]) for m in scanned["members"]],
                         [("m_ConsoleMember", "ConsoleOnly"),
                          ("m_UnknownMember", "UnknownClass"), ("m_PlainMember", "Plain")])



    def test_context_recomputed_once_per_plain_span_and_after_each_hash_line(self):
        text = (
            "class Plain\n"
            "{\n"
            "    protected int m_PlainMember;\n"
            "}\n"
            "#ifdef PLATFORM_CONSOLE\n"
            "class ConsoleOnly\n"
            "{\n"
            "    protected int m_ConsoleMember;\n"
            "}\n"
            "#endif\n"
            "class After\n"
            "{\n"
            "}\n"
            "#\n"
            "#not-a-directive\n"
            "int value = 1; # literal\n"
            "class Tail\n"
            "{\n"
            "}\n"
        )
        original = build_vanilla_index.classify_stack
        calls = []

        def counting_classify(stack):
            calls.append(tuple(
                (frame["directive"], frame["macro"], frame["else"])
                for frame in stack
            ))
            return original(stack)

        with mock.patch.object(
            build_vanilla_index, "classify_stack", side_effect=counting_classify
        ):
            scanned = self.scan_text(text)

        self.assertEqual(
            [
                (),
                (("ifdef", "PLATFORM_CONSOLE", False),),
                (),
                (),
                (),
                (),
            ],
            calls,
        )
        self.assertEqual(
            [("Plain", 1), ("ConsoleOnly", 6), ("After", 11), ("Tail", 17)],
            [(item["name"], item["line"]) for item in scanned["classes"]],
        )

    def test_cached_context_preserves_nested_declarations_and_state_fields(self):
        text = (
            "#ifdef PLATFORM_CONSOLE\n"
            "class Outer\n"
            "{\n"
            "    protected int m_OuterMember;\n"
            "    void OuterMethod()\n"
            "    {\n"
            "    }\n"
            "#ifndef TEST_OMIT\n"
            "    class Nested\n"
            "    {\n"
            "        protected int m_NestedMember;\n"
            "        void NestedMethod()\n"
            "        {\n"
            "        }\n"
            "    }\n"
            "#endif\n"
            "}\n"
            "#endif\n"
            "#if defined(TEST_UNKNOWN)\n"
            "class UnknownOuter\n"
            "{\n"
            "    class UnknownNested\n"
            "    {\n"
            "        protected int m_UnknownMember;\n"
            "    }\n"
            "}\n"
            "#endif\n"
            "class Tail\n"
            "{\n"
            "    protected int m_TailMember;\n"
            "    void TailMethod()\n"
            "    {\n"
            "    }\n"
            "}\n"
        )
        scanned = self.scan_text(text)

        self.assertEqual(
            [
                {
                    "name": "Outer",
                    "base": "",
                    "global": True,
                    "relative_path": "sample.c",
                    "line": 2,
                    "required_defined": frozenset({"PLATFORM_CONSOLE"}),
                    "required_undefined": frozenset(),
                    "unknown_pp": False,
                    "never_compiled": False,
                },
                {
                    "name": "Nested",
                    "base": "",
                    "global": False,
                    "relative_path": "sample.c",
                    "line": 9,
                    "required_defined": frozenset({"PLATFORM_CONSOLE"}),
                    "required_undefined": frozenset({"TEST_OMIT"}),
                    "unknown_pp": False,
                    "never_compiled": False,
                },
                {
                    "name": "UnknownOuter",
                    "base": "",
                    "global": True,
                    "relative_path": "sample.c",
                    "line": 20,
                    "required_defined": frozenset(),
                    "required_undefined": frozenset(),
                    "unknown_pp": True,
                    "never_compiled": False,
                },
                {
                    "name": "UnknownNested",
                    "base": "",
                    "global": False,
                    "relative_path": "sample.c",
                    "line": 22,
                    "required_defined": frozenset(),
                    "required_undefined": frozenset(),
                    "unknown_pp": True,
                    "never_compiled": False,
                },
                {
                    "name": "Tail",
                    "base": "",
                    "global": True,
                    "relative_path": "sample.c",
                    "line": 28,
                    "required_defined": frozenset(),
                    "required_undefined": frozenset(),
                    "unknown_pp": False,
                    "never_compiled": False,
                },
            ],
            scanned["classes"],
        )
        self.assertEqual(
            [
                {
                    "name": "OuterMethod",
                    "owner": "Outer",
                    "params": (),
                    "relative_path": "sample.c",
                    "line": 5,
                    "required_defined": frozenset({"PLATFORM_CONSOLE"}),
                    "required_undefined": frozenset(),
                    "unknown_pp": False,
                    "never_compiled": False,
                    "console_macro": "PLATFORM_CONSOLE",
                },
                {
                    "name": "NestedMethod",
                    "owner": "Nested",
                    "params": (),
                    "relative_path": "sample.c",
                    "line": 12,
                    "required_defined": frozenset({"PLATFORM_CONSOLE"}),
                    "required_undefined": frozenset({"TEST_OMIT"}),
                    "unknown_pp": False,
                    "never_compiled": False,
                    "console_macro": "PLATFORM_CONSOLE",
                },
                {
                    "name": "TailMethod",
                    "owner": "Tail",
                    "params": (),
                    "relative_path": "sample.c",
                    "line": 31,
                    "required_defined": frozenset(),
                    "required_undefined": frozenset(),
                    "unknown_pp": False,
                    "never_compiled": False,
                    "console_macro": None,
                },
            ],
            scanned["methods"],
        )
        self.assertEqual(
            [
                {
                    "name": "m_OuterMember",
                    "owner": "Outer",
                    "relative_path": "sample.c",
                    "line": 4,
                    "never_compiled": False,
                },
                {
                    "name": "m_NestedMember",
                    "owner": "Nested",
                    "relative_path": "sample.c",
                    "line": 11,
                    "never_compiled": False,
                },
                {
                    "name": "m_UnknownMember",
                    "owner": "UnknownNested",
                    "relative_path": "sample.c",
                    "line": 24,
                    "never_compiled": False,
                },
                {
                    "name": "m_TailMember",
                    "owner": "Tail",
                    "relative_path": "sample.c",
                    "line": 30,
                    "never_compiled": False,
                },
            ],
            scanned["members"],
        )
        self.assertEqual(
            {"PLATFORM_CONSOLE": 1, "TEST_OMIT": 1},
            dict(scanned["macros"]),
        )

    def test_scan_file_calls_reset_cached_context(self):
        self.scan_text("#ifdef STALE_CONTEXT\nclass Stale\n{\n}\n")
        original = build_vanilla_index.classify_stack
        calls = []

        def counting_classify(stack):
            calls.append(tuple(
                (frame["directive"], frame["macro"], frame["else"])
                for frame in stack
            ))
            return original(stack)

        with mock.patch.object(
            build_vanilla_index, "classify_stack", side_effect=counting_classify
        ):
            scanned = self.scan_text("class Fresh\n{\n}\n")

        self.assertEqual([()], calls)
        self.assertEqual(
            [
                {
                    "name": "Fresh",
                    "base": "",
                    "global": True,
                    "relative_path": "sample.c",
                    "line": 1,
                    "required_defined": frozenset(),
                    "required_undefined": frozenset(),
                    "unknown_pp": False,
                    "never_compiled": False,
                }
            ],
            scanned["classes"],
        )


class _CountingMatcher:
    def __init__(self, pattern):
        self.pattern = pattern
        self.inputs = []

    def match(self, text):
        self.inputs.append(text)
        return self.pattern.match(text)


class TestMethodFastPath(unittest.TestCase):
    SAMPLE = (
        "class Alpha\n"
        "{\n"
        "    protected int m_AlphaMember;\n"
        "    int literal = (1 + 2);\n"
        "    void NotAMethod;\n"
        "    void PlainMethod()\n"
        "    {\n"
        "    }\n"
        "    void MultiLine(\n"
        "        int first,\n"
        "        int second\n"
        "    )\n"
        "    {\n"
        "    }\n"
        "    if (ready)\n"
        "    void ~Alpha()\n"
        "    weird (\n"
        "        stuff\n"
        "    )\n"
        "    void AfterMalformed()\n"
        "    {\n"
        "    }\n"
        "}\n"
        "#ifdef SAMPLE_MACRO\n"
        "class ConsoleOnly\n"
        "{\n"
        "    protected int m_ConsoleMember;\n"
        "    void ConsoleMethod()\n"
        "    {\n"
        "    }\n"
        "}\n"
        "#endif\n"
    )

    @staticmethod
    def scan_text(text):
        with tempfile.TemporaryDirectory() as work:
            path = pathlib.Path(work) / "sample.c"
            path.write_text(text, encoding="utf-8")
            return build_vanilla_index.scan_file(path, "sample.c")

    def test_no_parentheses_lines_skip_method_matchers(self):
        # Red before the guard: every line called both collect_method_signature
        # and METHOD_PATTERN. Green: only lines carrying "(" reach them.
        original_collect = build_vanilla_index.collect_method_signature
        collected = []

        def counting_collect(lines, index):
            collected.append(index)
            return original_collect(lines, index)

        matcher = _CountingMatcher(build_vanilla_index.METHOD_PATTERN)
        with mock.patch.multiple(
            build_vanilla_index,
            collect_method_signature=counting_collect,
            METHOD_PATTERN=matcher,
        ):
            scanned = self.scan_text(self.SAMPLE)

        expected = [
            index
            for index, line in enumerate(self.SAMPLE.splitlines())
            if "(" in line
        ]
        self.assertEqual(expected, collected)
        self.assertEqual(len(expected), len(matcher.inputs))
        self.assertEqual(
            ["PlainMethod", "MultiLine", "AfterMalformed", "ConsoleMethod"],
            [item["name"] for item in scanned["methods"]],
        )

    def test_declaration_lines_and_macro_counts_unchanged(self):
        scanned = self.scan_text(self.SAMPLE)
        self.assertEqual(
            [
                (
                    "Alpha",
                    1,
                    frozenset(),
                    frozenset(),
                    False,
                    False,
                ),
                (
                    "ConsoleOnly",
                    25,
                    frozenset({"SAMPLE_MACRO"}),
                    frozenset(),
                    False,
                    False,
                ),
            ],
            [
                (
                    item["name"],
                    item["line"],
                    item["required_defined"],
                    item["required_undefined"],
                    item["unknown_pp"],
                    item["never_compiled"],
                )
                for item in scanned["classes"]
            ],
        )
        self.assertEqual(
            [
                ("PlainMethod", "Alpha", (), 6),
                ("MultiLine", "Alpha", ("first", "second"), 9),
                ("AfterMalformed", "Alpha", (), 20),
                ("ConsoleMethod", "ConsoleOnly", (), 28),
            ],
            [
                (item["name"], item["owner"], item["params"], item["line"])
                for item in scanned["methods"]
            ],
        )
        self.assertEqual(
            [
                ("m_AlphaMember", "Alpha", 3),
                ("m_ConsoleMember", "ConsoleOnly", 27),
            ],
            [
                (item["name"], item["owner"], item["line"])
                for item in scanned["members"]
            ],
        )
        self.assertEqual({"SAMPLE_MACRO": 1}, dict(scanned["macros"]))


class TestClassHeaderFastPath(unittest.TestCase):
    SAMPLE = (
        "// class CommentOnly\n"
        "/* class BlockCommentOnly */\n"
        "string label = \"class StringOnly\";\n"
        "class Alpha\n"
        "{\n"
        "    protected int m_AlphaMember;\n"
        "    void AlphaMethod()\n"
        "    {\n"
        "    }\n"
        "    class Nested\n"
        "    {\n"
        "        protected int m_NestedMember;\n"
        "        void NestedMethod()\n"
        "        {\n"
        "        }\n"
        "    }\n"
        "}\n"
        "modded class Beta extends Alpha\n"
        "{\n"
        "    protected int m_BetaMember;\n"
        "}\n"
        "sealed class Gamma\n"
        "{\n"
        "}\n"
        "Class WrongCase\n"
        "{\n"
        "}\n"
        "CLASS ALSO_WRONG\n"
        "{\n"
        "}\n"
        "myclass SubstringNotDecl\n"
        "{\n"
        "}\n"
        "subclass inherits Nothing\n"
        "{\n"
        "}\n"
        "[Attribute]\n"
        "class Delta\n"
        "{\n"
        "    protected int m_DeltaMember;\n"
        "    void DeltaMethod()\n"
        "    {\n"
        "    }\n"
        "}\n"
        "class\n"
        "{\n"
        "}\n"
        "class Epsilon\n"
        "{\n"
        "    protected int m_EpsilonMember;\n"
        "}\n"
        "proto class Zeta\n"
        "{\n"
        "}\n"
    )

    @staticmethod
    def scan_text(text):
        with tempfile.TemporaryDirectory() as work:
            path = pathlib.Path(work) / "sample.c"
            path.write_text(text, encoding="utf-8")
            return build_vanilla_index.scan_file(path, "sample.c")

    def test_plain_file_never_calls_class_header_regex(self):
        text = "string value = \"plain\";\nvoid Func()\n{\n}\n"
        matcher = _CountingMatcher(build_vanilla_index.CLASS_HEADER_RE)
        with mock.patch.object(build_vanilla_index, "CLASS_HEADER_RE", matcher):
            scanned = self.scan_text(text)
        self.assertEqual([], matcher.inputs)
        self.assertEqual([], scanned["classes"])

    def test_lines_without_class_skip_class_header_regex(self):
        sanitized, _warnings = build_vanilla_index.strip_enforce_comments_and_strings(
            self.SAMPLE, "sample.c"
        )
        lines = sanitized.splitlines()
        expected = [line for line in lines if "class" in line]
        matcher = _CountingMatcher(build_vanilla_index.CLASS_HEADER_RE)
        with mock.patch.object(build_vanilla_index, "CLASS_HEADER_RE", matcher):
            self.scan_text(self.SAMPLE)
        self.assertEqual(expected, matcher.inputs)
        self.assertLess(len(expected), len(lines))
        self.assertTrue(any(item.strip() == "class" for item in matcher.inputs))
        self.assertTrue(any("myclass" in item for item in matcher.inputs))
        self.assertTrue(any("subclass" in item for item in matcher.inputs))
        self.assertFalse(any("WrongCase" in item for item in matcher.inputs))
        self.assertFalse(any("ALSO_WRONG" in item for item in matcher.inputs))
        self.assertFalse(any("CommentOnly" in item for item in matcher.inputs))

    def test_reports_preserved_for_declarations_and_misleading_text(self):
        scanned = self.scan_text(self.SAMPLE)
        self.assertEqual(
            [
                ("Alpha", "", True, 4),
                ("Nested", "", False, 10),
                ("Beta", "Alpha", True, 18),
                ("Gamma", "", True, 22),
                ("Delta", "", True, 38),
                ("Epsilon", "", True, 48),
                ("Zeta", "", True, 52),
            ],
            [
                (item["name"], item["base"], item["global"], item["line"])
                for item in scanned["classes"]
            ],
        )
        self.assertEqual(
            [
                ("AlphaMethod", "Alpha", (), 7),
                ("NestedMethod", "Nested", (), 13),
                ("DeltaMethod", "Delta", (), 41),
            ],
            [
                (item["name"], item["owner"], item["params"], item["line"])
                for item in scanned["methods"]
            ],
        )
        self.assertEqual(
            [
                ("m_AlphaMember", "Alpha", 6),
                ("m_NestedMember", "Nested", 12),
                ("m_BetaMember", "Beta", 20),
                ("m_DeltaMember", "Delta", 40),
                ("m_EpsilonMember", "Epsilon", 50),
            ],
            [
                (item["name"], item["owner"], item["line"])
                for item in scanned["members"]
            ],
        )
        self.assertEqual({}, dict(scanned["macros"]))

if __name__ == "__main__":
    unittest.main()
