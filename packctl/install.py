"""Install the pack as one routed skill: <target>/<name>/SKILL.md plus siblings."""

from __future__ import annotations

import datetime as _dt
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path

from .common import git_commit, git_is_dirty, git_output
from .promotion import _path_is_link


class InstallError(Exception):
    """An install or bundle step failed in a way the user can act on."""


MARKER = ".dayz-pack-bundle.json"
TEMPLATE_PATH = Path(__file__).with_name("router_template.md")
PLACEHOLDER = "{{ROUTING_TABLE}}"
COUNT_PLACEHOLDER = "{{SKILL_COUNT}}"
NAME_PLACEHOLDER = "{{BUNDLE_NAME}}"
INSTALLER = "packctl install"
DESCRIPTION_LIMIT = 1024
SKILL_NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

# Pre-rename (#214) unprefixed skill folders that old installs may still hold.
OLD_UNPREFIXED_NAMES = (
    "3d-generation-harness",
    "ai-3d-to-dayz",
    "ardy-motion-generation",
    "blender-animation",
    "blender-assembly",
    "blender-visual-review",
    "enforce-script-reference",
    "mixamo-retarget",
    "rigorous-data-audit",
    "rip-vehicle-import",
    "skill-conventions",
    "vehicle-proxy-contract",
    "vehicles-in-dayz",
)


def skill_folders(root: Path) -> list[Path]:
    skills = Path(root) / "skills"
    return sorted(
        p
        for p in skills.iterdir()
        if p.name.startswith("dayz-") and (p / "SKILL.md").is_file()
    )


def render_router(root: Path, template_path: Path | None = None, *, name: str = "dayz") -> str:
    """Render the router SKILL.md deterministically from skills/dayz-*/SKILL.md."""
    from .validation import _parse_frontmatter

    template = (template_path or TEMPLATE_PATH).read_text(encoding="utf-8")
    if template.count(PLACEHOLDER) != 1:
        raise ValueError(f"router template needs exactly one {PLACEHOLDER}")
    entries: list[str] = []
    for folder in skill_folders(root):
        skill = folder / "SKILL.md"
        values, _, error = _parse_frontmatter(skill)
        if error:
            raise ValueError(f"{skill}: {error}")
        description = " ".join(str(values.get("description", "")).split())
        if not description:
            raise ValueError(f"{skill}: description is empty")
        entries.append(
            f"### `{folder.name}`\n\nRead `{folder.name}/SKILL.md`.\n\n{description}\n"
        )
    text = template.replace(COUNT_PLACEHOLDER, str(len(entries)))
    text = text.replace(NAME_PLACEHOLDER, name)
    text = text.replace(PLACEHOLDER, "\n".join(entries).rstrip("\n"))
    return text.rstrip("\n") + "\n"


def router_description(rendered: str) -> str:
    """The front-matter description of a rendered (or template) router."""
    from .validation import _parse_frontmatter_text

    values, _, error = _parse_frontmatter_text(rendered)
    if error:
        raise ValueError(f"router frontmatter: {error}")
    return str(values.get("description", ""))


def _ignore(directory: str, names: list[str]) -> set[str]:
    skip = {n for n in names if n == "__pycache__" or n.endswith(".pyc")}
    # tests/ folders are for pack maintainers; only a skill's top level has one.
    if Path(directory).parent.name == "skills":
        skip |= {n for n in names if n == "tests"}
    return skip


def _leftovers(target: Path, name: str, skill_names: list[str]) -> list[str]:
    stale = set(skill_names) | {"_shared"} | set(OLD_UNPREFIXED_NAMES)
    stale.discard(name)
    if not target.is_dir():
        return []
    return sorted(
        e.name for e in target.iterdir() if e.name in stale and (e.is_dir() or e.is_symlink())
    )


def build_bundle(root: Path, destination: Path, *, router: str | None = None) -> list[str]:
    """Write the bundle tree (router SKILL.md, _shared/, dayz-*/) into destination.

    No marker, no leftover scan: deterministic and free of CLI side effects.
    Returns the skill folder names. destination must not hold a bundle yet.
    """
    root = Path(root).resolve()
    router = render_router(root) if router is None else router
    folders = skill_folders(root)
    for folder in [root / "skills" / "_shared", *folders]:
        shutil.copytree(folder, Path(destination) / folder.name, ignore=_ignore)
    (Path(destination) / "SKILL.md").write_text(router, encoding="utf-8", newline="\n")
    return [f.name for f in folders]


def build_link_bundle(root: Path, destination: Path, *, router: str | None = None) -> list[str]:
    """Like build_bundle, but _shared/ and dayz-*/ are symlinks into the repo.

    SKILL.md stays a real file: it is generated, not part of the repo.
    """
    root = Path(root).resolve()
    router = render_router(root) if router is None else router
    folders = skill_folders(root)
    for folder in [root / "skills" / "_shared", *folders]:
        try:
            os.symlink(folder, Path(destination) / folder.name, target_is_directory=True)
        except OSError as error:
            raise InstallError(
                f"cannot create a symlink ({error}). On Windows symlinks need Developer Mode"
                " or an elevated shell; install without --link to copy the files instead."
            ) from error
    (Path(destination) / "SKILL.md").write_text(router, encoding="utf-8", newline="\n")
    return [f.name for f in folders]


def _file_hashes(bundle: Path) -> dict[str, str]:
    """SHA-256 of every file of a bundle but the marker; a link is recorded, never followed."""
    hashes: dict[str, str] = {}
    pending = [bundle]
    while pending:
        for entry in pending.pop().iterdir():
            rel = entry.relative_to(bundle).as_posix()
            if entry.name == "__pycache__" or entry.name.endswith(".pyc") or rel == MARKER:
                continue
            if _path_is_link(entry):
                hashes[rel] = "link"
            elif entry.is_dir():
                pending.append(entry)
            else:
                hashes[rel] = hashlib.sha256(entry.read_bytes()).hexdigest()
    return hashes


def _local_changes(bundle: Path) -> list[str]:
    """Files added to or edited in an installed bundle since packctl wrote it."""
    recorded = json.loads((bundle / MARKER).read_text(encoding="utf-8")).get("files")
    if not isinstance(recorded, dict):
        recorded = {}  # a marker without hashes proves nothing about the files
    return sorted(rel for rel, digest in _file_hashes(bundle).items() if recorded.get(rel) != digest)


def _marker_text(
    name: str, skills: list[str], source_commit: str, files: dict[str, str], **extra: object
) -> str:
    data = {
        "installer": INSTALLER,
        "name": name,
        "source_commit": source_commit,
        "skills": skills,
        "files": files,
        **extra,
    }
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def _existing_kind(destination: Path, name: str) -> str:
    """"none", "bundle" (made by packctl under this name) or "foreign".

    Fails closed: a link or junction, a marker that is not a regular file, or a
    marker that does not name this installer and this bundle is foreign.
    """
    if _path_is_link(destination):
        return "foreign"
    if not destination.exists():
        return "none"
    marker = destination / MARKER
    try:
        if not destination.is_dir() or not stat.S_ISREG(os.lstat(marker).st_mode):
            return "foreign"
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "foreign"
    if isinstance(data, dict) and data.get("installer") == INSTALLER and data.get("name") == name:
        return "bundle"
    return "foreign"


def _remove_link(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        path.rmdir()  # Windows directory symlink / junction


def _remove_tree(path: Path) -> bool:
    """Remove a bundle without ever following a link; False when some of it is left."""
    try:
        if _path_is_link(path):
            _remove_link(path)
        elif path.is_file():
            path.unlink()
        else:
            for entry in path.iterdir():
                if _path_is_link(entry):
                    _remove_link(entry)
            shutil.rmtree(path)
    except OSError:
        return False
    return True


def _refusal(folder: Path, name: str, destination: Path) -> FileExistsError | None:
    """Why the folder must not be replaced without --force, or None."""
    kind = _existing_kind(folder, name)
    if kind == "foreign":
        return FileExistsError(
            f"{destination} exists and was not created by packctl install; use --force to replace it"
        )
    changes = _local_changes(folder) if kind == "bundle" else []
    if not changes:
        return None
    shown = ", ".join(changes[:10]) + (f" and {len(changes) - 10} more" if len(changes) > 10 else "")
    return FileExistsError(
        f"{destination} holds files added or changed since it was installed: {shown}."
        " Move them elsewhere, or use --force to discard them"
    )


def _busy(action: str, error: OSError) -> InstallError:
    return InstallError(
        f"could not {action} ({type(error).__name__}: {error}). Close Claude Code and any other"
        " program using the skills folder (editors, antivirus scans, file explorers), then retry."
    )


def install(
    root: Path,
    target: Path,
    *,
    name: str = "dayz",
    force: bool = False,
    dry_run: bool = False,
    link: bool = False,
) -> dict[str, object]:
    root = Path(root).resolve()
    target = Path(target)
    if not SKILL_NAME_RE.fullmatch(name) or len(name) > 64:
        raise ValueError(f"invalid bundle name: {name!r}")
    router = render_router(root, name=name)
    folders = skill_folders(root)
    skill_names = [f.name for f in folders]
    destination = target / name
    previous = _existing_kind(destination, name)
    refusal = None if force else _refusal(destination, name, destination)
    if refusal is not None:
        raise refusal
    result: dict[str, object] = {
        "destination": str(destination),
        "skills": skill_names,
        "router_bytes": len(router.encode("utf-8")),
        "replaced": previous,
        "dry_run": dry_run,
        "mode": "link" if link else "copy",
        "leftovers": _leftovers(target, name, skill_names),
        "not_removed": None,
    }
    if dry_run:
        return result

    target.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{name}.new-", dir=target))
    try:
        (build_link_bundle if link else build_bundle)(root, staging, router=router)
        (staging / MARKER).write_text(
            _marker_text(
                name,
                skill_names,
                git_commit(root),
                _file_hashes(staging),
                installed_at=_dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                mode="link" if link else "copy",
            ),
            encoding="utf-8",
            newline="\n",
        )
        if _existing_kind(destination, name) != "none":
            old = Path(tempfile.mkdtemp(prefix=f".{name}.old-", dir=target))
            old.rmdir()
            try:
                destination.rename(old)
            except OSError as error:
                raise _busy(f"move the existing {destination} aside", error) from error
            # Judge what was really moved: the folder may have changed since the first check.
            previous = _existing_kind(old, name)
            refusal = None if force else _refusal(old, name, destination)
            if refusal is not None:
                try:
                    old.rename(destination)
                except OSError as error:
                    raise InstallError(
                        f"{refusal}. It could not be put back and is at {old}: rename it back."
                    ) from error
                raise refusal
            result["replaced"] = previous
            try:
                staging.rename(destination)
            except OSError as error:
                try:
                    old.rename(destination)
                except OSError:
                    raise InstallError(
                        f"could not install the new bundle and could not restore the old one;"
                        f" it is at {old}. Close Claude Code and any other program using the"
                        " folder, then rename it back."
                    ) from error
                raise _busy(f"move the new bundle to {destination}", error) from error
            if not _remove_tree(old):
                result["not_removed"] = str(old)
        else:
            try:
                staging.rename(destination)
            except OSError as error:
                raise _busy(f"move the new bundle to {destination}", error) from error
    finally:
        if staging.exists():
            _remove_tree(staging)
    return result


FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)


def _executable_paths(root: Path) -> set[str]:
    out = git_output(root, "ls-files", "-s", "-z", "skills")
    paths = set()
    for item in out.split("\0"):
        meta, _, path = item.partition("\t")
        if meta.startswith("100755"):
            paths.add(path)
    return paths


def _export_skills(root: Path, destination: Path) -> None:
    """Write HEAD's skills/ into destination: no ignored files, no local line endings."""
    try:
        data = subprocess.run(
            ["git", "-c", "core.autocrlf=false", "archive", "--format=tar", "HEAD", "skills"],
            cwd=root,
            check=True,
            capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        raise InstallError(f"git archive could not read the committed skills/: {error}") from error
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            if "\\" in member.name:  # a separator on Windows
                raise InstallError(f"a committed file name holds a backslash: {member.name}")
            path = destination / member.name
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.extractfile(member).read())
            else:
                raise InstallError(f"the bundle packs regular files only: {member.name}")


def write_bundle_zip(root: Path, output: Path, *, name: str = "dayz") -> dict[str, object]:
    """Write a reproducible ZIP holding exactly the bundle tree under <name>/.

    Same inputs, same bytes: members sorted, fixed timestamps, stored (no
    compression), mode 0644 (0755 where git records the executable bit), no
    timestamp in the marker. Requires a clean worktree, like `packctl build`,
    and packs the committed files, so an ignored file or a local CRLF never
    reaches the ZIP.
    """
    root = Path(root).resolve()
    output = Path(output).resolve()
    if not SKILL_NAME_RE.fullmatch(name) or len(name) > 64:
        raise ValueError(f"invalid bundle name: {name!r}")
    if git_is_dirty(root):
        raise InstallError("the bundle needs a clean Git worktree (git status --porcelain is non-empty)")
    try:
        output.relative_to(root)
    except ValueError:
        pass
    else:
        raise InstallError(f"the bundle output must be outside the source tree: {output}")
    executable = _executable_paths(root)
    work = Path(tempfile.mkdtemp(prefix="dayz-bundle-"))
    scratch = work / "bundle"
    temporary: Path | None = None
    try:
        scratch.mkdir()
        _export_skills(root, work / "source")
        source = work / "source"
        skills = build_bundle(source, scratch, router=render_router(source, name=name))
        (scratch / MARKER).write_bytes(
            _marker_text(name, skills, git_commit(root), _file_hashes(scratch), mode="copy").encode("utf-8")
        )
        members = sorted(
            p.relative_to(scratch).as_posix() for p in scratch.rglob("*") if p.is_file()
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            prefix=output.name + ".", suffix=".tmp", dir=output.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
            for rel in members:
                info = zipfile.ZipInfo(f"{name}/{rel}", date_time=FIXED_ZIP_TIME)
                info.compress_type = zipfile.ZIP_STORED
                info.create_system = 3
                mode = 0o755 if f"skills/{rel}" in executable else 0o644
                info.external_attr = (0o100000 | mode) << 16
                info.flag_bits |= 0x800
                archive.writestr(info, (scratch / rel).read_bytes())
            archive.comment = b""
        os.replace(temporary, output)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)
    return {"output": str(output), "members": len(members), "skills": skills}
