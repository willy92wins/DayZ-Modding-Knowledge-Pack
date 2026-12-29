from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock


TOOL_DIR = Path(__file__).resolve().parents[1]
UI_LAB_DIR = Path(__file__).resolve().parents[2] / "dayz-ui-lab"
for path in (TOOL_DIR, UI_LAB_DIR):
    value = str(path)
    if value not in sys.path:
        sys.path.insert(0, value)

from dayz_layout_viewer import viewer  # noqa: E402


FIXTURE = TOOL_DIR / "tests" / "fixtures" / "visible-zero.layout"

EXPECTED_VIEWPORTS = [
    ("1080p (16:9)", 1920, 1080),
    ("1440p (16:9)", 2560, 1440),
    ("Ultrawide (21:9)", 3440, 1440),
    ("720p (16:9)", 1280, 720),
]


def viewports_from_html(html: str) -> list[dict[str, Any]]:
    marker = "var VIEWPORTS = "
    start = html.index(marker) + len(marker)
    docs, _consumed = json.JSONDecoder().raw_decode(html[start:])
    return docs


def flatten(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for node in nodes:
        result.append(node)
        result.extend(flatten(node.get("children") or []))
    return result


def widget_named(docs: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for entry in docs:
        for node in flatten(entry["doc"]["roots"]):
            if node.get("name") == name:
                found.append(node)
    return found


class LayoutViewerTests(unittest.TestCase):
    def test_emits_html_for_fixture(self) -> None:
        html = viewer.build_preview_html(FIXTURE)
        self.assertTrue(html.startswith("<!doctype html>"))
        self.assertIn("DayZ layout preview", html)
        self.assertIn(FIXTURE.name, html)
        self.assertNotIn("\\Users\\", html)
        docs = viewports_from_html(html)
        hidden = widget_named(docs, "HiddenLabel")
        self.assertEqual(len(hidden), len(EXPECTED_VIEWPORTS))
        self.assertEqual(hidden[0]["attrs"]["text"], ["hidden-by-flag"])
        self.assertEqual(hidden[0]["attrs"]["color"], [1, 0, 0, 1])
        icon = widget_named(docs, "Icon")
        self.assertTrue(icon[0]["attrs"]["image0"][0].startswith("#(argb"))

    def test_preview_title_preserves_literal_basename_and_json(self) -> None:
        from html.parser import HTMLParser
        import shutil

        class TitleParser(HTMLParser):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.in_title = False
                self.parts = []

            def handle_starttag(self, tag, attrs):
                if tag == "title":
                    self.in_title = True

            def handle_endtag(self, tag):
                if tag == "title":
                    self.in_title = False

            def handle_data(self, data):
                if self.in_title:
                    self.parts.append(data)

        for name, encoded in (("Panel &copy;.layout", "Panel &amp;copy;.layout"),
                              ("Panel.layout", "Panel.layout")):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / name
                shutil.copyfile(FIXTURE, path)
                expected_docs = viewer.build_docs(path)
                html = viewer.build_preview_html(path)
                parsed = TitleParser()
                parsed.feed(html)
                parsed.close()
                self.assertEqual("".join(parsed.parts), name + " -- DayZ layout preview (v2)")
                self.assertEqual(viewports_from_html(html), expected_docs)
                self.assertTrue(all(entry["doc"]["source"]["path"] == name
                                    for entry in expected_docs))
                self.assertEqual(html, viewer.TEMPLATE.replace("__TITLE__", encoded).replace(
                    "/*__VIEWPORTS_JSON__*/", json.dumps(expected_docs, ensure_ascii=False)))

    def test_single_parse_preserves_complete_preview(self) -> None:
        parse = viewer.load_layout_parser()
        expected = [
            {"label": label, "width": width, "height": height,
             "doc": parse.parse_file(FIXTURE, canvas_width=width, canvas_height=height,
                                     source_path_override=FIXTURE.name).to_dict()}
            for label, width, height in EXPECTED_VIEWPORTS
        ]
        expected_html = viewer.TEMPLATE.replace("__TITLE__", FIXTURE.name).replace(
            "/*__VIEWPORTS_JSON__*/", json.dumps(expected, ensure_ascii=False))
        with mock.patch.object(parse, "parse_file", wraps=parse.parse_file) as build:
            self.assertEqual(viewer.build_preview_html(FIXTURE), expected_html)
        self.assertEqual(build.call_count, 1)

    def test_viewport_attribute_lists_remain_independent(self) -> None:
        docs = viewer.build_docs(FIXTURE)
        hidden = widget_named(docs, "HiddenLabel")
        hidden[0]["attrs"]["text"][0] = "changed"
        self.assertEqual(hidden[1]["attrs"]["text"], ["hidden-by-flag"])

    def test_four_viewports(self) -> None:
        html = viewer.build_preview_html(FIXTURE)
        docs = viewports_from_html(html)
        self.assertEqual(len(docs), 4)
        self.assertEqual(len(viewer.VIEWPORTS), 4)
        actual = [(entry["label"], entry["width"], entry["height"]) for entry in docs]
        self.assertEqual(actual, EXPECTED_VIEWPORTS)
        for label, width, height in EXPECTED_VIEWPORTS:
            self.assertIn(label, html)
            canvas = next(entry["doc"]["canvas"] for entry in docs if entry["label"] == label)
            self.assertEqual(canvas, {"width": width, "height": height})

    def test_visible_zero_is_not_shown(self) -> None:
        """v1 used `int(attr or 1)`, which turns authored 0 into 1."""
        html = viewer.build_preview_html(FIXTURE)
        self.assertIn(".hidden-w{display:none}", html)
        self.assertIn("g.visible?'':' hidden-w'", html)
        self.assertNotIn("or 1", viewer.build_preview_html.__code__.co_consts or ())
        source = (TOOL_DIR / "dayz_layout_viewer" / "viewer.py").read_text(encoding="utf-8")
        template = (TOOL_DIR / "dayz_layout_viewer" / "html_template.py").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("attr or 1", source)
        self.assertNotIn("or 1", source)
        self.assertNotIn("|| 1", template)
        self.assertNotIn("||1", template)

        docs = viewports_from_html(html)
        hidden_nodes = widget_named(docs, "HiddenLabel")
        shown_nodes = widget_named(docs, "ShownLabel")
        self.assertEqual(len(hidden_nodes), 4)
        self.assertEqual(len(shown_nodes), 4)
        for node in hidden_nodes:
            visible = node["geometry"]["visible"]
            self.assertIs(visible, False)
            self.assertNotEqual(visible, 1)
            self.assertEqual(node["attrs"]["visible"], [0])
        for node in shown_nodes:
            self.assertIs(node["geometry"]["visible"], True)

    def test_helper_and_cli_refuse_existing_input_alias(self) -> None:
        import errno
        import os
        import shutil

        for mode in ("direct", "relative", "hardlink"):
            for call in ("helper", "cli"):
                with self.subTest(mode=mode, call=call), tempfile.TemporaryDirectory() as temp_dir:
                    root = Path(temp_dir).resolve()
                    path = root / "source.layout"
                    shutil.copyfile(FIXTURE, path)
                    before = path.read_bytes()
                    if mode == "direct":
                        alias = path
                    elif mode == "relative":
                        (root / "nested").mkdir()
                        alias = root / "nested" / ".." / path.name
                    else:
                        alias = root / "alias.html"
                        try:
                            os.link(path, alias)
                        except (AttributeError, NotImplementedError) as exc:
                            self.skipTest(f"hard links unavailable: {exc}")
                        except OSError as exc:
                            unsupported = (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP)
                            if (exc.errno not in unsupported
                                    and getattr(exc, "winerror", None) not in (1, 50)):
                                raise
                            self.skipTest(f"hard links unsupported: {exc}")
                    if call == "helper":
                        with self.assertRaisesRegex(ValueError, "refusing to overwrite input layout"):
                            viewer.write_preview(path, alias)
                    else:
                        stdout, stderr = io.StringIO(), io.StringIO()
                        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                            result = viewer.main([str(path), "-o", str(alias)])
                        self.assertEqual(result, 1)
                        self.assertIn("refusing to overwrite input layout", stderr.getvalue())
                        self.assertEqual(stdout.getvalue(), "")
                    self.assertEqual(path.read_bytes(), before)
                    self.assertEqual(alias.read_bytes(), before)

    def test_distinct_preview_creation_and_replacement_are_unchanged(self) -> None:
        import shutil

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            path = root / "source.layout"
            shutil.copyfile(FIXTURE, path)
            before = path.read_bytes()
            expected = viewer.build_preview_html(path)
            out = root / "new" / "nested" / "preview.html"
            self.assertEqual(viewer.write_preview(path, out), out)
            expected_bytes = out.read_bytes()
            self.assertEqual(out.read_text(encoding="utf-8"), expected)
            out.write_text("old preview", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(viewer.main([str(path), "-o", str(out)]), 0)
            self.assertEqual(out.read_bytes(), expected_bytes)
            self.assertEqual(path.read_bytes(), before)

    def test_missing_and_invalid_source_diagnostics_remain_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            missing = root / "missing.layout"
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(viewer.main([str(missing)]), 2)
            self.assertIn("layout not found", stderr.getvalue())
            self.assertEqual(stdout.getvalue(), "")
            invalid = root / "invalid.layout"
            invalid.write_text("FrameWidgetClass Root {", encoding="utf-8")
            before = invalid.read_bytes()
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(viewer.main([str(invalid), "-o", str(invalid)]), 1)
            self.assertTrue(stderr.getvalue())
            self.assertNotIn("refusing to overwrite input layout", stderr.getvalue())
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual(invalid.read_bytes(), before)

    def test_cli_writes_preview_html(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            out_path = Path(temp_dir) / "out.preview.html"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = viewer.main([str(FIXTURE), "-o", str(out_path)])
            self.assertEqual(code, 0)
            self.assertTrue(out_path.is_file())
            html = out_path.read_text(encoding="utf-8")
            self.assertIn("var VIEWPORTS = ", html)
            self.assertIn("WROTE ", stdout.getvalue())
            self.assertIn("4 viewports", stdout.getvalue())
            self.assertNotIn(str(FIXTURE.resolve()), html)
