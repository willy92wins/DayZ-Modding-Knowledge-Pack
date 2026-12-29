from __future__ import annotations

import json
import sys

import pytest
from pathlib import Path

import packctl.api_index as api_index
from packctl.api_index import (
    _strip_comments_preserve_lines,
    build_index,
    query_index,
)


def codes(report: dict[str, object]) -> list[str]:
    return [str(item["code"]) for item in report["findings"]]


def write_corpus(root: Path) -> None:
    source = root / "scripts/test.c"
    source.parent.mkdir(parents=True)
    source.write_text(
        "class ActiveClass\n"
        "{\n"
        "    void ActiveMethod(int value);\n"
        "}\n"
        "// class CommentedClass {}\n"
        "/*\n"
        "void CommentedMethod();\n"
        "*/\n"
        "class First\n"
        "{\n"
        "    void SharedName();\n"
        "}\n"
        "class Second\n"
        "{\n"
        "    void SharedName(string value);\n"
        "}\n",
        encoding="utf-8",
        newline="\n",
    )


def test_active_commented_missing_and_collision_contract(tmp_path: Path) -> None:
    source_root = tmp_path / "vanilla"
    index_root = tmp_path / "index"
    write_corpus(source_root)

    report = build_index(
        source_root=source_root,
        includes=["scripts"],
        output_dir=index_root,
        source_id="vanilla",
        source_revision="rev-1",
        dayz_build="1.29.0.163451",
    )

    assert report["verdict"] == "PASS"
    assert len(query_index(index_root, "ActiveClass")["records"]) == 1
    assert len(query_index(index_root, "CommentedClass")["records"]) == 0
    assert len(query_index(index_root, "CommentedMethod")["records"]) == 0
    assert len(query_index(index_root, "DoesNotExist")["records"]) == 0
    collision = query_index(index_root, "SharedName")["records"]
    assert len(collision) == 2
    assert [record["container"] for record in collision] == ["First", "Second"]


def test_index_records_preserve_source_line_and_hash(tmp_path: Path) -> None:
    source_root = tmp_path / "vanilla"
    index_root = tmp_path / "index"
    write_corpus(source_root)
    build_index(
        source_root=source_root,
        includes=["scripts"],
        output_dir=index_root,
        source_id="vanilla",
        source_revision="rev-1",
        dayz_build="1.29.0.163451",
    )

    record = query_index(index_root, "ActiveMethod")["records"][0]

    assert record["line"] == 3
    assert record["relative_path"] == "scripts/test.c"
    assert len(record["record_hash"]) == 64
    assert record["signature"] == "void ActiveMethod(int value)"


def test_include_escape_fails_closed_without_reading_canary(
    tmp_path: Path,
) -> None:
    source_root = tmp_path / "vanilla"
    source_root.mkdir()
    canary = tmp_path / "canary.c"
    canary.write_text("class MustNotAppear {}\n", encoding="utf-8")
    index_root = tmp_path / "index"

    report = build_index(
        source_root=source_root,
        includes=["../canary.c"],
        output_dir=index_root,
        source_id="vanilla",
        source_revision="rev-1",
        dayz_build="1.29.0.163451",
    )

    assert codes(report) == ["API-PATH-ESCAPE"]
    assert "MustNotAppear" not in json.dumps(report)
    assert not (index_root / "index.jsonl").exists()


def test_query_build_mismatch_fails_closed(tmp_path: Path) -> None:
    source_root = tmp_path / "vanilla"
    index_root = tmp_path / "index"
    write_corpus(source_root)
    build_index(
        source_root=source_root,
        includes=["scripts"],
        output_dir=index_root,
        source_id="vanilla",
        source_revision="rev-1",
        dayz_build="1.29.0.163451",
    )

    report = query_index(
        index_root,
        "ActiveClass",
        expected_build="1.30.0.000000",
    )

    assert codes(report) == ["API-BUILD-MISMATCH"]
    assert report["records"] == []


def test_query_schema_mismatch_fails_closed(tmp_path: Path) -> None:
    source_root = tmp_path / "vanilla"
    index_root = tmp_path / "index"
    write_corpus(source_root)
    build_index(
        source_root=source_root,
        includes=["scripts"],
        output_dir=index_root,
        source_id="vanilla",
        source_revision="rev-1",
        dayz_build="1.29.0.163451",
    )

    report = query_index(index_root, "ActiveClass", expected_schema=2)

    assert codes(report) == ["API-SCHEMA-MISMATCH"]
    assert report["records"] == []


def _legacy_strip_comments_preserve_lines(text: str) -> str:
    output: list[str] = []
    index = 0
    block = False
    string_quote: str | None = None
    while index < len(text):
        char = text[index]
        next_char = text[index + 1] if index + 1 < len(text) else ""
        if block:
            if char == "*" and next_char == "/":
                output.extend((" ", " "))
                block = False
                index += 2
            else:
                output.append("\n" if char == "\n" else " ")
                index += 1
            continue
        if string_quote:
            output.append(char)
            if char == "\\" and next_char:
                output.append(next_char)
                index += 2
                continue
            if char == string_quote:
                string_quote = None
            index += 1
            continue
        if char in {'"', "'"}:
            string_quote = char
            output.append(char)
            index += 1
            continue
        if char == "/" and next_char == "*":
            output.extend((" ", " "))
            block = True
            index += 2
            continue
        if char == "/" and next_char == "/":
            while index < len(text) and text[index] != "\n":
                output.append(" ")
                index += 1
            continue
        output.append(char)
        index += 1
    return "".join(output)


def _strip_with_line_count(text: str) -> tuple[str, int]:
    target = _strip_comments_preserve_lines
    code = target.__code__
    count = 0
    previous = sys.gettrace()

    def trace(frame, event, arg):
        nonlocal count
        if frame.f_code is not code:
            return None
        if event == "line":
            count += 1
        return trace

    sys.settrace(trace)
    try:
        result = target(text)
    finally:
        sys.settrace(previous)
    return result, count


def test_strip_comments_plain_ordinary_run_is_batched_work() -> None:
    text = "class ActiveClass { void ActiveMethod(int value); }\n" * 1000

    result, line_events = _strip_with_line_count(text)

    assert result == text
    # Legacy per-character traversal executes thousands of loop iterations.
    # Exact-str batching handles this boundary-free run in one loop turn.
    assert line_events < 64


def test_strip_comments_preserve_lines_matches_legacy_on_lexical_edges() -> None:
    cases = [
        "",
        "void A() { int x = a / b; }\n",
        "int x = a /",
        "a / \"b\" / 'c'",
        "int x; // comment\nint y;",
        "int x; // comment",
        "a/*x\ny\r\nz*/b\n",
        "a/* unclosed\nb\n",
        "char c = '\\''; string s = \"a\\\"b\";\n",
        "string s = \"abc\\",
        "char c = 'abc\\",
        "class Café { string name = \"naïve\"; } // 注释\n",
        "a // x\r\nb\r\n",
        "a/*/b*/c",
        "\n\r\n",
        "//c\nordinary run / with slash\n",
    ]

    for text in cases:
        assert _strip_comments_preserve_lines(text) == _legacy_strip_comments_preserve_lines(text)


def test_strip_comments_preserve_lines_subclass_keeps_legacy_indexing() -> None:
    class CountingStr(str):
        calls = 0

        def __getitem__(self, index):
            if isinstance(index, slice):
                raise AssertionError("non-exact string took the slice fast path")
            type(self).calls += 1
            return super().__getitem__(index)

    expected = _legacy_strip_comments_preserve_lines("a / b // c\n")
    text = CountingStr("a / b // c\n")

    assert _strip_comments_preserve_lines(text) == expected
    assert CountingStr.calls >= len(text)


def test_strip_comments_preserve_lines_duck_typed_input_keeps_legacy_fallback() -> None:
    text = list("a / b // c\n")

    assert _strip_comments_preserve_lines(text) == _legacy_strip_comments_preserve_lines(text)


def test_ordinary_fixture_records_and_hashes_match_legacy_lexing(
    tmp_path: Path, monkeypatch
) -> None:
    source_root = tmp_path / "vanilla"
    write_corpus(source_root)
    optimized_root = tmp_path / "optimized"
    legacy_root = tmp_path / "legacy"

    report = build_index(
        source_root=source_root,
        includes=["scripts"],
        output_dir=optimized_root,
        source_id="vanilla",
        source_revision="rev-1",
        dayz_build="1.29.0.163451",
    )
    assert report["verdict"] == "PASS"

    monkeypatch.setattr(
        api_index,
        "_strip_comments_preserve_lines",
        _legacy_strip_comments_preserve_lines,
    )
    legacy_report = build_index(
        source_root=source_root,
        includes=["scripts"],
        output_dir=legacy_root,
        source_id="vanilla",
        source_revision="rev-1",
        dayz_build="1.29.0.163451",
    )
    assert legacy_report["verdict"] == "PASS"

    for name in (
        "ActiveClass",
        "ActiveMethod",
        "SharedName",
        "CommentedClass",
        "CommentedMethod",
    ):
        assert query_index(optimized_root, name)["records"] == query_index(
            legacy_root, name
        )["records"]


class _CountingPattern:
    def __init__(self, pattern: object) -> None:
        self._pattern = pattern
        self.match_calls = 0

    def match(self, line: str) -> object:
        self.match_calls += 1
        return self._pattern.match(line)


def write_counting_source(path: Path) -> None:
    path.parent.mkdir(parents=True)
    path.write_text(
        "int plainValue;\n"
        "int classifyCount;\n"
        "class Counted\n"
        "{\n"
        "    void CountedMethod(int value);\n"
        "}\n"
        "int cached = Read(1);\n"
        "void FreeMethod(int value);\n",
        encoding="utf-8",
        newline="\n",
    )


def test_scan_file_skips_class_regex_without_class_literal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "scripts/count.c"
    write_counting_source(source)
    class_counter = _CountingPattern(api_index.CLASS_PATTERN)
    method_counter = _CountingPattern(api_index.METHOD_PATTERN)
    monkeypatch.setattr(api_index, "CLASS_PATTERN", class_counter)
    monkeypatch.setattr(api_index, "METHOD_PATTERN", method_counter)

    records = api_index._scan_file(
        source,
        relative_path="scripts/count.c",
        source_revision="rev-count",
    )

    assert class_counter.match_calls == 2
    assert [record["symbol"] for record in records] == [
        "Counted",
        "CountedMethod",
        "FreeMethod",
    ]


def test_scan_file_skips_method_regex_without_open_paren(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "scripts/count.c"
    write_counting_source(source)
    class_counter = _CountingPattern(api_index.CLASS_PATTERN)
    method_counter = _CountingPattern(api_index.METHOD_PATTERN)
    monkeypatch.setattr(api_index, "CLASS_PATTERN", class_counter)
    monkeypatch.setattr(api_index, "METHOD_PATTERN", method_counter)

    records = api_index._scan_file(
        source,
        relative_path="scripts/count.c",
        source_revision="rev-count",
    )

    assert method_counter.match_calls == 3
    assert [record["symbol"] for record in records] == [
        "Counted",
        "CountedMethod",
        "FreeMethod",
    ]


def test_scan_file_ordinary_fixture_record_hash_line_parity(
    tmp_path: Path,
) -> None:
    source = tmp_path / "scripts/ordinary_fixture.c"
    source.parent.mkdir(parents=True)
    source.write_text(
        "// class CommentedOut { }\n"
        "class FixtureBase\n"
        "{\n"
        "    int classifyCount;\n"
        "    void FixtureBase()\n"
        "    {\n"
        "        if (m_Value > 0)\n"
        "        {\n"
        "            return ReadValue(1);\n"
        "        }\n"
        "    }\n"
        "    void DoWork(int count)\n"
        "    {\n"
        "        for (int i = 0; i < count; i++)\n"
        "        {\n"
        "        }\n"
        "    }\n"
        "}\n"
        "class FixtureChild\n"
        "{\n"
        "    class Nested\n"
        "    {\n"
        "        void NestedMethod()\n"
        "        {\n"
        "        }\n"
        "    }\n"
        "    void ChildMethod(string value)\n"
        "    {\n"
        "        while (value != \"\")\n"
        "        {\n"
        "        }\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
        newline="\n",
    )
    expected = [
        api_index._record_with_hash(
            {
                "symbol": "FixtureBase",
                "kind": "class",
                "container": "",
                "signature": "class FixtureBase",
                "relative_path": "scripts/ordinary_fixture.c",
                "line": 2,
                "source_revision": "rev-fixture",
            }
        ),
        api_index._record_with_hash(
            {
                "symbol": "FixtureBase",
                "kind": "method",
                "container": "FixtureBase",
                "signature": "void FixtureBase()",
                "relative_path": "scripts/ordinary_fixture.c",
                "line": 5,
                "source_revision": "rev-fixture",
            }
        ),
        api_index._record_with_hash(
            {
                "symbol": "DoWork",
                "kind": "method",
                "container": "FixtureBase",
                "signature": "void DoWork(int count)",
                "relative_path": "scripts/ordinary_fixture.c",
                "line": 12,
                "source_revision": "rev-fixture",
            }
        ),
        api_index._record_with_hash(
            {
                "symbol": "FixtureChild",
                "kind": "class",
                "container": "",
                "signature": "class FixtureChild",
                "relative_path": "scripts/ordinary_fixture.c",
                "line": 19,
                "source_revision": "rev-fixture",
            }
        ),
        api_index._record_with_hash(
            {
                "symbol": "Nested",
                "kind": "class",
                "container": "FixtureChild",
                "signature": "class Nested",
                "relative_path": "scripts/ordinary_fixture.c",
                "line": 21,
                "source_revision": "rev-fixture",
            }
        ),
        api_index._record_with_hash(
            {
                "symbol": "NestedMethod",
                "kind": "method",
                "container": "Nested",
                "signature": "void NestedMethod()",
                "relative_path": "scripts/ordinary_fixture.c",
                "line": 23,
                "source_revision": "rev-fixture",
            }
        ),
        api_index._record_with_hash(
            {
                "symbol": "ChildMethod",
                "kind": "method",
                "container": "FixtureChild",
                "signature": "void ChildMethod(string value)",
                "relative_path": "scripts/ordinary_fixture.c",
                "line": 27,
                "source_revision": "rev-fixture",
            }
        ),
    ]

    assert api_index._scan_file(
        source,
        relative_path="scripts/ordinary_fixture.c",
        source_revision="rev-fixture",
    ) == expected


@pytest.mark.parametrize("text", [
    "/**/" * 100,
    "/*x*/" * 100,
    "/*\n*/" * 100,
    "//x\n" * 100,
    "/*" + "decorative lamp" * 200 + "\r\n" + "plant" * 200 + "*/",
    "/*" + "abc\n" * 1000,
    "//" + "abc" * 1000,
    "\"/*quoted*/\" /* note */ '//' // tail\nnext",
    "/*/*/ /***/ /*/ ",
])
def test_comment_spans_match_legacy(text: str) -> None:
    assert _strip_comments_preserve_lines(text) == _legacy_strip_comments_preserve_lines(text)


def test_large_comment_spans_are_batched_work() -> None:
    text = "/*" + "decorative lamp" * 1000 + "\n*/\n" + "//" + "planter" * 1000
    masked, line_events = _strip_with_line_count(text)
    assert masked == _legacy_strip_comments_preserve_lines(text)
    assert line_events < 200


def test_comment_spans_keep_subclass_callbacks() -> None:
    class ObservedStr(str):
        def find(self, *args, **kwargs):
            raise AssertionError("subclass find must not be called")

        def startswith(self, *args, **kwargs):
            raise AssertionError("subclass startswith must not be called")

    text = ObservedStr("/*a\r\nb*/ /**/ //note\nnext")
    assert _strip_comments_preserve_lines(text) == _legacy_strip_comments_preserve_lines(text)


def test_comment_subclass_callback_trace_and_first_error_match_legacy() -> None:
    class Observed(str):
        def __new__(cls, text, fail_at):
            obj = super().__new__(cls, text)
            obj.calls = []
            obj.fail_at = fail_at
            return obj

        def __len__(self):
            self.calls.append(("len",))
            if len(self.calls) == self.fail_at:
                raise ValueError("controlled len")
            return super().__len__()

        def __getitem__(self, key):
            self.calls.append(("getitem", key))
            if len(self.calls) == self.fail_at:
                raise ValueError("controlled getitem")
            return super().__getitem__(key)

    def outcome(fn, text, fail_at):
        source = Observed(text, fail_at)
        try:
            result = ("ok", fn(source))
        except ValueError as exc:
            result = (type(exc).__name__, exc.args)
        return result, source.calls

    sample = "/*a\r\nb*/ /**/ //note\n\"/*quoted*/\""
    _, calls = outcome(_legacy_strip_comments_preserve_lines, sample, None)
    for fail_at in (None, *range(1, len(calls) + 1)):
        assert outcome(_strip_comments_preserve_lines, sample, fail_at) == outcome(
            _legacy_strip_comments_preserve_lines, sample, fail_at
        )
