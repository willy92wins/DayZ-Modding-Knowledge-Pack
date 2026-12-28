from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path, PurePosixPath
from typing import Iterable
from urllib.parse import unquote

from .generated import scan as scan_generated
from .common import (
    finding,
    git_tracked_files,
    is_relative_contract_path,
    load_json,
    make_report,
    sha256_file,
    sort_findings,
)


SOURCE_MAP_PATH = "sources/source-map.json"
CLAIMS_PATH = "sources/claims.json"
LINK_ALLOWLIST_PATH = "sources/link-allowlist.json"
VERIFICATION_LEVELS = {
    "runtime_verified",
    "source_verified",
    "offline_tested",
    "cross_checked",
    "historical",
    "unverified",
}
SOURCE_DECISIONS = {"adopt", "keep_pack", "merge", "reject"}
EXCLUSION_REASONS = {
    "generated",
    "cache",
    "backup",
    "project_evidence",
    "superseded",
    "license_restricted",
}
ALLOWED_SKILL_FIELDS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
FORBIDDEN_PAYLOAD_LICENSES = (
    "GPL",
    "DPL-ND",
    "CC-NC",
    "PROPRIETARY",
    "UNKNOWN",
)
TEXT_SUFFIXES = {
    ".bat",
    ".c",
    ".cfg",
    ".cpp",
    ".csv",
    ".json",
    ".jsonl",
    ".md",
    ".ps1",
    ".py",
    ".toml",
    ".txt",
    ".xml",
    ".yml",
    ".yaml",
}


def _source_schema_finding(message: str, evidence: str) -> dict[str, object]:
    return finding(
        "SOURCE-SCHEMA-INVALID",
        path=SOURCE_MAP_PATH,
        line=1,
        message=message,
        evidence=evidence,
    )


def _load_source_map(root: Path) -> tuple[dict[str, object] | None, list[dict[str, object]]]:
    path = root / SOURCE_MAP_PATH
    if not path.is_file():
        return None, [
            finding(
                "SOURCE-MAP-MISSING",
                path=SOURCE_MAP_PATH,
                line=0,
                message="The versioned source map is missing.",
                evidence="Expected sources/source-map.json.",
            )
        ]
    try:
        value = load_json(path)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return None, [_source_schema_finding("The source map is not valid JSON.", str(error))]
    if not isinstance(value, dict):
        return None, [_source_schema_finding("The source map root must be an object.", type(value).__name__)]
    return value, []


def _validate_input(
    value: object,
    *,
    context: str,
    source_ids: set[str],
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    required = {
        "source_id",
        "source_revision",
        "source_path",
        "source_hash",
        "license",
        "verification_level",
        "decision",
        "decision_evidence",
    }
    allowed = required
    if not isinstance(value, dict):
        return [_source_schema_finding(f"{context} must be an object.", repr(value))]
    unknown = set(value) - allowed
    missing = required - set(value)
    if unknown or missing:
        findings.append(
            _source_schema_finding(
                f"{context} has invalid fields.",
                f"missing={sorted(missing)} unknown={sorted(unknown)}",
            )
        )
        return findings
    if value["source_id"] not in source_ids:
        findings.append(
            _source_schema_finding(
                f"{context} references an unknown source.",
                str(value["source_id"]),
            )
        )
    if not is_relative_contract_path(value["source_path"]):
        findings.append(
            _source_schema_finding(
                f"{context} source_path is not a safe relative POSIX path.",
                str(value["source_path"]),
            )
        )
    if not re.fullmatch(r"[0-9a-f]{64}", str(value["source_hash"])):
        findings.append(
            _source_schema_finding(
                f"{context} source_hash is not lowercase SHA-256.",
                str(value["source_hash"]),
            )
        )
    if value["verification_level"] not in VERIFICATION_LEVELS:
        findings.append(
            _source_schema_finding(
                f"{context} has an unknown verification level.",
                str(value["verification_level"]),
            )
        )
    if value["decision"] not in SOURCE_DECISIONS:
        findings.append(
            _source_schema_finding(
                f"{context} has an unknown reconciliation decision.",
                str(value["decision"]),
            )
        )
    if not str(value["decision_evidence"]).strip() or not str(value["license"]).strip():
        findings.append(
            _source_schema_finding(
                f"{context} has an empty evidence or license field.",
                context,
            )
        )
    return findings


def _validate_source_map_shape(value: dict[str, object]) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    required = {
        "schema_version",
        "baseline_commit",
        "claim_baseline_commit",
        "release_id",
        "dayz_build",
        "sources",
        "artifacts",
        "excluded_inputs",
        "generated_artifacts",
    }
    unknown = set(value) - required
    missing = required - set(value)
    if unknown or missing:
        findings.append(
            _source_schema_finding(
                "The source map has invalid top-level fields.",
                f"missing={sorted(missing)} unknown={sorted(unknown)}",
            )
        )
        return findings
    if value["schema_version"] != 1:
        findings.append(
            _source_schema_finding("Unsupported source-map schema.", str(value["schema_version"]))
        )
    for key in ("baseline_commit", "claim_baseline_commit"):
        if not re.fullmatch(r"[0-9a-f]{40}", str(value[key])):
            findings.append(
                _source_schema_finding(f"{key} must be a full lowercase commit.", str(value[key]))
            )
    if not re.fullmatch(r"1\.[0-9]+\.0\.[0-9]+", str(value["dayz_build"])):
        findings.append(
            _source_schema_finding("dayz_build has an invalid format.", str(value["dayz_build"]))
        )
    for key in ("sources", "artifacts", "excluded_inputs", "generated_artifacts"):
        if not isinstance(value[key], list):
            findings.append(_source_schema_finding(f"{key} must be an array.", type(value[key]).__name__))
    if findings:
        return findings

    source_ids: set[str] = set()
    source_allowed = {
        "source_id",
        "kind",
        "revision",
        "license",
        "local_root_id",
        "public_locator",
        "notes",
    }
    for index, item in enumerate(value["sources"]):
        context = f"sources[{index}]"
        if not isinstance(item, dict):
            findings.append(_source_schema_finding(f"{context} must be an object.", repr(item)))
            continue
        required_source = {"source_id", "kind", "revision", "license"}
        unknown_source = set(item) - source_allowed
        missing_source = required_source - set(item)
        if unknown_source or missing_source:
            findings.append(
                _source_schema_finding(
                    f"{context} has invalid fields.",
                    f"missing={sorted(missing_source)} unknown={sorted(unknown_source)}",
                )
            )
            continue
        source_id = str(item["source_id"])
        if source_id in source_ids:
            findings.append(_source_schema_finding("Duplicate source_id.", source_id))
        source_ids.add(source_id)
        if item["kind"] not in {"git", "filesystem", "archive", "web", "authored"}:
            findings.append(_source_schema_finding(f"{context} has an invalid kind.", str(item["kind"])))
        if not str(item["revision"]).strip() or not str(item["license"]).strip():
            findings.append(_source_schema_finding(f"{context} has an empty revision/license.", source_id))

    artifact_allowed = {
        "artifact_id",
        "output_path",
        "distribution_role",
        "distribution_reason",
        "license",
        "verification_level",
        "routing_artifact_id",
        "hash_policy",
        "output_hash",
        "inputs",
    }
    artifact_required = {
        "artifact_id",
        "output_path",
        "distribution_role",
        "license",
        "verification_level",
        "routing_artifact_id",
        "hash_policy",
        "inputs",
    }
    for index, item in enumerate(value["artifacts"]):
        context = f"artifacts[{index}]"
        if not isinstance(item, dict):
            findings.append(_source_schema_finding(f"{context} must be an object.", repr(item)))
            continue
        unknown_artifact = set(item) - artifact_allowed
        missing_artifact = artifact_required - set(item)
        if unknown_artifact or missing_artifact:
            findings.append(
                _source_schema_finding(
                    f"{context} has invalid fields.",
                    f"missing={sorted(missing_artifact)} unknown={sorted(unknown_artifact)}",
                )
            )
            continue
        path = item["output_path"]
        if not is_relative_contract_path(path):
            findings.append(_source_schema_finding(f"{context} output_path is unsafe.", str(path)))
        role = item["distribution_role"]
        policy = item["hash_policy"]
        if role not in {"payload", "repo_only"}:
            findings.append(_source_schema_finding(f"{context} has an invalid distribution role.", str(role)))
        if item["verification_level"] not in VERIFICATION_LEVELS:
            findings.append(_source_schema_finding(f"{context} has an invalid verification level.", str(item["verification_level"])))
        if role == "repo_only" and not str(item.get("distribution_reason", "")).strip():
            findings.append(_source_schema_finding(f"{context} lacks distribution_reason.", str(path)))
        if policy == "self_exempt":
            if path != SOURCE_MAP_PATH or role != "repo_only" or "output_hash" in item:
                findings.append(_source_schema_finding("Only the repo-only source map may be self_exempt.", str(path)))
        elif policy == "sha256":
            if not re.fullmatch(r"[0-9a-f]{64}", str(item.get("output_hash", ""))):
                findings.append(_source_schema_finding(f"{context} lacks a valid output_hash.", str(path)))
        else:
            findings.append(_source_schema_finding(f"{context} has an invalid hash policy.", str(policy)))
        inputs = item.get("inputs")
        if not isinstance(inputs, list) or not inputs:
            findings.append(_source_schema_finding(f"{context} inputs must be a non-empty array.", str(path)))
        else:
            for input_index, source_input in enumerate(inputs):
                findings.extend(
                    _validate_input(
                        source_input,
                        context=f"{context}.inputs[{input_index}]",
                        source_ids=source_ids,
                    )
                )

    excluded_allowed = {
        "source_id",
        "source_revision",
        "source_path",
        "source_hash",
        "reason",
        "decision_evidence",
    }
    for index, item in enumerate(value["excluded_inputs"]):
        context = f"excluded_inputs[{index}]"
        if not isinstance(item, dict):
            findings.append(_source_schema_finding(f"{context} must be an object.", repr(item)))
            continue
        if set(item) != excluded_allowed:
            findings.append(
                _source_schema_finding(
                    f"{context} has invalid fields.",
                    f"missing={sorted(excluded_allowed - set(item))} unknown={sorted(set(item) - excluded_allowed)}",
                )
            )
            continue
        if item["source_id"] not in source_ids:
            findings.append(_source_schema_finding(f"{context} references an unknown source.", str(item["source_id"])))
        if not is_relative_contract_path(item["source_path"]):
            findings.append(_source_schema_finding(f"{context} source_path is unsafe.", str(item["source_path"])))
        if not re.fullmatch(r"[0-9a-f]{64}", str(item["source_hash"])):
            findings.append(_source_schema_finding(f"{context} source_hash is invalid.", str(item["source_hash"])))
        if item["reason"] not in EXCLUSION_REASONS:
            findings.append(_source_schema_finding(f"{context} has an invalid reason.", str(item["reason"])))
        if not str(item["decision_evidence"]).strip():
            findings.append(_source_schema_finding(f"{context} lacks decision evidence.", str(item["source_path"])))

    generated_required = {"artifact_id", "output_path", "generator", "license"}
    for index, item in enumerate(value["generated_artifacts"]):
        context = f"generated_artifacts[{index}]"
        if not isinstance(item, dict) or set(item) != generated_required:
            findings.append(_source_schema_finding(f"{context} has invalid fields.", repr(item)))
            continue
        if not is_relative_contract_path(item["output_path"]):
            findings.append(_source_schema_finding(f"{context} output_path is unsafe.", str(item["output_path"])))
    return findings


def validate_source_map(root: Path) -> list[dict[str, object]]:
    root = Path(root).resolve()
    value, findings = _load_source_map(root)
    if value is None:
        return sort_findings(findings)
    shape_findings = _validate_source_map_shape(value)
    findings.extend(shape_findings)
    if shape_findings:
        return sort_findings(findings)

    artifacts: list[dict[str, object]] = value["artifacts"]  # type: ignore[assignment]
    tracked = set(git_tracked_files(root))
    outputs: dict[str, list[dict[str, object]]] = {}
    for item in artifacts:
        outputs.setdefault(str(item["output_path"]), []).append(item)
    receipts_root = root / "promotions" / "receipts"
    receipt_paths = {
        path.relative_to(root).as_posix()
        for path in receipts_root.glob("*.json")
        if path.is_file()
    }
    for path in sorted(receipt_paths - set(outputs)):
        findings.append(
            finding(
                "SOURCE-RECEIPT-UNTRACKED",
                path=path,
                line=0,
                message="A promotion receipt has no source-map artifact.",
                evidence=path,
            )
        )
    for path, duplicates in outputs.items():
        if len(duplicates) > 1:
            findings.append(
                finding(
                    "SOURCE-DUPLICATE",
                    path=path,
                    line=0,
                    message="A tracked output is classified more than once.",
                    evidence=f"artifact_count={len(duplicates)}",
                )
            )
    for path in sorted(tracked - set(outputs)):
        findings.append(
            finding(
                "SOURCE-UNMAPPED",
                path=path,
                line=0,
                message="A Git-tracked file has no source-map artifact.",
                evidence=path,
            )
        )
    for path in sorted(set(outputs) - tracked):
        findings.append(
            finding(
                "SOURCE-OUTPUT-MISSING",
                path=path,
                line=0,
                message="A source-map artifact is not a Git-tracked file.",
                evidence=path,
            )
        )

    for item in artifacts:
        path = str(item["output_path"])
        if item["hash_policy"] == "sha256" and path in tracked:
            actual = sha256_file(root / path)
            if actual != item["output_hash"]:
                findings.append(
                    finding(
                        "SOURCE-HASH-MISMATCH",
                        path=path,
                        line=0,
                        message="The tracked output differs from its source-map hash.",
                        evidence=f"expected={item['output_hash']} actual={actual}",
                    )
                )
        hashes = {str(source_input["source_hash"]) for source_input in item["inputs"]}
        adopted = [source_input for source_input in item["inputs"] if source_input["decision"] == "adopt"]
        if len(hashes) > 1 and len(adopted) > 1:
            findings.append(
                finding(
                    "SOURCE-CONFLICT-UNDECIDED",
                    path=path,
                    line=0,
                    message="Divergent inputs are simultaneously marked authoritative.",
                    evidence=f"adopt_count={len(adopted)} distinct_hashes={len(hashes)}",
                )
            )

    adopted_keys = {
        (str(source_input["source_id"]), str(source_input["source_path"]))
        for item in artifacts
        for source_input in item["inputs"]
    }
    for excluded in value["excluded_inputs"]:  # type: ignore[index]
        key = (str(excluded["source_id"]), str(excluded["source_path"]))
        if key in adopted_keys:
            findings.append(
                finding(
                    "SOURCE-INPUT-DUPLICATE",
                    path=SOURCE_MAP_PATH,
                    line=0,
                    message="An input is both mapped and explicitly excluded.",
                    evidence=f"{key[0]}:{key[1]}",
                )
            )

    generated_paths = {str(item["output_path"]) for item in value["generated_artifacts"]}  # type: ignore[index]
    for path in sorted(generated_paths & tracked):
        findings.append(
            finding(
                "SOURCE-GENERATED-TRACKED",
                path=path,
                line=0,
                message="A generated archive member must not be Git-tracked.",
                evidence=path,
            )
        )
    return sort_findings(findings)


def _parse_frontmatter(path: Path) -> tuple[dict[str, object], int, str | None]:
    return _parse_frontmatter_text(path.read_text(encoding="utf-8"))


_BLOCK_SCALAR_PATTERN = re.compile(r"[>|](?:[1-9][+-]?|[+-][1-9]?)?")


def _parse_frontmatter_text(text: str) -> tuple[dict[str, object], int, str | None]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 1, "missing opening delimiter"
    closing = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if closing is None:
        return {}, 1, "missing closing delimiter"
    values: dict[str, object] = {}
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
        if _BLOCK_SCALAR_PATTERN.fullmatch(raw):
            chunks: list[str] = []
            index += 1
            while index < closing and (not lines[index] or lines[index].startswith((" ", "\t"))):
                chunks.append(lines[index].strip())
                index += 1
            values[key] = (" " if raw.startswith(">") else "\n").join(chunks).strip()
            continue
        index += 1
        if raw:
            # A plain or quoted value may go on over indented lines.
            while index < closing and lines[index].startswith((" ", "\t")):
                more = lines[index].strip()
                if more and not more.startswith("#"):
                    raw += " " + more
                index += 1
        if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {"'", '"'}:
            raw = raw[1:-1]
        values[key] = raw
    return values, 1, None


_ROUTING_HINT_PATTERN = re.compile(
    r"\b[Nn]ot\s+(?P<label>(?:[^:;.]|\.(?!\s|$))+?):\s*(?P<targets>[^;.]+)"
)
_ROUTING_TARGET_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_-])[a-z0-9]+(?:-[a-z0-9]+)+(?![A-Za-z0-9_-])"
)


def _dangling_routing_hints(
    description: str,
    existing_skill_dirs: set[str],
) -> list[str]:
    # Single lowercase prose words (e.g. "or", "and") in a target list are
    # ignored unless they already match a folder under skills/, while every
    # kebab-case token must resolve to an existing skill directory.
    missing: list[str] = []
    seen: set[str] = set()
    for match in _ROUTING_HINT_PATTERN.finditer(description):
        targets = match.group("targets")
        for target_match in _ROUTING_TARGET_PATTERN.finditer(targets):
            target = target_match.group(0)
            if target not in existing_skill_dirs and target not in seen:
                seen.add(target)
                missing.append(target)
    return missing


def validate_skills(root: Path) -> list[dict[str, object]]:
    root = Path(root).resolve()
    findings: list[dict[str, object]] = []
    skills_root = root / "skills"
    if not skills_root.exists():
        return findings
    existing_skill_dirs = (
        {entry.name for entry in skills_root.iterdir() if entry.is_dir()}
        if skills_root.is_dir()
        else set()
    )
    for folder in sorted(existing_skill_dirs):
        if folder == "_shared" or folder.startswith("dayz-"):
            continue
        findings.append(
            finding(
                "SKILL-NAME-PREFIX",
                path=f"skills/{folder}",
                line=0,
                message="Every folder directly under skills/ except _shared must start with 'dayz-'.",
                evidence=folder,
            )
        )
    for skill_path in sorted(skills_root.rglob("SKILL.md")):
        relative = skill_path.relative_to(root).as_posix()
        try:
            frontmatter, line, error = _parse_frontmatter(skill_path)
        except (OSError, UnicodeError) as read_error:
            findings.append(
                finding(
                    "SKILL-READ-ERROR",
                    path=relative,
                    line=0,
                    message="The skill could not be read as UTF-8.",
                    evidence=str(read_error),
                )
            )
            continue
        if error:
            findings.append(
                finding(
                    "SKILL-FRONTMATTER-INVALID",
                    path=relative,
                    line=line,
                    message="The skill frontmatter is invalid.",
                    evidence=error,
                )
            )
            continue
        unknown = set(frontmatter) - ALLOWED_SKILL_FIELDS
        if unknown:
            findings.append(
                finding(
                    "SKILL-FRONTMATTER-UNSUPPORTED",
                    path=relative,
                    line=1,
                    message="The skill declares unsupported frontmatter fields.",
                    evidence=",".join(sorted(unknown)),
                )
            )
        name = str(frontmatter.get("name", ""))
        description = str(frontmatter.get("description", ""))
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
            findings.append(
                finding(
                    "SKILL-NAME-INVALID",
                    path=relative,
                    line=1,
                    message="The skill name must be lowercase hyphen-case and at most 64 characters.",
                    evidence=name,
                )
            )
        if not description:
            findings.append(
                finding(
                    "SKILL-DESCRIPTION-MISSING",
                    path=relative,
                    line=1,
                    message="The skill description is required.",
                    evidence="description is empty",
                )
            )
        elif len(description) > 1024:
            findings.append(
                finding(
                    "SKILL-DESCRIPTION-TOO-LONG",
                    path=relative,
                    line=1,
                    message="The skill description exceeds the official 1024-character cap.",
                    evidence=f"length={len(description)} limit=1024",
                )
            )
        if description:
            for target in _dangling_routing_hints(description, existing_skill_dirs):
                findings.append(
                    finding(
                        "SKILL-ROUTING-HINT-DANGLING",
                        path=relative,
                        line=1,
                        message="The skill description routes to a skill the pack does not ship.",
                        evidence=target,
                    )
                )
    return sort_findings(findings)


_FENCE_MARKER_PATTERN = re.compile(r"\s*(`{3,}|~{3,})(.*)", re.DOTALL)


def _fence_after(line: str, fence: str | None) -> str | None:
    """The fence that is open after *line*, given the one open before it.

    A fence is closed by a run of its own character, at least as long and with
    nothing after it. A backtick in the rest of an opening line makes that line
    a code span, not a fence.
    """
    match = _FENCE_MARKER_PATTERN.match(line)
    if match is None:
        return fence
    marker, rest = match.groups()
    if fence is None:
        return None if marker[0] == "`" and "`" in rest else marker
    closes = marker[0] == fence[0] and len(marker) >= len(fence) and not rest.strip()
    return None if closes else fence


def _without_fenced_blocks(lines: Iterable[str]) -> Iterable[tuple[int, str]]:
    fence: str | None = None
    for line_number, line in enumerate(lines, 1):
        before, fence = fence, _fence_after(line, fence)
        yield line_number, line if before is None and fence is None else ""


# A Markdown code span: an opening backtick run, content, and a closing run of
# the same length. A span may cross a line ending, so the whole document is
# masked at once and line endings are kept so line numbers do not move.
_INLINE_CODE_PATTERN = re.compile(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)", re.DOTALL)


def _mask_inline_code(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        span = match.group(0)
        if "\n" not in span:
            return " " * len(span)
        return "\n".join(" " * len(line) for line in span.split("\n"))

    return _INLINE_CODE_PATTERN.sub(replace, text)


def _mask_inline_code_outside_fences(text: str) -> str:
    """Mask code spans without letting a backtick inside a fence pair with one outside.

    The fence has to be located before inline-code masking; otherwise a single
    backtick line inside a ~~~ block can consume the closing fence marker and
    hide every link that follows it.
    """
    lines = text.split("\n")
    result: list[str] = []
    outside: list[str] = []
    fence: str | None = None

    def flush() -> None:
        if outside:
            result.extend(_mask_inline_code("\n".join(outside)).split("\n"))
            outside.clear()

    for line in lines:
        before, fence = fence, _fence_after(line, fence)
        if before is None and fence is None:
            outside.append(line)
        else:
            flush()
            result.append(line)
    flush()
    return "\n".join(result)


_WIKILINK_PATTERN = re.compile(r"\[\[([^\[\]\n]+)\]\]")


def _wikilink_target(raw: str) -> str:
    # Obsidian writes [[note#heading|label]]; only the note name resolves. A
    # table escapes its separator as \|, which is still the alias separator.
    target = raw.replace("\\|", "|").split("|", 1)[0].split("#", 1)[0].strip()
    return target


def _markdown_note_index(
    tracked: Iterable[str],
) -> tuple[set[str], set[str]]:
    # Obsidian resolves a bare name anywhere in the vault, but a path is
    # vault-relative. Keeping paths and names apart is what stops a private
    # path from resolving through a same-named shipped note.
    paths: set[str] = set()
    names: set[str] = set()
    for relative in tracked:
        if not relative.lower().endswith(".md"):
            continue
        key = relative[:-3].lower()
        paths.add(key)
        names.add(key.rsplit("/", 1)[-1])
    return paths, names


def validate_links(root: Path) -> list[dict[str, object]]:
    root = Path(root).resolve()
    findings: list[dict[str, object]] = []
    allowed_links: set[tuple[str, str]] = set()
    allowlist_path = root / LINK_ALLOWLIST_PATH
    if allowlist_path.is_file():
        try:
            allowlist = load_json(allowlist_path)
            if (
                not isinstance(allowlist, dict)
                or set(allowlist) != {"schema_version", "entries"}
                or allowlist["schema_version"] != 1
                or not isinstance(allowlist["entries"], list)
            ):
                raise ValueError("invalid allowlist root")
            for entry in allowlist["entries"]:
                if (
                    not isinstance(entry, dict)
                    or set(entry) != {"path", "target", "reason"}
                    or not str(entry["reason"]).strip()
                    or not is_relative_contract_path(entry["path"])
                ):
                    raise ValueError("invalid allowlist entry")
                allowed_links.add((str(entry["path"]), str(entry["target"])))
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
            findings.append(
                finding(
                    "LINK-ALLOWLIST-INVALID",
                    path=LINK_ALLOWLIST_PATH,
                    line=1,
                    message="The local-link allowlist does not match schema v1.",
                    evidence=type(error).__name__,
                )
            )
    tracked = git_tracked_files(root)
    markdown_paths = [
        root / path
        for path in tracked
        if path.lower().endswith(".md") and (root / path).is_file()
    ]
    note_paths, note_names = _markdown_note_index(tracked)
    pattern = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
    for path in markdown_paths:
        relative = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        masked = _mask_inline_code_outside_fences(text)
        for line_number, line in _without_fenced_blocks(masked.splitlines()):
            for match in pattern.finditer(line):
                raw_target = match.group(1).strip()
                if raw_target.startswith("<") and raw_target.endswith(">"):
                    raw_target = raw_target[1:-1]
                target = raw_target.split(maxsplit=1)[0]
                if (
                    not target
                    or target.startswith(("#", "http://", "https://", "mailto:", "data:"))
                    or "<" in target
                    or ">" in target
                ):
                    continue
                target_path = unquote(target.split("#", 1)[0])
                if not target_path:
                    continue
                candidate = (path.parent / target_path).resolve(strict=False)
                try:
                    candidate.relative_to(root)
                except ValueError:
                    findings.append(
                        finding(
                            "LINK-PATH-ESCAPE",
                            path=relative,
                            line=line_number,
                            message="A local Markdown link escapes the repository.",
                            evidence=target,
                        )
                    )
                    continue
                if not candidate.exists():
                    if (relative, target) in allowed_links:
                        continue
                    findings.append(
                        finding(
                            "LINK-BROKEN",
                            path=relative,
                            line=line_number,
                            message="A local Markdown link target does not exist.",
                            evidence=target,
                        )
                    )
            for match in _WIKILINK_PATTERN.finditer(line):
                target = _wikilink_target(match.group(1))
                if not target:
                    continue
                lookup = target
                path_qualified = target.startswith("./") or "/" in target
                if target.startswith("./"):
                    base = PurePosixPath(relative).parent
                    lookup = (base / target[2:]).as_posix()
                key = lookup.lower().removesuffix(".md")
                # A bare name resolves anywhere in the vault, as Obsidian does.
                # A path-qualified name is vault-relative: a same-named note in
                # another folder must not make a private path look resolved.
                resolved = key in note_paths if path_qualified else key in note_names
                if not resolved:
                    if (relative, target) in allowed_links:
                        continue
                    findings.append(
                        finding(
                            "WIKILINK-BROKEN",
                            path=relative,
                            line=line_number,
                            message="An Obsidian wikilink names a note the pack does not ship.",
                            evidence=target,
                        )
                    )
    return sort_findings(findings)


_PLAYBOOK_COUNT_TAIL = (
    r"(?:\*\*)?(?P<count>\d+)(?:\*\*)?"
    r"\s+(?:[A-Za-z-]+\s+){0,2}(?:\*\*)?playbooks?\b"
)
# The canonical skills/ table row is matched on raw text: its first cell is
# itself inline code (`skills/`), which the inline-code mask would erase.
_TABLE_PLAYBOOK_COUNT_PATTERN = re.compile(
    r"^[ \t]*\|[ \t]*`?skills/`?[ \t]*\|[ \t]*" + _PLAYBOOK_COUNT_TAIL,
    re.IGNORECASE | re.MULTILINE,
)
# Prose declarations need an explicit introducer: a colon ("... modding: 45
# domain playbooks") or a subject and verb ("the pack ships N playbooks").
# "Start with 2 playbooks" has neither and is not a total.
_PROSE_PLAYBOOK_COUNT_PATTERN = re.compile(
    r"(?::\s*|\b(?:pack|repository|repo)\s+(?:ships?|contains?|includes?|has)\s+)"
    + _PLAYBOOK_COUNT_TAIL,
    re.IGNORECASE,
)


def validate_declared_counts(root: Path) -> list[dict[str, object]]:
    """Check prose playbook counts against the skill tree.

    A playbook is a direct child folder of `skills/` other than `_shared/`
    that contains a `SKILL.md`. Counts are read from the `skills/` table row
    used by README and AGENTS, or from an explicit prose introducer (a colon
    or a subject and verb such as "the pack ships N playbooks"), so an
    instruction such as "start with 2 playbooks" is not mistaken for a total.
    CHANGELOG entries are history: they may state the count a past release
    had, so they are not declarations of today's tree.
    """
    root = Path(root).resolve()
    findings: list[dict[str, object]] = []
    skills_root = root / "skills"
    actual = (
        sum(
            1
            for entry in skills_root.iterdir()
            if entry.is_dir()
            and entry.name != "_shared"
            and (entry / "SKILL.md").is_file()
        )
        if skills_root.is_dir()
        else 0
    )
    for relative in git_tracked_files(root):
        if not relative.lower().endswith(".md") or relative == "CHANGELOG.md":
            continue
        path = root / relative
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        raw = "\n".join(
            line for _, line in _without_fenced_blocks(text.splitlines())
        )
        prose = "\n".join(
            line
            for _, line in _without_fenced_blocks(
                _mask_inline_code_outside_fences(text).splitlines()
            )
        )
        matches = list(_TABLE_PLAYBOOK_COUNT_PATTERN.finditer(raw))
        matches.extend(_PROSE_PLAYBOOK_COUNT_PATTERN.finditer(prose))
        seen: set[tuple[int, int]] = set()
        for match in matches:
            declared = int(match.group("count"))
            line_number = prose.count("\n", 0, match.start()) + 1
            if declared == actual or (line_number, declared) in seen:
                continue
            seen.add((line_number, declared))
            findings.append(
                finding(
                    "PLAYBOOK-COUNT-MISMATCH",
                    path=relative,
                    line=line_number,
                    message="A written playbook count does not match the skill tree.",
                    evidence=f"declared={declared} actual={actual}",
                )
            )
    return sort_findings(findings)


def _payload_paths(root: Path) -> list[str]:
    value, _ = _load_source_map(root)
    if value is None or not isinstance(value.get("artifacts"), list):
        return git_tracked_files(root)
    return sorted(
        str(item["output_path"])
        for item in value["artifacts"]
        if isinstance(item, dict) and item.get("distribution_role") == "payload"
    )


def _privacy_scan_paths(root: Path) -> list[str]:
    tracked = set(git_tracked_files(root))
    public_contracts = {
        relative
        for relative in tracked
        if (
            (
                relative.startswith("sources/")
                or relative.startswith("promotions/")
            )
            and Path(relative).suffix.lower() == ".json"
        )
        or relative == "packctl/manifest.schema.json"
    }
    return sorted(set(_payload_paths(root)) | public_contracts)


def validate_privacy(root: Path) -> list[dict[str, object]]:
    root = Path(root).resolve()
    findings: list[dict[str, object]] = []
    private_patterns = [
        re.compile(r"(?i)\b[A-Z]:\\Users\\(?!<)[^\\\s`\"']+\\"),
        re.compile(r"(?i)(?<![A-Za-z0-9_])/Users/(?!<)[^/\s`\"']+/"),
        # A user directory flattened into one path component -- the shape a
        # scrubbed-but-not-really path leaves behind (C--Users-<name>-...).
        # The two patterns above both need separators, so neither can reach it.
        re.compile(r"(?i)\b[A-Z]--Users-(?!<)[A-Za-z0-9_.]+"),
    ]
    secret_patterns = [
        re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
        re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        re.compile(r"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----"),
        re.compile(
            r"""(?ix)
            \b(?:password|passwd|api[_-]?key|client[_-]?secret|access[_-]?token)\b
            \s*[:=]\s*
            ["']
            (?!
                <|\$\{|%|\[REDACTED\]|changeme|example|placeholder
            )
            [^"'\r\n]{8,}
            ["']
            """
        ),
    ]
    for relative in _privacy_scan_paths(root):
        path = root / relative
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            continue
        for line_number, line in enumerate(lines, 1):
            private_scan_line = line.replace("\\\\", "\\")
            for pattern in private_patterns:
                match = pattern.search(private_scan_line)
                if match:
                    findings.append(
                        finding(
                            "PRIVACY-PRIVATE-PATH",
                            path=relative,
                            line=line_number,
                            message="A public pack file contains a user-specific absolute path.",
                            evidence=match.group(0),
                        )
                    )
                    break
            for pattern in secret_patterns:
                if pattern.search(line):
                    findings.append(
                        finding(
                            "PRIVACY-SECRET",
                            path=relative,
                            line=line_number,
                            message="A public pack file contains a token-shaped secret.",
                            evidence="[REDACTED]",
                        )
                    )
                    break
    return sort_findings(findings)


def validate_licenses(root: Path) -> list[dict[str, object]]:
    root = Path(root).resolve()
    findings: list[dict[str, object]] = []
    if not (root / "LICENSE").is_file():
        findings.append(
            finding(
                "LICENSE-MISSING",
                path="LICENSE",
                line=0,
                message="The repository-level license is missing.",
                evidence="Expected LICENSE.",
            )
        )
    value, _ = _load_source_map(root)
    if value is None or not isinstance(value.get("artifacts"), list):
        return sort_findings(findings)
    for item in value["artifacts"]:
        if not isinstance(item, dict) or item.get("distribution_role") != "payload":
            continue
        license_id = str(item.get("license", "")).strip()
        relative = str(item.get("output_path", ""))
        if not license_id:
            findings.append(
                finding(
                    "LICENSE-UNCOVERED",
                    path=relative,
                    line=0,
                    message="A payload artifact has no license coverage.",
                    evidence="license is empty",
                )
            )
        elif any(marker in license_id.upper() for marker in FORBIDDEN_PAYLOAD_LICENSES):
            findings.append(
                finding(
                    "LICENSE-FORBIDDEN-PAYLOAD",
                    path=relative,
                    line=0,
                    message="A license-restricted source is classified as release payload.",
                    evidence=license_id,
                )
            )
    return sort_findings(findings)


CLAIM_MARKER_PATTERN = re.compile(
    r"(?:\[EXACT\]\[(CLAIM-[A-Z0-9][A-Z0-9-]*)\]|claim:\s*(CLAIM-[A-Z0-9][A-Z0-9-]*))"
)


def validate_claims(root: Path) -> list[dict[str, object]]:
    root = Path(root).resolve()
    findings: list[dict[str, object]] = []
    registry_path = root / CLAIMS_PATH
    if not registry_path.is_file():
        return [
            finding(
                "CLAIM-REGISTRY-MISSING",
                path=CLAIMS_PATH,
                line=0,
                message="The executable-claim registry is missing.",
                evidence=CLAIMS_PATH,
            )
        ]
    try:
        registry = load_json(registry_path)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return [
            finding(
                "CLAIM-SCHEMA-INVALID",
                path=CLAIMS_PATH,
                line=1,
                message="The claim registry is not valid JSON.",
                evidence=str(error),
            )
        ]
    required_root = {"schema_version", "claim_baseline_commit", "claims"}
    if not isinstance(registry, dict) or set(registry) != required_root or registry.get("schema_version") != 1 or not isinstance(registry.get("claims"), list):
        return [
            finding(
                "CLAIM-SCHEMA-INVALID",
                path=CLAIMS_PATH,
                line=1,
                message="The claim registry root does not match schema v1.",
                evidence="Expected schema_version, claim_baseline_commit and claims.",
            )
        ]
    claim_required = {
        "claim_id",
        "artifact_id",
        "line_start",
        "line_end",
        "source_id",
        "source_revision",
        "evidence_locator",
        "license",
        "observed_at",
        "verification_level",
        "promotion_artifact_id",
    }
    claims_by_id: dict[str, dict[str, object]] = {}
    for index, claim in enumerate(registry["claims"]):
        if not isinstance(claim, dict) or set(claim) != claim_required:
            findings.append(
                finding(
                    "CLAIM-SCHEMA-INVALID",
                    path=CLAIMS_PATH,
                    line=1,
                    message="A claim entry has invalid fields.",
                    evidence=f"claims[{index}]",
                )
            )
            continue
        claim_id = str(claim["claim_id"])
        if not re.fullmatch(r"CLAIM-[A-Z0-9][A-Z0-9-]*", claim_id):
            findings.append(
                finding(
                    "CLAIM-SCHEMA-INVALID",
                    path=CLAIMS_PATH,
                    line=1,
                    message="A claim_id has an invalid format.",
                    evidence=claim_id,
                )
            )
        if claim_id in claims_by_id:
            findings.append(
                finding(
                    "CLAIM-DUPLICATE",
                    path=CLAIMS_PATH,
                    line=1,
                    message="A claim_id appears more than once.",
                    evidence=claim_id,
                )
            )
        claims_by_id[claim_id] = claim
        if (
            not isinstance(claim["line_start"], int)
            or not isinstance(claim["line_end"], int)
            or claim["line_start"] < 1
            or claim["line_end"] < claim["line_start"]
            or claim["verification_level"] not in VERIFICATION_LEVELS
        ):
            findings.append(
                finding(
                    "CLAIM-SCHEMA-INVALID",
                    path=CLAIMS_PATH,
                    line=1,
                    message="A claim has an invalid range or verification level.",
                    evidence=claim_id,
                )
            )

    source_map, _ = _load_source_map(root)
    artifact_paths: dict[str, str] = {}
    claim_scan_paths: list[str] = []
    if source_map and isinstance(source_map.get("artifacts"), list):
        artifact_paths = {
            str(item["artifact_id"]): str(item["output_path"])
            for item in source_map["artifacts"]
            if isinstance(item, dict)
        }
        claim_scan_paths = sorted(
            str(item["output_path"])
            for item in source_map["artifacts"]
            if isinstance(item, dict)
            and item.get("distribution_role") == "payload"
        )

    seen_markers: set[str] = set()
    for relative in claim_scan_paths:
        path = root / relative
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            continue
        for line_number, line in enumerate(lines, 1):
            for match in CLAIM_MARKER_PATTERN.finditer(line):
                claim_id = match.group(1) or match.group(2)
                seen_markers.add(claim_id)
                claim = claims_by_id.get(claim_id)
                if claim is None:
                    findings.append(
                        finding(
                            "CLAIM-UNREGISTERED",
                            path=relative,
                            line=line_number,
                            message="An executable claim marker has no registry entry.",
                            evidence=claim_id,
                        )
                    )
                    continue
                expected_path = artifact_paths.get(str(claim["artifact_id"]))
                if (
                    expected_path != relative
                    or not (int(claim["line_start"]) <= line_number <= int(claim["line_end"]))
                ):
                    findings.append(
                        finding(
                            "CLAIM-RANGE-MISMATCH",
                            path=relative,
                            line=line_number,
                            message="A claim marker lies outside its registered artifact/range.",
                            evidence=claim_id,
                        )
                    )
    for claim_id in sorted(set(claims_by_id) - seen_markers):
        findings.append(
            finding(
                "CLAIM-MARKER-MISSING",
                path=CLAIMS_PATH,
                line=1,
                message="A registered claim has no marker in its artifact.",
                evidence=claim_id,
            )
        )
    return sort_findings(findings)


MOVED_EXACT_OPEN_RE = re.compile(
    rb'<!-- MOVED-EXACT source="([^"]*)" sha256="([0-9A-Fa-f]{64})" -->\n'
)
MOVED_EXACT_CLOSE = b"<!-- END MOVED-EXACT -->"


def validate_moved_exact(root: Path) -> list[dict[str, object]]:
    """Check that every MOVED-EXACT block still hashes to its own pin.

    The seal marks a passage moved verbatim out of another file, and its sha256
    is over the raw bytes between the opening comment's newline and the closing
    marker -- no normalization, no BOM, no CRLF variant. Measured 2026-08-24
    against the seven seals in the tree: four matched that rule and three did
    not, and nothing had ever run the comparison, so a global rename sweep
    edited two sealed bodies and went unnoticed for nine days.

    An unterminated opening marker is reported too. Without that, deleting the
    closing marker would silently exempt a block instead of failing it.
    """
    findings: list[dict[str, object]] = []
    skills_root = root / "skills"
    if not skills_root.is_dir():
        return findings
    for path in sorted(skills_root.rglob("*.md")):
        raw = path.read_bytes()
        rel = path.relative_to(root).as_posix()
        for match in MOVED_EXACT_OPEN_RE.finditer(raw):
            line = raw.count(b"\n", 0, match.start()) + 1
            source = match.group(1).decode("utf-8", "replace")
            pinned = match.group(2).decode("ascii").upper()
            end = raw.find(MOVED_EXACT_CLOSE, match.end())
            if end < 0:
                findings.append(
                    finding(
                        "SKILL-MOVED-EXACT-UNCLOSED",
                        path=rel,
                        line=line,
                        message="A MOVED-EXACT block has no closing marker, so its pin is never checked.",
                        evidence=f"source={source} pinned={pinned[:12]} close-marker=absent",
                    )
                )
                continue
            actual = hashlib.sha256(raw[match.end():end]).hexdigest().upper()
            if actual != pinned:
                findings.append(
                    finding(
                        "SKILL-MOVED-EXACT-DRIFT",
                        path=rel,
                        line=line,
                        message="A MOVED-EXACT body no longer hashes to the sha256 recorded in its own seal.",
                        evidence=f"source={source} pinned={pinned[:12]} actual={actual[:12]}",
                    )
                )
    return sort_findings(findings)


def validate_generated(root: Path) -> list[dict[str, object]]:
    """Check every file that declares itself generated against the source it names.

    A copy exists because `dayz_3d_viewer` installs non-editable, so the package cannot
    reach `skills/_shared/` by walking parents. The copy is therefore a build artifact:
    editing it by hand, or changing the source without regenerating, is a build failure
    rather than a divergence nobody notices. The rule lives in `packctl.generated` so the
    writer and this checker cannot disagree about what "in sync" means.
    """
    return sort_findings(
        [
            finding(
                item["code"],
                path=item["path"],
                message=item["message"],
                evidence=item["evidence"],
            )
            for item in scan_generated(root)
        ]
    )


# A marker line as git writes it at the default size of 7: one of these
# characters 7 times from column 0, then a space, a tab or the end of the line.
# A longer run, such as a ruler or a longer setext underline, is not a marker.
CONFLICT_MARKER_PATTERN = re.compile(rb"([<|=>])\1{6}(?:[ \t]|$)")


def validate_conflict_markers(root: Path) -> list[dict[str, object]]:
    """Report git merge-conflict markers left in tracked files.

    The squash of #52 (3e22429) committed `<<<<<<< HEAD`, `=======` and
    `>>>>>>> 4de8b5a...` into CHANGELOG.md, and every other check passed it.

    Every tracked file git would merge as text (no NUL byte in its first 8000
    bytes, git's binary test) is read as bytes and split on line feeds, so the
    line numbers are git's; fenced blocks are read too, since a conflict inside
    a code example is still a conflict. `<<<<<<<` and `>>>>>>>` lines always
    count. `=======` and `|||||||` lines count only between a `<<<<<<<` line and
    the next `>>>>>>>` line: alone, `=======` is also the setext underline of a
    7-letter heading. Git never indents a marker, so a document can show one by
    indenting it.
    """
    root = Path(root).resolve()
    findings: list[dict[str, object]] = []
    # Mid-merge, git lists an unmerged path once per index stage: read it once.
    for relative in sorted(set(git_tracked_files(root))):
        path = root / relative
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:8000]:
            continue
        in_hunk = False
        for line_number, line in enumerate(data.split(b"\n"), 1):
            if line.endswith(b"\r"):
                line = line[:-1]
            match = CONFLICT_MARKER_PATTERN.match(line)
            if match is None:
                continue
            marker = match.group(1)
            if marker in (b"=", b"|") and not in_hunk:
                continue
            if marker == b"<":
                in_hunk = True
            elif marker == b">":
                in_hunk = False
            findings.append(
                finding(
                    "MERGE-CONFLICT-MARKER",
                    path=relative,
                    line=line_number,
                    message="A tracked file contains a git merge-conflict marker.",
                    evidence=line[:80].decode("utf-8", "replace"),
                )
            )
    return sort_findings(findings)


# What UTF-8 text with LF or CRLF line endings never needs: the C0 controls other
# than tab and line feed, a CR that does not end a line, and DEL.
CONTROL_CHARACTER_PATTERN = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)"
)


def _escaped_excerpt(text: str, at: int) -> str:
    """The 40 characters on each side of *at*, control characters as \\xNN."""
    return re.sub(
        r"[\x00-\x1f\x7f]",
        lambda match: f"\\x{ord(match.group(0)):02x}",
        text[max(0, at - 40) : at + 41],
    )


def validate_control_bytes(root: Path) -> list[dict[str, object]]:
    """Report the bytes a shell escape leaves where a word lost its first letter.

    In a double-quoted PowerShell string a backtick starts an escape, so a code
    span such as `for`, written that way, reaches the file as a form feed and
    "or", with no error.

    TEXT-CONTROL-BYTE: a control byte in a tracked text file, fenced blocks
    included. A file is binary when it has a NUL byte in its first 8000 bytes,
    git's test, unless its suffix is in TEXT_SUFFIXES: `0 writes a NUL.

    TEXT-STRAY-TAB: a tab between words in a Markdown file, outside fenced
    blocks, which is what `t leaves. Indentation is not reported.

    A `n only splits the line, and this check cannot tell it from a line ending;
    the same goes for a `r that a later tool turned into one.
    """
    root = Path(root).resolve()
    findings: list[dict[str, object]] = []
    for relative in git_tracked_files(root):
        path = root / relative
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        suffix = path.suffix.lower()
        if b"\0" in data[:8000] and suffix not in TEXT_SUFFIXES:
            continue
        text = data.decode("utf-8", "replace")
        lines = text.split("\n")
        if CONTROL_CHARACTER_PATTERN.search(text):
            for line_number, line in enumerate(lines, 1):
                ending = "\n" if line_number < len(lines) else ""
                match = CONTROL_CHARACTER_PATTERN.search(line + ending)
                if match:
                    findings.append(
                        finding(
                            "TEXT-CONTROL-BYTE",
                            path=relative,
                            line=line_number,
                            message="A tracked text file contains a control byte, as a PowerShell backtick escape leaves.",
                            evidence=_escaped_excerpt(line, match.start()),
                        )
                    )
        if suffix == ".md" and "\t" in text:
            for line_number, line in _without_fenced_blocks(lines):
                words = line.strip()
                if "\t" in words:
                    findings.append(
                        finding(
                            "TEXT-STRAY-TAB",
                            path=relative,
                            line=line_number,
                            message="A Markdown line has a tab between words outside a fenced block, as a PowerShell `t leaves.",
                            evidence=_escaped_excerpt(words, words.index("\t")),
                        )
                    )
    return sort_findings(findings)


def validate_router(root: Path) -> list[dict[str, object]]:
    """The generated install router renders, fits its description cap, lists every skill."""
    from .install import DESCRIPTION_LIMIT, TEMPLATE_PATH, render_router, router_description

    root = Path(root).resolve()
    if not (root / "skills").is_dir():
        return []
    path = "packctl/router_template.md"
    try:
        rendered = render_router(root)
        description = router_description(rendered)
    except (OSError, UnicodeError, ValueError) as error:
        return [
            finding(
                "SKILL-ROUTER-RENDER",
                path=path,
                line=0,
                message="The install router could not be rendered.",
                evidence=str(error),
            )
        ]
    findings: list[dict[str, object]] = []
    if not description or len(description) > DESCRIPTION_LIMIT:
        findings.append(
            finding(
                "SKILL-ROUTER-DESCRIPTION",
                path=path,
                line=1,
                message="The router description must be 1-1024 characters.",
                evidence=f"length={len(description)} limit={DESCRIPTION_LIMIT}",
            )
        )
    # Read skills/ here instead of asking skill_folders, which the router is built from:
    # a playbook folder it skips has to show up as missing.
    folders = sorted(
        entry.name
        for entry in (root / "skills").iterdir()
        if entry.is_dir() and entry.name.startswith("dayz-")
    )
    for name in folders:
        if f"Read `{name}/SKILL.md`" not in rendered:
            findings.append(
                finding(
                    "SKILL-ROUTER-MISSING-SKILL",
                    path=path,
                    line=0,
                    message="The rendered router does not list a skill folder.",
                    evidence=name,
                )
            )
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    named = set(re.findall(r"`/?(dayz-[a-z0-9-]+)(?:/SKILL\.md)?`", template)) - {"dayz-x"}
    for name in sorted(named):
        if not (root / "skills" / name / "SKILL.md").is_file():
            findings.append(
                finding(
                    "SKILL-ROUTER-DEAD-REFERENCE",
                    path=path,
                    line=0,
                    message="The router template names a playbook that does not exist.",
                    evidence=name,
                )
            )
    return sort_findings(findings)


def validate_repo(root: Path) -> dict[str, object]:
    root = Path(root).resolve()
    checks = {
        "source_map": validate_source_map(root),
        "skills": validate_skills(root),
        "router": validate_router(root),
        "moved_exact": validate_moved_exact(root),
        "generated": validate_generated(root),
        "conflict_markers": validate_conflict_markers(root),
        "control_bytes": validate_control_bytes(root),
        "claims": validate_claims(root),
        "declared_counts": validate_declared_counts(root),
        "links": validate_links(root),
        "privacy": validate_privacy(root),
        "licenses": validate_licenses(root),
    }
    findings = [item for result in checks.values() for item in result]
    check_summary = {
        name: {"finding_count": len(result), "verdict": "FAIL" if any(item["severity"] == "error" for item in result) else ("WARN" if result else "PASS")}
        for name, result in checks.items()
    }
    return make_report("validate", root, findings, checks=check_summary)
