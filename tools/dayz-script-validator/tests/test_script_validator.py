# Test suite — rules CANDIDATE-1..7 implemented in top-5; CANDIDATE-8/9/10 added 2026-05-19.
import io
import json
import os
import pathlib
import shutil
import struct
import sys
import tempfile
import time
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = ROOT / "tests" / "fixtures"
NO_VANILLA_INDEX = FIXTURES / "no_vanilla_index_in_unit_tests.json"
sys.path.insert(0, str(SCRIPTS))

import build_vanilla_index
import script_validator
from shared import vanilla_reference
from shared import vanilla_tree


_MODULE_PATCHES = []


def setUpModule():
    # run() looks for the vanilla tree in DAYZ_VANILLA_ROOT, then P:\scripts,
    # and for the installed game in DAYZ_GAME_ROOT. A unit test must not
    # change verdict with what this machine has mounted, so none is visible
    # here; tests that need a tree pass --vanilla-root.
    env = mock.patch.dict(os.environ)
    env.start()
    _MODULE_PATCHES.append(env)
    os.environ.pop("DAYZ_VANILLA_ROOT", None)
    os.environ.pop("DAYZ_GAME_ROOT", None)
    pdrive = mock.patch.object(
        vanilla_tree, "PDRIVE_SCRIPTS", FIXTURES / "no_vanilla_tree_in_unit_tests"
    )
    pdrive.start()
    _MODULE_PATCHES.append(pdrive)
    # Nor with a scripts/shared/vanilla_index.json left in this checkout: the
    # rules that read it would judge with it, and VANILLA-INDEX-TREE-MISMATCH
    # would fire on every fixture tree. Tests that need an index build one.
    vanilla_reference.set_index_path_for_tests(NO_VANILLA_INDEX)


def tearDownModule():
    vanilla_reference.set_index_path_for_tests(None)
    while _MODULE_PATCHES:
        _MODULE_PATCHES.pop().stop()


REQUIRED_FINDING_KEYS = {"check", "file", "line", "message", "severity", "rule_id"}


def assert_standard_findings(testcase, result):
    for collection_name in ("errors", "warnings"):
        for finding in result[collection_name]:
            testcase.assertTrue(
                REQUIRED_FINDING_KEYS.issubset(finding.keys()),
                f"{collection_name} finding has non-standard schema: {finding}",
            )


class TestSkeleton(unittest.TestCase):
    def test_empty_fixture_passes(self):
        exit_code, result = script_validator.run([str(FIXTURES / "empty")])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(0, result["info"]["files_scanned"])
        json.dumps(result)

    def test_nonexistent_path_fails(self):
        missing_path = "C:/this/path/does/not/exist"
        exit_code, result = script_validator.run([missing_path])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual(0, result["info"]["files_scanned"])
        self.assertEqual("INPUT-NOT-FOUND", result["errors"][0]["rule_id"])
        self.assertEqual("FAIL", result["errors"][0]["severity"])
        self.assertEqual(str(pathlib.Path(missing_path)), result["errors"][0]["file"])
        self.assertIsNone(result["errors"][0]["line"])
        self.assertIn(str(pathlib.Path(missing_path)), result["errors"][0]["message"])

    def test_nonexistent_path_emits_standard_schema(self):
        exit_code, result = script_validator.run(["C:/this/path/does/not/exist"])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        assert_standard_findings(self, result)

    def test_non_utf8_source_returns_structured_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = pathlib.Path(temp_dir)
            bad_file = temp_path / "bad_cp1252.c"
            bad_file.write_bytes(b"// caf\xe9\n")

            exit_code, result = script_validator.run([str(temp_path)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])
        self.assertEqual("INPUT-ENCODING-ERROR", result["errors"][0]["rule_id"])
        self.assertEqual("INPUT-ENCODING-ERROR", result["errors"][0]["check"])
        self.assertEqual("bad_cp1252.c", result["errors"][0]["file"])
        self.assertEqual(1, result["errors"][0]["line"])
        self.assertEqual("FAIL", result["errors"][0]["severity"])
        self.assertIn("file is not valid UTF-8", result["errors"][0]["message"])
        self.assertIn("Decode error at byte", result["errors"][0]["message"])
        assert_standard_findings(self, result)
        json.dumps(result)


class TestStripper(unittest.TestCase):
    def stripped_fixture(self, name):
        source = (FIXTURES / "es" / name).read_text(encoding="utf-8")
        stripped, warnings = script_validator.strip_enforce_comments_and_strings(
            source, name
        )
        return source, stripped, warnings

    def test_delete_in_string_literal_removed(self):
        source, stripped, warnings = self.stripped_fixture(
            "ok_delete_in_string_literal.c"
        )

        self.assertNotIn("delete", stripped)
        self.assertEqual(source.count("\n"), stripped.count("\n"))
        self.assertEqual([], warnings)

    def test_delete_in_block_comment_removed_and_lines_preserved(self):
        source, stripped, warnings = self.stripped_fixture(
            "ok_delete_in_block_comment.c"
        )

        self.assertNotIn("delete", stripped)
        self.assertEqual(source.count("\n"), stripped.count("\n"))
        self.assertEqual([], warnings)

    def test_ctx_read_in_block_comment_removed_and_lines_preserved(self):
        source, stripped, warnings = self.stripped_fixture(
            "ok_ctx_read_in_block_comment.c"
        )

        self.assertNotIn("ctx.Read", stripped)
        self.assertEqual(source.count("\n"), stripped.count("\n"))
        self.assertEqual([], warnings)

    def test_delete_in_line_comment_removed_and_lines_preserved(self):
        source, stripped, warnings = self.stripped_fixture(
            "ok_delete_in_line_comment.c"
        )

        self.assertNotIn("delete", stripped)
        self.assertEqual(source.count("\n"), stripped.count("\n"))
        self.assertEqual([], warnings)

    def test_ctx_read_in_line_comment_removed_and_lines_preserved(self):
        source, stripped, warnings = self.stripped_fixture(
            "ok_ctx_read_in_line_comment.c"
        )

        self.assertNotIn("ctx.Read", stripped)
        self.assertEqual(source.count("\n"), stripped.count("\n"))
        self.assertEqual([], warnings)

    def test_unterminated_string_emits_warning(self):
        source, stripped, warnings = self.stripped_fixture("bad_unterminated_string.c")

        self.assertEqual(source.count("\n"), stripped.count("\n"))
        self.assertEqual(1, len(warnings))
        self.assertEqual(
            "ES-SOURCE-UNTERMINATED-STRING", warnings[0]["rule_id"]
        )
        self.assertEqual("WARN", warnings[0]["severity"])
        self.assertIn("bad_unterminated_string.c", warnings[0]["message"])

    def test_unterminated_block_comment_emits_warning(self):
        source, stripped, warnings = self.stripped_fixture(
            "bad_unterminated_block_comment.c"
        )

        self.assertEqual(source.count("\n"), stripped.count("\n"))
        self.assertEqual(1, len(warnings))
        self.assertEqual(
            "ES-SOURCE-UNTERMINATED-BLOCK-COMMENT", warnings[0]["rule_id"]
        )
        self.assertEqual("WARN", warnings[0]["severity"])
        self.assertIn("bad_unterminated_block_comment.c", warnings[0]["message"])



class TestStripperCodeRuns(unittest.TestCase):
    def test_complete_token_masking_preserves_crlf_and_unicode(self):
        import stripper as tool

        source = ('\u53d8\u91cf = "x\\"y"; // c\r\n'
                  'b = "z"; /* d\r\n'
                  'e */ f;\r\n')
        expected = ("\u53d8\u91cf = " + " " * 6 + "; " + " " * 5 + "\n"
                    + "b = " + " " * 3 + "; " + " " * 5 + "\n"
                    + " " * 5 + "f;\r\n")
        self.assertEqual(tool.strip_enforce_comments_and_strings(source, "example.c"),
                         (expected, []))

    def test_unterminated_masking_warning_and_physical_lines(self):
        import stripper as tool

        cases = [
            ('x = 1;\r\ny = "a\\"b\nstill\n',
             "x = 1;\r\ny = " + " " * 5 + "\n" + " " * 5 + "\n",
             tool.UNTERMINATED_STRING_RULE_ID, "string"),
            ("a = 1;\nb = 2; /* open\r\nmore\n",
             "a = 1;\nb = 2; " + " " * 8 + "\n" + " " * 4 + "\n",
             tool.UNTERMINATED_BLOCK_COMMENT_RULE_ID, "block comment"),
        ]
        for source, expected, rule, token in cases:
            with self.subTest(source=source):
                self.assertEqual(
                    tool.strip_enforce_comments_and_strings(source, "example.c"),
                    (expected, [tool.make_stripper_warning(rule, "example.c", token, 2)]),
                )

    def test_lone_slashes_and_carriage_return_in_code(self):
        import stripper as tool

        source = 'x = /;\ry = /"z"/;\n'
        self.assertEqual(tool.strip_enforce_comments_and_strings(source, "example.c"),
                         ("x = /;\ry = /" + " " * 3 + "/;\n", []))

    def test_generic_iterable_and_str_subclass_use_original_path(self):
        import re
        import stripper as tool

        class SourceText(str):
            pass

        pattern = re.compile(r'[/"\n]')
        starts = []

        class CountingBoundary:
            def search(self, text, start):
                starts.append(start)
                return pattern.search(text, start)

        for source in ('value = "ok"; // note\r\nnext = 1;\n',
                       'a = /;\rb = /"z"/;\n', 'x = "open\\"y\r\nstill\n'):
            expected = tool.strip_enforce_comments_and_strings(source, "example.c")
            for variant in (list(source), iter(source), SourceText(source)):
                starts.clear()
                with mock.patch.object(tool, "_BOUNDARY_RE", CountingBoundary(), create=True):
                    self.assertEqual(tool.strip_enforce_comments_and_strings(variant, "example.c"),
                                     expected)
                self.assertEqual(starts, [])

    def test_exact_string_skips_ordinary_code_runs(self):
        import re
        import stripper as tool

        source = 'abc def // xyz\nghi "qrs" /* tuv\nwxy */ end\n'
        pattern = re.compile(r'[/"\n]')
        starts = []

        class CountingBoundary:
            def search(self, text, start):
                starts.append(start)
                return pattern.search(text, start)

        with mock.patch.object(tool, "_BOUNDARY_RE", CountingBoundary(), create=True):
            result = tool.strip_enforce_comments_and_strings(source, "example.c")

        self.assertEqual(result, ("abc def " + " " * 6 + "\n"
                                  + "ghi " + " " * 12 + "\n"
                                  + " " * 6 + " end\n", []))
        self.assertEqual(starts, [0, 15, 24, 38])


class TestStripperLineComments(unittest.TestCase):
    def test_line_comment_lf_crlf_eof_and_short_comments(self):
        import stripper

        strip = stripper.strip_enforce_comments_and_strings
        for source, expected in (
                ("int a; // note\nint b;", "int a;" + " " * 8 + "\nint b;"),
                ("int a; // note\r\nint b;", "int a;" + " " * 9 + "\nint b;"),
                ("int a; // no newline", "int a;" + " " * 14),
                ("//", "  "), ("//x", "   "), ("//x\n", "   \n")):
            with self.subTest(source=source):
                self.assertEqual(strip(source), (expected, []))

    def test_line_comment_lf_restores_state_and_line_number(self):
        import stripper

        masked, warnings = stripper.strip_enforce_comments_and_strings("//a\n//b\n/*")
        self.assertEqual(masked, "   \n   \n  ")
        self.assertEqual([(w["rule_id"], w["line"]) for w in warnings],
                         [(stripper.UNTERMINATED_BLOCK_COMMENT_RULE_ID, 3)])

    def test_line_comment_mixed_with_escaped_string_and_block(self):
        import stripper

        source = 'var s = "a\\"//b"; // c "d"\nvar t = 1; /* x // y */'
        expected = ("var s = " + " " * 8 + "; " + " " * 8 + "\n"
                    + "var t = 1; " + " " * 12)
        self.assertEqual(stripper.strip_enforce_comments_and_strings(source),
                         (expected, []))

    def test_non_str_and_subclass_fallback_parity(self):
        import stripper

        class SubStr(str):
            pass

        source = 'a //bc\r\n"open'
        for candidate in (source, SubStr(source), list(source), iter(source)):
            masked, warnings = stripper.strip_enforce_comments_and_strings(candidate)
            self.assertEqual(masked, "a" + " " * 6 + "\n" + " " * 5)
            self.assertEqual([(w["rule_id"], w["line"]) for w in warnings],
                             [(stripper.UNTERMINATED_STRING_RULE_ID, 2)])

    def test_ordinary_comment_body_is_masked_in_one_slice(self):
        import stripper

        writes = []
        class TrackingList(list):
            def __setitem__(self, key, value):
                writes.append(key)
                super().__setitem__(key, value)

        with mock.patch.object(stripper, "list", TrackingList, create=True):
            result = stripper.strip_enforce_comments_and_strings("//ordinary\n")
        self.assertEqual(result, (" " * 10 + "\n", []))
        self.assertEqual(writes, [0, 1, slice(2, 10)])

class TestRvmat(unittest.TestCase):
    def test_super_shader_passes(self):
        exit_code, result = script_validator.run(
            [str(FIXTURES / "rvmat" / "ok_super_shader.rvmat")]
        )

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])

    def test_normalmapmacro_fails(self):
        fixture = FIXTURES / "rvmat" / "bad_normalmapmacro.rvmat"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[FAIL] bad_normalmapmacro.rvmat line 3: rvmat uses "
            "'shader = NormalMapMacro;'. Causes dedicated server crash at model "
            "load (pitfalls-advanced.md:99). Replace with 'shader = Super;'."
        )

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual("RVMAT-NO-NORMALMAPMACRO", result["errors"][0]["rule_id"])
        self.assertEqual("bad_normalmapmacro.rvmat", result["errors"][0]["file"])
        self.assertEqual(3, result["errors"][0]["line"])
        self.assertEqual(expected_message, result["errors"][0]["message"])

    def test_normalmapmacro_in_line_comment_passes(self):
        fixture = FIXTURES / "rvmat" / "ok_normalmapmacro_in_comment.rvmat"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])

    def test_normalmapmacro_with_trailing_comment_fails(self):
        fixture = FIXTURES / "rvmat" / "bad_normalmapmacro_with_trailing_comment.rvmat"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual(
            "RVMAT-NO-NORMALMAPMACRO", result["errors"][0]["rule_id"]
        )
        self.assertEqual(
            "bad_normalmapmacro_with_trailing_comment.rvmat",
            result["errors"][0]["file"],
        )
        self.assertEqual(3, result["errors"][0]["line"])

    def test_directory_with_rvmat_reports_errors(self):
        exit_code, result = script_validator.run([str(FIXTURES / "rvmat")])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(4, result["info"]["files_scanned"])
        self.assertEqual(2, len(result["errors"]))
        error_files = {error["file"] for error in result["errors"]}
        self.assertEqual(
            {
                "bad_normalmapmacro.rvmat",
                "bad_normalmapmacro_with_trailing_comment.rvmat",
            },
            error_files,
        )
        for error in result["errors"]:
            self.assertEqual("RVMAT-NO-NORMALMAPMACRO", error["rule_id"])


class TestEsNoDelete(unittest.TestCase):
    def test_no_delete_passes(self):
        fixture = FIXTURES / "es" / "ok_no_delete.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])

    def test_widget_unlink_does_not_trigger_delete_rule(self):
        fixture = FIXTURES / "es" / "ok_widget_unlink.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_delete_in_string_literal_still_passes_end_to_end(self):
        fixture = FIXTURES / "es" / "ok_delete_in_string_literal.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_delete_in_block_comment_still_passes_end_to_end(self):
        fixture = FIXTURES / "es" / "ok_delete_in_block_comment.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_delete_in_line_comment_still_passes_end_to_end(self):
        fixture = FIXTURES / "es" / "ok_delete_in_line_comment.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_unterminated_string_emits_warn_no_delete_finding(self):
        fixture = FIXTURES / "es" / "bad_unterminated_string.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual(
            "ES-SOURCE-UNTERMINATED-STRING", result["warnings"][0]["rule_id"]
        )

    def test_unterminated_block_comment_emits_warn_no_delete_finding(self):
        fixture = FIXTURES / "es" / "bad_unterminated_block_comment.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual(
            "ES-SOURCE-UNTERMINATED-BLOCK-COMMENT",
            result["warnings"][0]["rule_id"],
        )

    def test_directory_with_fail_and_warn_returns_fail(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = pathlib.Path(temp_dir)
            (temp_path / "bad_local_var_redeclare.c").write_text(
                "\n".join(
                    [
                        "class BadLocalFixture",
                        "{",
                        "    void Check(bool c)",
                        "    {",
                        "        if (c)",
                        "        {",
                        "            int x = 5;",
                        "        }",
                        "        else",
                        "        {",
                        "            int x = 10;",
                        "        }",
                        "    }",
                        "}",
                    ]
                ),
                encoding="utf-8",
            )
            (temp_path / "bad_unterminated_string.c").write_text(
                "\n".join(
                    [
                        "class BadStringFixture",
                        "{",
                        "    void Broken()",
                        "    {",
                        '        string value = "unterminated;',
                        "    }",
                        "}",
                    ]
                ),
                encoding="utf-8",
            )

            exit_code, result = script_validator.run([str(temp_path)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual(
            "ES-LOCAL-VAR-REDECLARE", result["errors"][0]["rule_id"]
        )
        self.assertGreaterEqual(len(result["warnings"]), 1)
        warning_rule_ids = {warning["rule_id"] for warning in result["warnings"]}
        self.assertIn("ES-SOURCE-UNTERMINATED-STRING", warning_rule_ids)
        self.assertEqual(2, result["info"]["files_scanned"])
        assert_standard_findings(self, result)


class TestEsEmptyIfdef(unittest.TestCase):
    def test_ifdef_with_statement_passes(self):
        fixture = FIXTURES / "es" / "ok_ifdef_with_statement.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_ifndef_with_statement_passes(self):
        fixture = FIXTURES / "es" / "ok_ifndef_with_statement.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    # Pipeline inbox dada: on DayZDiag 1.30.164289 a block holding only a
    # comment compiled and ran on server and client, so no crash is on record
    # and the rule warns.
    EMPTY_IFDEF_MEASURED = (
        "block contains no statements (comments do not count). Such blocks "
        "were reported to segfault, and no measurement shows it: on DayZDiag "
        "1.30.164289 a block holding only a comment compiled and ran on server "
        "and client, at file scope, in a class body and in a method body, with "
        "a macro DayZDiag defines and with one nobody defines "
        "(dayz-enforce-script-reference pitfalls-advanced.md, section 5). Not "
        "measured: a block with nothing at all inside, a retail build, DayZ "
        "1.29. Remove the block if it holds no code."
    )

    def test_empty_ifdef_with_comments_warns(self):
        fixture = FIXTURES / "es" / "bad_empty_ifdef_with_comments.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[WARN] bad_empty_ifdef_with_comments.c line 1: '#ifdef MY_MOD' "
            + self.EMPTY_IFDEF_MEASURED
        )

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual("ES-EMPTY-IFDEF", result["warnings"][0]["rule_id"])
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual("bad_empty_ifdef_with_comments.c", result["warnings"][0]["file"])
        self.assertEqual(1, result["warnings"][0]["line"])
        self.assertEqual(expected_message, result["warnings"][0]["message"])
        self.assertNotIn("Documented segfault", result["warnings"][0]["message"])

    def test_empty_ifndef_with_comments_warns(self):
        fixture = FIXTURES / "es" / "bad_empty_ifndef_with_comments.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[WARN] bad_empty_ifndef_with_comments.c line 1: '#ifndef SERVER' "
            + self.EMPTY_IFDEF_MEASURED
        )

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual("ES-EMPTY-IFDEF", result["warnings"][0]["rule_id"])
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual("bad_empty_ifndef_with_comments.c", result["warnings"][0]["file"])
        self.assertEqual(1, result["warnings"][0]["line"])
        self.assertEqual(expected_message, result["warnings"][0]["message"])

    def test_ifdef_nested_passes(self):
        fixture = FIXTURES / "es" / "ok_ifdef_nested.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_ifdef_with_unsupported_inner_passes_with_warning(self):
        fixture = FIXTURES / "es" / "ok_ifdef_with_unsupported_inner.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertGreaterEqual(len(result["warnings"]), 1)
        warning_rule_ids = {warning["rule_id"] for warning in result["warnings"]}
        self.assertIn("ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN", warning_rule_ids)

    def test_ifdef_empty_with_only_unsupported_passes_with_warning(self):
        fixture = FIXTURES / "es" / "bad_ifdef_empty_with_unsupported_only.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertGreaterEqual(len(result["warnings"]), 1)
        warning_rule_ids = {warning["rule_id"] for warning in result["warnings"]}
        self.assertIn("ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN", warning_rule_ids)

    def test_ifdef_unterminated_warns(self):
        fixture = FIXTURES / "es" / "warn_ifdef_unterminated.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual(
            "ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN", result["warnings"][0]["rule_id"]
        )
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual("warn_ifdef_unterminated.c", result["warnings"][0]["file"])
        self.assertEqual(1, result["warnings"][0]["line"])
        self.assertIn("unterminated #ifdef MY_MOD", result["warnings"][0]["message"])

    def test_endif_stray_warns(self):
        fixture = FIXTURES / "es" / "warn_endif_stray.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual(
            "ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN", result["warnings"][0]["rule_id"]
        )
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual("warn_endif_stray.c", result["warnings"][0]["file"])
        self.assertEqual(2, result["warnings"][0]["line"])
        self.assertIn("stray #endif without matching #ifdef", result["warnings"][0]["message"])


class TestEsCtxReadUnchecked(unittest.TestCase):
    def test_ctx_read_checked_passes(self):
        fixture = FIXTURES / "es" / "ok_ctx_read_checked.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_ctx_read_pattern_b_passes(self):
        fixture = FIXTURES / "es" / "ok_ctx_read_pattern_b.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_ctx_read_bool_local_passes(self):
        fixture = FIXTURES / "es" / "ok_ctx_read_bool_local.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_ctx_read_unchecked_onstoreload_fails(self):
        fixture = FIXTURES / "es" / "bad_ctx_read_unchecked_onstoreload.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[FAIL] bad_ctx_read_unchecked_onstoreload.c line 7: ctx.Read() "
            "return not checked inside OnStoreLoad (fail-closed context). "
            "Required: 'if (!ctx.Read(...)) return false;' (SKILL.md rule 18, "
            "networking.md:169). Silent corruption on truncated/corrupted packet."
        )

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual("ES-CTX-READ-UNCHECKED", result["errors"][0]["rule_id"])
        self.assertEqual("FAIL", result["errors"][0]["severity"])
        self.assertEqual(
            "bad_ctx_read_unchecked_onstoreload.c", result["errors"][0]["file"]
        )
        self.assertEqual(7, result["errors"][0]["line"])
        self.assertEqual(expected_message, result["errors"][0]["message"])

    def test_ctx_read_unchecked_multiline_signature_fails(self):
        fixture = FIXTURES / "es" / "bad_ctx_read_unchecked_onstoreload_multiline.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[FAIL] bad_ctx_read_unchecked_onstoreload_multiline.c line 10: "
            "ctx.Read() return not checked inside OnStoreLoad (fail-closed "
            "context). Required: 'if (!ctx.Read(...)) return false;' "
            "(SKILL.md rule 18, networking.md:169). Silent corruption on "
            "truncated/corrupted packet."
        )

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual("ES-CTX-READ-UNCHECKED", result["errors"][0]["rule_id"])
        self.assertEqual("FAIL", result["errors"][0]["severity"])
        self.assertEqual(
            "bad_ctx_read_unchecked_onstoreload_multiline.c",
            result["errors"][0]["file"],
        )
        self.assertEqual(10, result["errors"][0]["line"])
        self.assertEqual(expected_message, result["errors"][0]["message"])

    def test_ctx_read_unchecked_with_renamed_param_fails(self):
        fixture = FIXTURES / "es" / "bad_ctx_read_unchecked_with_renamed_param.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[FAIL] bad_ctx_read_unchecked_with_renamed_param.c line 7: "
            "ctx.Read() return not checked inside OnStoreLoad (fail-closed "
            "context). Required: 'if (!ctx.Read(...)) return false;' "
            "(SKILL.md rule 18, networking.md:169). Silent corruption on "
            "truncated/corrupted packet."
        )

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual("ES-CTX-READ-UNCHECKED", result["errors"][0]["rule_id"])
        self.assertEqual("FAIL", result["errors"][0]["severity"])
        self.assertEqual(
            "bad_ctx_read_unchecked_with_renamed_param.c",
            result["errors"][0]["file"],
        )
        self.assertEqual(7, result["errors"][0]["line"])
        self.assertEqual(expected_message, result["errors"][0]["message"])

    def test_ctx_read_unchecked_in_rpc_server_guard_fails(self):
        fixture = FIXTURES / "es" / "bad_ctx_read_unchecked_in_rpc.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[FAIL] bad_ctx_read_unchecked_in_rpc.c line 8: ctx.Read() return "
            "not checked inside OnRPC (fail-closed context). Required: "
            "'if (!ctx.Read(...)) return false;' (SKILL.md rule 18, "
            "networking.md:169). Silent corruption on truncated/corrupted packet."
        )

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual("ES-CTX-READ-UNCHECKED", result["errors"][0]["rule_id"])
        self.assertEqual("FAIL", result["errors"][0]["severity"])
        self.assertEqual("bad_ctx_read_unchecked_in_rpc.c", result["errors"][0]["file"])
        self.assertEqual(8, result["errors"][0]["line"])
        self.assertEqual(expected_message, result["errors"][0]["message"])

    def test_ctx_read_unchecked_in_rpc_outer_server_guard_fails(self):
        fixture = FIXTURES / "es" / "bad_ctx_read_unchecked_in_rpc_outer_server_guard.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[FAIL] bad_ctx_read_unchecked_in_rpc_outer_server_guard.c line 8: "
            "ctx.Read() return not checked inside OnRPC (fail-closed context). "
            "Required: 'if (!ctx.Read(...)) return false;' (SKILL.md rule 18, "
            "networking.md:169). Silent corruption on truncated/corrupted packet."
        )

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual("ES-CTX-READ-UNCHECKED", result["errors"][0]["rule_id"])
        self.assertEqual("FAIL", result["errors"][0]["severity"])
        self.assertEqual(
            "bad_ctx_read_unchecked_in_rpc_outer_server_guard.c",
            result["errors"][0]["file"],
        )
        self.assertEqual(8, result["errors"][0]["line"])
        self.assertEqual(expected_message, result["errors"][0]["message"])

    def test_ctx_read_unchecked_under_ifndef_server_warns(self):
        fixture = FIXTURES / "es" / "warn_ctx_read_unchecked_in_rpc_ifndef_server.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[WARN] warn_ctx_read_unchecked_in_rpc_ifndef_server.c line 8: "
            "ctx.Read() return not checked. Recommended: "
            "'if (!ctx.Read(...)) ...'."
        )

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual("ES-CTX-READ-UNCHECKED", result["warnings"][0]["rule_id"])
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual(
            "warn_ctx_read_unchecked_in_rpc_ifndef_server.c",
            result["warnings"][0]["file"],
        )
        self.assertEqual(8, result["warnings"][0]["line"])
        self.assertEqual(expected_message, result["warnings"][0]["message"])

    def test_ctx_read_unchecked_in_onvarsync_warns(self):
        fixture = FIXTURES / "es" / "warn_ctx_read_unchecked_in_onvarsync.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[WARN] warn_ctx_read_unchecked_in_onvarsync.c line 7: ctx.Read() "
            "return not checked. Recommended: 'if (!ctx.Read(...)) ...'."
        )

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual("ES-CTX-READ-UNCHECKED", result["warnings"][0]["rule_id"])
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual(
            "warn_ctx_read_unchecked_in_onvarsync.c", result["warnings"][0]["file"]
        )
        self.assertEqual(7, result["warnings"][0]["line"])
        self.assertEqual(expected_message, result["warnings"][0]["message"])

    def test_ctx_read_combined_condition_emits_unsupported_warning(self):
        fixture = FIXTURES / "es" / "warn_ctx_read_unchecked_combined_condition.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual(
            "ES-CTX-READ-UNSUPPORTED-PATTERN", result["warnings"][0]["rule_id"]
        )
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual(
            "warn_ctx_read_unchecked_combined_condition.c",
            result["warnings"][0]["file"],
        )
        self.assertEqual(7, result["warnings"][0]["line"])
        self.assertIn("combined condition", result["warnings"][0]["message"])

    def test_ctx_read_in_try_catch_emits_unsupported_warning(self):
        fixture = FIXTURES / "es" / "warn_ctx_read_in_try_catch.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual(
            "ES-CTX-READ-UNSUPPORTED-PATTERN", result["warnings"][0]["rule_id"]
        )
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual("warn_ctx_read_in_try_catch.c", result["warnings"][0]["file"])
        self.assertEqual(8, result["warnings"][0]["line"])
        self.assertIn("inside try/catch block", result["warnings"][0]["message"])

    def test_ctx_read_unchecked_in_rpc_no_guard_warns(self):
        fixture = FIXTURES / "es" / "warn_ctx_read_unchecked_in_rpc_no_guard.c"
        exit_code, result = script_validator.run([str(fixture)])
        expected_message = (
            "[WARN] warn_ctx_read_unchecked_in_rpc_no_guard.c line 7: ctx.Read() "
            "return not checked. Recommended: 'if (!ctx.Read(...)) ...'."
        )

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual("ES-CTX-READ-UNCHECKED", result["warnings"][0]["rule_id"])
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual(
            "warn_ctx_read_unchecked_in_rpc_no_guard.c",
            result["warnings"][0]["file"],
        )
        self.assertEqual(7, result["warnings"][0]["line"])
        self.assertEqual(expected_message, result["warnings"][0]["message"])


CONSTRUCTION = FIXTURES / "syncvar_construction"


class TestEsSyncvarContract(unittest.TestCase):
    def run_fixture(self, name, folder=FIXTURES / "es", vanilla=None, external=None):
        argv = [str(folder / name)]
        if vanilla is not None:
            argv += ["--vanilla-root", str(folder / vanilla)]
        if external is not None:
            argv += ["--external-scripts", str(folder / external)]
        return script_validator.run(argv)

    def assert_syncvar_passes(
        self, name, folder=FIXTURES / "es", vanilla=None, external=None
    ):
        exit_code, result = self.run_fixture(name, folder, vanilla, external)

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])

    def assert_syncvar_error(
        self,
        name,
        line_number,
        expected_message,
        folder=FIXTURES / "es",
        vanilla=None,
        external=None,
    ):
        exit_code, result = self.run_fixture(name, folder, vanilla, external)

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        self.assertEqual("ES-SYNCVAR-CONTRACT", result["errors"][0]["rule_id"])
        self.assertEqual("FAIL", result["errors"][0]["severity"])
        self.assertEqual(name, result["errors"][0]["file"])
        self.assertEqual(line_number, result["errors"][0]["line"])
        self.assertEqual(expected_message, result["errors"][0]["message"])

    def assert_syncvar_unsupported_warning(self, name, line_number, expected_text):
        exit_code, result = self.run_fixture(name)

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        matching = [
            warning
            for warning in result["warnings"]
            if warning["rule_id"] == "ES-SYNCVAR-UNSUPPORTED-PATTERN"
        ]
        self.assertEqual(1, len(matching))
        self.assertEqual("WARN", matching[0]["severity"])
        self.assertEqual(name, matching[0]["file"])
        self.assertEqual(line_number, matching[0]["line"])
        self.assertIn(expected_text, matching[0]["message"])

    def test_syncvar_full_contract_passes(self):
        self.assert_syncvar_passes("ok_syncvar_full.c")

    def test_syncvar_modded_class_passes(self):
        self.assert_syncvar_passes("ok_modded_class_syncvar.c")

    def test_syncvar_long_server_block_single_dirty_passes(self):
        self.assert_syncvar_passes("ok_syncvar_long_server_block.c")

    def test_syncvar_class_brace_next_line_passes(self):
        self.assert_syncvar_passes("ok_syncvar_class_brace_next_line.c")

    def test_syncvar_extends_class_passes(self):
        self.assert_syncvar_passes("ok_syncvar_extends_class.c")

    def test_syncvar_init_item_variables_passes(self):
        self.assert_syncvar_passes("ok_syncvar_init_item_variables.c")

    def test_syncvar_register_construction_sync_variables_passes(self):
        self.assert_syncvar_passes(
            "ok_syncvar_register_construction_sync_variables.c",
            CONSTRUCTION,
            "vanilla_130",
        )

    def test_syncvar_class_named_like_the_construction_hook_passes(self):
        self.assert_syncvar_passes(
            "ok_syncvar_register_construction_class_ctor.c",
            CONSTRUCTION,
            "vanilla_130",
        )

    def test_syncvar_construction_hook_after_a_brace_in_a_string_passes(self):
        self.assert_syncvar_passes(
            "ok_syncvar_register_construction_sync_variables.c",
            CONSTRUCTION,
            "vanilla_hook_after_brace_string",
        )

    def test_syncvar_construction_hook_of_a_class_derived_through_the_addon_passes(self):
        self.assert_syncvar_passes(
            "ok_syncvar_register_construction_addon_base.c",
            CONSTRUCTION,
            "vanilla_130",
        )

    def test_syncvar_construction_hook_of_a_class_with_an_unknown_base_passes(self):
        self.assert_syncvar_passes(
            "ok_syncvar_register_construction_unknown_base.c",
            CONSTRUCTION,
            "vanilla_130",
        )

    def test_syncvar_construction_hook_with_an_external_entityai_base_passes(self):
        self.assert_syncvar_passes(
            "ok_syncvar_register_construction_external_base.c",
            CONSTRUCTION,
            "vanilla_130",
            "external_entityai",
        )

    def test_syncvar_other_prefix_does_not_trigger_write_rule(self):
        self.assert_syncvar_passes("ok_syncvar_other_prefix.c")

    def test_syncvar_field_declaration_with_initializer_passes(self):
        self.assert_syncvar_passes("ok_syncvar_field_declaration_with_initializer.c")

    def test_syncvar_register_outside_constructor_fails(self):
        expected_message = (
            "[FAIL] bad_syncvar_register_outside_ctor.c line 6: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_outside_ctor.c", 6, expected_message
        )

    def test_syncvar_register_construction_helper_fails(self):
        expected_message = (
            "[FAIL] bad_syncvar_register_construction_helper.c line 12: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_construction_helper.c",
            12,
            expected_message,
            CONSTRUCTION,
            "vanilla_130",
        )

    def test_syncvar_own_register_construction_override_fails_on_1_29(self):
        expected_message = (
            "[FAIL] bad_syncvar_register_construction_own_hook.c line 19: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_construction_own_hook.c",
            19,
            expected_message,
            CONSTRUCTION,
            "vanilla_129",
        )

    def test_syncvar_own_register_construction_override_fails_on_1_30(self):
        # Inbox fb-20261017-210745-6b76: on 1.30 the override passed, though
        # SyncVarOwnHookFixture does not derive from EntityAI.
        expected_message = (
            "[FAIL] bad_syncvar_register_construction_own_hook.c line 19: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_construction_own_hook.c",
            19,
            expected_message,
            CONSTRUCTION,
            "vanilla_130",
        )

    def test_syncvar_construction_hook_with_an_external_foreign_base_fails_on_1_30(self):
        # Codex review of #121 (Y1): the base class is only in an
        # --external-scripts root, and does not derive from EntityAI.
        expected_message = (
            "[FAIL] bad_syncvar_register_construction_external_base.c line 7: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_construction_external_base.c",
            7,
            expected_message,
            CONSTRUCTION,
            "vanilla_130",
            "external_own_hook",
        )

    def test_syncvar_register_construction_override_fails_without_vanilla(self):
        expected_message = (
            "[FAIL] bad_syncvar_register_construction_own_hook.c line 19: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_construction_own_hook.c",
            19,
            expected_message,
            CONSTRUCTION,
        )

    def test_syncvar_own_register_construction_override_fails_on_a_string(self):
        expected_message = (
            "[FAIL] bad_syncvar_register_construction_own_hook.c line 19: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_construction_own_hook.c",
            19,
            expected_message,
            CONSTRUCTION,
            "vanilla_hook_string",
        )

    def test_syncvar_own_register_construction_override_fails_on_a_field(self):
        expected_message = (
            "[FAIL] bad_syncvar_register_construction_own_hook.c line 19: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_construction_own_hook.c",
            19,
            expected_message,
            CONSTRUCTION,
            "vanilla_hook_field",
        )

    def test_syncvar_register_construction_override_with_parameters_fails(self):
        expected_message = (
            "[FAIL] bad_syncvar_register_construction_with_parameters.c line 12: "
            "RegisterNetSyncVariable*('m_X') called outside constructor. "
            "SyncVars must register in constructor (networking.md:42)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_register_construction_with_parameters.c",
            12,
            expected_message,
            CONSTRUCTION,
            "vanilla_130",
        )

    def test_syncvar_write_without_dirty_fails(self):
        expected_message = (
            "[FAIL] bad_syncvar_write_no_dirty.c line 12: SyncVar 'm_X' "
            "assigned inside '#ifdef SERVER' but missing 'SetSynchDirty()' "
            "in the same block. Clients won't see the change (networking.md:59)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_write_no_dirty.c", 12, expected_message
        )

    def test_syncvar_dirty_in_other_method_does_not_cover_write(self):
        expected_message = (
            "[FAIL] bad_syncvar_dirty_in_other_method.c line 17: SyncVar 'm_X' "
            "assigned inside '#ifdef SERVER' but missing 'SetSynchDirty()' "
            "in the same block. Clients won't see the change (networking.md:59)."
        )

        self.assert_syncvar_error(
            "bad_syncvar_dirty_in_other_method.c", 17, expected_message
        )

    def test_syncvar_template_class_warns_unknown(self):
        exit_code, result = self.run_fixture("warn_syncvar_class_template.c")
        expected_message = (
            "[WARN] warn_syncvar_class_template.c line 1: class declaration not "
            "recognized; SyncVar checks skipped for this block (rule_id: "
            "ES-SYNCVAR-CLASS-UNKNOWN)."
        )

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        self.assertEqual(
            "ES-SYNCVAR-CLASS-UNKNOWN", result["warnings"][0]["rule_id"]
        )
        self.assertEqual("WARN", result["warnings"][0]["severity"])
        self.assertEqual("warn_syncvar_class_template.c", result["warnings"][0]["file"])
        self.assertEqual(1, result["warnings"][0]["line"])
        self.assertEqual(expected_message, result["warnings"][0]["message"])

    def test_syncvar_else_branch_warns_unsupported(self):
        self.assert_syncvar_unsupported_warning(
            "bad_syncvar_in_else_branch.c",
            14,
            "unsupported preprocessor branch",
        )

    def test_syncvar_alternative_guard_warns_unsupported(self):
        self.assert_syncvar_unsupported_warning(
            "warn_syncvar_alternative_guard.c",
            13,
            "alternative guard 'if (GetGame().IsServer())'",
        )

    def test_syncvar_ggame_is_server_warns_unsupported(self):
        self.assert_syncvar_unsupported_warning(
            "warn_syncvar_ggame_is_server.c",
            13,
            "alternative guard",
        )

    def test_syncvar_generic_return_method_warns_unsupported(self):
        self.assert_syncvar_unsupported_warning(
            "warn_syncvar_method_generic_return.c",
            12,
            "method enclosing the assignment could not be parsed",
        )


class TestEsIntMinCompare(unittest.TestCase):
    def test_no_int_min_compare_passes(self):
        fixture = FIXTURES / "es" / "ok_int_min_no_compare.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])

    def test_int_min_symbolic_warns(self):
        fixture = FIXTURES / "es" / "warn_int_min_compare_symbolic.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-INT-MIN-COMPARISON", warning["rule_id"])
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual("warn_int_min_compare_symbolic.c", warning["file"])
        self.assertEqual(5, warning["line"])
        self.assertIn("int.MIN", warning["message"])
        self.assertIn("pitfalls-advanced.md:5-14", warning["message"])
        assert_standard_findings(self, result)

    def test_int_min_literal_warns(self):
        fixture = FIXTURES / "es" / "warn_int_min_compare_literal.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-INT-MIN-COMPARISON", warning["rule_id"])
        self.assertEqual("warn_int_min_compare_literal.c", warning["file"])
        self.assertEqual(5, warning["line"])
        assert_standard_findings(self, result)

    def test_int_min_inside_string_literal_passes(self):
        fixture = FIXTURES / "es" / "ok_int_min_string_literal.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])


class TestEsGettypeExactMatch(unittest.TestCase):
    def test_iskindof_passes(self):
        fixture = FIXTURES / "es" / "ok_gettype_iskindof.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])

    def test_gettype_enum_compare_passes(self):
        fixture = FIXTURES / "es" / "ok_gettype_enum_compare.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])

    def test_gettype_not_equal_warns(self):
        fixture = FIXTURES / "es" / "warn_gettype_equality.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-GETTYPE-EXACT-MATCH", warning["rule_id"])
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual("warn_gettype_equality.c", warning["file"])
        self.assertEqual(5, warning["line"])
        self.assertIn("IsKindOf", warning["message"])
        self.assertIn("rules 31-32", warning["message"])
        assert_standard_findings(self, result)

    def test_gettype_equal_warns(self):
        fixture = FIXTURES / "es" / "warn_gettype_equality_eq.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-GETTYPE-EXACT-MATCH", warning["rule_id"])
        self.assertEqual("warn_gettype_equality_eq.c", warning["file"])
        self.assertEqual(5, warning["line"])
        assert_standard_findings(self, result)

    def test_gettype_typename_uppercase_warns(self):
        fixture = FIXTURES / "es" / "warn_gettype_typename_uppercase.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-GETTYPE-EXACT-MATCH", warning["rule_id"])
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual("warn_gettype_typename_uppercase.c", warning["file"])
        self.assertEqual(5, warning["line"])
        assert_standard_findings(self, result)

    def test_gettype_inside_string_literal_passes(self):
        fixture = FIXTURES / "es" / "ok_gettype_in_string.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])


class TestEsLayoutPathPboprefix(unittest.TestCase):
    def test_layout_path_match_passes(self):
        addon_root = FIXTURES / "layout_pboprefix" / "ok_match"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(2, result["info"]["files_scanned"])

    def test_layout_path_mismatch_fails(self):
        addon_root = FIXTURES / "layout_pboprefix" / "bad_mismatch"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("ES-LAYOUT-PATH-PBOPREFIX-MISMATCH", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual("dialog.c", error["file"])
        self.assertEqual(5, error["line"])
        self.assertIn("SimpleGroup", error["message"])
        self.assertIn("LFPG_Territory", error["message"])
        self.assertIn("rule 34", error["message"])
        assert_standard_findings(self, result)

    def test_no_pboprefix_skips_check(self):
        # When $PBOPREFIX$ is missing, the check is skipped silently — phase 1
        # does not bootstrap the prefix from other sources. The .c file uses a
        # layout path that would normally fail; without the prefix anchor, the
        # detector returns no findings.
        addon_root = FIXTURES / "layout_pboprefix" / "ok_no_prefix"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])

    def test_message_that_names_a_layout_is_not_a_path(self):
        # A Print after a failed CreateWidgets names the layout in a message
        # (inbox 22f2). The message is not judged, the path beside it is.
        from detectors.es_layout_path_pboprefix import check_es_layout_path_pboprefix

        addon_root = FIXTURES / "layout_pboprefix" / "ok_message_names_layout"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

        source = (addon_root / "dialog.c").read_text(encoding="utf-8")
        errors = check_es_layout_path_pboprefix(source, "dialog.c", "OtherGroup")
        self.assertEqual([9], [error["line"] for error in errors])

class TestLayoutLeafMissingBraces(unittest.TestCase):
    # LAYOUT-LEAF-MISSING-BRACES is quarantined (BUG-029): a leaf widget
    # without a child { } block is valid Enfusion layout syntax. The detector
    # file remains on disk but is not imported or called. These tests assert
    # the run loop no longer emits that rule, including on the former
    # "bad_*" fixtures that the false rule used to fail.

    def run_layout_fixture(self, fixture_name):
        fixture = FIXTURES / "layout_braces" / fixture_name
        return script_validator.run([str(fixture)])

    def assert_layout_passes(self, fixture_name):
        exit_code, result = self.run_layout_fixture(fixture_name)

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, result["info"]["files_scanned"])
        assert_standard_findings(self, result)

    def test_leaf_with_empty_braces_passes(self):
        self.assert_layout_passes("ok_leaf_with_empty_braces.layout")

    def test_leaf_missing_braces_is_valid_syntax(self):
        self.assert_layout_passes("bad_leaf_missing_braces.layout")

    def test_inline_widget_passes(self):
        self.assert_layout_passes("ok_inline_widget.layout")

    def test_inline_missing_braces_is_valid_syntax(self):
        self.assert_layout_passes("bad_inline_missing_braces.layout")

    def test_fp_traps_pass(self):
        for fixture_name in (
            "ok_nested_widgets.layout",
            "ok_scriptparams_double_block.layout",
            "ok_string_with_brace_literal.layout",
        ):
            with self.subTest(fixture_name=fixture_name):
                self.assert_layout_passes(fixture_name)

class TestEsRefAutoptrCombined(unittest.TestCase):
    def test_separate_qualifiers_and_generics_pass(self):
        fixture = FIXTURES / "es" / "ok_ref_autoptr_generics.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_ref_autoptr_combined_warns(self):
        fixture = FIXTURES / "es" / "warn_ref_autoptr_combined.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-REF-AUTOPTR-COMBINED", warning["rule_id"])
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual("warn_ref_autoptr_combined.c", warning["file"])
        self.assertEqual(3, warning["line"])
        self.assertIn("SKILL.md:38", warning["message"])
        assert_standard_findings(self, result)

    def test_autoptr_ref_combined_warns(self):
        fixture = FIXTURES / "es" / "warn_autoptr_ref_combined.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-REF-AUTOPTR-COMBINED", warning["rule_id"])
        self.assertEqual("warn_autoptr_ref_combined.c", warning["file"])
        self.assertEqual(3, warning["line"])
        assert_standard_findings(self, result)


class TestEsOnMouseLeaveParamCount(unittest.TestCase):
    def test_four_param_declaration_and_calls_pass(self):
        fixture = FIXTURES / "es" / "ok_onmouseleave_signature.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_three_param_declaration_warns(self):
        fixture = FIXTURES / "es" / "warn_onmouseleave_3params.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-ONMOUSELEAVE-PARAM-COUNT", warning["rule_id"])
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual("warn_onmouseleave_3params.c", warning["file"])
        self.assertEqual(3, warning["line"])
        self.assertIn("SKILL.md:635", warning["message"])
        assert_standard_findings(self, result)

    def test_delegate_class_without_handler_base_passes(self):
        fixture = FIXTURES / "es" / "ok_onmouseleave_delegate_3params.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_three_param_multiline_declaration_warns(self):
        fixture = FIXTURES / "es" / "warn_onmouseleave_3params_multiline.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-ONMOUSELEAVE-PARAM-COUNT", warning["rule_id"])
        self.assertEqual(
            "warn_onmouseleave_3params_multiline.c", warning["file"]
        )
        self.assertEqual(3, warning["line"])
        assert_standard_findings(self, result)


class TestEsRegisterRecipesTypo(unittest.TestCase):
    def test_correct_double_i_hook_passes(self):
        fixture = FIXTURES / "es" / "ok_registerrecipies_correct.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_override_single_i_fails(self):
        fixture = FIXTURES / "es" / "bad_registerrecipes_override.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual([], result["warnings"])
        error = result["errors"][0]
        self.assertEqual("ES-REGISTERRECIPES-TYPO", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual("bad_registerrecipes_override.c", error["file"])
        self.assertEqual(3, error["line"])
        self.assertIn("RegisterRecipies", error["message"])
        assert_standard_findings(self, result)

    def test_plain_single_i_warns(self):
        fixture = FIXTURES / "es" / "warn_registerrecipes_plain.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("ES-REGISTERRECIPES-TYPO", warning["rule_id"])
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual(3, warning["line"])
        self.assertIn("silently not registered", warning["message"])
        assert_standard_findings(self, result)


class TestEsNonexistentMethod(unittest.TestCase):
    def test_verified_alternatives_pass(self):
        fixture = FIXTURES / "es" / "ok_nonexistent_method_alternatives.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_nonexistent_method_calls_fail(self):
        fixture = FIXTURES / "es" / "bad_nonexistent_method_call.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(3, len(result["errors"]))
        by_line = {error["line"]: error for error in result["errors"]}
        self.assertEqual({5, 6, 11}, set(by_line.keys()))
        for error in result["errors"]:
            self.assertEqual("ES-NONEXISTENT-METHOD", error["rule_id"])
            self.assertEqual("FAIL", error["severity"])
        self.assertIn("InsertIngredient", by_line[5]["message"])
        self.assertIn("SetIsCacheable", by_line[6]["message"])
        self.assertIn("DamageSystem.ExplosionDamage", by_line[11]["message"])
        assert_standard_findings(self, result)

    def test_mod_declared_homonym_passes(self):
        fixture = FIXTURES / "es" / "ok_nonexistent_method_declared.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])


class TestEsRespawnEquipOnClientRespawnEvent(unittest.TestCase):
    def test_kill_only_respawn_and_newevent_equip_pass(self):
        fixture = FIXTURES / "es" / "ok_onclientrespawn_kill_only.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_equip_in_respawn_event_warns(self):
        fixture = FIXTURES / "es" / "warn_onclientrespawn_equip.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(2, len(result["warnings"]))
        by_line = {warning["line"]: warning for warning in result["warnings"]}
        self.assertEqual({6, 7}, set(by_line.keys()))
        for warning in result["warnings"]:
            self.assertEqual(
                "ES-RESPAWN-EQUIP-IN-ONCLIENTRESPAWNEVENT", warning["rule_id"]
            )
            self.assertEqual("WARN", warning["severity"])
        self.assertIn("CreateInInventory", by_line[6]["message"])
        self.assertIn("CreateAttachment", by_line[7]["message"])
        self.assertIn("OnClientNewEvent", by_line[6]["message"])
        assert_standard_findings(self, result)


class TestFullCorpus(unittest.TestCase):
    def test_full_es_corpus_consolidated_json(self):
        exit_code, result = script_validator.run([str(FIXTURES / "es")])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(103, result["info"]["files_scanned"])
        assert_standard_findings(self, result)

        observed_errors = {
            (finding["rule_id"], pathlib.Path(finding["file"]).name)
            for finding in result["errors"]
        }
        observed_warnings = {
            (finding["rule_id"], pathlib.Path(finding["file"]).name)
            for finding in result["warnings"]
        }

        expected_errors = {
            ("ES-CTX-READ-UNCHECKED", "bad_ctx_read_unchecked_in_rpc.c"),
            (
                "ES-CTX-READ-UNCHECKED",
                "bad_ctx_read_unchecked_in_rpc_outer_server_guard.c",
            ),
            ("ES-CTX-READ-UNCHECKED", "bad_ctx_read_unchecked_onstoreload.c"),
            (
                "ES-CTX-READ-UNCHECKED",
                "bad_ctx_read_unchecked_onstoreload_multiline.c",
            ),
            (
                "ES-CTX-READ-UNCHECKED",
                "bad_ctx_read_unchecked_with_renamed_param.c",
            ),
            ("ES-SYNCVAR-CONTRACT", "bad_syncvar_dirty_in_other_method.c"),
            ("ES-SYNCVAR-CONTRACT", "bad_syncvar_register_outside_ctor.c"),
            ("ES-SYNCVAR-CONTRACT", "bad_syncvar_write_no_dirty.c"),
            ("ES-LOCAL-VAR-REDECLARE", "bad_local_var_redeclare_sibling.c"),
            ("ES-LOCAL-VAR-REDECLARE", "bad_local_var_redeclare_nested_for.c"),
            ("ES-MEMBER-REDECLARE-BASE", "bad_member_redeclare_base.c"),
            ("ES-OVERRIDE-PARAM-NAME-MISMATCH", "bad_override_param_mismatch.c"),
            ("ES-METHOD-NAME-COLLIDES-VANILLA-CLASS", "bad_method_name_collides.c"),
            ("ES-REGISTERRECIPES-TYPO", "bad_registerrecipes_override.c"),
            ("ES-NONEXISTENT-METHOD", "bad_nonexistent_method_call.c"),
            (
                "ES-OVERRIDE-OF-PLATFORM-GATED-METHOD",
                "bad_override_platform_gated.c",
            ),
        }
        expected_warnings = {
            ("ES-EMPTY-IFDEF", "bad_empty_ifdef_with_comments.c"),
            ("ES-EMPTY-IFDEF", "bad_empty_ifndef_with_comments.c"),
            ("ES-SOURCE-UNTERMINATED-BLOCK-COMMENT", "bad_unterminated_block_comment.c"),
            ("ES-SOURCE-UNTERMINATED-STRING", "bad_unterminated_string.c"),
            (
                "ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN",
                "bad_ifdef_empty_with_unsupported_only.c",
            ),
            ("ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN", "bad_syncvar_in_else_branch.c"),
            ("ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN", "ok_ifdef_with_unsupported_inner.c"),
            ("ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN", "warn_endif_stray.c"),
            ("ES-EMPTY-IFDEF-UNSUPPORTED-PATTERN", "warn_ifdef_unterminated.c"),
            (
                "ES-CTX-READ-UNSUPPORTED-PATTERN",
                "warn_ctx_read_unchecked_combined_condition.c",
            ),
            ("ES-CTX-READ-UNSUPPORTED-PATTERN", "warn_ctx_read_in_try_catch.c"),
            ("ES-CTX-READ-UNCHECKED", "warn_ctx_read_unchecked_in_onvarsync.c"),
            (
                "ES-CTX-READ-UNCHECKED",
                "warn_ctx_read_unchecked_in_rpc_ifndef_server.c",
            ),
            ("ES-CTX-READ-UNCHECKED", "warn_ctx_read_unchecked_in_rpc_no_guard.c"),
            ("ES-SYNCVAR-CLASS-UNKNOWN", "warn_syncvar_class_template.c"),
            ("ES-SYNCVAR-UNSUPPORTED-PATTERN", "bad_syncvar_in_else_branch.c"),
            ("ES-SYNCVAR-UNSUPPORTED-PATTERN", "warn_syncvar_alternative_guard.c"),
            (
                "ES-SYNCVAR-UNSUPPORTED-PATTERN",
                "warn_syncvar_method_generic_return.c",
            ),
            ("ES-INT-MIN-COMPARISON", "warn_int_min_compare_symbolic.c"),
            ("ES-INT-MIN-COMPARISON", "warn_int_min_compare_literal.c"),
            ("ES-GETTYPE-EXACT-MATCH", "warn_gettype_equality.c"),
            ("ES-GETTYPE-EXACT-MATCH", "warn_gettype_equality_eq.c"),
            ("ES-GETTYPE-EXACT-MATCH", "warn_gettype_typename_uppercase.c"),
            ("ES-REF-AUTOPTR-COMBINED", "warn_ref_autoptr_combined.c"),
            ("ES-REF-AUTOPTR-COMBINED", "warn_autoptr_ref_combined.c"),
            ("ES-ONMOUSELEAVE-PARAM-COUNT", "warn_onmouseleave_3params.c"),
            (
                "ES-ONMOUSELEAVE-PARAM-COUNT",
                "warn_onmouseleave_3params_multiline.c",
            ),
            ("ES-REGISTERRECIPES-TYPO", "warn_registerrecipes_plain.c"),
            (
                "ES-RESPAWN-EQUIP-IN-ONCLIENTRESPAWNEVENT",
                "warn_onclientrespawn_equip.c",
            ),
        }

        self.assertTrue(expected_errors.issubset(observed_errors))
        self.assertTrue(expected_warnings.issubset(observed_warnings))


class TestEsLocalVarRedeclare(unittest.TestCase):
    def test_sibling_redeclare_fails(self):
        fixture = FIXTURES / "es" / "bad_local_var_redeclare_sibling.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("ES-LOCAL-VAR-REDECLARE", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual("bad_local_var_redeclare_sibling.c", error["file"])
        self.assertEqual(11, error["line"])
        self.assertIn("multiple declaration", error["message"])
        assert_standard_findings(self, result)

    def test_nested_for_shadow_fails(self):
        fixture = FIXTURES / "es" / "bad_local_var_redeclare_nested_for.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        self.assertEqual("ES-LOCAL-VAR-REDECLARE", result["errors"][0]["rule_id"])
        self.assertEqual(6, result["errors"][0]["line"])
        assert_standard_findings(self, result)

    def test_hoisted_single_declaration_passes(self):
        fixture = FIXTURES / "es" / "ok_local_var_hoisted.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_same_name_distinct_methods_passes(self):
        fixture = FIXTURES / "es" / "ok_local_var_distinct_methods.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_sequential_for_loops_pass(self):
        fixture = FIXTURES / "es" / "ok_local_var_sequential_for.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_ifdef_else_same_name_is_not_redeclare(self):
        fixture = FIXTURES / "es" / "ok_local_var_ifdef_else.c"
        exit_code, result = script_validator.run([str(fixture)])

        redeclare = [
            error
            for error in result["errors"]
            if error["rule_id"] == "ES-LOCAL-VAR-REDECLARE"
        ]
        self.assertEqual([], redeclare)
        assert_standard_findings(self, result)


class TestEsMemberRedeclareBase(unittest.TestCase):
    def test_member_redeclare_fails(self):
        fixture = FIXTURES / "es" / "bad_member_redeclare_base.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("ES-MEMBER-REDECLARE-BASE", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual(3, error["line"])
        self.assertIn("m_NoiseSystem", error["message"])
        assert_standard_findings(self, result)

    def test_distinct_member_name_passes(self):
        fixture = FIXTURES / "es" / "ok_member_distinct_name.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_unknown_base_passes(self):
        fixture = FIXTURES / "es" / "ok_member_unknown_base.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])


class TestEsOverrideParamNameMismatch(unittest.TestCase):
    def test_param_name_mismatch_fails(self):
        fixture = FIXTURES / "es" / "bad_override_param_mismatch.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("ES-OVERRIDE-PARAM-NAME-MISMATCH", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual(3, error["line"])
        self.assertIn("action_data", error["message"])
        assert_standard_findings(self, result)

    def test_param_name_match_passes(self):
        fixture = FIXTURES / "es" / "ok_override_param_match.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_unknown_override_method_passes(self):
        fixture = FIXTURES / "es" / "ok_override_unknown_method.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])


class TestEsConfigNestedOverride(unittest.TestCase):
    def test_missing_forward_ref_fails(self):
        addon_root = FIXTURES / "config_nested" / "bad"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual(
            "ES-CONFIG-NESTED-OVERRIDE-NO-FORWARDREF", error["rule_id"]
        )
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual(14, error["line"])
        self.assertIn("SimulationModule", error["message"])
        assert_standard_findings(self, result)

    def test_with_forward_ref_passes(self):
        addon_root = FIXTURES / "config_nested" / "ok"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])


class TestEsInputsXmlNotRegistered(unittest.TestCase):
    def test_inputs_xml_present_unregistered_fails(self):
        addon_root = FIXTURES / "config_inputs" / "bad_missing"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        error = next(
            e for e in result["errors"]
            if e["rule_id"] == "CONFIG-INPUTS-XML-NOT-REGISTERED"
        )
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual(1, error["line"])
        assert_standard_findings(self, result)

    def test_inputs_xml_registered_passes(self):
        addon_root = FIXTURES / "config_inputs" / "ok_registered"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_no_inputs_xml_passes(self):
        addon_root = FIXTURES / "config_inputs" / "ok_no_inputs_xml"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])


class TestEsAttachmentsCompoundAppendCrossPbo(unittest.TestCase):
    def test_crosspbo_append_warns(self):
        addon_root = FIXTURES / "config_attachments" / "bad"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        warning = next(
            w for w in result["warnings"]
            if w["rule_id"] == "ES-ATTACHMENTS-COMPOUND-APPEND-CROSSPBO"
        )
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual(6, warning["line"])
        assert_standard_findings(self, result)

    def test_full_list_passes(self):
        addon_root = FIXTURES / "config_attachments" / "ok_full_list"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["warnings"])

    def test_same_pbo_parent_passes(self):
        addon_root = FIXTURES / "config_attachments" / "ok_same_pbo"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["warnings"])


class TestPdrivePathRvmat(unittest.TestCase):
    def test_relative_path_passes(self):
        fixture = FIXTURES / "pdrive" / "ok_relative_path.rvmat"
        exit_code, result = script_validator.run([str(fixture)])
        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_pdrive_path_warns(self):
        fixture = FIXTURES / "pdrive" / "bad_pdrive_path.rvmat"
        exit_code, result = script_validator.run([str(fixture)])
        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(result["warnings"]))
        warning = result["warnings"][0]
        self.assertEqual("RVMAT-PDRIVE-PATH", warning["rule_id"])
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual("bad_pdrive_path.rvmat", warning["file"])
        self.assertEqual(3, warning["line"])
        assert_standard_findings(self, result)

    def test_pdrive_in_comment_passes(self):
        fixture = FIXTURES / "pdrive" / "ok_pdrive_in_comment.rvmat"
        exit_code, result = script_validator.run([str(fixture)])
        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["warnings"])


class TestPdrivePathConfig(unittest.TestCase):
    def test_pdrive_path_warns(self):
        addon_root = FIXTURES / "pdrive" / "config_bad"
        exit_code, result = script_validator.run([str(addon_root)])
        self.assertEqual(2, exit_code)
        self.assertEqual("WARN", result["status"])
        self.assertEqual([], result["errors"])
        warning = next(
            w for w in result["warnings"] if w["rule_id"] == "CONFIG-PDRIVE-PATH"
        )
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual(5, warning["line"])
        assert_standard_findings(self, result)

    def test_relative_path_passes(self):
        addon_root = FIXTURES / "pdrive" / "config_ok"
        exit_code, result = script_validator.run([str(addon_root)])
        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])


class TestEsInputsXmlWrongRoot(unittest.TestCase):
    def test_wrong_root_fails(self):
        addon_root = FIXTURES / "inputs_root" / "bad"
        exit_code, result = script_validator.run([str(addon_root)])
        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        error = next(
            e for e in result["errors"]
            if e["rule_id"] == "CONFIG-INPUTS-XML-WRONG-ROOT"
        )
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual(1, error["line"])
        self.assertEqual("inputs.xml", error["file"])
        self.assertIn("modded_inputs", error["message"])
        assert_standard_findings(self, result)

    def test_correct_root_passes(self):
        addon_root = FIXTURES / "inputs_root" / "ok"
        exit_code, result = script_validator.run([str(addon_root)])
        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])

    def test_non_inputs_xml_ignored(self):
        addon_root = FIXTURES / "inputs_root" / "ok_other_xml"
        exit_code, result = script_validator.run([str(addon_root)])
        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])


class TestLayoutXmlFormat(unittest.TestCase):
    def test_brace_layout_passes(self):
        fixture = FIXTURES / "layout_xml" / "ok_brace.layout"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_xml_layout_fails(self):
        fixture = FIXTURES / "layout_xml" / "bad_xml.layout"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("LAYOUT-XML-FORMAT", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual("bad_xml.layout", error["file"])
        self.assertEqual(1, error["line"])
        self.assertIn("XML", error["message"])
        assert_standard_findings(self, result)


    def test_xml_prefix_is_not_always_an_xml_declaration(self):
        cases = (
            ('<?xml-stylesheet type="text/xsl" href="layout.xsl"?>\n<root/>', False),
            ('<?xml-model href="layout.rng"?>\n<root/>', False),
            ('<?xml version="1.0"?>\n<root/>', True),
            ('<?XML version="1.0"?>\n<root/>', True),
            ('<?xml', True),
            ('<?xml?>', True),
            ('<GUI>', True),
        )
        with tempfile.TemporaryDirectory() as work:
            path = pathlib.Path(work) / "probe.layout"
            for source, expected in cases:
                with self.subTest(source=source):
                    path.write_text("// fixture\n" + source, encoding="utf-8")
                    code, result = script_validator.run([str(path)])
                    errors = [(e["rule_id"], e["line"]) for e in result["errors"]]
                    self.assertEqual(errors, [("LAYOUT-XML-FORMAT", 2)] if expected else [])
                    self.assertEqual(code, int(expected))


class TestEsLayoutFileMissing(unittest.TestCase):
    def test_present_layout_passes(self):
        addon_root = FIXTURES / "layout_file_missing" / "ok_present"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(2, result["info"]["files_scanned"])

    def test_missing_layout_fails(self):
        addon_root = FIXTURES / "layout_file_missing" / "bad_missing"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("ES-LAYOUT-FILE-MISSING", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual("dialog.c", error["file"])
        self.assertEqual(5, error["line"])
        self.assertIn("my_dialog.layout", error["message"])
        assert_standard_findings(self, result)

    def test_no_prefix_skips(self):
        addon_root = FIXTURES / "layout_file_missing" / "ok_no_prefix"
        exit_code, result = script_validator.run([str(addon_root)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])


class TestEsMethodNameCollidesVanillaClass(unittest.TestCase):
    def test_safe_method_name_passes(self):
        fixture = FIXTURES / "es" / "ok_method_name_safe.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_collision_fails(self):
        fixture = FIXTURES / "es" / "bad_method_name_collides.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("ES-METHOD-NAME-COLLIDES-VANILLA-CLASS", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual("bad_method_name_collides.c", error["file"])
        self.assertEqual(3, error["line"])
        self.assertIn("LogManager", error["message"])
        assert_standard_findings(self, result)


class TestEsOverrideOfPlatformGatedMethod(unittest.TestCase):
    def test_unguarded_override_fails(self):
        fixture = FIXTURES / "es" / "bad_override_platform_gated.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual([], result["warnings"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual(
            "ES-OVERRIDE-OF-PLATFORM-GATED-METHOD", error["rule_id"]
        )
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual("bad_override_platform_gated.c", error["file"])
        self.assertEqual(3, error["line"])
        self.assertIn("GetConsoleToolbarText", error["message"])
        self.assertIn("PLATFORM_CONSOLE", error["message"])
        assert_standard_findings(self, result)

    def test_guarded_override_passes(self):
        fixture = FIXTURES / "es" / "ok_override_platform_gated.c"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])
        self.assertEqual([], result["warnings"])

    def test_other_class_override_passes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "ok_other_class.c"
            path.write_text(
                "class WidgetHost\n"
                "{\n"
                "    override string GetConsoleToolbarText()\n"
                "    {\n"
                "        return \"\";\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            exit_code, result = script_validator.run([str(path)])

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["errors"])



class TerseOutputTests(unittest.TestCase):
    """The verdict must be the FIRST line: a reader that stops there has the answer."""

    def test_pass_is_a_single_line(self):
        _code, result = script_validator.run([str(FIXTURES / "empty")])
        terse = script_validator.format_terse(result)

        self.assertEqual("PASS", terse)

    def test_verdict_leads_and_counts_are_summarised(self):
        result = {
            "status": "FAIL",
            "errors": [{"rule_id": "ES-NO-DELETE", "message": "boom"}],
            "warnings": [{"rule_id": "ES-EMPTY-IFDEF", "message": "meh"}],
        }
        lines = script_validator.format_terse(result).split("\n")

        self.assertEqual("FAIL - 1 error, 1 warning", lines[0])
        self.assertEqual(3, len(lines))
        self.assertIn("ES-NO-DELETE", lines[1])
        self.assertIn("ES-EMPTY-IFDEF", lines[2])

    def test_json_stays_the_default(self):
        parser = script_validator.build_parser()

        self.assertFalse(parser.parse_args(["some_root"]).terse)
        self.assertTrue(parser.parse_args(["some_root", "--terse"]).terse)

class TestProtectedCrossModule(unittest.TestCase):
    """ES-PROTECTED-CROSS-MODULE — verified at runtime 2026-09-17.

    A disposable probe was built into a PBO and booted on a dedicated server:
    World compiled, Mission did not, with "Variable 'm_LFPG_ProbeValue' is
    protected" / "Can't compile \"Mission\" script module!".
    """

    def test_mission_reading_world_protected_fails(self):
        fixture = FIXTURES / "protected_cross_module" / "bad"
        exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("ES-PROTECTED-CROSS-MODULE", error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertIn("m_FxHidden", error["message"])
        self.assertIn("4_World", error["message"])
        assert_standard_findings(self, result)

    def test_public_accessor_passes(self):
        fixture = FIXTURES / "protected_cross_module" / "ok_accessor"
        _exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual([], result["errors"])
        assert_standard_findings(self, result)

    def test_same_module_access_passes(self):
        """`protected` within one module is legal and must not fire."""
        fixture = FIXTURES / "protected_cross_module" / "ok_same_module"
        _exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual([], result["errors"])
        assert_standard_findings(self, result)


class TestExternalConsumerMissing(unittest.TestCase):
    """ES-EXTERNAL-CONSUMER-MISSING — observed 2026-09-17.

    A refactor deleted facade methods after proving no file under the addon's
    own scripts/ called them. The mission init.c did, and the server refused to
    compile it. The deleted names still existed on a subclass, so a plain
    "declared somewhere" search stays silent: the receiver's declared type is
    what decides.
    """

    def test_external_call_to_deleted_method_fails(self):
        fixture = FIXTURES / "external_consumer"
        exit_code, result = script_validator.run(
            [str(fixture / "bad"),
             "--external-scripts", str(fixture / "bad_external")]
        )

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual("ES-EXTERNAL-CONSUMER-MISSING", error["rule_id"])
        self.assertIn("FX_GetOutgoing", error["message"])
        self.assertIn("FX_GraphImpl", error["message"])
        assert_standard_findings(self, result)

    def test_method_declared_on_receiver_passes(self):
        fixture = FIXTURES / "external_consumer"
        _exit_code, result = script_validator.run(
            [str(fixture / "ok_declared"),
             "--external-scripts", str(fixture / "ok_external")]
        )

        self.assertEqual([], result["errors"])
        assert_standard_findings(self, result)

    def test_vanilla_method_not_declared_in_addon_passes(self):
        """The addon declares the name nowhere, so it comes from vanilla."""
        fixture = FIXTURES / "external_consumer"
        _exit_code, result = script_validator.run(
            [str(fixture / "ok_vanilla_method"),
             "--external-scripts", str(fixture / "ok_vanilla_external")]
        )

        self.assertEqual([], result["errors"])
        assert_standard_findings(self, result)

    def test_check_is_inert_without_external_roots(self):
        """Without --external-scripts there is nothing to compare against."""
        fixture = FIXTURES / "external_consumer" / "bad"
        _exit_code, result = script_validator.run([str(fixture)])

        self.assertEqual([], result["errors"])
        assert_standard_findings(self, result)


RESERVED = FIXTURES / "reserved_word_identifier"
RESERVED_RULE = "ES-RESERVED-WORD-IDENTIFIER"


def _errors_of(result, rule_id):
    return [e for e in result["errors"] if e["rule_id"] == rule_id]


class TestReservedWordIdentifier(unittest.TestCase):
    """ES-RESERVED-WORD-IDENTIFIER: a keyword used as a name.

    sealed: parameter, DayZDiag 1.29.163709, 2026-10-02, "Expected name, not a
    keyword 'sealed'". local: local variable, DayZDiag 1.30.164014 (Exp),
    2026-09-28, "Broken expression (missing ';'?)". owned and out: the same
    error on a local (dayz-enforce-script-reference SKILL.md).
    """

    def test_sealed_parameter_fails(self):
        exit_code, result = script_validator.run([str(RESERVED / "bad_sealed_param")])

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, RESERVED_RULE)
        self.assertEqual([5], [e["line"] for e in errors])
        self.assertIn("fx_probe_sealed.c", errors[0]["file"])
        self.assertIn("'sealed'", errors[0]["message"])
        self.assertEqual("FAIL", errors[0]["severity"])
        assert_standard_findings(self, result)

    def test_local_variable_fails_on_its_declaration(self):
        exit_code, result = script_validator.run([str(RESERVED / "bad_local_var")])

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, RESERVED_RULE)
        # The declaration only; `local[0] = mx;` and `return local;` follow it.
        self.assertEqual([7], [e["line"] for e in errors])
        self.assertIn("'local'", errors[0]["message"])

    def test_owned_member_and_out_local_fail(self):
        _code, result = script_validator.run([str(RESERVED / "bad_owned_out")])

        errors = _errors_of(result, RESERVED_RULE)
        self.assertEqual(
            [(3, "owned"), (7, "out")],
            [(e["line"], e["message"].split("'")[1]) for e in errors],
        )

    def test_keywords_where_vanilla_puts_them_pass(self):
        _code, result = script_validator.run([str(RESERVED / "ok_modifiers")])

        self.assertEqual([], _errors_of(result, RESERVED_RULE))

    def test_only_branches_that_can_compile_are_judged(self):
        _code, result = script_validator.run([str(RESERVED / "preprocessor")])

        # `vector local;` and `EntityAI owned;` under #ifndef of macros this file
        # always defines (one of them under an #ifdef it guarantees) and
        # `int out;` under #if 0 never compile; `vector sealed;` compiles once
        # FX_SOME_OTHER_MOD's mod is loaded.
        self.assertEqual(
            [(16, "sealed")],
            [(e["line"], e["message"].split("'")[1])
             for e in _errors_of(result, RESERVED_RULE)],
        )

    def test_else_follows_its_macro_both_ways(self):
        _code, result = script_validator.run([str(RESERVED / "else_branches")])

        # FX_ELSE_ON is always defined: the #else of its #ifndef compiles
        # (`vector local;`) and so does its #ifdef branch (`EntityAI owned;`);
        # `vector sealed;` and `int out;` never compile.
        self.assertEqual(
            [(12, "local"), (15, "owned")],
            [(e["line"], e["message"].split("'")[1])
             for e in _errors_of(result, RESERVED_RULE)],
        )

    def test_names_without_their_type_before_them_on_the_line(self):
        exit_code, result = script_validator.run(
            [str(RESERVED / "bad_more_declarations")]
        )

        # A parameter split over two lines, a later declarator, a foreach
        # variable and the second variable of a for header; not the use of
        # `out` among the arguments of line 11. Later declarators end with
        # `=`, `;`, `,` and `[` (review round 2, R2-06).
        self.assertEqual(1, exit_code)
        self.assertEqual(
            [(8, "sealed"), (10, "out"), (12, "local"), (15, "owned"),
             (18, "local"), (19, "owned"), (20, "out")],
            [(e["line"], e["message"].split("'")[1])
             for e in _errors_of(result, RESERVED_RULE)],
        )

    def test_template_arguments_end_at_their_own_bracket(self):
        # Inbox fb-20261017-175254-e6d6: the type's template arguments could
        # run on to any later `>` of the statement, so each place a
        # declaration can start read to its end. These 8 000 template
        # arguments in 96 KB took 9 s, and take 0.02 s.
        from detectors.es_reserved_word_identifier import (
            check_es_reserved_word_identifier,
        )

        source = (
            "class A\n{\n    void F()\n    {\n        auto x = new Param<"
            + "array<int>, " * 7999
            + "array<int>>(1);\n    }\n}\n"
        )

        start = time.perf_counter()
        errors = check_es_reserved_word_identifier(source, "scripts/4_World/x.c")

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual([], errors)

    def test_a_type_with_templates_five_deep_is_read(self):
        # Codex review of e6d6, E1: four levels were read, and a mod's fifth
        # hid the name.
        from detectors.es_reserved_word_identifier import (
            check_es_reserved_word_identifier,
        )

        errors = check_es_reserved_word_identifier(
            "class A\n{\n"
            "    map<string, ref map<string, ref map<string, ref map<string,"
            " ref array<int>>>>> local;\n"
            "}\n",
            "scripts/4_World/x.c",
        )

        self.assertEqual([3], [e["line"] for e in errors])

    def test_two_comparisons_hide_no_later_declarator(self):
        # The declaration patterns read `< b, out = c >` blanked, as template
        # arguments; the walk to the later declarators reads the source.
        from detectors.es_reserved_word_identifier import (
            check_es_reserved_word_identifier,
        )

        errors = check_es_reserved_word_identifier(
            "class A\n{\n    void F()\n    {\n"
            "        bool first = a < b, out = c > d;\n"
            "    }\n}\n",
            "scripts/4_World/x.c",
        )

        self.assertEqual([5], [e["line"] for e in errors])

    def test_vanilla_closers_and_one_line_ifs_hide_no_word(self):
        # Codex review of e6d6: E4, vanilla closes a template with one `>` too
        # many (`map<string, int>> name;`, 3_game/global/ammotypes.c:80 on
        # 1.30); E7, in `if (a < b) ... if (c > d)` no template runs from the
        # `<` to the `>`.
        from detectors.es_reserved_word_identifier import (
            check_es_reserved_word_identifier,
        )

        errors = check_es_reserved_word_identifier(
            "class A\n{\n"
            "    static ref map<string, int>> local;\n"
            "    void F(array<int> values, int a, int b, int c, int d)\n    {\n"
            "        if (a < b) foreach (int local : values) if (c > d) Print(local);\n"
            "    }\n}\n",
            "scripts/4_World/x.c",
        )

        self.assertEqual([3, 6], [e["line"] for e in errors])

    def test_each_declaration_is_read_once(self):
        # Codex review of e6d6, E5: each parameter on a line of its own read on
        # to the `)`. These 2 400 took 6.6 s, and take 0.01 s.
        from detectors.es_reserved_word_identifier import (
            check_es_reserved_word_identifier,
        )

        source = (
            "class A\n{\n    void F(\n"
            + ",\n".join("        int a%d" % i for i in range(2400))
            + ")\n    {\n    }\n}\n"
        )

        start = time.perf_counter()
        errors = check_es_reserved_word_identifier(source, "scripts/4_World/x.c")

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual([], errors)

    def test_lines_are_counted_once_per_file(self):
        # Codex review of e6d6, E9: each word found counted the lines from the
        # start of the file again. These 64 000 members took 12 s, and take
        # 0.4 s.
        from detectors.es_reserved_word_identifier import (
            check_es_reserved_word_identifier,
        )

        source = "class A\n{\n" + "    int local;\n" * 64000 + "}\n"

        start = time.perf_counter()
        errors = check_es_reserved_word_identifier(source, "scripts/4_World/x.c")

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual(64000, len(errors))
        self.assertEqual(64002, errors[-1]["line"])

    def test_a_word_that_starts_its_line_is_on_that_line(self):
        # Codex review of e6d6, E10: the members above all follow a space, so
        # counting the lines up to one character before each word passed them.
        from detectors.es_reserved_word_identifier import (
            check_es_reserved_word_identifier,
        )

        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)):
                source = newline.join(
                    ["class A", "{", "int", "local;", "int", "local;", "}", ""]
                )

                errors = check_es_reserved_word_identifier(
                    source, "scripts/4_World/x.c"
                )

                self.assertEqual([4, 6], [e["line"] for e in errors])


MODULO = FIXTURES / "modulo_float_context"
MODULO_RULE = "ES-MODULO-FLOAT-CONTEXT"


class TestModuloFloatContext(unittest.TestCase):
    """ES-MODULO-FLOAT-CONTEXT: '%' in an expression with a float literal.

    `((g % 5) - 2) * 7.0` failed on DayZDiag 1.29 (2026-09-28) and
    `float ox = (n % 4) * 0.7 - 1.05;` on DayZ 1.30 Exp (2026-09-24), both
    with "Unknown operator '%'". On DayZDiag 1.30.164289 (2026-11-09,
    pipeline inbox d35a) two more failed with it, each at its own line, and
    the third shape, with the '%' in an int local first, compiled.
    """

    def _errors_in(self, result, name):
        return [
            e for e in _errors_of(result, MODULO_RULE)
            if pathlib.Path(e["file"]).name == name
        ]

    def test_both_failing_shapes_fail(self):
        exit_code, result = script_validator.run([str(MODULO / "bad")])

        self.assertEqual(1, exit_code)
        errors = self._errors_in(result, "fx_probe_grid.c")
        self.assertEqual([7, 12], [e["line"] for e in errors])
        self.assertIn("7.0", errors[0]["message"])
        self.assertIn("0.7", errors[1]["message"])
        assert_standard_findings(self, result)

    def test_the_two_d35a_statements_fail_at_the_line_the_compiler_named(self):
        _code, result = script_validator.run([str(MODULO / "bad")])

        # mcpprobed35ab.c,6 and mcpprobed35ac.c,10 in the server script logs.
        literals = self._errors_in(result, "fx_cell_literals.c")
        static_const = self._errors_in(result, "fx_cell_static_const.c")
        self.assertEqual([6], [e["line"] for e in literals])
        self.assertEqual([10], [e["line"] for e in static_const])
        for error in literals + static_const:
            self.assertEqual("FAIL", error["severity"])
            self.assertIn("float literal 0.5.", error["message"])

    def test_integer_modulo_and_the_int_local_fix_pass(self):
        _code, result = script_validator.run([str(MODULO / "ok")])

        self.assertEqual([], _errors_of(result, MODULO_RULE))

    def test_the_three_d35a_statements_that_compiled_give_no_finding(self):
        exit_code, result = script_validator.run([str(MODULO / "ok")])

        self.assertEqual(0, exit_code)
        findings = [
            f for f in result["errors"] + result["warnings"]
            if pathlib.Path(f["file"]).name == "fx_cell_int_local.c"
        ]
        self.assertEqual([], findings)

    def test_expression_boundaries(self):
        from detectors.es_modulo_float_context import check_es_modulo_float_context
        from stripper import strip_enforce_comments_and_strings

        def flagged(statement):
            source = (
                "class C\n{\n    void F(int n, int i)\n    {\n        %s\n    }\n}\n"
                % statement
            )
            stripped, _warnings = strip_enforce_comments_and_strings(source, "x.c")
            return bool(check_es_modulo_float_context(source, stripped, "x.c"))

        # Same expression as the float literal: judged.
        self.assertTrue(flagged("float a = 0.5 * (n % 4);"))
        self.assertTrue(flagged("return (n % 4) * 0.5;"))
        self.assertTrue(flagged("SetPos(1, ((n % 3) + 1) * 2.5);"))
        # Another expression: an argument, an index, a comparison, another
        # statement, or a call's arguments. Not judged.
        self.assertFalse(flagged("Foo(n % 4, 0.5);"))
        self.assertFalse(flagged("float b = m_Arr[i % 3] * 0.5;"))
        self.assertFalse(flagged("if (n % 2 == 0) x = 1.5;"))
        self.assertFalse(flagged("int k = n % 4; float c = k * 0.5;"))
        self.assertFalse(flagged("float d = Math.Floor(n % 4) * 0.5;"))
        self.assertFalse(flagged("n %= 4;"))
        # A string literal makes `+` a concatenation: not judged, also when
        # the string comes first.
        self.assertFalse(flagged('Print("cell " + (n % 4) + " of " + 0.5);'))
        self.assertFalse(flagged('Print("cell " + (n % 4) + 0.5);'))
        # A comment is not part of the expression, quotes in it included.
        self.assertFalse(flagged("int k = n % 4; // scale by 0.5 later"))
        self.assertTrue(flagged("float e = (n % 4) /* cell */ * 0.5;"))
        self.assertTrue(flagged('float e2 = (n % 4) /* "cell" */ * 0.5;'))
        self.assertTrue(flagged('float e3 = (n % 4) // "cell"\n            * 0.5;'))
        # An int cast makes an int of its operand, float literal or not.
        self.assertFalse(flagged("int j = n % (int)2.5;"))
        self.assertFalse(flagged("int j2 = n % ((int)-2.5);"))
        self.assertFalse(flagged("int j3 = n % (int)(2.5 * i);"))
        self.assertTrue(flagged("float j4 = (n % 4) * (int)i + 0.5;"))
        # A condition in parentheses is a value of its own; behind a `?` only
        # the results count; arithmetic before a comparison is still judged.
        self.assertFalse(flagged("int b = n % (i > 0.5);"))
        self.assertFalse(flagged("float t = (n % 4) * (i > 0.5 ? 1 : 2);"))
        self.assertTrue(flagged("float t2 = (n % 4) * (i > 1 ? 0.5 : 2);"))
        self.assertTrue(flagged("bool t3 = (n % 4 * 0.5 > 2);"))
        self.assertTrue(flagged("float t4 = (n % 4) * (Max(i > 1, 2) + 0.5);"))
        # Code that never compiles is not judged; another mod's branch is.
        self.assertFalse(flagged("#if 0\nfloat g = (n % 4) * 0.5;\n#endif"))
        self.assertTrue(flagged("#ifdef FX_OTHER_MOD\nfloat h = (n % 4) * 0.5;\n#endif"))

    def test_an_expression_skips_dead_lines_and_other_branches_of_its_blocks(self):
        from detectors.es_modulo_float_context import check_es_modulo_float_context
        from stripper import strip_enforce_comments_and_strings

        def flagged(body):
            source = "class C\n{\n    int F(int n)\n    {\n%s\n    }\n}\n" % body
            stripped, _warnings = strip_enforce_comments_and_strings(source, "x.c")
            return bool(check_es_modulo_float_context(source, stripped, "x.c"))

        # Every block around the `%` counts, not only the innermost one
        # (review round 2, R2-05).
        self.assertFalse(flagged(
            "        return n\n"
            "#ifdef FX_OUTER\n#ifdef FX_INNER\n            % 4\n"
            "#else\n            % 4\n#endif\n"
            "#else\n            * 0.5\n#endif\n        ;"
        ))

        # A float in a branch that never compiles is no part of the
        # expression (review round 1, R01).
        self.assertFalse(flagged(
            "#define FX_INTEGER\n"
            "        return (n % 4)\n"
            "#ifdef FX_INTEGER\n            + 1\n"
            "#else\n            * 0.5\n#endif\n        ;"
        ))
        # Nor is a float in the other branch of the block the `%` sits in,
        # whatever the macro: the two never compile together.
        self.assertFalse(flagged(
            "        return n\n"
            "#ifdef FX_OTHER_MOD\n            % 4\n"
            "#else\n            * 0.5\n#endif\n        ;"
        ))
        # A float in a branch that compiles along with the `%` is.
        self.assertTrue(flagged(
            "        return (n % 4)\n"
            "#ifdef FX_OTHER_MOD\n            * 0.5\n#endif\n        ;"
        ))

    def test_deep_parentheses_end_in_a_finding_not_an_exception(self):
        from detectors.es_modulo_float_context import check_es_modulo_float_context
        from stripper import strip_enforce_comments_and_strings

        # Deeper than the interpreter's recursion limit (review round 2,
        # R2-01: 1100 pairs raised RecursionError).
        depth = sys.getrecursionlimit() + 200
        statement = (
            "return (n % 4) * " + "(" * depth + "0.7" + ")" * depth + " - 1.05;"
        )
        source = "class C\n{\n    float F(int n)\n    {\n        %s\n    }\n}\n" % statement
        stripped, _warnings = strip_enforce_comments_and_strings(source, "x.c")
        errors = check_es_modulo_float_context(source, stripped, "x.c")

        self.assertEqual([5], [e["line"] for e in errors])
        self.assertIn("0.7", errors[0]["message"])

    def test_an_index_before_the_float_does_not_end_the_expression(self):
        from detectors.es_modulo_float_context import check_es_modulo_float_context
        from stripper import strip_enforce_comments_and_strings

        # The index is skipped and the expression reads on to the float after
        # it, at the top level and inside a group (review round 3, R3-01:
        # ending the expression at an index kept every other test green).
        source = (
            "class C\n{\n    int m_Values[2];\n    float F(int n, int i)\n    {\n"
            "        float a = (n % 4) + m_Values[i] * 0.5;\n"
            "        return (n % 4) * (m_Values[0] + 2.5);\n"
            "    }\n}\n"
        )
        stripped, _warnings = strip_enforce_comments_and_strings(source, "x.c")
        errors = check_es_modulo_float_context(source, stripped, "x.c")

        self.assertEqual([6, 7], [e["line"] for e in errors])
        self.assertIn("float literal 0.5.", errors[0]["message"])
        self.assertIn("float literal 2.5.", errors[1]["message"])

    def test_string_spans_are_the_strings_the_stripper_blanks(self):
        from detectors.es_modulo_float_context import _string_spans
        from stripper import strip_enforce_comments_and_strings

        source = (
            'a = "x \\" // y" + b; // "not a string"\n'
            '/* "nor this" */ c = "z";\n'
            'd = "open'
        )
        stripped, _warnings = strip_enforce_comments_and_strings(source, "x.c")
        spans = _string_spans(source)

        self.assertEqual(
            ['"x \\" // y"', '"z"', '"open'],
            [source[start:end] for start, end in spans],
        )
        for start, end in spans:
            self.assertEqual("", stripped[start:end].strip())


FORMULA = FIXTURES / "formula_too_complex"
FORMULA_RULE = "ES-FORMULA-TOO-COMPLEX"


def _formula_chain(terms):
    """The probes' pattern: literal, int, literal, float.ToString(), ..."""
    parts = []
    for index in range(terms):
        if index % 2 == 1:
            parts.append("i0" if index % 4 == 1 else "f0.ToString()")
        else:
            parts.append('"%s"' % ("a" if index == 0 else " " + chr(ord("a") + index // 2)))
    return " + ".join(parts)


class TestFormulaTooComplex(unittest.TestCase):
    """ES-FORMULA-TOO-COMPLEX: 18 or more terms joined by '+' with a string.

    DayZDiag 1.30.164289 (2026-11-09, pipeline inbox 7b9e/7ce1): one line
    alternating string literals with an int and a float's ToString()
    compiled with 14 and 17 terms and failed with "Formula too complex" with
    18 and 20.
    """

    def _flagged(self, body):
        from detectors.es_formula_too_complex import check_es_formula_too_complex
        from stripper import strip_enforce_comments_and_strings

        source = (
            "class C\n{\n    string F(int i0, float f0)\n    {\n%s\n    }\n}\n" % body
        )
        stripped, _warnings = strip_enforce_comments_and_strings(source, "x.c")
        return [
            w["line"] for w in check_es_formula_too_complex(source, stripped, "x.c")
        ]

    def test_the_chain_is_the_probes_pattern(self):
        self.assertEqual(
            '"a" + i0 + " b" + f0.ToString() + " c"', _formula_chain(5)
        )
        probe = (
            '"a" + i0 + " b" + f0.ToString() + " c" + i0 + " d" + f0.ToString()'
            ' + " e" + i0 + " f" + f0.ToString() + " g" + i0 + " h"'
            ' + f0.ToString() + " i" + i0 + " j" + f0.ToString()'
        )
        self.assertEqual(probe, _formula_chain(20))

    def test_18_and_20_terms_warn_at_the_line_the_compiler_named(self):
        exit_code, result = script_validator.run([str(FORMULA / "bad")])

        self.assertEqual(2, exit_code)
        self.assertEqual([], result["errors"])
        warnings = [w for w in result["warnings"] if w["rule_id"] == FORMULA_RULE]
        # mcpprobeterms18.c,6 and mcpprobeterms20.c,6 in the server script logs.
        self.assertEqual(
            [("fx_terms18.c", 6), ("fx_terms20.c", 6)],
            sorted((pathlib.Path(w["file"]).name, w["line"]) for w in warnings),
        )
        for warning in warnings:
            self.assertEqual("WARN", warning["severity"])
            self.assertIn("Formula too complex", warning["message"])
            self.assertIn(
                "Other operand types and a statement over several lines are "
                "not measured.",
                warning["message"],
            )
        self.assertIn("joins 18 terms", warnings[0]["message"])
        assert_standard_findings(self, result)

    def test_14_and_17_terms_numbers_alone_and_a_split_give_no_finding(self):
        exit_code, result = script_validator.run([str(FORMULA / "ok")])

        self.assertEqual(0, exit_code)
        self.assertEqual([], result["errors"] + result["warnings"])

    def test_what_counts_as_a_join(self):
        chain17 = _formula_chain(17)
        self.assertEqual([], self._flagged("        string s = %s;" % chain17))
        self.assertEqual(
            [5], self._flagged("        string s = %s + i0;" % chain17)
        )
        # `++`, `+=` and a unary `+` join nothing.
        self.assertEqual([], self._flagged(
            "        int k = 0;\n"
            "        string s = %s + (k++).ToString() + (+k).ToString();\n"
            "        s += i0;" % _formula_chain(15)
        ))
        # A `+` after a postfix increment does join.
        self.assertEqual([6], self._flagged(
            "        int k = 0;\n"
            "        string s = %s + k++ + i0;" % chain17[:chain17.rindex(" + ")]
        ))
        # A `+` in a string or a comment is none: 17 terms.
        self.assertEqual([], self._flagged(
            '        string s = %s + "+ + + +" /* + + + */ + i0; // + + +'
            % _formula_chain(15)
        ))
        # Numbers alone are not judged, however many.
        self.assertEqual([], self._flagged(
            "        int n = %s;" % " + ".join(["i0"] * 30)
        ))
        # A `+` inside parentheses or a call's arguments counts.
        self.assertEqual([5], self._flagged(
            '        string s = "a" + (%s).ToString() + i0;'
            % " + ".join(["i0"] * 16)
        ))

    def test_a_statement_over_several_lines_is_reported_at_its_first_line(self):
        chain = _formula_chain(18).split(" + ")
        body = "        string s = %s\n            + %s\n            + %s;" % (
            " + ".join(chain[:6]),
            " + ".join(chain[6:12]),
            " + ".join(chain[12:]),
        )

        self.assertEqual([5], self._flagged(body))

    def test_what_never_compiles_and_other_branches_are_not_counted(self):
        head = _formula_chain(9)
        tail = " + ".join(["i0"] * 6)
        # Under #if 0: never compiled, so 9 terms.
        self.assertEqual([], self._flagged(
            "        string s = %s\n#if 0\n            + %s + i0 + i0 + i0\n#endif\n"
            "            ;" % (head, tail)
        ))
        # Each branch of one block holds 6 more terms: 15 in either build,
        # though the file holds 21.
        self.assertEqual([], self._flagged(
            "        string s = %s\n#ifdef FX_OTHER_MOD\n            + %s\n"
            "#else\n            + %s\n#endif\n            ;" % (head, tail, tail)
        ))
        # Another mod's branch compiles along with the rest: 18 terms.
        self.assertEqual([5], self._flagged(
            "        string s = %s\n#ifdef FX_OTHER_MOD\n            + %s + i0 + i0 + i0\n"
            "#endif\n            ;" % (head, tail)
        ))
        # Two blocks side by side are not counted together either: 15 terms
        # in each view, though both can compile in one build (21).
        self.assertEqual([], self._flagged(
            "        string s = %s\n#ifdef FX_ONE\n            + %s\n#endif\n"
            "#ifdef FX_TWO\n            + %s\n#endif\n            ;" % (head, tail, tail)
        ))


UNDEFINED = FIXTURES / "undefined_class_ref"
UNDEFINED_RULE = "ES-UNDEFINED-CLASS-REF"


def _undefined_run(fixture, *extra):
    return script_validator.run(
        [str(UNDEFINED / fixture), "--vanilla-root", str(UNDEFINED / "vanilla")]
        + [str(arg) for arg in extra]
    )


def _rule_errors(result):
    return [e for e in result["errors"] if e["rule_id"] == UNDEFINED_RULE]


def _rule_skips(result):
    return [
        s for s in result["info"].get("skipped_checks", [])
        if s["rule_id"] == UNDEFINED_RULE
    ]


class TestUndefinedClassRef(unittest.TestCase):
    """ES-UNDEFINED-CLASS-REF — observed 2026-09-19 on TransferZ PR #12.

    The PR deleted class TransferZExternalStagingSortPlanner from 4_World while
    5_Mission still called TransferZExternalStagingSortPlanner.Sort(...). The
    type existed in no module, so Mission could not compile; the linter said
    WARN with 0 errors. `bad_mission_ref` is that shape with fixture names.
    """

    def test_mission_calls_class_that_exists_in_no_module_fails(self):
        exit_code, result = _undefined_run("bad_mission_ref")

        self.assertEqual(1, exit_code)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual(1, len(result["errors"]))
        error = result["errors"][0]
        self.assertEqual(UNDEFINED_RULE, error["rule_id"])
        self.assertEqual("FAIL", error["severity"])
        self.assertEqual(11, error["line"])
        self.assertIn("fx_maintenance_client.c", error["file"])
        self.assertIn("FX_ExternalStagingSortPlanner", error["message"])
        self.assertIn("5_Mission", error["message"])
        self.assertEqual([], _rule_skips(result))
        assert_standard_findings(self, result)

    def test_same_tree_with_the_class_declared_passes(self):
        exit_code, result = _undefined_run("ok_mission_ref")

        self.assertEqual(0, exit_code)
        self.assertEqual([], result["errors"])
        self.assertEqual([], _rule_skips(result))

    def test_each_reference_form_and_macro_gate(self):
        _exit_code, result = _undefined_run("forms")

        flagged = {
            e["message"].split("'")[1] for e in _rule_errors(result)
        }
        self.assertEqual(
            {
                "FX_MissingNew",
                "FX_MissingCast",
                "FX_MissingDecl",
                "FX_MissingTemplateArg",
                "FX_MissingStatic",
                # a space before the call's parenthesis, as in vanilla's
                # `Math.Sqrt (` (5_mission/dayzintroscenepc.c:31)
                "FX_MissingSpacedCall",
                # judged: DIAG_DEVELOPER is a build flag vanilla tests, so both
                # of its branches compile in some build; FX_FORMS_ON is in the
                # addon's defines[] and FX_LOCAL_FLAG is #define'd, so the
                # branch where they are defined compiles
                "FX_MissingUnderVanillaMacro",
                "FX_MissingUnderVanillaElse",
                "FX_MissingUnderConfigDefine",
                "FX_MissingUnderLocalDefine",
                # FX_DIAG_ONLY_FLAG is #define'd only under #ifdef DIAG_DEVELOPER,
                # and FX_CONDITIONAL_CONFIG_FLAG is in a defines[] under
                # #ifdef FX_OPTIONAL_MOD: neither is always on, so their
                # #ifndef branches compile too
                "FX_MissingUnderConditionalDefine",
                "FX_MissingUnderConditionalConfigDefine",
                # one entry of a defines[] sits under #ifdef FX_OPTIONAL_MOD
                "FX_MissingUnderSpanningDefine",
                # named as a template argument in an unjudged branch: a comma
                # inside `<...>` does not declare a variable
                "FX_MissingBehindTemplate",
                "FX_MissingBehindBoxTemplate",
            },
            flagged,
        )
        # Not flagged: a PascalCase member used as a receiver (Planner), enum
        # access, a typedef, a template parameter, a vanilla class declared
        # under #ifdef, a `/*sealed*/ class`, code under another mod's flag,
        # the second variable of `string fx_first, FX_Second;`, and the
        # #ifndef / #else branches of macros the addon always defines.
        for name in ("Planner", "EVanillaMode", "TStringArray", "TItem",
                     "FX_VanillaDiagOnly", "PlayerBase", "FX_OptionalDependency",
                     "SurfaceDetectionParameters", "FX_Second",
                     "FX_DeadUnderIfndef", "FX_DeadUnderElse",
                     # `fx_a<fx_b` is a comparison, so FX_LocalFlag is the
                     # second variable of its declaration
                     "FX_LocalFlag",
                     # FX_SWITCHED_FLAG (config) and FX_LOCAL_DERIVED (script)
                     # are defined under an #ifdef the same file guarantees
                     "FX_DeadUnderSwitchedDefine", "FX_DeadUnderDerivedDefine"):
            self.assertNotIn(name, flagged)
        assert_standard_findings(self, result)

    def test_uncovered_dependency_is_skipped_not_failed(self):
        """requiredAddons names a mod no scanned root provides: the type may live there."""
        exit_code, result = _undefined_run("dependency")

        self.assertEqual(0, exit_code)
        self.assertEqual([], _rule_errors(result))
        skips = _rule_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("FX_Dep_Scripts", skips[0]["reason"])
        self.assertEqual(
            {"FX_DepManager", "FX_GonePlanner"},
            {item["name"] for item in skips[0]["unresolved"]},
        )

    def test_dependency_passed_as_external_root_turns_skip_into_verdict(self):
        exit_code, result = _undefined_run(
            "dependency",
            "--external-scripts", UNDEFINED / "dependency_external",
        )

        self.assertEqual(1, exit_code)
        errors = _rule_errors(result)
        self.assertEqual(1, len(errors))
        self.assertIn("FX_GonePlanner", errors[0]["message"])
        self.assertEqual([], _rule_skips(result))

    def test_dependency_named_by_a_macro_is_unknown(self):
        exit_code, result = _undefined_run("macro_required_addon")

        self.assertEqual(0, exit_code)
        self.assertEqual([], _rule_errors(result))
        skips = _rule_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("FX_DEPENDENCY (not a string literal)", skips[0]["reason"])
        self.assertIn("123 (not a string literal)", skips[0]["reason"])

    def test_dependency_of_a_dependency_must_be_scanned_too(self):
        exit_code, result = _undefined_run(
            "transitive",
            "--external-scripts", UNDEFINED / "transitive_dep_a",
        )

        self.assertEqual(0, exit_code)
        self.assertEqual([], _rule_errors(result))
        skips = _rule_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("FX_DepB_Scripts", skips[0]["reason"])

        exit_code, result = _undefined_run(
            "transitive",
            "--external-scripts", UNDEFINED / "transitive_dep_a",
            "--external-scripts", UNDEFINED / "transitive_dep_b",
        )

        self.assertEqual(1, exit_code)
        self.assertEqual(
            ["FX_GoneEverywhere"],
            [e["message"].split("'")[1] for e in _rule_errors(result)],
        )
        self.assertEqual([], _rule_skips(result))

    def test_a_dz_prefixed_mod_patch_is_not_vanilla(self):
        exit_code, result = _undefined_run("dz_prefixed_dependency")

        self.assertEqual(0, exit_code)
        self.assertEqual([], _rule_errors(result))
        skips = _rule_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("DZ_FX_ThirdParty", skips[0]["reason"])

    def test_a_file_is_not_a_vanilla_root(self):
        path, reason = vanilla_tree.resolve_vanilla_root(
            str(UNDEFINED / "bad_mission_ref" / "config.cpp")
        )

        self.assertIsNone(path)
        self.assertIn("vanilla tree not found", reason)

    def test_vanilla_root_that_is_empty_a_file_or_without_the_class_skips(self):
        with tempfile.TemporaryDirectory() as empty:
            with tempfile.TemporaryDirectory() as enum_only:
                # an enum named Managed is not the class every scripts tree
                # declares
                (pathlib.Path(enum_only) / "only.c").write_text(
                    "enum Managed\n{\n    FX_Value\n}\n", encoding="utf-8"
                )
                for vanilla in (empty, enum_only,
                                UNDEFINED / "bad_mission_ref" / "config.cpp"):
                    exit_code, result = script_validator.run(
                        [str(UNDEFINED / "bad_mission_ref"),
                         "--vanilla-root", str(vanilla)]
                    )

                    self.assertEqual(0, exit_code)
                    self.assertEqual([], _rule_errors(result))
                    self.assertEqual(1, len(_rule_skips(result)))

    def test_empty_required_addons_means_unknown_dependencies(self):
        exit_code, result = _undefined_run("no_required_addons")

        self.assertEqual(0, exit_code)
        self.assertEqual([], _rule_errors(result))
        skips = _rule_skips(result)
        self.assertEqual(1, len(skips))
        self.assertEqual(
            ["FX_SomeoneElsesType"], [item["name"] for item in skips[0]["unresolved"]]
        )

    def test_missing_vanilla_tree_is_a_skip_never_a_fail(self):
        exit_code, result = script_validator.run(
            [str(UNDEFINED / "bad_mission_ref"),
             "--vanilla-root", str(UNDEFINED / "no_such_vanilla_tree")]
        )

        self.assertEqual(0, exit_code)
        self.assertEqual("PASS", result["status"])
        skips = _rule_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("vanilla tree not found", skips[0]["reason"])

    def test_default_resolution_without_any_vanilla_tree_skips(self):
        """No --vanilla-root, no DAYZ_VANILLA_ROOT, no P:\\scripts (setUpModule)."""
        exit_code, result = script_validator.run([str(UNDEFINED / "bad_mission_ref")])

        self.assertEqual(0, exit_code)
        self.assertEqual([], result["errors"])
        self.assertEqual(1, len(_rule_skips(result)))

    def test_vanilla_tree_as_its_own_addon_is_clean(self):
        """The vanilla control shape: the tree is both the addon and vanilla.

        Its config-less layout must not turn into "dependencies unknown": a
        finding here has to fail the control, not hide in a SKIP.
        """
        vanilla = UNDEFINED / "vanilla"
        result = script_validator.validate_addon(vanilla, vanilla_root=vanilla)

        self.assertEqual([], _rule_errors(result))
        self.assertEqual([], _rule_skips(result))

    def test_skip_is_printed_after_the_verdict_in_terse_mode(self):
        _code, result = _undefined_run("dependency")
        lines = script_validator.format_terse(result).split("\n")

        self.assertEqual("PASS", lines[0])
        self.assertTrue(lines[1].startswith("  SKIP ES-UNDEFINED-CLASS-REF"))
        self.assertIn("FX_GonePlanner", lines[1])

    def test_template_arguments_end_at_their_own_bracket(self):
        # Inbox fb-20261017-175254-e6d6: in declared_variables, the same
        # statement as in TestReservedWordIdentifier took 15 s, and takes
        # 0.02 s.
        from detectors.es_undefined_class_ref import declared_variables

        source = (
            "class A\n{\n    void F()\n    {\n        auto x = new Param<"
            + "array<int>, " * 7999
            + "array<int>>(1);\n    }\n}\n"
        )

        start = time.perf_counter()
        names = declared_variables(source)

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual(set(), names)

    def test_template_arguments_declare_no_variable(self):
        # Codex review of e6d6, E2: each `ref AuditEntry,` read like a
        # declaration of AuditEntry, and each was read to the end of the
        # statement. These 2 400 took 7.8 s, and take 0.01 s.
        from detectors.es_undefined_class_ref import declared_variables

        source = (
            "class A\n{\n    void F()\n    {\n        auto x = new Param<"
            + "ref AuditEntry, " * 2399
            + "ref AuditEntry>(1);\n    }\n}\n"
        )

        start = time.perf_counter()
        names = declared_variables(source)

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual(set(), names)

    def test_a_variable_with_nested_templates_is_no_class(self):
        # Codex review of e6d6, E1 and E3: a variable is collected however
        # deep its type nests, and a later declarator after two comparisons
        # too, so a call on it is no static call on an undefined class.
        from detectors.es_undefined_class_ref import (
            check_es_undefined_class_ref,
            declared_variables,
        )

        source = (
            "class A\n{\n"
            "    array<ref array<int>> AuditMatrix;\n"
            "    map<string, ref map<string, ref map<string, ref map<string,"
            " ref array<ref EntityAI>>>>> AuditFoodProperties;\n"
            "    void F()\n    {\n"
            "        bool first = a < b, AuditLater = c > d;\n"
            "        AuditMatrix.Count();\n"
            "        AuditFoodProperties.Count();\n"
            "        AuditLater.Count();\n"
            "    }\n}\n"
        )
        config = (
            "class CfgPatches\n{\n    class FX_Audit\n    {\n"
            "        requiredAddons[] = {\"DZ_Data\", \"DZ_Scripts\"};\n"
            "    };\n};\n"
        )

        names = declared_variables(source)
        result = check_es_undefined_class_ref(
            [("scripts/4_World/x.c", source)],
            [("config.cpp", config)],
            [],
            [],
            UNDEFINED / "vanilla",
        )

        self.assertLessEqual(
            {"AuditMatrix", "AuditFoodProperties", "AuditLater"}, names
        )
        self.assertEqual(([], []), result)

    def test_vanilla_closers_and_one_line_ifs_hide_no_variable(self):
        # Codex review of e6d6: E4, vanilla closes a template with one `>` too
        # many (`map<string, int>> name;`, 3_game/global/ammotypes.c:80 on
        # 1.30); E7, in `if (a < b) ... if (c > d)` no template runs from the
        # `<` to the `>`. A call on either variable is no static call on an
        # undefined class.
        from detectors.es_undefined_class_ref import (
            check_es_undefined_class_ref,
            declared_variables,
        )

        source = (
            "class A\n{\n"
            "    static ref map<string, int>> AuditSurfaceEffects;\n"
            "    void F(array<int> values, int a, int b, int c, int d)\n    {\n"
            "        AuditSurfaceEffects.Count();\n"
            "        if (a < b) foreach (int AuditValue : values)"
            " if (c > d) AuditValue.ToString();\n"
            "    }\n}\n"
        )
        config = (
            "class CfgPatches\n{\n    class FX_Audit\n    {\n"
            "        requiredAddons[] = {\"DZ_Data\", \"DZ_Scripts\"};\n"
            "    };\n};\n"
        )

        names = declared_variables(source)
        result = check_es_undefined_class_ref(
            [("scripts/4_World/x.c", source)],
            [("config.cpp", config)],
            [],
            [],
            UNDEFINED / "vanilla",
        )

        self.assertLessEqual({"AuditSurfaceEffects", "AuditValue"}, names)
        self.assertEqual(([], []), result)

    def test_template_arguments_over_lines_declare_no_variable(self):
        # Codex review of e6d6, E5: with a newline after `Param<` the
        # arguments were not blanked, so `ref AuditEntry,` declared AuditEntry,
        # and so did the declarator after its comma, read on to the end of the
        # statement. These 4 800 took 15 s, and take 0.01 s.
        from detectors.es_undefined_class_ref import declared_variables

        source = (
            "class A\n{\n    void F()\n    {\n        auto x = new Param<\n"
            + "ref AuditEntry, AuditEntry, " * 2399
            + "ref AuditEntry, AuditEntry>(1);\n    }\n}\n"
        )

        start = time.perf_counter()
        names = declared_variables(source)

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual(set(), names)

    def test_template_arguments_after_a_space_declare_no_variable(self):
        # Codex review of e6d6, E8: with a space or a tab before the `<`, the
        # template arguments over lines were read as code, so `ref AuditEntry,`
        # declared AuditEntry and the static call on that undefined class went
        # unreported. On one line, so did the type after a comma.
        from detectors.es_undefined_class_ref import (
            check_es_undefined_class_ref,
            declared_variables,
        )

        config = (
            "class CfgPatches\n{\n    class FX_Audit\n    {\n"
            "        requiredAddons[] = {\"DZ_Data\", \"DZ_Scripts\"};\n"
            "    };\n};\n"
        )
        for gap in (" ", "\t"):
            with self.subTest(gap=repr(gap)):
                source = (
                    "class A\n{\n    void F()\n    {\n"
                    "        auto p = new map" + gap + "<\n"
                    "            ref AuditEntry, bool>();\n"
                    "        AuditEntry.Method();\n"
                    "    }\n}\n"
                )

                errors, _skipped = check_es_undefined_class_ref(
                    [("scripts/4_World/x.c", source)],
                    [("config.cpp", config)],
                    [],
                    [],
                    UNDEFINED / "vanilla",
                )

                self.assertEqual([7], [e["line"] for e in errors])
                self.assertEqual(
                    set(),
                    declared_variables(
                        "auto q = new Param3" + gap + "<int, AuditTarget, int>(1, x, 2);"
                    ),
                )

    def test_a_declaration_among_template_arguments_begins_nothing_after_them(self):
        # Codex review of e6d6, E5: `ref AuditEntry,` among template arguments
        # over lines starts no declaration, so the comma after the template
        # separates the arguments of the call, and AuditTarget is no variable.
        from detectors.es_undefined_class_ref import declared_variables

        source = (
            "class A\n{\n    void F()\n    {\n        Send(new Param2<\n"
            "            ref AuditEntry, ref AuditEntry>(a, b), AuditTarget);\n"
            "    }\n}\n"
        )

        self.assertEqual(set(), declared_variables(source))

    def test_a_declaration_ends_at_a_bracket_it_did_not_open(self):
        # Codex review of e6d6, E5: like the walks from each start that it
        # replaced, the pass ends a declaration at a bracket that closes
        # around it, even one this text never opened: `, C` is no declarator.
        from detectors.es_undefined_class_ref import declarator_commas

        self.assertEqual([5], declarator_commas("int a, B), C;", [5]))

    def test_each_declaration_is_read_once(self):
        # Codex review of e6d6, E5 and E6: each parameter on a line of its own
        # read on to the `)`, and each `1<` of a chain of shifts on to the `;`.
        # These 2 400 parameters took 9 s and these 8 000 shifts 4.7 s; each
        # takes 0.01 s.
        from detectors.es_undefined_class_ref import declared_variables

        sources = {
            "parameters": (
                "class A\n{\n    void F(\n"
                + ",\n".join("        int a%d" % i for i in range(2400))
                + ")\n    {\n    }\n}\n"
            ),
            "shifts": (
                "class A\n{\n    void F()\n    {\n        int x = 1"
                + "<<1" * 8000
                + ";\n    }\n}\n"
            ),
        }

        for label, source in sources.items():
            with self.subTest(label):
                start = time.perf_counter()
                names = declared_variables(source)

                self.assertLess(time.perf_counter() - start, 2)
                self.assertEqual(set(), names)


BRACKETS = FIXTURES / "unbalanced_brackets"
BRACKETS_RULE = "ES-UNBALANCED-BRACKETS"


def _bracket_errors(source):
    from detectors.es_unbalanced_brackets import check_es_unbalanced_brackets
    from stripper import strip_enforce_comments_and_strings

    stripped, _warnings = strip_enforce_comments_and_strings(source, "x.c")
    return check_es_unbalanced_brackets(stripped, "x.c")


class TestUnbalancedBrackets(unittest.TestCase):
    """ES-UNBALANCED-BRACKETS: a bracket never closed, or closed by another kind.

    Inbox fb-20261004-040148-403a: `m_Objects.Clear(;` got PASS.
    """

    def test_ticket_repro_fails_on_the_open_parenthesis(self):
        exit_code, result = script_validator.run([str(BRACKETS / "bad")])

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, BRACKETS_RULE)
        self.assertEqual([9], [e["line"] for e in errors])
        self.assertIn(
            "'(' is never closed before the '}' on line 10", errors[0]["message"]
        )
        self.assertIn("fx_group_objects.c", errors[0]["file"])
        assert_standard_findings(self, result)

    def test_brackets_in_strings_comments_and_branches_pass(self):
        _code, result = script_validator.run([str(BRACKETS / "ok")])

        # Strings and comments are blanks; each branch of an #ifdef/#else that
        # writes the opening line twice is counted once; the #ifndef of a
        # macro the file defines and an #if 0 block never compile.
        self.assertEqual([], _errors_of(result, BRACKETS_RULE))

    def test_unclosed_at_end_and_stray_closer(self):
        unclosed = _bracket_errors("class C\n{\n    void F()\n    {\n    }\n")
        stray = _bracket_errors("class C\n{\n}\n}\n")

        self.assertEqual([2], [e["line"] for e in unclosed])
        self.assertIn("before the end of the file", unclosed[0]["message"])
        self.assertEqual([4], [e["line"] for e in stray])
        self.assertIn("'}' closes nothing", stray[0]["message"])

    def test_a_defect_after_a_duplicated_header_is_found(self):
        source = (
            "class C\n{\n#ifdef FX_A\n    void F(int a)\n    {\n#else\n"
            "    void F()\n    {\n#endif\n        Print(1;\n    }\n}\n"
        )

        self.assertEqual([10], [e["line"] for e in _bracket_errors(source)])

    def test_branches_that_end_differently_are_not_judged(self):
        # Which build the closing braces belong to is unknown, with or
        # without an #else.
        without_else = "class C\n{\n#ifdef FX_A\n    void F() {\n#endif\n}\n"
        with_else = (
            "class C\n{\n#ifdef FX_A\n#else\n    void F() {\n#endif\n    }\n}\n"
        )

        self.assertEqual([], _bracket_errors(without_else))
        self.assertEqual([], _bracket_errors(with_else))
        # An #ifdef never closed: ES-EMPTY-IFDEF warns about that one.
        self.assertEqual([], _bracket_errors("class C\n{\n#ifdef FX_A\n    void F()\n"))

    def test_unterminated_string_is_left_to_the_stripper(self):
        fixture = FIXTURES / "es" / "bad_unterminated_string.c"
        _code, result = script_validator.run([str(fixture)])

        self.assertEqual([], _errors_of(result, BRACKETS_RULE))


ENGINE = FIXTURES / "modded_engine_class"
ENGINE_RULE = "ES-MODDED-ENGINE-CLASS"


class TestModdedEngineClass(unittest.TestCase):
    """ES-MODDED-ENGINE-CLASS: `modded class` of a class the engine refuses.

    Inbox fb-20261005-233046-89d1, DayZDiag 1.29.163709: "Engine class
    'Transport' cannot be modded."
    """

    def test_modded_transport_fails(self):
        exit_code, result = script_validator.run([str(ENGINE / "bad")])

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, ENGINE_RULE)
        self.assertEqual([9], [e["line"] for e in errors])
        self.assertIn("'modded class Transport'", errors[0]["message"])
        self.assertEqual("FAIL", errors[0]["severity"])
        assert_standard_findings(self, result)

    def test_script_bases_subclasses_and_comments_pass(self):
        _code, result = script_validator.run([str(ENGINE / "ok")])

        # `modded class CarScript`, `class FX_MyTransport extends Transport`,
        # and `modded class Transport` in a comment, a string or #if 0.
        self.assertEqual([], _errors_of(result, ENGINE_RULE))

    def test_modded_inventory_and_magazine_fail_on_130(self):
        # DayZDiag 1.30.164200: "Engine class 'DayZPlayerInventory' cannot be
        # modded." and "Engine class 'Magazine' cannot be modded."
        exit_code, result = script_validator.run([str(ENGINE / "bad_130")])

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, ENGINE_RULE)
        self.assertEqual([7, 15], [e["line"] for e in errors])
        self.assertIn("'modded class DayZPlayerInventory'", errors[0]["message"])
        self.assertIn("'modded class Magazine'", errors[1]["message"])
        assert_standard_findings(self, result)

    def test_script_subclasses_of_magazine_pass(self):
        _code, result = script_validator.run([str(ENGINE / "ok_130")])

        # `modded class Ammunition_Base`, `modded class ItemBase`, a class
        # extending Magazine, and the names in a comment and a string.
        self.assertEqual([], _errors_of(result, ENGINE_RULE))

    def test_sp568_rejects_each_engine_target(self):
        for name, hint in (
            ("EntityAI", "ItemBase"),
            ("DayZCreatureAI", "ZombieBase"),
            ("DamageSystem", "caller"),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                folder = pathlib.Path(tmp) / "scripts" / "3_Game"
                folder.mkdir(parents=True)
                (folder / "probe.c").write_text(
                    "// SP-568\nmodded class " + name + "\n{\n}\n", encoding="utf-8"
                )
                code, result = script_validator.run([tmp])
                self.assertEqual(1, result["info"]["files_scanned"])
                self.assertEqual(1, code)
                self.assertEqual("FAIL", result["status"])
                self.assertEqual(1, len(result["errors"]))
                error = result["errors"][0]
                self.assertEqual(ENGINE_RULE, error["rule_id"])
                self.assertEqual("FAIL", error["severity"])
                self.assertEqual("probe.c", pathlib.Path(error["file"]).name)
                self.assertEqual(2, error["line"])
                self.assertIn("Engine class '" + name + "' cannot be modded.", error["message"])
                self.assertIn("Unknown type '" + name + "'", error["message"])
                self.assertIn(hint, error["message"])
                assert_standard_findings(self, result)

    def test_sp568_ignores_script_targets_and_inactive_text(self):
        source = (
            "modded class ItemBase {}\n"
            "modded class ZombieBase {}\n"
            "modded class AnimalBase {}\n"
            "modded class ComponentsBank {}\n"
            "modded class EntityAIHelper {}\n"
            "class FX_Thing extends EntityAI {}\n"
            "// modded class DamageSystem\n"
            "/* modded class DayZCreatureAI */\n"
            'void F() { Print("modded class EntityAI"); }\n'
            "#define FX_OFF\n#ifndef FX_OFF\nmodded class DamageSystem {}\n#endif\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            (pathlib.Path(tmp) / "controls.c").write_text(source, encoding="utf-8")
            code, result = script_validator.run([tmp])
        self.assertEqual(1, result["info"]["files_scanned"])
        self.assertEqual([], result["errors"])
        self.assertEqual(0, code)

    def test_sp568_matches_split_declarations_in_optional_mods(self):
        source = (
            "#ifdef FX_DEPENDENCY\n"
            "modded /* comment */ class\n"
            "    DamageSystem {}\n"
            "#endif\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            (pathlib.Path(tmp) / "conditional.c").write_text(source, encoding="utf-8")
            code, result = script_validator.run([tmp])
        self.assertEqual(1, code)
        errors = _errors_of(result, ENGINE_RULE)
        self.assertEqual([2], [e["line"] for e in errors])
        self.assertIn("'modded class DamageSystem'", errors[0]["message"])

    def test_only_the_whole_class_name_counts(self):
        from detectors.es_modded_engine_class import check_es_modded_engine_class

        self.assertEqual(
            [], check_es_modded_engine_class("modded class TransportX\n{\n}\n", "x.c")
        )



NAMED = FIXTURES / "variable_named_as_type"
NAMED_RULE = "ES-VARIABLE-NAMED-AS-TYPE"


def _named_errors(source, rel_path="scripts/4_World/x.c", external=(),
                  vanilla=NAMED / "vanilla"):
    from detectors.es_variable_named_as_type import (
        check_es_variable_named_as_type,
    )
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    return check_es_variable_named_as_type(
        [(rel_path, strip(source))],
        [(path, strip(text)) for path, text in external],
        vanilla,
    )


def _named_skips(result):
    return [
        s for s in result["info"].get("skipped_checks", [])
        if s["rule_id"] == NAMED_RULE
    ]


class TestVariableNamedAsType(unittest.TestCase):
    """ES-VARIABLE-NAMED-AS-TYPE: a variable, member or parameter named as a type.

    Inbox fb-20260928-025254-35c1 (corrected by 7ce1), DayZDiag 1.29:
    `bool Debug;` in a 4_World settings class, "Variable name 'Debug' already
    used as type name".
    """

    def test_ticket_member_fails_with_the_vanilla_tree(self):
        exit_code, result = script_validator.run(
            [str(NAMED / "bad"), "--vanilla-root", str(NAMED / "vanilla")]
        )

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, NAMED_RULE)
        self.assertEqual([9], [e["line"] for e in errors])
        self.assertIn("'Debug'", errors[0]["message"])
        self.assertIn("vanilla scripts tree", errors[0]["message"])
        self.assertIn("fx_settings.c", errors[0]["file"])
        self.assertEqual([], _named_skips(result))
        assert_standard_findings(self, result)

    def test_without_the_vanilla_tree_the_vanilla_part_is_skipped(self):
        _code, result = script_validator.run([str(NAMED / "bad")])

        self.assertEqual([], _errors_of(result, NAMED_RULE))
        skips = _named_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("vanilla type", skips[0]["reason"])
        terse = script_validator.format_terse(result)
        self.assertIn("SKIP %s" % NAMED_RULE, terse)

    def test_usage_lower_case_comments_strings_and_dead_code_pass(self):
        _code, result = script_validator.run(
            [str(NAMED / "ok"), "--vanilla-root", str(NAMED / "vanilla")]
        )

        # `Debug.Log(...)`, `Insert(new Debug)`, a member `debug`,
        # `Debug m_Logger`, `bool Debug;`
        # in a comment, a string and #if 0, a 4_World local named like a
        # 5_Mission type, and a name only a vanilla comment declares.
        self.assertEqual([], _errors_of(result, NAMED_RULE))

    def test_local_parameter_later_declarator_and_foreach(self):
        source = (
            "class C\n{\n"
            "    void F(int FX_VanillaEnum)\n    {\n"
            "        Widget map = null;\n"
            "        int a = 1, FX_VanillaTypedef;\n"
            "        foreach (int Debug : m_List)\n        {\n        }\n"
            "    }\n}\n"
        )
        errors, skipped = _named_errors(source)

        self.assertEqual(
            [(3, "FX_VanillaEnum"), (5, "map"), (6, "FX_VanillaTypedef"),
             (7, "Debug")],
            [(e["line"], e["message"].split("'")[1]) for e in errors],
        )
        self.assertEqual([], skipped)

    def test_a_type_is_seen_from_its_module_and_above(self):
        source = "class C\n{\n    int FX_MissionOnly;\n}\n"

        self.assertEqual([], _named_errors(source)[0])
        self.assertEqual(
            [3],
            [e["line"] for e in _named_errors(
                source, rel_path="scripts/5_Mission/x.c")[0]],
        )

    def test_addon_and_external_types_are_judged_without_vanilla(self):
        source = (
            "class FX_Own\n{\n}\n"
            "class C\n{\n    int FX_Own;\n    int FX_Dep;\n    bool Debug;\n}\n"
        )
        external = [("scripts/3_Game/dep.c", "class FX_Dep\n{\n}\n")]
        errors, skipped = _named_errors(source, external=external, vanilla=None)

        self.assertEqual([6, 7], [e["line"] for e in errors])
        self.assertIn("declared in the addon", errors[0]["message"])
        self.assertIn("--external-scripts", errors[1]["message"])
        self.assertEqual([NAMED_RULE], [s["rule_id"] for s in skipped])

    def test_a_type_outside_any_module_counts_only_in_its_own_file(self):
        source = "class C\n{\n    int FX_Loose;\n}\n"
        external = [("dep.c", "class FX_Loose\n{\n}\n")]

        self.assertEqual([], _named_errors(source, external=external)[0])
        # Two files outside any module may compile in different modules.
        self.assertEqual(
            [], _named_errors(source, rel_path="x.c", external=external)[0]
        )
        own = "class FX_Loose\n{\n}\n" + source
        self.assertEqual(
            [6], [e["line"] for e in _named_errors(own, rel_path="x.c")[0]]
        )

    def test_a_file_outside_any_module_is_judged_against_1_core_only(self):
        # Mods pass of #113, 2026-10-17: a member `Attachments` in a mod
        # recovered without its module folders was reported against the
        # 5_Mission class Attachments; the classes that use it are 4_World.
        source = (
            "class C\n{\n    int FX_MissionOnly;\n    int Debug;\n"
            "    int Managed;\n}\n"
        )
        errors, _skipped = _named_errors(
            source, rel_path="Scripts/HM_Virtual_Garage/x.c"
        )

        self.assertEqual(
            [(5, "Managed")],
            [(e["line"], e["message"].split("'")[1]) for e in errors],
        )

    def test_template_arguments_and_typedef_names_are_not_declarators(self):
        # Vanilla control 2026-10-13: commas between template arguments and a
        # typedef's own name were read as declarators (104 findings on 1.29,
        # 109 on 1.30), e.g. `Param3<bool, vector, int> x` and
        # `typedef map<string,ref array<string>> DamageZoneMap;`. Second Codex
        # review of #113 (J1): again with a space or a tab before the `<`.
        # A nested template is stepped over whole, so the arguments after it
        # are still inside the outer one (Codex review of #114, M2).
        source = (
            "typedef map<string, ref array<Debug>> FX_OwnMap;\n"
            "class C\n{\n"
            "    ref Param3<int, Debug, Debug> m_Pair;\n"
            "    void F(Param2<int, Debug> p, int Debug)\n    {\n"
            "        float r = Param2<float, Debug>.Cast(p).param1;\n"
            "        auto q = new Param3<int, Debug, int>(0, null, 0);\n"
            "        auto s = new Param3 <int, Debug, int>(0, null, 0);\n"
            "        auto t = new Param3\t<int, Debug, int>(0, null, 0);\n"
            "        auto u = new Param3<array<int>, Debug, int>(null, null, 0);\n"
            "        ref map<int, Debug> m, map;\n"
            "    }\n}\n"
        )
        errors, _skipped = _named_errors(source)

        # Still reported: the parameter after a template-typed one, and the
        # later declarator after a template-typed local.
        self.assertEqual(
            [(5, "Debug"), (12, "map")],
            [(e["line"], e["message"].split("'")[1]) for e in errors],
        )

    def test_a_type_that_never_compiles_with_the_name_is_no_type(self):
        # Codex review of #113 (H1): a type declared where it never compiles,
        # or only in the other branch of the name's block, failed valid code.
        cases = [
            "#if 0\nclass FX_Gone\n{\n}\n#endif\n"
            "class C\n{\n    int FX_Gone;\n}\n",
            "#define FX_ON\n#ifndef FX_ON\nclass FX_Gone\n{\n}\n#endif\n"
            "class C\n{\n    int FX_Gone;\n}\n",
            "#ifdef FX_X\nclass FX_Gone\n{\n}\n#else\n"
            "class C\n{\n    int FX_Gone;\n}\n#endif\n",
        ]
        for source in cases:
            self.assertEqual([], _named_errors(source, vanilla=None)[0], source)

        # Under another mod's #ifdef the type compiles: with the name outside
        # the block, in the same branch, or in a branch of another file's block.
        outside = (
            "#ifdef FX_X\nclass FX_Opt\n{\n}\n#endif\n"
            "class C\n{\n    int FX_Opt;\n}\n"
        )
        same_branch = (
            "#ifdef FX_X\nclass FX_Opt\n{\n}\n"
            "class C\n{\n    int FX_Opt;\n}\n#endif\n"
        )
        other_file = "#ifdef FX_X\n#else\nclass C\n{\n    int FX_Opt;\n}\n#endif\n"
        external = [("scripts/3_Game/dep.c", "#ifdef FX_X\nclass FX_Opt\n{\n}\n#endif\n")]
        self.assertEqual(
            [8], [e["line"] for e in _named_errors(outside, vanilla=None)[0]]
        )
        self.assertEqual(
            [7], [e["line"] for e in _named_errors(same_branch, vanilla=None)[0]]
        )
        self.assertEqual(
            [5],
            [e["line"] for e in _named_errors(
                other_file, external=external, vanilla=None)[0]],
        )

    def test_opposite_tests_of_one_macro_never_compile_together(self):
        # Second Codex review of #113 (H1, partial): the type under
        # `#ifdef FX_ON` and the name under a later `#ifndef FX_ON`, or under
        # an `#ifndef FX_ON` inside the type's block, failed valid code. An
        # `#if 0` block inside the type's block does not end it.
        cases = [
            "#ifdef FX_ON\nclass FX_Gone\n{\n}\n#endif\n"
            "#ifndef FX_ON\nclass C\n{\n    int FX_Gone;\n}\n#endif\n",
            "#ifdef FX_ON\n#if 0\n#endif\nclass FX_Gone\n{\n}\n#endif\n"
            "#ifndef FX_ON\nclass C\n{\n    int FX_Gone;\n}\n#endif\n",
            "#ifdef FX_ON\n#else\nclass FX_Gone\n{\n}\n#endif\n"
            "#ifdef FX_ON\nclass C\n{\n    int FX_Gone;\n}\n#endif\n",
            "#ifdef FX_ON\nclass FX_Gone\n{\n}\n"
            "class C\n{\n#ifndef FX_ON\n    int FX_Gone;\n#endif\n}\n#endif\n",
            "#ifdef FX_ON\n#ifndef FX_ON\nclass FX_Gone\n{\n}\n#endif\n#endif\n"
            "class C\n{\n    int FX_Gone;\n}\n",
        ]
        for source in cases:
            self.assertEqual([], _named_errors(source, vanilla=None)[0], source)
        nested = "class C\n{\n#ifdef FX_ON\n#ifndef FX_ON\n    bool Debug;\n#endif\n#endif\n}\n"
        self.assertEqual([], _named_errors(nested)[0])

        # Still reported: the same test twice, tests of two macros, and a
        # macro the file #defines or #undefs between the two blocks.
        reported = [
            ("#ifdef FX_ON\nclass FX_Opt\n{\n}\n#endif\n"
             "#ifdef FX_ON\nclass C\n{\n    int FX_Opt;\n}\n#endif\n", [9]),
            ("#ifdef FX_ON\nclass FX_Opt\n{\n}\n#endif\n"
             "#ifndef FX_OFF\nclass C\n{\n    int FX_Opt;\n}\n#endif\n", [9]),
            ("#ifndef FX_ON\nclass FX_Opt\n{\n}\n#endif\n#define FX_ON\n"
             "#ifdef FX_ON\nclass C\n{\n    int FX_Opt;\n}\n#endif\n", [10]),
            ("#ifdef FX_ON\nclass FX_Opt\n{\n}\n#endif\n#undef FX_ON\n"
             "#ifndef FX_ON\nclass C\n{\n    int FX_Opt;\n}\n#endif\n", [10]),
        ]
        for source, lines in reported:
            self.assertEqual(
                lines,
                [e["line"] for e in _named_errors(source, vanilla=None)[0]],
                source,
            )

    def test_a_comparison_hides_no_later_declarator(self):
        # Codex review of #113 (H4): the `<` of a comparison was read as
        # opening template arguments, so the later declarator went unseen.
        source = (
            "class C\n{\n    void F(int a, int b)\n    {\n"
            "        bool first = a < b, Debug = false;\n"
            "        bool second = a<b, map;\n"
            "    }\n}\n"
        )
        errors, _skipped = _named_errors(source)

        self.assertEqual(
            [(5, "Debug"), (6, "map")],
            [(e["line"], e["message"].split("'")[1]) for e in errors],
        )

    def test_line_tests_cost_grows_with_the_lines(self):
        # Fourth Codex review of #113 (L1): line_tests ran its #define/#undef
        # pattern over the whole text, and its \s* ran on across blank lines.
        # On two machines these 64 000 lines took 30 s and 31 s, and take 0.1 s.
        # Wall time: on the owner's PC process_time() reads a fraction of the
        # time the CPU spends.
        from shared.dead_branches import line_tests

        start = time.perf_counter()
        line_tests("    \n" * 64000)

        self.assertLess(time.perf_counter() - start, 2)

    def test_lines_are_counted_once_per_file(self):
        # Fourth Codex review of #113 (L2): the rule counted lines from the
        # start of the file for each name that is a type. On two machines
        # these 64 000 members took 42 s and 62 s, and take 1.5 s.
        source = (
            "#ifdef X\nclass Debug\n{\n}\n#else\nclass A\n{\n"
            + "    int Debug; // the member is named like the type\n" * 64000
            + "}\n#endif\n"
        )

        start = time.perf_counter()
        errors, _skipped = _named_errors(source, vanilla=None)

        self.assertLess(time.perf_counter() - start, 10)
        self.assertEqual([], errors)

    def test_template_arguments_are_read_once_per_file(self):
        # Codex review of #114 (M2): at each comma of a declaration the rule
        # read the statement again from its start, looking for template
        # arguments. These 16 000 names in 117 KB took 46 s and 48 s on two
        # machines, and take 0.05 s.
        source = (
            "class A\n{\n    int "
            + ", ".join(f"m{i}" for i in range(16000))
            + ";\n}\n"
        )

        start = time.perf_counter()
        errors, _skipped = _named_errors(source, vanilla=None)

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual([], errors)

    def test_shift_chains_are_read_once_per_file(self):
        # Codex review of #115 (N1): a `<` that opened no template was read up
        # to the end of its statement, so a chain of shifts with no comma grew
        # with the square of its length. These 16 000 shifts in 80 KB took 37 s.
        source = (
            "class A\n{\n    void F()\n    {\n        int value = 1"
            + " << 0" * 16000
            + ";\n    }\n}\n"
        )

        start = time.perf_counter()
        errors, _skipped = _named_errors(source, vanilla=None)

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual([], errors)

    def test_template_arguments_end_at_their_own_bracket(self):
        # Inbox fb-20261017-175254-e6d6: the same statement as in
        # TestReservedWordIdentifier took 9 s, and takes 0.04 s.
        source = (
            "class A\n{\n    void F()\n    {\n        auto x = new Param<"
            + "array<int>, " * 7999
            + "array<int>>(1);\n    }\n}\n"
        )

        start = time.perf_counter()
        errors, _skipped = _named_errors(source, vanilla=None)

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual([], errors)

    def test_a_type_with_templates_five_deep_is_read(self):
        # Codex review of e6d6, E1 and E3, with a later declarator after two
        # comparisons: the walk reads the source, not the blanked text.
        source = (
            "class C\n{\n"
            "    map<string, ref map<string, ref map<string, ref map<string,"
            " ref array<int>>>>> Debug;\n"
            "    void F()\n    {\n"
            "        bool first = a < b, Debug = c > d;\n"
            "    }\n}\n"
        )
        errors, skipped = _named_errors(source)

        self.assertEqual(
            [(3, "Debug"), (6, "Debug")],
            [(e["line"], e["message"].split("'")[1]) for e in errors],
        )
        self.assertEqual([], skipped)

    def test_vanilla_closers_and_one_line_ifs_hide_no_name(self):
        # Codex review of e6d6: E4, vanilla closes a template with one `>` too
        # many (`map<string, int>> name;`, 3_game/global/ammotypes.c:80 on
        # 1.30); E7, in `if (a < b) ... if (c > d)` no template runs from the
        # `<` to the `>`.
        source = (
            "class C\n{\n"
            "    static ref map<string, int>> Debug;\n"
            "    void F(array<int> values, int a, int b, int c, int d)\n    {\n"
            "        if (a < b) foreach (int Debug : values) if (c > d) Print(Debug);\n"
            "    }\n}\n"
        )
        errors, skipped = _named_errors(source)

        self.assertEqual(
            [(3, "Debug"), (6, "Debug")],
            [(e["line"], e["message"].split("'")[1]) for e in errors],
        )
        self.assertEqual([], skipped)

    def test_each_declaration_is_read_once(self):
        # Codex review of e6d6, E5: each parameter on a line of its own read on
        # to the `)`. These 2 400 took 7.6 s, and take 0.02 s.
        source = (
            "class A\n{\n    void F(\n"
            + ",\n".join("        int a%d" % i for i in range(2400))
            + ")\n    {\n    }\n}\n"
        )

        start = time.perf_counter()
        errors, _skipped = _named_errors(source, vanilla=None)

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual([], errors)

    def test_a_folder_without_class_managed_is_no_vanilla_tree(self):
        errors, skipped = _named_errors(
            "class C\n{\n    bool Debug;\n}\n", vanilla=NAMED / "bad"
        )

        self.assertEqual([], errors)
        self.assertIn("declares no class Managed", skipped[0]["reason"])



CAST = FIXTURES / "cast_unrelated_types"
CAST_RULE = "ES-CAST-UNRELATED-TYPES"


def _cast_errors(source, external=(), vanilla=CAST / "vanilla"):
    from detectors.es_cast_unrelated_types import check_es_cast_unrelated_types
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    return check_es_cast_unrelated_types(
        [("scripts/5_Mission/x.c", strip(source))],
        [(path, strip(text)) for path, text in external],
        vanilla,
    )


class TestCastUnrelatedTypes(unittest.TestCase):
    """ES-CAST-UNRELATED-TYPES: `X.Cast(y)` between classes on separate branches.

    Inbox fb-20261009-122148-c852, DayZDiag 1.29: `IngameHud.Cast(mission)`
    with `Mission mission`, "Types 'IngameHud' and 'Mission' are not related".
    """

    def test_ticket_repro_fails(self):
        exit_code, result = script_validator.run(
            [str(CAST / "bad"), "--vanilla-root", str(CAST / "vanilla")]
        )

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, CAST_RULE)
        self.assertEqual([12], [e["line"] for e in errors])
        self.assertIn("'IngameHud.Cast(mission)'", errors[0]["message"])
        self.assertIn("IngameHud > Hud > Managed", errors[0]["message"])
        self.assertIn("fx_hudhook.c", errors[0]["file"])
        assert_standard_findings(self, result)

    def test_without_the_vanilla_tree_nothing_is_judged(self):
        _code, result = script_validator.run([str(CAST / "bad")])

        self.assertEqual([], _errors_of(result, CAST_RULE))

    def test_related_and_unknown_casts_pass(self):
        _code, result = script_validator.run(
            [str(CAST / "ok"), "--vanilla-root", str(CAST / "vanilla")]
        )

        # Down- and up-casts, the HUD from GetHud(), a call's result, an
        # undeclared name, a typedef, Class, a parameter of a related type,
        # and the ticket's cast in a comment, a string and #if 0.
        self.assertEqual([], _errors_of(result, CAST_RULE))

    def test_a_parameter_and_a_member_are_resolved(self):
        source = (
            "class C\n{\n    Mission m_Mission;\n\n"
            "    void F(Mission param, int n)\n    {\n"
            "        IngameHud.Cast(param);\n"
            "        IngameHud.Cast(m_Mission);\n"
            "    }\n}\n"
        )

        self.assertEqual([7, 8], [e["line"] for e in _cast_errors(source)])

    def test_a_local_of_a_closed_block_is_out_of_scope(self):
        source = (
            "class C\n{\n    Hud m_X;\n\n    void F()\n    {\n"
            "        if (m_X)\n        {\n            Mission m_X = null;\n"
            "        }\n        IngameHud.Cast(m_X);\n"
            "        Mission m_Y = null;\n        IngameHud.Cast(m_Y);\n"
            "    }\n}\n"
        )

        self.assertEqual([13], [e["line"] for e in _cast_errors(source)])

    def test_a_local_after_a_case_label_is_resolved(self):
        # Codex review of #125, F1: on the line of its label the local was
        # passed over for the member of that name.
        source = (
            "class C\n{\n    Hud m_X;\n\n    void F(int n)\n    {\n"
            "        switch (n)\n        {\n"
            "            case 0: Mission m_X = null;\n"
            "                IngameHud.Cast(m_X);\n                break;\n"
            "        }\n    }\n}\n"
        )

        self.assertEqual([10], [e["line"] for e in _cast_errors(source)])

    def test_unresolvable_chains_and_declarations_are_skipped(self):
        cases = {
            # a parent nobody declares
            "class FX_A : FX_Nowhere\n{\n}\n"
            "void F(Mission m)\n{\n    FX_A.Cast(m);\n}\n",
            # two parents for one class
            "class FX_B : Hud\n{\n}\n"
            "#ifdef FX_OTHER\nclass FX_B : IngameHud\n{\n}\n#endif\n"
            "void F(Mission m)\n{\n    FX_B.Cast(m);\n}\n",
            # only a modded declaration
            "modded class FX_Unseen\n{\n}\n"
            "void F(Mission m)\n{\n    FX_Unseen.Cast(m);\n}\n",
            # a template class, a template-typed and an array variable
            "class FX_T<Class T>\n{\n}\n"
            "void F(array<Mission> a, Mission b[2])\n{\n"
            "    FX_T.Cast(a);\n    IngameHud.Cast(a);\n    IngameHud.Cast(b);\n}\n",
            # a later declarator makes the name unknown, even with a member
            "class C\n{\n    Mission m;\n    void F()\n    {\n"
            "        Hud a, m;\n        IngameHud.Cast(m);\n    }\n}\n",
            # a template class as the target
            "class FX_T<Class T>\n{\n}\n"
            "void F(Mission m)\n{\n    FX_T.Cast(m);\n}\n",
            # a name that is a template parameter somewhere
            "class FX_Box<Class FX_Item>\n{\n}\nclass FX_Item\n{\n}\n"
            "void F(Mission m)\n{\n    FX_Item.Cast(m);\n}\n",
            # a class that is also a typedef, and a primitive declared as a class
            "class FX_Dual\n{\n}\ntypedef Hud FX_Dual;\nclass int\n{\n}\n"
            "void F(Mission m, int i)\n{\n    FX_Dual.Cast(m);\n"
            "    IngameHud.Cast(i);\n}\n",
            # Class, the implicit root of every class
            "void F(Mission m)\n{\n    Class.Cast(m);\n}\n",
            # a parent cycle
            "class FX_C1 : FX_C2\n{\n}\nclass FX_C2 : FX_C1\n{\n}\n"
            "void F(Mission m)\n{\n    FX_C1.Cast(m);\n}\n",
            # a parent behind a directive in the header (Codex review of
            # #113, H2), after `:` and after `extends`
            "class FX_D\n#ifdef FX_X\n    : Mission\n#endif\n{\n}\n"
            "void F(FX_D d)\n{\n    Mission.Cast(d);\n}\n",
            "class FX_E extends\n#ifdef FX_X\n    Mission\n#else\n    Hud\n"
            "#endif\n{\n}\nvoid F(FX_E e)\n{\n    Mission.Cast(e);\n}\n",
            # the cast under #if 0
            "void F(Mission m)\n{\n#if 0\n    IngameHud.Cast(m);\n#endif\n}\n",
            # two types in two branches, for a local and for a member
            "void F()\n{\n#ifdef FX_A\n    Mission x;\n#else\n"
            "    MissionGameplay x;\n#endif\n    IngameHud.Cast(x);\n}\n",
            "class C\n{\n#ifdef FX_A\n    Mission m_X;\n#else\n"
            "    MissionGameplay m_X;\n#endif\n"
            "    void F()\n    {\n        IngameHud.Cast(m_X);\n    }\n}\n",
            # a parameter of another method is no member
            "class C\n{\n    void G(Mission m_P)\n    {\n    }\n"
            "    void F()\n    {\n        IngameHud.Cast(m_P);\n    }\n}\n",
            # a local of another method is no member
            "class C\n{\n    void G()\n    {\n        Mission m_Z;\n    }\n"
            "    void F()\n    {\n        IngameHud.Cast(m_Z);\n    }\n}\n",
            # a local under #if 0 does not hide the member
            "class C\n{\n    Hud m_Q;\n    void F()\n    {\n#if 0\n"
            "        Mission m_Q;\n#endif\n        IngameHud.Cast(m_Q);\n    }\n}\n",
            # this, and an enum
            "enum FX_E\n{\n    A\n}\n"
            "void F(FX_E e)\n{\n    IngameHud.Cast(this);\n    IngameHud.Cast(e);\n}\n",
        }
        for source in cases:
            self.assertEqual([], _cast_errors(source), source)

    def test_modded_class_keeps_the_hierarchy_and_addon_classes_resolve(self):
        source = (
            "modded class Mission\n{\n}\n"
            "class FX_Own\n{\n}\n"
            "void F(Mission m, FX_Own o)\n{\n"
            "    MissionGameplay.Cast(m);\n    IngameHud.Cast(o);\n}\n"
        )

        self.assertEqual([10], [e["line"] for e in _cast_errors(source)])
        modded_with_parent = (
            "modded class IngameHud\n{\n}\n"
            "void F(Mission m)\n{\n    IngameHud.Cast(m);\n}\n"
        )
        self.assertEqual(
            [6], [e["line"] for e in _cast_errors(modded_with_parent)]
        )
        forward = (
            "class IngameHud;\n"
            "void F(Mission m)\n{\n    IngameHud.Cast(m);\n}\n"
        )
        self.assertEqual([4], [e["line"] for e in _cast_errors(forward)])
        returned = (
            "Mission F(Mission m)\n{\n    if (!m)\n        return m;\n"
            "    return IngameHud.Cast(m);\n}\n"
        )
        self.assertEqual([5], [e["line"] for e in _cast_errors(returned)])
        # Without the vanilla tree IngameHud's chain does not resolve.
        self.assertEqual([], _cast_errors(source, vanilla=None))
        # Classes the addon and an external root declare whole still do.
        own = "class FX_P\n{\n}\nvoid F(FX_P p)\n{\n    FX_Q.Cast(p);\n}\n"
        external = [("scripts/3_Game/q.c", "class FX_Q\n{\n}\n")]
        self.assertEqual(
            [6], [e["line"] for e in _cast_errors(own, external, vanilla=None)]
        )


class TestFileScopes(unittest.TestCase):
    """The lookups of ES-CAST-UNRELATED-TYPES and ES-PROTECTED-METHOD-CROSS-CLASS.

    Mods pass of #113, 2026-10-17: counting lines from the start of the file
    and scanning every method and class body at each call kept the protected
    method rule running for more than 20 minutes on a 10 MB file. FileScopes
    reads them once; it must give what the scans gave.
    """

    SOURCE = (
        "class FX_A\n{\n    FX_A m_X;\n    void F()\n    {\n        m_X.G();\n"
        "    }\n"
        # A class header inside a body: its braces nest in FX_A's.
        "class FX_In\n{\n    void H()\n    {\n    }\n}\n"
        "    void G()\n    {\n        m_X.G();\n    }\n}\n"
        "void Loose()\n{\n}\n"
        "class FX_B\n{\n    Managed m_X;\n    void K()\n    {\n        m_X.G();\n"
        "    }\n}\n"
    )

    def _scopes(self):
        from detectors.es_cast_unrelated_types import FileScopes
        from stripper import strip_enforce_comments_and_strings

        stripped = strip_enforce_comments_and_strings(self.SOURCE, "x.c")[0]
        return stripped, FileScopes(stripped)

    def test_lookups_give_what_the_scans_gave(self):
        from detectors.es_cast_unrelated_types import _class_regions
        from shared.method_recognition import find_method_for_line, find_method_regions

        stripped, scopes = self._scopes()
        methods = find_method_regions(stripped)
        regions = _class_regions(stripped)

        self.assertEqual(3, len(regions))
        for line in range(stripped.count("\n") + 3):
            self.assertEqual(find_method_for_line(methods, line), scopes.method(line))
        for at in range(len(stripped) + 1):
            self.assertEqual(stripped.count("\n", 0, at) + 1, scopes.line(at))
            around = [r for r in regions if r[0] < at < r[1]]
            self.assertEqual(max(around) if around else None, scopes.class_body(at))

    def test_a_member_is_read_in_its_own_class_body(self):
        from detectors.es_cast_unrelated_types import _argument_type

        stripped, scopes = self._scopes()
        calls = [i for i in range(len(stripped)) if stripped.startswith("m_X.G(", i)]

        # F and G of FX_A (G after the nested body), then K of FX_B.
        self.assertEqual(
            ["FX_A", "FX_A", "Managed"],
            [_argument_type(stripped, scopes, "m_X", at) for at in calls],
        )


class TestMethodSignatureCollection(unittest.TestCase):
    """find_method_regions, which FileScopes and nine other rules read.

    Second mods pass of #113, 2026-10-17: it collected a signature at every
    line, and from a "(" that never closes each one ran to the end of the
    file, rebuilding the string at every line. Two recovered volumes (files
    of up to 20 MB of binary data) still passed 20 minutes, and method headers
    split by #ifdef branches took 21 s for 135 KB (second Codex review, J2).
    Only a line that can start a signature is read now, and each is read up
    to what METHOD_SIGNATURE_RE needs, from tables built once per file.
    """

    SPLIT = (
        "class C\n{\n#ifdef X\n    void F(int a,\n#else\n    void F(int a, int b,\n"
        "#endif\n        int c)\n    {\n    }\n}\n"
    )

    def test_only_a_line_that_can_start_a_signature_is_read(self):
        from shared import method_recognition

        source = "\n".join(
            [
                "x = Foo(a,",  # "=" before the "("
                "Print(a,",  # one word before it
                "\ufffd(",  # binary data read with errors="replace"
                "void F(int a,",
                "    int b)",
                "{",
                "}",
            ]
        )
        read = []
        collect = method_recognition._Signatures.collect

        def counted(signatures, start):
            read.append(start)
            return collect(signatures, start)

        with mock.patch.object(method_recognition._Signatures, "collect", counted):
            methods = method_recognition.find_method_regions(source)

        self.assertEqual([3], read)
        self.assertEqual(
            [("F", "int a, int b", 6)],
            [(m["name"], m["params"], m["brace_line"]) for m in methods],
        )

    def test_the_reader_gives_what_collect_method_signature_gives(self):
        from shared import method_recognition as recognition

        sources = (
            self.SPLIT,
            "void T((int a)\n{\n}\n",  # the "{" after ")" is on the next line
            "void K(int a\n{\n}\n",  # no ")" at all
            "void Q(int a,\n\n int b)\n\n{\n}\n",
            "void F(int a) { }\n",
        )
        groups = ("indent", "return_type", "name", "params", "brace")
        for source in sources:
            lines = source.split("\n")
            signatures = recognition._Signatures(lines)
            for start, line in enumerate(lines):
                if not recognition.may_start_method_signature(line):
                    continue
                with self.subTest(source=source, start=start):
                    full, end = recognition.collect_method_signature(lines, start)
                    read, read_end = signatures.collect(start)
                    self.assertEqual(end, read_end)
                    whole = recognition.METHOD_SIGNATURE_RE.match(full)
                    cut = recognition.METHOD_SIGNATURE_RE.match(read)
                    self.assertEqual(
                        whole and [whole.group(g) for g in groups],
                        cut and [cut.group(g) for g in groups],
                    )

    def test_a_header_that_never_closes_is_not_read_to_the_end(self):
        from shared import method_recognition

        lines = (self.SPLIT * 200).split("\n")
        signature, end = method_recognition._Signatures(lines).collect(3)

        self.assertEqual(len(lines) - 1, end)
        self.assertEqual(
            "    void F(int a, #else void F(int a, int b, #endif int c) {", signature
        )


STATIC_MEMBER = FIXTURES / "undeclared_static_member"
STATIC_MEMBER_RULE = "ES-UNDECLARED-STATIC-MEMBER"


def _static_member_errors(sources, external=(), vanilla=None):
    from detectors.es_undeclared_static_member import (
        check_es_undeclared_static_member,
    )
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    if isinstance(sources, str):
        sources = [("scripts/4_World/x.c", sources)]
    return check_es_undeclared_static_member(
        [(path, strip(text)) for path, text in sources],
        [(path, strip(text)) for path, text in external],
        vanilla,
    )


class TestUndeclaredStaticMember(unittest.TestCase):
    """ES-UNDECLARED-STATIC-MEMBER: `Class.Member` the addon's class lacks.

    Inbox fb-20261006-002741-28fa (LFSkateboard): ANIM_SWAP_ENABLED deleted
    from LFSK_Constants while seven call sites still read it; DayZ refused
    the World module on the first boot.
    """

    def test_ticket_repro_fails(self):
        exit_code, result = script_validator.run([str(STATIC_MEMBER / "bad")])

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, STATIC_MEMBER_RULE)
        self.assertEqual([9, 11], [e["line"] for e in errors])
        self.assertIn("'FX_Constants.ANIM_SWAP_ENABLED'", errors[0]["message"])
        self.assertIn("'FX_Constants.Reload('", errors[1]["message"])
        self.assertIn("fx_ride.c", errors[0]["file"])
        assert_standard_findings(self, result)

    def test_declared_inherited_and_foreign_members_pass(self):
        _code, result = script_validator.run([str(STATIC_MEMBER / "ok")])

        # A const and a method of an addon ancestor, a const under #ifdef, a
        # member of a modded declaration in another module, Cast, a class
        # whose parent is not the addon's, and the bad reference in a
        # comment, a string and #if 0.
        self.assertEqual([], _errors_of(result, STATIC_MEMBER_RULE))

    def test_every_addon_declaration_and_ancestor_counts(self):
        sources = [
            ("scripts/3_Game/a.c",
             "class FX_Base\n{\n    static int A;\n}\n"
             "class FX_K : FX_Base\n{\n    static int B;\n}\n"),
            ("scripts/4_World/b.c",
             "modded class FX_K\n{\n    static int C()\n    {\n"
             "        return D;\n    }\n}\n"
             "void F()\n{\n    int x = FX_K.A + FX_K.B + FX_K.C();\n"
             "    x = FX_K.D;\n    x = FX_K.E;\n}\n"),
        ]

        # D is only read inside a method body, so it is no declaration.
        self.assertEqual(
            [11, 12], [e["line"] for e in _static_member_errors(sources)]
        )

    def test_template_arguments_after_a_space_declare_no_variable(self):
        # Codex review of e6d6, E8: with a space or a tab before the `<`,
        # `ref AuditEntry,` among template arguments over lines declared
        # AuditEntry, so a member its class lacks went unreported.
        for gap in (" ", "\t"):
            with self.subTest(gap=repr(gap)):
                source = (
                    "class AuditEntry\n{\n    static int AUDIT_FOUND;\n}\n"
                    "class FX_A\n{\n    void F()\n    {\n"
                    "        auto p = new map" + gap + "<\n"
                    "            ref AuditEntry, bool>();\n"
                    "        int x = AuditEntry.AUDIT_MISSING;\n"
                    "    }\n}\n"
                )

                self.assertEqual(
                    [11], [e["line"] for e in _static_member_errors(source)]
                )

    def test_classes_not_wholly_the_addons_are_skipped(self):
        cases = {
            # a parent nobody declares, or one outside the addon
            "class FX_A : FX_Nowhere\n{\n}\nvoid F()\n{\n    FX_A.X;\n}\n",
            # only a modded declaration
            "modded class FX_M\n{\n}\nvoid F()\n{\n    FX_M.X;\n}\n",
            # two parents for one class
            "class FX_P1\n{\n}\nclass FX_P2\n{\n}\n"
            "class FX_B : FX_P1\n{\n}\n#ifdef FX_O\nclass FX_B : FX_P2\n{\n}\n"
            "#endif\nvoid F()\n{\n    FX_B.X;\n}\n",
            # a template class
            "class FX_T<Class T>\n{\n}\nvoid F()\n{\n    FX_T.X;\n}\n",
            # an enum, and a class that is also a typedef
            "enum FX_E\n{\n    A\n}\nclass FX_D\n{\n}\ntypedef FX_E FX_D;\n"
            "void F()\n{\n    FX_E.X;\n    FX_D.X;\n}\n",
            # a parent cycle
            "class FX_C1 : FX_C2\n{\n}\nclass FX_C2 : FX_C1\n{\n}\n"
            "void F()\n{\n    FX_C1.X;\n}\n",
            # a header whose body cannot be read
            "class FX_H\n{\n    static int A;\n}\nmodded class FX_H extends\n"
            "void F()\n{\n    FX_H.X;\n}\n",
            # a class-like name that is also a variable
            "class FX_V\n{\n}\nclass G\n{\n    FX_V FX_V;\n}\n"
            "void F()\n{\n    FX_V.X;\n}\n",
            # a method every class inherits from Class
            "class FX_R\n{\n}\nvoid F(Class c)\n{\n"
            "    FX_R.Cast(c);\n    FX_R r;\n    FX_R.CastTo(r, c);\n"
            "    typename t = FX_R.StaticType();\n"
            "    t = FX_R.StaticGetType();\n}\n",
            # the reference under #if 0, and after another dot
            "class FX_Z\n{\n}\nvoid F()\n{\n#if 0\n    FX_Z.X;\n#endif\n"
            "    g.FX_Z.X;\n}\n",
            # a forward declaration only
            "class FX_F;\nvoid F()\n{\n    FX_F.X;\n}\n",
        }
        for source in cases:
            self.assertEqual([], _static_member_errors(source), source)

    def test_the_methods_of_class_are_the_ten_of_enscript_c(self):
        # 1_core/proto/enscript.c:10-114, the same in 1.29 and 1.30.
        for member in (
            "IsInherited", "ClassName", "GetDebugName", "Type", "StaticType",
            "StaticGetType", "ToString", "Cast", "CastTo", "SafeCastType",
        ):
            source = "class FX_R\n{\n}\nvoid F()\n{\n    FX_R.%s();\n}\n" % member
            self.assertEqual([], _static_member_errors(source), member)
        # On the list from memory before; Class does not declare it.
        source = "class FX_R\n{\n}\nvoid F()\n{\n    FX_R.IsInstanceOf();\n}\n"
        self.assertEqual([6], [e["line"] for e in _static_member_errors(source)])

    def test_a_declaration_outside_the_addon_skips_the_class(self):
        source = "class FX_X\n{\n}\nvoid F()\n{\n    FX_X.Y;\n}\n"

        self.assertEqual([6], [e["line"] for e in _static_member_errors(source)])
        for external in ("modded class FX_X\n{\n}\n", "class FX_X\n{\n}\n"):
            self.assertEqual(
                [],
                _static_member_errors(source, [("scripts/4_World/e.c", external)]),
                external,
            )
        # The vanilla tree: Mission is declared there, and Class's own
        # methods come from its `class Class`.
        own_mission = (
            "class Mission\n{\n}\nvoid F()\n{\n    Mission.Y;\n}\n"
        )
        self.assertEqual([6], [e["line"] for e in _static_member_errors(own_mission)])
        self.assertEqual(
            [], _static_member_errors(own_mission, vanilla=CAST / "vanilla")
        )


PROTECTED_METHOD = FIXTURES / "protected_method_cross_class"
PROTECTED_METHOD_RULE = "ES-PROTECTED-METHOD-CROSS-CLASS"


def _protected_method_warnings(sources, external=()):
    from detectors.es_protected_method_cross_class import (
        check_es_protected_method_cross_class,
    )
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    if isinstance(sources, str):
        sources = [("scripts/4_World/x.c", sources)]
    return check_es_protected_method_cross_class(
        [(path, strip(text)) for path, text in sources],
        [(path, strip(text)) for path, text in external],
        None,
    )


_OWNER = (
    "class FX_Cmd : HumanCommandScript\n{\n"
    "    protected void FX_Hide()\n    {\n    }\n"
    "    private int FX_Own(int a = Math.Max(1, 2))\n    {\n        return a;\n    }\n"
    "}\n"
)


class TestProtectedMethodCrossClass(unittest.TestCase):
    """ES-PROTECTED-METHOD-CROSS-CLASS: a hidden method called from outside.

    Inbox fb-20261006-002741-28fa: `cmd.LFSK_OnServerState(...)` from
    PlayerBase.OnRPC on a local LFSK_RideCommand whose method is protected.
    WARN: the refusal is measured for fields, not for methods.
    """

    def test_ticket_repro_warns(self):
        exit_code, result = script_validator.run([str(PROTECTED_METHOD / "bad")])

        self.assertEqual(2, exit_code)
        warnings = [
            w for w in result["warnings"] if w["rule_id"] == PROTECTED_METHOD_RULE
        ]
        self.assertEqual([22], [w["line"] for w in warnings])
        self.assertEqual("WARN", warnings[0]["severity"])
        self.assertIn("'cmd.FX_OnServerState('", warnings[0]["message"])
        self.assertIn("class PlayerBase", warnings[0]["message"])
        assert_standard_findings(self, result)

    def test_calls_from_the_hierarchy_and_public_calls_pass(self):
        _code, result = script_validator.run([str(PROTECTED_METHOD / "ok")])

        self.assertEqual(
            [],
            [w for w in result["warnings"] if w["rule_id"] == PROTECTED_METHOD_RULE],
        )

    def test_private_parameter_member_and_free_function(self):
        source = _OWNER + (
            "class FX_Other\n{\n    FX_Cmd m_Cmd;\n"
            "    void F(FX_Cmd p)\n    {\n"
            "        p.FX_Own();\n        m_Cmd.FX_Hide();\n    }\n}\n"
            "void G(FX_Cmd c)\n{\n    c.FX_Hide();\n}\n"
        )

        found = _protected_method_warnings(source)
        self.assertEqual([16, 17, 22], [w["line"] for w in found])
        self.assertIn("is private in FX_Cmd", found[0]["message"])
        self.assertIn("code outside any class", found[2]["message"])

    def test_unknown_or_foreign_cases_are_skipped(self):
        call = "class FX_U\n{\n    void F(FX_Cmd c)\n    {\n        c.FX_Hide();\n    }\n}\n"
        cases = {
            # a public declaration of the same name in another addon declaration
            _OWNER + "modded class FX_Cmd\n{\n    void FX_Hide()\n    {\n    }\n}\n" + call,
            # the receiver's class is also declared outside the addon (below)
            # a template, a modded-only and an unreadable owner
            "class FX_Cmd<Class T>\n{\n    protected void FX_Hide();\n}\n" + call,
            "modded class FX_Cmd\n{\n    protected void FX_Hide();\n}\n" + call,
            "class FX_Cmd\n{\n    protected void FX_Hide();\n}\nmodded class FX_Cmd extends\n" + call,
            # the method only in a vanilla ancestor
            "class FX_Cmd : HumanCommandScript\n{\n}\n" + call,
            # a caller with two parents, and a parent cycle
            _OWNER + "class FX_P\n{\n}\nclass FX_U : FX_P\n{\n}\n"
            "#ifdef FX_X\nclass FX_U : FX_Cmd\n{\n}\n#endif\n" + call,
            _OWNER + "class FX_U : FX_V\n{\n}\nclass FX_V : FX_U\n{\n}\n" + call,
            # a parent that a directive in the header hides, in the caller
            # and in its parent (Codex review of #113, H2)
            _OWNER + "class FX_U\n#ifdef FX_X\n    : FX_Cmd\n#endif\n"
            "{\n    void F(FX_Cmd c)\n    {\n        c.FX_Hide();\n    }\n}\n",
            _OWNER + "class FX_P\n#ifdef FX_X\n    : FX_Cmd\n#endif\n{\n}\n"
            "class FX_U : FX_P\n{\n    void F(FX_Cmd c)\n    {\n"
            "        c.FX_Hide();\n    }\n}\n",
            # this, super, a field initialised by a call, and #if 0
            _OWNER + "class FX_W : FX_Cmd\n{\n    void F()\n    {\n"
            "        this.FX_Hide();\n        super.FX_Hide();\n    }\n}\n",
            "class FX_Cmd\n{\n    int m_N = FX_Hide();\n    protected int FX_Peek();\n}\n"
            "class FX_U\n{\n    void F(FX_Cmd c)\n    {\n        c.FX_Hide();\n    }\n}\n",
            _OWNER + "void G(FX_Cmd c)\n{\n#if 0\n    c.FX_Hide();\n#endif\n}\n",
            # an untyped or array-typed receiver
            _OWNER + "void G(array<FX_Cmd> a, FX_Cmd b[2])\n{\n    a.FX_Hide();\n"
            "    b.FX_Hide();\n    x.FX_Hide();\n}\n",
        }
        for source in cases:
            self.assertEqual([], _protected_method_warnings(source), source)
        outside = _protected_method_warnings(
            _OWNER + call, [("scripts/4_World/e.c", "modded class FX_Cmd\n{\n}\n")]
        )
        self.assertEqual([], outside)
        self.assertEqual([5 + 10], [w["line"] for w in _protected_method_warnings(_OWNER + call)])

    def test_a_receiver_declared_after_a_case_label_is_read(self):
        # Codex review of #125, G3: the local on the line of its case label,
        # of a class whose FX_Hide is public, is the receiver, not the member
        # of that name.
        source = _OWNER + (
            "class FX_Open\n{\n    void FX_Hide()\n    {\n    }\n}\n"
            "class FX_U\n{\n    FX_Cmd c;\n    void F(int n)\n    {\n"
            "        switch (n)\n        {\n"
            "            case 0: FX_Open c = new FX_Open();\n"
            "                c.FX_Hide();\n                break;\n"
            "        }\n    }\n}\n"
        )
        line = source.count("\n", 0, source.index("c.FX_Hide")) + 1

        self.assertEqual([], _protected_method_warnings(source))
        # With the local named otherwise, the member is the receiver.
        renamed = source.replace("FX_Open c =", "FX_Open other =")
        self.assertEqual([line], [w["line"] for w in _protected_method_warnings(renamed)])

    def test_a_descendant_through_an_external_root_is_related(self):
        source = _OWNER + (
            "class FX_U : FX_Ext\n{\n    void F(FX_Cmd c)\n    {\n"
            "        c.FX_Hide();\n    }\n}\n"
        )
        external = [("scripts/4_World/e.c", "class FX_Ext : FX_Cmd\n{\n}\n")]

        self.assertEqual([], _protected_method_warnings(source, external))
        self.assertEqual([15], [w["line"] for w in _protected_method_warnings(source)])


MULTILINE_CONDITION = FIXTURES / "multiline_condition_operator"
MULTILINE_CONDITION_RULE = "ES-MULTILINE-CONDITION-OPERATOR"


def _multiline_condition_findings(source):
    from detectors.es_multiline_condition_operator import (
        check_es_multiline_condition_operator,
    )
    from stripper import strip_enforce_comments_and_strings

    stripped = strip_enforce_comments_and_strings(source, "x.c")[0]
    return check_es_multiline_condition_operator(stripped, "x.c")


def _multiline_condition_lines(source):
    return [w["line"] for w in _multiline_condition_findings(source)]


class TestMultilineConditionOperator(unittest.TestCase):
    """ES-MULTILINE-CONDITION-OPERATOR: `if (a ||` continued on the next line.

    Inbox fb-20261006-030019-e074, DayZ 1.30.164014 server: "Invalid
    statement ')'" and "Syntax error" at the continuation. FAIL since the
    vanilla control found nothing for it on 1.29.0.163451 and 1.30.164078.
    """

    def test_ticket_repro_fails(self):
        exit_code, result = script_validator.run([str(MULTILINE_CONDITION / "bad")])

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, MULTILINE_CONDITION_RULE)
        self.assertEqual([10, 18], [e["line"] for e in errors])
        self.assertIn("trailing '||'", errors[0]["message"])
        self.assertIn("trailing '&&'", errors[1]["message"])
        self.assertEqual(["FAIL", "FAIL"], [e["severity"] for e in errors])
        self.assertTrue(errors[0]["message"].startswith("[FAIL] "))
        assert_standard_findings(self, result)

    def test_single_line_conditions_and_other_continuations_pass(self):
        _code, result = script_validator.run([str(MULTILINE_CONDITION / "ok")])

        # bool locals, an operator in a comment and in a string, a call's
        # argument list over two lines, and the ticket's shape under #if 0.
        self.assertEqual([], _errors_of(result, MULTILINE_CONDITION_RULE))

    def test_one_finding_per_header_and_its_line(self):
        source = (
            "void F(bool a, bool b, bool c)\n{\n"
            "    if (a &&\n        b ||\n        c)\n        return;\n"
            "    else if (F2(a,\n                b) && c ||   \n        a)\n        return;\n"
            "    if (a) { if (b ||\n        c) return; }\n"
            "    int x = (a &&\n        b);\n"
            "}\n"
        )

        findings = _multiline_condition_findings(source)
        self.assertEqual([3, 8, 11], [w["line"] for w in findings])
        # The message names the same line.
        for finding in findings:
            self.assertIn("x.c line %d: " % finding["line"], finding["message"])

    def test_an_unclosed_header_is_not_judged(self):
        self.assertEqual([], _multiline_condition_lines("if (a &&\n    b\n"))


PROTO = FIXTURES / "proto_argument_downcast"
PROTO_RULE = "ES-PROTO-ARGUMENT-DOWNCAST"


def _proto_findings(
    source, external=(), vanilla=PROTO / "vanilla", path="scripts/4_World/x.c"
):
    from detectors.es_proto_argument_downcast import (
        check_es_proto_argument_downcast,
    )
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    return check_es_proto_argument_downcast(
        [(path, strip(source))],
        [(rel_path, strip(text)) for rel_path, text in external],
        vanilla,
    )


def _proto_lines(
    source, external=(), vanilla=PROTO / "vanilla", path="scripts/4_World/x.c"
):
    """The lines of the FAILs and WARNs, in order."""
    errors, warnings = _proto_findings(source, external, vanilla, path)
    return sorted(finding["line"] for finding in errors + warnings)


class TestProtoArgumentDowncast(unittest.TestCase):
    """ES-PROTO-ARGUMENT-DOWNCAST: a base-class name passed where a proto takes a derived class.

    Inbox fb-20261006-030019-e074, DayZ 1.30.164014 server: an IEntity at the
    Object argument 6 of DayZPhysics.RaycastRV, "Cannot convert 'IEntity' to
    'Object' for argument '6' to method 'RaycastRV'". Pipeline inbox e074,
    DayZDiag 1.30.164289: an Object at the EntityAI argument 0 of
    ItemPreviewWidget.SetItem, "Cannot convert 'Object' to 'EntityAI' for
    argument '0' to method 'SetItem'".
    """

    RAYCAST_EVIDENCE = (
        "(DayZ 1.30, at DayZPhysics.RaycastRV, where it also said \"Types "
        "'IEntity' and 'Object' are unrelated\")"
    )
    SETITEM_EVIDENCE = (
        "(DayZDiag 1.30.164289, at ItemPreviewWidget.SetItem, argument '0', "
        "where it also said \"Types 'Object' and 'EntityAI' are unrelated\")"
    )

    def test_ticket_repro_fails(self):
        exit_code, result = script_validator.run(
            [str(PROTO / "bad"), "--vanilla-root", str(PROTO / "vanilla")]
        )

        self.assertEqual(1, exit_code)
        errors = [
            e for e in _errors_of(result, PROTO_RULE) if "fx_rider.c" in e["file"]
        ]
        self.assertEqual([19, 21], [e["line"] for e in errors])
        self.assertIn(
            "argument 6 (counted from 0), 'hitEntity', is declared as IEntity",
            errors[0]["message"],
        )
        self.assertIn(
            "\"Cannot convert 'IEntity' to 'Object' for argument '6' to method "
            "'FX_Raycast'\"",
            errors[0]["message"],
        )
        self.assertIn("(Object > IEntity > Managed)", errors[0]["message"])
        self.assertIn("Pass Object.Cast(hitEntity)", errors[0]["message"])
        self.assertIn("the proto Object.FX_SetOwner", errors[1]["message"])
        self.assertIn("fx_rider.c", errors[0]["file"])
        # The RaycastRV pair keeps its own evidence.
        for error in errors:
            self.assertIn(self.RAYCAST_EVIDENCE, error["message"])
            self.assertNotIn("SetItem", error["message"])
        assert_standard_findings(self, result)

    def test_an_object_where_setitem_takes_an_entityai_fails(self):
        # Pipeline inbox e074, case A: the shape the rule had found in a mod,
        # refused by DayZDiag 1.30.164289 at the probe's line 9.
        _code, result = script_validator.run(
            [str(PROTO / "bad"), "--vanilla-root", str(PROTO / "vanilla")]
        )

        errors = [
            e for e in _errors_of(result, PROTO_RULE) if "fx_preview.c" in e["file"]
        ]
        self.assertEqual([(9, "FAIL")], [(e["line"], e["severity"]) for e in errors])
        message = errors[0]["message"]
        self.assertIn(
            "argument 0 (counted from 0), 'obj', is declared as Object, and the "
            "proto FX_ItemPreview.FX_SetItem takes EntityAI there",
            message,
        )
        self.assertIn(
            "\"Cannot convert 'Object' to 'EntityAI' for argument '0' to method "
            "'FX_SetItem'\"",
            message,
        )
        self.assertIn(self.SETITEM_EVIDENCE, message)
        self.assertNotIn("RaycastRV", message)
        self.assertIn("Pass EntityAI.Cast(obj)", message)

    def test_only_the_two_measured_pairs_fail(self):
        # An IEntity where an Object is taken and an Object where an EntityAI
        # is are FAIL. A Managed where an Object is taken, and an IEntity
        # where an EntityAI is, are not measured.
        source = (
            "void F(EntityAI s, IEntity e, Managed m, Object o)\n{\n"
            "    s.FX_SetOwner(e);\n    s.FX_SetOwner(m);\n"
            "    FX_Physics.FX_Hold(o);\n    FX_Physics.FX_Hold(e);\n}\n"
        )

        errors, warnings = _proto_findings(source)
        self.assertEqual(
            [(3, "FAIL"), (5, "FAIL")],
            [(e["line"], e["severity"]) for e in errors],
        )
        self.assertEqual(
            [(4, "WARN"), (6, "WARN")],
            [(w["line"], w["severity"]) for w in warnings],
        )
        self.assertIn(self.RAYCAST_EVIDENCE, errors[0]["message"])
        self.assertIn(self.SETITEM_EVIDENCE, errors[1]["message"])
        message = warnings[1]["message"]
        self.assertTrue(message.startswith("[WARN] scripts/4_World/x.c line 6: "))
        self.assertIn(
            "'e', is declared as IEntity, and the proto FX_Physics.FX_Hold takes "
            "EntityAI there",
            message,
        )
        self.assertIn(
            "DayZ 1.30 refused two, an IEntity where DayZPhysics.RaycastRV takes "
            "an Object and an Object where ItemPreviewWidget.SetItem takes an "
            "EntityAI",
            message,
        )
        self.assertIn(
            "whether it refuses IEntity where EntityAI is taken is not measured",
            message,
        )
        self.assertIn("Pass EntityAI.Cast(e)", message)
        self.assertIn(
            "whether it refuses Managed where Object is taken is not measured",
            warnings[0]["message"],
        )
        # The validator counts the FAILs as errors and the rest as warnings.
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "x.c"
            path.write_text(source, encoding="utf-8")
            _code, result = script_validator.run(
                [str(path), "--vanilla-root", str(PROTO / "vanilla")]
            )
        self.assertEqual(
            [3, 5], [e["line"] for e in _errors_of(result, PROTO_RULE)]
        )
        self.assertEqual(
            [4, 6],
            [w["line"] for w in result["warnings"] if w["rule_id"] == PROTO_RULE],
        )

    def test_without_the_vanilla_tree_nothing_is_judged(self):
        _code, result = script_validator.run([str(PROTO / "bad")])

        self.assertEqual([], _errors_of(result, PROTO_RULE))

    def test_casts_upcasts_and_out_arguments_pass(self):
        _code, result = script_validator.run(
            [str(PROTO / "ok"), "--vanilla-root", str(PROTO / "vanilla")]
        )

        # An out argument, the entity cast first, an EntityAI and null where
        # an Object is taken, and the bad call in a comment, a string and
        # #if 0.
        self.assertEqual([], _errors_of(result, PROTO_RULE))

    def test_a_parameter_a_member_and_a_local_are_resolved(self):
        source = (
            "class FX_C\n{\n    IEntity m_Hit;\n    EntityAI m_Self;\n\n"
            "    void F(IEntity param, Managed any)\n    {\n"
            "        m_Self.FX_SetOwner(param);\n"
            "        m_Self.FX_SetOwner(m_Hit);\n"
            # two classes up
            "        m_Self.FX_SetOwner(any);\n"
            "        EntityAI own = m_Self;\n"
            "        own.FX_SetOwner(m_Hit);\n"
            "    }\n}\n"
        )

        self.assertEqual([8, 9, 10, 12], _proto_lines(source))

    def test_an_inherited_member_is_resolved(self):
        external = [(
            "scripts/3_Game/p.c",
            # m_Held once more on a line that never compiles; m_Two declared
            # twice across the class's bodies; m_Deep an array in the class
            # nearest to the user, which decides
            "class FX_Holder\n{\n    IEntity m_Held;\n    Object m_Kept;\n"
            "#if 0\n    Object m_Held;\n#endif\n"
            "    IEntity m_Two;\n    IEntity m_Deep;\n}\n"
            "modded class FX_Holder\n{\n    Managed m_Two;\n}\n"
            "class FX_Middle : FX_Holder\n{\n    IEntity m_Deep[2];\n}\n",
        )]
        source = (
            "class FX_Heir : FX_Middle\n{\n    void F(EntityAI s)\n    {\n"
            "        s.FX_SetOwner(m_Held);\n        s.FX_SetOwner(m_Kept);\n"
            "        s.FX_SetOwner(m_Two);\n        s.FX_SetOwner(m_Deep);\n"
            "    }\n}\n"
            # another body of the same class
            "modded class FX_Holder\n{\n    void G(EntityAI s)\n    {\n"
            "        s.FX_SetOwner(m_Held);\n    }\n}\n"
            # a chain that does not resolve
            "class FX_Lost : FX_Nowhere\n{\n    void K(EntityAI s)\n    {\n"
            "        s.FX_SetOwner(m_Held);\n    }\n}\n"
        )

        self.assertEqual([5, 15], _proto_lines(source, external))

    def test_a_call_outside_every_method_read_is_skipped(self):
        # shared/method_recognition.py reads no method whose return type has
        # template arguments, nor one whose `{` follows a default that calls
        # on the header's line: their parameters are unknown, so the member
        # of the same name must not be taken for them. H is read.
        source = (
            "class FX_T\n{\n    IEntity hit;\n"
            "    array<Object> F(Object hit)\n    {\n"
            "        FX_Physics.FX_Tag(hit);\n        return null;\n    }\n"
            "    void G(Object hit = FX_Make()) {\n"
            "        FX_Physics.FX_Tag(hit);\n    }\n"
            "    void H(Object e)\n    {\n        FX_Physics.FX_Tag(hit);\n    }\n}\n"
        )

        self.assertEqual([14], _proto_lines(source))

    def test_the_parameter_list_is_read_whole(self):
        # Template arguments, a default value with a call, an array, a
        # string and notnull keep the index of the Object after them, and
        # its own default is no part of its type.
        external = [(
            "scripts/3_Game/p.c",
            "class FX_P\n{\n    proto static void F(map<string, int> a, "
            "vector v = Vector(0, 1, 2), int b[2], string s = \"x, y\", "
            "notnull Object o = null);\n}\n",
        )]
        source = (
            "void G(IEntity e)\n{\n"
            "    FX_P.F(null, \"0 0 0\", null, \"a, b\", e);\n"
            "    FX_P.F(null, \"0 0 0\", null, e);\n"
            "}\n"
        )

        self.assertEqual([3], _proto_lines(source, external))

    def test_a_default_string_of_the_vanilla_tree_keeps_the_index(self):
        # FX_Tag takes `string tag = "a, b"`: the vanilla tree is read with
        # its strings blanked, so the comma in it splits nothing.
        source = (
            "void F(Object o, IEntity e)\n{\n"
            "    FX_Physics.FX_Tag(o, \"x\", e);\n}\n"
        )

        self.assertEqual([3], _proto_lines(source))

    def test_an_argument_that_holds_a_call_keeps_the_index(self):
        source = (
            "void F(Object o, IEntity e)\n{\n"
            "    FX_Physics.FX_Tag(FX_Pick(o, e), \"x\", e);\n"
            "    FX_Physics.FX_Tag(o, FX_Name(e)[0], FX_Pick(e, FX_Pick(o, e)));\n}\n"
        )

        self.assertEqual([3], _proto_lines(source))

    def test_the_first_class_that_declares_the_method_decides(self):
        external = [(
            "scripts/3_Game/p.c",
            "class FX_Base\n{\n    proto native void H(Object o);\n}\n"
            "class FX_Derived : FX_Base\n{\n"
            "    proto native void H(IEntity o);\n}\n"
            "class FX_Script : FX_Base\n{\n"
            "    void H(Object o)\n    {\n    }\n}\n"
            # a field set by a call to H, and a statement that declares
            # nothing: neither class declares H, so FX_Base decides
            "class FX_Field : FX_Base\n{\n    int m_N = H(null);\n}\n"
            "class FX_Paren : FX_Base\n{\n    (1);\n}\n",
        )]
        source = (
            "void F(FX_Base b, FX_Derived d, FX_Script s, FX_Field f, "
            "FX_Paren p, IEntity e)\n{\n"
            "    b.H(e);\n    d.H(e);\n    s.H(e);\n    f.H(e);\n    p.H(e);\n}\n"
        )

        self.assertEqual([3, 6, 7], _proto_lines(source, external))
        # Without the vanilla tree Object and IEntity are unknown.
        self.assertEqual([], _proto_lines(source, external, vanilla=None))

    def test_a_declaration_that_never_compiles_is_dropped(self):
        # FX_NO_PROTO is defined, so the #ifndef branches never compile: the
        # base decides, a proto for FX_Child and a script method for
        # FX_Hidden. Under #ifdef FX_OTHER a declaration may compile, so H is
        # unknown for FX_Maybe and FX_Perhaps.
        source = (
            "#define FX_NO_PROTO\n"
            "class FX_Base : EntityAI\n{\n    proto native void H(Object e);\n}\n"
            "class FX_Script : EntityAI\n{\n    void H(IEntity e)\n    {\n    }\n}\n"
            "class FX_Child : FX_Base\n{\n#ifndef FX_NO_PROTO\n"
            "    void H(IEntity e)\n    {\n    }\n#endif\n}\n"
            "class FX_Hidden : FX_Script\n{\n#ifndef FX_NO_PROTO\n"
            "    proto native void H(Object e);\n#endif\n}\n"
            "class FX_Maybe : FX_Base\n{\n#ifdef FX_OTHER\n"
            "    void H(IEntity e)\n    {\n    }\n#endif\n}\n"
            "class FX_Perhaps : FX_Script\n{\n#ifdef FX_OTHER\n"
            "    proto native void H(Object e);\n#endif\n}\n"
            "void F(FX_Child c, FX_Hidden h, FX_Maybe m, FX_Perhaps p, IEntity e)\n{\n"
            "    c.H(e);\n    h.H(e);\n    m.H(e);\n    p.H(e);\n}\n"
        )

        self.assertEqual([42], _proto_lines(source))

    def test_unjudged_shapes_are_skipped(self):
        cases = [
            # a script method: only a proto's refusal is measured
            "void F(EntityAI s, IEntity e)\n{\n    s.FX_Attach(e);\n}\n",
            # an unrelated class, an up-cast, Class, a typedef and an enum
            "class FX_U\n{\n}\ntypedef IEntity FX_Alias;\nenum FX_E\n{\n    A\n}\n"
            "void F(EntityAI s, FX_U u, Class c, FX_Alias a, FX_E n)\n{\n"
            "    s.FX_SetOwner(u);\n    s.FX_SetOwner(s);\n"
            "    s.FX_SetOwner(c);\n    s.FX_SetOwner(a);\n"
            "    s.FX_SetOwner(n);\n}\n",
            # an out argument, and an out, an inout and an array parameter
            # of a class above the argument's
            "void F(IEntity e)\n{\n    FX_Physics.FX_Probe(e);\n"
            "    FX_Physics.FX_Find(e, e);\n    FX_Physics.FX_Many(e);\n}\n",
            # a template argument, or a comparison, among the arguments
            "void F(vector a, int c, IEntity e)\n{\n"
            "    FX_Physics.FX_Raycast(a, a, a, a, c, new set<Object>, e, null, "
            "true, false, 0);\n"
            "    FX_Physics.FX_Raycast(a, a, a, a, c, null, e, null, c < 2, "
            "false, 0);\n}\n",
            # a directive among the arguments, which would put e at the
            # Object 6 when both branches count, and more arguments than
            # parameters
            "void F(EntityAI s, vector a, int c, IEntity e)\n{\n"
            "    FX_Physics.FX_Raycast(a, a, a,\n#ifdef FX_X\n        a,\n"
            "#else\n        a,\n#endif\n        c, e);\n"
            "    s.FX_SetOwner(e, e);\n}\n",
            # this, super, no receiver, a call's result and an unknown name
            "class FX_S : EntityAI\n{\n    void F(IEntity e)\n    {\n"
            "        this.FX_SetOwner(e);\n        super.FX_SetOwner(e);\n"
            "        FX_SetOwner(e);\n        GetSelf().FX_SetOwner(e);\n"
            "        g_Unknown.FX_SetOwner(e);\n    }\n}\n",
            # arguments that are no plain name (a member through this, an
            # element written as the array's declarator, `many[2]`, and the
            # text of a declarator, `x = m_E`), a later declarator
            # (`IEntity a, b;`), a template and an array, and a foreach
            # variable
            "class FX_C\n{\n    IEntity m_E;\n    void F(EntityAI s, "
            "array<IEntity> list, IEntity many[2])\n    {\n"
            "        s.FX_SetOwner(this.m_E);\n        s.FX_SetOwner(many[2]);\n"
            "        IEntity x = m_E;\n        s.FX_SetOwner(x = m_E);\n"
            "        IEntity a, b;\n"
            "        s.FX_SetOwner(b);\n        s.FX_SetOwner(list);\n"
            "        s.FX_SetOwner(many);\n"
            "        foreach (IEntity e : list)\n"
            "            s.FX_SetOwner(e);\n    }\n}\n",
            # an addon redeclaration of the method, in a derived class or a
            # modded one, that is no proto
            "class FX_Own : EntityAI\n{\n    void FX_SetOwner(Object o)\n    {\n"
            "    }\n}\nvoid F(FX_Own o, IEntity e)\n{\n    o.FX_SetOwner(e);\n}\n",
            "modded class EntityAI\n{\n    void FX_SetOwner(Object o)\n    {\n"
            "    }\n}\nvoid F(EntityAI s, IEntity e)\n{\n    s.FX_SetOwner(e);\n}\n",
            "class FX_Attr : EntityAI\n{\n#ifdef FX_X\n    [FX_Note(\"x\")]\n"
            "    void FX_SetOwner(Object o)\n    {\n    }\n#endif\n}\n"
            "void F(FX_Attr a, IEntity e)\n{\n    a.FX_SetOwner(e);\n}\n",
            # Class, the implicit root, also where a chain names it
            "class FX_Rooted : Class\n{\n    proto static void R(FX_Rooted r);\n}\n"
            "void F(Class c)\n{\n    FX_Rooted.R(c);\n}\n",
            # a receiver whose chain does not resolve
            "class FX_A : FX_Nowhere\n{\n}\n"
            "void F(FX_A a, IEntity e)\n{\n    a.FX_SetOwner(e);\n}\n",
            # the call under #if 0
            "void F(EntityAI s, IEntity e)\n{\n#if 0\n    s.FX_SetOwner(e);\n"
            "#endif\n}\n",
        ]
        for source in cases:
            self.assertEqual([], _proto_lines(source), source)

    def test_unread_declarations_are_skipped(self):
        external = [(
            "scripts/3_Game/p.c",
            # two parameter lists for one proto, even where they agree on
            # the first: under #ifdef and #else (a declaration under a block
            # leaves the method unknown), and in a class and a modded class
            "class FX_Two\n{\n#ifdef FX_A\n    proto static void G(Object o);\n"
            "#else\n    proto static void G(Object o, int i);\n#endif\n}\n"
            "class FX_Three\n{\n    proto static void G(Object o);\n}\n"
            "modded class FX_Three\n{\n    proto static void G(Object o, int i);\n}\n"
            # a parameter list that a directive splits
            "class FX_Split\n{\n    proto static void G(\n#ifdef FX_A\n"
            "        Object o\n#else\n        int i\n#endif\n    );\n}\n"
            # a parameter of an unknown modifier, one without a name, and
            # one of a class whose chain does not resolve
            "class FX_Orphan : FX_Nowhere\n{\n}\n"
            "class FX_Odd\n{\n    proto static void G(event Object o);\n"
            "    proto static void U(Object);\n"
            "    proto static void K(FX_Orphan o);\n}\n",
        ), (
            # a class body whose brackets do not close: what it declares is
            # unknown, so the proto of Object it may hide is not judged
            "scripts/3_Game/q.c",
            "class FX_Broken : EntityAI\n{\n    int m_X = (1;\n}\n",
        )]
        source = (
            "void F(IEntity e, Managed m, FX_Broken b)\n{\n    FX_Two.G(e);\n"
            "    FX_Three.G(e);\n"
            "    FX_Split.G(e);\n    FX_Odd.G(e);\n    FX_Odd.U(e);\n"
            "    FX_Odd.K(m);\n    b.FX_SetOwner(e);\n}\n"
        )

        self.assertEqual([], _proto_lines(source, external))

    def test_a_declaration_under_another_block_leaves_the_name_unknown(self):
        # Codex review of #125, N1: under #ifndef FX_MAYBE the call reaches
        # the Object of FX_B, so the IEntity under #ifdef FX_MAYBE is no type
        # of it, as a member of a class up the chain, of the enclosing body
        # or as a local; nor the Object where FX_Hold takes an EntityAI.
        base = "class FX_B\n{\n    Object hit;\n}\n"
        maybe = "#ifdef FX_MAYBE\n    IEntity hit;\n#endif\n"
        call = "#ifndef FX_MAYBE\n        FX_Physics.FX_Tag(hit);\n#endif\n"
        cases = [
            base + "class FX_C : FX_B\n{\n" + maybe + "}\n"
            "class FX_D : FX_C\n{\n    void F()\n    {\n" + call + "    }\n}\n",
            base + "class FX_D : FX_B\n{\n" + maybe
            + "    void F()\n    {\n" + call + "    }\n}\n",
            base + "class FX_D : FX_B\n{\n    void F()\n    {\n"
            + maybe.replace("    IEntity", "        IEntity") + call + "    }\n}\n",
            "class FX_B\n{\n    EntityAI hit;\n}\n"
            "class FX_C : FX_B\n{\n#ifdef FX_MAYBE\n    Object hit;\n#endif\n}\n"
            "class FX_D : FX_C\n{\n    void F()\n    {\n#ifndef FX_MAYBE\n"
            "        FX_Physics.FX_Hold(hit);\n#endif\n    }\n}\n",
        ]
        for source in cases:
            self.assertEqual([], _proto_lines(source), source)
        # Each without the block around its declaration.
        for source in cases:
            self.assertEqual(
                1,
                len(_proto_lines(source.replace("#ifdef FX_MAYBE\n", "", 1)
                                 .replace("#endif\n", "", 1))),
                source,
            )

    def test_a_declaration_under_the_blocks_around_the_call_is_read(self):
        # A file under one #ifdef, and calls under one more: a declaration
        # under blocks that are all around the call is read, also when the
        # call is under more of them. m_In, under the inner block, is
        # unknown for H, outside it.
        source = (
            "#ifdef FX_MOD\nclass FX_B\n{\n    IEntity m_Up;\n}\n"
            "class FX_D : FX_B\n{\n    IEntity m_Own;\n"
            "    void F(IEntity param)\n    {\n        IEntity local;\n"
            "        FX_Physics.FX_Tag(m_Up);\n        FX_Physics.FX_Tag(m_Own);\n"
            "        FX_Physics.FX_Tag(param);\n        FX_Physics.FX_Tag(local);\n"
            "    }\n}\n"
            "class FX_E : FX_B\n{\n    IEntity m_Out;\n    void H()\n    {\n"
            "        FX_Physics.FX_Tag(m_In);\n    }\n"
            "#ifdef FX_MORE\n    IEntity m_In;\n    void G()\n    {\n"
            "        FX_Physics.FX_Tag(m_In);\n        FX_Physics.FX_Tag(m_Out);\n"
            "        FX_Physics.FX_Tag(m_Up);\n    }\n#endif\n}\n#endif\n"
        )

        self.assertEqual([12, 13, 14, 15, 29, 30, 31], _proto_lines(source))
        # Block numbers are those of one file: a member under a block of
        # another file is unknown, even under a block of the same macro.
        external = [(
            "scripts/3_Game/p.c",
            "class FX_B\n{\n#ifdef FX_MOD\n    IEntity m_Up;\n#endif\n}\n",
        )]
        source = (
            "class FX_D : FX_B\n{\n    void F()\n    {\n#ifdef FX_MOD\n"
            "        FX_Physics.FX_Tag(m_Up);\n#endif\n    }\n}\n"
        )
        self.assertEqual([], _proto_lines(source, external))

    def test_a_member_of_a_later_module_is_not_seen(self):
        # Codex review of #125, N3: World is compiled before the Mission
        # body that adds the member, so g_Hit is the global Object.
        base = ("scripts/3_Game/base.c", "Object g_Hit;\n\nclass FX_C\n{\n}\n")
        later = "modded class FX_C\n{\n    IEntity g_Hit;\n}\n"
        source = (
            "modded class FX_C\n{\n    void F()\n    {\n"
            "        FX_Physics.FX_Tag(g_Hit);\n    }\n}\n"
        )

        self.assertEqual(
            [], _proto_lines(source, [base, ("scripts/5_Mission/later.c", later)])
        )
        # One of the same module or of an earlier one is seen.
        for path in ("scripts/4_World/later.c", "scripts/3_Game/later.c"):
            self.assertEqual([5], _proto_lines(source, [base, (path, later)]), path)
        # A body or a call in a file under no N_Module folder may be seen or
        # not, so the name is unknown, even with a class up the chain that
        # declares it.
        up = (
            "scripts/3_Game/up.c",
            "class FX_Up\n{\n    IEntity g_Hit;\n}\nclass FX_C : FX_Up\n{\n}\n",
        )
        self.assertEqual([5], _proto_lines(source, [up]))
        self.assertEqual([], _proto_lines(source, [up], path="scripts/x.c"))
        self.assertEqual(
            [],
            _proto_lines(source, [up, ("later.c", later.replace("IEntity", "Object"))]),
        )
        self.assertEqual([], _proto_lines(source, [base, ("later.c", later)]))

    def test_a_member_of_the_vanilla_tree_is_read_with_its_module(self):
        # The vanilla files are under 1_core to 5_mission as the addon's are
        # under 1_Core to 5_Mission: a member of 3_game is seen from World
        # and not from GameLib.
        with tempfile.TemporaryDirectory() as temp_dir:
            vanilla = pathlib.Path(temp_dir)
            for path in (PROTO / "vanilla").rglob("*.c"):
                target = vanilla / path.relative_to(PROTO / "vanilla")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
            (vanilla / "3_game" / "fx_holder.c").write_text(
                "class FX_VHolder\n{\n    IEntity m_V;\n}\n", encoding="utf-8"
            )
            source = (
                "class FX_VUser : FX_VHolder\n{\n    void F()\n    {\n"
                "        FX_Physics.FX_Tag(m_V);\n    }\n}\n"
            )

            self.assertEqual([5], _proto_lines(source, vanilla=vanilla))
            self.assertEqual(
                [], _proto_lines(source, vanilla=vanilla, path="scripts/2_GameLib/x.c")
            )

    def test_a_proto_word_that_never_compiles_makes_no_proto(self):
        # Codex review of #125, N2: with `proto native` under #if 0 Take is
        # a script method. A word under #ifdef may compile, so the method is
        # unknown.
        source = (
            "class FX_API\n{\n#if 0\n    proto native\n#endif\n"
            "    void Take(Object value)\n    {\n    }\n}\n"
            "void F(FX_API a, IEntity e)\n{\n    a.Take(e);\n}\n"
        )
        maybe = (
            "class FX_API\n{\n    proto native\n#ifdef FX_X\n    static\n#endif\n"
            "    void Take(Object value);\n}\n"
            "void F(FX_API a, IEntity e)\n{\n    a.Take(e);\n}\n"
        )

        self.assertEqual([], _proto_lines(source))
        self.assertEqual([], _proto_lines(maybe))
        live = maybe.replace("#ifdef FX_X\n", "").replace("#endif\n", "")
        self.assertEqual([9], _proto_lines(live))

    def test_a_member_of_a_template_class_is_read(self):
        # Codex review of #125, N4: the member read in the class's own body
        # was dropped for the lookup up a chain a template class has not.
        source = (
            "class FX_G<Class T>\n{\n    IEntity hit;\n    void F()\n    {\n"
            "        FX_Physics.FX_Tag(hit);\n    }\n}\n"
        )

        self.assertEqual([6], _proto_lines(source))

    def test_the_hook_is_asked_only_for_a_member_the_body_does_not_declare(self):
        from detectors.es_cast_unrelated_types import FileScopes, _argument_type

        stripped = (
            "class FX_H\n{\n    Object hit;\n    void F()\n    {\n"
            "        G(hit, miss);\n    }\n}\n"
        )
        scopes = FileScopes(stripped)
        asked = []

        def inherited(open_brace, name, blocks):
            asked.append((name, blocks))
            return "IEntity"

        at = stripped.index("G(")
        self.assertEqual(
            "Object", _argument_type(stripped, scopes, "hit", at, inherited)
        )
        self.assertEqual(
            "IEntity", _argument_type(stripped, scopes, "miss", at, inherited)
        )
        self.assertEqual([("miss", ())], asked)

    def test_a_class_body_is_read_once_per_name(self):
        # Third round of the review of #125: the class body was read again for
        # each set of blocks around a call, so over the mods the rule took 21 %
        # longer than the second version. These 400 calls, each under a block
        # of its own, in a class of 20 000 members, took 12.4 s, and take 0.3 s.
        source = (
            "class FX_D\n{\n    IEntity m_Hit;\n"
            + "".join("    Object m_X%d;\n" % i for i in range(20000))
            + "".join(
                "    void F%d()\n    {\n#ifdef FX_B%d\n"
                "        FX_Physics.FX_Tag(m_Hit);\n#endif\n    }\n" % (i, i)
                for i in range(400)
            )
            + "}\n"
        )

        start = time.perf_counter()
        lines = _proto_lines(source)

        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual(400, len(lines))

    def test_a_loop_variable_named_as_a_member_leaves_the_name_unknown(self):
        # Codex review of #125, E1: the `(` of a foreach closes before a call
        # in the loop, so the lookup passed over the loop's Object and took
        # the member IEntity of that name, a false FAIL. A foreach variable,
        # also as the receiver, a for variable and a local of a block closed
        # before the call leave the name unknown where a member has it.
        cases = [
            ("class FX_L\n{\n    IEntity hit;\n    void F(array<Object> list)\n"
             "    {\n        foreach (Object hit : list)\n        {\n"
             "            FX_Physics.FX_Tag(hit);\n        }\n    }\n}\n",
             "Object hit :", [8]),
            ("class FX_L\n{\n    IEntity hit;\n    void F(Object o)\n    {\n"
             "        for (Object hit = o; hit != null; hit = null)\n"
             "            FX_Physics.FX_Tag(hit);\n    }\n}\n",
             "Object hit =", [7]),
            ("class FX_L\n{\n    Object item;\n    void F(array<EntityAI> list)\n"
             "    {\n        foreach (EntityAI item : list)\n"
             "            FX_Physics.FX_Hold(item);\n    }\n}\n",
             "EntityAI item :", [7]),
            ("class FX_L\n{\n    Object s;\n    void F(array<FX_L> list, IEntity e)\n"
             "    {\n        foreach (FX_L s : list)\n            s.FX_SetOwner(e);\n"
             "    }\n}\n",
             "FX_L s :", [7]),
            ("class FX_L\n{\n    IEntity hit;\n    void F(bool b, Object o)\n    {\n"
             "        if (b)\n        {\n            Object hit = o;\n        }\n"
             "        FX_Physics.FX_Tag(hit);\n    }\n}\n",
             "Object hit =", [10]),
        ]
        for source, local, member_lines in cases:
            self.assertEqual([], _proto_lines(source), source)
            # With the local named otherwise, the member is read.
            renamed = source.replace(local, local.split()[0] + " other " + local[-1])
            self.assertEqual(member_lines, _proto_lines(renamed), renamed)

    def test_a_member_on_a_line_that_never_compiles_is_no_second_type(self):
        # Codex review of #125, E3: an Object member under #if 0 beside the
        # IEntity one leaves the IEntity the name's one type.
        source = (
            "class FX_D\n{\n    IEntity hit;\n#if 0\n    Object hit;\n#endif\n"
            "    void F()\n    {\n        FX_Physics.FX_Tag(hit);\n    }\n}\n"
        )

        self.assertEqual([9], _proto_lines(source))

    def test_a_declaration_after_a_case_label_is_read(self):
        # Codex review of #125, F1: on the line of its `case` or `default`
        # label a declaration was none for the lookup, which took the member
        # of that name: an Object local beside an IEntity member was FAIL,
        # and an IEntity local beside an Object member passed. On a line of
        # its own the local was read. A case of an enum's value and a second
        # label on the line count too (Codex review of #125, G3).
        for local, member, fails in (
            ("Object", "IEntity", False), ("IEntity", "Object", True)
        ):
            for label in ("case 0:", "default:", "case FX_Kind.FIRST:", "case 0: case 1:"):
                for apart in (" ", "\n            "):
                    source = (
                        "enum FX_Kind\n{\n    FIRST\n}\n"
                        "class FX_C\n{\n    %s hit;\n" % member
                        + "    void F(int n, vector a, int c)\n    {\n"
                        "        switch (n)\n        {\n"
                        "            %s%s%s hit;\n" % (label, apart, local)
                        + "                FX_Physics.FX_Raycast(a, a, a, a, c, null, "
                        "hit, null, true, false, 0);\n"
                        "                break;\n        }\n    }\n}\n"
                    )
                    line = source.count("\n", 0, source.index("FX_Physics")) + 1
                    self.assertEqual(
                        [line] if fails else [], _proto_lines(source), source
                    )

    def test_a_for_variable_is_read_in_its_own_header(self):
        # Codex review of #125, F2: the header of a for is still open at a call
        # in its condition, so the variable is read there, not the member.
        source = (
            "class FX_F\n{\n    Object hit;\n    void F(IEntity e, vector a, int c)\n"
            "    {\n        for (IEntity hit = e; FX_Physics.FX_Raycast(a, a, a, a, "
            "c, null, hit, null, true, false, 0); hit = null)\n        {\n        }\n"
            "    }\n}\n"
        )

        self.assertEqual([6], _proto_lines(source))

    def test_a_long_line_before_a_colon_is_read_once(self):
        # Codex review of #125, G4: searched for, the label before a `:` took a
        # time that grew with the square of the text before it on the line.
        source = (
            "class FX_G\n{\n    IEntity hit;\n    void F()\n    {\n"
            "        " + "case x " * 20000 + "; not_a_label: Object hit;\n"
            "        FX_Physics.FX_Tag(hit);\n    }\n}\n"
        )

        start = time.perf_counter()
        lines = _proto_lines(source)
        self.assertLess(time.perf_counter() - start, 2)
        self.assertEqual([7], lines)

    def test_a_label_after_a_statement_on_its_line_is_read(self):
        # Codex review of #125, H4: the label is read from the last `;`, `{`
        # or `}` before it on its line, so a statement, a `switch` head or a
        # closed block before the label leaves its declaration read; without
        # that boundary the lookup took the member of that name.
        for local, member, fails in (
            ("Object", "IEntity", False), ("IEntity", "Object", True)
        ):
            for switch in (
                "        switch (n)\n        {\n"
                "            case 0: break; case 1: %s hit;\n",
                "        switch (n) { case 0: %s hit;\n",
                "        switch (n)\n        {\n"
                "            case 0: if (n) {} case 1: %s hit;\n",
            ):
                source = (
                    "class FX_L\n{\n    %s hit;\n" % member
                    + "    void F(int n)\n    {\n"
                    + switch % local
                    + "                FX_Physics.FX_Tag(hit);\n"
                    "                break;\n        }\n    }\n}\n"
                )
                line = source.count("\n", 0, source.index("FX_Physics")) + 1
                self.assertEqual(
                    [line] if fails else [], _proto_lines(source), source
                )

    def test_a_label_indented_with_tabs_is_read(self):
        # Codex review of #125, J1: a label indented with tabs is read like
        # one indented with spaces, so the Object local after it is read, not
        # the IEntity member of that name.
        source = (
            "class FX_T\n{\n    IEntity hit;\n    void F(int n)\n    {\n"
            "        switch (n)\n        {\n"
            "\t\t\tcase 0: Object hit;\n"
            "                FX_Physics.FX_Tag(hit);\n"
            "                break;\n        }\n    }\n}\n"
        )

        self.assertEqual([], _proto_lines(source))

    def test_a_name_that_begins_with_case_is_no_label(self):
        # Codex review of #125, J2: `casework:` is no `case` label, so the
        # declaration after it is not read, as after `not_a_label:`, and the
        # IEntity member of that name is.
        source = (
            "class FX_W\n{\n    IEntity hit;\n    void F(int n)\n    {\n"
            "        switch (n)\n        {\n"
            "            casework: Object hit;\n"
            "                FX_Physics.FX_Tag(hit);\n"
            "                break;\n        }\n    }\n}\n"
        )

        self.assertEqual([9], _proto_lines(source))

    def test_a_template_with_a_comma_after_a_label_is_read(self):
        # Codex review of #125, J3: the template part of a declaration after a
        # label runs past its comma, so the map local is read and the IEntity
        # member of that name is not.
        source = (
            "class FX_M\n{\n    IEntity hit;\n    void F(int n)\n    {\n"
            "        switch (n)\n        {\n"
            "            case 0: map<string, Object> hit;\n"
            "                FX_Physics.FX_Tag(hit);\n"
            "                break;\n        }\n    }\n}\n"
        )

        self.assertEqual([], _proto_lines(source))

    def test_a_long_line_of_template_or_array_parts_is_read_once(self):
        # Codex review of #125, H2: from each `:` before a type the template
        # part of the declaration pattern, and its array part, ran on to the
        # end of the line, so a line of `: Object<` or `: Object[` took a time
        # that grew with its square.
        for part in ("<", "["):
            source = (
                "class FX_H\n{\n    IEntity hit;\n    void F()\n    {\n"
                "        " + (": Object" + part) * 20000 + "; Object hit;\n"
                "        FX_Physics.FX_Tag(hit);\n    }\n}\n"
            )

            start = time.perf_counter()
            lines = _proto_lines(source)
            self.assertLess(time.perf_counter() - start, 2, part)
            self.assertEqual([], lines, part)

    def test_a_closed_declaration_leaves_the_open_and_the_compiled_ones(self):
        # Codex review of #125, F3: an IEntity local open at the call beside
        # an Object one of a block closed in the other branch of an #ifdef,
        # and an IEntity member beside an Object foreach variable under #if 0,
        # are FAIL: neither the closed declaration nor the one that never
        # compiles leaves the name unknown.
        cases = [
            ("class FX_K\n{\n    Object hit;\n    void F(bool b)\n    {\n"
             "#ifdef FX_FIRST\n        if (b)\n        {\n            Object hit;\n"
             "        }\n#else\n        IEntity hit;\n"
             "        FX_Physics.FX_Tag(hit);\n#endif\n    }\n}\n", [13]),
            ("class FX_K\n{\n    IEntity hit;\n    void F(array<Object> list)\n"
             "    {\n#if 0\n        foreach (Object hit : list)\n        {\n"
             "        }\n#endif\n        FX_Physics.FX_Tag(hit);\n    }\n}\n", [11]),
        ]
        for source, lines in cases:
            self.assertEqual(lines, _proto_lines(source), source)


BUILTIN = FIXTURES / "undefined_builtin_method"
BUILTIN_RULE = "ES-UNDEFINED-BUILTIN-METHOD"


def _builtin_check(source, external=(), vanilla=BUILTIN / "vanilla"):
    from detectors.es_undefined_builtin_method import (
        check_es_undefined_builtin_method,
    )
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    return check_es_undefined_builtin_method(
        [("scripts/4_World/x.c", strip(source))],
        [(path, strip(text)) for path, text in external],
        vanilla,
    )


def _builtin_errors(source, external=(), vanilla=BUILTIN / "vanilla"):
    return _builtin_check(source, external, vanilla)[0]


def _builtin_skips(result):
    return [
        s for s in result["info"].get("skipped_checks", [])
        if s["rule_id"] == BUILTIN_RULE
    ]


class TestUndefinedBuiltinMethod(unittest.TestCase):
    """ES-UNDEFINED-BUILTIN-METHOD: a method the built-in type does not declare.

    Inbox fb-20261103-150432-9f93, DayZDiag 1.30.164200 server: `gF.Cross(gR)`
    with vector locals stopped the World module with "Undefined function
    'vector.Cross'"; the 1.30.164014 Exp and 1.30.164078 scripts declare it.
    """

    def test_ticket_repro_fails(self):
        exit_code, result = script_validator.run(
            [str(BUILTIN / "bad"), "--vanilla-root", str(BUILTIN / "vanilla")]
        )

        self.assertEqual(1, exit_code)
        errors = _errors_of(result, BUILTIN_RULE)
        self.assertEqual([13, 15], [e["line"] for e in errors])
        self.assertIn("'forward.Cross('", errors[0]["message"])
        self.assertIn("'forward' is declared as vector", errors[0]["message"])
        self.assertIn("1_core/proto/fx_builtin.c:33", errors[0]["message"])
        self.assertIn("Undefined function 'vector.Cross'", errors[0]["message"])
        self.assertIn("'up.Cross('", errors[1]["message"])
        self.assertIn("fx_edge_glue.c", errors[0]["file"])
        self.assertEqual("FAIL", errors[0]["severity"])
        self.assertEqual([], _builtin_skips(result))
        assert_standard_findings(self, result)

    def test_without_the_vanilla_tree_the_rule_is_skipped(self):
        _code, result = script_validator.run([str(BUILTIN / "bad")])

        self.assertEqual([], _errors_of(result, BUILTIN_RULE))
        skips = _builtin_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("vanilla tree", skips[0]["reason"])
        # A folder that is no DayZ scripts tree is no vanilla tree either.
        _code, result = script_validator.run(
            [str(BUILTIN / "bad"), "--vanilla-root", str(BUILTIN / "ok")]
        )
        self.assertEqual([], _errors_of(result, BUILTIN_RULE))
        self.assertIn("class Managed", _builtin_skips(result)[0]["reason"])

    def test_valid_and_unjudged_calls_pass(self):
        _code, result = script_validator.run(
            [str(BUILTIN / "ok"), "--vanilla-root", str(BUILTIN / "vanilla")]
        )

        # The fix written out; calls on vector, string, int, float, bool,
        # typename, array, set, map and a typedef of array, on a value and
        # on the type; Class's members; a call's result, a member access and
        # an index; the bad call in a comment and in a string.
        self.assertEqual([], _errors_of(result, BUILTIN_RULE))
        self.assertEqual([], _builtin_skips(result))

    def test_every_built_in_type_is_judged(self):
        source = "\n".join([
            "class C",
            "{",
            "    string m_S;",
            "    ref map<string, int> m_M;",
            "    void F(vector v, typename t, TStringArray labels)",
            "    {",
            "        int i = 1;",
            "        float f = 1.0;",
            "        bool b = true;",
            "        array<int> a = new array<int>;",
            "        set<int> s;",
            "        v.Cross(v);",
            "        vector.Cross(v, v);",
            "        m_S.Cross();",
            "        i.Cross();",
            "        f.Cross();",
            "        b.Cross();",
            "        t.Cross();",
            "        a.Cross();",
            "        s.Cross();",
            "        m_M.Cross();",
            "        labels.Cross();",
            "        TStringArray.Cross();",
            "    }",
            "}",
        ]) + "\n"

        errors = _builtin_errors(source)

        self.assertEqual(list(range(12, 24)), [e["line"] for e in errors])
        messages = {e["line"]: e["message"] for e in errors}
        self.assertIn("'vector' is a built-in type", messages[13])
        self.assertIn("'a' is declared as array", messages[19])
        self.assertIn("Undefined function 'map.Cross'", messages[21])
        self.assertIn(
            "'labels' is declared as TStringArray, a typedef of array", messages[22]
        )
        self.assertIn("'TStringArray' is a typedef of array", messages[23])

    def test_unresolvable_receivers_are_skipped(self):
        cases = [
            # auto, and a template parameter
            "class FX_T<Class T>\n{\n    T m_Item;\n    void F()\n    {\n"
            "        auto x = 1;\n        x.Cross();\n        m_Item.Cross();\n"
            "    }\n}\n",
            # two types in two branches
            "void F()\n{\n#ifdef FX_A\n    vector x;\n#else\n    FX_Other x;\n"
            "#endif\n    x.Cross();\n}\n",
            # a later declarator makes the name unknown
            "void F()\n{\n    vector a, x;\n    x.Cross();\n}\n",
            # an array of vectors, a typedef of int[], a typedef that is also
            # a class
            "void F(FX_Handle h, FX_ResourceName r)\n{\n    vector pts[2];\n"
            "    pts.Cross();\n    h.Cross();\n    r.Cross();\n}\n",
            # a foreach variable inside its loop
            "void F(TStringArray list)\n{\n    foreach (string s : list)\n    {\n"
            "        s.Cross();\n    }\n}\n",
            # a parameter of another method
            "class C\n{\n    void G(vector m_P)\n    {\n    }\n    void F()\n"
            "    {\n        m_P.Cross();\n    }\n}\n",
            # this and super
            "class C\n{\n    void F()\n    {\n        this.Cross();\n"
            "        super.Cross();\n    }\n}\n",
            # lines that never compile
            "void F(vector v)\n{\n#if 0\n    v.Cross(v);\n#endif\n}\n",
            "#define FX_ON\nvoid F(vector v)\n{\n#ifndef FX_ON\n    v.Cross(v);\n"
            "#endif\n}\n",
        ]
        for source in cases:
            self.assertEqual([], _builtin_errors(source), source)

    def test_any_declaration_of_the_type_counts(self):
        source = (
            "void F(vector v)\n{\n    v.Cross(v);\n    v.ToDebugString();\n"
            "    v.ClassName();\n    v.IsInherited(int);\n}\n"
        )

        # ToDebugString sits under #ifdef DIAG_DEVELOPER in the vanilla
        # class, ClassName and IsInherited in Class; Cross only in comments.
        self.assertEqual([3], [e["line"] for e in _builtin_errors(source)])
        modded = (
            "modded class vector\n{\n    vector Cross(vector v)\n    {\n"
            "        return v;\n    }\n}\n"
        )
        self.assertEqual([], _builtin_errors(modded + source))
        self.assertEqual(
            [], _builtin_errors(source, [("scripts/1_Core/m.c", modded)])
        )

    def test_a_template_list_read_across_parameters_is_unknown(self):
        # Mods pass, 2026-11-03: the lookup read `map<string, int> refunds`
        # from array's `<` to map's `>` and reported GetKey on an array.
        source = (
            "void F(array<ref FX_Claim> timeline, array<int> values, bool dirty, "
            "map<string, int> refunds)\n{\n    refunds.GetKey(0);\n"
            "    refunds.Contains(\"a\");\n}\n"
            "void G(map<string, int> counts, int n)\n{\n    counts.Contains(\"a\");\n"
            "    counts.Cross();\n}\n"
        )

        # G's map is read alone and still judged.
        self.assertEqual([9], [e["line"] for e in _builtin_errors(source)])

    def test_only_lines_for_one_dayz_build_are_left_out(self):
        # `#ifndef DAYZ_1_29` holds the code of every later build and is
        # judged; `#ifdef DAYZ_1_29` and the #else of `#ifndef` compile on
        # 1.29 alone, which the tree may not be.
        source = "\n".join([
            "void F(vector v)",
            "{",
            "#ifdef DAYZ_1_29",
            "    v.Cross(v);",
            "#else",
            "    v.Cross(v);",
            "#endif",
            "#ifndef DAYZ_1_29",
            "    v.Cross(v);",
            "#else",
            "    v.Cross(v);",
            "#endif",
            "#ifdef FX_OTHER_MOD",
            "    v.Cross(v);",
            "#endif",
            "}",
        ]) + "\n"

        self.assertEqual([6, 9, 14], [e["line"] for e in _builtin_errors(source)])

    def test_a_variable_that_never_compiles_hides_no_static_call(self):
        # Grok review, 2026-11-03 (H5): `int vector` under `#if 0` left
        # `vector.Cross(` unjudged in the whole file.
        source = (
            "void F()\n{\n    vector.Cross(\"0 0 1\", \"0 1 0\");\n}\n"
            "#if 0\nint vector = 1;\n#endif\n"
        )

        self.assertEqual([3], [e["line"] for e in _builtin_errors(source)])

    def test_a_variable_named_as_the_type_is_no_static_call(self):
        # Mods pass, 2026-11-03: `Widget map = ...; map.ClearFlags(...)`. The
        # name fails as a variable (ES-VARIABLE-NAMED-AS-TYPE), not the call.
        source = (
            "void F(Widget root)\n{\n    Widget map = root;\n"
            "    map.ClearFlags(0);\n    vector.Cross(\"0 0 1\", \"0 1 0\");\n}\n"
        )

        self.assertEqual([5], [e["line"] for e in _builtin_errors(source)])

    def test_a_type_the_vanilla_tree_does_not_declare_is_not_judged(self):
        # The cast fixture's tree declares Class and Managed, no vector.
        source = "void F(vector v)\n{\n    v.Cross(v);\n}\n"

        errors, skipped = _builtin_check(source, vanilla=CAST / "vanilla")

        self.assertEqual([], errors)
        self.assertEqual([], skipped)


def _pbo_bytes(entries, properties=(("prefix", "scripts"), ("version", "4242"))):
    """An uncompressed PBO of (name, data[, packing]) entries."""
    header = bytearray(b"\x00" + struct.pack("<5I", 0x56657273, 0, 0, 0, 0))
    for key, value in properties:
        header.extend(key.encode("ascii") + b"\x00" + value.encode("ascii") + b"\x00")
    header.append(0)
    payload = bytearray()
    for item in entries:
        name, data = item[0], item[1]
        packing = item[2] if len(item) > 2 else 0
        header.extend(name.encode("ascii") + b"\x00")
        header.extend(struct.pack("<5I", packing, len(data), 0, 0, len(data)))
        payload.extend(data)
    header.extend(b"\x00" + struct.pack("<5I", 0, 0, 0, 0, 0))
    return bytes(header + payload + b"\x00" + b"\x5a" * 20)


BUILD_RULE = "VANILLA-ROOT-BUILD-MISMATCH"


class TestVanillaRootBuild(unittest.TestCase):
    """--game-root: the vanilla tree against the game's own dta/scripts.pbo.

    Inbox fb-20261103-150432-9f93: the gate read the 1.30.164014 Exp extract
    while the game was 1.30.164200, and vector.Cross, which only the extract
    declares, passed.
    """

    FILES = {
        "1_Core/proto/fx_builtin.c": b"class Managed\n{\n}\n",
        "4_World/fx_world.c": b"class FX_World\n{\n}\n",
    }

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self._tmp.name)
        # Lower case on disk, as an extract can be; the PBO names keep theirs.
        self.vanilla = base / "scripts"
        for name, data in self.FILES.items():
            path = self.vanilla / name.lower()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (self.vanilla / "config.cpp").write_text("class CfgPatches\n{\n};\n")
        self.game = base / "DayZ"
        (self.game / "dta").mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _install(self, files):
        """files: {name: data, or (data, packing)}."""
        entries = []
        for name, data in files.items():
            data = data if isinstance(data, tuple) else (data,)
            entries.append((name.replace("/", "\\"),) + data)
        (self.game / "dta" / "scripts.pbo").write_bytes(_pbo_bytes(entries))

    def _run(self, *extra):
        return script_validator.run(
            [str(FIXTURES / "empty"), "--vanilla-root", str(self.vanilla)] + list(extra)
        )

    def _build_warnings(self, result):
        return [w for w in result["warnings"] if w["rule_id"] == BUILD_RULE]

    def _build_skips(self, result):
        return [
            s for s in result["info"].get("skipped_checks", [])
            if s["rule_id"] == BUILD_RULE
        ]

    def test_the_game_scripts_match(self):
        self._install(self.FILES)

        code, result = self._run("--game-root", str(self.game))

        self.assertEqual(0, code)
        self.assertEqual([], self._build_warnings(result))
        build = result["info"]["vanilla_build"]
        self.assertTrue(build["matches"])
        self.assertEqual("4242", build["pbo_version"])
        self.assertEqual(2, build["files"])

    def test_another_tree_warns(self):
        # The game named by DAYZ_GAME_ROOT: a tree of another build stays a
        # warning (rc 2). An explicit --game-root fails instead (next test).
        changed = dict(self.FILES)
        changed["1_Core/proto/fx_builtin.c"] = b"class Managed\n{\n    int Cross();\n}\n"
        changed["4_World/fx_new.c"] = b"class FX_New\n{\n}\n"
        changed["config.bin"] = b"\x00raP"
        self._install(changed)

        with mock.patch.dict(os.environ, {"DAYZ_GAME_ROOT": str(self.game)}):
            code, result = self._run()

        self.assertEqual(2, code)
        warnings = self._build_warnings(result)
        self.assertEqual(1, len(warnings))
        message = warnings[0]["message"]
        self.assertIn("1_Core/proto/fx_builtin.c", message)
        self.assertIn("4_World/fx_new.c", message)
        self.assertIn("header version 4242", message)
        self.assertIn("1 differ", message)
        self.assertEqual("WARN", warnings[0]["severity"])
        build = result["info"]["vanilla_build"]
        self.assertEqual(
            (3, 1, 1, 0, False),
            (build["files"], build["differ"], build["missing"], build["extra"],
             build["matches"]),
        )
        assert_standard_findings(self, result)

    def test_an_explicit_game_root_fails_on_another_tree(self):
        # Inbox fb-20261118-190704-5b1f, ask 3: with --game-root on the command
        # line, a vanilla tree of another build is an error, not a warning that
        # a long log buries. Red on f4007a9 by design (rc 2, one WARN).
        changed = dict(self.FILES)
        changed["1_Core/proto/fx_builtin.c"] = b"class Managed\n{\n    int Cross();\n}\n"
        changed["4_World/fx_new.c"] = b"class FX_New\n{\n}\n"
        changed["config.bin"] = b"\x00raP"
        self._install(changed)

        code, result = self._run("--game-root", str(self.game))

        self.assertEqual(1, code)
        self.assertEqual("FAIL", result["status"])
        errors = [e for e in result["errors"] if e["rule_id"] == BUILD_RULE]
        self.assertEqual(1, len(errors))
        self.assertEqual("FAIL", errors[0]["severity"])
        self.assertEqual([], self._build_warnings(result))
        build = result["info"]["vanilla_build"]
        self.assertEqual(
            (3, 1, 1, 0, False),
            (build["files"], build["differ"], build["missing"], build["extra"],
             build["matches"]),
        )
        lines = script_validator.format_terse(result).split("\n")
        self.assertTrue(lines[0].startswith("FAIL - 1 error"), lines)
        self.assertIn(BUILD_RULE, lines[1])

    def test_a_tree_with_files_the_game_lacks_warns(self):
        # The game named by DAYZ_GAME_ROOT, as in test_another_tree_warns.
        self._install({"4_World/fx_world.c": self.FILES["4_World/fx_world.c"]})

        with mock.patch.dict(os.environ, {"DAYZ_GAME_ROOT": str(self.game)}):
            _code, result = self._run()

        self.assertEqual(1, len(self._build_warnings(result)))
        self.assertEqual(1, result["info"]["vanilla_build"]["extra"])

    def test_the_pbo_and_the_environment_name_the_game_too(self):
        self._install(self.FILES)
        pbo = self.game / "dta" / "scripts.pbo"

        _code, result = self._run("--game-root", str(pbo))
        self.assertTrue(result["info"]["vanilla_build"]["matches"])
        with mock.patch.dict(os.environ, {"DAYZ_GAME_ROOT": str(self.game)}):
            _code, result = self._run()
        self.assertTrue(result["info"]["vanilla_build"]["matches"])

    def test_without_a_game_nothing_is_compared(self):
        _code, result = self._run()

        self.assertNotIn("vanilla_build", result["info"])
        self.assertEqual([], self._build_warnings(result))
        self.assertEqual([], self._build_skips(result))

    def test_an_unreadable_game_is_skipped_not_judged(self):
        # No scripts.pbo under the folder.
        code, result = self._run("--game-root", str(self.game))
        self.assertEqual(0, code)
        self.assertIn("no dta/scripts.pbo under", self._build_skips(result)[0]["reason"])
        self.assertNotIn("vanilla_build", result["info"])
        # A compressed entry: the reader fails closed.
        self._install({"4_World/fx_world.c": (b"xx", 0x43707273)})
        _code, result = self._run("--game-root", str(self.game))
        self.assertIn("compressed", self._build_skips(result)[0]["reason"])
        self.assertEqual([], self._build_warnings(result))
        # No vanilla tree to compare.
        self._install(self.FILES)
        _code, result = script_validator.run(
            [str(FIXTURES / "empty"), "--game-root", str(self.game)]
        )
        self.assertIn("vanilla tree", self._build_skips(result)[0]["reason"])

    # Inbox 5b1f, review of round 1: an addon with warnings of its own, the
    # PBO named directly, and the message's tag.

    def _install_another_tree(self):
        changed = dict(self.FILES)
        changed["1_Core/proto/fx_builtin.c"] = b"class Managed\n{\n    int Cross();\n}\n"
        self._install(changed)

    def _build_errors(self, result):
        return [e for e in result["errors"] if e["rule_id"] == BUILD_RULE]

    def test_an_explicit_game_root_fails_even_when_the_addon_warns(self):
        # An addon that already has a warning of its own is still compared,
        # and the explicit mismatch is still an error: FAIL, exit 1, the rule
        # in errors, the addon's warning still in warnings. Green on c958355 by
        # design; kills a version that compares only when there is no warning.
        self._install_another_tree()
        addon = pathlib.Path(self._tmp.name) / "addon_warn"
        addon.mkdir()
        (addon / "fx_warn.c").write_bytes(
            b"class FX_Warn\n{\n    bool F(int x)\n    {\n        return x < int.MIN;\n    }\n}\n"
        )

        code, result = script_validator.run(
            [str(addon), "--vanilla-root", str(self.vanilla), "--game-root", str(self.game)]
        )

        self.assertEqual(1, code)
        self.assertEqual("FAIL", result["status"])
        errors = self._build_errors(result)
        self.assertEqual(1, len(errors))
        self.assertEqual("FAIL", errors[0]["severity"])
        self.assertEqual([], self._build_warnings(result))
        self.assertIn("ES-INT-MIN-COMPARISON", [w["rule_id"] for w in result["warnings"]])
        self.assertFalse(result["info"]["vanilla_build"]["matches"])

    def test_an_explicit_pbo_path_fails_on_another_tree(self):
        # --game-root may name dta/scripts.pbo itself: a mismatch through that
        # explicit path fails the run as the folder does. Green on c958355 by
        # design; kills a version that takes only a folder for explicit.
        self._install_another_tree()
        pbo = self.game / "dta" / "scripts.pbo"

        code, result = self._run("--game-root", str(pbo))

        self.assertEqual(1, code)
        self.assertEqual("FAIL", result["status"])
        errors = self._build_errors(result)
        self.assertEqual(1, len(errors))
        self.assertEqual("FAIL", errors[0]["severity"])
        self.assertEqual([], self._build_warnings(result))

    def test_the_mismatch_message_is_tagged_with_its_severity(self):
        # The message carries the finding's own severity as its tag, [FAIL]
        # for an explicit --game-root and [WARN] for DAYZ_GAME_ROOT, and the
        # rest of the text is the same. Green on c958355 by design; kills a
        # version that keeps the [WARN] tag on the error.
        self._install_another_tree()

        _code, explicit = self._run("--game-root", str(self.game))
        with mock.patch.dict(os.environ, {"DAYZ_GAME_ROOT": str(self.game)}):
            _code, environment = self._run()

        failed = self._build_errors(explicit)[0]["message"]
        warned = self._build_warnings(environment)[0]["message"]
        self.assertTrue(failed.startswith("[FAIL] "), failed)
        self.assertTrue(warned.startswith("[WARN] "), warned)
        self.assertEqual(failed[len("[FAIL] "):], warned[len("[WARN] "):])

    # Inbox 5b1f, review of round 2: both sources at once, and the SKIP cases
    # of an explicit --game-root.

    def test_an_explicit_game_root_wins_over_the_environment(self):
        # With --game-root and DAYZ_GAME_ROOT both set, the command line names
        # the game and makes the mismatch an error: a mismatched --game-root
        # fails although the environment's game matches, and a matching
        # --game-root passes although the environment's does not. Green on
        # 9024fc2 by design; kills a version that treats --game-root as
        # explicit only when DAYZ_GAME_ROOT is unset.
        self._install_another_tree()
        matching = pathlib.Path(self._tmp.name) / "DayZ_matching"
        (matching / "dta").mkdir(parents=True)
        (matching / "dta" / "scripts.pbo").write_bytes(
            _pbo_bytes([(name.replace("/", "\\"), data) for name, data in self.FILES.items()])
        )

        with mock.patch.dict(os.environ, {"DAYZ_GAME_ROOT": str(matching)}):
            code, result = self._run("--game-root", str(self.game))
        self.assertEqual(1, code)
        self.assertEqual("FAIL", result["status"])
        errors = self._build_errors(result)
        self.assertEqual(1, len(errors))
        self.assertEqual("FAIL", errors[0]["severity"])
        self.assertEqual([], self._build_warnings(result))

        with mock.patch.dict(os.environ, {"DAYZ_GAME_ROOT": str(self.game)}):
            code, result = self._run("--game-root", str(matching))
        self.assertEqual(0, code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], self._build_errors(result))
        self.assertEqual([], self._build_warnings(result))
        self.assertTrue(result["info"]["vanilla_build"]["matches"])

    def test_an_explicit_game_root_that_cannot_be_compared_is_a_skip(self):
        # A PBO that cannot be read, or no vanilla tree to compare, with an
        # explicit --game-root: a SKIP entry, exit 0, PASS, the rule in neither
        # errors nor warnings, and no info.vanilla_build. Green on 9024fc2 by
        # design; kills a version that also reports the unread PBO as a
        # finding with the explicit severity.
        self._install({"4_World/fx_world.c": (b"xx", 0x43707273)})
        _cases = {
            "compressed_pbo": lambda: self._run("--game-root", str(self.game)),
            "no_vanilla_tree": lambda: script_validator.run(
                [str(FIXTURES / "empty"), "--game-root", str(self.game)]
            ),
        }
        for label, call in _cases.items():
            with self.subTest(label):
                code, result = call()
                self.assertEqual(0, code)
                self.assertEqual("PASS", result["status"])
                self.assertEqual([], self._build_errors(result))
                self.assertEqual([], self._build_warnings(result))
                self.assertEqual(1, len(self._build_skips(result)))
                self.assertNotIn("vanilla_build", result["info"])


INDEX_RULE = "VANILLA-INDEX-TREE-MISMATCH"


class TestVanillaIndexTree(unittest.TestCase):
    """The vanilla index in use against the vanilla tree being read.

    2026-11-18: the default tree moved from DayZ 1.30.164289 to 1.30.164393
    and the local index stayed. ES-MEMBER-REDECLARE-BASE then gave five false
    findings on 164393's cctliquidsyntheticcursor.c, a new subclass that
    takes those members from CCTLiquid; nothing said the index was of another
    tree.
    """

    FILES = {
        "1_core/proto/fx_managed.c": b"class Managed\n{\n}\n",
        "4_world/fx_liquid.c": (
            b"class FX_Liquid\n{\n    protected int m_LastHit;\n}\n"
        ),
        # Upper case extension: the generator's walk decides whether it
        # counts, and the comparison walks the same way.
        "4_world/FX_UPPER.C": b"class FX_Upper\n{\n}\n",
    }

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = pathlib.Path(self._tmp.name)
        self.tree = self.base / "scripts"
        self._write_tree(self.tree)
        self.index_path = self.base / "index" / "vanilla_index.json"
        self.addCleanup(
            vanilla_reference.set_index_path_for_tests, NO_VANILLA_INDEX
        )

    def _write_tree(self, root):
        for name, data in self.FILES.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        # Neither a file that is not .c nor a folder named like one counts.
        (root / "config.cpp").write_text("class CfgPatches\n{\n};\n")
        (root / "4_world" / "folder.c").mkdir()

    def _index(self, tree=None):
        """Build the index of a tree (this one by default) and load it."""
        document = build_vanilla_index.build_index_document(tree or self.tree)
        build_vanilla_index.write_index(document, self.index_path)
        vanilla_reference.set_index_path_for_tests(self.index_path)
        return document

    def _load(self, document):
        """Load a hand-written index document."""
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(json.dumps(document), encoding="utf-8")
        vanilla_reference.set_index_path_for_tests(self.index_path)

    def _run(self, *extra):
        return script_validator.run(
            [str(FIXTURES / "empty"), "--vanilla-root", str(self.tree)]
            + list(extra)
        )

    def _index_warnings(self, result):
        return [w for w in result["warnings"] if w["rule_id"] == INDEX_RULE]

    def _index_skips(self, result):
        return [
            s for s in result["info"].get("skipped_checks", [])
            if s["rule_id"] == INDEX_RULE
        ]

    def _tree_counts(self):
        # .c in any capitals, as collect_c_files counts on POSIX and Windows.
        files = [path for path in self.tree.rglob("*") if path.is_file()]
        files = [path for path in files if path.name.lower().endswith(".c")]
        return len(files), sum(path.stat().st_size for path in files)

    def test_the_index_of_the_tree_matches(self):
        document = self._index()

        code, result = self._run()

        self.assertEqual(0, code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], self._index_warnings(result))
        self.assertEqual([], self._index_skips(result))
        # Compared and equal, not merely silent.
        files, size = self._tree_counts()
        self.assertEqual(
            {
                "index": str(self.index_path),
                "index_tree": document["vanilla_root"],
                "index_files": files,
                "index_bytes": size,
                "tree_files": files,
                "tree_bytes": size,
                "compared": ["file_count", "total_bytes"],
                "matches": True,
            },
            result["info"]["vanilla_index"],
        )
        self.assertEqual(document["file_count"], files)
        self.assertEqual(document["total_bytes"], size)

    def test_an_index_of_another_tree_warns(self):
        # As 164393 did to 164289: files change and new ones appear.
        document = self._index()
        old_files, old_size = self._tree_counts()
        liquid = self.tree / "4_world" / "fx_liquid.c"
        liquid.write_bytes(b"class FX_Liquid\n{\n}\n")
        (self.tree / "4_world" / "fx_liquid_cursor.c").write_bytes(
            b"class FX_LiquidCursor : FX_Liquid\n{\n"
            b"    protected int m_LastHit;\n}\n"
        )
        new_files, new_size = self._tree_counts()

        code, result = self._run()

        self.assertEqual(2, code)
        self.assertEqual("WARN", result["status"])
        warnings = self._index_warnings(result)
        self.assertEqual(1, len(warnings))
        warning = warnings[0]
        self.assertEqual("WARN", warning["severity"])
        self.assertEqual(INDEX_RULE, warning["check"])
        self.assertEqual(str(self.index_path), warning["file"])
        self.assertIsNone(warning["line"])
        message = warning["message"]
        # Which tree the index is of, which one is being read, how to rebuild.
        self.assertIn(str(self.index_path), message)
        self.assertIn(document["vanilla_root"], message)
        self.assertIn(document["tree_digest"][:12], message)
        self.assertIn(
            "%d .c files and %d bytes" % (old_files, old_size), message
        )
        self.assertIn(str(self.tree), message)
        self.assertIn(
            "%d .c files and %d bytes" % (new_files, new_size), message
        )
        self.assertIn("build_vanilla_index.py", message)
        self.assertIn('--vanilla-root "%s"' % self.tree, message)
        self.assertIn('--out "%s"' % self.index_path, message)
        self.assertEqual(old_files + 1, new_files)
        info = result["info"]["vanilla_index"]
        self.assertEqual(
            (old_files, old_size, new_files, new_size, False),
            (info["index_files"], info["index_bytes"], info["tree_files"],
             info["tree_bytes"], info["matches"]),
        )
        self.assertEqual([], self._index_skips(result))
        assert_standard_findings(self, result)

    def test_one_of_the_two_numbers_is_enough_to_warn(self):
        managed = self.tree / "1_core" / "proto" / "fx_managed.c"
        data = managed.read_bytes()
        cases = {
            # Same file count, other bytes.
            "bytes": {managed: data + b"// one line more\n"},
            # Same bytes, one file more: the file split in two.
            "count": {
                managed: data[:6],
                managed.with_name("fx_managed_rest.c"): data[6:],
            },
        }
        for name, writes in cases.items():
            with self.subTest(name):
                shutil.rmtree(self.tree)
                self._write_tree(self.tree)
                self._index()
                before = self._tree_counts()
                for path, content in writes.items():
                    path.write_bytes(content)
                after = self._tree_counts()
                if name == "bytes":
                    self.assertEqual(before[0], after[0])
                    self.assertNotEqual(before[1], after[1])
                else:
                    self.assertNotEqual(before[0], after[0])
                    self.assertEqual(before[1], after[1])

                code, result = self._run()

                self.assertEqual(2, code)
                self.assertEqual(1, len(self._index_warnings(result)))
                self.assertFalse(result["info"]["vanilla_index"]["matches"])

    def test_the_same_tree_under_another_path_matches(self):
        # A folder's path is not what is compared: P:\scripts held 164289
        # one day and 164393 the next, and the generator writes the resolved
        # path, which a subst drive spells otherwise.
        copy = self.base / "elsewhere" / "scripts"
        self._write_tree(copy)
        document = self._index(copy)

        code, result = self._run()

        self.assertEqual(0, code)
        info = result["info"]["vanilla_index"]
        self.assertTrue(info["matches"])
        self.assertEqual(document["vanilla_root"], info["index_tree"])
        self.assertNotEqual(str(self.tree), info["index_tree"])
        self.assertEqual([], self._index_warnings(result))

    def test_files_that_are_not_c_do_not_count(self):
        self._index()
        (self.tree / "config.cpp").write_text("class CfgPatches\n{\n    x;\n};\n")
        (self.tree / "4_world" / "notes.txt").write_text("not a script\n")

        code, result = self._run()

        self.assertEqual(0, code)
        self.assertTrue(result["info"]["vanilla_index"]["matches"])

    def test_same_count_and_bytes_are_not_told_apart(self):
        # The limit of comparing two numbers and not the contents: the
        # digest would see this, at the price of reading every file of the
        # tree on every run. See the README for the measured cost.
        self._index()
        liquid = self.tree / "4_world" / "fx_liquid.c"
        data = liquid.read_bytes()
        changed = data.replace(b"m_LastHit", b"m_LastHat")
        self.assertNotEqual(data, changed)
        self.assertEqual(len(data), len(changed))
        liquid.write_bytes(changed)

        code, result = self._run()

        self.assertEqual(0, code)
        self.assertTrue(result["info"]["vanilla_index"]["matches"])
        self.assertEqual([], self._index_warnings(result))

    def test_without_an_index_nothing_is_compared(self):
        code, result = self._run()

        self.assertEqual(0, code)
        self.assertEqual("PASS", result["status"])
        self.assertNotIn("vanilla_index", result["info"])
        self.assertEqual([], self._index_warnings(result))
        self.assertEqual([], self._index_skips(result))

    def test_an_index_the_loader_rejects_is_no_index(self):
        for text in ("{not json", json.dumps({"schema_version": 999})):
            with self.subTest(text):
                self.index_path.parent.mkdir(parents=True, exist_ok=True)
                self.index_path.write_text(text, encoding="utf-8")
                vanilla_reference.set_index_path_for_tests(self.index_path)

                code, result = self._run()

                self.assertEqual(0, code)
                self.assertNotIn("vanilla_index", result["info"])
                self.assertEqual([], self._index_warnings(result))
                self.assertEqual([], self._index_skips(result))

    def test_without_a_vanilla_tree_the_index_is_not_judged(self):
        self._index()

        code, result = script_validator.run([str(FIXTURES / "empty")])

        # No warning and the same verdict as with no index: a SKIP line only.
        self.assertEqual(0, code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], self._index_warnings(result))
        self.assertNotIn("vanilla_index", result["info"])
        skips = self._index_skips(result)
        self.assertEqual(1, len(skips))
        self.assertEqual("SKIP", skips[0]["status"])
        self.assertIn("no vanilla tree", skips[0]["reason"])
        self.assertIn(str(self.index_path), skips[0]["reason"])

    def test_an_index_that_does_not_count_its_tree_is_not_judged(self):
        document = self._index()
        for missing in ("file_count", "total_bytes"):
            with self.subTest(missing):
                stripped = dict(document)
                del stripped[missing]
                self._load(stripped)

                code, result = self._run()

                self.assertEqual(0, code)
                self.assertEqual([], self._index_warnings(result))
                self.assertNotIn("vanilla_index", result["info"])
                skips = self._index_skips(result)
                self.assertEqual(1, len(skips))
                self.assertIn("does not record", skips[0]["reason"])
                self.assertIn("build_vanilla_index.py", skips[0]["reason"])
        # A count that is not a number is no count either.
        self._load(dict(document, file_count="3"))
        _code, result = self._run()
        self.assertIn("does not record", self._index_skips(result)[0]["reason"])
        self.assertEqual([], self._index_warnings(result))

    def test_an_index_that_did_not_parse_every_file_is_not_judged(self):
        # total_bytes then leaves out the files the generator could not
        # read, so it is not the tree's and equal trees would differ.
        document = self._index()
        self._load(
            dict(
                document,
                parsed_file_count=document["file_count"] - 1,
                total_bytes=document["total_bytes"] - 1,
            )
        )

        code, result = self._run()

        self.assertEqual(0, code)
        self.assertEqual([], self._index_warnings(result))
        self.assertNotIn("vanilla_index", result["info"])
        skips = self._index_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn(
            "parsed %d of the %d"
            % (document["file_count"] - 1, document["file_count"]),
            skips[0]["reason"],
        )

    def test_a_tree_that_cannot_be_read_is_not_judged(self):
        from shared import vanilla_index_tree

        self._index()
        with mock.patch.object(
            vanilla_index_tree, "collect_c_files",
            side_effect=PermissionError("denied"),
        ):
            code, result = self._run()

        self.assertEqual(0, code)
        self.assertEqual([], self._index_warnings(result))
        self.assertNotIn("vanilla_index", result["info"])
        skips = self._index_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("was not read", skips[0]["reason"])
        self.assertIn("denied", skips[0]["reason"])

    def test_the_generator_and_the_comparison_walk_one_way(self):
        from shared import vanilla_index_tree

        self.assertIs(
            vanilla_index_tree.collect_c_files,
            build_vanilla_index.collect_c_files,
        )

    def test_the_terse_report_names_the_rule(self):
        self._index()
        (self.tree / "4_world" / "fx_new.c").write_bytes(b"class FX_New\n{\n}\n")

        _code, result = self._run()
        lines = script_validator.format_terse(result).splitlines()

        self.assertEqual("WARN - 1 warning", lines[0])
        self.assertTrue(lines[1].startswith("  %s  " % INDEX_RULE))


class TestVanillaIndexBesideTheDefault(unittest.TestCase):
    """Which local index is read: the one built from the tree being read.

    2026-11-18: P:\\scripts went back to DayZ 1.30.164289 and the 1.30.164393
    Experimental tree stayed beside it, each with its index
    (vanilla_index.json and vanilla_index.json.164393). An addon tested on
    Experimental names that tree, and only the default index was read: every
    run of three such addons warned VANILLA-INDEX-TREE-MISMATCH, and four
    rules judged them with the members and signatures of the stable build.
    """

    # The tree the default index is built from...
    STABLE = {
        "1_core/proto/fx_managed.c": b"class Managed\n{\n}\n",
        "4_world/fx_liquid.c": (
            b"class FX_Liquid\n{\n    protected int m_LastHit;\n}\n"
        ),
    }
    # ...and the one being read. The member moves to a new subclass, as
    # CCTLiquid's did in 164393.
    EXPERIMENTAL = {
        "1_core/proto/fx_managed.c": b"class Managed\n{\n}\n",
        "4_world/fx_liquid.c": b"class FX_Liquid\n{\n}\n",
        "4_world/fx_liquid_cursor.c": (
            b"class FX_LiquidCursor : FX_Liquid\n{\n"
            b"    protected int m_LastHit;\n}\n"
        ),
    }
    # A third tree, which no index of these tests is built from.
    NEXT = dict(EXPERIMENTAL, **{"4_world/fx_next.c": b"class FX_Next\n{\n}\n"})
    # Two trees with the count of the one being read. The twin has its bytes
    # too: one identifier renamed to another of the same length, so only the
    # digest the index records tells the two apart. The other has other
    # bytes. Each one's index judges the addon below otherwise.
    TWIN = dict(EXPERIMENTAL, **{
        "4_world/fx_liquid_cursor.c": (
            EXPERIMENTAL["4_world/fx_liquid_cursor.c"].replace(
                b"m_LastHit", b"m_LastHat"
            )
        ),
    })
    SAME_COUNT = dict(
        EXPERIMENTAL, **{"4_world/fx_liquid.c": STABLE["4_world/fx_liquid.c"]}
    )
    # The tree being read with a folder named as a file, so that the order of
    # the parts (fx_liquid/ before fx_liquid.c) is not that of the strings;
    # and the same files with the capitals a PBO extraction keeps.
    ORDERED = dict(
        EXPERIMENTAL, **{"4_world/fx_liquid/fx_drop.c": b"class FX_Drop\n{\n}\n"}
    )
    CAPITALS = {
        "1_Core/Proto/fx_managed.c": EXPERIMENTAL["1_core/proto/fx_managed.c"],
        "4_World/FX_Liquid.c": EXPERIMENTAL["4_world/fx_liquid.c"],
        "4_World/FX_Liquid_Cursor.c": (
            EXPERIMENTAL["4_world/fx_liquid_cursor.c"]
        ),
        "4_World/FX_Liquid/FX_Drop.c": b"class FX_Drop\n{\n}\n",
    }
    # An addon the two indexes judge otherwise: each class redeclares a
    # member that only one of the two trees gives its base.
    ADDON = {
        "my_liquid.c": (
            b"class My_Liquid : FX_Liquid\n{\n    protected int m_LastHit;\n}\n"
        ),
        "my_cursor.c": (
            b"class My_Cursor : FX_LiquidCursor\n{\n"
            b"    protected int m_LastHit;\n}\n"
        ),
    }

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = pathlib.Path(self._tmp.name)
        self.stable = self._write(self.base / "stable" / "scripts", self.STABLE)
        self.experimental = self._write(
            self.base / "experimental" / "scripts", self.EXPERIMENTAL
        )
        self.addon = self._write(self.base / "addon", self.ADDON)
        # The default index and the files beside it are in a folder of this
        # test, and no index is pinned as setUpModule pins one.
        self.default = self.base / "shared" / "vanilla_index.json"
        default_path = mock.patch.object(
            vanilla_reference, "default_index_path", return_value=self.default
        )
        default_path.start()
        self.addCleanup(default_path.stop)
        vanilla_reference.set_index_path_for_tests(None)
        self.addCleanup(
            vanilla_reference.set_index_path_for_tests, NO_VANILLA_INDEX
        )

    @staticmethod
    def _write(root, files):
        for name, data in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return root

    def _beside(self, name):
        return self.default.with_name("%s.%s" % (self.default.name, name))

    def _put(self, document, path=None):
        """Write an index document: the default index, or a file beside it."""
        path = path or self.default
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(document, str):
            path.write_text(document, encoding="utf-8")
        else:
            build_vanilla_index.write_index(document, path)
        # The loader keeps the default index it has read.
        vanilla_reference.reset_index_cache()
        return document

    def _index(self, tree, path=None):
        """Build the index of a tree and write it."""
        return self._put(build_vanilla_index.build_index_document(tree), path)

    def _run(self, tree, addon=None):
        return script_validator.run(
            [str(addon or FIXTURES / "empty"), "--vanilla-root", str(tree)]
        )

    def _index_warnings(self, result):
        return [w for w in result["warnings"] if w["rule_id"] == INDEX_RULE]

    def _index_skips(self, result):
        return [
            s for s in result["info"].get("skipped_checks", [])
            if s["rule_id"] == INDEX_RULE
        ]

    def _redeclared(self, result):
        """Files of the addon where the rule that tells the indexes apart fired."""
        return sorted(
            pathlib.PurePath(error["file"]).name
            for error in result["errors"]
            if error["rule_id"] == "ES-MEMBER-REDECLARE-BASE"
        )

    @staticmethod
    def _counts(tree):
        files = [path for path in tree.rglob("*.c") if path.is_file()]
        return len(files), sum(path.stat().st_size for path in files)

    def _assert_default_index_warns(self, result, index=None):
        """The outcome before files beside the default index were read."""
        index = index or self.default
        warnings = self._index_warnings(result)
        self.assertEqual(1, len(warnings))
        self.assertEqual(str(index), warnings[0]["file"])
        self.assertIn('--out "%s"' % index, warnings[0]["message"])
        info = result["info"]["vanilla_index"]
        self.assertEqual(str(index), info["index"])
        self.assertEqual(
            self._counts(self.stable) + (False,),
            (info["index_files"], info["index_bytes"], info["matches"]),
        )
        # The stable tree's members, which the tree being read moved.
        self.assertEqual(["my_liquid.c"], self._redeclared(result))
        return warnings[0]

    def test_an_index_beside_the_default_built_from_the_tree_is_read(self):
        self._index(self.stable)
        beside = self._beside("experimental")
        document = self._index(self.experimental, beside)

        code, result = self._run(self.experimental)

        self.assertEqual(0, code)
        self.assertEqual("PASS", result["status"])
        self.assertEqual([], result["warnings"])
        self.assertEqual([], self._index_skips(result))
        files, size = self._counts(self.experimental)
        self.assertEqual(
            {
                "index": str(beside),
                "index_tree": document["vanilla_root"],
                "index_files": files,
                "index_bytes": size,
                "tree_files": files,
                "tree_bytes": size,
                "compared": ["file_count", "total_bytes", "tree_digest"],
                "matches": True,
            },
            result["info"]["vanilla_index"],
        )

    def test_the_rules_read_the_index_of_the_tree_being_read(self):
        self._index(self.stable)
        beside = self._beside("experimental")
        self._index(self.experimental, beside)

        # One process and one tree after the other: each run reads the
        # index of its tree, the default one or the one beside it.
        for tree, index, redeclared in (
            (self.experimental, beside, ["my_cursor.c"]),
            (self.stable, self.default, ["my_liquid.c"]),
            (self.experimental, beside, ["my_cursor.c"]),
        ):
            with self.subTest(tree=tree.parent.name):
                code, result = self._run(tree, self.addon)

                self.assertEqual(1, code)
                self.assertEqual(redeclared, self._redeclared(result))
                self.assertEqual([], result["warnings"])
                info = result["info"]["vanilla_index"]
                self.assertEqual(str(index), info["index"])
                self.assertTrue(info["matches"])
                self.assertEqual(
                    str(index), str(vanilla_reference.loaded_index_path())
                )

    def test_without_an_index_of_the_tree_the_default_one_warns(self):
        self._index(self.stable)
        next_tree = self._write(self.base / "next" / "scripts", self.NEXT)
        self._index(next_tree, self._beside("next"))

        code, result = self._run(self.experimental, self.addon)

        self.assertEqual(1, code)
        warning = self._assert_default_index_warns(result)
        self.assertEqual([warning], result["warnings"])
        # How to keep both: this tree's index beside the default one.
        self.assertIn('--out "%s.<name>"' % self.default, warning["message"])
        assert_standard_findings(self, result)

        code, result = self._run(self.experimental)

        self.assertEqual(2, code)
        self.assertEqual("WARN", result["status"])

    def test_a_file_beside_the_default_that_is_no_index_is_not_read(self):
        self._index(self.stable)
        document = build_vanilla_index.build_index_document(self.experimental)
        text = json.dumps(document)
        beside = self._beside("experimental")
        cases = {
            "broken json": text[:-20],
            "not an object": json.dumps([document]),
            "another schema_version": json.dumps(
                dict(document, schema_version=999)
            ),
        }
        for name, content in cases.items():
            with self.subTest(name):
                self._put(content, beside)

                _code, result = self._run(self.experimental, self.addon)

                self._assert_default_index_warns(result)
        with self.subTest("a folder"):
            beside.unlink()
            beside.mkdir()

            _code, result = self._run(self.experimental, self.addon)

            self._assert_default_index_warns(result)
            beside.rmdir()
        # The same document as it was built is read: each case above is
        # turned down for what it changes.
        self._put(text, beside)
        _code, result = self._run(self.experimental, self.addon)
        self.assertEqual([], self._index_warnings(result))
        self.assertEqual(str(beside), result["info"]["vanilla_index"]["index"])
        self.assertEqual(["my_cursor.c"], self._redeclared(result))

    def test_an_index_beside_the_default_that_cannot_be_compared_is_not_read(self):
        # It is not known to be of the tree being read.
        self._index(self.stable)
        document = build_vanilla_index.build_index_document(self.experimental)
        beside = self._beside("experimental")
        cases = {
            "no file_count": {
                k: v for k, v in document.items() if k != "file_count"
            },
            "no total_bytes": {
                k: v for k, v in document.items() if k != "total_bytes"
            },
            "a count that is not a number": dict(
                document, file_count=str(document["file_count"])
            ),
            "files it did not parse": dict(
                document, parsed_file_count=document["file_count"] - 1
            ),
        }
        for name, changed in cases.items():
            with self.subTest(name):
                self._put(json.dumps(changed), beside)

                _code, result = self._run(self.experimental, self.addon)

                self._assert_default_index_warns(result)
                self.assertEqual([], self._index_skips(result))

    def test_a_pinned_index_is_the_only_one_read(self):
        # set_index_path_for_tests rules: neither the files beside the
        # default index nor those beside the pinned one take its place.
        import builtins
        import io

        self._index(self.stable)
        default_beside = self._beside("experimental")
        self._index(self.experimental, default_beside)
        pinned = self.base / "pinned" / "vanilla_index.json"
        self._index(self.stable, pinned)
        pinned_beside = pinned.with_name(pinned.name + ".experimental")
        self._index(self.experimental, pinned_beside)
        vanilla_reference.set_index_path_for_tests(pinned)

        real_open = io.open
        real_path_open = pathlib.Path.open
        index_dirs = {self.default.parent.resolve(), pinned.parent.resolve()}
        opened = []

        def record_open(file, *args, **kwargs):
            if isinstance(file, (str, bytes, os.PathLike)):
                opened.append(pathlib.Path(os.fsdecode(file)).resolve())
            return real_open(file, *args, **kwargs)

        def record_path_open(path_self, *args, **kwargs):
            opened.append(path_self.resolve())
            return real_path_open(path_self, *args, **kwargs)

        with mock.patch.object(
            io, "open", side_effect=record_open
        ), mock.patch.object(
            builtins, "open", side_effect=record_open
        ), mock.patch.object(
            pathlib.Path, "open", new=record_path_open
        ):
            code, result = self._run(self.experimental, self.addon)

        self.assertEqual(1, code)
        warning = self._assert_default_index_warns(result, pinned)
        self.assertNotIn("<name>", warning["message"])
        self.assertEqual(str(pinned), str(vanilla_reference.loaded_index_path()))
        index_reads = [path for path in opened if path.parent in index_dirs]
        self.assertIn(pinned.resolve(), index_reads)
        self.assertNotIn(self.default.resolve(), index_reads)
        self.assertNotIn(default_beside.resolve(), index_reads)
        self.assertNotIn(pinned_beside.resolve(), index_reads)
        self.assertEqual({pinned.resolve()}, set(index_reads))

    def test_unpinning_goes_back_to_the_default_index(self):
        # What the cleanup of a test does: set_index_path_for_tests also
        # drops the file that was read for the last tree.
        self._index(self.stable)
        beside = self._beside("experimental")
        self._index(self.experimental, beside)
        self._run(self.experimental)
        self.assertEqual(str(beside), str(vanilla_reference.loaded_index_path()))

        vanilla_reference.set_index_path_for_tests(None)

        self.assertEqual(
            str(self.default), str(vanilla_reference.loaded_index_path())
        )

    def test_an_index_beside_of_a_tree_with_the_same_numbers_is_not_read(self):
        # Review of PR #204, H1: two trees can have the same count and the
        # same bytes. Read, the twin's index gives the addon no finding.
        self._index(self.stable)
        twin = self._write(self.base / "twin" / "scripts", self.TWIN)
        self.assertEqual(self._counts(self.experimental), self._counts(twin))
        twin_document = self._index(twin, self._beside("a_twin"))
        document = build_vanilla_index.build_index_document(self.experimental)
        self.assertNotEqual(
            document["tree_digest"], twin_document["tree_digest"]
        )

        code, result = self._run(self.experimental, self.addon)

        # As before files beside the default index were read.
        self.assertEqual(1, code)
        self._assert_default_index_warns(result)

        # The tree's own index, after the twin's in name order, is read.
        beside = self._beside("b_experimental")
        self._put(document, beside)

        code, result = self._run(self.experimental, self.addon)

        self.assertEqual(1, code)
        self.assertEqual(["my_cursor.c"], self._redeclared(result))
        self.assertEqual([], result["warnings"])
        info = result["info"]["vanilla_index"]
        self.assertEqual(str(beside), info["index"])
        self.assertEqual(
            ["file_count", "total_bytes", "tree_digest"], info["compared"]
        )
        self.assertTrue(info["matches"])

    def test_an_index_beside_of_a_tree_with_the_same_count_is_not_read(self):
        # Review of PR #204, H4: the count alone does not choose.
        self._index(self.stable)
        same_count = self._write(
            self.base / "same_count" / "scripts", self.SAME_COUNT
        )
        files, size = self._counts(self.experimental)
        self.assertEqual(files, self._counts(same_count)[0])
        self.assertNotEqual(size, self._counts(same_count)[1])
        self._index(same_count, self._beside("a_same_count"))
        beside = self._beside("b_experimental")
        self._index(self.experimental, beside)

        code, result = self._run(self.experimental, self.addon)

        # Read, the other index flags both classes of the addon.
        self.assertEqual(1, code)
        self.assertEqual(["my_cursor.c"], self._redeclared(result))
        self.assertEqual([], result["warnings"])
        self.assertEqual(str(beside), result["info"]["vanilla_index"]["index"])

    def test_a_default_index_of_a_tree_with_the_same_count_gives_way(self):
        # Review of PR #204, H4: nor does it keep the default index.
        same_count = self._write(
            self.base / "same_count" / "scripts", self.SAME_COUNT
        )
        self._index(same_count)
        beside = self._beside("experimental")
        self._index(self.experimental, beside)

        code, result = self._run(self.experimental, self.addon)

        self.assertEqual(1, code)
        self.assertEqual(["my_cursor.c"], self._redeclared(result))
        self.assertEqual([], result["warnings"])
        self.assertEqual(str(beside), result["info"]["vanilla_index"]["index"])

    def test_an_index_beside_that_is_not_whole_is_not_read(self):
        # Review of PR #204, H2: a file beside the default index is read
        # only as the generator writes it whole: with the four tables the
        # rules read, every file of its tree parsed, and its tree_digest.
        # Each case keeps the tree's count, bytes and digest.
        self._index(self.stable)
        document = build_vanilla_index.build_index_document(self.experimental)
        beside = self._beside("experimental")

        def without(key):
            return {k: v for k, v in document.items() if k != key}

        cases = {
            "only the two numbers": {
                "schema_version": document["schema_version"],
                "file_count": document["file_count"],
                "total_bytes": document["total_bytes"],
                "tree_digest": document["tree_digest"],
            },
            "no parsed_file_count": without("parsed_file_count"),
            "parsed_file_count a string": dict(
                document, parsed_file_count=str(document["file_count"])
            ),
            "parsed_file_count a boolean": dict(
                document, parsed_file_count=False
            ),
            "no tree_digest": without("tree_digest"),
            "an empty tree_digest": dict(document, tree_digest=""),
        }
        for table in (
            "base_members",
            "override_params",
            "global_class_names",
            "platform_gated_methods",
        ):
            cases["no " + table] = without(table)
            cases[table + " null"] = dict(document, **{table: None})
        for name, changed in cases.items():
            with self.subTest(name):
                self._put(json.dumps(changed), beside)

                code, result = self._run(self.experimental, self.addon)

                self.assertEqual(1, code)
                self._assert_default_index_warns(result)
        # The same document as it was built is read.
        self._put(document, beside)
        _code, result = self._run(self.experimental, self.addon)
        self.assertEqual(str(beside), result["info"]["vanilla_index"]["index"])
        self.assertEqual(["my_cursor.c"], self._redeclared(result))

    def test_a_reset_goes_back_to_the_default_index(self):
        # Review of PR #204, H3: reset_index_cache also forgets the file
        # that was read for the last tree.
        self._index(self.stable)
        beside = self._beside("experimental")
        self._index(self.experimental, beside)
        self._run(self.experimental)
        self.assertEqual(str(beside), str(vanilla_reference.loaded_index_path()))

        vanilla_reference.reset_index_cache()

        self.assertEqual(
            str(self.default), str(vanilla_reference.loaded_index_path())
        )

    def test_each_run_reads_the_default_index_again(self):
        # Not what a run before it in the same process read: moved away,
        # the default index is no index, and nothing beside it is read.
        self._index(self.stable)
        self._index(self.experimental, self._beside("experimental"))
        _code, result = self._run(self.stable, self.addon)
        self.assertEqual(
            str(self.default), result["info"]["vanilla_index"]["index"]
        )
        self.default.replace(self._beside("moved"))

        code, result = self._run(self.experimental, self.addon)

        self.assertEqual(0, code)
        self.assertEqual([], self._redeclared(result))
        self.assertNotIn("vanilla_index", result["info"])
        self.assertIsNone(vanilla_reference.loaded_index_path())

    def test_the_tree_is_hashed_only_for_a_file_beside_with_its_numbers(self):
        # Hashing the 164393 tree took about 2 s on the owner's PC, where its
        # two numbers cost a walk: the digest is read only when they match.
        # The generator hashes too, so the indexes are written unwatched.
        from shared import vanilla_index_tree

        def hashes():
            return mock.patch.object(
                vanilla_index_tree, "tree_digests",
                wraps=vanilla_index_tree.tree_digests,
            )

        next_tree = self._write(self.base / "next" / "scripts", self.NEXT)
        self._index(self.experimental)
        self._index(next_tree, self._beside("next"))
        with hashes() as digest:
            # The default index is the tree's.
            self._run(self.experimental)
        self.assertEqual(0, digest.call_count)

        self._index(self.stable)
        with hashes() as digest:
            # Neither the default index nor the file beside it has them.
            self._run(self.experimental)
        self.assertEqual(0, digest.call_count)

        twin = self._write(self.base / "twin" / "scripts", self.TWIN)
        self._index(twin, self._beside("a_twin"))
        self._index(self.experimental, self._beside("b_experimental"))
        with hashes() as digest:
            # Two files have them, and the first is of another tree.
            _code, result = self._run(self.experimental)
        self.assertEqual(1, digest.call_count)
        self.assertEqual(
            str(self._beside("b_experimental")),
            result["info"]["vanilla_index"]["index"],
        )

    def _legacy(self, tree, path):
        """Write a tree's index as the generator wrote it until 2026-11-19.

        Without the casefolded digest: the owner's indexes are such.
        """
        document = build_vanilla_index.build_index_document(tree)
        document.pop("tree_digest_casefold_v1", None)
        return self._put(document, path)

    def _trees_in_two_capitals(self):
        ordered = self._write(self.base / "ordered" / "scripts", self.ORDERED)
        capitals = self._write(
            self.base / "capitals" / "scripts", self.CAPITALS
        )
        return ordered, capitals

    def _assert_read_beside(self, result, beside):
        self.assertEqual(["my_cursor.c"], self._redeclared(result))
        self.assertEqual([], result["warnings"])
        self.assertEqual(str(beside), result["info"]["vanilla_index"]["index"])

    def test_an_old_index_of_the_lower_case_tree_is_read_for_its_capitals(self):
        # Review of PR #204, round 2, N1: the same files under paths with
        # the capitals a PBO extraction keeps are the same tree. An index
        # written before the casefolded digest, from the tree in lower case
        # (as the owner's are), is read for both spellings.
        self._index(self.stable)
        ordered, capitals = self._trees_in_two_capitals()
        beside = self._beside("lower")
        self._legacy(ordered, beside)
        for tree in (ordered, capitals):
            with self.subTest(tree=tree.parent.name):
                code, result = self._run(tree, self.addon)

                self.assertEqual(1, code)
                self._assert_read_beside(result, beside)

    def test_an_index_of_a_tree_in_capitals_is_read_for_any_capitals(self):
        # Written now, an index also records its casefolded digest.
        self._index(self.stable)
        ordered, capitals = self._trees_in_two_capitals()
        beside = self._beside("capitals")
        document = self._index(capitals, beside)
        self.assertNotEqual(
            document["tree_digest"], document["tree_digest_casefold_v1"]
        )
        for tree in (ordered, capitals):
            with self.subTest(tree=tree.parent.name):
                code, result = self._run(tree, self.addon)

                self.assertEqual(1, code)
                self._assert_read_beside(result, beside)

    def test_an_old_index_of_a_tree_in_capitals_is_read_for_those_only(self):
        # The limit of an index written before the casefolded digest: its
        # tree_digest holds its capitals, until it is rebuilt.
        self._index(self.stable)
        ordered, capitals = self._trees_in_two_capitals()
        beside = self._beside("capitals")
        self._legacy(capitals, beside)

        _code, result = self._run(capitals, self.addon)

        self._assert_read_beside(result, beside)

        _code, result = self._run(ordered, self.addon)

        self._assert_default_index_warns(result)

    def test_the_casefolded_digest_follows_the_parts_of_the_paths(self):
        # Of a tree in lower case it is the generator's digest, which keeps
        # the indexes written before it comparable: ordered as the strings,
        # fx_liquid.c would come before the folder fx_liquid.
        from shared import vanilla_index_tree

        ordered, capitals = self._trees_in_two_capitals()
        files = vanilla_index_tree.collect_c_files(ordered)
        names = [path.relative_to(ordered).as_posix() for path in files]
        self.assertNotEqual(sorted(names), names)
        spelt, folded = vanilla_index_tree.tree_digests(files, ordered)
        self.assertEqual(build_vanilla_index.tree_digest(files, ordered), spelt)
        self.assertEqual(spelt, folded)
        files = vanilla_index_tree.collect_c_files(capitals)
        spelt_capitals, folded_capitals = vanilla_index_tree.tree_digests(
            files, capitals
        )
        self.assertEqual(
            build_vanilla_index.tree_digest(files, capitals), spelt_capitals
        )
        self.assertNotEqual(spelt, spelt_capitals)
        self.assertEqual(folded, folded_capitals)

    def test_the_generator_takes_both_digests_from_one_read_of_each_file(self):
        # Review of PR #204, round 3, M1: the generator read each file once
        # for tree_digest and again for tree_digest_casefold_v1, so a file
        # changed between the two reads gave an index whose casefolded digest
        # was of the changed tree and whose tables were of the tree it had
        # parsed, and that index was read for the changed tree. Here a file
        # changes, to the same size, right after it is first read as bytes.
        self._index(self.stable)
        root = self.experimental.resolve()
        name = "4_world/fx_liquid_cursor.c"
        before = build_vanilla_index.build_index_document(self.experimental)
        real_open = pathlib.Path.open
        reads = {}

        def open_then_change(path, mode="r", *args, **kwargs):
            if mode == "rb" and path.is_relative_to(root):
                relative = path.relative_to(root).as_posix()
                reads[relative] = reads.get(relative, 0) + 1
                if relative == name and reads[relative] == 1:
                    with real_open(path, "rb") as handle:
                        data = handle.read()
                    (root / name).write_bytes(self.TWIN[name])
                    return io.BytesIO(data)
            return real_open(path, mode, *args, **kwargs)

        with mock.patch.object(pathlib.Path, "open", open_then_change):
            document = build_vanilla_index.build_index_document(self.experimental)

        self.assertEqual(self.TWIN[name], (root / name).read_bytes())
        # Both digests are of the tree as that read saw it...
        self.assertEqual(
            (before["tree_digest"], before["tree_digest_casefold_v1"]),
            (document["tree_digest"], document["tree_digest_casefold_v1"]),
        )
        self._put(document, self._beside("experimental"))

        code, result = self._run(self.experimental, self.addon)

        # ...so the changed tree is not taken for it.
        self.assertEqual(1, code)
        self._assert_default_index_warns(result)
        self.assertEqual(dict.fromkeys(self.EXPERIMENTAL, 1), reads)

    def test_an_index_beside_with_a_digest_not_as_written_is_not_read(self):
        # Each digest is 64 lower-case hex digits, as the generator writes
        # them; tree_digest_casefold_v1 may also be null or missing. A file
        # with either digest otherwise is not whole, even when the other one
        # is the tree's (round 2's "formats" cases, with the casefolded
        # digest the generator now writes beside them).
        self._index(self.stable)
        document = build_vanilla_index.build_index_document(self.experimental)
        digest = document["tree_digest"]
        beside = self._beside("experimental")
        cases = {
            "a short tree_digest": dict(document, tree_digest="a"),
            "tree_digest in capitals": dict(document, tree_digest=digest.upper()),
            "tree_digest not hex": dict(document, tree_digest="q" * 64),
            "a short casefolded digest": dict(
                document, tree_digest_casefold_v1="a"
            ),
            "casefolded digest not a string": dict(
                document, tree_digest_casefold_v1=12
            ),
            "casefolded digest in capitals": dict(
                document, tree_digest_casefold_v1=digest.upper()
            ),
        }
        for name, changed in cases.items():
            with self.subTest(name):
                self._put(json.dumps(changed), beside)

                code, result = self._run(self.experimental, self.addon)

                self.assertEqual(1, code)
                self._assert_default_index_warns(result)
        for name, value in (("null", None), ("missing", "missing")):
            with self.subTest("casefolded digest " + name):
                changed = dict(document, tree_digest_casefold_v1=value)
                if value == "missing":
                    del changed["tree_digest_casefold_v1"]
                self._put(json.dumps(changed), beside)

                _code, result = self._run(self.experimental, self.addon)

                self._assert_read_beside(result, beside)

    def test_paths_that_casefold_alike_give_no_casefolded_digest(self):
        # Two files on a file system that tells capitals apart, one file
        # named twice on one that does not: casefolded, they are one path.
        from shared import vanilla_index_tree

        root = self.base / "twice" / "scripts"
        first = root / "4_world" / "fx_liquid.c"
        second = root / "4_World" / "FX_Liquid.c"
        self._write(root, {"4_world/fx_liquid.c": b"class FX_Liquid\n{\n}\n"})
        if not second.exists():
            self._write(root, {"4_World/FX_Liquid.c": b"class FX_Liquid\n{\n}\n"})

        spelt, folded = vanilla_index_tree.tree_digests([first, second], root)

        self.assertIsNotNone(spelt)
        self.assertIsNone(folded)

    def test_files_that_only_casefold_alike_give_no_casefolded_digest(self):
        # Review of PR #204, round 3, M2: strasse.c and straße.c are two
        # files (NTFS does not take ß for ss), and casefolded they are one
        # path, as STRASSE.c and Straße.c are; lower() keeps them apart. So
        # the tree has no casefolded digest and is compared as spelt: its
        # index is read for it, not for those other capitals.
        from shared import vanilla_index_tree

        self._index(self.stable)
        cursor = self.EXPERIMENTAL["4_world/fx_liquid_cursor.c"]
        liquid = self.EXPERIMENTAL["4_world/fx_liquid.c"]
        root = self._write(
            self.base / "eszett" / "scripts",
            {"strasse.c": liquid, "straße.c": cursor},
        )
        if (root / "strasse.c").samefile(root / "straße.c"):
            self.skipTest("this file system takes the two names for one file")
        other = self._write(
            self.base / "capitals" / "scripts",
            {"STRASSE.c": liquid, "Straße.c": cursor},
        )
        spelt, folded = vanilla_index_tree.tree_digests(
            vanilla_index_tree.collect_c_files(root), root
        )
        self.assertIsNotNone(spelt)
        self.assertIsNone(folded)
        beside = self._beside("eszett")
        document = self._index(root, beside)
        self.assertIsNone(document["tree_digest_casefold_v1"])

        _code, result = self._run(root, self.addon)

        self._assert_read_beside(result, beside)

        code, result = self._run(other, self.addon)

        self.assertEqual(1, code)
        self._assert_default_index_warns(result)

    def test_a_path_utf8_cannot_write_is_no_match(self):
        # Review of PR #204, round 2, N3: NTFS keeps an unpaired surrogate in
        # a name, which UTF-8 cannot write. The tree is not compared, and
        # the default index warns, as before files beside it were read.
        self._index(self.stable)
        odd = self._write(
            self.base / "odd" / "scripts",
            dict(self.EXPERIMENTAL, **{"4_world/odd_a.c": b"// name only\n"}),
        )
        self._index(odd, self._beside("odd"))
        plain = odd / "4_world" / "odd_a.c"
        try:
            plain.replace(plain.with_name("odd_\udc80.c"))
        except (OSError, UnicodeError) as error:
            self.skipTest("this file system refuses the name: %s" % error)

        code, result = self._run(odd, self.addon)

        self.assertEqual(1, code)
        self._assert_default_index_warns(result)

    def test_a_file_that_cannot_be_read_while_hashing_is_no_match(self):
        # Review of PR #204, round 2, N6: counted, then not read (another
        # process holds it without sharing, say). The tree is not compared,
        # and the default index warns, as before.
        from shared import vanilla_index_tree

        self._index(self.stable)
        self._index(self.experimental, self._beside("experimental"))
        with mock.patch.object(
            vanilla_index_tree, "_file_sha256",
            side_effect=PermissionError("held without sharing"),
        ):
            code, result = self._run(self.experimental, self.addon)

        self.assertEqual(1, code)
        self._assert_default_index_warns(result)

    def test_without_a_default_index_none_beside_it_is_read(self):
        # The default file says whether there is an index at all: moving it
        # away leaves the four rules with their curated tables, and the
        # vanilla control counts on that. Another name in the same folder
        # is where a moved index lands.
        import builtins
        import io

        beside = self._beside("experimental")
        self._index(self.experimental, beside)
        real_open = io.open
        real_path_open = pathlib.Path.open
        shared_dir = self.default.parent.resolve()
        for name, content in (("missing", None), ("not an index", "{not json")):
            with self.subTest(name):
                if content is not None:
                    self._put(content)
                opened = []

                def record_open(file, *args, **kwargs):
                    if isinstance(file, (str, bytes, os.PathLike)):
                        opened.append(
                            pathlib.Path(os.fsdecode(file)).resolve()
                        )
                    return real_open(file, *args, **kwargs)

                def record_path_open(path_self, *args, **kwargs):
                    opened.append(path_self.resolve())
                    return real_path_open(path_self, *args, **kwargs)

                with mock.patch.object(
                    io, "open", side_effect=record_open
                ), mock.patch.object(
                    builtins, "open", side_effect=record_open
                ), mock.patch.object(
                    pathlib.Path, "open", new=record_path_open
                ):
                    code, result = self._run(self.experimental, self.addon)

                self.assertEqual(0, code)
                self.assertEqual([], self._redeclared(result))
                self.assertNotIn("vanilla_index", result["info"])
                self.assertEqual([], self._index_warnings(result))
                self.assertEqual([], self._index_skips(result))
                self.assertIsNone(vanilla_reference.loaded_index_path())
                shared_reads = [
                    path for path in opened if path.parent == shared_dir
                ]
                self.assertIn(self.default.resolve(), shared_reads)
                self.assertNotIn(beside.resolve(), shared_reads)
                self.assertEqual({self.default.resolve()}, set(shared_reads))

    def test_a_default_index_without_its_four_tables_is_no_index(self):
        # A default index whose four tables are not the objects the
        # generator writes is no index, as one that is not JSON. Before,
        # only a file beside it was checked: with "base_members": null,
        # base_member_set raised AttributeError and stopped the run.
        beside = self._beside("experimental")
        self._index(self.experimental, beside)
        document = build_vanilla_index.build_index_document(self.experimental)
        for table in (
            "base_members",
            "override_params",
            "global_class_names",
            "platform_gated_methods",
        ):
            cases = {
                "no " + table: {
                    key: value for key, value in document.items()
                    if key != table
                },
                table + " null": dict(document, **{table: None}),
                table + " a list": dict(document, **{table: []}),
            }
            for name, changed in cases.items():
                with self.subTest(name):
                    self._put(json.dumps(changed))

                    code, result = self._run(self.experimental, self.addon)

                    self.assertEqual(0, code)
                    self.assertEqual("PASS", result["status"])
                    self.assertEqual([], self._redeclared(result))
                    self.assertNotIn("vanilla_index", result["info"])
                    self.assertEqual([], self._index_warnings(result))
                    self.assertEqual([], self._index_skips(result))
                    self.assertIsNone(vanilla_reference.loaded_index_path())

    def test_a_file_beside_with_an_empty_name_is_not_read(self):
        # Review of PR #212: POSIX keeps a file named "vanilla_index.json.",
        # with nothing after the dot, and in name order it came before a
        # whole index of the tree. Windows drops the final dot of a name
        # unless the path starts with \\?\, and its glob ignores capitals
        # (review of PR #248), so the listing and the reads are faked here,
        # with both files whole indexes of the tree.
        document = build_vanilla_index.build_index_document(self.experimental)
        exact = self._beside("exact")
        for name in ("vanilla_index.json.", "VANILLA_INDEX.JSON."):
            empty = self.default.with_name(name)
            with self.subTest(name=name), mock.patch.object(
                pathlib.Path, "glob", return_value=iter([exact, empty])
            ), mock.patch.object(
                vanilla_reference, "_read_index", return_value=document
            ):
                chosen = vanilla_reference.use_sibling_index(lambda tree: True)

                self.assertEqual(exact, chosen)

    def test_the_default_index_comes_first_then_the_names_in_order(self):
        self._index(self.experimental)
        self._index(self.experimental, self._beside("a"))

        _code, result = self._run(self.experimental)

        self.assertEqual(
            str(self.default), result["info"]["vanilla_index"]["index"]
        )

        self._index(self.stable)
        self._index(self.experimental, self._beside("b"))
        # The folder lists "b" before "a", so that the name order is the
        # loader's and not the file system's (review of PR #212).
        real_glob = pathlib.Path.glob

        def glob_backwards(path_self, pattern, *args, **kwargs):
            found = real_glob(path_self, pattern, *args, **kwargs)
            if pattern != vanilla_reference.INDEX_FILENAME + ".*":
                return found
            return iter(sorted(found, reverse=True))

        with mock.patch.object(pathlib.Path, "glob", new=glob_backwards):
            _code, result = self._run(self.experimental)

        self.assertEqual(
            str(self._beside("a")), result["info"]["vanilla_index"]["index"]
        )

    def test_an_index_read_for_one_tree_is_not_read_for_the_next(self):
        self._index(self.stable)
        beside = self._beside("experimental")
        self._index(self.experimental, beside)
        next_tree = self._write(self.base / "next" / "scripts", self.NEXT)

        _code, first = self._run(self.experimental, self.addon)
        _code, second = self._run(next_tree, self.addon)

        self.assertEqual(str(beside), first["info"]["vanilla_index"]["index"])
        self.assertEqual(["my_cursor.c"], self._redeclared(first))
        self._assert_default_index_warns(second)

    def test_a_default_index_that_cannot_be_compared_gives_way(self):
        document = build_vanilla_index.build_index_document(self.stable)
        del document["file_count"]
        self._put(json.dumps(document))

        # Nothing beside it: a SKIP line, as before.
        code, result = self._run(self.experimental, self.addon)

        self.assertEqual(1, code)
        self.assertEqual(["my_liquid.c"], self._redeclared(result))
        self.assertNotIn("vanilla_index", result["info"])
        self.assertEqual([], self._index_warnings(result))
        skips = self._index_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("does not record", skips[0]["reason"])
        self.assertIn(str(self.default), skips[0]["reason"])

        # An index beside it that was built from the tree is known to be
        # the tree's, which the default one is not.
        beside = self._beside("experimental")
        self._index(self.experimental, beside)

        code, result = self._run(self.experimental, self.addon)

        self.assertEqual(["my_cursor.c"], self._redeclared(result))
        self.assertEqual([], self._index_skips(result))
        self.assertEqual([], result["warnings"])
        self.assertEqual(str(beside), result["info"]["vanilla_index"]["index"])

        # Nor is a default index that says it did not parse every file of
        # its tree, even with the tree's two numbers.
        document = build_vanilla_index.build_index_document(self.experimental)
        document["parsed_file_count"] = document["file_count"] - 1
        self._put(json.dumps(document))

        code, result = self._run(self.experimental, self.addon)

        self.assertEqual(["my_cursor.c"], self._redeclared(result))
        self.assertEqual([], self._index_skips(result))
        self.assertEqual(str(beside), result["info"]["vanilla_index"]["index"])

    def test_a_tree_that_cannot_be_read_keeps_the_default_index(self):
        from shared import vanilla_index_tree

        self._index(self.stable)
        self._index(self.experimental, self._beside("experimental"))
        with mock.patch.object(
            vanilla_index_tree, "collect_c_files",
            side_effect=PermissionError("denied"),
        ):
            code, result = self._run(self.experimental)

        self.assertEqual(0, code)
        self.assertEqual([], self._index_warnings(result))
        self.assertNotIn("vanilla_index", result["info"])
        skips = self._index_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("was not read", skips[0]["reason"])
        self.assertIn(str(self.default), skips[0]["reason"])
        self.assertEqual(
            str(self.default), str(vanilla_reference.loaded_index_path())
        )

    def test_an_unreadable_subfolder_does_not_match_a_smaller_index(self):
        # An unreadable folder inside the vanilla tree must not be silently
        # dropped during the walk: otherwise a sibling index built from the
        # remaining files matches and turns the run into a false PASS.
        self._index(self.stable)
        partial = self._write(
            self.base / "partial" / "scripts",
            {
                "1_core/proto/fx_managed.c": self.EXPERIMENTAL[
                    "1_core/proto/fx_managed.c"
                ],
            },
        )
        self._index(partial, self._beside("partial"))
        blocked = (self.experimental / "4_world").resolve()
        real_scandir = os.scandir

        def deny_world(path="."):
            if (
                isinstance(path, (str, bytes, os.PathLike))
                and pathlib.Path(os.fsdecode(path)).resolve() == blocked
            ):
                raise PermissionError("denied")
            return real_scandir(path)

        with mock.patch.object(os, "scandir", side_effect=deny_world):
            code, result = self._run(self.experimental)

        self.assertEqual(0, code)
        self.assertEqual([], self._index_warnings(result))
        self.assertNotIn("vanilla_index", result["info"])
        skips = self._index_skips(result)
        self.assertEqual(1, len(skips))
        self.assertIn("was not read", skips[0]["reason"])
        self.assertIn("denied", skips[0]["reason"])
        self.assertIn(str(self.default), skips[0]["reason"])
        self.assertEqual(
            str(self.default), str(vanilla_reference.loaded_index_path())
        )

    def test_deeply_nested_broken_json_beside_the_default_is_passed_over(self):
        # Deeply nested unreadable JSON raises RecursionError in json.loads;
        # the loader must skip it and move on to the valid sibling after it.
        self._index(self.stable)
        self._put(
            "[" * max(32768, sys.getrecursionlimit() + 1000),
            self._beside("00"),
        )
        beside = self._beside("experimental")
        self._index(self.experimental, beside)

        code, result = self._run(self.experimental, self.addon)

        self.assertEqual(1, code)
        self.assertEqual(["my_cursor.c"], self._redeclared(result))
        self.assertEqual([], self._index_warnings(result))
        self.assertEqual(str(beside), result["info"]["vanilla_index"]["index"])

    def test_a_non_utf8_filename_in_the_tree_does_not_abort_validation(self):
        # On POSIX, a filename containing raw non-UTF-8 bytes (such as 0xff)
        # is decoded with surrogateescape; hashing the tree must not abort
        # with UnicodeEncodeError when a sibling shares the count and bytes.
        from shared import vanilla_index_tree

        class _SurrogateFile:
            def __init__(self, real_path, fake_path):
                self._real = real_path
                self._fake = fake_path

            def relative_to(self, other):
                return self._fake.relative_to(other)

            def stat(self):
                return self._real.stat()

            def open(self, mode="r", *args, **kwargs):
                return self._real.open(mode, *args, **kwargs)

        self._index(self.stable)
        self._index(self.experimental, self._beside("experimental"))
        real_collect = vanilla_index_tree.collect_c_files

        def collect_with_surrogate(tree_root):
            files = real_collect(tree_root)
            target = files[-1]
            return files[:-1] + [
                _SurrogateFile(target, target.with_name("fx_nonutf8_\udcff.c"))
            ]

        with mock.patch.object(
            vanilla_index_tree,
            "collect_c_files",
            side_effect=collect_with_surrogate,
        ):
            code, result = self._run(self.experimental, self.addon)

        self.assertEqual(1, code)
        self._assert_default_index_warns(result)
        self.assertEqual([], self._index_skips(result))

    def test_boolean_schema_version_beside_the_default_is_passed_over(self):
        # True == 1 in Python, but schema_version must be the integer
        # INDEX_SCHEMA_VERSION, not a boolean or float.
        self._index(self.stable)
        document = build_vanilla_index.build_index_document(self.experimental)
        beside = self._beside("experimental")
        self._put(document, beside)
        for name, bad_version in (("bool", True), ("float", 1.0)):
            with self.subTest(name):
                bad = self._beside("00")
                self._put(
                    json.dumps(dict(document, schema_version=bad_version)),
                    bad,
                )

                code, result = self._run(self.experimental, self.addon)

                self.assertEqual(1, code)
                self.assertEqual(["my_cursor.c"], self._redeclared(result))
                self.assertEqual([], self._index_warnings(result))
                self.assertEqual(
                    str(beside), result["info"]["vanilla_index"]["index"]
                )

    def test_an_old_index_with_capitals_matches_both_posix_and_windows_orders(
        self,
    ):
        # An index written before tree_digest_casefold_v1 sorted files with the
        # host platform's Path order (Z.c before a.c on POSIX; a.c before Z.c
        # on Windows). Either order must match the same tree on any platform.
        self._index(self.stable)
        mixed = self._write(
            self.base / "mixed" / "scripts",
            {
                "4_world/Z.c": b"class Z_Only\n{\n}\n",
                "4_world/a.c": b"class A_Only\n{\n}\n",
            },
        )
        posix_order = [mixed / "4_world" / "Z.c", mixed / "4_world" / "a.c"]
        windows_order = [mixed / "4_world" / "a.c", mixed / "4_world" / "Z.c"]
        posix_digest = build_vanilla_index.tree_digest(posix_order, mixed)
        windows_digest = build_vanilla_index.tree_digest(windows_order, mixed)
        self.assertNotEqual(posix_digest, windows_digest)
        base_doc = build_vanilla_index.build_index_document(mixed)
        base_doc.pop("tree_digest_casefold_v1", None)
        beside = self._beside("mixed")
        for order_name, digest in (
            ("posix", posix_digest),
            ("windows", windows_digest),
        ):
            with self.subTest(order=order_name):
                self._put(dict(base_doc, tree_digest=digest), beside)

                code, result = self._run(mixed)

                self.assertEqual(0, code)
                self.assertEqual([], result["warnings"])
                info = result["info"]["vanilla_index"]
                self.assertEqual(str(beside), info["index"])
                self.assertTrue(info["matches"])

    def test_uppercase_c_extension_matches_lower_case_index_under_posix_glob(
        self,
    ):
        # Upper-case .C extensions are the same tree up to capitals: even under
        # case-sensitive (POSIX) glob semantics, collect_c_files must include
        # them so the lower-case index matches.
        self._index(self.stable)
        beside = self._beside("experimental")
        self._legacy(self.experimental, beside)
        upper_ext = self._write(
            self.base / "upper_ext" / "scripts",
            {
                "1_Core/Proto/fx_managed.C": self.EXPERIMENTAL[
                    "1_core/proto/fx_managed.c"
                ],
                "4_World/FX_Liquid.C": self.EXPERIMENTAL["4_world/fx_liquid.c"],
                "4_World/FX_Liquid_Cursor.C": self.EXPERIMENTAL[
                    "4_world/fx_liquid_cursor.c"
                ],
            },
        )
        real_rglob = pathlib.Path.rglob

        def posix_rglob(path_self, pattern, *args, **kwargs):
            if pattern == "*.c" and "case_sensitive" not in kwargs:
                try:
                    return real_rglob(
                        path_self, pattern, *args, case_sensitive=True, **kwargs
                    )
                except TypeError:
                    return (
                        path
                        for path in real_rglob(
                            path_self, pattern, *args, **kwargs
                        )
                        if path.name.endswith(".c")
                    )
            return real_rglob(path_self, pattern, *args, **kwargs)

        with mock.patch.object(pathlib.Path, "rglob", new=posix_rglob):
            code, result = self._run(upper_ext)

        self.assertEqual(0, code)
        self.assertEqual([], result["warnings"])
        info = result["info"]["vanilla_index"]
        self.assertEqual(str(beside), info["index"])
        self.assertEqual(3, info["tree_files"])
        self.assertTrue(info["matches"])


SCRIPT = FIXTURES / "script_argument_downcast"
SCRIPT_RULE = "ES-SCRIPT-ARGUMENT-DOWNCAST"


def _script_findings(
    source, external=(), vanilla=SCRIPT / "vanilla", path="scripts/5_Mission/x.c"
):
    from detectors.es_script_argument_downcast import (
        check_es_script_argument_downcast,
    )
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    return check_es_script_argument_downcast(
        [(path, strip(source))],
        [(rel_path, strip(text)) for rel_path, text in external],
        vanilla,
    )


def _script_lines(
    source, external=(), vanilla=SCRIPT / "vanilla", path="scripts/5_Mission/x.c"
):
    """The lines of the FAILs and WARNs, in order."""
    errors, warnings = _script_findings(source, external, vanilla, path)
    return sorted(finding["line"] for finding in errors + warnings)


def _lines(*lines):
    return "\n".join(lines) + "\n"


class TestScriptArgumentDowncast(unittest.TestCase):
    """ES-SCRIPT-ARGUMENT-DOWNCAST: a base-class argument where a script method takes a derived class.

    Inbox fb-20261122-205419-250d, DayZDiag 1.30.164289: a mod's
    `SubtreeBornInInventory(rec.m_RefEnt)`, with `Object m_RefEnt` and the
    script method (no proto) taking an EntityAI at argument 0, was refused
    with "Unsafe down-casting, use 'EntityAI.Cast' for safe down-casting",
    "Types 'Object' and 'EntityAI' are unrelated" and "Cannot convert
    'Object' to 'EntityAI' for argument '0' to method
    'SubtreeBornInInventory'", and the Mission module did not compile.
    ES-PROTO-ARGUMENT-DOWNCAST judges only protos and said nothing. The two
    rules share their machinery; a call is judged by one of them at most.
    """

    EVIDENCE = (
        "(DayZDiag 1.30.164289, at the script method SubtreeBornInInventory "
        "of a mod, argument '0', where it also said \"Types 'Object' and "
        "'EntityAI' are unrelated\")"
    )

    def test_ticket_repro_fails(self):
        exit_code, result = script_validator.run(
            [str(SCRIPT / "bad"), "--vanilla-root", str(SCRIPT / "vanilla")]
        )

        self.assertEqual(1, exit_code)
        errors = [
            e for e in _errors_of(result, SCRIPT_RULE) if "fx_persist.c" in e["file"]
        ]
        self.assertEqual(
            [(20, "FAIL"), (25, "FAIL"), (30, "FAIL")],
            [(e["line"], e["severity"]) for e in errors],
        )
        first = errors[0]["message"]
        self.assertTrue(first.startswith("[FAIL] "), first)
        self.assertIn(
            "line 20: 'FX_SubtreeBorn(': argument 0 (counted from 0), "
            "'rec.m_RefEnt', is declared as Object, and the script method "
            "FX_Persist.FX_SubtreeBorn takes EntityAI there",
            first,
        )
        self.assertIn("(EntityAI > Object > IEntity > Managed)", first)
        self.assertIn(
            "\"Cannot convert 'Object' to 'EntityAI' for argument '0' to method "
            "'FX_SubtreeBorn'\"",
            first,
        )
        self.assertIn(self.EVIDENCE, first)
        self.assertIn("Pass EntityAI.Cast(rec.m_RefEnt)", first)
        self.assertIn(
            "line 25: 'this.FX_SubtreeBorn(': argument 0 (counted from 0), "
            "'rec.m_RefEnt', is declared as Object",
            errors[1]["message"],
        )
        self.assertIn(
            "line 30: 'census.FX_SubtreeBorn(': argument 0 (counted from 0), "
            "'obj', is declared as Object",
            errors[2]["message"],
        )
        for error in errors:
            self.assertEqual(SCRIPT_RULE, error["check"])
        # A script method: the proto rule says nothing.
        self.assertEqual([], _errors_of(result, PROTO_RULE))
        self.assertEqual(
            [], [w for w in result["warnings"] if w["rule_id"] == PROTO_RULE]
        )
        assert_standard_findings(self, result)

    def test_the_fixed_shapes_pass(self):
        _code, result = script_validator.run(
            [str(SCRIPT / "ok"), "--vanilla-root", str(SCRIPT / "vanilla")]
        )

        # EntityAI.Cast, a name narrowed with Class.CastTo, the same type, an
        # up-cast, null, and the bad call in a comment, a string and #if 0.
        self.assertEqual([], _errors_of(result, SCRIPT_RULE))
        self.assertEqual(
            [], [w for w in result["warnings"] if w["rule_id"] == SCRIPT_RULE]
        )
        self.assertEqual([], _errors_of(result, PROTO_RULE))

    def test_without_the_vanilla_tree_nothing_is_judged(self):
        _code, result = script_validator.run([str(SCRIPT / "bad")])

        self.assertEqual([], _errors_of(result, SCRIPT_RULE))
        self.assertEqual(
            [], [w for w in result["warnings"] if w["rule_id"] == SCRIPT_RULE]
        )

    def test_only_the_measured_pair_fails(self):
        # An Object where a script method takes an EntityAI is FAIL. An
        # IEntity or a Managed where it takes an Object, and an IEntity where
        # it takes an EntityAI, are not measured: WARN.
        source = _lines(
            "class FX_U",                                  # 1
            "{",                                           # 2
            "    void FX_TakeItem(EntityAI item)",         # 3
            "    {",                                       # 4
            "    }",                                       # 5
            "",                                            # 6
            "    void FX_TakeObject(Object target)",       # 7
            "    {",                                       # 8
            "    }",                                       # 9
            "",                                            # 10
            "    void F(Object o, IEntity e, Managed m)",  # 11
            "    {",                                       # 12
            "        FX_TakeItem(o);",                     # 13
            "        FX_TakeObject(e);",                   # 14
            "        FX_TakeObject(m);",                   # 15
            "        FX_TakeItem(e);",                     # 16
            "    }",                                       # 17
            "}",                                           # 18
        )

        errors, warnings = _script_findings(source)
        self.assertEqual(
            [(13, "FAIL")], [(e["line"], e["severity"]) for e in errors]
        )
        self.assertEqual(
            [(14, "WARN"), (15, "WARN"), (16, "WARN")],
            [(w["line"], w["severity"]) for w in warnings],
        )
        failed = errors[0]["message"]
        self.assertIn(
            "'FX_TakeItem(': argument 0 (counted from 0), 'o', is declared as "
            "Object, and the script method FX_U.FX_TakeItem takes EntityAI there",
            failed,
        )
        self.assertIn(self.EVIDENCE, failed)
        self.assertIn("Pass EntityAI.Cast(o)", failed)
        self.assertNotIn("not measured", failed)
        warned = warnings[0]["message"]
        self.assertTrue(
            warned.startswith("[WARN] scripts/5_Mission/x.c line 14: "), warned
        )
        self.assertIn(
            "'FX_TakeObject(': argument 0 (counted from 0), 'e', is declared as "
            "IEntity, and the script method FX_U.FX_TakeObject takes Object there",
            warned,
        )
        self.assertIn(
            "refused an Object where a mod's script method took an EntityAI",
            warned,
        )
        self.assertIn(
            "whether it refuses IEntity where Object is taken is not measured",
            warned,
        )
        self.assertIn("Pass Object.Cast(e)", warned)
        self.assertNotIn(self.EVIDENCE, warned)
        self.assertIn(
            "whether it refuses IEntity where EntityAI is taken is not measured",
            warnings[2]["message"],
        )
        for finding in errors + warnings:
            self.assertEqual(SCRIPT_RULE, finding["rule_id"])
        # The validator counts the FAILs as errors and the rest as warnings.
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "x.c"
            path.write_text(source, encoding="utf-8")
            _code, result = script_validator.run(
                [str(path), "--vanilla-root", str(SCRIPT / "vanilla")]
            )
        self.assertEqual([13], [e["line"] for e in _errors_of(result, SCRIPT_RULE)])
        self.assertEqual(
            [14, 15, 16],
            [w["line"] for w in result["warnings"] if w["rule_id"] == SCRIPT_RULE],
        )

    def test_each_call_form_is_judged(self):
        source = _lines(
            "class FX_Base",                                  # 1
            "{",                                              # 2
            "    void FX_Keep(EntityAI item)",                # 3
            "    {",                                          # 4
            "    }",                                          # 5
            "}",                                              # 6
            "",                                               # 7
            "class FX_Child : FX_Base",                       # 8
            "{",                                              # 9
            "    void F(Object o, FX_Base other, EntityAI self)",  # 10
            "    {",                                          # 11
            "        FX_Keep(o);",                            # 12
            "        this.FX_Keep(o);",                       # 13
            "        other.FX_Keep(o);",                      # 14
            "        FX_Util.FX_Store(o);",                   # 15
            "        self.FX_Hold(o);",                       # 16
            "    }",                                          # 17
            "}",                                              # 18
            "",                                               # 19
            "modded class FX_Base",                           # 20
            "{",                                              # 21
            "    void G(Object o)",                           # 22
            "    {",                                          # 23
            "        FX_Keep(o);",                            # 24
            "    }",                                          # 25
            "}",                                              # 26
        )

        errors, warnings = _script_findings(source)
        self.assertEqual([], warnings)
        # No receiver (a method the class inherits), this., a variable, a
        # class name (a static vanilla script method), a vanilla script
        # method, and no receiver in a modded class.
        expected = [
            (12, "'FX_Keep(':", "FX_Base.FX_Keep"),
            (13, "'this.FX_Keep(':", "FX_Base.FX_Keep"),
            (14, "'other.FX_Keep(':", "FX_Base.FX_Keep"),
            (15, "'FX_Util.FX_Store(':", "FX_Util.FX_Store"),
            (16, "'self.FX_Hold(':", "EntityAI.FX_Hold"),
            (24, "'FX_Keep(':", "FX_Base.FX_Keep"),
        ]
        self.assertEqual([line for line, _c, _o in expected], [e["line"] for e in errors])
        for error, (line, call, owner) in zip(errors, expected):
            message = error["message"]
            self.assertIn("line %d: %s argument 0 (counted from 0), 'o'" % (line, call), message)
            self.assertIn("the script method %s takes EntityAI there" % owner, message)
            self.assertEqual("FAIL", error["severity"])

    def test_an_argument_through_a_member_is_resolved(self):
        source = _lines(
            "class FX_Rec",                              # 1
            "{",                                         # 2
            "    Object m_Ref;",                         # 3
            "    EntityAI m_Own;",                       # 4
            "    FX_Rec m_Next;",                        # 5
            "}",                                         # 6
            "",                                          # 7
            "class FX_RecChild : FX_Rec",                # 8
            "{",                                         # 9
            "}",                                         # 10
            "",                                          # 11
            "class FX_User",                             # 12
            "{",                                         # 13
            "    FX_Rec m_Rec;",                         # 14
            "",                                          # 15
            "    void FX_Take(EntityAI item)",           # 16
            "    {",                                     # 17
            "    }",                                     # 18
            "",                                          # 19
            "    void F(FX_Rec rec, FX_RecChild child)",  # 20
            "    {",                                     # 21
            "        FX_Take(rec.m_Ref);",               # 22
            "        FX_Rec held = rec;",                # 23
            "        FX_Take(held.m_Ref);",              # 24
            "        FX_Take(m_Rec.m_Ref);",             # 25
            "        FX_Take(child.m_Ref);",             # 26
            "        FX_Take(rec.m_Own);",               # 27
            "        FX_Take(rec.m_Next.m_Ref);",        # 28
            "        FX_Take(rec.m_Missing);",           # 29
            "    }",                                     # 30
            "}",                                         # 31
        )

        # A parameter's member, a local's, a member's, and one the class of
        # the name inherits. The same type, two levels and a member nobody
        # declares are not judged.
        self.assertEqual([22, 24, 25, 26], _script_lines(source))
        errors, _warnings = _script_findings(source)
        self.assertIn(
            "'FX_Take(': argument 0 (counted from 0), 'rec.m_Ref', is declared "
            "as Object",
            errors[0]["message"],
        )
        self.assertIn("Pass EntityAI.Cast(rec.m_Ref)", errors[0]["message"])

    def test_a_member_through_this_is_not_the_local_of_that_name(self):
        source = _lines(
            "class FX_L",                       # 1
            "{",                                # 2
            "    EntityAI m_Thing;",            # 3
            "",                                 # 4
            "    void FX_Take(EntityAI item)",  # 5
            "    {",                            # 6
            "    }",                            # 7
            "",                                 # 8
            "    void F()",                     # 9
            "    {",                            # 10
            "        Object m_Thing = null;",   # 11
            "        FX_Take(this.m_Thing);",   # 12
            "        FX_Take(m_Thing);",        # 13
            "    }",                            # 14
            "}",                                # 15
        )

        # this.m_Thing is the member, an EntityAI; m_Thing is the local.
        self.assertEqual([13], _script_lines(source))

    def test_the_first_class_that_declares_the_method_decides(self):
        external = [(
            "scripts/4_World/p.c",
            _lines(
                "class FX_B",
                "{",
                "    void H(EntityAI e)",
                "    {",
                "    }",
                "}",
                # a derived class that declares H again, with an Object
                "class FX_D : FX_B",
                "{",
                "    void H(Object e)",
                "    {",
                "    }",
                "}",
                # a proto in one body and a script method in another: neither
                # rule judges it
                "class FX_M",
                "{",
                "    proto native void H(EntityAI e);",
                "}",
                "modded class FX_M",
                "{",
                "    void H(EntityAI e)",
                "    {",
                "    }",
                "}",
                # two parameter lists in one class
                "class FX_Two",
                "{",
                "    void H(EntityAI e)",
                "    {",
                "    }",
                "    void H(EntityAI e, int n)",
                "    {",
                "    }",
                "}",
            ),
        )]
        source = _lines(
            "void F(FX_B b, FX_D d, FX_M m, FX_Two t, Object o)",  # 1
            "{",                                                  # 2
            "    b.H(o);",                                        # 3
            "    d.H(o);",                                        # 4
            "    m.H(o);",                                        # 5
            "    t.H(o);",                                        # 6
            "}",                                                  # 7
        )

        self.assertEqual([3], _script_lines(source, external))
        self.assertEqual([], _proto_lines(source, external, vanilla=SCRIPT / "vanilla"))
        # Without the vanilla tree Object and EntityAI are unknown.
        self.assertEqual([], _script_lines(source, external, vanilla=None))

    def test_a_method_with_another_parameter_list_up_the_chain_is_skipped(self):
        # The real-mod pass of 250d, in DayZ-Expansion: a derived class
        # declares the method again with a narrower parameter, the base keeps
        # the wider one, and the compiler takes the base's for a base-typed
        # argument. An override with the same parameter list is still judged.
        source = _lines(
            "class FX_ConfigBase",                          # 1
            "{",                                            # 2
            "    void FX_CopyConfig(FX_ConfigBase other)",  # 3
            "    {",                                        # 4
            "    }",                                        # 5
            "    void FX_Take(EntityAI item)",              # 6
            "    {",                                        # 7
            "    }",                                        # 8
            "}",                                            # 9
            "",                                             # 10
            "class FX_Config : FX_ConfigBase",              # 11
            "{",                                            # 12
            "    void FX_CopyConfig(FX_Config other)",      # 13
            "    {",                                        # 14
            "    }",                                        # 15
            "    override void FX_Take(EntityAI item)",     # 16
            "    {",                                        # 17
            "    }",                                        # 18
            "",                                             # 19
            "    void F(FX_ConfigBase old, Object o)",      # 20
            "    {",                                        # 21
            "        FX_CopyConfig(old);",                  # 22
            "        this.FX_CopyConfig(old);",             # 23
            "        FX_Take(o);",                          # 24
            "    }",                                        # 25
            "}",                                            # 26
        )

        self.assertEqual([24], _script_lines(source))
        # The message names the nearest declaration, the override the call
        # reaches from FX_Config.
        errors, _warnings = _script_findings(source)
        self.assertIn(
            "the script method FX_Config.FX_Take takes EntityAI there",
            errors[0]["message"],
        )

    def test_a_proto_call_goes_to_the_proto_rule_only(self):
        source = _lines(
            "void F(EntityAI s, Object o)",  # 1
            "{",                             # 2
            "    s.FX_Show(o);",             # 3
            "    s.FX_Hold(o);",             # 4
            "}",                             # 5
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "x.c"
            path.write_text(source, encoding="utf-8")
            _code, result = script_validator.run(
                [str(path), "--vanilla-root", str(SCRIPT / "vanilla")]
            )
        # FX_Show is a proto, FX_Hold a script method.
        self.assertEqual([3], [e["line"] for e in _errors_of(result, PROTO_RULE)])
        self.assertEqual([4], [e["line"] for e in _errors_of(result, SCRIPT_RULE)])
        self.assertEqual(
            [],
            [
                w for w in result["warnings"]
                if w["rule_id"] in (PROTO_RULE, SCRIPT_RULE)
            ],
        )

    def test_unjudged_shapes_are_skipped(self):
        take = ["    void FX_Take(EntityAI item)", "    {", "    }"]
        cases = [
            # an explicit cast, a name narrowed with Class.CastTo, and null
            _lines(
                "class FX_C", "{", *take,
                "    void F(Object o)", "    {",
                "        FX_Take(EntityAI.Cast(o));",
                "        EntityAI narrowed;",
                "        if (Class.CastTo(narrowed, o))",
                "            FX_Take(narrowed);",
                "        FX_Take(null);",
                "    }", "}",
            ),
            # the same type, and an up-cast where an Object is taken
            _lines(
                "class FX_C", "{", *take,
                "    void FX_Mark(Object target)", "    {", "    }",
                "    void F(EntityAI e)", "    {",
                "        FX_Take(e);",
                "        FX_Mark(e);",
                "    }", "}",
            ),
            # a type nobody declares, and an unrelated class
            _lines(
                "class FX_R", "{", "}",
                "class FX_C", "{", *take,
                "    void F(FX_Ghost g, FX_R r)", "    {",
                "        FX_Take(g);",
                "        FX_Take(r);",
                "    }", "}",
            ),
            # out and inout parameters, an array and a template parameter
            _lines(
                "class FX_C", "{",
                "    void FX_Fill(out EntityAI item)", "    {", "    }",
                "    void FX_Swap(inout EntityAI item)", "    {", "    }",
                "    void FX_Pair(EntityAI items[2])", "    {", "    }",
                "    void FX_All(array<EntityAI> items)", "    {", "    }",
                "    void F(Object o)", "    {",
                "        FX_Fill(o);",
                "        FX_Swap(o);",
                "        FX_Pair(o);",
                "        FX_All(o);",
                "    }", "}",
            ),
            # more arguments than parameters
            _lines(
                "class FX_C", "{", *take,
                "    void F(Object o)", "    {",
                "        FX_Take(o, o);",
                "    }", "}",
            ),
            # super, new, a call's result and an unknown receiver; the
            # method's own header is no call
            _lines(
                "class FX_B", "{", *take,
                "    void FX_B(EntityAI item)", "    {", "    }",
                "}",
                "class FX_C : FX_B", "{",
                "    override void FX_Take(EntityAI item)", "    {",
                "        Object o;",
                "        super.FX_Take(o);",
                "        FX_B made = new FX_B(o);",
                "        GetSelf().FX_Take(o);",
                "        g_Unknown.FX_Take(o);",
                "    }",
                "    FX_C GetSelf()", "    {", "        return this;", "    }",
                "}",
            ),
            # a global function, a method that has the name of a global
            # function, and a call with no receiver outside every class
            _lines(
                "void FX_Global(EntityAI item)", "{", "}",
                "void FX_Take(EntityAI item)", "{", "}",
                "class FX_C", "{", *take,
                "    void F(Object o)", "    {",
                "        FX_Global(o);",
                "        FX_Take(o);",
                "    }", "}",
                "void G(Object o)", "{",
                "    FX_Global(o);",
                "}",
            ),
            # the call under #if 0
            _lines(
                "class FX_C", "{", *take,
                "    void F(Object o)", "    {",
                "#if 0",
                "        FX_Take(o);",
                "#endif",
                "    }", "}",
            ),
            # calls on lines that never compile: FX_DEAD is defined in the
            # file, so the #ifndef branch is dead
            _lines(
                "#define FX_DEAD",
                "class FX_C", "{", *take,
                "    void F(Object o, FX_C other)", "    {",
                "#ifndef FX_DEAD",
                "        other.FX_Take(o);",
                "        int n = 0;",
                "        FX_Take(o);",
                "#endif",
                "    }", "}",
            ),
        ]
        for source in cases:
            self.assertEqual([], _script_lines(source), source)

    def test_a_call_right_after_a_directive_line_is_judged(self):
        # The word that ends a directive line is no receiver and no type
        # before the name: the call starts a statement.
        source = _lines(
            "class FX_C",                       # 1
            "{",                                # 2
            "    void FX_Take(EntityAI item)",  # 3
            "    {",                            # 4
            "    }",                            # 5
            "",                                 # 6
            "    void F(Object o)",             # 7
            "    {",                            # 8
            "#ifdef FX_SERVER",                 # 9
            "        FX_Take(o);",              # 10
            "#endif",                           # 11
            "        FX_Take(o);",              # 12
            "    }",                            # 13
            "}",                                # 14
        )

        self.assertEqual([10, 12], _script_lines(source))


CONCAT = FIXTURES / "concat_result_overwritten"
CONCAT_RULE = "ES-CONCAT-RESULT-OVERWRITTEN"


def _concat_findings(source, external=(), vanilla=None, path="scripts/4_World/x.c"):
    from detectors.es_concat_result_overwritten import (
        check_es_concat_result_overwritten,
    )
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    return check_es_concat_result_overwritten(
        [(path, strip(source))],
        [(rel_path, strip(text)) for rel_path, text in external],
        vanilla,
    )


def _concat_lines(source, external=(), vanilla=None):
    """(line, severity) of every finding, in order."""
    errors, warnings = _concat_findings(source, external, vanilla)
    return sorted((f["line"], f["severity"]) for f in errors + warnings)


class TestConcatResultOverwritten(unittest.TestCase):
    """ES-CONCAT-RESULT-OVERWRITTEN: `F(a) + G(b)` where G calls F again inside.

    DayZDiag 1.30.164484, 2026-12-22, static script functions that return a
    string, One(t) giving "[t]": One(a) + SameInside(b), which returns
    One(b) + One(z), gave [b][b][z], and One(a) + SplitInside(b), which keeps
    both in variables first, gave [z][b][z]. One(a) + One(b), a second
    function that never calls One, and either text kept in a variable before
    the sum came out right. Nothing was reported in any of them.
    """

    MEASURED = (
        "(DayZDiag 1.30.164484: One(a) + SameInside(b), which returns One(b) + "
        "One(z), gave [b][b][z] where [a][b][z] was due)"
    )

    def _run(self, folder, *options):
        """The exit code, and the rule's (file, line, severity) in the report."""
        exit_code, result = script_validator.run([str(folder), *options])
        assert_standard_findings(self, result)
        found = [
            (pathlib.PurePath(f["file"]).name, f["line"], f["severity"], where)
            for where in ("errors", "warnings")
            for f in result[where] if f["rule_id"] == CONCAT_RULE
        ]
        return exit_code, found, result

    def test_the_measured_bad_sums_fail(self):
        exit_code, found, result = self._run(CONCAT / "bad")

        self.assertEqual(1, exit_code)
        self.assertEqual(
            [
                ("fx_event_log.c", 17, "FAIL", "errors"),
                ("fx_text.c", 26, "FAIL", "errors"),
                ("fx_text.c", 28, "FAIL", "errors"),
            ],
            sorted(found),
        )
        messages = {
            (pathlib.PurePath(e["file"]).name, e["line"]): e["message"]
            for e in _errors_of(result, CONCAT_RULE)
        }
        first = messages["fx_text.c", 26]
        self.assertTrue(first.startswith("[FAIL] "), first)
        self.assertIn(
            "line 26: 'One(...) + SameInside(...)': FX_Text.SameInside calls "
            "FX_Text.One again inside. The text of the first One(...) is then lost",
            first,
        )
        self.assertIn(self.MEASURED, first)
        self.assertIn("'string tail = SameInside(...);'", first)
        self.assertIn("'One(...) + tail'", first)
        self.assertNotIn("not measured", first)
        self.assertIn(
            "line 17: 'TextField(...) + GroupFields(...)': "
            "FX_EventLog.GroupFields calls FX_EventLog.TextField again inside",
            messages["fx_event_log.c", 17],
        )

    def test_the_measured_good_sums_pass(self):
        exit_code, found, result = self._run(CONCAT / "ok")

        self.assertEqual([], found)
        self.assertEqual((0, "PASS"), (exit_code, result["status"]))

    def test_the_sum_is_judged_wherever_it_stands(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    static string F(string t) { return t; }",            # 3
            "    static string G(string t) { return F(t) + t; }",     # 4
            "    static void Take(string t, string u) { }",           # 5
            "",                                                       # 6
            "    static string Run(string s, map<string, int> m)",    # 7
            "    {",                                                  # 8
            "        string v = F(\"a\") + G(\"b\");",                # 9
            "        s += F(\"a\") + G(\"b\");",                      # 10
            "        Take(F(\"a\") + G(\"b\"), s);",                  # 11
            "        Take(s, F(\"a\") + G(\"b\"));",                  # 12
            "        s = s + (F(\"a\") + G(\"b\"));",                 # 13
            "        s = F(\"a\") + G(\"b\") + \"x\" + s;",           # 14
            "        if (s == \"x\" && F(\"a\") + G(\"b\") == s)",    # 15
            "            m[F(\"a\") + G(\"b\")] = 1;",                # 16
            "        s = F(\"a\") // the first text",                 # 17
            "            + G(\"b\");",                                # 18
            "        array<string> l = {F(\"a\") + G(\"b\")};",       # 19
            "        bool c = s == \"x\" || F(\"a\") + G(\"b\") == s;",  # 20
            "        l[0] = F(\"a\") + G(\"b\");",                    # 21
            "        c = s == F(\"a\") + G(\"b\");",                  # 22
            "        return F(\"a\")+G(\"b\");",                      # 23
            "        s =",                                            # 24
            "            F(\"a\") + G(\"b\") ;",                      # 25
            "    }",                                                  # 26
            "}",                                                      # 27
        )

        # Only the whole value of an assignment is measured.

        self.assertEqual(
            [
                (n, "FAIL" if n in (9, 17, 21, 25) else "WARN")
                for n in (9, 10, 11, 12, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23, 25)
            ],
            _concat_lines(source),
        )

    def test_a_sum_in_a_method_that_returns_a_template_is_judged(self):
        # shared/method_recognition.py reads no such method; the class around
        # the call is all that a call without a receiver needs.
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    static string F(string t) { return t; }",            # 3
            "    static string G(string t) { return F(t); }",         # 4
            "    ref FX_C other;",                                    # 5
            "    array<string> Run(FX_D other)",                      # 6
            "    {",                                                  # 7
            "        array<string> l = new array<string>;",           # 8
            "        string s = F(\"a\") + G(\"b\");",                # 9
            "        s = F(\"a\") + other.G(\"b\");",                 # 10
            "        return l;",                                      # 11
            "    }",                                                  # 12
            "}",                                                      # 13
            "class FX_D",                                             # 14
            "{",                                                      # 15
            "    string G(string t) { return t; }",                   # 16
            "}",                                                      # 17
        )

        # `other` is the parameter there, not the member, and no parameter of
        # that method is read.
        self.assertEqual([(9, "FAIL")], _concat_lines(source))

    def test_only_two_calls_that_start_their_sum_are_judged(self):
        silent = [
            # Text or a value between the calls, or before the first one.
            "s = F(\"a\") + \"x\" + G(\"b\");",
            "s = F(\"a\") + v + G(\"b\");",
            "s = \"x\" + F(\"a\") + G(\"b\");",
            "s = v + F(\"a\") + G(\"b\");",
            "s = \"x\" + F(\"a\") + \"y\" + G(\"b\");",
            "s = F(\"a\") + F(\"b\") + G(\"c\");",
            # One of them is in an argument, in parentheses or not.
            "s = F(\"a\") + H(G(\"b\"));",
            "s = H(F(\"a\")) + G(\"b\");",
            "Take(F(\"a\"), G(\"b\"));",
            "s = (F(\"a\")) + G(\"b\");",
            "s = F(\"a\") + (G(\"b\"));",
            # What is added is not what the call returned.
            "s = F(\"a\") + G(\"b\").Substring(0, 1);",
            "s = F(\"a\").Substring(0, 1) + G(\"b\");",
            "s = F(\"a\") + G(\"b\")[0];",
            # The second text is not added after the first.
            "s = G(\"b\") + F(\"a\");",
            "s = F(\"a\"); s = s + G(\"b\");",
            "string t = G(\"b\"); s = F(\"a\") + t;",
            # No binary plus.
            "i = F(\"a\").Length(); i++; s = G(\"b\");",
        ]
        for statement in silent:
            source = _lines(
                "class FX_C",
                "{",
                "    static string F(string t) { return t; }",
                "    static string G(string t) { return F(t); }",
                "    static string H(string t) { return t; }",
                "    static void Take(string t, string u) { }",
                "    static void Run(string s, string v, int i)",
                "    {",
                "        " + statement,
                "    }",
                "}",
            )
            self.assertEqual([], _concat_lines(source), statement)

    def test_what_nobody_measured_warns(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    static string F(string t) { return t; }",            # 3
            "    static string Near(string t) { return F(t); }",      # 4
            "    static string Far(string t) { return Near(t); }",    # 5
            "    string I(string t) { return t; }",                   # 6
            "    string NearI(string t) { return I(t); }",            # 7
            "    string FarI(string t) { return NearI(t); }",         # 8
            "",                                                       # 9
            "    void Run()",                                         # 10
            "    {",                                                  # 11
            "        string s = F(\"a\") + Near(\"b\");",             # 12
            "        s = F(\"a\") + Far(\"b\");",                     # 13
            "        s = I(\"a\") + NearI(\"b\");",                   # 14
            "        s = I(\"a\") + FarI(\"b\");",                    # 15
            "        s = N() + NearN();",                             # 16
            "        Print(NI() + FarNI());",                         # 17
            "        Print(F(\"a\") + Near(\"b\"));",                 # 18
            "    }",                                                  # 19
            "    static string N( ) { return \"n\"; }",               # 20
            "    static string NearN() { return N(); }",              # 21
            "    string NI() { return \"n\"; }",                      # 22
            "    string NearNI() { return NI(); }",                   # 23
            "    string FarNI() { return NearNI(); }",                # 24
            "}",                                                      # 25
        )

        errors, warnings = _concat_findings(source)
        self.assertEqual([(12, "FAIL")], [(e["line"], e["severity"]) for e in errors])
        self.assertEqual(
            [(line, "WARN") for line in (13, 14, 15, 16, 17, 18)],
            [(w["line"], w["severity"]) for w in warnings],
        )
        for finding in errors + warnings:
            self.assertEqual(CONCAT_RULE, finding["rule_id"])
            self.assertEqual(CONCAT_RULE, finding["check"])
        messages = [w["message"] for w in warnings]
        far, instance, both = messages[:3]
        self.assertTrue(
            far.startswith("[WARN] scripts/4_World/x.c line 13: "), far
        )
        self.assertIn(
            "'F(...) + Far(...)': FX_C.Far reaches FX_C.F again inside, through "
            "FX_C.Near.",
            far,
        )
        self.assertIn(
            "'I(...) + NearI(...)': FX_C.NearI calls FX_C.I again inside.", instance
        )
        self.assertIn(
            "'I(...) + FarI(...)': FX_C.FarI reaches FX_C.I again inside, "
            "through FX_C.NearI.",
            both,
        )
        # Each one says what it was measured without.
        place = "a sum that is not the whole value of an assignment"
        static = "a function that is not static"
        bare = "a function without parameters"
        through = "a call through another function"
        for message, missing in zip(messages, (
            [through], [static], [static, through], [bare],
            [place, static, bare, through], [place],
        )):
            self.assertIn(
                "this is not measured: " + ", ".join(missing) + ". Keep the text",
                message,
            )
            self.assertIn(self.MEASURED, message)
            self.assertIn("(...) + tail'", message)
            self.assertNotIn("is then lost", message)
        # The validator counts the FAIL as an error and the rest as warnings,
        # and warnings alone exit 2.
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "x.c"
            path.write_text(source, encoding="utf-8")
            exit_code, found, _result = self._run(path)
            self.assertEqual(1, exit_code)
            self.assertEqual(
                [(12, "errors")] + [(n, "warnings") for n in (13, 14, 15, 16, 17, 18)],
                [(line, where) for _file, line, _severity, where in found],
            )
            path.write_text(
                source.replace("string s = F(\"a\") + Near(\"b\")", "string s"),
                encoding="utf-8",
            )
            exit_code, found, _result = self._run(path)
            self.assertEqual((2, 6), (exit_code, len(found)))

    def test_only_script_functions_that_return_a_string_are_judged(self):
        pairs = [
            ("static int F(string t) { return 1; }", "static string G(string t) { F(t); return t; }"),
            ("static vector F(string t) { return \"0 0 0\"; }", "static string G(string t) { F(t); return t; }"),
            ("static array<string> F(string t) { return null; }", "static string G(string t) { F(t); return t; }"),
            ("static string F(string t) { return t; }", "static int G(string t) { F(t); return 1; }"),
            ("static string F(string t) { return t; }", "static ref array<string> G(string t) { F(t); return null; }"),
            # Functions of the engine have no body to read, and no measurement.
            ("static proto string F(string t);", "static string G(string t) { return F(t); }"),
            ("static string F(string t) { return t; }", "static proto string G(string t);"),
        ]
        for first, second in pairs:
            source = _lines(
                "class FX_C", "{",
                "    " + first,
                "    " + second,
                "    static void Run(string s) { s = F(\"a\") + G(\"b\"); }",
                "}",
            )
            self.assertEqual([], _concat_lines(source), (first, second))
        # Attributes and modifiers around `string` change nothing.
        source = _lines(
            "class FX_C", "{",
            "    [Obsolete(\"no\")]",
            "    protected static",
            "        string F(string t) { return t; }",
            "    override protected string G(string t) { return F(t); }",
            "    void Run(string s) { s = F(\"a\") + G(\"b\"); }",
            "}",
        )
        self.assertEqual([(7, "FAIL")], _concat_lines(source))

    def test_each_receiver_is_resolved(self):
        source = _lines(
            "class FX_Base",                                          # 1
            "{",                                                      # 2
            "    static string F(string t) { return t; }",            # 3
            "    string G(string t) { return this.F(t); }",           # 4
            "}",                                                      # 5
            "",                                                       # 6
            "class FX_Child : FX_Base",                               # 7
            "{",                                                      # 8
            "    ref FX_Base m_Base;",                                # 9
            "    FX_Base Get() { return m_Base; }",                   # 10
            "",                                                       # 11
            "    void Run(FX_Base given, array<ref FX_Base> many)",   # 12
            "    {",                                                  # 13
            "        FX_Child local = this;",                         # 14
            "        string s = F(\"a\") + G(\"b\");",                # 15
            "        s = this.F(\"a\") + this.G(\"b\");",             # 16
            "        s = FX_Base.F(\"a\") + given.G(\"b\");",         # 17
            "        s = FX_Child.F(\"a\") + local . G(\"b\");",      # 18
            "        s = FX_Base . F(\"a\") + m_Base.G(\"b\");",      # 19
            "        s = F(\"a\") + unknown.G(\"b\");",               # 20
            "        s = F(\"a\") + Get().G(\"b\");",                 # 21
            "        s = F(\"a\") + local.m_Base.G(\"b\");",          # 22
            "        s = F(\"a\") + many[0].G(\"b\");",               # 23
            "        s = super.F(\"a\") + G(\"b\");",                 # 24
            "        s = F(\"a\") + super.G(\"b\");",                 # 25
            "        s = FX_Missing.F(\"a\") + G(\"b\");",            # 26
            "    }",                                                  # 27
            "}",                                                      # 28
            "",                                                       # 29
            "modded class FX_Child",                                  # 30
            "{",                                                      # 31
            "    void More(string s) { s = F(\"a\") + G(\"b\"); }",   # 32
            "}",                                                      # 33
        )

        # From line 20 to 26, what the receiver is is not known.
        self.assertEqual(
            [(line, "FAIL") for line in (15, 16, 17, 18, 19, 32)],
            _concat_lines(source),
        )
        errors, _warnings = _concat_findings(source)
        self.assertIn(
            "'FX_Base.F(...) + given.G(...)': FX_Base.G calls FX_Base.F again inside",
            errors[2]["message"],
        )

    def test_the_call_inside_is_resolved_too(self):
        # A function of the same name in another class is another function.
        source = _lines(
            "class FX_A",                                             # 1
            "{",                                                      # 2
            "    static string F(string t) { return t; }",            # 3
            "}",                                                      # 4
            "class FX_B",                                             # 5
            "{",                                                      # 6
            "    static string F(string t) { return t; }",            # 7
            "    static string G(string t) { return F(t); }",         # 8
            "    static string ViaA(string t) { return FX_A.F(t); }",  # 9
            "    static string New(string t)",                        # 10
            "    {",                                                  # 11
            "        F item = new F(t);",                             # 12
            "        return t;",                                      # 13
            "    }",                                                  # 14
            "}",                                                      # 15
            "class FX_D : FX_B",                                      # 16
            "{",                                                      # 17
            "    static override string F(string t) { return t; }",   # 18
            "    static string Up(string t) { return super.F(t); }",  # 19
            "}",                                                      # 20
            "class FX_User",                                          # 21
            "{",                                                      # 22
            "    void Run(string s)",                                 # 23
            "    {",                                                  # 24
            "        s = FX_A.F(\"a\") + FX_B.G(\"b\");",             # 25
            "        s = FX_B.F(\"a\") + FX_B.G(\"b\");",             # 26
            "        s = FX_A.F(\"a\") + FX_B.ViaA(\"b\");",          # 27
            "        s = FX_B.F(\"a\") + FX_B.ViaA(\"b\");",          # 28
            "        s = FX_B.F(\"a\") + FX_B.New(\"b\");",           # 29
            "        s = FX_D.F(\"a\") + FX_D.G(\"b\");",             # 30
            "        s = FX_D.F(\"a\") + FX_D.Up(\"b\");",            # 31
            "    }",                                                  # 32
            "}",                                                      # 33
        )

        self.assertEqual([(26, "FAIL"), (27, "FAIL")], _concat_lines(source))

    def test_a_function_that_may_be_another_one_is_skipped(self):
        run = "    void Run(string s) { s = F(\"a\") + G(\"b\"); }"
        f = "    static string F(string t) { return t; }"
        g = "    static string G(string t) { return F(t); }"
        control = _lines("class FX_C", "{", f, g, run, "}")
        self.assertEqual([(5, "FAIL")], _concat_lines(control))
        cases = {
            "two parameter lists": _lines(
                "class FX_C", "{", f, g,
                "    static string F(string t, int n) { return t; }", run, "}",
            ),
            "another parameter list up the chain": _lines(
                "class FX_P", "{",
                "    static string F(int n) { return \"\"; }", "}",
                "class FX_C : FX_P", "{", f, g, run, "}",
            ),
            "also a global function": control + _lines(
                "string F(string t) { return t; }"
            ),
            "a global function": _lines(
                "string F(string t) { return t; }",
                "string G(string t) { return F(t); }",
                "class FX_C", "{", run, "}",
            ),
            "a sum in a global function": _lines(
                "class FX_C", "{", f, g, "}",
                "void Run(string s) { s = F(\"a\") + G(\"b\"); }",
            ),
            "a parent nobody declares": _lines(
                "class FX_C : FX_Missing", "{", g, run, "}",
            ),
            "a chain that comes back": _lines(
                "class FX_C : FX_P", "{", g, run, "}",
                "class FX_P : FX_C", "{", "}",
            ),
            "a class whose braces never close": _lines(
                "class FX_C", "{", f, g, run, "    void Open() {", "}",
            ),
            "another body whose braces never close": control + _lines(
                "modded class FX_C", "{", "    void Open() {", "}",
            ),
        }
        for name, source in cases.items():
            self.assertEqual([], _concat_lines(source), name)
        # The global function of another root counts as well.
        self.assertEqual(
            [],
            _concat_lines(
                control,
                external=[("scripts/3_Game/g.c", "string G(string t) { return t; }\n")],
            ),
        )

    def test_a_class_above_that_cannot_be_followed_changes_nothing(self):
        # DayZ declares Man more than once, so no chain through it resolves,
        # and every mod of PlayerBase is below it.
        source = _lines(
            "class FX_Top {}",                                        # 1
            "class FX_Other {}",                                      # 2
            "class FX_Man : FX_Top {}",                               # 3
            "class FX_Man : FX_Other {}",                             # 4
            "class FX_Player : FX_Man",                               # 5
            "{",                                                      # 6
            "    static string F(string t) { return t; }",            # 7
            "}",                                                      # 8
            "modded class FX_Player",                                 # 9
            "{",                                                      # 10
            "    string G(string t) { return F(t); }",                # 11
            "    void Run(string s) { s = F(\"a\") + G(\"b\"); }",    # 12
            "}",                                                      # 13
        )

        self.assertEqual([(12, "FAIL")], _concat_lines(source))

    def test_every_body_of_a_function_has_to_call(self):
        # The last modded body is the one that runs, and it may not call F.
        def source(body):
            return _lines(
                "class FX_C",                                         # 1
                "{",                                                  # 2
                "    static string F(string t) { return t; }",        # 3
                "    string G(string t) { return F(t); }",            # 4
                "}",                                                  # 5
                "modded class FX_C",                                  # 6
                "{",                                                  # 7
                "    override string G(string t) { %s }" % body,      # 8
                "    void Run(string s) { s = F(\"a\") + G(\"b\"); }",  # 9
                "}",                                                  # 10
            )

        self.assertEqual([], _concat_lines(source("return t;")))
        self.assertEqual(
            [(9, "FAIL")], _concat_lines(source("return super.G(t) + F(\"z\");"))
        )

    def test_functions_that_call_each_other_end(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    static string F(string t)",                          # 3
            "    {",                                                  # 4
            "        if (t == \"\")",                                 # 5
            "            return F(\"x\");",                           # 6
            "        return t;",                                      # 7
            "    }",                                                  # 8
            "    static string Ping(string t) { return Pong(t); }",   # 9
            "    static string Pong(string t) { return Ping(t); }",   # 10
            "    static string Loop(string t) { return Back(t); }",   # 11
            "    static string Back(string t) { return Loop(t) + F(t); }",  # 12
            "    void Run(string s)",                                 # 13
            "    {",                                                  # 14
            "        s = F(\"a\") + F(\"b\");",                       # 15
            "        s = F(\"a\") + Ping(\"b\");",                    # 16
            "        s = F(\"a\") + Loop(\"b\");",                    # 17
            "    }",                                                  # 18
            "}",                                                      # 19
        )

        # A function that calls itself, added twice, is not measured either.
        self.assertEqual([(17, "WARN")], _concat_lines(source))

    def test_only_lines_that_compile_together_are_judged(self):
        def source(inside, around):
            return _lines(
                "class FX_C",                                         # 1
                "{",                                                  # 2
                "    static string F(string t) { return t; }",        # 3
                "    static string G(string t)",                      # 4
                "    {",                                              # 5
                inside,                                               # 6
                "        t = F(t);",                                  # 7
                "#endif",                                             # 8
                "        return t;",                                  # 9
                "    }",                                              # 10
                "    static void Run(string s)",                      # 11
                "    {",                                              # 12
                around,                                               # 13
                "        s = F(\"a\") + G(\"b\");",                   # 14
                "#endif",                                             # 15
                "    }",                                              # 16
                "}",                                                  # 17
            )

        self.assertEqual([], _concat_lines(source("#if 0", "#ifdef FX_X")))
        self.assertEqual([], _concat_lines(source("#ifdef FX_X", "#if 0")))
        self.assertEqual([], _concat_lines(source("#ifdef FX_X", "#ifndef FX_X")))
        self.assertEqual([], _concat_lines(source("#ifndef FX_X", "#ifdef FX_X")))
        for inside, around in (
            ("#ifdef FX_X", "#ifdef FX_X"), ("#ifdef FX_X", "#ifdef FX_Y"),
        ):
            self.assertEqual(
                [(14, "FAIL")], _concat_lines(source(inside, around)), (inside, around)
            )

    def test_only_declarations_that_compile_with_the_sum_count(self):
        run = "    void %s(string s) { s = F(\"a\") + G(\"b\"); }"
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "#if 0",                                                  # 3
            "    static string F(int n) { return \"\"; }",            # 4
            "#endif",                                                 # 5
            "    static string F(string t) { return t; }",            # 6
            "#ifdef FX_X",                                            # 7
            "    static string G(string t) { return F(t); }",         # 8
            run % "One",                                              # 9
            "#else",                                                  # 10
            "    static string G(string t) { return t; }",            # 11
            run % "Two",                                              # 12
            "#endif",                                                 # 13
            run % "Both",                                             # 14
            "}",                                                      # 15
        )

        # Outside the block either G may be the one that runs.
        self.assertEqual([(9, "FAIL")], _concat_lines(source))

    def test_a_directive_beside_the_plus_leaves_the_sum_unread(self):
        head = (
            "class FX_C", "{",
            "    static string F(string t) { return t; }",
            "    static string G(string t) { return F(t); }",
            "    static void Run(string s)", "    {",
        )
        for lines in (
            ("        s = F(\"a\") +", "#ifdef FX_X", "            G(\"b\");",
             "#else", "            s;", "#endif"),
            ("        s = F(\"a\")", "#ifdef FX_X", "            + G(\"b\")",
             "#endif", "            ;"),
            ("        s = s +", "#ifdef FX_X", "            F(\"a\") + G(\"b\");",
             "#else", "            s;", "#endif"),
        ):
            source = _lines(*head, *lines, "    }", "}")
            self.assertEqual([], _concat_lines(source), lines)

    def test_functions_of_the_other_trees_are_read(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    static string G(string t) { return FX_Names.Of(t); }",  # 3
            "    static void Run(FX_Names names, string s)",          # 4
            "    {",                                                  # 5
            "        s = FX_Names.Of(\"a\") + names.Dump();",         # 6
            "        s = FX_Names.Of(\"a\") + G(\"b\");",             # 7
            "        s = FX_Names.Native(\"a\") + G(\"b\");",         # 8
            "    }",                                                  # 9
            "}",                                                      # 10
        )
        vanilla = CONCAT / "vanilla"
        names = (vanilla / "1_core" / "fx_core.c").read_text(encoding="utf-8")

        expected = [(6, "FAIL"), (7, "FAIL")]
        self.assertEqual(expected, _concat_lines(source, vanilla=vanilla))
        self.assertEqual(
            expected,
            _concat_lines(source, external=[("scripts/3_Game/names.c", names)]),
        )
        self.assertEqual([], _concat_lines(source))
        # The name of a global function of the vanilla tree, without a receiver.
        taken = _lines(
            "class FX_C", "{",
            "    static string FX_Global(string t) { return t; }",
            "    static string G(string t) { return FX_C.FX_Global(t); }",
            "    void Run(string s) { s = FX_Global(\"a\") + G(\"b\"); }",
            "}",
        )
        self.assertEqual([(5, "FAIL")], _concat_lines(taken))
        self.assertEqual([], _concat_lines(taken, vanilla=vanilla))
        # A bad sum of another tree is not the addon's.
        self.assertEqual(
            [],
            _concat_lines(
                "class FX_E {}\n", external=[("scripts/3_Game/c.c", names + source)]
            ),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "scripts" / "4_World" / "x.c"
            path.parent.mkdir(parents=True)
            path.write_text(source, encoding="utf-8")
            _code, found, _result = self._run(
                pathlib.Path(temp_dir), "--vanilla-root", str(vanilla)
            )
        self.assertEqual([6, 7], [line for _file, line, _s, _w in found])


METHOD_CALL = FIXTURES / "method_call_builds_class"
METHOD_CALL_RULE = "ES-METHOD-CALL-BUILDS-CLASS"


def _method_call_findings(
    source, external=(), vanilla=None, path="scripts/4_World/x.c"
):
    """source: the text of one addon file, or {rel_path: text} for several."""
    from detectors.es_method_call_builds_class import (
        check_es_method_call_builds_class,
    )
    from stripper import strip_enforce_comments_and_strings

    def strip(text):
        return strip_enforce_comments_and_strings(text, "x.c")[0]

    files = {path: source} if isinstance(source, str) else source
    return check_es_method_call_builds_class(
        [(rel_path, strip(text)) for rel_path, text in files.items()],
        [(rel_path, strip(text)) for rel_path, text in external],
        vanilla,
        {rel_path: text for rel_path, text in files.items()},
    )


def _method_call_lines(source, external=(), vanilla=None, path="scripts/4_World/x.c"):
    """(line, severity) of every finding, in order."""
    errors, warnings = _method_call_findings(source, external, vanilla, path)
    return sorted((f["line"], f["severity"]) for f in errors + warnings)


class TestMethodCallBuildsClass(unittest.TestCase):
    """ES-METHOD-CALL-BUILDS-CLASS: a method named like a class, called with
    no receiver.

    DayZDiag 1.30.164484, 2026-12-23, a helicopter project: a class declared
    `protected void Step(float dt)` and called it from another method as a
    whole statement, `Step(dt);`. It compiled with no error or warning, the
    method never ran, and the script log said `Leaked 'Step' script instance
    (6990x)!` when the client closed.
    """

    VANILLA = METHOD_CALL / "vanilla"

    def _run(self, folder, *options):
        """The exit code, and the rule's (file, line, severity) in the report."""
        exit_code, result = script_validator.run([str(folder), *options])
        assert_standard_findings(self, result)
        found = [
            (pathlib.PurePath(f["file"]).name, f["line"], f["severity"], where)
            for where in ("errors", "warnings")
            for f in result[where] if f["rule_id"] == METHOD_CALL_RULE
        ]
        return exit_code, found, result

    def test_the_measured_shape_fails(self):
        exit_code, found, result = self._run(
            METHOD_CALL / "bad", "--vanilla-root", str(self.VANILLA)
        )

        self.assertEqual(1, exit_code)
        self.assertEqual(
            [("fx_autopilot.c", 15, "FAIL", "errors")], sorted(found)
        )
        message = _errors_of(result, METHOD_CALL_RULE)[0]["message"]
        self.assertTrue(message.startswith("[FAIL] "), message)
        self.assertIn("line 15: 'FX_Step(...)'", message)
        self.assertIn(
            "FX_Autopilot declares the script method FX_Autopilot.FX_Step",
            message,
        )
        self.assertIn(
            "FX_Step is also a class (2_gamelib/fx_testingframework.c:", message
        )
        self.assertIn("builds an object of class FX_Step", message)
        self.assertIn("the method never runs", message)
        self.assertIn("Leaked 'FX_Step' script instance", message)
        self.assertIn("DayZDiag 1.30.164484, 2026-12-23", message)
        self.assertIn("Rename the method", message)
        # Without a vanilla tree the class of the game is not known.
        exit_code, found, result = self._run(METHOD_CALL / "bad")
        self.assertEqual([], found)
        self.assertEqual((0, "PASS"), (exit_code, result["status"]))

    def test_the_calls_that_are_not_judged_pass(self):
        exit_code, found, result = self._run(
            METHOD_CALL / "ok", "--vanilla-root", str(self.VANILLA)
        )

        self.assertEqual([], found)
        self.assertEqual((0, "PASS"), (exit_code, result["status"]))

    def test_the_call_must_be_a_statement_of_its_own(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    protected void FX_Step(float dt) { }",               # 3
            "    protected int FX_Pair(float dt) { return 0; }",      # 4
            "    static void Take(int n) { }",                        # 5
            "    void A(float dt, bool b, int i)",                    # 6
            "    {",                                                  # 7
            "        FX_Step(dt);",                                   # 8
            "        i = 1;",                                         # 9
            "        FX_Step(dt);",                                   # 10
            "        if (b) FX_Step(dt);",                            # 11
            "        if (b)",                                         # 12
            "            FX_Step(dt);",                               # 13
            "        else",                                           # 14
            "            FX_Step(dt);",                               # 15
            "        while (b)",                                      # 16
            "            FX_Step(dt);",                               # 17
            "        {",                                              # 18
            "            FX_Step(dt);",                               # 19
            "        }",                                              # 20
            "        i = FX_Pair(dt);",                               # 21
            "        i = 1 + FX_Pair(dt);",                           # 22
            "        Take(FX_Pair(dt));",                             # 23
            "        i = (FX_Pair(dt));",                             # 24
            "        if (FX_Pair(dt) > 0)",                           # 25
            "            i = 2;",                                     # 26
            "        i = b ? FX_Pair(dt) : 0;",                       # 27
            "    }",                                                  # 28
            "    int B(float dt)",                                    # 29
            "    {",                                                  # 30
            "        return FX_Pair(dt);",                            # 31
            "    }",                                                  # 32
            "}",                                                      # 33
        )

        # The call is a statement of its own: it stands alone, after another
        # statement or as the body of an `if`, an `else` or a `while`.
        self.assertEqual(
            [(8, "FAIL"), (10, "FAIL"), (11, "FAIL"), (13, "FAIL"),
             (15, "FAIL"), (17, "FAIL"), (19, "FAIL")]
            + [(n, "WARN") for n in (21, 22, 23, 24, 25, 27, 31)],
            _method_call_lines(source, vanilla=self.VANILLA),
        )
        errors, warnings = _method_call_findings(source, vanilla=self.VANILLA)
        for finding in errors + warnings:
            self.assertEqual(METHOD_CALL_RULE, finding["rule_id"])
            self.assertEqual(METHOD_CALL_RULE, finding["check"])
        self.assertNotIn("not measured", errors[0]["message"])
        for finding in warnings:
            self.assertIn(
                "This one is not measured: the value of the call is used.",
                finding["message"],
            )
        # The validator counts the FAILs as errors and the rest as warnings,
        # and warnings alone exit 2.
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "scripts" / "4_World" / "x.c"
            path.parent.mkdir(parents=True)
            path.write_text(source, encoding="utf-8")
            exit_code, found, _result = self._run(
                pathlib.Path(temp_dir), "--vanilla-root", str(self.VANILLA)
            )
            self.assertEqual(1, exit_code)
            self.assertEqual(
                [8, 10, 11, 13, 15, 17, 19],
                [line for _file, line, severity, _where in found
                 if severity == "FAIL"],
            )
            self.assertEqual(7, len([1 for f in found if f[2] == "WARN"]))
            only_warnings = _lines(
                "class FX_C",
                "{",
                "    protected int FX_Pair(float dt) { return 0; }",
                "    void A(float dt, int i)",
                "    {",
                "        i = FX_Pair(dt);",
                "    }",
                "    int B(float dt) { return FX_Pair(dt); }",
                "}",
            )
            path.write_text(only_warnings, encoding="utf-8")
            exit_code, found, _result = self._run(
                pathlib.Path(temp_dir), "--vanilla-root", str(self.VANILLA)
            )
            self.assertEqual((2, 2), (exit_code, len(found)))

    def test_what_nobody_measured_warns(self):
        source = _lines(
            "class FX_Value",                                         # 1
            "{",                                                      # 2
            "    int FX_Pair(float dt) { return 0; }",                # 3
            "    void Run(float dt)",                                 # 4
            "    {",                                                  # 5
            "        int n = FX_Pair(dt);",                           # 6
            "        Print(n);",                                      # 7
            "    }",                                                  # 8
            "}",                                                      # 9
            "class FX_Base",                                          # 10
            "{",                                                      # 11
            "    int FX_Step(float dt) { return 0; }",                # 12
            "}",                                                      # 13
            "class FX_Child : FX_Base",                               # 14
            "{",                                                      # 15
            "    void Run(float dt)",                                 # 16
            "    {",                                                  # 17
            "        FX_Step(dt);",                                   # 18
            "    }",                                                  # 19
            "}",                                                      # 20
            "class FX_Empty",                                         # 21
            "{",                                                      # 22
            "    void FX_Step() { }",                                 # 23
            "    void Run()",                                         # 24
            "    {",                                                  # 25
            "        FX_Step();",                                     # 26
            "    }",                                                  # 27
            "}",                                                      # 28
            "class FX_Many",                                          # 29
            "{",                                                      # 30
            "    void FX_Step(float dt, int n) { }",                  # 31
            "    void FX_Bare(int n) { }",                            # 32
            "    void Run(float dt, int n)",                          # 33
            "    {",                                                  # 34
            "        FX_Step(dt, n);",                                # 35
            "        FX_Bare(n);",                                    # 36
            "    }",                                                  # 37
            "}",                                                      # 38
            "class FX_Both : FX_Base",                                # 39
            "{",                                                      # 40
            "    void Run(float dt)",                                 # 41
            "    {",                                                  # 42
            "        int n = FX_Step(dt);",                           # 43
            "        Print(n);",                                      # 44
            "    }",                                                  # 45
            "}",                                                      # 46
        )

        errors, warnings = _method_call_findings(source, vanilla=self.VANILLA)
        self.assertEqual([], errors)
        self.assertEqual(
            [6, 18, 26, 35, 36, 43], [w["line"] for w in warnings]
        )
        messages = {w["line"]: w["message"] for w in warnings}
        for line, message in messages.items():
            self.assertTrue(message.startswith("[WARN] "), message)
            self.assertIn("line %d: " % line, message)
            self.assertIn("Rename the method", message)
            self.assertNotIn("[FAIL]", message)
        used = "This one is not measured: the value of the call is used."
        inherited = "This one is not measured: the method is inherited."
        self.assertIn(used, messages[6])
        self.assertNotIn("inherited", messages[6])
        self.assertIn(inherited, messages[18])
        self.assertNotIn("value of the call", messages[18])
        self.assertIn(
            "This one is not measured: the method takes no parameters.",
            messages[26],
        )
        self.assertIn(
            "This one is not measured: the class FX_Step has no constructor "
            "that takes 2 arguments: for a class of the game the build can "
            "stop with \"Too many parameters for 'FX_Step' method\".",
            messages[35],
        )
        self.assertIn(
            "the class FX_Bare has no constructor that takes 1 argument: for "
            "a class of the game the build can stop with \"Too many "
            "parameters for 'FX_Bare' method\".",
            messages[36],
        )
        self.assertIn(
            "This one is not measured: the value of the call is used, the "
            "method is inherited.",
            messages[43],
        )
        # The method with its class, the class of the game with its file.
        self.assertIn(
            "line 18: 'FX_Step(...)': FX_Base.FX_Step is a script method and "
            "FX_Step is also a class (2_gamelib/fx_testingframework.c:27)",
            messages[18],
        )
        self.assertIn(
            "it may build an object of class FX_Step and FX_Base.FX_Step "
            "may never run",
            messages[18],
        )

    def test_the_constructor_must_take_that_many_arguments(self):
        def lines_of(method, call):
            return _method_call_lines(
                _lines(
                    "class FX_C",
                    "{",
                    "    " + method,
                    "    void Run(float dt, int n, int k) { " + call + " }",
                    "}",
                ),
                vanilla=self.VANILLA,
            )

        # The constructor of FX_Step takes one parameter with a default, and
        # that of FX_Pair two, the second with a default.
        for method, call, severity in (
            ("void FX_Step(float dt) { }", "FX_Step(dt);", "FAIL"),
            ("void FX_Step(float dt) { }", "FX_Step();", "FAIL"),
            ("void FX_Pair(float dt) { }", "FX_Pair(dt);", "FAIL"),
            ("void FX_Pair(float dt, int n) { }", "FX_Pair(dt, n);", "FAIL"),
            ("void FX_Pair(float dt, int n, int k) { }", "FX_Pair(dt, n, k);", "WARN"),
            ("void FX_Bare(float dt) { }", "FX_Bare(dt);", "WARN"),
            ("void FX_Step() { }", "FX_Step();", "WARN"),
        ):
            self.assertEqual(
                [(4, severity)], lines_of(method, call), (method, call)
            )

    def test_only_calls_without_a_receiver_are_judged(self):
        def source(statement):
            return _lines(
                "class FX_Other",                                     # 1
                "{",                                                  # 2
                "    void FX_Step(float dt) { }",                     # 3
                "}",                                                  # 4
                "class FX_Caller",                                    # 5
                "{",                                                  # 6
                "    FX_Other other;",                                # 7
                "    void FX_Step(float dt) { }",                     # 8
                "    void Run(float dt)",                             # 9
                "    {",                                              # 10
                "        " + statement,                               # 11
                "    }",                                              # 12
                "}",                                                  # 13
            )

        for statement in (
            "this.FX_Step(dt);",
            "FX_Step.FX_Step(dt);",
            "other.FX_Step(dt);",
            "new FX_Step(dt);",
            "thread FX_Step(dt);",
        ):
            self.assertEqual(
                [],
                _method_call_lines(source(statement), vanilla=self.VANILLA),
                statement,
            )
        # The control: in that same class a bare call is judged.
        self.assertEqual(
            [(11, "FAIL")],
            _method_call_lines(source("FX_Step(dt);"), vanilla=self.VANILLA),
        )
        source = _lines(
            "class FX_Base", "{",
            "    void FX_Step(float dt) { }",
            "}",
            "class FX_Child : FX_Base", "{",
            "    void Run(float dt)",
            "    {",
            "        super.FX_Step(dt);",
            "    }",
            "}",
        )
        self.assertEqual([], _method_call_lines(source, vanilla=self.VANILLA))

    def test_a_method_the_class_does_not_have_is_not_judged(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    void Run(float dt)",                                 # 3
            "    {",                                                  # 4
            "        FX_Step(dt);",                                   # 5
            "    }",                                                  # 6
            "}",                                                      # 7
        )
        self.assertEqual([], _method_call_lines(source, vanilla=self.VANILLA))

    def test_a_name_that_is_also_a_global_function_is_not_judged(self):
        source = _lines(
            "void FX_Step(float dt) { }",                             # 1
            "class FX_C",                                             # 2
            "{",                                                      # 3
            "    void FX_Step(float dt) { }",                         # 4
            "    void Run(float dt)",                                 # 5
            "    {",                                                  # 6
            "        FX_Step(dt);",                                   # 7
            "    }",                                                  # 8
            "}",                                                      # 9
        )
        self.assertEqual([], _method_call_lines(source, vanilla=self.VANILLA))
        # The global function of another tree counts as well.
        self.assertEqual(
            [],
            _method_call_lines(
                _lines(
                    "class FX_C", "{" ,
                    "    void FX_Step(float dt) { }",
                    "    void Run(float dt) { FX_Step(dt); }",
                    "}",
                ),
                external=[(
                    "scripts/3_Game/fx_global.c", "void FX_Step(float dt) { }\n"
                )],
                vanilla=self.VANILLA,
            ),
        )

    def test_an_attribute_is_not_a_call(self):
        for lines in (
            ("    [FX_Step(EFX_Stage.Setup)]", "    void Run() { }"),
            ("    [FX_Step(EFX_Stage.Setup)] void Run() { }",),
        ):
            source = _lines(
                "class FX_C",                                         # 1
                "{",                                                  # 2
                "    void FX_Step(float dt) { }",                     # 3
                *lines,                                               # 4
                "}",                                                  # 5
            )
            self.assertEqual(
                [], _method_call_lines(source, vanilla=self.VANILLA), lines
            )
        # An index is no attribute: the value of the call is used there.
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    int FX_Pair(float dt) { return 0; }",                # 3
            "    array<int> m_Values;",                               # 4
            "    void Run(float dt)",                                 # 5
            "    {",                                                  # 6
            "        int n = m_Values[FX_Pair(dt)];",                 # 7
            "        Print(n);",                                      # 8
            "    }",                                                  # 9
            "}",                                                      # 10
        )
        self.assertEqual(
            [(7, "WARN")], _method_call_lines(source, vanilla=self.VANILLA)
        )

    def test_the_class_comes_from_the_addon_an_external_root_or_vanilla(self):
        vanilla = self.VANILLA
        # From the vanilla tree.
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    void FX_Step(float dt) { }",                         # 3
            "    void Run(float dt)",                                 # 4
            "    {",                                                  # 5
            "        FX_Step(dt);",                                   # 6
            "    }",                                                  # 7
            "}",                                                      # 8
        )
        self.assertEqual([(6, "FAIL")], _method_call_lines(source, vanilla=vanilla))
        self.assertEqual([], _method_call_lines(source))
        # From the addon.
        own = _lines(
            "class FX_Step",                                          # 1
            "{",                                                      # 2
            "    void FX_Step(float dt) { }",                         # 3
            "}",                                                      # 4
        ) + source
        errors, _warnings = _method_call_findings(own)
        self.assertEqual([(10, "FAIL")], [(e["line"], e["severity"]) for e in errors])
        self.assertIn(
            "FX_Step is also a class (scripts/4_World/x.c:1)", errors[0]["message"]
        )
        # From an --external-scripts root.
        external = [("scripts/3_Game/fx_step.c", _lines(
            "class FX_Step", "{", "    void FX_Step(float dt) { }", "}"
        ))]
        errors, _warnings = _method_call_findings(
            source, external=external, path="scripts/4_World/x.c"
        )
        self.assertEqual([(6, "FAIL")], [(e["line"], e["severity"]) for e in errors])
        self.assertIn(
            "FX_Step is also a class (scripts/3_Game/fx_step.c:1)",
            errors[0]["message"],
        )
        # A file of the addon in no module sees the classes of 1_Core only.
        external = [("scripts/1_Core/fx_step.c", _lines(
            "class FX_Step", "{", "    void FX_Step(float dt) { }", "}"
        ))]
        self.assertEqual(
            [(6, "FAIL")],
            _method_call_lines(source, external=external, path="scripts/x.c"),
        )
        external = [("scripts/3_Game/fx_step.c", _lines(
            "class FX_Step", "{", "    void FX_Step(float dt) { }", "}"
        ))]
        self.assertEqual(
            [],
            _method_call_lines(source, external=external, path="scripts/x.c"),
        )

    def test_a_class_of_a_later_module_is_not_judged(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    void FX_LateClass(int n) { }",                       # 3
            "    void Run(int n)",                                    # 4
            "    {",                                                  # 5
            "        FX_LateClass(n);",                               # 6
            "    }",                                                  # 7
            "}",                                                      # 8
        )
        self.assertEqual([], _method_call_lines(source, vanilla=self.VANILLA))
        self.assertEqual(
            [(6, "FAIL")],
            _method_call_lines(
                source, vanilla=self.VANILLA, path="scripts/5_Mission/x.c"
            ),
        )

    def test_a_class_on_a_line_that_never_compiles_is_not_judged(self):
        calling = _lines(
            "class FX_C",
            "{",
            "    void FX_Step(float dt) { }",
            "    void Run(float dt) { FX_Step(dt); }",
            "}",
        )
        dead = _lines(
            "#if 0",
            "class FX_Step { void FX_Step(float dt) { } }",
            "#endif",
        )
        self.assertEqual([], _method_call_lines(dead + calling))
        # Two branches of one block never compile together.
        apart = _lines(
            "#ifdef FX_X",
            "class FX_Step { void FX_Step(float dt) { } }",
            "#else",
            "class FX_C",
            "{",
            "    void FX_Step(float dt) { }",
            "    void Run(float dt) { FX_Step(dt); }",
            "}",
            "#endif",
        )
        self.assertEqual([], _method_call_lines(apart))
        # A class of the same file declared after the call, with no block
        # around it, is seen.
        after = _lines(
            "class FX_C",
            "{",
            "    void FX_Step(float dt) { }",
            "    void Run(float dt) { FX_Step(dt); }",
            "}",
            "class FX_Step { void FX_Step(float dt) { } }",
        )
        self.assertEqual([(4, "FAIL")], _method_call_lines(after))

    def test_a_constructor_under_a_block_leaves_the_count_unknown(self):
        plain = _lines(
            "class FX_C",
            "{",
            "    void FX_Step(float dt) { }",
            "    void Run(float dt) { FX_Step(dt); }",
            "}",
        )
        source = plain + _lines(
            "class FX_Step",
            "{",
            "#ifdef FX_X",
            "    void FX_Step(float dt) { }",
            "#endif",
            "}",
        )
        self.assertEqual([(4, "FAIL")], _method_call_lines(plain, vanilla=self.VANILLA))
        self.assertEqual([], _method_call_lines(source, vanilla=self.VANILLA))
        self.assertEqual([], _method_call_lines(source))
        # The class of the vanilla tree with a constructor under a block.
        self.assertEqual(
            [],
            _method_call_lines(
                plain,
                external=[("scripts/3_Game/fx_step.c", _lines(
                    "#ifdef FX_X",
                    "class FX_Step { void FX_Step(float dt) { } }",
                    "#endif",
                ))],
            ),
        )

    def test_only_lines_that_compile_are_judged(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    void FX_Step(float dt) { }",                         # 3
            "    void Run(float dt)",                                 # 4
            "    {",                                                  # 5
            "#if 0",                                                  # 6
            "        FX_Step(dt);",                                   # 7
            "#endif",                                                 # 8
            "#ifdef FX_X",                                            # 9
            "        FX_Step(dt);",                                   # 10
            "#else",                                                  # 11
            "        FX_Step(dt);",                                   # 12
            "#endif",                                                 # 13
            "    }",                                                  # 14
            "}",                                                      # 15
        )
        self.assertEqual(
            [(10, "FAIL"), (12, "FAIL")],
            _method_call_lines(source, vanilla=self.VANILLA),
        )

    def test_a_modded_class_declares_the_method_too(self):
        source = _lines(
            "class FX_Autopilot",                                     # 1
            "{",                                                      # 2
            "    void Tick(float dt) { }",                            # 3
            "}",                                                      # 4
            "modded class FX_Autopilot",                              # 5
            "{",                                                      # 6
            "    protected void FX_Step(float dt) { }",               # 7
            "    void Run(float dt) { FX_Step(dt); }",                # 8
            "}",                                                      # 9
        )
        self.assertEqual(
            [(8, "FAIL")], _method_call_lines(source, vanilla=self.VANILLA)
        )

    def test_names_that_are_no_plain_class_are_not_judged(self):
        cases = {
            # An enum, a typedef and a template of the vanilla tree.
            "EFX_Stage": "void EFX_Stage(int n) { }",
            "TFX_List": "void TFX_List(int n) { }",
            "FX_Box": "void FX_Box(int n) { }",
        }
        for name, method in cases.items():
            source = _lines(
                "class FX_C",
                "{",
                "    " + method,
                "    void Run(int n) { %s(n); }" % name,
                "}",
            )
            self.assertEqual(
                [], _method_call_lines(source, vanilla=self.VANILLA), name
            )
        # A template parameter of that name.
        source = _lines(
            "class FX_Wrap<Class FX_Step>",                           # 1
            "{",                                                      # 2
            "}",                                                      # 3
            "class FX_C",                                             # 4
            "{",                                                      # 5
            "    void FX_Step(float dt) { }",                         # 6
            "    void Run(float dt) { FX_Step(dt); }",                # 7
            "}",                                                      # 8
        )
        self.assertEqual([], _method_call_lines(source, vanilla=self.VANILLA))
        # A name that only a comment of the vanilla tree spells.
        source = _lines(
            "class FX_C",
            "{",
            "    void FX_Hidden(int n) { }",
            "    void Run(int n) { FX_Hidden(n); }",
            "}",
        )
        self.assertEqual([], _method_call_lines(source, vanilla=self.VANILLA))

    def test_a_method_the_neighbour_rule_reports_gets_no_second_finding(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    void LogManager(int a) { }",                         # 3
            "    void Run(int a)",                                    # 4
            "    {",                                                  # 5
            "        LogManager(a);",                                 # 6
            "    }",                                                  # 7
            "}",                                                      # 8
        )
        manager = _lines(
            "class LogManager", "{", "    void LogManager(int a) { }", "}"
        )
        # The neighbouring rule reports the declaration: this one says nothing.
        self.assertEqual(
            [],
            _method_call_lines(
                source, external=[("scripts/3_Game/logmanager.c", manager)]
            ),
        )
        # The same call under a name that rule does not know is judged.
        renamed = source.replace("LogManager", "FX_Manager")
        self.assertEqual(
            [(6, "FAIL")],
            _method_call_lines(
                renamed,
                external=[(
                    "scripts/3_Game/fx_manager.c",
                    manager.replace("LogManager", "FX_Manager"),
                )],
            ),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "scripts" / "4_World" / "x.c"
            path.parent.mkdir(parents=True)
            path.write_text(source, encoding="utf-8")
            _code, found, result = self._run(pathlib.Path(temp_dir))
        self.assertEqual([], found)
        self.assertEqual(
            [(3, "ES-METHOD-NAME-COLLIDES-VANILLA-CLASS")],
            [
                (e["line"], e["rule_id"])
                for e in result["errors"]
                if e["rule_id"] == "ES-METHOD-NAME-COLLIDES-VANILLA-CLASS"
            ],
        )

    def test_a_method_that_cannot_be_resolved_is_skipped(self):
        run = "    void Run(float dt) { FX_Step(dt); }"
        method = "    void FX_Step(float dt) { }"
        control = _lines("class FX_C", "{", method, run, "}")
        self.assertEqual(
            [(4, "FAIL")], _method_call_lines(control, vanilla=self.VANILLA)
        )
        cases = {
            "a proto": _lines(
                "class FX_C", "{",
                "    proto native void FX_Step(float dt);", run, "}",
            ),
            "two parameter lists": _lines(
                "class FX_C", "{", method,
                "    void FX_Step(float dt, int n) { }", run, "}",
            ),
            "another parameter list up the chain": _lines(
                "class FX_P", "{", "    void FX_Step(int n) { }", "}",
                "class FX_C : FX_P", "{", method, run, "}",
            ),
            "a method declared under a block": _lines(
                "class FX_C", "{",
                "#ifdef FX_X",
                method,
                "#endif",
                run, "}",
            ),
            "a class whose braces never close": _lines(
                "class FX_C", "{", method, run, "    void Open() {", "}",
            ),
            "another body whose braces never close": control + _lines(
                "modded class FX_C", "{", "    void Open() {", "}",
            ),
            "a chain that comes back": _lines(
                "class FX_C : FX_P", "{", method, run, "}",
                "class FX_P : FX_C", "{", "}",
            ),
            "a parent nobody declares": _lines(
                "class FX_C : FX_Missing", "{", method, run, "}",
            ),
        }
        for name, source in cases.items():
            self.assertEqual(
                [], _method_call_lines(source, vanilla=self.VANILLA), name
            )
        # The constructor of the class under a block leaves the count unknown.
        blocked = _lines(
            "class FX_Step",
            "{",
            "#ifdef FX_X",
            "    void FX_Step(float dt) { }",
            "#endif",
            "}",
        ) + control
        self.assertEqual(
            [],
            _method_call_lines(
                blocked,
                external=[
                    ("scripts/3_Game/fx_step.c", "class FX_Step { }\n")
                ],
            ),
        )

    def test_the_call_after_a_directive_line_is_a_statement(self):
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    void FX_Step(float dt) { }",                         # 3
            "    void Run(float dt)",                                 # 4
            "    {",                                                  # 5
            "#ifdef FX_SERVER",                                       # 6
            "        FX_Step(dt);",                                   # 7
            "#endif",                                                 # 8
            "        FX_Step(dt);",                                   # 9
            "    }",                                                  # 10
            "}",                                                      # 11
        )
        self.assertEqual(
            [(7, "FAIL"), (9, "FAIL")],
            _method_call_lines(source, vanilla=self.VANILLA),
        )

    def test_an_argument_that_holds_a_bracket_is_still_an_argument(self):
        # _arguments() reads an argument that holds a bracket as "", the
        # same text a call with no arguments gives: the count is that of
        # the argument list of the call, not that of the pieces.
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    void FX_Pair(float dt) { }",                         # 3
            "    void FX_Zero(float dt) { }",                         # 4
            "    float GetDt() { return 0; }",                        # 5
            "    array<float> m_Values;",                             # 6
            "    void Run(float dt)",                                 # 7
            "    {",                                                  # 8
            "        FX_Pair(GetDt());",                              # 9
            "        FX_Pair(m_Values[0]);",                          # 10
            "        FX_Pair((0.1));",                                # 11
            "        FX_Pair(GetDt(), 0);",                           # 12
            "        FX_Zero(GetDt());",                              # 13
            "    }",                                                  # 14
            "}",                                                      # 15
            "class FX_Zero",                                          # 16
            "{",                                                      # 17
            "    void FX_Zero() { }",                                 # 18
            "}",                                                      # 19
        )

        errors, warnings = _method_call_findings(source, vanilla=self.VANILLA)
        self.assertEqual(
            [9, 10, 11, 12], [e["line"] for e in errors]
        )
        self.assertEqual([13], [w["line"] for w in warnings])
        self.assertIn(
            "the class FX_Zero has no constructor that takes 1 argument",
            warnings[0]["message"],
        )

    def test_a_destructor_is_not_a_constructor(self):
        source = _lines(
            "class FX_DtorOnly",                                      # 1
            "{",                                                      # 2
            "    void ~FX_DtorOnly() { }",                            # 3
            "}",                                                      # 4
            "class FX_Both",                                          # 5
            "{",                                                      # 6
            "    void FX_Both(float dt) { }",                         # 7
            "    void ~FX_Both() { }",                                # 8
            "}",                                                      # 9
            "class FX_Blocked",                                       # 10
            "{",                                                      # 11
            "    void FX_Blocked(float dt) { }",                      # 12
            "#ifdef FX_DTOR",                                         # 13
            "    void ~FX_Blocked() { }",                             # 14
            "#endif",                                                 # 15
            "}",                                                      # 16
            "class FX_C",                                             # 17
            "{",                                                      # 18
            "    void FX_DtorOnly(float dt) { }",                     # 19
            "    void FX_Both(float dt) { }",                         # 20
            "    void FX_Blocked(float dt) { }",                      # 21
            "    void FX_Owned(float dt) { }",                        # 22
            "    void Run(float dt)",                                 # 23
            "    {",                                                  # 24
            "        FX_DtorOnly();",                                 # 25
            "        FX_Both();",                                     # 26
            "        FX_Both(dt);",                                   # 27
            "        FX_Blocked(dt);",                                # 28
            "        FX_Owned();",                                    # 29
            "        FX_Owned(dt);",                                  # 30
            "    }",                                                  # 31
            "}",                                                      # 32
        )

        errors, warnings = _method_call_findings(source, vanilla=self.VANILLA)
        self.assertEqual([27, 28, 30], [e["line"] for e in errors])
        self.assertEqual([25, 26, 29], [w["line"] for w in warnings])
        messages = {w["line"]: w["message"] for w in warnings}
        self.assertIn(
            "the class FX_DtorOnly has no constructor that takes 0 arguments",
            messages[25],
        )
        self.assertIn(
            "the class FX_Both has no constructor that takes 0 arguments",
            messages[26],
        )
        self.assertIn(
            "the class FX_Owned has no constructor that takes 0 arguments",
            messages[29],
        )

    def test_only_a_statement_end_starts_a_statement(self):
        # A `:` that closes a `case` or `default` label and a `;` outside
        # parentheses start a statement; a `:` of a ternary and a `;` of a
        # `for` head do not. `do Name(...); while (b);` is a whole statement.
        source = _lines(
            "class FX_C",                                             # 1
            "{",                                                      # 2
            "    int FX_Pair(float dt) { return 0; }",                # 3
            "    void Run(float dt, bool b, int k)",                  # 4
            "    {",                                                  # 5
            "        int i = b ? 0 : FX_Pair(dt);",                   # 6
            "        for (int j = 0; FX_Pair(dt); j++) { }",          # 7
            "        for (int j = 0; j < 3; j++) FX_Pair(dt);",       # 8
            "        do FX_Pair(dt); while (b);",                     # 9
            "        switch (k)",                                     # 10
            "        {",                                              # 11
            "            case 1:",                                    # 12
            "                FX_Pair(dt);",                           # 13
            "                break;",                                 # 14
            "            default:",                                   # 15
            "                FX_Pair(dt);",                           # 16
            "                break;",                                 # 17
            "        }",                                              # 18
            "    }",                                                  # 19
            "}",                                                      # 20
        )

        errors, warnings = _method_call_findings(source, vanilla=self.VANILLA)
        self.assertEqual(
            [8, 9, 13, 16], [e["line"] for e in errors]
        )
        self.assertEqual([6, 7], [w["line"] for w in warnings])
        for warning in warnings:
            self.assertIn(
                "the value of the call is used", warning["message"]
            )

    def test_a_text_argument_counts_as_an_argument(self):
        def pair(name, constructor, declared, call):
            return _lines(
                "class " + name,
                "{",
                "    void %s(%s) { }" % (name, constructor),
                "}",
                "class FX_C",
                "{",
                "    void %s(%s) { }" % (name, declared),
                "    void Run()",
                "    {",
                "        " + call,
                "    }",
                "}",
            )

        # The stripper blanks texts, so `Name("hello")` reads like `Name()`:
        # the count of arguments comes from the text as it was read.
        for name, constructor, declared, call, severity, says in (
            ("FX_Zero", "", "string s", 'FX_Zero("hello");', "WARN",
             "the class FX_Zero has no constructor that takes 1 argument"),
            ("FX_Msg", "string s", "string s", 'FX_Msg("hello");', "FAIL", ""),
            ("FX_Msg", "string s", "string s", 'FX_Msg("");', "FAIL", ""),
            ("FX_Msg", "string s, int a", "string s, int a",
             'FX_Msg("a, b", 1);', "FAIL", ""),
            ("FX_None", "", "int a = 0", "FX_None(/* no text */);", "FAIL", ""),
            ("FX_None", "", "int a = 0", 'FX_None(/* "no" */);', "FAIL", ""),
            ("FX_Msg", "string s", "string s",
             'FX_Msg(/* a */ "b" /* c */);', "FAIL", ""),
            ("FX_Msg", "string s", "string s",
             'FX_Msg(\n            "b"\n        );', "FAIL", ""),
            ("FX_Msg", "string s", 'string s = "x"', "FX_Msg();", "WARN",
             "the class FX_Msg has no constructor that takes 0 arguments"),
        ):
            errors, warnings = _method_call_findings(
                pair(name, constructor, declared, call), vanilla=self.VANILLA
            )
            found = errors + warnings
            self.assertEqual(
                [(10, severity)],
                [(f["line"], f["severity"]) for f in found],
                call,
            )
            if says:
                self.assertIn(says, found[0]["message"])
        # Through the validator: the text as it was read reaches the rule.
        source = pair("FX_Msg", "string s", "string s", 'FX_Msg("hello");')
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "scripts" / "4_World" / "x.c"
            path.parent.mkdir(parents=True)
            path.write_text(source, encoding="utf-8")
            exit_code, found, result = self._run(
                pathlib.Path(temp_dir), "--vanilla-root", str(self.VANILLA)
            )
        self.assertEqual(1, exit_code)
        self.assertEqual([("x.c", 10, "FAIL", "errors")], sorted(found))

    def test_a_default_value_with_a_shift_is_read(self):
        def source(name, constructor):
            return _lines(
                "class " + name,
                "{",
                "    void %s(%s) { }" % (name, constructor),
                "}",
                "class FX_C",
                "{",
                "    void %s(int a, int b) { }" % name,
                "    void Run(int a, int b)",
                "    {",
                "        %s(a, b);" % name,
                "    }",
                "}",
            )

        for name, constructor, severity in (
            ("FX_Flags", "int flags = 1 << 2, int mode = 0", "FAIL"),
            ("FX_Flags", "int flags = (1 << 2), int mode = 0", "FAIL"),
            ("FX_Map", "array<ref array<int>> a, int mode = 0", "FAIL"),
            ("FX_Odd", "bool flag = 1 < 2, int mode = 0", None),
        ):
            expected = [] if severity is None else [(10, severity)]
            self.assertEqual(
                expected,
                _method_call_lines(source(name, constructor), vanilla=self.VANILLA),
                (name, constructor),
            )

    def test_a_directive_inside_the_constructor_parameters_is_not_judged(self):
        source = _lines(
            "class FX_Cond",                                   # 1
            "{",                                               # 2
            "    void FX_Cond(int a",                          # 3
            "#ifdef FX_OPT",                                   # 4
            ", int b = 1",                                     # 5
            "#endif",                                          # 6
            ")",                                               # 7
            "    {",                                           # 8
            "    }",                                           # 9
            "}",                                               # 10
            "class FX_C",                                      # 11
            "{",                                               # 12
            "    void FX_Cond(int a, int b) { }",              # 13
            "    void Run(int a, int b)",                      # 14
            "    {",                                           # 15
            "        FX_Cond(a, b);",                          # 16
            "    }",                                           # 17
            "}",                                               # 18
        )
        self.assertEqual(
            [], _method_call_lines(source, vanilla=self.VANILLA)
        )

    def test_a_method_or_constructor_of_a_later_module_is_not_judged(self):
        call = _lines(
            "class FX_C",                                      # 1
            "{",                                               # 2
            "    void Run(float dt)",                          # 3
            "    {",                                           # 4
            "        FX_Step(dt);",                            # 5
            "    }",                                           # 6
            "}",                                               # 7
        )
        method = _lines(
            "class FX_C",                                      # 1
            "{",                                               # 2
            "    void FX_Step(float dt) { }",                  # 3
            "}",                                               # 4
        )
        # A method only a later module declares.
        files = {
            "scripts/3_Game/a.c": call,
            "scripts/5_Mission/b.c": _lines(
                "modded class FX_C",
                "{",
                "    void FX_Step(float dt) { }",
                "}",
            ),
        }
        self.assertEqual(
            [], _method_call_lines(files, vanilla=self.VANILLA)
        )
        # The control: a method of an earlier module.
        files = {
            "scripts/3_Game/a.c": method,
            "scripts/5_Mission/b.c": _lines(
                "modded class FX_C",
                "{",
                "    void Run(float dt)",
                "    {",
                "        FX_Step(dt);",
                "    }",
                "}",
            ),
        }
        self.assertEqual(
            [(5, "FAIL")], _method_call_lines(files, vanilla=self.VANILLA)
        )
        # The control: a method of another file of the module.
        files = {
            "scripts/4_World/a.c": call,
            "scripts/4_World/b.c": _lines(
                "modded class FX_C",
                "{",
                "    void FX_Step(float dt) { }",
                "}",
            ),
        }
        self.assertEqual(
            [(5, "FAIL")], _method_call_lines(files, vanilla=self.VANILLA)
        )
        # A constructor only a later module declares.
        files = {
            "scripts/3_Game/f.c": _lines(
                "class FX_Late",
                "{",
                "    void FX_Late(int a) { }",
                "}",
            ),
            "scripts/4_World/x.c": _lines(
                "class FX_C",
                "{",
                "    void FX_Late(int a, int b) { }",
                "    void Run(int a, int b)",
                "    {",
                "        FX_Late(a, b);",
                "    }",
                "}",
            ),
            "scripts/5_Mission/i.c": _lines(
                "modded class FX_Late",
                "{",
                "    void FX_Late(int a, int b) { }",
                "}",
            ),
        }
        errors, warnings = _method_call_findings(files, vanilla=self.VANILLA)
        self.assertEqual([], errors)
        self.assertEqual(
            [(6, "WARN")], [(w["line"], w["severity"]) for w in warnings]
        )
        self.assertIn(
            "the class FX_Late has no constructor that takes 2 arguments",
            warnings[0]["message"],
        )

    def test_a_forward_declaration_is_not_a_class(self):
        call = _lines(
            "class FX_C",                                      # 1
            "{",                                               # 2
            "    void FX_Fwd(int a) { }",                      # 3
            "    void Run(int a)",                             # 4
            "    {",                                           # 5
            "        FX_Fwd(a);",                              # 6
            "    }",                                           # 7
            "}",                                               # 8
        )
        forward = "class FX_Fwd;\n"
        real = _lines(
            "class FX_Fwd",
            "{",
            "    void FX_Fwd(int a) { }",
            "}",
        )
        # The class is only in a later module: the forward declaration
        # declares nothing.
        files = {
            "scripts/3_Game/f.c": forward,
            "scripts/4_World/x.c": call,
            "scripts/5_Mission/i.c": real,
        }
        self.assertEqual(
            [], _method_call_lines(files, vanilla=self.VANILLA)
        )
        # The control: the class is declared in a module the call sees.
        files = {
            "scripts/3_Game/f.c": forward,
            "scripts/4_World/i.c": real,
            "scripts/4_World/x.c": call,
        }
        self.assertEqual(
            [(6, "FAIL")], _method_call_lines(files, vanilla=self.VANILLA)
        )
        # The control: only a forward declaration.
        files = {
            "scripts/3_Game/f.c": forward,
            "scripts/4_World/x.c": call,
        }
        self.assertEqual(
            [], _method_call_lines(files, vanilla=self.VANILLA)
        )

    def test_a_call_after_a_directive_follows_the_code_before_it(self):
        def source(before, tail=""):
            return _lines(
                "class FX_Pair",                               # 1
                "{",                                           # 2
                "    void FX_Pair(float a) { }",               # 3
                "}",                                           # 4
                "class FX_C",                                  # 5
                "{",                                           # 6
                "    int FX_Pair(float a) { return 1; }",      # 7
                "    void Run(float dt)",                      # 8
                "    {",                                       # 9
                before + "        FX_Pair(dt);" + tail,
                "    }",
                "}",
            )

        used = "the value of the call is used"
        for before, tail, expected, says in (
            ("        int i =\n#ifdef FX_X\n", "\n#else\n        0;\n#endif",
             [(12, "WARN")], used),
            ("        #define FX_VAL (1)\n        ", "", [(11, "FAIL")], ""),
            ("        #define FX_VAL\n        ", "", [(11, "FAIL")], ""),
            ("        int i = 0;\n#ifdef FX_X\n", "\n#endif",
             [(12, "FAIL")], ""),
            ("#ifdef FX_X\n", "\n#endif", [(11, "FAIL")], ""),
            ("        ", "", [(10, "FAIL")], ""),
            ("        int i = ", "", [(10, "WARN")], used),
        ):
            errors, warnings = _method_call_findings(
                source(before, tail), vanilla=self.VANILLA
            )
            self.assertEqual(
                expected,
                sorted((f["line"], f["severity"]) for f in errors + warnings),
                (before, tail),
            )
            if says:
                self.assertEqual(1, len(warnings))
                self.assertIn(says, warnings[0]["message"])


if __name__ == "__main__":
    unittest.main()

