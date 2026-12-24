import functools
import pathlib
import re

from detectors.es_cast_unrelated_types import (
    FileScopes,
    Hierarchy,
    _after_a_label,
)
from detectors.es_proto_argument_downcast import (
    ClassBodies,
    _STRING_RE,
    _arguments,
    _body_classes,
    _brackets,
    _closing,
    _vanilla_index,
)
from detectors.es_script_argument_downcast import (
    _BARE_CALL_RE,
    _WORD_TAIL_RE,
    _global_names,
    _preceded_by_a_name,
    _script_method,
    _vanilla_global_names,
)
from detectors.es_variable_named_as_type import (
    _RAW_TOKEN_RE,
    _visible,
    _without_comments,
    declared_type_names,
    module_rank,
    usable_vanilla_key,
)
from shared.dead_branches import (
    compatible,
    dead_lines,
    line_branches,
    line_tests,
    tests_agree,
)
from shared.vanilla_reference import is_vanilla_global_class_name


ES_METHOD_CALL_BUILDS_CLASS_RULE_ID = "ES-METHOD-CALL-BUILDS-CLASS"


# claim: CLAIM-ENFORCE-METHOD-CALL-BUILDS-CLASS
# A call `Name(args)` with no receiver, inside a method body that compiles,
# when `Name` is a script method that the enclosing class or a class above
# it declares and `Name` is also a class of the vanilla tree, of an
# --external-scripts root or of the addon. DayZDiag 1.30.164484 client,
# 2026-12-23, a helicopter project: a class declared
# `protected void Step(float dt)` and called it from another method as a
# whole statement,
#
#   Step(dt);
#
# It compiled with no error or warning, and the method never ran: `class
# Step` exists in the game (2_gamelib/tests/testingframework.c:125), with
# the constructor `void Step(EStage stage = EStage.Main)` (:129), and each
# call built one of those objects. The script log said `Leaked 'Step'
# script instance (6990x)!` when the client closed. With the method renamed
# to `RunPhase` and the same call, it ran.
#
# FAIL is the shape that failed: the call is a whole statement, the class
# itself declares the method, the method takes parameters, and the class
# `Name` has a constructor that takes that number of arguments (parameters
# with a default may be missing). WARN is its neighbours, none of them
# measured: the value of the call is used, the method is inherited, it
# takes no parameters, or the class has no constructor that takes that
# number of arguments; the message says which of them apply, and for the
# last one what the neighbouring rule states for a class of the game: the
# build can stop with "Too many parameters for 'Name' method".
#
# Not judged, without a word: `this.Name(`, `super.Name(`, `x.Name(`,
# `new Name(`, a name after a type or `thread`, an attribute such as
# `[Step(EStage.Setup)]` outside a body, a name that is also a global
# function, a method that the class does not have, a method or a
# constructor that only a later module declares, a class of a later module,
# a class that the call sees only as `class Name;` or on a line that never
# compiles, a name that is no plain class (an enum, a typedef, a template, a
# template parameter), a constructor whose parameter list carries a
# directive or a lone `<` or `>` in a default value, a method that
# ES-METHOD-NAME-COLLIDES-VANILLA-CLASS already reports, and anything that
# cannot be resolved. Whether `this.Name(...)` calls the method was not
# measured: it is not offered as a fix.

_CONTROL_WORDS = frozenset({"if", "while", "for", "foreach"})
_AFTER_CALL_RE = re.compile(r"\s*;")
_FORWARD_DECL_RE = re.compile(r"\bclass\s+[A-Za-z_]\w*\s*;")

ES_METHOD_CALL_BUILDS_CLASS_MESSAGE = (
    "[FAIL] {rel_path} line {line}: '{name}(...)': {cls} declares the script "
    "method {cls}.{name}, and {name} is also a class ({where}). The call has "
    "no receiver, so the compiler reads it as a constructor: it builds an "
    "object of class {name} and the method never runs. Nothing is reported "
    "when it compiles or when it runs; the script log says \"Leaked "
    "'{name}' script instance\" when the game closes (DayZDiag 1.30.164484, "
    "2026-12-23). Rename the method."
)
ES_METHOD_CALL_BUILDS_CLASS_WARN_MESSAGE = (
    "[WARN] {rel_path} line {line}: '{name}(...)': {owner}.{name} is a script "
    "method and {name} is also a class ({where}), and the call has no "
    "receiver: it may build an object of class {name} and {owner}.{name} may "
    "never run. This one is not measured: {unmeasured}. Rename the method."
)


def _compiled_class_lines(stripped):
    """{name: [(line, blocks, tests), ...]} of the class declarations of one
    stripped file that compile, read line by line as
    ES-VARIABLE-NAMED-AS-TYPE reads type names (shared/dead_branches.py)."""
    if "#" in stripped:
        dead = dead_lines(stripped)
        branches = line_branches(stripped)
        tests = line_tests(stripped)
    else:
        dead, branches, tests = set(), {}, {}
    declared = {}
    for number, line in enumerate(stripped.split("\n"), start=1):
        if number in dead or "class" not in line:
            continue
        if tests and not tests_agree(tests[number], tests[number]):
            continue
        # `class Name;` is a forward declaration, no class.
        line = _FORWARD_DECL_RE.sub(lambda m: " " * len(m.group(0)), line)
        for name in declared_type_names(line):
            declared.setdefault(name, []).append(
                (number, branches.get(number, ()), tests.get(number) or frozenset())
            )
    return declared


@functools.lru_cache(maxsize=4)
def _vanilla_class_lines(vanilla_key):
    """{name: [(module rank, None, rel path, line, (), tests), ...]} of the
    class declarations of the vanilla tree on lines that compile.

    Read from the files themselves: vanilla_sources() drops the line ends
    inside a block comment, and the line of a declaration is reported.
    """
    classes = {}
    root = pathlib.Path(vanilla_key)
    for path in sorted(root.rglob("*.c")):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel_path = path.relative_to(root).as_posix()
        text = _RAW_TOKEN_RE.sub(
            lambda m: m.group(0) if m.group(0).startswith('"')
            else re.sub(r"[^\n]", " ", m.group(0)),
            text,
        )
        text = _STRING_RE.sub(lambda m: " " * len(m.group(0)), text)
        rank = module_rank(rel_path)
        for name, declarations in _compiled_class_lines(text).items():
            classes.setdefault(name, []).extend(
                (rank, None, rel_path, line, (), tests)
                for line, _blocks, tests in declarations
            )
    return classes


def _inside_parentheses(text, at):
    """True when the `;` at `at` lies between a `(` and its `)`: it
    separates the clauses of a `for` head and starts no statement."""
    depth = 0
    index = at - 1
    while index >= 0:
        char = text[index]
        if char == ")":
            depth += 1
        elif char == "(":
            if depth == 0:
                return True
            depth -= 1
        elif depth == 0 and char in ";{}":
            return False
        index -= 1
    return False


def _after_do(text, at):
    """True when the bare call at `at` is the body of a `do`."""
    index = at - 1
    while index >= 0 and text[index] in " \t\r\n":
        index -= 1
    end = index + 1
    while index >= 0 and _WORD_TAIL_RE.match(text[index]):
        index -= 1
    return text[index + 1:end] == "do"


def _starts_a_statement(text, at):
    """True when nothing before the name at `at` makes it part of a larger
    expression: it starts a statement (or the body of a control statement)."""
    index = at - 1
    crossed_newline = False
    while True:
        while index >= 0 and text[index] in " \t\r\n":
            if text[index] in "\r\n":
                crossed_newline = True
            index -= 1
        if index < 0:
            return True
        if not crossed_newline:
            break
        line_start = max(
            text.rfind("\n", 0, index + 1), text.rfind("\r", 0, index + 1)
        ) + 1
        first = line_start
        while first <= index and text[first] in " \t":
            first += 1
        if text[first] != "#":
            break
        # A directive line holds no statement: look before it.
        index = line_start - 1
    if text[index] == ":":
        return _after_a_label(text, index)
    if text[index] == ";":
        return not _inside_parentheses(text, index)
    if text[index] in "{}":
        return True
    if text[index] == ")":
        depth = 0
        while index >= 0:
            if text[index] == ")":
                depth += 1
            elif text[index] == "(":
                depth -= 1
                if depth == 0:
                    break
            index -= 1
        if index < 0:
            return False
        end = index
        while end > 0 and text[end - 1] in " \t":
            end -= 1
        begin = end
        while begin > 0 and _WORD_TAIL_RE.match(text[begin - 1]):
            begin -= 1
        return text[begin:end] in _CONTROL_WORDS
    if not _WORD_TAIL_RE.match(text[index]):
        return False
    end = index + 1
    while index >= 0 and _WORD_TAIL_RE.match(text[index]):
        index -= 1
    return text[index + 1:end] in ("else", "do")


def _attribute(text, bracket_at):
    """True when the `[` at bracket_at starts an attribute: it is the first
    thing on its line or follows `{`, `}`, `;` or another attribute."""
    index = bracket_at - 1
    while index >= 0 and text[index] in " \t":
        index -= 1
    if index < 0 or text[index] in "\r\n":
        return True
    return text[index] in "{};]"


def _constructor_takes(text, open_at):
    """(fewest, most) arguments the parameter list whose `(` is at open_at
    takes, a parameter with a default being optional; None if it never
    closes, or if a default value holds a `<` or `>` that is no operator."""
    close_at = _closing(text, open_at, "(", ")")
    if close_at is None:
        return None
    body = text[open_at + 1:close_at]
    if not body.strip():
        return 0, 0
    pieces = 1
    fewest = 0
    depth = 0
    in_default = False
    has_default = False
    index = 0
    while index < len(body):
        char = body[index]
        if in_default:
            # After the `=`, `<` and `>` are operators: `<<`, `>>`, `<=` and
            # `>=` are skipped, and a lone one cannot be read.
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
            elif depth == 0 and char == ",":
                if not has_default:
                    fewest = pieces
                pieces += 1
                in_default = False
                has_default = False
            elif char in "<>":
                if body[index:index + 2] not in ("<<", ">>", "<=", ">="):
                    return None
                index += 1
        else:
            if char in "([{<":
                depth += 1
            elif char in ")]}>":
                depth -= 1
            elif depth == 0 and char == "=":
                in_default = True
                has_default = True
            elif depth == 0 and char == ",":
                if not has_default:
                    fewest = pieces
                pieces += 1
                has_default = False
        index += 1
    if not has_default:
        fewest = pieces
    return fewest, pieces


class _SeenBodies:
    """The bodies of the named classes that a call sees: those of its own
    file and those of a module that _visible() gives as seen.

    Only `.bodies` is read, as from a ClassBodies.
    """

    def __init__(self, bodies, names, rank, text, rel_path):
        self.bodies = {}
        for name in names:
            for entry in bodies.bodies.get(name, ()):
                body_rank, lines = entry[0], entry[1]
                if lines.text is text or _visible(
                    body_rank, None, rank, rel_path
                ):
                    self.bodies.setdefault(name, []).append(entry)


def _constructors(bodies, name):
    """[(fewest, most), ...] of the constructor declarations of class `name`,
    or None when one cannot be read or stands under a block."""
    found = []
    for _rank, lines, _span, methods in bodies.bodies.get(name, ()):
        if methods is None:
            return None
        for _proto, _parameters, start, at in methods.get(name, ()):
            if "~" in lines.text[start:at]:
                continue  # a destructor, no constructor
            if lines.blocks(at) is None:
                continue
            close_at = _closing(lines.text, at, "(", ")")
            if close_at is None or not lines.plain(start, close_at):
                return None
            takes = _constructor_takes(lines.text, at)
            if takes is None:
                return None
            found.append(takes)
    return found


def _takes_no_parameters(bodies, owner, name):
    """True when every declaration of `name` in the bodies of owner that
    compile has an empty parameter list (_parameters() reads that as one
    parameter it cannot read)."""
    empty = []
    for _rank, lines, _span, methods in bodies.bodies.get(owner, ()):
        if methods is None:
            return False
        for _proto, _parameters, _start, at in methods.get(name, ()):
            if lines.blocks(at) is None:
                continue
            empty.append(_constructor_takes(lines.text, at) == (0, 0))
    return bool(empty) and all(empty)


def _class_declared(declarations, rank, rel_path, around, tests, line):
    """`path:line` of a declaration of the class that compiles and that a
    call at `line` of rel_path, a file of module `rank`, can see; or None."""
    blocks = around[line]
    call_tests = tests[line]
    for (
        decl_rank, own_path, decl_path, decl_line, decl_blocks, decl_tests
    ) in declarations:
        if not _visible(decl_rank, own_path, rank, rel_path):
            continue
        if own_path == rel_path and not (
            compatible(decl_blocks, blocks) and tests_agree(decl_tests, call_tests)
        ):
            continue
        return "%s:%d" % (decl_path, decl_line)
    return None


def check_es_method_call_builds_class(
    addon_sources, external_sources, vanilla_root, addon_texts
):
    """addon_sources / external_sources: lists of (rel_path, stripped_source).
    addon_texts: {rel_path: the text of the file as it was read}, to tell an
    argument that is only a text from no argument at all.

    Returns (errors, warnings).
    """
    if not any(
        _BARE_CALL_RE.search(stripped) for _rel_path, stripped in addon_sources
    ):
        return [], []
    hierarchy = Hierarchy()
    bodies = ClassBodies()
    classes = {}
    vanilla_key = usable_vanilla_key(vanilla_root)
    if vanilla_key is not None:
        vanilla_hierarchy, vanilla_bodies = _vanilla_index(vanilla_key)
        hierarchy.declarations = {
            name: list(entries)
            for name, entries in vanilla_hierarchy.declarations.items()
        }
        hierarchy.definitions.merge(vanilla_hierarchy.definitions)
        hierarchy.not_classes |= vanilla_hierarchy.not_classes
        bodies.extend(vanilla_bodies)
    for sources, own in ((addon_sources, True), (external_sources or (), False)):
        for rel_path, stripped in sources:
            rank = module_rank(rel_path)
            hierarchy.add_source(stripped)
            bodies.add_source(stripped, rank)
            for name, declarations in _compiled_class_lines(stripped).items():
                classes.setdefault(name, []).extend(
                    (rank, rel_path if own else None, rel_path, line, blocks, tests)
                    for line, blocks, tests in declarations
                )
    if vanilla_key is not None:
        for name, declarations in _vanilla_class_lines(vanilla_key).items():
            classes.setdefault(name, []).extend(declarations)
    if not classes:
        return [], []
    global_names = set()
    for _rel_path, stripped in list(addon_sources) + list(external_sources or ()):
        global_names.update(_global_names(stripped))
    if vanilla_key is not None:
        global_names.update(_vanilla_global_names(vanilla_key))

    errors = []
    warnings = []
    for rel_path, stripped in addon_sources:
        candidates = [
            match for match in _BARE_CALL_RE.finditer(stripped)
            if match.group("method") in classes
        ]
        if not candidates:
            continue
        rank = module_rank(rel_path)
        scopes = None
        for match in candidates:
            name = match.group("method")
            if not hierarchy.is_plain_class(name):
                continue
            if is_vanilla_global_class_name(name):
                continue
            if scopes is None:
                scopes = FileScopes(stripped)
                closes, marks = _brackets(stripped)
                around = line_branches(stripped)
                tests = line_tests(stripped)
                body_classes = _body_classes(stripped)
            line = scopes.line(match.start())
            if line in scopes.dead or scopes.method(line) is None:
                continue
            if _preceded_by_a_name(stripped, match.start()) and not _after_do(
                stripped, match.start()
            ):
                continue
            if name in global_names:
                continue
            before = match.start() - 1
            while before >= 0 and stripped[before] in " \t\r\n":
                before -= 1
            if (
                before >= 0 and stripped[before] == "["
                and _attribute(stripped, before)
            ):
                continue
            enclosing = scopes.class_body(match.start())
            cls = body_classes.get(enclosing[0]) if enclosing else None
            if not cls:
                continue
            chain = hierarchy.chain(cls)
            if not chain or name in chain:
                continue
            open_at = match.end() - 1
            close_at = closes.get(open_at)
            if close_at is None:
                continue
            arguments = _arguments(stripped, open_at, closes, marks)
            if arguments is None:
                continue
            where = _class_declared(
                classes[name], rank, rel_path, around, tests, line
            )
            if where is None:
                continue
            seen = _SeenBodies(
                bodies, set(chain) | {name}, rank, stripped, rel_path
            )
            found = _script_method(seen, chain, name)
            if found is None:
                continue
            owner, parameters = found
            takes = _constructors(seen, name)
            if takes is None:
                continue
            # The stripper blanks texts, so `Name("x")` reads like `Name()`:
            # an argument is there when the text as it was read, without its
            # comments, holds anything between the parentheses.
            original = addon_texts[rel_path][open_at + 1:close_at]
            count = (
                len(arguments) if _without_comments(original).strip() else 0
            )
            unmeasured = []
            if not (
                _AFTER_CALL_RE.match(stripped, close_at + 1)
                and _starts_a_statement(stripped, match.start())
            ):
                unmeasured.append("the value of the call is used")
            if owner != cls:
                unmeasured.append("the method is inherited")
            if not parameters or _takes_no_parameters(seen, owner, name):
                unmeasured.append("the method takes no parameters")
            if not any(fewest <= count <= most for fewest, most in takes):
                unmeasured.append(
                    "the class %s has no constructor that takes %d %s: for a "
                    "class of the game the build can stop with \"Too many "
                    "parameters for '%s' method\"" % (
                        name, count, "argument" if count == 1 else "arguments",
                        name,
                    )
                )
            message = (
                ES_METHOD_CALL_BUILDS_CLASS_WARN_MESSAGE if unmeasured
                else ES_METHOD_CALL_BUILDS_CLASS_MESSAGE
            )
            (warnings if unmeasured else errors).append(
                {
                    "check": ES_METHOD_CALL_BUILDS_CLASS_RULE_ID,
                    "file": rel_path,
                    "line": line,
                    "message": message.format(
                        rel_path=rel_path, line=line, name=name, cls=cls,
                        owner=owner, where=where,
                        unmeasured=", ".join(unmeasured),
                    ),
                    "severity": "WARN" if unmeasured else "FAIL",
                    "rule_id": ES_METHOD_CALL_BUILDS_CLASS_RULE_ID,
                }
            )
    return errors, warnings
