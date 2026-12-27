#!/usr/bin/env python3
"""Opt-in check of numbered placeholders (%1, %2, %10, ...) in one DayZ stringtable CSV.

Translation targets are every column after the key except English and Original
(both are reference/authoring columns, never targets). The row reference is
the English cell when that column exists and the cell is non-empty, else the
Original cell when that column exists and the cell is non-empty. Each non-blank
target cell is compared with the reference as a multiset of textual %<digits>
tokens. Reordering passes; omissions, extras, duplicates and index changes
(including %1 vs %01) fail.

Rows whose English and Original cells are both blank have no reference: if any
target cell there contains a numbered token the table is rejected
(missing-reference, exit 2); otherwise the row is counted as unchecked.

Only textual numbered tokens are checked: not Enforce rendering, other printf
formats, literal-percent escaping, XML stringtables or existing installations.
Matching tokens are not proof of correct in-game behaviour. Blank ("") target
cells are skipped and counted; nothing is claimed about their runtime behaviour.

Pass --require-locale NAME (repeatable) to require a nonblank translation in
that locale column on every data row. Names match case-insensitively after
trimming. English and Original are references, not required locales.
This opt-in check does not change fallback or assess translation quality.

Exit: 0 clean, 1 placeholder mismatches, 2 malformed/incomplete table or input error.
"""
import argparse
import csv
import re
import sys
from collections import Counter

TOKEN = re.compile(r"%[0-9]+")


class TableError(Exception):
    pass


_START, _UNQ, _QUO, _QQ, _TAIL = range(5)

# One physical line whose every field is quoted, with "" for embedded quotes.
_QUOTED_LINE = re.compile(
    r'"[^"\r\n]*(?:""[^"\r\n]*)*"'
    r'(?:,"[^"\r\n]*(?:""[^"\r\n]*)*")*'
    r'(?:\r\n|\r|\n)'
)


def _quote_guard(lines):
    state, field, n = _START, 1, 0
    for line in lines:
        n += 1
        if type(line) is str and line.endswith(("\r", "\n")):
            if (state == _START and line.startswith('"')
                    and line.endswith(('"\r\n', '"\n', '"\r'))
                    and _QUOTED_LINE.fullmatch(line)):
                state, field = _START, 1
                yield line
                continue
            if '"' not in line:
                if state != _QUO:              # only an open quote can survive
                    state, field = _START, 1
                yield line
                continue
        for ch in line:
            if state == _QUO:                      # inside quoted text: anything goes
                if ch == '"':
                    state = _QQ
                continue
            if state == _QQ and ch == '"':         # "" doubled quote -> still quoted
                state = _QUO
                continue
            if ch == ",":                          # end of field (outside quotes)
                state, field = _START, field + 1
            elif ch in "\r\n":                     # end of record (outside quotes)
                state, field = _START, 1
            elif state == _START:
                state = _QUO if ch == '"' else _UNQ
            elif state == _UNQ:
                if ch == '"':
                    raise TableError(f"line {n}: field {field}: stray double quote in unquoted field")
            elif state == _QQ:
                # Text after a closing quote: leave it to csv strict mode
                # (",' expected after '\"'" -> csv.Error -> exit 2).
                state = _TAIL
            # _TAIL: ignore everything until the next ',' or end of line.
        yield line                                 # passed on unchanged
    # Quote still open at EOF: csv strict reports "unexpected end of data".


def fmt(tokens):
    # Lexicographic textual sort: no int conversion, keeps %1 and %01 distinct.
    return "[" + ", ".join(sorted(tokens.elements())) + "]"


def norm(header):
    return [h.strip().casefold() for h in header]


def col(names, wanted):
    return names.index(wanted, 1) if wanted in names[1:] else None


def require_locales(header, rows, requested):
    if not requested:
        return
    names = norm(header)
    required = {}
    for value in requested:
        name = value.strip().casefold()
        if not name:
            raise TableError("empty required locale")
        if name in ("english", "original"):
            raise TableError(f"required locale {ascii(value)} is a reference column")
        index = col(names, name)
        if index is None:
            raise TableError(f"missing required locale {ascii(value)}")
        required[index] = header[index]
    if not rows:
        raise TableError("--require-locale: CSV has no data rows")
    for line, row in rows:
        for index, label in required.items():
            if not row[index].strip():
                raise TableError(f"line {line}: key={ascii(row[0])} locale={ascii(label)} "
                                 "required translation is blank")


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(_quote_guard(fh), strict=True)
        header = next(reader, None)
        if not header:
            raise TableError("missing header row")
        names = norm(header)
        if "" in names:
            raise TableError("empty header name")
        dupes = sorted(n for n, c in Counter(names).items() if c > 1)
        if dupes:
            raise TableError(f"duplicate header names (case-insensitive, trimmed): {ascii(dupes)}")
        if col(names, "english") is None and col(names, "original") is None:
            raise TableError("header needs an 'english' or 'original' column")
        rows, seen = [], {}
        for row in reader:
            line = reader.line_num
            if len(row) != len(header):
                raise TableError(f"line {line}: {len(row)} cells, header has {len(header)}")
            if row[0] == "":
                raise TableError(f"line {line}: empty key")
            if row[0] in seen:
                raise TableError(f"line {line}: duplicate key {ascii(row[0])} (first on line {seen[row[0]]})")
            seen[row[0]] = line
            rows.append((line, row))
    return header, rows


def check(header, rows):
    names = norm(header)
    eng, orig = col(names, "english"), col(names, "original")
    targets = [i for i in range(1, len(header)) if i not in (eng, orig)]
    out, errors = [], []
    checked = blank = unchecked_rows = 0
    for line, row in rows:
        if eng is not None and row[eng] != "":
            ref = eng
        elif orig is not None and row[orig] != "":
            ref = orig
        else:
            ref = None
        row_blank = sum(1 for i in targets if row[i] == "")
        blank += row_blank
        if ref is None:
            tokened = [header[i] for i in targets if row[i] != "" and TOKEN.search(row[i])]
            if tokened:
                errors.append(
                    f"line {line}: key={ascii(row[0])} missing-reference: English and Original "
                    f"are blank but locale(s) {ascii(tokened)} contain numbered tokens"
                )
            else:
                unchecked_rows += 1
            continue
        want = Counter(TOKEN.findall(row[ref]))
        want_empty = not want
        for i in targets:
            if row[i] == "":
                continue
            checked += 1
            cell = row[i]
            if want_empty and type(cell) is str and '%' not in cell:
                continue
            got = Counter(TOKEN.findall(cell))
            if got != want:
                out.append(
                    f"line {line}: key={ascii(row[0])} locale={ascii(header[i])} "
                    f"actual={fmt(got)} expected={fmt(want)} "
                    f"missing={fmt(want - got)} extra={fmt(got - want)} reference={ascii(header[ref])}"
                )
    return out, errors, checked, blank, unchecked_rows


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Opt-in: compare numbered %N placeholders in one stringtable CSV.",
        epilog="Textual tokens only; no rendering, escaping, XML or installation checks. Exit 0/1/2.",
    )
    parser.add_argument("csv_path", help="path to one local stringtable CSV file")
    parser.add_argument("--require-locale", action="append", default=[], metavar="NAME",
                        help="require a nonblank translation in this locale (repeatable)")
    args = parser.parse_args(argv)
    try:
        header, rows = load(args.csv_path)
        require_locales(header, rows, args.require_locale)
    except (OSError, UnicodeDecodeError, csv.Error, TableError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    mismatches, errors, checked, blank, unchecked_rows = check(header, rows)
    if errors:
        # Malformed table: report every reference error, emit no mismatch output.
        for msg in errors:
            print(f"error: {msg}", file=sys.stderr)
        return 2
    for msg in mismatches:
        print(msg)
    print(f"{checked} cells checked, {len(mismatches)} placeholder mismatches, "
          f"{blank} blank cells skipped (not checked), "
          f"{unchecked_rows} rows unchecked (English and Original blank)")
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
