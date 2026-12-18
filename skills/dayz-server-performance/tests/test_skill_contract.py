"""Contract tests for the dayz-server-performance documentation skill.

Checks the frontmatter, routing hints, reference links, claim markers, privacy
shape and every ``VANILLA/<path>:<line>`` citation. Citation existence runs
against ``DAYZ_VANILLA_ROOT`` or ``P:/scripts`` and skips cleanly when no
vanilla tree is present; the fixture tests exercise the same helpers with a
small temporary tree.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
REPO_ROOT = SKILL_DIR.parents[1]
SKILL_FILE = SKILL_DIR / "SKILL.md"
REFERENCES_DIR = SKILL_DIR / "references"
FIXTURES = HERE / "fixtures"

ROUTING_HINT_PATTERN = re.compile(
    r"\b[Nn]ot\s+(?P<label>(?:[^:;.]|\.(?!\s|$))+?):\s*(?P<targets>[^;.]+)"
)
ROUTING_TARGET_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_-])[a-z0-9]+(?:-[a-z0-9]+)+(?![A-Za-z0-9_-])"
)
VANILLA_CITATION = re.compile(
    r"VANILLA/([A-Za-z0-9_./-]+):(\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*)"
)
UNLABELED_VANILLA_CITATION = re.compile(
    r"(?<!VANILLA/)\b(?:1_core|2_gamelib|3_game|4_world|5_mission)/[A-Za-z0-9_./-]+\.(?:c|xml|json):\d"
)
CLAIM_MARKER = re.compile(
    r"(?:\[EXACT\]\[(CLAIM-[A-Z0-9][A-Z0-9-]*)\]|claim:\s*(CLAIM-[A-Z0-9][A-Z0-9-]*))"
)
_USER_TOKEN = "Users"
PRIVATE_PATTERNS = [
    re.compile(r"(?i)\b[A-Z]:\\" + _USER_TOKEN + r"\\(?!<)[^\\\s`\"']+\\"),
    re.compile(r"(?i)(?<![A-Za-z0-9_])/" + _USER_TOKEN + r"/(?!<)[^/\s`\"']+/"),
    re.compile(r"(?i)\b[A-Z]--" + _USER_TOKEN + r"-(?!<)[A-Za-z0-9_.]+"),
]


def parse_frontmatter(text: str) -> tuple[dict[str, str], int, str | None]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 1, "missing opening delimiter"
    closing = next(
        (index for index, line in enumerate(lines[1:], 1) if line.strip() == "---"),
        None,
    )
    if closing is None:
        return {}, 1, "missing closing delimiter"
    values: dict[str, str] = {}
    index = 1
    while index < closing:
        line = lines[index]
        if not line.strip() or line.lstrip().startswith("#") or line.startswith((" ", "\t")):
            index += 1
            continue
        if ":" not in line:
            return values, index + 1, "invalid top-level YAML line"
        key, raw = line.split(":", 1)
        key = key.strip()
        raw = raw.strip()
        if raw in {">", ">-", "|", "|-"}:
            chunks: list[str] = []
            index += 1
            while index < closing and (not lines[index] or lines[index].startswith((" ", "\t"))):
                chunks.append(lines[index].strip())
                index += 1
            values[key] = (" " if raw.startswith(">") else "\n").join(chunks).strip()
            continue
        if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {"'", '"'}:
            raw = raw[1:-1]
        values[key] = raw
        index += 1
    return values, 1, None


def existing_skill_dirs() -> set[str]:
    skills_root = REPO_ROOT / "skills"
    return {entry.name for entry in skills_root.iterdir() if entry.is_dir()}


def routing_targets(description: str) -> list[str]:
    targets: list[str] = []
    for match in ROUTING_HINT_PATTERN.finditer(description):
        for target_match in ROUTING_TARGET_PATTERN.finditer(match.group("targets")):
            target = target_match.group(0)
            if target not in targets:
                targets.append(target)
    return targets


def citation_problems(text: str, vanilla_root: Path) -> list[str]:
    problems: list[str] = []
    for match in UNLABELED_VANILLA_CITATION.finditer(text):
        problems.append(f"unlabeled citation: {match.group(0)}")
    for match in VANILLA_CITATION.finditer(text):
        relative, ranges = match.group(1), match.group(2)
        target = vanilla_root / relative
        if not target.is_file():
            problems.append(f"missing vanilla file: {relative}")
            continue
        try:
            line_count = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
        except OSError as error:  # pragma: no cover - unreadable fixture
            problems.append(f"unreadable vanilla file {relative}: {error}")
            continue
        for part in ranges.split(","):
            if "-" in part:
                start, end = (int(value) for value in part.split("-", 1))
                highest = max(start, end)
                if min(start, end) < 1:
                    problems.append(f"invalid citation range: {relative}:{part}")
            else:
                highest = int(part)
                if highest < 1:
                    problems.append(f"invalid citation line: {relative}:{part}")
            if highest > line_count:
                problems.append(
                    f"citation out of range: {relative}:{part} (file has {line_count} lines)"
                )
    return problems


def marker_problems(
    relative_path: str,
    text: str,
    claims: dict[str, dict[str, object]],
    artifact_paths: dict[str, str],
) -> list[str]:
    problems: list[str] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        for match in CLAIM_MARKER.finditer(line):
            claim_id = match.group(1) or match.group(2)
            claim = claims.get(claim_id)
            if claim is None:
                problems.append(f"{relative_path}:{line_number}: unregistered {claim_id}")
                continue
            artifact = artifact_paths.get(str(claim["artifact_id"]))
            if artifact != relative_path:
                problems.append(
                    f"{relative_path}:{line_number}: {claim_id} belongs to {artifact}"
                )
            elif not (int(claim["line_start"]) <= line_number <= int(claim["line_end"])):
                problems.append(
                    f"{relative_path}:{line_number}: {claim_id} outside "
                    f"{claim['line_start']}-{claim['line_end']}"
                )
    return problems


def privacy_problems(text: str) -> list[str]:
    problems: list[str] = []
    for pattern in PRIVATE_PATTERNS:
        match = pattern.search(text)
        if match:
            problems.append(match.group(0))
    return problems


def skill_documents() -> list[Path]:
    return [SKILL_FILE, *sorted(REFERENCES_DIR.glob("*.md"))]


def vanilla_root() -> Path | None:
    configured = os.environ.get("DAYZ_VANILLA_ROOT")
    candidates = [Path(configured)] if configured else []
    candidates.append(Path("P:/scripts"))
    for candidate in candidates:
        if (candidate / "3_game" / "global" / "game.c").is_file():
            return candidate
    return None


def test_frontmatter_parses_and_name_matches_folder() -> None:
    text = SKILL_FILE.read_text(encoding="utf-8")
    frontmatter, line, error = parse_frontmatter(text)
    assert error is None, (line, error)
    assert frontmatter["name"] == SKILL_DIR.name
    assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", frontmatter["name"])
    assert frontmatter["description"].startswith("Use when:")
    assert "Not " in frontmatter["description"]
    assert len(frontmatter["description"]) <= 1024


def test_positive_fixture_frontmatter_is_valid() -> None:
    text = (FIXTURES / "positive" / "sample_skill.md").read_text(encoding="utf-8")
    frontmatter, _, error = parse_frontmatter(text)
    assert error is None
    assert frontmatter["name"] == "demo-doc-skill"
    assert set(routing_targets(frontmatter["description"])) <= existing_skill_dirs()


def test_negative_fixture_missing_frontmatter_is_rejected() -> None:
    text = (FIXTURES / "negative" / "missing_frontmatter.md").read_text(encoding="utf-8")
    _, _, error = parse_frontmatter(text)
    assert error == "missing closing delimiter"


def test_routing_hints_resolve_in_skill_description() -> None:
    text = SKILL_FILE.read_text(encoding="utf-8")
    frontmatter, _, error = parse_frontmatter(text)
    assert error is None
    targets = routing_targets(frontmatter["description"])
    assert targets
    missing = [target for target in targets if target not in existing_skill_dirs()]
    assert missing == []


def test_negative_fixture_dangling_route_is_detected() -> None:
    text = (FIXTURES / "negative" / "dangling_route.md").read_text(encoding="utf-8")
    frontmatter, _, error = parse_frontmatter(text)
    assert error is None
    targets = routing_targets(frontmatter["description"])
    assert targets == ["no-such-skill"]
    assert [target for target in targets if target not in existing_skill_dirs()] == [
        "no-such-skill"
    ]


def test_reference_links_match_reference_files() -> None:
    text = SKILL_FILE.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 250
    linked = re.findall(r"\]\((references/[^)#]+)\)", text)
    linked_paths = {(SKILL_DIR / target).resolve() for target in linked}
    actual = {path.resolve() for path in REFERENCES_DIR.glob("*.md")}
    assert linked_paths == actual
    for target in linked:
        assert (SKILL_DIR / target).is_file()


def test_no_private_paths_in_skill_documents() -> None:
    for path in skill_documents():
        assert privacy_problems(path.read_text(encoding="utf-8")) == [], path
    synthetic = "path " + "C:" + "\\" + "Users" + "\\" + "demo" + "\\" + "file"
    assert privacy_problems(synthetic)


def test_claim_markers_are_registered_and_in_range() -> None:
    claims_registry = json.loads(
        (REPO_ROOT / "sources" / "claims.json").read_text(encoding="utf-8")
    )
    source_map = json.loads(
        (REPO_ROOT / "sources" / "source-map.json").read_text(encoding="utf-8")
    )
    claims = {claim["claim_id"]: claim for claim in claims_registry["claims"]}
    artifact_paths = {
        item["artifact_id"]: item["output_path"] for item in source_map["artifacts"]
    }
    problems: list[str] = []
    for path in skill_documents():
        relative = path.relative_to(REPO_ROOT).as_posix()
        problems.extend(
            marker_problems(
                relative, path.read_text(encoding="utf-8"), claims, artifact_paths
            )
        )
    assert problems == []


def exact_marker(claim_id: str) -> str:
    return "[EXACT][" + claim_id + "]"


def test_unregistered_claim_marker_is_detected() -> None:
    claims = {"CLAIM-SP-KNOWN": {
        "artifact_id": "file/demo.md",
        "line_start": 1,
        "line_end": 5,
    }}
    artifact_paths = {"file/demo.md": "skills/demo.md"}
    text = exact_marker("CLAIM-SP-UNKNOWN") + " demo"
    assert marker_problems("skills/demo.md", text, claims, artifact_paths) == [
        "skills/demo.md:1: unregistered CLAIM-SP-UNKNOWN"
    ]
    assert marker_problems(
        "skills/other.md", exact_marker("CLAIM-SP-KNOWN"), claims, artifact_paths
    ) == ["skills/other.md:1: CLAIM-SP-KNOWN belongs to skills/demo.md"]


def test_citations_are_labeled_and_well_formed() -> None:
    for path in skill_documents():
        text = path.read_text(encoding="utf-8")
        assert UNLABELED_VANILLA_CITATION.search(text) is None, path


NOT_UNLABELED = UNLABELED_VANILLA_CITATION


@pytest.mark.skipif(vanilla_root() is None, reason="no vanilla scripts tree (DAYZ_VANILLA_ROOT or P:/scripts)")
def test_every_vanilla_citation_resolves() -> None:
    root = vanilla_root()
    assert root is not None
    problems: list[str] = []
    for path in skill_documents():
        problems.extend(
            f"{path.name}: {problem}"
            for problem in citation_problems(path.read_text(encoding="utf-8"), root)
        )
    assert problems == []


def test_negative_fixture_bad_citation_is_detected(tmp_path: Path) -> None:
    vanilla = tmp_path / "vanilla"
    target = vanilla / "3_game" / "global" / "game.c"
    target.parent.mkdir(parents=True)
    target.write_text("line 1\nline 2\nline 3\n", encoding="utf-8")
    text = (FIXTURES / "negative" / "bad_citation.md").read_text(encoding="utf-8")
    problems = citation_problems(text, vanilla)
    assert any("missing vanilla file: 5_mission/mission/no_such_file.c" in item for item in problems)
    assert any("citation out of range: 3_game/global/game.c:99999" in item for item in problems)


def test_citation_checker_accepts_valid_fixture(tmp_path: Path) -> None:
    vanilla = tmp_path / "vanilla"
    target = vanilla / "3_game" / "global" / "game.c"
    target.parent.mkdir(parents=True)
    target.write_text("line 1\nline 2\nline 3\n", encoding="utf-8")
    text = (FIXTURES / "positive" / "sample_skill.md").read_text(encoding="utf-8")
    assert citation_problems(text, vanilla) == []


def test_unlabeled_vanilla_citation_is_rejected(tmp_path: Path) -> None:
    vanilla = tmp_path / "vanilla"
    target = vanilla / "3_game" / "global" / "game.c"
    target.parent.mkdir(parents=True)
    target.write_text("line 1\n", encoding="utf-8")
    problems = citation_problems("see 3_game/global/game.c:1 for details", vanilla)
    assert problems == ["unlabeled citation: 3_game/global/game.c:1"]
