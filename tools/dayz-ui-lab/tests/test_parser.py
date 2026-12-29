from __future__ import annotations

import importlib.util
import inspect
import json
import os
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[1] / "dayz_ui_lab" / "parse.py"
SPEC = importlib.util.spec_from_file_location("dayz_layout_phase1_parse", MODULE_PATH)
assert SPEC is not None
assert SPEC.loader is not None
parse = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = parse
SPEC.loader.exec_module(parse)


class Phase1ParserTests(unittest.TestCase):
    def test_multiroot_bom_block_comments_and_float_edges(self) -> None:
        text = """\ufeff/* block comment */
FrameWidgetClass Root {
    position .5 1.
    size 1 .25
    visible 0
    {
        TextWidgetClass Label {
            scriptclass "ViewBinding"
            "text halign" center
            text "Hello"
            {
                ScriptParamsClass {
                    Binding_Name "HeaderTitle"
                }
            }
        }
    }
}
FrameWidgetClass Other {
    {
    }
}
"""
        doc = parse.parse_text(text, source_path="fixture.layout", canvas_width=200, canvas_height=100)
        data = doc.to_dict()

        self.assertEqual(data["stats"]["rootCount"], 2)
        self.assertEqual(data["stats"]["widgetCount"], 3)
        self.assertEqual(data["stats"]["geometryWidgetCount"], 3)
        self.assertEqual(data["stats"]["renderedWidgetCount"], 1)
        self.assertEqual(data["stats"]["visualWidgetCount"], 1)
        self.assertEqual(data["stats"]["metadataCount"], 1)
        self.assertEqual(data["roots"][0]["geometry"]["raw"]["position"], [0.5, 1.0])
        self.assertFalse(data["roots"][0]["geometry"]["visible"])
        label = data["roots"][0]["children"][0]
        self.assertEqual(label["bindingName"], "HeaderTitle")
        self.assertEqual(label["attrs"]["text halign"], ["center"])

    def test_layout_json_snapshot_shape(self) -> None:
        text = """FrameWidgetClass Root {
    position 0 0
    size 100 50
    hexactpos 1
    vexactpos 1
    hexactsize 1
    vexactsize 1
    {
    }
}
"""
        doc = parse.parse_text(text, source_path="snapshot.layout", canvas_width=200, canvas_height=100)
        actual = json.loads(doc.to_json())
        expected = {
            "schemaVersion": 1,
            "generator": "renderer/parse.py phase1",
            "source": {"path": "snapshot.layout"},
            "canvas": {"width": 200, "height": 100},
            "renderState": {"mode": "raw-layout"},
            "stats": {
                "rootCount": 1,
                "nodeCount": 1,
                "widgetCount": 1,
                "geometryWidgetCount": 1,
                "renderedWidgetCount": 0,
                "visualWidgetCount": 0,
                "metadataCount": 0,
            },
            "roots": [
                {
                    "class": "FrameWidgetClass",
                    "name": "Root",
                    "source": {"line": 1, "column": 1},
                    "isMetadata": False,
                    "attrs": {
                        "position": [0, 0],
                        "size": [100, 50],
                        "hexactpos": [1],
                        "vexactpos": [1],
                        "hexactsize": [1],
                        "vexactsize": [1],
                    },
                    "children": [],
                    "geometry": {
                        "status": "resolved",
                        "notes": [],
                        "anchor": {"horizontal": "left_ref", "vertical": "top_ref"},
                        "flags": {
                            "hexactpos": 1,
                            "vexactpos": 1,
                            "hexactsize": 1,
                            "vexactsize": 1,
                        },
                        "position": {"x": 0.0, "y": 0.0},
                        "offset": {"x": 0.0, "y": 0.0},
                        "size": {"width": 100.0, "height": 50.0},
                        "raw": {"position": [0.0, 0.0], "size": [100.0, 50.0]},
                        "visible": True,
                        "ignorePointer": False,
                        "clipChildren": False,
                        "alpha": None,
                    },
                }
            ],
        }
        self.assertEqual(actual, expected)

    def test_plain_quoted_strings_preserve_value_and_coordinates(self) -> None:
        for text, value, length in (('"plain"', "plain", 7), ('""', "", 2),
                                    ('"a b \u03c0\U0001f332"', "a b \u03c0\U0001f332", 8),
                                    ('"a\r\u2028b"', "a\r\u2028b", 6)):
            with self.subTest(text=text):
                self.assertEqual([parse.Token("STR", value, 1, 1, 0),
                                  parse.Token("EOF", None, 1, length + 1, length)],
                                 parse.tokenize(text))

    def test_plain_string_fast_path_matches_legacy_and_complex_cases(self) -> None:
        class LegacyLayout(str):
            pass
        for text in ('"" "normal"', '"escaped \\" quote"', '"slash \\\\"',
                     '"escaped\\nvalue"', '"actual\nnewline"', '"joined"\\\n"next"',
                     '"x" // comment\n"y"', '"\r\u2028"'):
            with self.subTest(text=text):
                self.assertEqual(parse.tokenize(LegacyLayout(text), "fixture"),
                                 parse.tokenize(text, "fixture"))
        for text in ('"unterminated', '"unterminated escape\\', '"x"\\ ', '"escaped \\q"'):
            with self.subTest(text=text):
                errors = []
                for value in (LegacyLayout(text), text):
                    with self.assertRaises(parse.LayoutSyntaxError) as raised:
                        parse.tokenize(value, "fixture")
                    err = raised.exception
                    errors.append((str(err), err.token))
                self.assertEqual(errors[0], errors[1])

    def test_line_comment_stops_before_physical_lf_and_preserves_positions(self) -> None:
        cases = [
            ("//", [("EOF", None, 1, 3, 2)]),
            ("// a", [("EOF", None, 1, 5, 4)]),
            ("//a\r\nX", [("IDENT", "X", 2, 1, 5), ("EOF", None, 2, 2, 6)]),
            ("//a\rX\u2028Y\nZ", [("IDENT", "Z", 2, 1, 8), ("EOF", None, 2, 2, 9)]),
            ("//a\n//b\n{}", [("LBRACE", "{", 3, 1, 8), ("RBRACE", "}", 3, 2, 9),
                                ("EOF", None, 3, 3, 10)]),
            ('text "https://example" //c\n}', [("IDENT", "text", 1, 1, 0),
                ("STR", "https://example", 1, 6, 5), ("RBRACE", "}", 2, 1, 27),
                ("EOF", None, 2, 2, 28)]),
            ("/*x*/ //end", [("EOF", None, 1, 12, 11)]),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual([parse.Token(*item) for item in expected],
                                 parse.tokenize(text))

    def test_line_comment_preserves_subclass_scan_path(self) -> None:
        class LayoutText(str):
            def find(self, *args, **kwargs):
                raise AssertionError("line comments previously did not call find()")
        text = LayoutText("// ordinary comment\r\nWidget")
        self.assertEqual(parse.tokenize(str(text)), parse.tokenize(text))

    def test_whitespace_token_locations(self) -> None:
        text = " \ta\r\n  b\u00a0\u2003c\n"
        tokens = parse.tokenize(text, "ws.layout")
        self.assertEqual(
            [(t.kind, t.value, t.line, t.column, t.index) for t in tokens],
            [
                ("IDENT", "a", 1, 3, 2),
                ("IDENT", "b", 2, 3, 7),
                ("IDENT", "c", 2, 6, 10),
                ("EOF", None, 3, 1, 12),
            ],
        )
        # Only LF begins a new physical line; CR and Unicode line separator
        # are whitespace but still advance just one column each.
        text = "\n \r\u2028"
        self.assertEqual(parse.tokenize(text), [parse.Token("EOF", None, 2, 4, 4)])

    def test_whitespace_ordinary_layout_token_positions(self) -> None:
        text = "FrameWidgetClass R {\r\n\tposition 0 0\n}\n"
        tokens = parse.tokenize(text, "widget.layout")
        self.assertEqual(
            [(t.kind, t.value, t.line, t.column, t.index) for t in tokens],
            [
                ("IDENT", "FrameWidgetClass", 1, 1, 0),
                ("IDENT", "R", 1, 18, 17),
                ("LBRACE", "{", 1, 20, 19),
                ("IDENT", "position", 2, 2, 23),
                ("NUM", 0, 2, 11, 32),
                ("NUM", 0, 2, 13, 34),
                ("RBRACE", "}", 3, 1, 36),
                ("EOF", None, 4, 1, 38),
            ],
        )
        self.assertEqual(parse.parse_text(text).roots[0].name, "R")

    def test_error_reports_line_and_column(self) -> None:
        text = """FrameWidgetClass Root {
    position 0 0
"""
        with self.assertRaises(parse.LayoutSyntaxError) as raised:
            parse.parse_text(text, source_path="broken.layout")
        self.assertIn("broken.layout:3:1", str(raised.exception))

    def test_widgetclass_leaf_without_child_block_is_valid(self) -> None:
        text = """FrameWidgetClass Root {
    {
        TextWidgetClass Label {
            text "No child block"
        }
    }
}
"""
        doc = parse.parse_text(text, source_path="missing-child-block.layout")
        data = doc.to_dict()
        self.assertNotIn("diagnostics", data)
        self.assertFalse(doc.roots[0].children[0].has_child_block)

    def test_false_strict_child_block_contract_is_not_exposed(self) -> None:
        self.assertNotIn("strict_child_blocks", inspect.signature(parse.Parser).parameters)
        self.assertNotIn("strict_child_blocks", inspect.signature(parse.parse_text).parameters)
        self.assertNotIn("strict_child_blocks", inspect.signature(parse.parse_file).parameters)
        self.assertNotIn(
            "--strict-child-blocks",
            parse.build_arg_parser()._option_string_actions,
        )

class ContinuationTests(unittest.TestCase):
    # Measured in DayZDiag 1.29.163451 through the LF_UIProbe fixture:
    # ButtonWidget.GetText returned Length()==10 for both the LF and the CRLF
    # source, and the RPT rendered the join as CRLF in a file whose 49768 bytes
    # contain zero bare LF and zero lone CR. Ten characters is "Alpha" + one +
    # "Beta", and only a newline is written as CRLF, so the engine inserts
    # exactly one newline. It is not a bare concatenation, which would be nine.
    ENGINE_VALUE = "Alpha\nBeta"

    LF_SOURCE = (
        'FrameWidgetClass ProbeRoot {\n'
        '    {\n'
        '        ButtonWidgetClass ProbeButton {\n'
        '            text "Alpha"\\\n'
        '                "Beta"\n'
        '        }\n'
        '    }\n'
        '}\n'
    )

    def _text_of(self, source: str) -> str:
        doc = parse.parse_text(source, source_path="continuation.layout")
        return str(doc.roots[0].children[0].attrs["text"][0])

    def test_lf_and_crlf_sources_agree_with_the_engine_value(self) -> None:
        crlf_source = self.LF_SOURCE.replace("\n", "\r\n")
        self.assertNotEqual(crlf_source, self.LF_SOURCE)

        # parse_file reads with universal newlines, so a CRLF layout reaches the
        # tokenizer as LF; parse_text callers can still hand over raw CRLF.
        self.assertEqual(self._text_of(self.LF_SOURCE), self.ENGINE_VALUE)
        self.assertEqual(self._text_of(crlf_source), self.ENGINE_VALUE)
        self.assertEqual(len(self.ENGINE_VALUE), 10)

    def test_continuation_chains_across_more_than_two_fragments(self) -> None:
        source = (
            'FrameWidgetClass Root {\n'
            '    text "one"\\\n'
            '        "two"\\\n'
            '        "three"\n'
            '}\n'
        )
        doc = parse.parse_text(source, source_path="chain.layout")
        self.assertEqual(doc.roots[0].attrs["text"][0], "one\ntwo\nthree")

    def test_attributes_after_a_continuation_keep_parsing(self) -> None:
        source = (
            'FrameWidgetClass Root {\n'
            '    text "a"\\\n'
            '        "b"\n'
            '    size 10 20\n'
            '}\n'
        )
        doc = parse.parse_text(source, source_path="after.layout")
        self.assertEqual(doc.roots[0].attrs["text"][0], "a\nb")
        self.assertEqual(doc.roots[0].attrs["size"], [10, 20])

    def test_unobserved_continuation_shapes_fail_with_line_and_column(self) -> None:
        # A backslash is not universal whitespace: only the observed shape joins.
        cases = {
            "orphan": 'FrameWidgetClass R {\n    text \\ "x"\n}\n',
            "bare token after": 'FrameWidgetClass R {\n    text "a"\\\n    12\n}\n',
            "space before newline": 'FrameWidgetClass R {\n    text "a"\\ \n    "b"\n}\n',
            "end of file": 'FrameWidgetClass R {\n    text "a"\\\n',
            "blank line between": 'FrameWidgetClass R {\n    text "a"\\\n\n    "b"\n}\n',
        }
        for label, source in cases.items():
            with self.subTest(shape=label):
                with self.assertRaises(parse.LayoutSyntaxError) as raised:
                    parse.parse_text(source, source_path="negative.layout")
                message = str(raised.exception)
                self.assertIn("negative.layout:2:", message)
                self.assertRegex(
                    message,
                    r"Orphan line continuation|Line continuation must join",
                )

    def test_observed_in_string_escapes_still_decode(self) -> None:
        doc = parse.parse_text(
            'FrameWidgetClass R {\n'
            '    a "x\\ny"\n'
            '    b "q\\"q"\n'
            '    c "back\\\\slash"\n'
            '    d "tab\\there"\n'
            '    e "carriage\\rreturn"\n'
            '}\n',
            source_path="escapes.layout",
        )
        attrs = doc.roots[0].attrs
        self.assertEqual(attrs["a"][0], "x\ny")
        self.assertEqual(attrs["b"][0], 'q"q')
        self.assertEqual(attrs["c"][0], "back\\slash")
        self.assertEqual(attrs["d"][0], "tab\there")
        self.assertEqual(attrs["e"][0], "carriage\rreturn")

    def test_unknown_in_string_escape_fails_closed(self) -> None:
        # This used to be a silent substitution that dropped the backslash, so
        # "gui\layouts\f.edds" parsed as "guilayoutsf.edds" with no diagnostic.
        # The five pinned corpora carry zero in-string backslashes across their
        # 376 layouts, so tightening it cannot break an observed layout; the
        # corpus gate is what keeps that measured rather than assumed.
        cases = {
            "path separator": 'FrameWidgetClass R {\n    c "gui\\layouts\\f.edds"\n}\n',
            "unknown letter": 'FrameWidgetClass R {\n    c "a\\qb"\n}\n',
            "escaped newline": 'FrameWidgetClass R {\n    c "a\\\nb"\n}\n',
            "escaped space": 'FrameWidgetClass R {\n    c "a\\ b"\n}\n',
        }
        for label, source in cases.items():
            with self.subTest(shape=label):
                with self.assertRaises(parse.LayoutSyntaxError) as raised:
                    parse.parse_text(source, source_path="escapes.layout")
                message = str(raised.exception)
                self.assertIn("escapes.layout:2:", message)
                self.assertIn("Unknown string escape", message)


class InlineAttributeTests(unittest.TestCase):
    # TOOLS.md and layout-format.md F1: grouping values by physical line
    # collapsed this one-line widget into a single `position` attribute.

    def test_inline_attributes_are_split_by_arity_not_by_physical_line(self) -> None:
        text = (
            "ImageWidgetClass Bg { position 0 0 size 1 1 stretch 1 ignorepointer 1 { } }"
        )
        doc = parse.parse_text(text, source_path="inline.layout")
        attrs = doc.roots[0].attrs
        self.assertEqual(list(attrs.keys()), ["position", "size", "stretch", "ignorepointer"])
        self.assertEqual(attrs["position"], [0, 0])
        self.assertEqual(attrs["size"], [1, 1])
        self.assertEqual(attrs["stretch"], [1])
        self.assertEqual(attrs["ignorepointer"], [1])

    def test_inline_float_edges_stay_on_their_own_keys(self) -> None:
        text = "ImageWidgetClass Inline { position 0 0 size .5 -0.5 { } }"
        doc = parse.parse_text(text, source_path="ok_inline_widget.layout")
        attrs = doc.roots[0].attrs
        self.assertEqual(attrs["position"], [0, 0])
        self.assertEqual(attrs["size"], [0.5, -0.5])
        self.assertNotIn("size", attrs["position"])

    def test_quoted_keys_on_one_line_stay_separate(self) -> None:
        text = 'TextWidgetClass T { "text halign" center "text valign" center { } }\n'
        doc = parse.parse_text(text, source_path="quoted-inline.layout")
        attrs = doc.roots[0].attrs
        self.assertEqual(attrs["text halign"], ["center"])
        self.assertEqual(attrs["text valign"], ["center"])

    def test_unary_value_that_collides_with_another_key_stays_a_value(self) -> None:
        text = 'ImageWidgetClass Bg { "clamp mode" wrap wrap 1 { } }\n'
        doc = parse.parse_text(text, source_path="clamp-inline.layout")
        attrs = doc.roots[0].attrs
        self.assertEqual(attrs["clamp mode"], ["wrap"])
        self.assertEqual(attrs["wrap"], [1])

    def test_unknown_keys_inline_still_collapse_which_is_the_documented_bound(self) -> None:
        # Not an aspiration: the arity split covers ATTRIBUTE_ARITY and nothing
        # else. A key the table does not list falls back to physical-line
        # grouping, so two unknown keys on one line still merge. Pinned here so
        # the bound stated in TOOLS.md cannot drift away from the code.
        text = "ImageWidgetClass Bg { zzz_custom 0 0 yyy_other 1 1 { } }"
        doc = parse.parse_text(text, source_path="unknown-inline.layout")
        attrs = doc.roots[0].attrs
        self.assertEqual(list(attrs.keys()), ["zzz_custom"])
        self.assertEqual(attrs["zzz_custom"], [0, 0, "yyy_other", 1, 1])

    def test_known_key_arity_ends_the_run_before_an_unknown_key(self) -> None:
        text = "ImageWidgetClass Bg { position 0 0 zzz_custom 7 { } }"
        doc = parse.parse_text(text, source_path="mixed-inline.layout")
        attrs = doc.roots[0].attrs
        self.assertEqual(attrs["position"], [0, 0])
        self.assertEqual(attrs["zzz_custom"], [7])


class Phase1ParserPathTests(unittest.TestCase):
    def test_out_dir_preserves_layout_root_relative_path(self) -> None:
        root = Path("C:/layouts")
        out_dir = Path("C:/out")
        medium = Path("C:/layouts/inventory_new/medium/cargo_container.layout")
        narrow = Path("C:/layouts/inventory_new/narrow/cargo_container.layout")

        medium_out = out_dir / parse.layout_json_relative_path(medium, [root])
        narrow_out = out_dir / parse.layout_json_relative_path(narrow, [root])

        self.assertEqual(
            medium_out,
            Path("C:/out/inventory_new/medium/cargo_container.layout.json"),
        )
        self.assertEqual(
            narrow_out,
            Path("C:/out/inventory_new/narrow/cargo_container.layout.json"),
        )
        self.assertNotEqual(medium_out, narrow_out)

    def test_source_display_path_can_be_relative(self) -> None:
        root = Path("C:/layouts")
        layout = Path("C:/layouts/gui/day_z_hud.layout")
        self.assertEqual(parse.source_display_path(layout, root), "gui/day_z_hud.layout")



class CollectStatsTests(unittest.TestCase):
    def test_shared_nodes_and_key_order(self) -> None:
        child = parse.WidgetNode("TextWidgetClass", name="Label")
        root = parse.WidgetNode("FrameWidgetClass", children=[child, child])
        stats = parse.collect_stats([root, child])
        self.assertEqual(list(stats), [
            "rootCount", "nodeCount", "widgetCount", "geometryWidgetCount",
            "renderedWidgetCount", "visualWidgetCount", "metadataCount",
        ])
        self.assertEqual(stats, {
            "rootCount": 2, "nodeCount": 4, "widgetCount": 4,
            "geometryWidgetCount": 4, "renderedWidgetCount": 3,
            "visualWidgetCount": 3, "metadataCount": 0,
        })
        stats["nodeCount"] = -1
        self.assertEqual(parse.collect_stats([root, child])["nodeCount"], 4)

    def test_callbacks_and_initial_root_count(self) -> None:
        from unittest.mock import patch

        events = []
        first = parse.WidgetNode("Decor", name="first")
        second = parse.WidgetNode("Decor", name="second")
        roots = [first]

        def metadata(node):
            events.append(("meta", node.name))
            if node is first:
                roots.append(second)
            return True

        def widget(node):
            events.append(("widget", node.name))
            return False

        def rendered(node):
            events.append(("rendered", node.name))
            return True

        with patch.object(parse, "is_metadata_node", metadata), \
                patch.object(parse, "is_widget_node", widget), \
                patch.object(parse, "is_rendered_widget", rendered):
            result = parse.collect_stats(roots)
        self.assertEqual(events, [
            ("meta", "first"), ("widget", "first"), ("rendered", "first"),
            ("meta", "second"), ("widget", "second"), ("rendered", "second"),
        ])
        self.assertEqual(result, {
            "rootCount": 1, "nodeCount": 2, "widgetCount": 0,
            "geometryWidgetCount": 0, "renderedWidgetCount": 2,
            "visualWidgetCount": 2, "metadataCount": 2,
        })

    def test_classifier_truth_table(self) -> None:
        from itertools import product
        from unittest.mock import patch

        root = parse.WidgetNode("Decor")
        for meta, widget, rendered in product((False, True), repeat=3):
            with self.subTest(meta=meta, widget=widget, rendered=rendered):
                with patch.object(parse, "is_metadata_node", return_value=meta), \
                        patch.object(parse, "is_widget_node", return_value=widget), \
                        patch.object(parse, "is_rendered_widget", return_value=rendered):
                    result = parse.collect_stats([root])
                self.assertEqual(list(result.values()), [
                    1, 1, int(widget), int(widget), int(rendered),
                    int(rendered), int(meta),
                ])

    def test_classifier_exception_stops_callback_chain(self) -> None:
        from unittest.mock import patch

        names = ["is_metadata_node", "is_widget_node", "is_rendered_widget"]
        root = parse.WidgetNode("Decor")
        for failure in names:
            with self.subTest(failure=failure):
                calls = []
                error = ValueError(failure)

                def callback(name):
                    def invoke(node):
                        calls.append(name)
                        if name == failure:
                            raise error
                        return True
                    return invoke

                with patch.object(parse, names[0], callback(names[0])), \
                        patch.object(parse, names[1], callback(names[1])), \
                        patch.object(parse, names[2], callback(names[2])):
                    with self.assertRaises(ValueError) as raised:
                        parse.collect_stats([root])
                self.assertIs(raised.exception, error)
                self.assertEqual(calls, names[:names.index(failure) + 1])

    def test_recursion_error_does_not_change_limit(self) -> None:
        node = parse.WidgetNode("TextWidgetClass")
        node.children.append(node)
        limit = sys.getrecursionlimit()
        with self.assertRaises(RecursionError):
            parse.collect_stats([node])
        self.assertEqual(sys.getrecursionlimit(), limit)


class ParserOutputSafetyTests(unittest.TestCase):
    SOURCE = b"FrameWidgetClass Root {\n    position 0 0\n    size 1 1\n}\n"

    def _hardlink(self, source, alias):
        import errno
        import os
        try:
            os.link(source, alias)
        except (AttributeError, NotImplementedError) as exc:
            self.skipTest(f"hard links unavailable: {exc}")
        except OSError as exc:
            if (exc.errno not in (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP)
                    and getattr(exc, "winerror", None) not in (1, 50)):
                raise
            self.skipTest(f"hard links unsupported: {exc}")

    def test_explicit_output_alias_is_refused(self) -> None:
        import tempfile

        for mode in ("direct", "relative", "hardlink"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir).resolve()
                path = root / "a.layout"
                path.write_bytes(self.SOURCE)
                if mode == "direct":
                    out = path
                elif mode == "relative":
                    (root / "nested").mkdir()
                    out = root / "nested" / ".." / path.name
                else:
                    out = root / "alias.json"
                    self._hardlink(path, out)
                with self.assertRaisesRegex(SystemExit, "refusing to overwrite input layout"):
                    parse.main([str(path), "--out", str(out)])
                self.assertEqual(path.read_bytes(), self.SOURCE)
                self.assertEqual(out.read_bytes(), self.SOURCE)

    def test_batch_refuses_output_aliasing_later_input(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            a, b = root / "a.layout", root / "b.layout"
            for path in (a, b):
                path.write_bytes(self.SOURCE)
            out_dir = root / "output"
            out_dir.mkdir()
            alias = out_dir / "a.layout.json"
            self._hardlink(b, alias)
            with self.assertRaisesRegex(SystemExit, "refusing to overwrite input layout"):
                parse.main([str(a), str(b), "--layout-root", str(root), "--out-dir", str(out_dir)])
            self.assertEqual(a.read_bytes(), self.SOURCE)
            self.assertEqual(b.read_bytes(), self.SOURCE)
            self.assertEqual(alias.read_bytes(), self.SOURCE)
            self.assertFalse((out_dir / "b.layout.json").exists())

    def test_identity_errors_propagate_and_batch_checks_are_linear(self) -> None:
        import contextlib
        import io
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            inputs = [root / f"layout-{index}.layout" for index in range(8)]
            for path in inputs:
                path.write_bytes(self.SOURCE)
            out = root / "batch"
            with patch.object(parse, "_file_identity", wraps=parse._file_identity) as checked:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(parse.main([*(str(p) for p in inputs),
                                                "--layout-root", str(root), "--out-dir", str(out)]), 0)
                self.assertEqual(checked.call_count, 2 * len(inputs))
            with patch.object(parse, "_file_identity", side_effect=PermissionError("denied")):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(parse.main([str(inputs[0]), "--out", str(inputs[0]), "--check"]), 0)
                with self.assertRaises(PermissionError):
                    parse.main([str(inputs[0]), "--out", str(root / "not-created.json")])
            self.assertFalse((root / "not-created.json").exists())
            forbidden = root / "unwritable-output.json"
            original_identity = parse._file_identity
            seen = []

            def fail_output_identity(path):
                seen.append(path)
                if path == forbidden:
                    raise PermissionError("output stat denied")
                return original_identity(path)

            with patch.object(parse, "_file_identity", side_effect=fail_output_identity):
                with self.assertRaisesRegex(PermissionError, "output stat denied"):
                    parse.main([str(inputs[0]), "--out", str(forbidden)])
            self.assertEqual(seen, [inputs[0].resolve(), forbidden])
            self.assertFalse(forbidden.exists())
            self.assertTrue(all(path.read_bytes() == self.SOURCE for path in inputs))

    def test_valid_outputs_check_and_parser_errors_remain_unchanged(self) -> None:
        import contextlib
        import io
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            a, b = root / "a.layout", root / "b.layout"
            for path in (a, b):
                path.write_bytes(self.SOURCE)
            expected = parse.parse_file(a).to_json() + "\n"
            out = root / "preview.json"
            out.write_text("old", encoding="utf-8")
            self.assertEqual(parse.main([str(a), "--out", str(out)]), 0)
            self.assertEqual(out.read_text(encoding="utf-8"), expected)
            with contextlib.redirect_stdout(io.StringIO()) as capture:
                self.assertEqual(parse.main([str(a), "--out", str(a), "--check"]), 0)
            self.assertIn("OK ", capture.getvalue())
            self.assertEqual(a.read_bytes(), self.SOURCE)
            with contextlib.redirect_stdout(io.StringIO()) as capture:
                self.assertEqual(parse.main([str(a)]), 0)
            self.assertEqual(capture.getvalue(), expected)
            out_dir = root / "batch"
            with contextlib.redirect_stdout(io.StringIO()) as capture:
                self.assertEqual(parse.main([str(a), str(b), "--layout-root", str(root), "--out-dir", str(out_dir)]), 0)
            self.assertEqual(capture.getvalue().count("WROTE "), 2)
            self.assertEqual((out_dir / "a.layout.json").read_text(encoding="utf-8"), expected)
            self.assertEqual((out_dir / "b.layout.json").read_text(encoding="utf-8"), parse.parse_file(b).to_json() + "\n")
            bad = root / "bad.layout"
            bad.write_bytes(b"FrameWidgetClass Root {")
            for dest in (bad, root / "bad.json"):
                with self.assertRaises(parse.LayoutSyntaxError):
                    parse.main([str(bad), "--out", str(dest)])
            self.assertEqual(bad.read_bytes(), b"FrameWidgetClass Root {")
            self.assertEqual(a.read_bytes(), self.SOURCE)
            self.assertEqual(b.read_bytes(), self.SOURCE)



class CliEncodingTests(unittest.TestCase):
    def _invoke(self, root, encoding, *args):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = encoding
        return subprocess.run(
            [sys.executable, str(MODULE_PATH.resolve()), *map(str, args)],
            cwd=root, env=env, capture_output=True, check=False,
        )

    def _stdout(self, result, codec):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return result.stdout.decode(codec).replace("\r\n", "\n")

    def test_stdout_json_preserves_international_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = "\u4e2d\u6587\U0001f331.layout"
            (root / name).write_text(
                'FrameWidgetClass Root { Name "\u041a\u043d\u043e\u043f\u043a\u0430" }',
                encoding="utf-8",
            )
            expected = self._stdout(self._invoke(root, "utf-8:strict", name), "utf-8")
            document = json.loads(expected)
            self.assertIn(name, expected)
            self.assertIn("\u041a\u043d\u043e\u043f\u043a\u0430", expected)
            for mode in ("strict", "replace", "backslashreplace"):
                with self.subTest(mode=mode):
                    text = self._stdout(self._invoke(root, "cp1252:" + mode, name), "cp1252")
                    self.assertEqual(json.loads(text), document)

    def test_legacy_status_does_not_abort_or_corrupt_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = "\u4e2d\u6587\U0001f331.layout"
            second = "second.layout"
            for name in (first, second):
                (root / name).write_text(
                    'FrameWidgetClass Root { Name "Caf\u00e9" }', encoding="utf-8",
                )
            first_json = first + ".json"
            second_json = second + ".json"
            utf8_status = self._stdout(
                self._invoke(root, "utf-8:strict", first, second, "--layout-root", ".", "--out-dir", "utf8"),
                "utf-8",
            )
            utf8_check = self._stdout(
                self._invoke(root, "utf-8:strict", first, second, "--check"), "utf-8",
            )
            self.assertEqual(len(utf8_status.splitlines()), 2)
            self.assertEqual(len(utf8_check.splitlines()), 2)
            for mode in ("strict", "replace", "backslashreplace"):
                with self.subTest(mode=mode):
                    result = self._invoke(
                        root, "cp1252:" + mode, first, second,
                        "--layout-root", ".", "--out-dir", mode,
                    )
                    status = self._stdout(result, "cp1252")
                    expected_status = utf8_status.replace("utf8", mode)
                    self.assertEqual(status, expected_status.encode("cp1252", "backslashreplace").decode("cp1252"))
                    for name in (first_json, second_json):
                        self.assertEqual((root / mode / name).read_bytes(), (root / "utf8" / name).read_bytes())
                    check = self._stdout(
                        self._invoke(root, "cp1252:" + mode, first, second, "--check"), "cp1252",
                    )
                    self.assertEqual(check, utf8_check.encode("cp1252", "backslashreplace").decode("cp1252"))

    def test_single_file_and_representable_output_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = "cafe.layout"
            (root / name).write_text(
                'FrameWidgetClass Root { Name "Caf\u00e9" }', encoding="utf-8",
            )
            a = self._stdout(self._invoke(root, "utf-8:strict", name), "utf-8")
            b = self._stdout(self._invoke(root, "cp1252:strict", name), "cp1252")
            self.assertEqual(a, b)
            self.assertIn("Caf\u00e9", b)
            original = None
            for encoding in ("utf-8", "cp1252"):
                result = self._invoke(root, encoding + ":strict", name, "--out", encoding + ".json")
                self.assertEqual(self._stdout(result, encoding), "")
                data = (root / (encoding + ".json")).read_bytes()
                if original is None:
                    original = data
                else:
                    self.assertEqual(data, original)


if __name__ == "__main__":
    unittest.main()
