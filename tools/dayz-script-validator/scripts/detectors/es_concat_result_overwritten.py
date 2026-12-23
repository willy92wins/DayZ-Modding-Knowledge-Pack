import collections
import functools
import re

from detectors.es_cast_unrelated_types import (
    FileScopes,
    Hierarchy,
    _argument_type,
)
from detectors.es_protected_method_cross_class import _CALL_RE
from detectors.es_proto_argument_downcast import (
    ClassBodies,
    _body_classes,
    _brackets,
    _closing,
    _inherited_member,
    _vanilla_index,
)
from detectors.es_script_argument_downcast import (
    _BARE_CALL_RE,
    _global_names,
    _preceded_by_a_name,
    _vanilla_global_names,
)
from detectors.es_variable_named_as_type import module_rank, usable_vanilla_key
from shared.dead_branches import line_branches, line_tests, tests_agree


ES_CONCAT_RESULT_OVERWRITTEN_RULE_ID = "ES-CONCAT-RESULT-OVERWRITTEN"


# claim: CLAIM-ENFORCE-CONCAT-RESULT-OVERWRITTEN
# `F(a) + G(b)` where G calls F again inside: the text that the first F
# returned is lost and another one comes out in its place. It compiles, and
# nothing is reported when it runs. Found on 2026-12-22 in a mod's event log,
#
#   string fields = TextField("uid", uid) + GroupFields(groupID, uid);
#
# with `protected static string TextField(string, string)` and a GroupFields
# that returns `TextField("group", ...) + TextField("by", ...)`: the lines
# had no "uid" and had "group" twice. Measured the same day on a DayZDiag
# 1.30.164484 server, with static script functions that return a string, One
# giving "[" + text + "]":
#
#   One("a") + SameInside("b")    [b][b][z]    returns One(b) + One("z")
#   One("a") + SplitInside("b")   [z][b][z]    keeps both in variables first
#   One("a") + One("b")           right
#   One("a") + OtherInside("b")   right        calls another function only
#   either text kept in a variable before the sum: right
#
# In every one of them, and in the mod, the sum was the whole value of an
# assignment. So that shape is FAIL: `x = F(a) + G(b);` with a static F that
# takes parameters and that G calls directly. The sum anywhere else in a
# statement (returned, compared, in an argument list, with more added after
# it), an F that is not static, an F without parameters (both calls often
# return the same text, and then nothing is wrong in the result) and a G
# that reaches F only through other functions are WARN: nobody measured
# them. Why the text is lost is not known.
#
# Not judged, because it is not measured: a function of the engine (`proto`),
# another return type, two calls in an argument list, and a call in an
# argument of either one. Nor is a sum with anything before F or between the
# two calls. There the first text was right in the logs of 1.30.164423 and
# 1.30.164484 servers and clients (six events, 256 lines), in a sum of
# vanilla's (4_world/systems/inventory/dayzplayerinventory.c:319):
#
#   "[wpnfsm] " + Object.GetDebugName(...) + " warning ..." + e.DumpToString()
#
# where DumpToString calls Object.GetDebugName twice, each in its own
# statement (4_world/entities/firearms/fsm/events.c:62-68).
#
# Judged only when everything is known, otherwise skipped without a word:
#   - the two calls are the whole operands of one `+`, and the first one
#     starts its sum: what precedes it is `return` or one of `=(,[{&|`.
#     Strings are blanked, so a literal beside a `+` leaves it without an
#     operand there, and so does a directive;
#   - each call is `F(`, `this.F(`, `Class.F(` or `name.F(`, with name typed
#     as ES-SCRIPT-ARGUMENT-DOWNCAST types a receiver. `super.F(`, any other
#     receiver, and a call without one whose name is also a global function
#     (declared outside every class body) are skipped, and so is a call to a
#     global function;
#   - the function is the one of the nearest class up the `extends` chain
#     that declares the name on a line that compiles (modded included), with
#     one parameter list there and in every class above that can be
#     followed, and no `proto` there. A chain that cannot be followed
#     further up is no obstacle: DayZ declares Man more than once, and every
#     PlayerBase mod is below it;
#   - both functions are declared `string`, with no template or array;
#   - G calls F in every one of its bodies, or calls a function that does,
#     with each call read as above. Bodies and calls on lines that never
#     compile, or never together with the sum (shared/dead_branches.py), do
#     not count. F itself is no G: a function that calls itself is not
#     measured.

# Between two calls. Strings are blanked with their quotes, so
# `F(a) + "x" + G(b)` holds no `)`, `+` and name in a row.
_SUM_RE = re.compile(r"\)\s*\+\s*(?=[A-Za-z_])")
_STRING_FUNCTION_RE = re.compile(r"(?:\A|[\s\]])string\s+\w+\s*\Z")
_STATIC_RE = re.compile(r"\bstatic\b")
_NO_PARAMETERS_RE = re.compile(r"\(\s*\)")
# What may stand before the first operand of a sum.
_BEFORE_A_SUM_RE = re.compile(r"(?:[=(,\[{&|]|\breturn)\Z")
# A plain `=`: not `==`, `!=`, `<=`, `>=` or `+=`.
_ASSIGNED_RE = re.compile(r"[\w\]]\s*=\Z")
# What makes the call before it only a part of the operand.
_AFTER_A_PART = (".", "[")
_BODY_RE = re.compile(r"\s*\{")

_MEASURED = (
    "DayZDiag 1.30.164484: One(a) + SameInside(b), which returns One(b) + "
    "One(z), gave [b][b][z] where [a][b][z] was due"
)
_FIX = (
    "Keep the text of either call in a variable before the sum, as in "
    "'string tail = {second}(...);' and then '{first}(...) + tail'."
)

ES_CONCAT_RESULT_OVERWRITTEN_MESSAGE = (
    "[FAIL] {rel_path} line {line}: '{first}(...) + {second}(...)': {outer} "
    "calls {inner} again inside. The text of the first {first}(...) is then "
    "lost: another call's text comes out in its place, and nothing reports "
    "it (" + _MEASURED + "). " + _FIX
)
ES_CONCAT_RESULT_OVERWRITTEN_WARN_MESSAGE = (
    "[WARN] {rel_path} line {line}: '{first}(...) + {second}(...)': {outer} "
    "{reaches}. A sum like this one lost the text of its first call, and "
    "nothing reported it (" + _MEASURED + "). This one may be right, because "
    "this is not measured: {unmeasured}. " + _FIX
)


# One call: the offset it starts at (its receiver's, if any), the receiver or
# None, the name and the offset of its `(`.
_Call = collections.namedtuple("_Call", "at recv name open_at")


def _calls(text, start, end):
    """The calls between two offsets, those without a receiver first."""
    for match in _BARE_CALL_RE.finditer(text, start, end):
        yield _Call(match.start(), None, match.group("method"), match.end() - 1)
    for match in _CALL_RE.finditer(text, start, end):
        yield _Call(
            match.start(), match.group("recv"), match.group("method"),
            match.end() - 1,
        )


def _sums(text):
    """(first call, second call, whether their sum is the whole value of an
    assignment) of each `+` whose operands are one call each, the first one
    starting its sum."""
    if _SUM_RE.search(text) is None:
        return []
    closes, _marks = _brackets(text)
    starts, ends = {}, {}
    # The receiver's call comes last: `x . F(` also reads as `F(`.
    for call in _calls(text, 0, len(text)):
        if call.open_at in closes:
            starts[call.at] = call
            ends[closes[call.open_at]] = call
    sums = []
    for match in _SUM_RE.finditer(text):
        first, second = ends.get(match.start()), starts.get(match.end())
        if first is None or second is None:
            continue
        # The last line of code before the sum, and the character after it.
        before = text[:first.at].rstrip().rpartition("\n")[2]
        after = text[closes[second.open_at] + 1:].lstrip()[:1]
        if _BEFORE_A_SUM_RE.search(before) and after not in _AFTER_A_PART:
            assigned = _ASSIGNED_RE.search(before) is not None and after == ";"
            sums.append((first, second, assigned))
    return sums


class _Source:
    """One file of the trees, with what resolving its calls takes, each part
    read when first asked."""

    def __init__(self, text, rank):
        self.text = text
        self.rank = rank

    @functools.cached_property
    def scopes(self):
        return FileScopes(self.text)

    @functools.cached_property
    def around(self):
        return line_branches(self.text)

    @functools.cached_property
    def tests(self):
        return line_tests(self.text)

    @functools.cached_property
    def body_classes(self):
        return _body_classes(self.text)


class _Function:
    """A script function: the class that declares it, its name and its
    declarations there, as (source, offset of its start, offset of its `(`)."""

    def __init__(self, owner, name, declarations):
        self.key = owner, name
        self.declarations = declarations

    def __str__(self):
        return "%s.%s" % self.key

    def _every_head(self, pattern):
        return all(
            pattern.search(source.text[start:open_at])
            for source, start, open_at in self.declarations
        )

    @functools.cached_property
    def returns_a_string(self):
        return self._every_head(_STRING_FUNCTION_RE)

    @functools.cached_property
    def is_static(self):
        return self._every_head(_STATIC_RE)

    @functools.cached_property
    def has_parameters(self):
        # One parameter list in every declaration (_Functions._find()).
        source, _start, open_at = self.declarations[0]
        return _NO_PARAMETERS_RE.match(source.text, open_at) is None


class _Functions:
    """The script functions of the addon, the --external-scripts roots and the
    vanilla tree, and what each one calls."""

    def __init__(self, addon_sources, external_sources, vanilla_root):
        self.hierarchy = Hierarchy()
        self.bodies = ClassBodies()
        self.global_names = set()
        self._sources = {}
        self._found = {}
        self._read = {}
        vanilla_key = usable_vanilla_key(vanilla_root)
        if vanilla_key is not None:
            hierarchy, bodies = _vanilla_index(vanilla_key)
            self.hierarchy.declarations = {
                name: list(entries)
                for name, entries in hierarchy.declarations.items()
            }
            self.hierarchy.definitions.merge(hierarchy.definitions)
            self.hierarchy.not_classes |= hierarchy.not_classes
            self.bodies.extend(bodies)
            self.global_names.update(_vanilla_global_names(vanilla_key))
        for rel_path, text in list(addon_sources) + list(external_sources or []):
            self.hierarchy.add_source(text)
            self.bodies.add_source(text, module_rank(rel_path))
            self.global_names.update(_global_names(text))

    def source(self, text, rank):
        """The one _Source of a text that a ClassBodies holds."""
        if id(text) not in self._sources:
            self._sources[id(text)] = _Source(text, rank)
        return self._sources[id(text)]

    def find(self, cls, name):
        """The script function that a call to `name` on cls reaches, or None."""
        if (cls, name) not in self._found:
            self._found[cls, name] = self._find(cls, name)
        return self._found[cls, name]

    def _find(self, cls, name):
        function = parameters = None
        seen = set()
        while cls is not None and cls not in seen:
            seen.add(cls)
            bodies = self.bodies.bodies.get(cls, ())
            if any(methods is None for _rank, _lines, _span, methods in bodies):
                break
            found = [
                (proto, listed, (self.source(lines.text, rank), start, open_at))
                for rank, lines, _span, methods in bodies
                for proto, listed, start, open_at in methods.get(name, ())
                if lines.blocks(open_at) is not None
            ]
            lists = {listed for _proto, listed, _declaration in found}
            if function is not None:
                if not lists <= parameters:
                    return None
            elif found:
                if len(lists) != 1 or any(proto for proto, _l, _d in found):
                    return None
                parameters = lists
                function = _Function(cls, name, [d for _p, _l, d in found])
            parents = {
                parent
                for modded, parent, _templated in self.hierarchy.declarations.get(
                    cls, ()
                )
                if not modded
            }
            cls = parents.pop() if len(parents) == 1 else None
        return function

    def called(self, source, call):
        """The script function that a call of a source reaches, or None."""
        text, scopes = source.text, source.scopes
        if _preceded_by_a_name(text, call.at):
            return None
        if call.recv in (None, "this"):
            if call.recv is None and call.name in self.global_names:
                return None
            enclosing = scopes.class_body(call.at)
            cls = source.body_classes.get(enclosing[0]) if enclosing else None
        elif call.recv in self.bodies.bodies:
            cls = call.recv
        elif scopes.method(scopes.line(call.at)) is None:
            return None
        else:
            cls = _argument_type(
                text, scopes, call.recv, call.at,
                functools.partial(
                    _inherited_member, self.hierarchy, self.bodies,
                    source.body_classes, source.rank, text,
                ),
                source.around,
            )
        return self.find(cls, call.name) if cls else None

    def _bodies_of(self, function):
        """[(tests, [(tests, function), ...]), ...]: for each body, the tests
        its declaration compiles under (line_tests()) and the calls it holds,
        each with the tests of its line."""
        if function.key in self._read:
            return self._read[function.key]
        read = self._read[function.key] = []
        for source, _start, open_at in function.declarations:
            text, scopes = source.text, source.scopes
            calls = []
            close_at = _closing(text, open_at, "(", ")")
            brace = None if close_at is None else _BODY_RE.match(text, close_at + 1)
            end = None if brace is None else _closing(text, brace.end() - 1, "{", "}")
            for call in _calls(text, brace.end(), end) if end is not None else ():
                line = scopes.line(call.at)
                called = None if line in scopes.dead else self.called(source, call)
                if called is not None:
                    calls.append((source.tests[line], called))
            read.append((source.tests[scopes.line(open_at)], calls))
        return read

    def _callees(self, function, tests):
        """The functions that every body of `function` calls, among the bodies
        and the calls that compile with a line under `tests`."""
        common = None
        for body_tests, calls in self._bodies_of(function):
            if not tests_agree(tests, body_tests):
                continue
            called = {
                callee.key: callee for call_tests, callee in calls
                if tests_agree(tests, call_tests)
            }
            common = called if common is None else {
                key: callee for key, callee in common.items() if key in called
            }
        return (common or {}).values()

    def path(self, function, target, tests):
        """[function, ..., target], the shortest way one reaches the other by
        calls that compile with a line under `tests`, or None."""
        waiting = collections.deque([[function]])
        seen = {function.key}
        while waiting:
            path = waiting.popleft()
            for callee in self._callees(path[-1], tests):
                if callee.key == target.key:
                    return path + [callee]
                if callee.key not in seen:
                    seen.add(callee.key)
                    waiting.append(path + [callee])
        return None


def _written(call):
    return call.name if call.recv is None else call.recv + "." + call.name


def check_es_concat_result_overwritten(addon_sources, external_sources, vanilla_root):
    """addon_sources / external_sources: lists of (rel_path, stripped_source).

    Returns (errors, warnings).
    """
    candidates = [
        (rel_path, text, _sums(text)) for rel_path, text in addon_sources
    ]
    if not any(sums for _rel_path, _text, sums in candidates):
        return [], []
    functions = _Functions(addon_sources, external_sources, vanilla_root)
    errors = []
    warnings = []
    for rel_path, text, sums in candidates:
        source = functions.source(text, module_rank(rel_path))
        for first, second, assigned in sums:
            line = source.scopes.line(first.at)
            if line in source.scopes.dead:
                continue
            inner = functions.called(source, first)
            outer = functions.called(source, second)
            if inner is None or outer is None or inner.key == outer.key:
                continue
            if not (inner.returns_a_string and outer.returns_a_string):
                continue
            path = functions.path(outer, inner, source.tests[line])
            if path is None:
                continue
            unmeasured = [
                what for what, there in (
                    ("a sum that is not the whole value of an assignment", not assigned),
                    ("a function that is not static", not inner.is_static),
                    ("a function without parameters", not inner.has_parameters),
                    ("a call through another function", len(path) > 2),
                ) if there
            ]
            finding = {
                "check": ES_CONCAT_RESULT_OVERWRITTEN_RULE_ID,
                "file": rel_path,
                "line": line,
                "message": "",
                "severity": "WARN" if unmeasured else "FAIL",
                "rule_id": ES_CONCAT_RESULT_OVERWRITTEN_RULE_ID,
            }
            words = {
                "rel_path": rel_path, "line": line, "first": _written(first),
                "second": _written(second), "outer": outer, "inner": inner,
            }
            if not unmeasured:
                finding["message"] = ES_CONCAT_RESULT_OVERWRITTEN_MESSAGE.format(**words)
                errors.append(finding)
                continue
            finding["message"] = ES_CONCAT_RESULT_OVERWRITTEN_WARN_MESSAGE.format(
                reaches=(
                    "calls %s again inside" % inner if len(path) == 2
                    else "reaches %s again inside, through %s"
                    % (inner, " > ".join(map(str, path[1:-1])))
                ),
                unmeasured=", ".join(unmeasured),
                **words
            )
            warnings.append(finding)
    return errors, warnings
