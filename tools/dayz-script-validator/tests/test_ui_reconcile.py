"""Offline CLI checks for DayZ stringtable key extraction."""

import codecs
import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


TOOL = Path(__file__).resolve().parents[1] / "scripts" / "ui_reconcile.py"


class UiReconcileCsvTests(unittest.TestCase):
    def invoke(self, contents, *options, xml=False):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "stringtable.csv").write_bytes(contents)
            (root / "menu.layout").write_text(
                'TextWidgetClass Example {\ntext "#STR_GHOST"\n}\n'
                'TextWidgetClass Second {\ntext "#STR_REAL"\n}\n',
                encoding="utf-8",
            )
            if xml:
                (root / "stringtable.xml").write_text(
                    '<Project><Key Id="STR_GHOST"/></Project>', encoding="utf-8"
                )
            return subprocess.run(
                [sys.executable, "-B", str(TOOL), str(root), "--json", *options],
                capture_output=True, text=True, encoding="utf-8", timeout=10,
            )

    def test_multiline_translation_does_not_define_a_key(self):
        csv = codecs.BOM_UTF8 + (
            b'Language,Original,English\r\n'
            b'STR_REAL,"A legitimate long note\r\n'
            b'STR_GHOST, but still the same note",English note\r\n'
        )
        for flags, code in (((), 2), (("--strict",), 1)):
            with self.subTest(flags=flags):
                result = self.invoke(csv, *flags)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["stats"]["strKeys"], 1)
                self.assertEqual(report["stats"]["strRefs"], 2)
                self.assertEqual(report["stats"]["warn"], 1)
                self.assertEqual(report["stats"]["fail"], 0)
                self.assertEqual(len(report["findings"]), 1)
                self.assertIn("STR_GHOST", json.dumps(report["findings"][0]))

    def test_spaces_inside_quotes_are_not_normalized_into_a_key(self):
        for key in (b'" STR_GHOST"', b'"STR_GHOST "'):
            for flags, code in (((), 2), (("--strict",), 1)):
                with self.subTest(key=key, flags=flags):
                    table = b"Language,Original,English\nSTR_REAL,Note,Note\n"
                    result = self.invoke(table + key + b",Note,Note\n", *flags)
                    self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["stats"]["strKeys"], 1)
                    self.assertEqual(len(report["findings"]), 1)
                    self.assertEqual(report["findings"][0]["check"], "UI-STR-KEY-UNRESOLVED")
                    self.assertIn("STR_GHOST", json.dumps(report["findings"][0]))

    def test_csv_reader_error_is_not_a_clean_report(self):
        table = b"Language,Original,English\nSTR_REAL," + b"x" * (csv.field_size_limit() + 1) + b",note\n"
        result = self.invoke(table)
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("cannot read stringtable CSV", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_ordinary_quoted_key_and_xml_key_resolve(self):
        result = self.invoke(
            codecs.BOM_UTF8 + b'Language,Original,English\n  "str_real" ,Example,Example\n',
            xml=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["stats"]["strKeys"], 2)
        self.assertEqual(report["findings"], [])


def _load_ui_reconcile():
    spec = importlib.util.spec_from_file_location("ui_reconcile_line_tests", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


UI = _load_ui_reconcile()


class _CountingText(str):
    def __new__(cls, value):
        obj = super().__new__(cls, value)
        obj.count_calls = []
        return obj

    def count(self, sub, start=0, end=None):
        if end is None:
            end = len(self)
        self.count_calls.append((sub, start, end))
        return super().count(sub, start, end)


class UiReconcileLineCollectionTests(unittest.TestCase):
    def test_exact_refs_comment_path_case_order_and_dedup(self):
        text = "\r\n".join([
            '// unicode \u6ce8\u8a18 FindAnyWidget("LineSkipped")',
            '/* FindAnyWidget("BlockSkipped") */',
            'FindWidget("Path/To/Bravo");',
            'FindAnyWidget("Alpha"); // FindAnyWidget("LaterSkipped")',
            'FindWidget("Path\\To\\Charlie");',
            'FindWidget("/");',
            'FindAnyWidget("Alpha");',
            '#STR_ALPHA #str_alpha',
            '#str_beta',
            '#STR_GAMMA',
            '#STR_GAMMA',
        ])
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            source = root / "Example.c"
            source.write_bytes(text.encode("utf-8"))
            sources = [source, source]
            refs = UI.collect_widget_refs(sources, root)
            self.assertEqual(
                [(r["name"], r["line"], r["kind"]) for r in refs],
                [("Alpha", 4, "FindAnyWidget"), ("Alpha", 7, "FindAnyWidget"),
                 ("Bravo", 3, "FindWidget(leaf)"), ("Charlie", 5, "FindWidget(leaf)")] * 2,
            )
            self.assertEqual([r["file"] for r in refs], ["Example.c"] * 8)
            self.assertEqual(
                [(r["key"], r["file"], r["line"]) for r in UI.collect_str_refs(sources, root)],
                [("STR_ALPHA", "Example.c", 8), ("str_beta", "Example.c", 9),
                 ("STR_GAMMA", "Example.c", 10), ("STR_GAMMA", "Example.c", 11)],
            )

    def test_count_ranges_are_disjoint_per_regex_pass(self):
        source = Path("Example.c")
        text = _CountingText('FindAnyWidget("A");\nFindAnyWidget("B");\r\n'
                             'FindWidget("Path/C");\n#STR_A #str_a\n#STR_B\n')

        def expected(pattern):
            result = []
            previous = 0
            for match in pattern.finditer(text):
                start = match.start()
                result.append(("\n", previous, start))
                previous = start
            return result

        with mock.patch.object(UI, "_read", return_value=text), \
             mock.patch.object(UI, "_strip_block_comments", side_effect=lambda value: value):
            widgets = UI.collect_widget_refs([source], source.parent)
            widget_calls = list(text.count_calls)
            text.count_calls.clear()
            strings = UI.collect_str_refs([source], source.parent)
            string_calls = list(text.count_calls)
        self.assertEqual([r["line"] for r in widgets], [1, 2, 3])
        self.assertEqual([r["line"] for r in strings], [4, 5])
        self.assertEqual(widget_calls, expected(UI._FIND_ANY_RE) + expected(UI._FIND_PATH_RE))
        self.assertEqual(string_calls, expected(UI._STR_REF_RE))


class UiReconcileDisplayPathTests(unittest.TestCase):
    @staticmethod
    def write_source(path, name):
        path.write_text(f'FindAnyWidget("{name}")\n#STR_{name.upper()}\n', encoding="utf-8")

    def test_root_is_resolved_once_per_collector_and_reset(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            root = folder / "addon"
            root.mkdir()
            one, two = root / "One.c", root / "Two.c"
            self.write_source(one, "One")
            self.write_source(two, "Two")
            calls = []

            def resolve(path_self):
                calls.append(path_self)
                return path_self

            with mock.patch.object(Path, "resolve", resolve):
                widgets = UI.collect_widget_refs([one, two], root)
                self.assertEqual([(r["name"], r["file"], r["line"]) for r in widgets],
                                 [("One", "One.c", 1), ("Two", "Two.c", 1)])
                self.assertEqual(calls, [one, root, two])
                calls.clear()
                strings = UI.collect_str_refs([one, two], root)
                self.assertEqual([(r["key"], r["file"], r["line"]) for r in strings],
                                 [("STR_ONE", "One.c", 2), ("STR_TWO", "Two.c", 2)])
                self.assertEqual(calls, [one, root, two])
                calls.clear()
                widgets = UI.collect_widget_refs([one, two], folder)
                self.assertEqual([r["file"] for r in widgets],
                                 ["addon/One.c", "addon/Two.c"])
                self.assertEqual(calls, [one, folder, two])

    def test_outside_root_fallback_keeps_the_successful_root_cache(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            root = folder / "addon"
            root.mkdir()
            inside, outside = root / "In.c", folder / "Out.c"
            self.write_source(inside, "Inside")
            self.write_source(outside, "Outside")
            calls = []

            def resolve(path_self):
                calls.append(path_self)
                return path_self

            for collect in (UI.collect_widget_refs, UI.collect_str_refs):
                calls.clear()
                with mock.patch.object(Path, "resolve", resolve):
                    refs = collect([outside, inside, inside], root)
                self.assertEqual([r["file"] for r in refs[:2]],
                                 [outside.as_posix(), "In.c"])
                self.assertEqual(calls, [outside, root, inside, inside])

    def test_failed_root_resolution_retries_and_only_success_is_cached(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            sources = [root / f"{n}.c" for n in ("A", "B", "C")]
            for src in sources:
                self.write_source(src, src.stem)
            calls = []

            def resolve(path_self):
                calls.append(path_self)
                if path_self == root and calls.count(root) == 1:
                    raise ValueError("unavailable root")
                return path_self

            with mock.patch.object(Path, "resolve", resolve):
                refs = UI.collect_widget_refs(sources, root)
            self.assertEqual([r["file"] for r in refs],
                             [sources[0].as_posix(), "B.c", "C.c"])
            self.assertEqual(calls, [sources[0], root, sources[1], root, sources[2]])

    def test_empty_and_direct_rel_keep_original_resolution_behavior(self):
        root = Path("addon")
        child = root / "Menu.c"
        calls = []

        def resolve(path_self):
            calls.append(path_self)
            return path_self

        with mock.patch.object(Path, "resolve", resolve):
            self.assertEqual(UI.collect_widget_refs([], root), [])
            self.assertEqual(UI.collect_str_refs([], root), [])
            self.assertEqual(calls, [])
            self.assertEqual(UI._rel(child, root), "Menu.c")
            self.assertEqual(UI._rel(child, root), "Menu.c")
            self.assertEqual(calls, [child, root, child, root])

    def test_custom_root_never_uses_cache(self):
        class CustomRoot:
            def __init__(self, path):
                self.path = path
                self.calls = 0

            def resolve(self):
                self.calls += 1
                return self.path.resolve()

        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            root = CustomRoot(folder)
            one, two = folder / "One.c", folder / "Two.c"
            self.write_source(one, "One")
            self.write_source(two, "Two")
            for collect, count in ((UI.collect_widget_refs, 2), (UI.collect_str_refs, 4)):
                self.assertEqual([r["file"] for r in collect([one, two], root)],
                                 ["One.c", "Two.c"])
                self.assertEqual(root.calls, count)
