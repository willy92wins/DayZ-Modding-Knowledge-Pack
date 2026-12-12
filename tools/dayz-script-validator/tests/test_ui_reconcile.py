"""Offline CLI checks for DayZ stringtable key extraction."""

import codecs
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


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
