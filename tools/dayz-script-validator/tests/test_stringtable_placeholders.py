"""Offline CLI checks for the optional DayZ stringtable placeholder linter."""
import codecs
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "scripts" / "stringtable_placeholders.py"


class PlaceholderCliTests(unittest.TestCase):
    def invoke(self, contents):
        with tempfile.TemporaryDirectory() as work:
            table = Path(work) / "stringtable.csv"
            table.write_bytes(contents)
            expected = hashlib.sha256(contents).digest()
            result = subprocess.run(
                [sys.executable, "-B", str(TOOL), str(table)],
                capture_output=True, text=True, encoding="utf-8", timeout=10,
            )
            self.assertEqual(hashlib.sha256(table.read_bytes()).digest(), expected)
            return result

    def test_bom_quoted_crlf_and_reordering(self):
        r = self.invoke(codecs.BOM_UTF8 + (
            b'Language,Original, English ,Czech\r\n'
            b'STR_DATE,Authoring label,"%1, %2 (%1)","Second %2,\r\n'
            b'""first"" %1 (%1)"\r\n'
        ))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 cells checked, 0 placeholder mismatches", r.stdout)

    def test_repeat_and_multidigit_indices(self):
        r = self.invoke(
            b'Language,English,French\nSTR_DATE,%10 %1 %1,PRIVATE-EXAMPLE %1 %1 %2\n'
        )
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing=[%10] extra=[%2]", r.stdout)
        self.assertNotIn("PRIVATE-EXAMPLE", r.stdout + r.stderr)

    def test_original_fallback_without_checking_reference_columns(self):
        r = self.invoke(
            b"Language,Original,English,German,Spanish\n"
            b"STR_1,%1,,%1,\n"
            b"STR_2,Authoring label,%2,%2,%2\n"
            b"STR_3,,,plain,\n"
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("3 cells checked", r.stdout)
        self.assertIn("2 blank cells skipped", r.stdout)
        self.assertIn("1 rows unchecked", r.stdout)

    def test_bare_quote_is_rejected(self):
        r = self.invoke(b'Language,English,Spanish\r\nSTR_GREET,"Hello, %1",Hola "%1"\r\n')
        self.assertEqual(r.returncode, 2)
        self.assertIn("stray double quote", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_malformed_reference_does_not_emit_partial_comparison(self):
        r = self.invoke(
            b"Language,Original,English,French\nSTR_1,auth,%1,%2\nSTR_2,,,%4\n"
        )
        self.assertEqual(r.returncode, 2)
        self.assertIn("missing-reference", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_malformed_tables(self):
        for name, content in (
            ("header", b"Language,English,French, FRENCH \nSTR_A,%1,%1,%1\n"),
            ("duplicate key", b"Language,English,French\nSTR_A,%1,%1\nSTR_A,%2,%2\n"),
            ("ragged", b"Language,English,French\nSTR_A,%1\n"),
            ("unterminated", b'Language,English,French\nSTR_A,%1,"still open\n'),
            ("postquote", b'Language,English,French\nSTR_A,%1,"text"x\n'),
            ("invalid utf8", b"Language,English,French\nSTR_A,%1,\xff\n"),
        ):
            with self.subTest(case=name):
                r = self.invoke(content)
                self.assertEqual(r.returncode, 2)
                self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
