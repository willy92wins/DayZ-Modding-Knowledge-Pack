from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import shutil
import sys
import tempfile
import unittest
import zlib
from pathlib import Path


TOOL_DIR = Path(__file__).resolve().parents[1]
MODULE_PATH = TOOL_DIR / "dayz_ui_lab" / "widget_ids.py"
FIXTURES = TOOL_DIR / "fixtures" / "widget-ids"
SPEC = importlib.util.spec_from_file_location("dayz_ui_lab_widget_ids", MODULE_PATH)
assert SPEC is not None
assert SPEC.loader is not None
widget_ids = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = widget_ids
SPEC.loader.exec_module(widget_ids)

CASES = json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))
TSV_HEADER = "line\tclass\tname\tstored_id\tderived_id\tmatch\tnote"


def run(*argv: str) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = widget_ids.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def tsv_rows(text: str) -> list[dict[str, str]]:
    lines = text.splitlines()
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"))) for line in lines[1:]]


class CrcTests(unittest.TestCase):
    def test_check_value(self) -> None:
        check = CASES["check_value"]
        self.assertEqual(
            "%08X" % widget_ids.widget_crc(check["input"].encode("ascii")), check["crc"]
        )

    def test_empty_input(self) -> None:
        self.assertEqual(widget_ids.widget_crc(b""), 0)

    def test_is_not_zlib(self) -> None:
        self.assertNotEqual(widget_ids.widget_crc(b"123456789"), zlib.crc32(b"123456789"))


def _bitwise_crc(data) -> int:
    # Reference implementation, independent of the production lookup table.
    reg = 0xFFFFFFFF
    for byte in data:
        for shift in range(7, -1, -1):
            bit = (byte >> shift) & 1
            top = (reg >> 31) & 1
            reg = ((reg << 1) | bit) & 0xFFFFFFFF
            if top:
                reg ^= 0x04C11DB7
    return reg ^ 0xFFFFFFFF


class CrcTableParityTests(unittest.TestCase):
    def test_all_single_bytes(self) -> None:
        for value in range(256):
            data = bytes((value,))
            with self.subTest(value=value):
                self.assertEqual(widget_ids.widget_crc(data), _bitwise_crc(data))

    def test_varied_lengths_and_unicode(self) -> None:
        for length in (0, 1, 2, 7, 8, 9, 15, 16, 31, 32, 63, 64, 127,
                       128, 255, 256, 257, 1024):
            data = bytes((i * 197 + 0x80) & 0xFF for i in range(length))
            with self.subTest(length=length):
                self.assertEqual(widget_ids.widget_crc(data), _bitwise_crc(data))
        names = ["Widget", "\u0422\u0435\u043a\u0441\u0442", "\u4e2d\u6587",
                 "emoji-\U0001f600", "\u00dcnicode"]
        expected = "00000000%08X" % _bitwise_crc("".join(names).encode("utf-8"))
        self.assertEqual(widget_ids.chain_id(names), expected)

    def test_nonexact_bytes_keep_bitwise_behavior(self) -> None:
        class BytesSubclass(bytes):
            def __iter__(self):
                return iter((-1, 0x100, 0x1FF, 0x80))

        for data in (BytesSubclass(b"abc"), bytearray(b"abc"),
                     memoryview(b"\x80\xff").cast("b"), [0x100, -1, 42]):
            with self.subTest(data=type(data).__name__):
                self.assertEqual(widget_ids.widget_crc(data), _bitwise_crc(data))


class VanillaCaseTests(unittest.TestCase):
    def test_positive_cases(self) -> None:
        self.assertEqual(len(CASES["positive"]), 26)
        for case in CASES["positive"]:
            with self.subTest(source=case["source"]):
                self.assertEqual(widget_ids.chain_id(case["parts"]), case["id"])

    def test_negative_cases(self) -> None:
        self.assertEqual(len(CASES["negative"]), 7)
        for case in CASES["negative"]:
            with self.subTest(source=case["source"]):
                self.assertNotEqual(widget_ids.chain_id(case["parts"]), case["id"])

    def test_controls_miss_every_positive(self) -> None:
        for case in CASES["positive"]:
            with self.subTest(source=case["source"]):
                data = "".join(case["parts"]).encode("utf-8")
                self.assertNotEqual("00000000%08X" % zlib.crc32(data), case["id"])
                if len(case["parts"]) > 1:
                    reversed_chain = list(reversed(case["parts"]))
                    self.assertNotEqual(widget_ids.chain_id(reversed_chain), case["id"])


class DeriveTests(unittest.TestCase):
    def test_name_keyed_layout(self) -> None:
        code, out, err = run("derive", str(FIXTURES / "name-keyed.layout"))
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines()[0], TSV_HEADER)
        rows = tsv_rows(out)
        self.assertNotIn("ScriptParamsClass", out)
        self.assertEqual(len(rows), 6)
        by_name = {row["name"]: row for row in rows}
        expected = {
            "FrameWidget": "00000000D59CB750",
            "Licensing": "00000000564F35E9",
            "version": "00000000308B9F61",
            "copyright": "00000000BB186E8D",
            "dayz_logo": "000000009FF48118",
        }
        for name, derived in expected.items():
            with self.subTest(name=name):
                self.assertEqual(by_name[name]["derived_id"], derived)
                self.assertEqual(by_name[name]["stored_id"], "")
                self.assertEqual(by_name[name]["match"], "")
        self.assertEqual(by_name["version"]["line"], "5")
        unnamed = by_name[""]
        self.assertEqual(unnamed["line"], "19")
        self.assertEqual(unnamed["derived_id"], "")
        self.assertEqual(unnamed["note"], "unnamed")

    def test_id_keyed_layout(self) -> None:
        code, out, err = run("derive", str(FIXTURES / "id-keyed.layout"))
        self.assertEqual(code, 0, err)
        by_name = {row["name"]: row for row in tsv_rows(out)}
        expected = {
            "HudDebugFrameWidget": ("00000000EE70746B", "yes"),
            "StatusWindowWidget": ("000000007BEF443C", "yes"),
            "WindowLabel": ("000000003DB016A1", "yes"),
            "NamesListboxWidget": ("00000000D7D484D1", "yes"),
            "VersionLabel": ("00000000B5FE8D77", "yes"),
            "TemperatureLabel": ("6910D426B2427803", "no"),
        }
        self.assertEqual(set(by_name), set(expected))
        for name, (stored, match) in expected.items():
            with self.subTest(name=name):
                self.assertEqual(by_name[name]["stored_id"], stored)
                self.assertEqual(by_name[name]["match"], match)
        self.assertEqual(by_name["TemperatureLabel"]["derived_id"], "0000000005ADCDA5")

    def test_json_output(self) -> None:
        code, out, err = run("derive", str(FIXTURES / "id-keyed.layout"), "--json")
        self.assertEqual(code, 0, err)
        doc = json.loads(out)
        self.assertEqual(doc["schema"], "dayz-ui-widget-ids-v1")
        self.assertEqual(doc["command"], "derive")
        widgets = doc["widgets"]
        self.assertEqual(len(widgets), 6)
        self.assertEqual(
            set(widgets[0]),
            {"line", "class", "name", "chain", "stored_id", "derived_id", "prefab", "match", "note"},
        )
        self.assertEqual(widgets[0]["chain"], ["HudDebugFrameWidget"])
        self.assertIs(widgets[0]["match"], True)
        temperature = next(w for w in widgets if w["name"] == "TemperatureLabel")
        self.assertEqual(
            temperature["chain"], ["TemperatureLabel", "NamesListboxWidget", "StatusWindowWidget"]
        )
        self.assertIs(temperature["match"], False)
        self.assertIsNone(temperature["prefab"])

    def test_variant_file_reports_prefab(self) -> None:
        code, out, err = run("derive", str(FIXTURES / "variant.layout"), "--json")
        self.assertEqual(code, 0, err)
        widgets = json.loads(out)["widgets"]
        self.assertEqual(len(widgets), 4)
        version = next(w for w in widgets if w["line"] == 6)
        self.assertEqual(version["stored_id"], "00000000308B9F61")
        self.assertEqual(version["prefab"], "00000000308B9F61")
        self.assertIsNone(version["derived_id"])
        self.assertIsNone(version["match"])
        self.assertEqual(version["note"], "unnamed")
        added = next(w for w in widgets if w["name"] == "added_text")
        self.assertEqual(added["stored_id"], "6ACB5888C22B23AC")
        self.assertIsNone(added["prefab"])
        self.assertIsNone(added["derived_id"])
        self.assertEqual(added["note"], "unnamed-ancestor")


class CollideTests(unittest.TestCase):
    def test_same_name_siblings_collide(self) -> None:
        code, out, err = run("collide", str(FIXTURES / "collision.layout"))
        self.assertEqual(code, 1, err)
        self.assertEqual(out.splitlines(), ["00000000CDEFDF47\t7:top; 9:top"])

    def test_no_collision(self) -> None:
        code, out, err = run("collide", str(FIXTURES / "name-keyed.layout"))
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "")


class ScanTests(unittest.TestCase):
    def make_root(self, tmp: str, broken: bool) -> Path:
        root = Path(tmp)
        (root / "sub").mkdir()
        shutil.copyfile(FIXTURES / "id-keyed.layout", root / "sub" / "a.layout")
        shutil.copyfile(FIXTURES / "name-keyed.layout", root / "b.layout")
        (root / "notes.txt").write_text("not a layout\n", encoding="utf-8")
        if broken:
            shutil.copyfile(FIXTURES / "broken.layout", root / "c.layout")
        return root

    def test_totals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run("scan", str(self.make_root(tmp, broken=False)))
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out.splitlines(),
            [
                "b.layout\tstored=0\tderived_match=0\tupper32_nonzero=0",
                "sub/a.layout\tstored=6\tderived_match=5\tupper32_nonzero=1",
                "TOTAL\tfiles=2\tstored=6\tderived_match=5\tupper32_nonzero=1\tparse_errors=0",
            ],
        )

    def test_json_totals_with_mixed_files_and_parse_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, broken=True)
            code, out, err = run("scan", str(root), "--json")
            self.assertEqual(code, 1, err)
            self.assertEqual(err, "")
            doc = json.loads(out)
            self.assertEqual(doc["files"], [
                {"path": "b.layout", "stored": 0, "derived_match": 0,
                 "upper32_nonzero": 0},
                {"path": "sub/a.layout", "stored": 6, "derived_match": 5,
                 "upper32_nonzero": 1},
            ])
            self.assertEqual(doc["total"], {
                "files": 2, "stored": 6, "derived_match": 5,
                "upper32_nonzero": 1, "parse_errors": 1,
            })
            self.assertEqual(len(doc["parse_errors"]), 1)
            self.assertEqual(doc["parse_errors"][0]["path"], "c.layout")

    def test_parse_error_exits_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run("scan", str(self.make_root(tmp, broken=True)))
        self.assertEqual(code, 1, err)
        lines = out.splitlines()
        self.assertTrue(lines[1].startswith("c.layout\tPARSE-ERROR\t"), lines[1])
        self.assertEqual(
            lines[-1],
            "TOTAL\tfiles=2\tstored=6\tderived_match=5\tupper32_nonzero=1\tparse_errors=1",
        )

    def test_missing_root_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run("scan", str(Path(tmp) / "missing"))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertNotEqual(err, "")

    @staticmethod
    def _reference_counts(roots):
        rows = widget_ids._build_rows(roots)
        stored = 0
        derived_match = 0
        upper32_nonzero = 0
        for row in rows:
            sid = row["stored_id"]
            if sid is not None:
                stored += 1
                if sid[:8] != "00000000":
                    upper32_nonzero += 1
            if row["match"] is True:
                derived_match += 1
        return stored, derived_match, upper32_nonzero

    @staticmethod
    def _expected_chain_calls(roots):
        rows = widget_ids._build_rows(roots)
        return [
            tuple(row["chain"])
            for row in rows
            if row["stored_id"] is not None and row["derived_id"] is not None
        ]

    def _run_scan_counting_chain(self, root):
        calls = []
        original = widget_ids.chain_id

        def counting(names):
            calls.append(tuple(names))
            return original(names)

        widget_ids.chain_id = counting
        try:
            code, out, err = run("scan", str(root), "--json")
        finally:
            widget_ids.chain_id = original
        return code, out, err, calls

    def test_scan_does_not_derive_name_keyed_layouts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(FIXTURES / "name-keyed.layout", root / "name.layout")
            code, out, err, calls = self._run_scan_counting_chain(root)
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertEqual(calls, [])
        doc = json.loads(out)
        self.assertEqual(doc["total"], {
            "files": 1, "stored": 0, "derived_match": 0,
            "upper32_nonzero": 0, "parse_errors": 0,
        })

    def test_scan_chain_calls_match_stored_derived_nodes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, broken=False)
            expected_files = []
            expected_calls = []
            for relative in ("b.layout", "sub/a.layout"):
                parsed = widget_ids._load_layout(
                    root / relative, str(root / relative)
                )
                stored, derived_match, upper32_nonzero = self._reference_counts(
                    parsed.roots
                )
                expected_files.append({
                    "path": relative,
                    "stored": stored,
                    "derived_match": derived_match,
                    "upper32_nonzero": upper32_nonzero,
                })
                expected_calls.extend(self._expected_chain_calls(parsed.roots))
            code, out, err, calls = self._run_scan_counting_chain(root)
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertGreater(len(calls), 0)
        self.assertEqual(calls, expected_calls)
        self.assertEqual(json.loads(out)["files"], expected_files)

    def test_scan_skips_crc_for_name_keyed_ancestor_of_stored_child(self) -> None:
        source = FIXTURES / "id-keyed.layout"
        parsed = widget_ids._load_layout(source, str(source))

        def drop_stored_id(node):
            if widget_ids._widget_name(node) == "StatusWindowWidget":
                node.name = "StatusWindowWidget"
                return True
            for child in node.children:
                if drop_stored_id(child):
                    return True
            return False

        self.assertTrue(any(drop_stored_id(root) for root in parsed.roots))
        reference = self._reference_counts(parsed.roots)
        expected_calls = self._expected_chain_calls(parsed.roots)
        self.assertNotIn(("StatusWindowWidget",), expected_calls)

        original_load = widget_ids._load_layout
        original_chain = widget_ids.chain_id
        calls = []

        def load_mutated(path, source_path):
            return parsed

        def counting(names):
            calls.append(tuple(names))
            return original_chain(names)

        widget_ids._load_layout = load_mutated
        widget_ids.chain_id = counting
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "ancestor.layout").write_text("", encoding="utf-8")
                code, out, err = run("scan", str(root), "--json")
        finally:
            widget_ids._load_layout = original_load
            widget_ids.chain_id = original_chain

        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertEqual(calls, expected_calls)
        self.assertNotIn(("StatusWindowWidget",), calls)
        doc = json.loads(out)
        self.assertEqual(doc["files"], [{
            "path": "ancestor.layout",
            "stored": reference[0],
            "derived_match": reference[1],
            "upper32_nonzero": reference[2],
        }])
        self.assertEqual(doc["total"], {
            "files": 1,
            "stored": reference[0],
            "derived_match": reference[1],
            "upper32_nonzero": reference[2],
            "parse_errors": 0,
        })

    def test_scan_counts_match_reference_for_parsed_fixtures(self) -> None:
        for fixture in (
            "name-keyed.layout", "id-keyed.layout",
            "variant.layout", "collision.layout",
        ):
            with self.subTest(fixture=fixture):
                source = FIXTURES / fixture
                parsed = widget_ids._load_layout(source, str(source))
                self.assertEqual(
                    widget_ids._scan_counts(parsed.roots),
                    self._reference_counts(parsed.roots),
                )

    def test_scan_counts_match_reference_for_unicode_names(self) -> None:
        source = FIXTURES / "id-keyed.layout"
        parsed = widget_ids._load_layout(source, str(source))
        renamed = False

        def rename(node):
            nonlocal renamed
            if widget_ids._widget_name(node) == "TemperatureLabel":
                node.attrs["Name"] = ["Temperature-中文-😀"]
                renamed = True
                return True
            for child in node.children:
                if rename(child):
                    return True
            return False

        for root in parsed.roots:
            if rename(root):
                break
        self.assertTrue(renamed)
        expected = self._reference_counts(parsed.roots)
        expected_calls = self._expected_chain_calls(parsed.roots)
        original = widget_ids.chain_id
        calls = []

        def counting(names):
            calls.append(tuple(names))
            return original(names)

        widget_ids.chain_id = counting
        try:
            actual = widget_ids._scan_counts(parsed.roots)
        finally:
            widget_ids.chain_id = original
        self.assertEqual(actual, expected)
        self.assertEqual(calls, expected_calls)
        self.assertIn(
            ("Temperature-中文-😀", "NamesListboxWidget", "StatusWindowWidget"),
            calls,
        )


    def test_scan_counts_skip_crc_below_deep_unnamed_stored_parent(self) -> None:
        depth = 128
        leaf_count = 1000
        leaves = "\n".join(
            f'TextWidgetClass "{{00000001{index:08X}}}" {{ Name "Leaf{index}" }}'
            for index in range(leaf_count)
        )
        body = (
            "FrameWidgetClass \"{123456789ABCDEF0}\" {\n"
            "{\n"
            f"{leaves}\n"
            "}\n"
            "}"
        )
        for level in range(depth - 1, -1, -1):
            body = (
                f"FrameWidgetClass Frame{level} {{\n"
                "{\n"
                f"{body}\n"
                "}\n"
                "}"
            )
        layout = (
            "FrameWidgetClass DeepRoot {\n"
            "{\n"
            f"{body}\n"
            "}\n"
            "}"
        )

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deep.layout"
            path.write_text(layout, encoding="utf-8")
            parsed = widget_ids._load_layout(path, str(path))

        expected = self._reference_counts(parsed.roots)
        self.assertEqual(expected, (leaf_count + 1, 0, leaf_count + 1))
        self.assertEqual(self._expected_chain_calls(parsed.roots), [])

        original = widget_ids.chain_id
        calls = []

        def counting(names):
            calls.append(tuple(names))
            return original(names)

        widget_ids.chain_id = counting
        try:
            actual = widget_ids._scan_counts(parsed.roots)
        finally:
            widget_ids.chain_id = original

        self.assertEqual(actual, expected)
        self.assertEqual(calls, [])


class ErrorTests(unittest.TestCase):
    def test_parse_error_exits_2(self) -> None:
        for command in ("derive", "collide"):
            with self.subTest(command=command):
                code, out, err = run(command, str(FIXTURES / "broken.layout"))
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("broken.layout", err)

    def test_missing_file_exits_2(self) -> None:
        code, out, err = run("derive", str(FIXTURES / "missing.layout"))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertNotEqual(err, "")



class CollisionGroupingParityTests(unittest.TestCase):
    @staticmethod
    def reference(rows):
        groups = {}
        for order, row in enumerate(rows):
            effective_id = row["effective_id"]
            if effective_id is not None:
                groups.setdefault(effective_id, []).append((order, row))
        collisions = []
        for effective_id, members in groups.items():
            if len(members) < 2:
                continue
            members.sort(key=lambda member: member[0])
            collisions.append({
                "id": effective_id,
                "widgets": [{"line": row["line"], "name": row["name"]}
                            for _, row in members],
                "order": members[0][0],
            })
        collisions.sort(key=lambda item: item["order"])
        return collisions

    def assert_parity(self, rows):
        import copy
        original = copy.deepcopy(rows)
        identities = [id(row) for row in rows]
        expected = self.reference(rows)
        actual = widget_ids._collisions(rows)
        self.assertEqual(json.dumps(actual, ensure_ascii=False),
                         json.dumps(expected, ensure_ascii=False))
        self.assertEqual(rows, original)
        self.assertEqual([id(row) for row in rows], identities)
        return actual

    def test_interleaved_empty_and_shared_rows(self):
        shared = {"effective_id": "A", "line": 100, "name": "Δ"}
        rows = [
            {"effective_id": None},
            {"effective_id": "", "line": 1, "name": "empty-first"},
            {"effective_id": "B", "line": 2, "name": "β-first"},
            {"effective_id": "A", "line": 3, "name": "α-first"},
            {"effective_id": "", "line": 4, "name": "空-second"},
            shared, {"effective_id": "C"},
            {"effective_id": "B", "line": 7, "name": "β-second"},
            shared, dict(shared),
        ]
        actual = self.assert_parity(rows)
        self.assertEqual([group["order"] for group in actual], [1, 2, 3])
        self.assertEqual([widget["line"] for widget in actual[2]["widgets"]],
                         [3, 100, 100, 100])

    def test_preserve_first_id_and_field_objects(self):
        def fresh(text):
            return "".join([text, "_", "non-interned-string-value"])
        rows = [{"effective_id": fresh("same"), "line": fresh("line"),
                 "name": fresh("name")} for _ in range(2)]
        self.assertIsNot(rows[0]["effective_id"], rows[1]["effective_id"])
        actual = self.assert_parity(rows)[0]
        self.assertIs(actual["id"], rows[0]["effective_id"])
        for row, widget in zip(rows, actual["widgets"]):
            self.assertIs(widget["line"], row["line"])
            self.assertIs(widget["name"], row["name"])

    def test_seeded_groups(self):
        import random
        for seed, length, unique_weight, pool_size in (
            (101, 150, .95, 12), (102, 150, .95, 12),
            (201, 150, .50, 16), (202, 150, .50, 16),
            (301, 150, .05, 5), (302, 150, .05, 5), (401, 12, .5, 4),
        ):
            with self.subTest(seed=seed):
                rng = random.Random(seed)
                pool = [""] + [f"pool-{i}-Ω" for i in range(pool_size - 1)]
                rows = []
                for i in range(length):
                    if rng.random() < .08:
                        row = {"effective_id": None}
                    else:
                        key = (f"unique-{i}-{rng.randrange(1 << 30)}-λ"
                               if rng.random() < unique_weight else rng.choice(pool))
                        row = {"effective_id": key, "line": i, "name": f"name-{i}-λ"}
                    rows.append(row)
                    if rng.random() < .05:
                        shared = rng.choice(rows)
                        rows.append(shared if rng.random() < .5 else dict(shared))
                self.assert_parity(rows)

    def test_malformed_records(self):
        for rows, exc in (
            ([{}], KeyError), ([None], TypeError),
            ([{"effective_id": []}], TypeError),
            ([{"effective_id": "A"}, {"line": 1}], KeyError),
            ([{"effective_id": "A"}, {"effective_id": "A"}], KeyError),
            ([{"effective_id": "A", "line": 1},
              {"effective_id": "A", "line": 2}], KeyError),
        ):
            with self.subTest(rows=rows):
                with self.assertRaises(exc) as old:
                    self.reference(rows)
                with self.assertRaises(exc) as new:
                    widget_ids._collisions(rows)
                self.assertEqual(old.exception.args, new.exception.args)

    def test_iteration_without_reindexing(self):
        class IterationOnlyList(list):
            def __getitem__(self, _):
                raise AssertionError("must not re-index rows")
        rows = [{"effective_id": "A", "line": 1, "name": "first"},
                {"effective_id": None}, {"effective_id": "B"},
                {"effective_id": "A", "line": 3, "name": "second"}]
        expected = self.reference(rows)
        self.assertEqual(widget_ids._collisions(iter(rows)), expected)
        self.assertEqual(widget_ids._collisions(IterationOnlyList(rows)), expected)
        self.assert_parity([])
        self.assert_parity([{"effective_id": "", "name": "unique"}])


class JsonEncodingTests(unittest.TestCase):
    def _invoke(self, encoding, *args):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = encoding
        return subprocess.run(
            [sys.executable, str(MODULE_PATH), *map(str, args), "--json"],
            cwd=TOOL_DIR, env=env, capture_output=True, check=False,
        )

    def _text(self, result, encoding):
        self.assertEqual(result.stderr, b"")
        return result.stdout.decode(encoding).replace("\r\n", "\n")

    def test_international_json_on_legacy_streams(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            layout = root / "\u4e2d\u6587\U0001f331.layout"
            layout.write_text(
                'FrameWidgetClass Root {\n'
                '    {\n'
                '        ButtonWidgetClass A {\n'
                '            Name "\u041a\u043d\u043e\u043f\u043a\u0430"\n'
                '        }\n'
                '        ButtonWidgetClass B {\n'
                '            Name "\u041a\u043d\u043e\u043f\u043a\u0430"\n'
                '        }\n'
                '    }\n'
                '}\n', encoding="utf-8"
            )
            for command, path, expected_rc in (
                ("derive", layout, 0), ("scan", root, 0), ("collide", layout, 1)
            ):
                utf8 = self._invoke("utf-8:strict", command, path)
                self.assertEqual(utf8.returncode, expected_rc, utf8.stderr)
                text = self._text(utf8, "utf-8")
                document = json.loads(text)
                self.assertEqual(text, json.dumps(document, ensure_ascii=False) + "\n")
                if command == "derive":
                    self.assertEqual(document["source"], str(layout))
                    self.assertEqual(
                        [w["name"] for w in document["widgets"]][-2:],
                        ["\u041a\u043d\u043e\u043f\u043a\u0430"] * 2,
                    )
                elif command == "scan":
                    self.assertEqual(document["root"], str(root))
                    self.assertEqual([f["path"] for f in document["files"]], [layout.name])
                else:
                    self.assertEqual(len(document["collisions"]), 1)
                    self.assertEqual(
                        [w["name"] for w in document["collisions"][0]["widgets"]],
                        ["\u041a\u043d\u043e\u043f\u043a\u0430"] * 2,
                    )
                for mode in ("strict", "replace", "backslashreplace"):
                    with self.subTest(command=command, mode=mode):
                        result = self._invoke("cp1252:" + mode, command, path)
                        self.assertEqual(result.returncode, expected_rc, result.stderr)
                        legacy = self._text(result, "cp1252")
                        self.assertTrue(legacy.isascii())
                        self.assertEqual(json.loads(legacy), document)

    def test_representable_payload_stays_literal(self):
        # Relative ASCII filename isolates output from temporary parent spelling.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            layout = root / "cafe.layout"
            layout.write_text(
                'FrameWidgetClass Root { Name "Caf\u00e9" }',
                encoding="utf-8"
            )
            env = os.environ.copy()
            texts = []
            for encoding in ("utf-8", "cp1252"):
                env["PYTHONIOENCODING"] = encoding + ":strict"
                result = subprocess.run(
                    [sys.executable, str(MODULE_PATH), "derive", "cafe.layout", "--json"],
                    cwd=root, env=env, capture_output=True, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                texts.append(self._text(result, encoding))
            self.assertEqual(texts[0], texts[1])
            self.assertIn("Caf\u00e9", texts[1])
            self.assertEqual(json.loads(texts[1])["widgets"][0]["name"], "Caf\u00e9")

    def test_scan_parse_errors_preserve_values_and_failure_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "\u4e2d\u6587\U0001f331.layout"
            path.write_text("FrameWidgetClass Root {", encoding="utf-8")
            utf8 = self._invoke("utf-8", "scan", root)
            self.assertEqual(utf8.returncode, 1)
            original = json.loads(self._text(utf8, "utf-8"))
            self.assertEqual(original["parse_errors"][0]["path"], path.name)
            for mode in ("strict", "replace", "backslashreplace"):
                with self.subTest(mode=mode):
                    result = self._invoke("cp1252:" + mode, "scan", root)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(json.loads(self._text(result, "cp1252")), original)


if __name__ == "__main__":
    unittest.main()
